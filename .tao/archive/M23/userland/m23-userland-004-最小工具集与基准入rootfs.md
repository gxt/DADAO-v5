# m23-userland-004: 最小工具集与可再分发基准入 rootfs

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-003`（erofs + overlay + SD 布局）、`m23-integ-001`（`make check-userland`）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

用户 2026-12-10 要求 rootfs 带真实构建工具（至少 make），并用**可自由再分发**的负载替代 SPEC。当前 target 仅 3.2 MB（busybox + musl + coremark/embench/自建 C/C++）。SPEC 后置；ssh/sshd 本轮不做（用户 2026-12-10 裁定）。

## 目标

1. `dadao_vast_defconfig` 增加：`BR2_PACKAGE_MAKE`、`BR2_PACKAGE_BASH`、`BR2_PACKAGE_COREUTILS`、`BR2_PACKAGE_UTIL_LINUX`、`BR2_PACKAGE_FILE`、`BR2_PACKAGE_WHICH`、`BR2_PACKAGE_TAR`、`BR2_PACKAGE_GZIP`、`BR2_PACKAGE_XZ`、`BR2_PACKAGE_ZSTD`，以及可再分发基准 `BR2_PACKAGE_DHRYSTONE`、`BR2_PACKAGE_WHETSTONE`、`BR2_PACKAGE_LMBENCH`、`BR2_PACKAGE_COREMARK_PRO`、`BR2_PACKAGE_STRESS_NG`。
2. 重建 rootfs（erofs + sd.img + manifest），记录 target 体积变化；保持**只读 erofs + `/tmp`、`/var` tmpfs**，不引入 ssh/网络设备。
3. 在 QEMU user、QEMU Vast、gem5 FS 各抽验至少 1 个新负载；`make check-userland` 保持绿。

## 验收标准（逐条贴真实 rc/输出）

1. defconfig 实测包含上述符号；`.config` 与 target 文件对应（`make --version`、`bash --version`、`tar --version`、`file --version` 等）。
2. 新基准至少各跑 1 次 rc=0（dhrystone / whetstone / lmbench / coremark-pro / stress-ng 抽验可执行性；完整跑批不要求）。
3. rootfs 重建 rc=0；`manifest.json` 与 target 对账 0 differing；`sd.img[0:erofs]` 与 `rootfs.erofs` 逐字节相同；记录新体积。
4. `make check-userland` PASS/FAIL/SKIP 与改动前基线对比（FAIL=0；新增用例可加）。
5. **可达 FAIL ≥1**：从 defconfig 删 `BR2_PACKAGE_MAKE` ⇒ 重建后 target 无 `make`、断言红；还原（`cp`+md5）后回绿。
6. `check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-patch-tree` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`、`userland/images/rootfs/**`（如需）、`tests/`（如需增用例）与本任务书；不改内核/QEMU/gem5/spec/契约；不 commit、不 push。
- 临时目录 `/tmp/opencode/m23-userland-004/`；构建用后台并留 `*_EXIT`。

## 完成区

