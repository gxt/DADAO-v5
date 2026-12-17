# m23-userland-005: perl 与 python3 交叉编译可行性验证

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-002`（Buildroot external toolchain = 本仓 clang + musl sysroot）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

用户 2026-12-10 要求 rootfs 具备真实构建工具（make 及脚本解释器）。perl/python3 能否由本仓 clang 交叉编译尚未验证，不能凭 Buildroot 的通用支持推断。

已知机制（事实）：`perl` 走 perl-cross（`--target-tools-prefix=$(TARGET_CROSS)`）；`python3` 依赖 `host-python3` 做构建期解释器（`PYTHON3_DEPENDENCIES = host-python3 libffi`）。两者都不要求目标侧 GCC。

本任务只验证「能编、能跑」，**不把两者纳入主线 defconfig**。

## 目标

1. 在与默认 rootfs 构建树分开的独立构建树中，用外部工具链交叉构建 `perl` 与 `python3`（最小配置：python3 关闭 ssl/sqlite/readline/curses，`ctypes` 按 libffi 可得性决定并记录）。
2. QEMU user 运行 `perl -e 'print 6*7,"\n"'` 与 `python3 -c 'print(6*7)'`，要求输出 `42`、rc=0。
3. 记录构建 rc、耗时、target 体积、是否新增补丁或配置项；新增补丁必须走 `userland/buildroot/patches` + `series`，禁手改生成物。
4. 失败时保留现场（configure 日志、错误输出），给出失败点与后续方案，不静默回退。

## 验收标准（逐条贴真实 rc/输出）

1. 两个包构建 rc=0；`llvm-readelf -h` 对产物显示 `Machine: DADAO`。
2. QEMU user 两条命令 rc=0、输出 `42`。
3. 记录 target 体积与构建耗时；若新增补丁，私有源根 `check-patch-tree` 0 problem。
4. 主线 `dadao_vast_defconfig` 未被改动：`git diff -- userland/buildroot/external/configs/dadao_vast_defconfig` 为空；如临时改动必须还原并 md5 对账。
5. `check-tasks` / `check-knowledge-refs` / `check-dirs` rc=0。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`（补丁/README/changelog）与本任务书；不改内核/QEMU/gem5/spec/契约；不 commit、不 push。
- 临时目录 `/tmp/opencode/m23-userland-005/`；长构建用后台并留 `*_EXIT` 与日志。

## 完成区

