# m22-linux-001: FPGA Linux 的 TSI→DDR 装载与 k0 启动链

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-testcases-001`（BootROM 无表生成链）、`m22-fpga-002`（Vast DDR3/MIG）均已验证；板级与 `m22-chipyard-020` 串行（同一板/综合资源）
**可并行分片**：否（host/TSI/固件/BootROM 单写者）
**预估**：8–16 h
**档位**：大改（host/固件/BootROM + 板上，复核 ≤60 min）
**状态**：已验证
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

**测试结果**：默认 `run.sh` rc=0（host 140/140、Vast DDR 145/145、bootrom 70/70、cfx smoke 8/8、cfx release 16/16、evidence 30/30、9 门控 rc=0）；`run.sh --inject` rc=0（bootinfo magic 注入 2 项失败→`cp`+md5 还原→12/12）；私有树 `check-patch-tree` 548 patches OK；既有 `WumingVastFPGAConfig` 394 个生成物改动前后逐文件 md5 相同；板上 marker / bad-bootinfo+restored / 8 MiB big 全 PASS（write 751.19 s、verify 853.45 s、wall 1604.99 s，md5 与输入一致）。
**修改文件**：`Makefile`、`firmware/README.md`、`hdl/chipyard/{README.md,changelog.md,series}`、`hdl/chipyard/patches/build.sbt.patch`、`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/{DadaoConfigs.scala.patch,WumingConfigs.scala.patch}`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.linux.fpga.hex.patch`、`hdl/host/{README.md,dadao_memif.cc,dadao_memif.h,dadao_semi.cc,dadao_tsi_host.cc,tsi_transport.cc,tsi_transport.h}`、`tdd/ee-vast/{README.md,hmon_k0_vast.S,marker_kernel_k0_vast.S}`、`tdd/unit/host/{board_vast_linux.py,check_vast_ddr_load.py,check_vast_linux_bootrom.py}`、本任务书。
**验收结果**：新 50 MHz bit md5 `89a6435a1d0da42189103b95205c7db6`、大小 8,948,252 B、payload `30165531ea54`；WNS +0.060 ns / TNS 0 / 0 failing（377,633 endpoints），WHS +0.052；LUT 135,266 / FF 124,513 / BRAM 189 / DSP 38；DRC 0 Critical / 0 Error。Linux FPGA profile 用独立 BootROM `bootrom.vast.linux.fpga.img` 与 pass-through coherence root；host 支持 `--window=ddr`、15 字段 boot info、`--verify`/`--read-md5`/`--wait-word`/`--linux-*`，页表页 PA `[0,0x10000)` 写入拒绝；板上经 `power→hmon_k0→smon_k0→kernel` 读回合同 32B 标记，8 MiB 图案回读 md5 一致。
**新发现/坑**：① 既有 LLC FPGA profile 在 320 KiB 级 TSI 写入/回读时出现 32 B 块级置换/重复（±3 块的地址差 ±96 B，小写入正常）；单核与 TSI 仅发 8 B `Get`/`PutPartial` 且不 probe，Linux 专用配置改用 pass-through coherence root 后 8 MiB 回读一致，cfx FPGA 配置/生成物保持不变。② `hmon_k0` 的 `OPEN_SUPV_REGS cfx_blk` 在 FPGA RTL 因未实现 cfx33 触发 CFXREG；新增 `OPEN_SUPV_BLK` 开关（Linux FPGA 构建置 0，QEMU/gem5 默认 1）。③ 多 cache-line 标记内核在板上偶发停住；标记核改为单 64 B cache line 内执行，读 boot info 前 32 B 后经 `cfx_pmem` DMA 到 PA `0x200000` 自锁。④ 临时帧间 `usleep` 实验已移除，host 回归保持通过。
**遗留问题**：完整 Linux 内核/initramfs 装载与命令执行归 `m22-linux-003`，本任务板上仅验证标记内核与 8 MiB 图案；大载荷实测约 26.7 min（write+verify）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-15，实现+上板返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 既有 LLC FPGA 路径大流写入/回读损坏 32 B 块 | ✅已修 | Linux 专用 `WumingVastFPGALinuxConfig` 使用 `WithDadaoIncoherentCoherence`（cfx/仿真配置不动）；README/changelog 同步 | 320 KiB 快速板测 PASS；8 MiB 板测 PASS；`WumingVastFPGAConfig` 394 gen 文件 md5 不变 |
| F2 `hmon_k0` 在 FPGA 访问未实现 cfx33 触发 CFXREG | ✅已修 | 增加 `OPEN_SUPV_BLK` 开关，Linux FPGA 构建传 0；QEMU/gem5 默认 1 | marker/bad/restored 板测 PASS；check_vast_linux_bootrom 70/70 |
| F3 标记内核跨多 I-cache line 偶发停住 | ✅已修 | 缩为单 64 B line：读 boot info 前 32 B→`cfx_pmem` DMA→自锁 | 板上 marker 与 restored 两次读回 32 B 期望值一致 |
| F4 `tsi_transport.cc` 残留临时帧间 `usleep(2000)` | ✅已修 | 删除临时延时，恢复原帧发送路径 | host 140/140、145/145；`run.sh --inject` 红/绿 rc=0 |
| F5 合成证据 payload 清单仍为旧 RTL | ✅已修 | 用新 gen-collateral 重新 stage payload，清单 `30165531ea54` 与 synth log 一致 | `check_evidence` 30/30；默认 `run.sh` rc=0 |
| F6 `dadao_memif.h` 注释仍称 host 仅可触 SRAM | ✅已修 | 更新为 profile 窗口说明（含 Vast PA RAM 与 smon 页保护） | `git diff --check` 通过；host 测试通过 |