**测试结果**：rootfs 重建 rc=0；target 71,088,860 B、`rootfs.erofs` 71,303,168 B（旧 3,117,056 B）、`sd.img` 71,303,168 B、manifest 2,571 条；manifest 与 target 0 differing；`sd.img[0:erofs_bytes]` 与 `rootfs.erofs` 逐字节相同。`build.sh --check-repro` **rc=0**：`rootfs.erofs`/`manifest.json`/`initramfs.cpio` 三对 `cmp` 均 rc=0（第二棵干净构建树，运行期目录）；erofs 内嵌宿主绝对构建路径 **81→0**（`/usr/bin/core` 等由 coremark-pro 产出，`-ffile-prefix-map`/`-fdebug-prefix-map` 映射；残留 1 处 clang 版本串属工具链 provenance）。qemu-user：make/bash/tar/file/gzip/xz/zstd `--version` 全 rc=0；dhrystone、whetstone、lat_syscall（lmbench）、cjpeg-rose7-preset（coremark-pro）、stress-ng 各 rc=0。QEMU user、QEMU Vast、gem5 FS 各跑 dhrystone rc=0。`make check-userland` PASS=104 FAIL=0 SKIP=1（与基线相同）。运行期证据目录内 `run.sh`：默认段（含 gem5）PASS=76 FAIL=0；`--inject` 段（**重建全新注入子树后**）PASS=12 FAIL=0（删 `BR2_PACKAGE_MAKE` → 重建后 target 无 make、断言红；`cp`+md5 还原 → 重建回绿，defconfig md5 `905f6de2…`）。
**修改文件**：`userland/buildroot/external/configs/dadao_vast_defconfig`、`userland/buildroot/toolchain/cc-wrapper.sh.in`、`userland/buildroot/{README.md,changelog.md,series}`、`userland/images/rootfs/{README.md,build_rootfs.py}`；新增 `userland/buildroot/patches/` 17 条（`Config.in`、`arch/Config.in`、`coremark-pro/coremark-pro.mk`、`file/{file.mk,0002-…}`、`libtirpc/{0003-…,libtirpc.mk}`、`lmbench/lmbench.mk`、`perl/perl.mk`、`pkg-autotools.mk`、`python3/{Config.in,python3.mk}`、`stress-ng/{0001-…,stress-ng.mk}`、`xz/{xz.mk,0002-…}`、`support/gnuconfig/config.sub`）；本任务书。
**验收结果**：`build.sh` rc=0；`build.sh --check-repro` rc=0（三对 `cmp` rc=0）；`check-userland` PASS=104 FAIL=0 SKIP=1、rc=0；`run.sh` 默认/注入两段 rc=0（上）。门控：`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog`/`check-index-blobs` 全 rc=0；`check-patch-tree` 用私有源根 rc=0（buildroot 17 patch，0 problem）。默认源根 `check-patch-tree`/`check-source-state` rc=2：共享 Buildroot 源树仍是旧补丁集，属合并期 `replay_source.sh buildroot` 待办（见遗留）。
**新发现/坑**：① Buildroot toolchain-wrapper 以分离两参数传 `--sysroot <path>`，且包库装在 staging `usr/lib`；wrapper 原只认 `--sysroot=` 且只搜 `lib` ⇒ readline→ncurses 起即 `unable to find library`；② `UPDATE_CONFIG_HOOK` 之后 autoreconf 又用宿主 automake 的 `config.sub` 覆盖（tar 等失败）；③ ld.lld 拒绝 libtirpc 版本脚本未定义符号，静态 busybox 需 `libtirpc.a`；④ lmbench 前 ANSI C 隐式声明；⑤ DADAO LLVM 后端缺 log10/log2 libcall，stress-branch 的 label-as-value 在 PIE/非 PIE 下都撞 lld；⑥ `--check-repro` 多条根因：coremark-pro 绝对 `__FILE__`（`BR2_REPRODUCIBLE` 映射）、perl `Config*.pl` 的 `$(BASE_DIR)`/perlbug 日期、`fix-rpath` 的 patchelf 在 `.dynstr` 留与构建路径等长的 `X` 填充（file/xz 改绕开 libtool 链接）、`file` 未声明 zstd 依赖导致并行顺序决定 libmagic 特性、补丁集本地 commit 哈希经 `setlocalversion` 进入 perl `myuname`/os-release（入口固定 `BR2_VERSION_FULL=<锁 tag>`）；⑦ target 3.2 MB→71 MB，主要是 coremark-pro 选中的 target perl。
**遗留问题**：① LLVM 后端补 `log10/log2` libcall 后可撤 stress-ng 的 `-fno-builtin-log*`；② lld DADAO 动态重定位（PIE 本地 label ABS48、非 PIE copy reloc）未实现，`branch` stressor 暂退化为桩；③ 共享 Buildroot 源树需随合并 `replay_source.sh buildroot`，否则默认 `check-patch-tree` 红；④ erofs 残留 1 处 clang 版本串（`__VERSION__` 进入 `/usr/bin/coremark`），属工具链 provenance，未做进一步裁剪；⑤ 镜像 71 MB 若需瘦身，可把 coremark-pro 结果脚本的 perl 依赖拆出（后续任务）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：13 个改动文件（defconfig、wrapper、README/changelog/series、6 个新补丁、图像 README、任务书）。逐行核对：包符号与 Kconfig 依赖、wrapper 参数循环、补丁成因注释、文档与实测一致；未改内核/QEMU/gem5/spec/契约；无静默回退（构建/工具/产物缺失均非零退出）。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| whetstone 默认 LOOP=1000 在快机器上 `finisec-startsec<=0` 返回 1 | ✅已修 | 证据脚本传 LOOP=10000 | 同一 qemu-user 命令 rc=0、`Duration` ≥1 s |
| 版本/基准 marker 断言 expected 与 actual 文案不同（恒红） | ✅已修 | 新增 `check_text`（expected/actual 均为 contains/missing） | 默认段 76 条全 PASS |
| `target_bytes` 用 `stat()` 跟随符号链接，报 968 MB 虚高 | ✅已修 | 改 `lstat()` 且排除 symlink | 现报 71,101,437 B，与 `du -sb` 一致 |
| default 模式退出时也触发 inject 的 trap 恢复 defconfig（噪音/误写） | ✅已修 | trap 只在 `MODE=inject` 时安装 | 默认段无 restore 行；inject 段仍打印恢复 |
| stress-ng 注释拼接把 `STRESS_NG_CFLAGS` 吞进注释，log10 崩溃复现 | ✅已修 | 修正 `.mk` 注释换行并重建 | stress-logmath.o 编译通过、stress-ng rc=0 |
| 新增的 stress-branch 补丁文件 brace 不平衡，被 `check-patch-tree` 拒绝 | ✅已修 | 用 `diff -U5` 重新生成（4:4） | 私有源根 `check-patch-tree` rc=0 |
| Needs Revision 返工：`--check-repro` 红（coremark-pro 绝对路径、perlbug 日期、patchelf X 填充、file/zstd 探测顺序、perl myuname 的补丁集哈希）+ 注入子树陈旧 | ✅已修 | defconfig 开 `BR2_REPRODUCIBLE` 并放宽其 GCC 依赖；Coremark-pro `.size.log`/perl Config+perlbug 日期/perlthanks 去路径与时间；file/xz 绕开 libtool 直接链接；`FILE_DEPENDENCIES += zstd`；入口固定 `BR2_VERSION_FULL`；删除陈旧注入子树重建 | `--check-repro` rc=0，三对 `cmp` rc=0；erofs 宿主绝对构建路径 81→0；`run.sh --inject` PASS=12 FAIL=0 |