**测试结果**：独立构建树干净构建 rc=0（620 s）；两产物均 ELF64 / MSB / `Machine: DADAO`；`qemu-dadao -L <目标根>` 下 perl `-e 'print 6*7,"\n"'` → `42` rc=0、python3 `-c 'print(6*7)'` → `42` rc=0；另测 `sys.byteorder=big`、perl `pack("L",1)=00000001`。运行期证据目录内 `run.sh`：PASS=42 FAIL=0（`RUN.EXIT` rc=0）。
**修改文件**：`userland/buildroot/{README.md,changelog.md,series}`；新增 `patches/support/gnuconfig/config.sub.patch`、`patches/package/python3/{Config.in,python3.mk}.patch`、`patches/package/perl/perl.mk.patch`；`patches/arch/Config.in.patch`（`BR2_READELF_ARCH_NAME` 同步主线的 `DADAO`，与 master 逐字节一致）；`toolchain/cc-wrapper.sh.in`（`<prefix>-cpp` 只做预处理）；本任务书。
**验收结果**：
1. 构建 rc=0（`BUILD.EXIT`：rc=0、elapsed 620 s，含 host-{m4,autoconf,automake,libtool,pkgconf,expat,zlib,libffi,python3,autoconf-archive} + perl + python3 全树重编）；两包都不需要目标侧 GCC。
2. `llvm-readelf -h`：`perl` 与 `python3.12` 均 `ELF64` + `2's complement, big endian` + `Machine: DADAO`，PT_INTERP=`/lib/ld-musl-dadao.so.1`。
3. target 61 MiB：perl 4.4 MiB + perl5 库 34 MiB；python3 launcher 2.4 KB + `libpython3.12.so` 7.6 MiB + stdlib 13 MiB。
4. `dadao_vast_defconfig` 未改（文件 md5 == HEAD blob `8f7fadfc…`、`git status` 干净）。临时 defconfig 只在运行期：busybox/基准/host-erofs 关，`BR2_PACKAGE_PERL` + `BR2_PACKAGE_PYTHON3` 开，python3 关 ssl/sqlite/readline/curses/bzip2/xz/zlib/pyexpat/decimal，`ctypes` 关。
5. `ctypes` 关闭依据：libffi 3.4.6 按 `configure.host` 架构表种后端、`src/` 无 DADAO ⇒ `UNSUPPORTED`；Kconfig 现场双向验（python3 关 ⇒ `LIBFFI is not set`；`PYTHON3_CTYPES=y` ⇒ `LIBFFI=y`）。
6. 门控：`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0；私有源根 `check-patch-tree` rc=0（5 个 buildroot 补丁，0 problem）。
**新发现/坑**：① Buildroot 的 `support/gnuconfig/config.sub`（2024-01-01）不认 `dadao`，所有 autotools/perl-cross 交叉 configure 都死在三元组规范化，必须补 CPU；② `<prefix>-cpp` 被 wrapper 当成编译+链接，autoconf 预处理器探测报 sanity fail，须按 GCC cpp 语义只做 `-E`；③ clang 在 python3 的编译上下文里把 `log2()` 变 `llvm.log2.f64`，DADAO 后端只注册 `LOG`/`LOG10` ⇒ `no libcall available for flog2`；④ ld.lld 在共享 libpython（700+ 对象）的并行重定位扫描中堆损坏（`realloc(): invalid old size`），`--threads=1` 可过；⑤ musl 的 `setlocale(LC_ALL,"")` 返回只列值的组合串（`C.UTF-8;C;C;C;C;C`），perl 5.40 按 glibc 格式解析 ⇒ 启动 panic（`LC_ALL=C` / `PERL_SKIP_LOCALE_INIT=1` 可绕过）；⑥ `build_rootfs.py --defconfig` 原样传给 `make -C <buildroot>`，相对路径会解析到 Buildroot 源树（本次踩到，改用绝对路径）；⑦ 并行任务（m23-llvm-001）更新共享工具链后 `BR2_READELF_ARCH_NAME="da0"` 与 `Machine: DADAO` 不一致会让 check-bin-arch 红 ⇒ 已同步主线值。
**遗留问题**：① LLVM：DADAO backend 未注册 `RTLIB::LOG2_F64/F32`（`DADAOSubtarget.cpp` 可照 `LOG`/`LOG10` 补 `impl_log2`/`impl_log2f`），修好后可撤 `-fno-builtin-log2`；② lld 并行重定位的堆损坏需单独复现定位（本任务只规避，建议立 issue/任务）；③ perl 的 LC_ALL 解析或 musl 组合串格式二者取一修复后可撤 `-DNO_LOCALE`（注意 XS 模块按 `USE_LOCALE` 编译会与 core 不一致）；④ `build_rootfs.py --defconfig` 缺 `Path(...).resolve()`（不在本任务改动面，建议后续任务修）；⑤ 共享 Buildroot 源树仍是旧补丁集，默认 `check-patch-tree` 会红，待主会话合并时 `replay_source.sh buildroot`。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：Buildroot 补丁集（`config.sub`、`python3`×2、`perl`）、`cc-wrapper.sh.in`、README/changelog/series、证据脚本。逐行审查：无静默回退（工具链/源树/包缺失均显式 `BuildError`）；未改内核/QEMU/gem5/spec/契约；无 `[OPEN]`。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| `config.sub` 不认 dadao，python3 configure 死在三元组规范化 | ✅已修 | 新增 `support/gnuconfig/config.sub.patch`（canonical CPU 表加 `dadao`） | `config.sub dadao-unknown-linux-musl` → 原样 rc=0；python3 configure 过 |
| `<prefix>-cpp` 走链接 ⇒ "C preprocessor fails sanity check" | ✅已修 | wrapper 识别 `*-cpp`：只加 `-E`、不链接 | 手跑 `cpp t.c` 输出预处理 rc=0；python3 configure rc=0 |
| `log2()`→`llvm.log2.f64` 无 libcall（`flog2`），mathmodule.o 编译失败 | ✅已修（规避） | python3.mk 加 `-fno-builtin-log2` | `Modules/mathmodule.o` rc=0（带/不带该 flag 对照：1/0）；LLVM 修复入遗留 |
| lld 链接 `libpython3.12.so` 堆损坏（`realloc(): invalid old size`） | ✅已修（规避） | python3.mk 链接加 `-Wl,--threads=1` | 同一链接 `--threads=1` rc=0、不带则 rc=134；产物 python3 可跑 |
| perl 启动 panic：musl `LC_ALL` 组合串 vs perl glibc 式解析 | ✅已修（规避） | perl.mk `-Dccflags="$(TARGET_CFLAGS) -DNO_LOCALE"` | 裸 `qemu-dadao … perl -e 'print 6*7'` → 42 rc=0；`LC_ALL=C`、`PERL_SKIP_LOCALE_INIT=1` 对照同样 42 |
| 工具链被并行任务更新后 `BR2_READELF_ARCH_NAME` 与 `Machine` 不一致（check-bin-arch 红） | ✅已修 | 同步 `arch/Config.in.patch` 为 `DADAO`（与 master 逐字节同） | 构建 rc=0；`git diff master -- userland/buildroot/patches/arch/Config.in.patch` 空 |
| 架构师审计：`userland/buildroot/README.md` 3 处与事实矛盾（补丁数写 4、目录表写 4、缺 perl 补丁条目）+ 1 处文档回归（`BR2_READELF_ARCH_NAME` 写回 `da0`） | ✅已修 | 仅改 README：条数改 5、补 `package/perl/perl.mk.patch` 条目、arch 名改回 `DADAO`（changelog 里 `m23-userland-002` 的历史 `da0` 按原样保留） | `grep -n "4 条\|da0\|perl.mk.patch" userland/buildroot/README.md` 只剩 perl 条目行；`git status -uall` 仍 10 项 |
| 证据脚本 3 处缺陷：`BUILD.EXIT` 内容当文件名喂 `sed`、补丁数写死 4、`du -sbL` 对目录穿到 `/dev` | ✅已修 | 改 `printf…| sed`、补丁数现场派生并与磁盘比对、目录用 `du -sb` 并单列 libpython | 修复前实测 FAIL=3；修复后 PASS=42 FAIL=0；三处各有一条可达 FAIL 的断言 |

#### 第 1 轮 reviewer 验收

**重跑记录（均在任务 worktree 仓库根执行，命令 + 真实输出/退出码）**
1. 文件对账：`git diff --name-status master...HEAD` = 10 行（本任务书、README、changelog、series、cc-wrapper、arch 补丁改 + 4 个新补丁），`git status --porcelain -uall` = 0 行；`diff <(sort series) <(find patches …)` 无差异、`sort -c series` 通过；`git diff master -- patches/arch/Config.in.patch` 为空（两侧 md5 同 `39945dfd…`）；`git diff master...HEAD -- external/configs/dadao_vast_defconfig` 为空（与 master 的差异来自 `91231aa87` 后置提交，非本任务）；diff 内无 Makefile/`tools/`/`tests/`/门控脚本。
2. `llvm-readelf -h`（共享工具链，`m23-llvm-001` = `91231aa87` 已在 master）：perl 与 python3 均 `ELF64`、`2's complement, big endian`、`Machine: DADAO`，rc=0。
3. qemu user：perl `-e 'print 6*7,"\n"'` → `42` rc=0；python3 `-c 'print(6*7)'` → `42` rc=0；`sys.byteorder` → `big` rc=0。
4. 仓库根执行运行期证据目录内的 `run.sh`（复用默认段）：`== summary: PASS=42 FAIL=0 ==`、`RUN.EXIT` = `PASS=42 FAIL=0 rc=0`。
5. 独立注入（`cp` 备份 + md5）：把被测产物 `usr/bin/perl` 换成 `/bin/true` → **同一脚本** `FAIL=5`、`rc=1`（machine / interp / qemu 42 / 字节序 / inj1 五条红）；`cp` 还原后 md5 与备份相等（`a524624b…`），再跑回 `PASS=42 FAIL=0 rc=0`。
6. 干净重建：同脚本 `REBUILD=1` + reviewer 独立 `WORK`（含 dl 副本，不碰默认段）→ `rc=0`、`elapsed_s=627`、`== summary: PASS=43 FAIL=0 ==`；重建产物 `perl` md5 `a524624b…` 与原树**逐字节相同**，readelf/qemu 复验同第 2/3 条。
7. 门控（reviewer 自跑）：`check-tasks` / `check-knowledge-refs` / `check-dirs` / `check-component-changelog` / `check-index-blobs` 全 rc=0；私有源根 `check-patch-tree` rc=0（`buildroot: 5 patch(es)`、`13 patch set(s), 521 patches OK`，且私有源树内 5 处补丁内容均已落）；`run.sh` 在主工作树执行实测 `rc=2` 拒绝运行（根目录与子目录各一次）。
8. 规避必要性独立复现：`mathmodule.c` 去掉 `-fno-builtin-log2` → `error: no libcall available for flog2` rc=1，加回 rc=0（`DADAOSubtarget.cpp` 确只注册 `LOG`/`LOG10`，无 `LOG2`）；`libpython3.12.so` 链接去掉 `--threads=1` → 3/3 `rc=134`，加回 rc=0；musl `setlocale(LC_ALL,"")` 实测返回 `C.UTF-8;C;C;C;C;C`，perl `locale.c:1464` 确有该 panic 文案；libffi `configure.host` 无 `dadao`、`src/` 无 DADAO 目录。

