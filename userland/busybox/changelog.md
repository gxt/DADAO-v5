# busybox 组件变更记录

> 粒度：**按任务一条**，追加式。**体例 = 列表式（不用表格）+ 按里程碑分节**：每条 = `- **<日期> <任务号或 —>**`，**摘要另起缩进行** `  - 摘要：<摘要正文，逐字保留>`；原表其余列各占一条缩进行（如 `  - 执行者：engineer`）。节 = `## M<k>`（节序 M1→M2→…），**节内按日期升序**；**新里程碑到来时在文末开新节**（不留空节）。补丁集的生成/应用/校验规范见 `docs/Process-01-组件补丁组织与构建编排.md §10`。

## M14

- **2026-11-18 `m14-linux-030`**
  - 摘要：**建 busybox 1.38.0 组件（静态 musl，K6 最小 applet 集）**。锁条目 `name = "busybox"`：`shallow_ref = "1_38_0"`、commit `fc71374d…`、`repository = https://git.busybox.net/busybox`（任务书原定的 github `mirror/busybox` 实测**无 1_38_0**：其 tags 最新 `1_36_1`，且直连 github clone 133 s 失败，故改官方站并记入任务书待裁定）；发布 tarball 作校验物（2695723 B，sha256 与 busybox.net `.sha256` 一致；与 git tag 树仅差 tarball 丢弃的 `.gitignore`）。补丁集 **2** 条，同一根因（`#` 不是 DADAO 汇编注释符，`spec/Toolchain-01 §2.2`）：`libbb/const_hack.c`（clang 屏障模板注释 → 空模板）、`libbb/Kbuild.src`（x86 手写汇编只在 x86 目标编译）。最小 config 真源 `components/busybox/config.min`：`allnoconfig` + 逐条打开 + `silentoldconfig` 后再断言；开 `CONFIG_BUSYBOX`/`FEATURE_VERSION`（`busybox sh` 与 `--version` 需要）、`SH_IS_ASH` + `ASH`、9 个 applet、`STATIC`；关 PAM/行编辑。构建入口 `make build-busybox`（`tools/linux/build_busybox.py`）：生成 CC wrapper（`-nostdinc` + musl 源树 include；最终链接显式 `crt1.o`+`libc.a`）、`STRIP=llvm-strip`、`ARCH=dadao`、`SOURCE_DATE_EPOCH` = 锁定 commit 时间 ⇒ clean 重建哈希逐位一致。**返工（reviewer 第 1 轮 Needs Revision）**：配置复用改**双向**（产物目录记录生成时的受管符号集，`config.min` 删/加符号都触发重生成；`build_busybox.py --check-config` 可查）；证据脚本取被检命令 `rc` 不再经管道（此前 C0/C2/C3 吞码 ⇒ 构建脚本坏死仍全绿）、C8 期望改由 `config.min` 现场派生并补 `applets.txt`↔`--list` 与任务书约定集两条断言、`--inject` 由 2 路扩到 **4 路**（新增「删真源符号」与「打坏构建脚本」）。用户 2026-11-18 裁定（原话「busybox：1、认可；2、用官方源」）：官方站 `repository` 认可，并登记 `[[component.source]]`（name=official）。**实测**：产物 `.work/build/busybox/busybox` 311408 B、sha256 `31ee37c4…`、`ELF64/MSB/0xDA0/ET_EXEC`、无 `PT_INTERP`/`PT_DYNAMIC`；`qemu-dadao` 下 `--version` = `BusyBox v1.38.0 (…)`、`--list` = `ash cat cp echo grep ls mkdir mv ps rm sh`、`echo/mkdir/ls/sh -c/grep` rc=0。
  - 执行者：engineer

## M18

- **2026-11-22 `m18-linux-001`**
  - 摘要：**`config.min` 增加 `CONFIG_KILL`**（applet 由 11 增至 12）；新增补丁 `shell/ash.c.patch`：K6 首版无作业控制，ash 的 `wait4` 同步等待即可，因此不安装 `SIGCHLD` 处理函数（设 `SIG_DFL`，不自动回收）。`ASH_JOB_CONTROL` 仍关，ash 的 `kill` 内建不可用；验收「shell 向子进程投递 `SIGTERM`/`SIGINT`」用外部 `/bin/kill`。applet 链接清单由 `applets.txt` 派生，`make_initramfs.py` 同步多建 `bin/kill -> busybox`。
  - 执行者：engineer

## M20

