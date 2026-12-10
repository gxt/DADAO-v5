# m23-userland-002: Buildroot 外部树与最小 rootfs

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-infra-004`（busybox 迁入 userland、Buildroot 锁/补丁树/源树已就绪）、`m23-linux-001`（内核驱动，供后续挂载）
**可并行分片**：否（Buildroot 构建单点）
**预估**：24–40 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证

## 背景

`ADR-0071`：Buildroot 2025.02.20 LTS（commit `3eae9c69…`）作为外部构建系统；external toolchain = 本仓 clang + musl sysroot；Buildroot 不编内核；首期包集合 = busybox（复用 `userland/busybox`）+ 动态 musl + coremark/embench/自建 C/C++。上游 2025.02 无 DADAO 架构，需补丁。

## 目标

1. **Phase 0（可行性，先做）**：
   - 在 `userland/buildroot/patches` 加 DADAO 大端 arch 补丁（`arch/Config.in` 等，`BR2_ARCH="dadao"`、64 位、大端、musl）；
   - 建 external toolchain wrapper（GCC 风格 `<tuple>-gcc/g++/ar/ld/strip` → 本仓 clang/llvm-ar/ld.lld/llvm-strip；sysroot = musl 安装根），验证 Buildroot 的版本/前缀探测可通过；
   - 用一个最小 defconfig（`BR2_TOOLCHAIN_EXTERNAL=y` + 单包）跑通 `make`；若 clang 适配不可行，写「待裁定」并给证据，不硬闯。
2. **外部树**：`userland/buildroot/external/`（`external.desc`/`external.mk`/`Config.in`、`configs/dadao_vast_defconfig`、`board/dadao/` overlay、`package/` 覆盖）。
3. **最小 rootfs 配方**：
   - busybox：复用 `userland/busybox` 源码/补丁/`config.min`（Buildroot 包版本/覆盖方式在任务内定，必须走我们的补丁集）；
   - 动态 musl：external toolchain 提供，rootfs 里带 `/lib/ld-musl-dadao.so.1`；
   - 负载：coremark / embench / 自建 C/C++ 至少各 1 个（可编译进 rootfs 的 `/usr/bin`，静态或动态）；
   - overlay：`/init`（脚本，见 `m23-userland-003` 可后接）、`/dev` `/proc` `/sys` `/tmp` 空目录、`/etc` 最小配置；
   - **不编内核**（`BR2_LINUX_KERNEL` off）。
4. **产物**：Buildroot `output/target` 目录（供 user 模式 `-L` 直挂）+ 逐文件 sha256 manifest + 可复现口径（`SOURCE_DATE_EPOCH=0`、禁时间戳）；`userland/images/rootfs/` 放构建入口与 manifest 生成脚本。
5. 不改 QEMU/gem5/内核/spec/契约。

## 验收标准（逐条贴真实 rc/输出）

1. Phase 0：Buildroot 最小 defconfig `make` rc=0；external toolchain 探测日志显示识别 DADAO/clang（或按「待裁定」给出不可行证据）。
2. 完整 defconfig `make` rc=0；`output/target` 含 `bin/busybox`、`lib/ld-musl-dadao.so.1`、负载二进制；`file`/`llvm-readelf` 显示 DADAO ELF、大端、动态解释器路径正确。
3. 在 QEMU user（`qemu-dadao -L output/target`）跑 coremark/embench/自建程序，退出码 0、输出与预期一致（贴输出）；同一目录也供 gem5 SE（若本任务已具备）。
4. manifest 逐文件 sha256 覆盖 `output/target`；两次干净构建的 manifest 相同（或差异逐条解释，禁时间戳）。
5. **可达 FAIL ≥2 路**：① 把 busybox 换成 Buildroot 默认源（不走我们的补丁）⇒ applet/行为断言红；② 把 `/lib/ld-musl` 路径写错 ⇒ 动态程序运行红；均 `cp`+md5 还原后回绿。
6. `check-patch-tree`（Buildroot/userland 段）0 problem；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 接口规范

- 输入：`ADR-0071`、`userland/busybox`、Buildroot 源树（`.work/source/buildroot`）、本仓 clang/musl sysroot。
- 输出：`userland/buildroot/external/**`、`userland/buildroot/patches/**`、`userland/images/rootfs/**`、manifest。
- 约束：只改 `userland/`（Buildroot 补丁经私有树 `make_patch` 导出）；不改 components/内核/spec。

## 待裁定

1. Buildroot 的 external toolchain clang 适配方式（wrapper 伪装 GCC vs Buildroot 原生 clang 支持）。
2. busybox 版本覆盖方式（`BUSYBOX_VERSION` + 补丁覆盖 vs `OVERRIDE_SRCDIR`）。
3. 负载包形态（Buildroot 包 vs overlay 预编译）。

## 完成区

**测试结果**：Phase 0 rc=0；完整构建 rc=0（target 518 条）；两次干净构建 manifest 0 differing；QEMU user 负载全 rc=0；运行期证据目录内 `run.sh` PASS=61 FAIL=0（`RUN.EXIT` 记录 rc=0）。
**修改文件**：`userland/README.md`；`userland/buildroot/{README.md,changelog.md,series}`、`patches/arch/Config.in.patch`（删 `patches/.gitkeep`）、`external/**`（`external.desc`/`external.mk`/`Config.in`、`configs/dadao_vast_defconfig`、`board/dadao/**`、`package/{dadao-load,embench}/**`）、`toolchain/cc-wrapper.sh.in`；`userland/images/rootfs/{README.md,build_rootfs.py,make_manifest.py}`；本任务书。
**验收结果**：Phase 0：`BR2_ARCH="dadao"`、`BR2_TOOLCHAIN_EXTERNAL_PREFIX="dadao-unknown-linux-musl"`、wrapper `-dumpmachine` 同名，最小 defconfig + `dadao-load` make rc=0。完整 defconfig：make rc=0，`BR2_LINUX_KERNEL` off；target 含 `bin/busybox`（1.38.0，来自 `userland/busybox` 覆盖源）、`lib/ld-musl-dadao.so.1 -> libc.so`、`usr/bin/{coremark,embench-crc32,dadao-load-c,dadao-load-cxx}`；`llvm-readelf` 三动态负载 ELF64/MSB/`da0`/PT_INTERP=`/lib/ld-musl-dadao.so.1`。QEMU user（`qemu-dadao -L target`）：busybox `--version`/ash `true & wait`、coremark `Correct operation validated`、embench、dadao-load C/C++ 全 rc=0 且输出匹配。注入①：busybox 源还原上游（md5 变化、git diff 非空）⇒ busybox 构建 rc=2（`unexpected token at start of statement`）；cp 还原（md5 回原、git diff 空）⇒ 重建/运行 rc=0。注入②：target 的 loader 指向不存在路径 ⇒ 动态负载 rc=255；cp 还原（readlink 与 libc.so md5 复原）⇒ rc=0。门控：`check-patch-tree`（任务私有源树作 `DADAO_SOURCE_ROOT`）0 problem；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0。
**新发现/坑**：Buildroot 2025.02 无 DADAO arch，`arch/Config.in` 补丁必需，`BR2_READELF_ARCH_NAME` 取 `llvm-readelf` 的 `da0`。外部工具链探测是 GCC 形状：直接 clang 不满足 `-print-file-name`/`--with-sysroot`/crt；wrapper 须补 `crt1.o`/`Scrt1.o`、`-lc`、`-dynamic-linker`，并把 `-ztext` 转成 `-Wl,-z,text`。sysroot 的 `libc.a` 不能是符号链接（`readlink -f` 会使 Buildroot 丢掉 `usr/include`），须复制。`raw.githubusercontent.com` 本机不可达，queue.h 用同 commit 的 github.com/raw 字节并按 Buildroot `.hash` 校验预置；coremark tarball 预置于 DL 缓存。busybox banner 受 TZ 影响，须固定 `TZ=UTC`。
**遗留问题**：`check-patch-tree` 默认读共享 Buildroot 源树（仍 base+0），任务分支用私有源树校验 0 problem，共享树待主会话合并时 replay。rootfs 的 erofs/`/init`/tmpfs overlay 与 SD 布局留给 `m23-userland-003`；本任务止于 `output/target` + manifest。Buildroot `legal-info` 未跑（自建/embench 包未带 LICENSE 文件，不影响构建）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：`build_rootfs.py`、`make_manifest.py`、`cc-wrapper.sh.in`、external tree（defconfig/board/package）、Buildroot patch。逐行审查结论：无静默回退（缺工具链/缺包/缺源树均显式报错）；所有 `[OPEN]` 无；未改 QEMU/gem5/内核/spec/契约；提交面仅 `userland/` + 本任务书。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| `-pie` + `crt1.o` 链接失败（`R_DADAO_ABS48` 对 `main`） | ✅已修 | wrapper 在 `-pie`/`-fPIE` 时改用 musl `Scrt1.o` | 完整构建 rc=0，动态负载 PT_INTERP 正确、QEMU rc=0 |
| clang 不认 GCC 的 `-ztext`（Buildroot TARGET_LDFLAGS） | ✅已修 | wrapper 将 `-z<word>` 转为 `-Wl,-z,<word>` | busybox/coremark 链接 rc=0 |
| sysroot 里 `libc.a` 若为符号链接，`readlink -f` 把 sysroot 指回共享安装根、丢掉 `usr/include` | ✅已修 | 工具链 sysroot 的 `lib/` 复制（非链接） | 工具链探测通过；内核头检查通过；构建 rc=0 |
| Phase 0 最小 defconfig 未显式关 busybox，Kconfig 默认开 ⇒ 误编上游 1.37 源 | ✅已修 | phase0 defconfig 加 `# BR2_PACKAGE_BUSYBOX is not set` | Phase 0 rc=0，仅 dadao-load |
| busybox banner 随宿主 TZ 变化（`SOURCE_DATE_EPOCH=0` 仍显示 CST） | ✅已修 | 构建环境固定 `TZ=UTC` | 两次干净构建 manifest 0 differing |
| `raw.githubusercontent.com` 本机不可达 ⇒ queue.h 下载挂死 | ✅已修 | 构建入口按 Buildroot `.hash` 校验后从 github.com/raw 同 commit 预置 | Phase 0/完整构建通过；sha256 与 Buildroot 记录一致 |
| `check-patch-tree` 默认读共享 Buildroot 源树（仍 base+0） | ✅已修（口径） | 任务内以任务私有源树作 `DADAO_SOURCE_ROOT` 校验 | 13 patch set / 501 patch，0 problem |
| 证据脚本用 `setsid` 启动导致 rc 丢失 | ✅已修 | 脚本末尾自写 `RUN.EXIT`（PASS/FAIL/rc） | 重跑 `RUN.EXIT` 与日志 summary 一致 |

#### 第 1 轮 reviewer 验收

**重跑记录**（reviewer 亲自执行，cwd=任务 worktree；证据留运行期 reviewer 目录）

1. 独立重建 `userland/images/rootfs/build_rootfs.py`（复用运行期 DL 缓存 + 任务私有 busybox 源树，jobs=32）→ rc=0、`real 2m52.734s`、`manifest 518 entries`；`.config` 实测 `BR2_ARCH="dadao"`/`BR2_ENDIAN="BIG"`/`BR2_TOOLCHAIN_EXTERNAL_PREFIX="dadao-unknown-linux-musl"`/`# BR2_LINUX_KERNEL is not set`、四包均 y；`local.mk` = `BUSYBOX_OVERRIDE_SRCDIR = <任务私有 busybox 树>`，构建树 `libbb/const_hack.c` md5 与私有树逐字节同（覆盖生效）；工具链 sysroot `lib/libc.a` 为普通文件、`ld-musl-dadao.so.1 -> libc.so` 内链保留。
2. QEMU user 六例（`qemu-dadao -L <target>`）：busybox `--version` rc=0 `BusyBox v1.38.0 (1970-01-01 00:00:00 UTC)`；ash `true & wait` rc=0 `waited-ok`；coremark rc=0 `Correct operation validated.`；embench-crc32 rc=0 `[board:init]/[board:start]/[board:stop]`；dadao-load-c rc=0 `dadao-load-c 9e2d4968de3331c3`；dadao-load-cxx rc=0 `dadao-load-cxx 338350`。
3. `llvm-readelf`：coremark/embench-crc32/dadao-load-c(-cxx) 均 `ELF64` + `2's complement, big endian` + `Machine: da0` + `.interp = /lib/ld-musl-dadao.so.1`；busybox 同为 ELF64/MSB/da0。
4. manifest 可复现：我的构建 vs 工程师 full、repro 两份 → `make_manifest.py --diff` 均 rc=0 `manifest diff: none`（3 次独立干净构建、各 518 条、0 differing）。
5. 证据脚本审核 + 重跑：`run.sh` 191 行，逐条核每条断言有可达 FAIL、inj1/inj2 用独立 phase 目录（不复用默认段）、`git rev-parse --show-toplevel` 与 `worktree list` 首项比对；在主工作树执行 → `run.sh: refusing to run in the main worktree` rc=2。复制后**仅改 `WORK=` 输出根**（其余逐字节同，md5 `74f933ef1dcc28d4e835c9973965b5cc`）重跑 → `PASS=61 FAIL=0 rc=0`（`RUN.EXIT` rc=0，13.6 min）。
6. 脚本级 注入→FAIL→还原→回绿（reviewer 独立做）：`toolchain/cc-wrapper.sh.in` 头部注入 `exit 1`（`cp` 备份 md5 `97d30f2fcdc66cac808b095a7d06c64a`）→ 重跑同一 `run.sh` → `PASS=13 FAIL=48`、`RUN.EXIT` `rc=1`、脚本退出 1；`cp` 还原 md5 回 `97d30f2f…`、`git status` 空 → 再跑 → `PASS=61 FAIL=0 rc=0`。
7. 注入（loader 路径错）：`ln -sfn /nonexistent/nope.so` → 动态负载 rc=255（`Could not open '/lib/ld-musl-dadao.so.1'`），`make_manifest.py --diff` rc=1（`lib/ld-musl-dadao.so.1`）；`cp` 还原 → readlink `libc.so`、`libc.so` md5 `cd4df5d18b526f2a6caccac6c686ca6d` 不变、QEMU rc=0、`--diff` rc=0。
8. 注入（busybox 非补丁源）：以 `HEAD~1` 版 `libbb/const_hack.c` 覆盖（md5 `16a48cf2…`→`15946c2b…`、`git status` 显示 M）→ `busybox-dirclean && make busybox` rc=2，日志留档 `libbb/const_hack.c:19:3: error: unexpected token at start of statement`；`cp` 还原 md5 回原、私有源树 `git status` 空、dirclean+重建 rc=0、`busybox --version` rc=0。（漏 dirclean 的回绿重建 rc=2：OVERRIDE_SRCDIR 未重新 rsync、构建树残留注入副本 ⇒ 脚本内 dirclean 步骤是必要的。）
9. 下载/缓存缺失即失败：`ensure_queue_h` 空缓存+不可达 URL → `BuildError queue.h download failed rc=37`；喂错字节 → `BuildError hash mismatch … != c13407edd0e33be73cae72514cb234f8612e1c0e54401c9448daffd3a240158b`（与 Buildroot `.hash` 及缓存实测值一致）；`--busybox-src` 指向不存在 → rc=1；空 DL+断网整树构建 → rc=1（wget 三路显式报错）；`coremark-dirclean coremark` 空 DL+断网 → rc=2（`.stamp_downloaded Error 1`）。coremark 走 Buildroot 自带 `$(call github,eembc,coremark,v1.01)` + `coremark.hash`，无静默回退。
10. 门控：`DADAO_SOURCE_ROOT=<任务私有源树> make check-patch-tree` rc=0（13 patch set / 501 patches OK，buildroot 段 apply+⑥⑧ 过；`make_patch.py buildroot --source <私有树> --dry-run` → would write `patches/arch/Config.in.patch`）；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` 均 rc=0。默认（共享源根）`check-patch-tree` rc=2 = 16 problem：buildroot 2（共享树仍 base+0，已在「遗留问题」声明、合并时 replay）+ chipyard 14（master 于 12:04 新合入 `m21-chipyard-027` 改动 `components/chipyard/patches/**` 11 文件，本分支基点 11:00 未含；本任务 30 文件集 chipyard 改动 0）——并发/环境，非本任务缺陷。

**约束核验**：文件集 `git diff --name-only <基点>..<HEAD>` = 30 条，全为 `userland/**` + 本任务书，无越界（未动 QEMU/gem5/内核/spec/契约）；验收前后 `git status -uall` 均空、29 个改动文件 md5 与快照逐条一致；未 commit/push，注入一律 `cp`+md5 还原；完成区 8 行 ≤30、无运行期路径；engineer 自审 15 行 ≤40；`cc-wrapper.sh.in` 仅 `@…@` 占位、无宿主绝对路径；`BR2_LINUX_KERNEL` off、busybox OVERRIDE_SRCDIR、三负载、overlay 落地（`/init` 留 m23-userland-003）逐项核对；工程师证据目录与 `RUN.EXIT`（12:07、`PASS=61 FAIL=0 rc=0`）未被触碰。

**finding（均非阻断）**：① 默认 `check-patch-tree` rc=2（见 10；合并时须 replay buildroot 共享源树并 rebase 吸收 chipyard 补丁集后复跑）；② 证据脚本 FAIL 态的 busybox 构建日志被随后回绿重建同名覆盖、无独立留存（本轮已由 reviewer 另存）；③ 脚本 `DL` 默认取运行期证据目录下空 `dl`，离线裸跑会走网络；④ coremark 二进制内嵌宿主 clang 构建路径，跨机器 manifest 不保证逐字节相同（同机 3 次 0 differing 已证）；⑤ `build_rootfs.py` 注释「copied (not symlinked)」与 `copytree(symlinks=True)`（保留 `ld-musl-dadao.so.1 -> libc.so` 内链）措辞略有出入，行为正确（`libc.a` 为普通文件）；⑥ 未选 `BR2_TOOLCHAIN_EXTERNAL_HAS_CXX` ⇒ meson cross 文件 `TARGET_CXX=/bin/false`（本任务无 meson C++ 包，C++ 负载走 `$(TARGET_CXX)` 实测 rc=0）；⑦ 探测成功时 Buildroot 不落日志（`$(Q)` 静默），验收 1 的「识别 DADAO/clang」以 Configure 步骤 rc=0 + wrapper `-dumpmachine` + `toolchain-wrapper` 的 `BR_CROSS_PATH_ABS` + 日志中 clang 实际编译为证。

**判决：Accepted**（验收 1–6 在 reviewer 自己的重跑下全部通过、硬约束无违反；最终接受由架构师终审）

#### 提交审计（architect）

- 档位：`WIP:`（状态「待验收」，reviewer 尚未 Acceptance）。
- 提交号：`51db35c3b`（分支 `m23-userland-002`）。
- 文件集对账：显式逐项暂存，`git diff --cached --name-only` 30 项 = 5 改（本任务书、`userland/README.md`、`userland/buildroot/{README,changelog}`、`series`）+ 1 删（`patches/.gitkeep`）+ 25 增（`patches/arch/Config.in.patch`、`toolchain/cc-wrapper.sh.in`、`external/**` 20 项、`images/rootfs/**` 3 项；`patches/.gitkeep`→`rootfs-overlay/dev/.keep` 因同为 0 字节被 git 显示为 rename，`proc/sys/tmp/.keep` 为独立增项）。与完成区「修改文件」逐项一致，无漏提/多提/越界（未动 QEMU/gem5/内核/spec/契约）。
- 重点核：`arch/Config.in.patch` 自洽（`BR2_dadao` + `BR2_ARCH_IS_64` + `BR2_ENDIAN="BIG"` + `BR2_ARCH="dadao"` + `BR2_READELF_ARCH_NAME="da0"`，`series` 单条指向）；`cc-wrapper.sh.in` 全 `@CLANG@/@CLANGXX@/@SYSROOT@/@PREFIX@/@DUMPVERSION@` 占位（运行期渲染，无宿主绝对路径）；sysroot `libc.a` 复制非链接（脚本注释 +「新发现」均记录，现 musl 安装根 `libc.a` 为普通文件）；`dadao_vast_defconfig` 无 `BR2_LINUX_KERNEL`（off）+ external toolchain + busybox `OVERRIDE_SRCDIR`（`build_rootfs.py` 生成 `local.mk`）+ coremark/embench/dadao-load 三负载。
- 抽核门控（独立重跑）：`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有源根）rc=0，13 patch set / 501 patches OK（buildroot 1、busybox 3 全过 apply/content/E1；其余组件源树不在私有根，按规「absent skipping」）；`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0。
- 下载源风险：queue.h 改用 `github.com/NetBSD/src/raw/<锁定 commit>`（`raw.githubusercontent.com` 不可达），sha256 取自锁定 Buildroot `.hash`（`c13407…`）下载后逐字节校验、失配即 `BuildError`；coremark 走 Buildroot 自带包（`$(call github,eembc,coremark,v1.01)` + `coremark.hash`），DL 缓存缺失时 Buildroot 下载失败显式报错，无静默回退。
- 未 push。
- 验收后提交：`a874d5021`（reviewer 第 1 轮 Accepted，正常档提交，交叉复核见下）。
- 合并预演（finding ①）：`git rebase master`（吸收 m20-llvm-012/m20-chipyard-021/m21-chipyard-027 等 14 提交，无冲突）+ `replay_source.sh buildroot`（共享源树 base→base+1，E1 OK）后，默认 `make check-patch-tree`：buildroot/chipyard 均 0 problem（finding ① 的 known-red 消除）；**llvm-project 2 problem 为新增、非本任务引入**——m20-llvm-012（11:32 合入）改了 DADAOSubtarget.cpp.patch（新增 CEIL/NEARBYINT/FMIN/FMAX/MODF 五条 f128 libcall），但共享 llvm-project 源树未随该合并 replay（仍 base+1 旧补丁集），需主会话按 `replay_source.sh llvm-project` 补回放。本任务 30 文件集无 llvm 改动。
