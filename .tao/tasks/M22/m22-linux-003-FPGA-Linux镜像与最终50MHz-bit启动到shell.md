# m22-linux-003: FPGA Linux 镜像（minifs 外部 initramfs）与最终 50 MHz bit 启动到 shell

**模块**：linux
**项目里程碑**：M22
**依赖**：`m22-linux-001`、`m22-linux-002`、`m22-chipyard-022`（`smon_k0` DMA 竞态修复）已合入 master
**可并行分片**：否（镜像、综合、板上单写者）
**预估**：8–16 h
**档位**：大改（内核镜像 + 综合 + 板上，复核 ≤90 min）
**状态**：待开始
**派发条件**：`m22-linux-001`、`m22-linux-002`、`m22-chipyard-022` 合入后派单

## 背景

- 任务 1 提供 TSI→DDR 装载与 `power → hmon_k0 → smon_k0 → kernel` 启动链；任务 2 提供 guest ABI 不变的 FPGA semihosting 宿主通道；任务 3 把它们与真实 Linux 镜像集成到一块最终 50 MHz bit，并在板上启动到 minifs 的 busybox shell。
- 用户口径（2026-12-15）：当前阶段**只做 kernel + initramfs 经 TSI 放入 DDR 后执行命令**；**完整 busybox，优先直接复用 minifs**；自测固定脚本、同时支持交互式 shell；不做 Buildroot rootfs/SD/`cfx_blk`。
- minifs 现状：`userland/images/minifs/make_initramfs.py` 使用 `userland/busybox/config.min`（全量 busybox applet，仅关 `tc`/SELinux/行编辑/作业控制），产物 `initramfs.cpio` 约 2.1 MB；`/init` 挂 `/proc /sys /tmp /dev`、`busybox --install -s /bin` 后 `exec /bin/sh`；`dev/console` 为 `c 240 0` semihost 控制台。
- kernel 已支持外部 initramfs：`setup.c` 在 `initramfs_size > 0` 时校验并注册 boot info 的 `initramfs_base`（VA `0x0200_0400_0000`）为 initrd；当前交付内核产物内嵌 Buildroot boot initramfs，不能直接当本任务的 minifs 内核用。
- 板上频率口径（用户 2026-12-14）：**50 MHz 板上测试通过即接受，不纠结 WNS**；综合用 `WumingVastFPGAConfig`（含 TSI/DDR/MIG）与 `--route-dir RuntimeOptimized`。

## 目标

1. **FPGA Linux 镜像**：用 K6 交付配置（与 minifs 兼容）构建**外部 initramfs 版内核**（不把 Buildroot boot initramfs 编进 vmlinux；`initramfs.cpio` 由宿主装载到 boot info 指定 DDR 区间）；直接复用 minifs 产物，不 fork/裁剪 busybox；若 minifs 有必需小修须单独说明最小改动与独立性。
2. **最终 50 MHz bit**：在合并任务 1/2 后的 master 上综合/实现 Linux 用 Vast FPGA bit（含 TSI、DDR/MIG、k0 BootROM、semihosting 实现），server208、`--route-dir RuntimeOptimized`；记录 `50 MHz` 核组与全设计 WNS/TNS/资源/关键路径、bit 大小/md5/payload，bit 绑定当前 RTL。
3. **板上启动到 shell**：用 TSI 把内核、minifs `initramfs.cpio`、boot info 写入 DDR 并放核；板上串口日志可见 `/init` 挂载与进入 busybox shell；执行一个最小固定脚本（如 `echo ...; exit 0`）并收到 guest 退出码；交互式 shell 喂一行命令可见回显/输出。
4. **同镜像跨平台**：同一份内核镜像 + minifs cpio 在 QEMU/gem5 Vast 上也可启动并执行相同最小脚本（作为独立参照，不复用 FPGA 证据自证）。
5. **证据脚本**：运行期证据目录内 `run.sh` 覆盖综合、bit 绑定、板上启动/脚本/交互、门控与注入；至少一路可达 FAIL（旧 bit/坏 initramfs 长度或篡改 boot info ⇒ 红，`cp`+md5 还原后绿）；9 门控 + manifests rc=0。
6. 相关说明按现有文档落点更新（如有必要：`docs/` 或 `hdl/board-genesys2/` 现有说明）；不新建无必要文档；完成区 ≤30 行且不写运行期路径。

## 验收（逐条贴真实 rc/输出）

1. 镜像：内核外部 initramfs 构建 rc=0；minifs cpio 大小/内容/`/init` 与 busybox applet 检查通过；同一镜像 QEMU/gem5 最小脚本 PASS（贴退出码与输出）。
2. 综合/bit：EXIT/FLOW_OK、50 MHz 核组与全设计 WNS/TNS/资源、bit md5/payload/大小；无额外实现轮次。
3. 板上：新 attempt、bit 绑定（本地=板端 md5）；启动日志可见 `/init`/busybox shell；固定脚本 PASS、guest 退出码正确；交互式 `echo` 冒烟 PASS；装载失败语义（坏 boot info/截断 initramfs）有明确失败证据。
4. 可达 FAIL ≥1 路：注入 → 红 → 还原 → 绿，贴真实 rc。
5. 门控 rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 若需改动走 `private_source.sh chipyard m22-linux-003` + `make_patch`；kernel 构建不改共享源树（配置/构建只走仓库脚本与私有目录）；不提交 git。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；与其它板级/综合任务串行。
- 不改 ISA/ABI/sdd 语义；不改 minifs/busybox 的完整 applet 口径（除缺陷修复且须单列）；不做 rootfs/EROFS/SD/`cfx_blk`。
- 新文件落点：镜像构建/验证脚本放 `kernel/tools/linux/` 或 `userland/images/minifs/` 仅当必要时；板级启动探针/证据脚本按运行期约定；不新建无关目录；新脚本名须体现任务用途。
- 完成区不写运行期路径/宿主绝对路径；注释只写契约/事实，代码中不写任务号。

## 待裁定

- 无（minifs 按用户口径直接用；交互式 shell 仅要求按行输入输出，当前 busybox 关闭行编辑/作业控制）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