- **2026-11-30 `m20-infra-010`**
  - 摘要：**busybox 改为「defconfig 基线 + 逐条确认」的全量 applet 构建**（`ISS-left-028` 用户裁定「能开的 applet 全开、做比较完整的文件系统」）。`config.min` 现显式列出每个 applet（基线之上补开 `ar`/`uncompress`/`tune2fs`/`devfsd`/`inotifyd`/`rfkill`/`netcat`/`minips`/flash 工具等），applet 总数由 `applets.txt` 现场派生；保留 `CONFIG_STATIC`、`ash`/`SH_IS_ASH`、`kill` 与既有双向判定（`.dadao-busybox-fragment`，added/removed 都算变更，`--check-config`）。关闭项逐条给理由：`tc`（锁定内核 uapi 已无 CBQ 常量）、SELinux applet（需 libselinux）、行编辑、作业控制（与 `shell/ash.c.patch` 的同步 `wait4`/`SIG_DFL` 冲突）、PAM。构建脚本改为 `make defconfig` 基线；编译头改为 musl 公开头 + 锁定内核 `headers_install` uapi + `-D__linux__`（musl 内部头的 `hidden` 宏会吞掉 `mkfs_vfat` 的 `uint32_t hidden` 字段）；stamp 纳入 uapi 树内容。实测：`make build-busybox` rc=0，`.work/build/busybox/busybox` 2,099,576 B（原 313,824 B），`qemu-dadao` 下 `--version`/`--list`/`sh -c`/`ls`/`ps` rc=0；注入（删一个 applet）⇒ `--check-config` 报 removed 且 rc=1，`cp`+md5 还原后回绿。
  - 执行者：engineer

- **2026-12-03 `m20-linux-011`**
  - 摘要：**恢复 ash 的 `SIGCHLD` 处理函数（`ISS-m20-512`）**。`shell/ash.c.patch` 不再把 `SIGCHLD` 设为 `SIG_DFL`：`wait` 内建对后台 job 用 `waitpid(WNOHANG)` + `sigsuspend`，`SIG_DFL` 被内核忽略后父 shell 永不被唤醒（`sh -c 'true & wait'` 确定性挂死）。信令帧往返自 m14-linux-027 起可用；实测同一 K6 镜像 `true & wait` 5/5 输出 `wait-any-rc=0`，注入回退 `SIG_DFL` ⇒ 挂死。`ASH_JOB_CONTROL` 仍关闭。
  - 执行者：engineer

## M23

- **2026-12-10 `m23-infra-004`**
  - 摘要：**补丁树与 `config.min` 从 `components/busybox` 原样迁入 `userland/busybox`**（`ADR-0071 D3`）：busybox 属镜像组装层，补丁/config 应与 rootfs 配方同处。文件逐字节不变（`patches/`、`series`、`config.min`、README、本台账 md5 迁移前后一致）；manifest 的 `patch_dir`/`patch_series` 改指 `userland/busybox`，`tools/linux/build_busybox.py` 的 fragment 路径与各注释引用同步，`components/.manifests.toml` 移除 `busybox` 子目录。管理机制不变（同一套 `apply_series`/`make_patch`/`check_patch_tree`）。
  - 执行者：engineer

- **2026-12-11 `m23-userland-009`**
  - 摘要：**busybox 构建入口迁入 `userland/busybox/build.py`**（`ADR-0071 D3` 勘误，用户 2026-12-11 裁定）：构建入口原在 `tools/linux/`，与本目录的补丁树/config 分处两地；迁入后与补丁/config 同处。文件路径深度不变（`Path(__file__).parents[2]` 仍解析到仓库根），构建参数/config 生成/产物布局/`--check-config` 判据全部不变；生成的 CC wrapper 标记串、Makefile 目标与帮助、`tools/linux/boot_busybox.py`、`tests/unit/linux/check_k6.py`、`tests/ee-system/system_lib.py`、`userland/images/{minifs,rootfs}` 的导入与注释引用同步改指新路径。
  - 执行者：engineer

- **2026-12-15 `m23-userland-010`**
  - 摘要：**busybox 开启交互式 shell（行编辑 + 补全 + 作业控制）**。`config.min` 打开 `FEATURE_EDITING`/`FEATURE_TAB_COMPLETION`/`ASH_JOB_CONTROL`/`HUSH_JOB`（`=y`），并显式关 `FEATURE_EDITING_SAVEHISTORY`（实测 minifs 的 `/` 可写且 init 环境 `HOME=/`，defconfig 默认 `SAVEHISTORY=y` 会生成 `/.ash_history`；关闭后 `HISTFILE` 不设、内存历史仍默认 200 条）；`build.py` 的 `FORBIDDEN` 只余 `CONFIG_PAM`；`shell/ash.c.patch`：该 `SIGCHLD` 说明注释为基线既有（上游 `init()` 已调用 `setsignal(SIGCHLD)`），本任务未改该补丁（与基线逐字节相同），作业控制下同样必需；README 关闭项理由/已知边界同步。实测 `make build-busybox` rc=0，产物 2,128,176 B、sha256 `f753d619eb415a2a485f516cfc0feb3eb43fca9e61b8710d9032795bbbe4543c`；新增 pty 交互门控 `kernel/tests/unit/linux/check_k6_interactive.py`（`make check-linux-k6-interactive`，28/28），覆盖历史/补全/行内编辑/`^C`/`^Z`+jobs+bg/fg+`kill %1`/`&`+jobs+wait，注入 `FEATURE_EDITING=n`/`ASH_JOB_CONTROL=n` 均红、`cp`+md5 还原回绿。
  - 执行者：engineer