#### 第 1 轮 reviewer 验收

**重跑（仓库根执行；下列均为 reviewer 本人真实输出/退出码，不采信完成区转述）**
- 文件核：`git show --stat HEAD` = 13 项；`diff <(sort series) <(find patches -type f)` rc=0（11=11）；defconfig `^BR2_PACKAGE_` 21 行、15 新符号各 `=y`、`uniq -d` 空、`.config` 15/15=`y`；`git diff HEAD~1 HEAD --name-only` 仅本任务书 + `userland/**`（spec/契约/manifests/内核/QEMU/gem5 零改动）；`cc-wrapper.sh.in` 唯一消费方为构建入口。
- 门控：`check-patch-tree`（私有源根）rc=0「13 patch set(s), 529 patches OK」；默认源根 rc=2（完成区已记为合并期待办）；`check-component-changelog` rc=0（48 项）、`check-index-blobs` rc=0（388 OK/141 skip）、`check-tasks` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0。
- 产物：`rootfs.erofs` 71,274,496 B、`sd.img` 71,303,168 B、manifest 2,571 条；`sd[:71274496] == rootfs.erofs` True；`manifest_diff(build_manifest(target), image)` differing=0；target 71,101,437 B，其中 perl 40,327,905 B（`coremark-pro/Config.in` 有 `select BR2_PACKAGE_PERL`）⇒ 体积来源成立。
- QEMU user（直跑）：make/bash/tar/file `--version` 全 rc=0；dhrystone / whetstone / lat_syscall / cjpeg-rose7-preset / stress-ng 各 rc=0 且 marker 命中。
- 仓库根执行运行期证据目录内 `run.sh --with-gem5`：`== summary: PASS=76 FAIL=0 ==` rc=0（vast-qemu/gem5 `boot-rc=0`、`UL_END rc=0`、日志含 erofs 只读根 + tmpfs `/tmp`、`/var`）；在主工作树执行同一脚本 rc=2（拒绝运行，符合仓库根判据）。
- `make check-userland`：`check-userland: PASS=104 FAIL=0 SKIP=1` rc=0（= 001/006 基线，SKIP 为 vast-gem5/coremark）。
- 独立注入（reviewer 自行 `cp`+md5、独立构建树、清 target/stamp 后重建，非工程脚本）：删 `BR2_PACKAGE_MAKE` ⇒ `target_make=ABSENT`、qemu rc=1；同脚本默认段 `red_pass=69 red_fail=7` rc=1（含 `target/make missing`、`version/make missing binary`、manifest 11 differing）；`cp` 还原 md5 == 注入前；重建 rc=0、make 回归、qemu rc=0；`git status -uall` 空、defconfig/wrapper/series 三文件 md5 与开工快照逐条相等。
- 运行期证据目录内 `run.sh --inject`：**默认位置重跑 `PASS=7 FAIL=3` rc=1**（`inject/build-rc`、`inject/rebuild-rc`=1、`restored-target-make missing`）；改用全新证据目录重跑同一脚本 ⇒ `PASS=12 FAIL=0` rc=0（完成区数字本身可复现）。根因（已定位）：默认位置注入子树的 buildroot 补丁集提交 tree `11fbda9f` 落后于现行补丁集（共享树 tree `f06da53e`，`apply_series` rc=0「already applied」、注入子树 rc=1「refusing to apply」），该子树建于补丁集最后改写（01:54）之前 ⇒ 陈旧子树不自愈。