**自主审查结论**：改动限定在任务范围（host/固件/BootROM/测试/板级证据与 Linux FPGA 配置）；未改 `sdd/spec`/`sdd/contracts`、内核源码或 semihosting ABI；代码注释无任务号/辩解型表述；无未修 finding，状态置待验收。

### 第 1 轮 reviewer 验收（2026-12-15，独立复核）

**重跑记录（命令均在仓库根执行，输出为本人终端实测）**
1. 运行期证据目录内的 `run.sh`（默认段）→ `SUMMARY: PASS`、`RC=0`；分段：host 140/140、Vast DDR 145/145、build-bootrom rc=0、Linux BootROM 70/70、2 个 canonical 镜像 identical、cfx smoke 8/8、cfx release 16/16、evidence 30/30、task-refs PASS、9 门控 rc=0。
2. 同脚本 `--inject` → `INJECT_RC=0`：magic `0ec6d0e3…→a01905db…` ⇒ 10/12 红（2 FAIL）⇒ `cp`+md5 还原 `0ec6d0e3…` ⇒ 12/12 绿。
3. 主工作树执行该脚本 → `MAIN_RC=2`（`refusing to run in the main worktree`）。
4. 我的独立反例（非 engineer 那路）：`kLinuxKernelPa 0x10'0000→0x20'0000`，`cp`+md5 备份 ⇒ `check_vast_ddr_load --only linux-raw` rc=1（`kernel bytes at kernel PA` FAIL、VERIFY 落 0x200000）⇒ 还原 md5 相等 ⇒ 重建后 rc=0（12/12）；验收前后源文件 md5 均 `0ec6d0e3…`。
5. `make check-patch-tree`（带本任务私有源根）→ `PRIV_PT_RC=0`、`13 patch set(s), 548 patches OK`；`--source-state chipyard OK HEAD=1fac1e7e count=1 clean=True content=OK`；主树裸跑 `547 patches OK` rc=0。不带该环境变量在本 worktree 得 40 problem（含 master 已前进的 Wuqing/linux 补丁与本任务新补丁）＝源树口径不同，非本任务缺陷。
6. 长跑输入绑定：bit md5 `89a6435a…`（本地 + 3 份 README + 2 个 json + 远端 md5）一致；payload 清单 md5 前 12 位 `30165531ea54` = synth log；`marker_kernel.bin` `e31878b2…` = 板上 `VERIFY 0x100000` 行；big 图案 `b3ac56fb…` = `VERIFY` 行与本地文件；WNS 0.060/TNS 0/failing 0（377633 endpoints）、WHS 0.052、LUT 135266/FF 124513/BRAM 189/DSP 38、8,948,252 B 与完成区逐项相符。
7. 抽样独立重跑（板上 marker，新 attempt 目录、不动原证据）→ `SAMPLE_MARKER_RC=0`、`status PASS`、`marker_got==marker_want`、bit md5 同上，VERIFY/WORD 四行与记录逐行相同。
8. cfx 394 生成物：我现场重算私有源树 md5 与记录 after 清单 `diff` 0 行；before/after 两清单 `diff` rc=0（留痕缺口见 finding 3）。

