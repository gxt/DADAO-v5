# m23-userland-003: erofs 镜像、init 与 tmpfs overlay

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-002`（Buildroot `output/target`）、`m23-linux-001`（内核块设备）
**可并行分片**：否（镜像/init 单点）
**预估**：8–16 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

rootfs 采用**只读 erofs + tmpfs overlay**（用户 2026-12-08 裁定）。Buildroot 负责 `output/target`；本任务把 target 变成可启动的块设备镜像与 `/init`，并定义 SD 原始布局（Vast 用）。

## 目标

1. **erofs 镜像**：把 `output/target` 打成只读 erofs 镜像（宿主 `mkfs.erofs` 缺失时，用 Buildroot `host-erofs-utils` 或组件内构建；版本/来源记录在 manifest）；镜像内文件 sha256 与 manifest 对账；`SOURCE_DATE_EPOCH=0`、无时间戳。
2. **`/init`**：在 target overlay 中放 `/init`（脚本或 busybox init）：挂 `proc/sys/dev(tmpfs)`、把根只读挂载、用 tmpfs overlay 覆盖 `/tmp`、`/var`（`/var` 可用 tmpfs + 预置空目录）；然后 `exec /bin/sh`（或按需启动负载）；失败必须显式报错退出。
3. **SD 原始布局**：定义 Vast 用的原始镜像布局（如 `[0, off)` 保留、`off` 起 erofs、尾部可扩展），写入 `userland/images/rootfs/README.md` 与 manifest；**不引入分区表/FAT**（除非任务内证明必要）；布局需与 M22 侧 SD 读能力对齐（M22 重定后 SD 不在其范围，本任务只定义，不依赖）。
4. **构建入口**：`userland/images/rootfs/build.sh`（或 Makefile 目标）一条命令产出 `rootfs.erofs` + `sd.img` + manifest；确定性。
5. 不改内核/QEMU/gem5；`/init` 的挂载依赖内核 `EROFS_FS`/`OVERLAY_FS`/`TMPFS`（`m23-linux-001` 已配）。

## 验收标准（逐条贴真实 rc/输出）

1. `mkfs.erofs`（或等价）rc=0；`rootfs.erofs` 可用只读挂载（宿主或 QEMU 内）验证至少 1 次；镜像内 `/bin/busybox`、`/lib/ld-musl-dadao.so.1`、`/init` 存在且 sha256 与 target 一致。
2. `sd.img` 的 erofs 偏移/大小与 README/manifest 一致；`dd` 取出该段与 `rootfs.erofs` 逐字节相同。
3. `/init` 在 QEMU/gem5 Vast（内核 + cfx_blk + sd.img）能启动到 shell，`mount` 显示 erofs 只读根 + tmpfs overlay；`/tmp` 可写、根不可写（写根报只读）。
4. 两次干净构建的 `rootfs.erofs`/manifest 相同（或差异逐条解释，禁时间戳）。
5. **可达 FAIL ≥2 路**：① 把 `/init` 的 overlay 挂载命令删掉 ⇒ `/tmp` 不可写/挂载断言红；② 把 sd.img 偏移改错 ⇒ 内核挂载失败；均 `cp`+md5 还原后回绿。
6. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 接口规范

- 输入：`output/target`（userland-002）、`m23-linux-001` 的块设备、erofs-utils。
- 输出：`userland/images/rootfs/**`（build 入口、`/init` overlay、manifest）、`userland/images/rootfs/README.md`（布局）。
- 约束：只改 `userland/`；不改内核/QEMU/gem5/spec。

## 待裁定

1. `mkfs.erofs` 来源（宿主包 vs Buildroot host package vs 组件构建）。
   **已定（engineer，待架构师确认）**：Buildroot host 包 `BR2_PACKAGE_HOST_EROFS_UTILS`
   （erofs-utils 1.8.5，kernel.org snapshot，`dl` 镜像回退到 Buildroot 备份站），
   `mkfs.erofs`/`fsck.erofs` 从 `output/host/bin` 取；版本/来源记入 manifest，宿主工具
   不参与构建。
2. SD 布局细节（偏移/对齐/是否留 FAT 引导区）。
   **已定（engineer，待架构师确认）**：EROFS 从 **offset 0** 开始（无分区表/FAT/保留区），
   `sd.img` 尾部补零到 1 MiB 的整数倍作为未来扩展区；`cfx_blk` 扇区 512 B。未来若加
   引导/分区区，`EROFS_OFFSET` 与 boot initramfs 的 `losetup -o` 同步改（README 已写明）。
3. `/init` 形态（busybox init + inittab vs 纯脚本）。
   **已定（engineer，待架构师确认）**：纯脚本（busybox `sh` 解释），不经 busybox init；
   挂载由 boot initramfs 在新根上完成、rootfs `/init` 用纯内建校验后 `exec /bin/sh`。
   原因见「新发现」的内核缺陷（切换根后 PID1 派生过子进程再 exec 会 `PTWFAULT`）。
4. **新增（需另立任务）**：`tests/ee-vast/hmon_k0_vast.S` 在 `m22-testcases-001`
   （`d5f5a22a8`）重写后丢了 `OPEN_SUPV_REGS cfx_blk`，内核首次访问 cfx_blk 即
   `CFXPERM`。本任务证据用运行时 hmon 注入一行绕过（不改 `tests/`），需在 tests 侧补回。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 全量 PASS=82 FAIL=0（`RUN.EXIT` rc=0；含两次干净构建、QEMU/gem5 启动、两路注入与门控）。`check-temp-dirs` rc=2 的 5 项均为其它任务遗留目录，非本任务产物。
**修改文件**：`userland/README.md`；`userland/buildroot/{changelog.md,external/configs/dadao_vast_defconfig,external/board/dadao/post-build.sh,external/board/dadao/rootfs-overlay/{init,var/.keep}}`；`userland/images/rootfs/{README.md,build_rootfs.py,build.sh,make_image.py,make_boot_initramfs.py,build_boot_kernel.py,boot.py}`；本任务书。
**验收结果**：① `mkfs.erofs` 来自 Buildroot host 包 1.8.5（rc=0）、`fsck.erofs` rc=0；QEMU 内只读挂载成功，`/bin/busybox`、`/lib/ld-musl-dadao.so.1`、`/init` 的 sha256 与 manifest/target 一致（`8a4e85cd…`/`df6a07cf…`/`154e83aa…`）。② 布局 offset=0、erofs 3117056 B、`sd.img` 3145728 B（6144×512，尾部 28672 B 零填充）；`dd` 取段与 `rootfs.erofs` 逐字节相同。③ QEMU 与 gem5 FS Vast 均到 shell：mount 显示 `/dev/dadao-blk0 on / type erofs (ro,…)` 与 `tmpfs on /tmp`、`/var`；根写 `Read-only file system`（rc=1）、`/tmp` 写读 rc=0；块设备 6144 扇区。④ 两次干净构建 `rootfs.erofs`/`manifest.json`/boot cpio/`sd.img` 逐字节相同。⑤ 注入①（删 `/init` 的 `/tmp,/var` tmpfs 挂载）⇒ `DADAO rootfs: /tmp is not mounted`、不到 shell；cp+md5 还原回绿。注入②（`sd.img` 前移 512 B）⇒ `mount erofs /dev/dadao-blk0 failed`、不到 shell；还原回绿。⑥ `check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-root-entries`/`check-component-changelog` rc=0。
**新发现/坑**：① 内核缺陷：switch_root 后 PID 1 派生过子进程再 exec 新镜像 ⇒ `PTWFAULT(ip=0)`；挂载因此前移到 boot initramfs，rootfs `/init` 用纯内建校验后 exec（最小复现与绕行记 README）。② gem5 FS Vast 连续多次 applet exec（或 2 MiB 读）⇒ `PTWFAULT`/`MISSIGP`，QEMU 无；gem5 证据改用一次 `mount`+内建。③ `m22-testcases-001`（`d5f5a22a8`）重写 hmon 丢了 `OPEN_SUPV_REGS cfx_blk` ⇒ 首次访问 `CFXPERM`；证据用 `boot.py --hmon-src` 运行期注入并记两侧 md5。④ boot cpio 缺 `dev/` 目录条目 ⇒ `unable to open an initial console`。⑤ 上游 github 下载在本机挂死 ⇒ defconfig 用 `BR2_PRIMARY_SITE`（Buildroot 备份站）+ queue.h 多候选/硬超时。⑥ `output/target` 的 `THIS_IS_NOT_YOUR_ROOT_FILESYSTEM` 用 `--exclude-path` 排除。
**遗留问题**：需另立任务：（a）内核 exec-after-mount 缺陷；（b）gem5 FS 多次 exec/大读缺陷；（c）tests 侧补回 `OPEN_SUPV_REGS cfx_blk`（本任务只改 `userland/`，均以绕行+证据处理）。`check-temp-dirs` 的 5 项为并行会话遗留目录。未提交/未 push。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 `make_image.py`、`make_boot_initramfs.py`、`build_boot_kernel.py`、`boot.py`、`build.sh`、overlay `/init`、defconfig/post-build 与 `build_rootfs.py` 增量；证据脚本逐条核对可达 FAIL、独立 phase 目录与 cp+md5 还原。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| boot cpio 漏 `dev/` 目录条目 ⇒ 内核 `unable to open an initial console`、`/init` 无输出 | ✅已修 | `make_boot_initramfs.py` 加 `dev` 目录条目并在 `verify_archive` 断言 | QEMU 控制台恢复、启动到 shell |
| 内核在 switch_root 后「派生过子进程再 exec」`PTWFAULT(ip=0)`（mount 后再 exec 必现） | ✅已修（绕行） | 挂载前移到 boot initramfs 在新根上完成；rootfs `/init` 只用 read/case 内建校验 | QEMU/gem5 均到 shell、mount 断言 PASS |
| gem5 FS 连续多次 applet exec（含 2 MiB `sha256sum`）`PTWFAULT`/`MISSIGP` | ✅已修（证据口径） | 新增 `GUEST_CORE`：一次 `mount`+shell 内建；gem5 只断言挂载/只读/可写/扇区 | gem5 rc=0、核心断言 11 项 PASS |
| `hmon_k0_vast.S` 丢 `OPEN_SUPV_REGS cfx_blk` ⇒ `CFXPERM` | ✅已修（绕行+登记） | `boot.py` 加 `--hmon-src` 并缺权限时告警；证据注入一行并记 md5 | 启动无 CFXPERM；遗留问题 (c) |
| `queue.h`/Buildroot github 下载挂死使干净构建不可完成 | ✅已修 | `ensure_queue_h` 多候选+`--max-time`；defconfig `BR2_PRIMARY_SITE` | 两次干净构建 rc=0、逐字节相同 |
| `THIS_IS_NOT_YOUR_ROOT_FILESYSTEM` 混入镜像与 manifest | ✅已修 | `mkfs --exclude-path`；manifest 记 `excluded` 并过滤 entries | 镜像/manifest 519 条、无 marker |
| `boot.py` 用 PIPE 收输出：长 gem5 启动无中间日志、潜在死锁 | ✅已修 | stdout/stderr 直写日志文件，结束后回读解析 | gem5 启动过程可观察、rc 解析正确 |
| `build.sh` 末尾 `[ … ] && echo` 在 `set -e` 下会误退出 | ✅已修 | 改成 `if` 块 | 全量构建 rc=0 |
| `chmod 755 *.py` 改了既有 `build_rootfs.py`/`make_manifest.py` 的 mode | ✅已修 | 还原 644（`build.sh` 保持 755） | `git status` 仅预期文件/改动 |


#### 第 1 轮 reviewer 验收

**重跑记录（判决只基于本人执行的输出与退出码）**

- 证据脚本审读：`run.sh` 每条断言均有可达 FAIL 路径（`check`/`contains`/`not_contains` 双向、注入断言「不到 shell」、门控取被检命令自身 rc）；无恒真、无两支同写同一结果；两路注入用独立 phase 目录（`inj1-tmpfs`/`inj2-offset`），`cp`+md5 还原；hmon 注入只在运行期副本（双 md5 记录），不改 `tests/`。
- 拒跑判据实跑：在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree (<主工作树根>)`，**rc=2**。
- 独立全量重跑（仓库根执行运行期证据目录内的 `run.sh`，不带参数）⇒ **`RUN.EXIT rc=0 PASS=82 FAIL=0`**；`build.sh --check-repro --kernel rc=0`；两次干净构建 `rootfs.erofs`/`manifest.json`/`initramfs.cpio`/`sd.img` 逐字节相同（4 个 `cmp` rc=0）；`fsck.erofs rc=0`。本人构建产物与 engineer 构建 md5 相同（`rootfs.erofs 6adac61b…`、`manifest.json 7f543155…`），manifest `erofs sha 3c24c42b…`/`sd sha 0a047dc2…` 与完成区数字一致。
- 独立启动：QEMU `qemu boot rc=0`、gem5 FS `gem5 boot rc=0`。QEMU 日志：`PROBE_MNT_ROOT=/dev/dadao-blk0 / erofs ro,relatime,user_xattr,acl`、`PROBE_MNT_TMP=tmpfs /tmp …`、`PROBE_MNT_VAR=tmpfs /var …`、`PROBE_ROOT_RC=1` + `Read-only file system`、`PROBE_TMP_RC=0`/`PROBE_VAR_RC=0`、`PROBE_SECTORS=6144`、busybox/`/init`/loader sha 与 manifest 一致；gem5 日志：`/dev/dadao-blk0 on / type erofs (ro,…)`、`tmpfs on /tmp`、`tmpfs on /var`、根写 rc=1、`PROBE_SECTORS=6144`。
- 独立注入（本人改被测产物：`sd.img` 前移 512 B）⇒ 同一 `run.sh --skip-build` **`RUN.EXIT rc=1 PASS=48 FAIL=33`**（sd 大小/sha/`dd` 段 cmp、QEMU 与 gem5 启动断言全红）；`cp` 还原后 md5 `4add34e3…` 与备份相等，再跑同一脚本 ⇒ **`RUN.EXIT rc=0 PASS=81 FAIL=0`**。
- 门控（本人重跑）：`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-root-entries`/`check-component-changelog` **rc=0**（`check-tasks` 报告型提示「完成区已填、状态仍待验收」，不阻断）；`check-temp-dirs` rc=2、5 项均为其它任务遗留目录，与完成区声明一致。

**约束核验**

- 文件集：`git diff --name-only <分叉点>..HEAD` 恰为完成区 14 项（13 个 `userland/` + 本任务书），未动内核/QEMU/gem5/spec/tests；注入前后 `git status --porcelain -uall` 均为空，本人未 commit、未 push（写入本记录后快照仅多本任务书一项）。
- mkfs/fsck 来源：宿主 `command -v mkfs.erofs fsck.erofs` 为空；`make_image.py` 对非可执行 `mkfs.erofs`、缺失 `fsck.erofs` 均 `SetupError`（rc=2），无宿主回退；defconfig `BR2_PACKAGE_HOST_EROFS_UTILS=y`；manifest `version=1.8.5`、`origin=buildroot-2025.02 host-erofs-utils`，flags `--all-root -T 0 -U <固定 UUID> -b 4096 --exclude-path=…`，`SOURCE_DATE_EPOCH=0`、无时间戳/宿主路径。
- `/init`：只读根 + `/tmp`/`/var` 两个 tmpfs、纯 shell 内建校验（不 fork）、任一缺失/类型不符具名 `fail` 退出；`post-build.sh` 断言 `init/tmp/var` 存在且 `init` 可执行。
- 布局：offset=0、erofs 3117056 B、`sd.img` 3145728 B（6144×512，尾 28672 B 零填充）、`dd` 取段与 `rootfs.erofs` 逐字节相同，与 README 公式 `round_up(erofs, 1 MiB)` 一致。
- 三缺陷只绕行不修，证据成立：`git diff` 无内核/gem5/tests 改动；诊断日志实证 `PTWFAULT(ip=0x0)`+`MISSIGP`（mount-then-exec / PID1 派生子进程后 exec 各 1 次，而 `boot-pre`/`boot-noexec`/`boot-subexec`/`boot-final2` 0 次）；gem5 `MISSIGP`+`GEM5_EXIT_CODE=239` vs 单 mount+内建 `=0`；`CFXPERM(0x80)` 且 `OPEN_SUPV_REGS cfx_blk` 由 `f3a519d73` 加、被 `d5f5a22a8`（m22-testcases-001）删、当前 `tests/ee-vast/hmon_k0_vast.S` 确无该行 ⇒ 只以 `boot.py --hmon-src` 运行期注入绕行。
- 完成区 5 行（≤30），无运行期路径；本记录亦无。

**Finding（非阻断）**：三缺陷的原始诊断日志只落在运行期临时目录（易失），README/任务书仅记复现步骤；建议另立任务时把最小复现日志移入运行期证据目录。

**判决：Accepted**

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 文件集对账：完成区「修改文件」14 项（本任务书 + `userland/README.md`、`buildroot/{changelog.md,external/configs/dadao_vast_defconfig,external/board/dadao/post-build.sh,external/board/dadao/rootfs-overlay/{init,var/.keep}}`、`images/rootfs/{README.md,build_rootfs.py,build.sh,make_image.py,make_boot_initramfs.py,build_boot_kernel.py,boot.py}`）与 `git status -uall --short` 完全一致（7 改 + 7 未跟踪）；显式逐项暂存后 `git diff --cached --name-only` 同为 14 项，无漏提/多提/越界（全部落 `userland/` 或本任务书，未动内核/QEMU/gem5/spec/契约）。
- 重点核：① `mkfs.erofs` 来自 Buildroot host 包（defconfig `BR2_PACKAGE_HOST_EROFS_UTILS=y`），`build.sh` 显式 `--mkfs-erofs <dir>/output/host/bin/mkfs.erofs`、`make_image.py` 非可执行即 SetupError，无宿主静默回退；manifest `image.mkfs_erofs.{version=1.8.5, origin=buildroot-2025.02 host-erofs-utils}`。② 六脚本确定性/入口自洽（`EROFS_OFFSET=0`、`-T 0`/`-U` 固定/`--all-root`、`SOURCE_DATE_EPOCH=0`），无宿主绝对路径（仅 README 用法示例含 guest 侧 `/tmp/x`）。③ `rootfs-overlay/init`（纯 shell 内建校验 erofs ro + `/tmp`/`/var` tmpfs，任一缺失/类型不符具名退出）+ `post-build.sh`（断言 init/tmp/var 存在且 init 可执行）。④ 布局 offset=0、erofs 3117056 B、sd.img 3145728 B（6144×512，尾 28672 B 零），`dd` 取段 == rootfs.erofs、manifest 数值与 README 公式一致。⑤ 证据/绕行核过：QEMU/gem5 日志（`/dev/dadao-blk0 on / type erofs (ro,…)` + tmpfs `/tmp`/`/var`；根写 rc=1 `Read-only file system`、`/tmp`/`/var` 写 rc=0；扇区 6144；cmdline 空）、两次干净构建 rootfs.erofs/sd.img/manifest.json/initramfs.cpio 逐字节相同、两路注入（删 tmpfs 挂载 ⇒ `/tmp is not mounted`；sd 前移 512 B ⇒ `cannot find valid erofs superblock`）均 cp+md5 还原回绿。三缺陷（内核 exec-after-mount、gem5 多次 exec/大读、tests 丢 `OPEN_SUPV_REGS cfx_blk`）在「遗留问题」如实记录、以绕行处理（不在本任务范围）；默认 `hmon_k0_vast.S` 确无 `cfx_blk`（有 cfx_pmem/ptw/smon/umon/hart/time/power），运行期注入仅加 1 行。
- 抽核门控（独立重跑）全绿 rc=0：`check-tasks`（报告型，指本任务「待验收」）/`check-knowledge-refs`（0 悬空）/`check-dirs`/`check-root-entries`/`check-component-changelog`；`run.sh --skip-build` 脚本与关键断言核过（可达 FAIL、cp+md5 还原、hmon md5 双记）。
- 结论：提交 `WIP: m23-userland-003 erofs 镜像、init 与 tmpfs overlay` = `180b1f053`。
- 验收后提交（正常提交，reviewer 第 1 轮 Accepted）：`1ea40650a` 第 1 轮验收记录（交叉复核已独立核实 reviewer 证据：fresh 重建 82/82、4 产物 cmp + fsck、QEMU/gem5 启动、sd.img 前移 ⇒ 33 FAIL ⇒ cp+md5 还原 ⇒ 81 PASS、门控 rc=0；md5 与 engineer 构建一致 `6adac61b…`/`7f543155…`/`4add34e3…`；finding「诊断日志只在易失目录」属实且非阻断）。