**阻断 finding（须处置后才可合入）**
- `build.sh --check-repro`（README 记载的可再分发性检查）**实跑 rc=1**：`build.sh: FAIL: rootfs.erofs differs between clean builds`（`build_rootfs.py --check-repro` 同判据亦 rc=1，`manifests differ at usr/bin/core … usr/lib/libform…` 20 条，全属本任务新增包）。根因（本次运行内实测、与工具链无关）：`usr/bin/core` 内嵌绝对构建路径，第一棵树 60 处 `…/rootfs/output/build/…`、第二棵 60 处 `…/rootfs-repro/output/build/…` ⇒ 两镜像必不同；另 `usr/bin/perlbug` 的 `$patchlevel_date` 取构建时刻。基线 003 审阅记录 `--check-repro rc=0` ⇒ 本任务引入回归。附带：出厂 `rootfs.erofs` 内嵌宿主绝对构建路径 81 处（`strings | grep -c` 含 `/.work/build/`），与「可再分发」定位相悖。要求：修复（路径映射/时间戳确定化）或由 architect 裁定拆后续任务并登记 KNOWN-RED + issue，回写完成区/遗留；同时刷新或删除陈旧注入子树使默认位置 `run.sh --inject` 可复现。
- 环境披露：审查期间并行会话更换工具链（`clang --version` 串出现三个不同 commit、`clang` mtime 03:07）⇒ 上表 20 条差异中部分可能跨编译器；路径内嵌与 perlbug 时间戳两项与工具链无关，且未做双清树全量复跑（约 30 min）。

**非阻断 findings（architect 收尾改）**
- `userland/buildroot/README.md` 目录表仍写「当前 5 条」（`series` 实为 11 条）；architect 提交审计「pkg-autotools 仅加 1 行」实为 1 行 make + 5 行注释。
- `pkg-autotools.mk.patch` 落点在 `ifeq ($(2)_AUTORECONF,YES)` 内（+1 行 `PRE_CONFIGURE_HOOKS += UPDATE_CONFIG_HOOK`，`CONFIG_UPDATE` 幂等拷 buildroot 自带 gnuconfig）；影响面 = 本 Buildroot 树内 `*_AUTORECONF=YES` 包（含 host 包），把 autoreconf 覆盖回 buildroot 版 `config.sub`，无跨仓影响。
- `run.sh` 默认段 `if [[ $name == make || $name == bash ]]` 两分支相同（死分支，无恒真）；注入段用独立 `inj/` 目录与独立构建树，未复用默认段产物 ✓。

**判决：Needs Revision** —— 验收 1–6 与全部硬约束在我重跑下均通过，但 `build.sh --check-repro` 由绿转红（门控/退出码类阻断）+ 证据注入子树陈旧致默认位置注入段 rc=1；本记录写入后 `git status` 仅本任务书一条 modified（审阅记录写入所致），其余与开工快照一致。