**约束核验**：只改 `userland/buildroot/**` + 本任务书（10 项，与完成区「修改文件」逐项一致）；未改内核/QEMU/gem5/spec/契约；无新增门控脚本或 Makefile 改动；`dadao_vast_defconfig` 分支侧未动、工作树干净；未 push；证据落运行期证据目录，任务书/记录无具体运行期路径。

**判决：Accepted**（以下 finding 交 architect，均非阻断）
- **F1** `git merge-tree master HEAD` 实测 `README.md`、`changelog.md` 两处 `CONFLICT (content)`：分支基于 `7e81abc09`、不含 `91231aa87`，README 丢了该提交新增的「该符号无 prompt，Kconfig 从 arch 默认值重算，defconfig 不能覆盖」一句，changelog 缺其 `BR2_READELF_ARCH_NAME 改为 DADAO` 条目 ⇒ 合并时必须保留 master 侧内容（文档级）。
- **F2** `run.sh` 的 `probe_machine` 接受 `DADAO|da0`，比验收标准「`Machine: DADAO`」宽一档；实测输出为 `DADAO` 故不阻断，但抓不住回退 `da0` 的回归。
- **F3** `package/python3/Config.in.patch` 的 `BR2_PACKAGE_PYTHON3_CTYPES` 默认 y 且内部无条件 `select BR2_PACKAGE_LIBFFI`：在 DADAO 上开 python3 而不显式关 CTYPES 仍会拉 libffi 并在 configure 期失败；建议加 arch 门（如 `depends on !BR2_dadao`）让 Kconfig 早失败。
- **F4** `-fno-builtin-log2` / `-Wl,--threads=1` 施加在整个 python3 的 CFLAGS/LDFLAGS 上，实际只需 `mathmodule.c` 与 libpython 链接；可收窄到单文件/单链接。
- **F5** 证据目录未保留「不带规避即失败」的原始日志（`build.log` 为最终成功那次）；已由上第 8 条独立复现补齐。
- **F6** `make check-milestones-fresh` rc=2，唯一 VIOLATION 是并发任务 `m21-chipyard-031`（有 worktree 但台账在「待开始」），与本任务无关，不计入本轮判决。

#### 提交审计（architect）

**档位**：WIP（待 reviewer 验收）
**文件集对账**：完成区「修改文件」10 项 ↔ `git status -uall --short` 10 项逐项匹配，无漏提/多提/越界。
**本轮修复复核**：README 三处已修 —— `series 4 条→5 条`（正文与目录表两处）、补 `package/perl/perl.mk.patch` 条目、`BR2_READELF_ARCH_NAME="da0"→"DADAO"`；`grep` 无 `4 条`/`da0` 命中；changelog 里 `m23-userland-002` 历史 `da0` 按原样保留（正确）。
**门控**：`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog`/`check-index-blobs` rc=0；私有源根 `check-patch-tree` 0 problem（本轮复跑）。
**抽核**：`llvm-readelf -h` perl/python3.12 均 `Machine: DADAO`；QEMU user 两命令均 `42`/rc=0。
**结论**：提交（WIP），不 push。