**约束核验**：变更集 = 未提交 ∪ `$BASE..HEAD`（`BASE=5f4050f99a17b6f853a2a8518865e57b31a52f88`，本分支无提交）＝ 18 改 + 5 新，验收前后 `git status -uall` 逐行相同、未提交 git，与完成区「修改文件」逐项对上；无 `kernel/`、`sdd/` 改动，`sdd/spec`、`sdd/contracts` 零改动、无版本号升级，`dadao_semi.cc` 只改 host 侧长度上限取值（vast 0x10000、tiny 0x40000 与改前同值）；新文件落点符合任务书；`git diff --check` rc=0；新代码无任务号（`check_task_number_refs --check` rc=0）；完成区 8 行（≤30）；任务书无运行期/宿主绝对路径；Tiny 与既有 hmon/smon 窗口由未改动的 `check_dadao_tsi_host` 140/140 覆盖，`semihost_max` 未被 1 GiB DDR 窗口放大。

**判决：Accepted**（下列 finding 均为非阻断，交 architect 收尾处置，不返工）
1. 既有 LLC FPGA 路径的 32 B 块级置换/重复只被 Linux 配置绕开、cfx 路径未修，自审表「✅已修」措辞不准，且该观察在证据目录无现场日志/命令留痕。建议改写为「Linux 配置绕开（cfx 未修）」并立后续任务定位。**性质判定：非阻断**——`contract-linux-boot`/正文 §6.3 已声明 cache/LLC 不引入、不假设一致性，pass-through 是既有可用形态（Tiny 同款），cfx 394 生成物与 cfx 回归 8/8+16/16 均未变，不违反架构口径、不影响其它配置。
2. 8 MiB 写 751.19 s（12.5 min）落在用户 6–25 min 口径内；写+校验 1604.99 s（26.7 min）超上限约 7%（完成区已如实记 26.7 min）。m22-linux-003 须先定「只写」还是「写+校验」：按 10.9 KiB/s 外推 12 MiB 写 ≈ 18 min、写+校验 ≈ 37 min。
3. `cfx-gen-before/after.md5` 无生成命令/日志留痕（after 已由我现场重算对上）。
4. bad-bootinfo 例只证明「标记未出现」，与链路未启动不可区分；已由同 bit 的 marker PASS 交叉覆盖。
5. 合并注意：与 master 相交仅 `Makefile`（master 加 `check-linux-k6-interactive`，hunk 相距远）与 `hdl/chipyard/changelog.md`（master 追加 M21 段、本分支追加文件尾）；`hdl/chipyard/patches/**`、`hdl/host/**` 不相交，master 的 Wuqing/linux 补丁改动不进本 bit payload（payload 无 wuqing 源）。rebase 后须重跑 `check-patch-tree`（私有源根）与 `--source-state`，并确认 bit 仍绑定当前补丁集。