#### 提交审计（architect，2026-12-11）

**档位**：`WIP:`（状态「待验收」，reviewer 尚未验收）。

**文件集对账**：`git status -uall --short` 共 13 项，与完成区「修改文件」逐项一致——任务书 + `userland/buildroot/{README.md,changelog.md,series,external/configs/dadao_vast_defconfig,toolchain/cc-wrapper.sh.in}`（5 改）+ `userland/images/rootfs/README.md`（1 改）+ 新补丁 6（libtirpc/0003-…patch、libtirpc/libtirpc.mk、lmbench/lmbench.mk、pkg-autotools.mk、stress-ng/0001-…patch、stress-ng/stress-ng.mk）。无漏提/多提/越界。

**重点核**：
- defconfig 15 包符号全 `=y`（make/bash/coreutils/util-linux/file/which/tar/gzip/xz/zstd/dhrystone/whetstone/lmbench/coremark-pro/stress-ng），`grep ^BR2_PACKAGE_` 共 21 行、`uniq -d` 空 ⇒ 无重复/无效符号。
- `series` 11 条与 `patches/` 目录 11 文件逐条一致；6 个新补丁成因注释齐全。
- `pkg-autotools.mk.patch`（公共基础设施）最小：加 1 行 make（`PRE_CONFIGURE_HOOKS += UPDATE_CONFIG_HOOK`，另 5 行注释说明 autoreconf 覆盖）、在 `ifeq ($(2)_AUTORECONF,YES)` 块内，只影响 `*_AUTORECONF=YES` 的 autotools 包；hook 序 AUTORECONF_HOOK → UPDATE_CONFIG_HOOK → LIBTOOL_PATCH_HOOK；`CONFIG_UPDATE` 幂等（把 `support/gnuconfig/{config.guess,config.sub}` 覆盖到包树所有同名文件），autoreconf 后再跑一次只恢复 dadao-aware config.sub，不破坏其它包。
- `cc-wrapper.sh.in`：`--sysroot <path>` 分离参数在 `while shift` 循环内正确消费两参数；`usr/lib` 加入 `$sysroot`/`$SYSROOT` 两组 `-L`，仅作用于 DADAO 外部工具链 wrapper（GCC 形状 → clang，`build_rootfs.py` 渲染），不影响其它工具链。
- 无内核/QEMU/gem5/spec/契约改动；`manifests/`、`.tao/contracts/`、`spec/` 零改动（组件 manifest 版本号未升级）。

**抽核 rc**（均独立重跑）：
- `check-patch-tree DADAO_SOURCE_ROOT=<私有源根>`：13 patch set / 529 patches OK，rc=0（buildroot 11 patch，0 problem）。
- `check-component-changelog` PASS rc=0；`check-index-blobs` 388 OK/141 skipped rc=0；`check-tasks` rc=0（报本任务「待验收」为报告型，非阻断）；`check-knowledge-refs` PASS rc=0；`check-dirs` PASS rc=0。
- 镜像产物：`rootfs.erofs` 71,274,496 B、`sd.img` 71,303,168 B、`manifest.json` entries=2571，与完成区一致。

**提交**：`WIP: m23-userland-004 工具集与基准入 rootfs`。

#### 第 2 轮 reviewer 验收

