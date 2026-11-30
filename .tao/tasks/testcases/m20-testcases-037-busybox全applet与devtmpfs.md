# m20-testcases-037: busybox 全 applet + 内核 devtmpfs（完整用户态第一半）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（组件侧改动）
**可并行分片**：否（components/busybox + components/linux 双组件写者）
**预估**：1 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-11-30 裁定）

`ISS-left-028` 选 A 并放大口径：**能开的 applet 全开，做一个比较完整的文件系统**；并选定**直接替换 K6 交付镜像**（不另加 profile，见 `m20-testcases-038`）。

现状：`components/busybox/config.min` 是 `allnoconfig` + 逐条打开，只开 12 个 applet（`ash cat cp echo grep kill ls mkdir mv ps rm sh`），二进制 313,824 B；`README` 明写「首版不做 `/proc`、无作业控制」。内核 `CONFIG_PROC_FS=y` 已有，但 **`CONFIG_DEVTMPFS` 未开**。

## 目标（本件只做组件侧）

1. **busybox 全 applet**：
   - `config.min` 改为「以 `defconfig` 为基线 + 逐条确认」的方式（保留「`config.min` 是唯一真源 + `.config` 是产物 + 双向判定（added/removed 都算变更）」的既有机制）；
   - 保留 `CONFIG_STATIC=y`；保留 `ash` 与 `kill`；其余 applet 尽量全开；
   - **不写死 applet 条数**：`applets.txt` 现场派生，文档只写「全量（条数见产物）」。
2. **内核 `CONFIG_DEVTMPFS`**：在 `components/linux/patches/arch/dadao/configs/defconfig.patch` 打开 `CONFIG_DEVTMPFS=y` 与 `CONFIG_DEVTMPFS_MOUNT=y`；若 `check-config-pins` 要求，把新符号加进相应 `CONFIG_PINS`（只加这两项）。
3. 文档：`components/busybox/README.md` 与 `config.min` 头注释里「首版不做 `/proc` / 不做作业控制」的口径按新目标改（作业控制是否开由你判断，开了要写清风险）。

## 验收（逐条贴真实 rc）

1. `make build-busybox` rc=0；`applets.txt` 条数**现场派生**（`wc -l`），比原来显著增加（贴前后值）；
2. `busybox --version` / `--list` / `sh -c` / `ls` / `ps`（在 qemu-user 宿主 /proc 下）rc=0；
3. 内核：`make linux-vmlinux` rc=0，且 `grep CONFIG_DEVTMPFS .work/build/linux/.config` 为 `y`；
4. `check-config-pins`、`check-component-changelog`、私有 `check-patch-tree`（busybox + linux 两段 0 problem）rc=0；
5. 注入：把 `config.min` 里某个 applet 删掉 ⇒ `build_busybox --check-config` 报「removed」并 rc=1；还原 ⇒ rc=0；
6. **构建体积记录**：二进制与 initramfs 的尺寸前后值（供 038 设上限）；
7. 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-037`）；不提交 git；不改 spec/契约/RTL/引擎；组件补丁走私有源树 + 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-090`–`094`。
