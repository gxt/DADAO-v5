# m22-linux-001: FPGA Linux 的 TSI→DDR 装载与 k0 启动链

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-testcases-001`（BootROM 无表生成链）、`m22-fpga-002`（Vast DDR3/MIG）均已验证；板级与 `m22-chipyard-020` 串行（同一板/综合资源）
**可并行分片**：否（host/TSI/固件/BootROM 单写者）
**预估**：8–16 h
**档位**：大改（host/固件/BootROM + 板上，复核 ≤60 min）
**状态**：待开始
**派发条件**：无（代码与 host 测试可先做；板上机时避开正在跑的综合/板级任务）

## 背景

用户 2026-12-15 定阶段范围：**把 kernel 与 initramfs 通过 TSI 放到 DDR 中，能实现命令执行即可**；用完整 busybox（优先直接复用 minifs）；自测固定脚本，同时支持交互式 shell。不引入 Buildroot rootfs/SD/`cfx_blk`。

现状与缺口：

- `contract-linux-boot` 的 M1 启动模型：宿主 loader 把 boot info 写到 PA `0x10000`、内核镜像写到 `kernel_base`（VA `0x0200_0010_0000`，PA `0x0010_0000`）、initramfs 写到 VA `0x0200_0400_0000`（PA `0x0400_0000`）；`smon` 只负责建首张页表（PA 0）、校验 boot info、开 PTW 并以 `rb16`/`rb17` 移交内核。
- QEMU/gem5 的启动链已有 `tdd/ee-vast/hmon_k0_vast.S`、`smon_k0_vast.S` 与 `sdd/data/linux-boot.yaml` 投影。
- FPGA 侧：`hdl/board-genesys2` 的 `bootrom_vast_fpga` 走的是 cfx 板级用的 step5 power/hmon/smon 路径（power 等 `VERSION`/`MAILBOX` 后把 hmon 拷到 hmon SRAM，hmon 落到 `hmon+0x2000` 的测试载荷），不是 `hmon_k0 → smon_k0 → kernel` 链。
- 宿主机 `dadao_tsi_host` / `machine_profile_t` 只有 Vast 的 `hmon`/`smon` 两个 64 KiB SRAM 窗口；没有 DDR PA 可写窗口，不能把 10 MB 级 kernel 与 2 MB 级 initramfs 写进 DDR。
- kernel 已支持外部 initramfs：`kernel/linux/patches/arch/dadao/kernel/setup.c` 解析 boot info 的 `initramfs_base`/`initramfs_size` 并注册为 initrd；minifs 的 `initramfs.cpio` 可直接作为外部 initramfs。

## 目标

1. **TSI DDR 装载**：扩展 host/TSI 的 Vast 地址窗口与装载协议，支持把 kernel、initramfs、boot info 写入 DDR 的约定 PA；大文件分块/流式写入，带进度、超时、长度上限与回读校验，**不得静默截断或改址**；保持 Tiny 与既有 Vast hmon/smon SRAM 窗口行为不变。
2. **boot info 写入**：按 `contract-linux-boot` 写全部 15 个字段（magic/version/size/ram_base/ram_size/kernel_base/kernel_size/initramfs_base/initramfs_size/cmdline_base=0/cmdline_size=0/ptbr=0/page_size_log2=16/hart_id=0/flags=0x1）；页表 PA 0 仍只由 smon 写，宿主不得代写。
3. **k0 BootROM 启动链**：为 Vast FPGA 提供 `power → hmon_k0 → smon_k0 → kernel` 的 BootROM 变体（可在既有 `firmware/vast`/`firmware/build` 与 `WumingVastFPGAConfig` 内新增 Linux 专用镜像/配置；默认不改坏现有 cfx 板级启动路径，若必须共存须给出等价回归证据），并保留 TSI 放核握手：宿主先写完镜像/boot info，再放核。
4. **板上验证**：用 TSI→DDR 装载一个标记内核（入口写了可读回标记后自锁/轮询，不依赖 semihosting），经 `power → hmon_k0 → smon_k0` 在板上读到标记；同时验证大载荷（如约 10 MB 图案）装载/回读一致与耗时（用户接受 6–25 分钟量级）。
5. **失败语义**：截断装载、错误 magic/version、越界 kernel/initramfs 尺寸、DDR 越界写入等必须显式失败（宿主非零退出或 smon 固定失败码），不得带病进入；至少一路可达 FAIL（改坏 boot info/截断输入 ⇒ 红，`cp`+md5 还原后绿）。
6. **不碰内核/应用语义**：不改 Linux semihosting ABI；不改内核源码/驱动（把 kernel 镜像构建与启动留给 `m22-linux-003`）。

## 验收（逐条贴真实 rc/输出）

1. Host：`check_dadao_tsi_host` 与新增 host 测试 rc=0；Tiny 与既有 hmon/smon 窗口行为不变；`--load`/`--write`/`--read` 对 DDR 区间的长度/内容/md5 校验通过；DDR 越界/截断/超时返回明确非零码。
2. 固件：`make build-bootrom` rc=0；新 BootROM 镜像的段布局/入口/大小检查通过；既有 cfx 板级路径在代表性用例上不被破坏（若新增独立 Linux 变体则两变体分别验证）。
3. 板上：新 50 MHz bit（记录 WNS/TNS/资源/bit md5/payload，绑定本分支 RTL+BootROM）或既有 bit 的明确说明；TSI 装载标记内核到 DDR 并经 `hmon_k0 → smon_k0` 进入，TSI 回读标记一致；大载荷回读一致与耗时记录；失败注入红/还原绿。
4. 门控：9 门控 + manifests + 相关 host/bootrom 检查 rc=0；`check-patch-tree` 按私有/主树口径说明；完成区 ≤30 行，不写运行期路径。
5. 现场保留：原始日志、命令、退出码、bit md5 落运行期证据目录；提交由主会话完成。

## 约束

- 独立 worktree；chipyard 若需改补丁用 `tools/infra/private_source.sh chipyard m22-linux-001`，补丁只 `make_patch`；host/固件直接改仓库文件；不提交 git。
- 板级按 `sdd/process/Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`；单板与 `m22-chipyard-020` 等并行任务串行。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；发现契约缺口写进「待裁定」；不实现 SD/`cfx_blk`/UART。
- 新文件落点：host 测试/工具扩展在 `hdl/host/` 与 `tdd/unit/host/`（如 `check_vast_ddr_load.py`）；BootROM/固件在 `firmware/vast/`、`firmware/build/`；板上标记载体在 `tdd/ee-vast/`（优先复用 `kernel_vast.lds`/`probe_kernel_k0_vast.*`）；不新建无关目录。
- 完成区不写运行期路径/宿主绝对路径；注释只写契约/事实，代码中不写任务号。

## 待裁定

- Linux BootROM 与 cfx 板级 BootROM 的共存方式：默认**新增 Linux 专用 BootROM 镜像/配置**、保留既有 cfx 镜像不动；若选择单镜像兼容，须先给出两路径回归方案，必要时停下转问。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