**重跑（仓库根执行；下列均为 reviewer 本人真实输出/退出码，不采信完成区转述）**
- 复现修复核：`strings -a .dadao/images/rootfs.erofs | grep -c '/.work/build/'` = **0**（第 1 轮为 81）；含宿主绝对路径的字符串行仅 1 行 = clang `__VERSION__`（落在 `/usr/bin/coremark`，与遗留④一致；另有 41 行含 `/home/` 的字符串是 perl 上游文档示例，非宿主路径）；`usr/bin/perlbug`、`usr/bin/perlthanks` 均为 `my $patchlevel_date = 0;`；`usr/bin/{file,xz,xzdec,lzmadec,lzmainfo}` 无 `RPATH/RUNPATH`、无 ≥10 连续 `X` 填充（两棵构建树均为 0）；`/etc/os-release` `VERSION=2025.02.20` = manifest `shallow_ref`，`BR2_VERSION_FULL` 固定生效（无 `-1-g<hash>` 后缀）。
- **`build.sh --check-repro` 本人完整复跑 rc=0**（`--build-dir`/`--out` 全指 reviewer 临时树，未触碰出厂产物）：日志 `build.sh: reproducibility OK (rootfs.erofs, manifest.json, boot initramfs)`；我另对同一对产物跑三对 `cmp` 全 rc=0；我自建 `rootfs.erofs` 与出厂件 `cmp` rc=0、md5 同为 `0e17d369…`（不同构建目录、不同时刻 ⇒ 逐字节相同）。
- 证据段：运行期证据目录内 `run.sh --with-gem5` ⇒ `== summary: PASS=76 FAIL=0 ==` rc=0；运行期证据目录内 `run.sh --inject`（默认位置，注入子树已刷新、`apply_series` rc=0）⇒ `== summary: PASS=12 FAIL=0 ==` rc=0，`inject/restore-md5 expected=actual=905f6de2…`，跑完 defconfig md5 仍 `905f6de2…`；`make check-userland` ⇒ `PASS=104 FAIL=0 SKIP=1` rc=0。
- 独立抽验：qemu-user `make/bash/tar/file/xz/zstd --version` 全 rc=0；dhrystone / whetstone / lat_syscall / cjpeg-rose7-preset / stress-ng 各 rc=0；产物 manifest 与 target differing=0、`sd[:erofs_bytes]==rootfs.erofs` True、manifest 2,571 条。
- defconfig 抽核：`BR2_REPRODUCIBLE=y`（defconfig 与 `.config` 均 y）；`patches/Config.in.patch` 只把 `depends on BR2_TOOLCHAIN_GCC_AT_LEAST_4_4` 放宽为 `… || BR2_TOOLCHAIN_EXTERNAL`（内部 GCC 分支不变，影响面 = 外部工具链，本仓仅 DADAO 外部 clang）；机制核到 `toolchain/toolchain-wrapper.mk` 的 `-ffile-prefix-map/-fdebug-prefix-map=$(BASE_DIR)=buildroot` 与 `-D__FILE__=\"\" -D__BASE_FILE__=\"\"`，与 README 描述一致；`build_rootfs.py` 传 `BR2_VERSION_FULL=<manifest shallow_ref=2025.02.20>` 覆盖 Buildroot `BR2_LOCALVERSION`。
- 门控：`check-patch-tree`（私有源根）rc=0「buildroot: 17 patch(es) … 13 patch set(s), 535 patches OK」；`check-component-changelog` rc=0、`check-index-blobs` rc=0（390 OK/145 skip）、`check-tasks` rc=0、`check-knowledge-refs` rc=0、`check-dirs` rc=0。
- 文件核：`series` 17 条 == `patches/` 17 文件（`diff` rc=0）；改动仍限 `userland/buildroot/**`、`userland/images/rootfs/**` 与本任务书（`git status -uall` 与开工快照逐行一致，spec/契约/manifests/内核/QEMU/gem5 零改动）；defconfig/`series`/`build_rootfs.py` 三文件 md5 与开工快照相等；未 commit、未 push。

**finding（均非阻断，按文档级记录）**
- 完成区 `target 71,088,860 B` 是 `du -sb` 口径；证据脚本 `sizes.json` 与我重算的「lstat 排除 symlink」= **71,084,562 B**（差 4,298 B）。两轮完成区用了两种口径，建议统一为证据脚本口径（erofs/sd/manifest 条数/0 differing 均已核无误）。
- `xz.mk.patch` 把 `XZ_AUTORECONF` 置 `NO`（上游注释称其为修 musl 静态构建失败）：本配置 `BR2_SHARED_LIBS=y` 不受影响；日后若开静态 xz 需回归。
- 第 1 轮非阻断项已修：`userland/buildroot/README.md` 目录表改「当前 17 条」。

**判决：Accepted** —— 验收 1–6 与全部硬约束在我重跑下全绿（`--check-repro` rc=0、注入 PASS=12/FAIL=0、`/.work/build/` 计数 0、门控全 rc=0、无越界改动），其余为文档级 finding，按口径记录不阻断；最终接受仍由 architect 终审。
