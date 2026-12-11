# Buildroot（userland/buildroot）

M23 的 **rootfs 组装系统**：Buildroot 上游（2025.02.20 LTS，官方 GitLab）负责把
`userland/busybox` + musl + 本仓 clang 工具链组装成镜像；决策见 `ADR-0071`
（D1/D2/D4）。

## 上游在哪

- **本目录不是上游源码树**（`ADR-0071 D2`：不建 `components/buildroot`）。上游只存在于
  运行期的 `.cache/buildroot.git`（裸镜像）与 `.work/source/buildroot`（一次性工作树），
  由 `make fetch` / `python3 tools/infra/fetch.py` 建立（`shallow = true`，`--depth 1`
  取 tag `2025.02.20`）。
- 版本锁定只在 `manifests/components.lock.toml` 的 `buildroot` 条目（`repository` /
  `commit` / `shallow_ref`），本目录不重复记录版本。
- 构建入口 `userland/images/rootfs/build_rootfs.py` 会在运行期从镜像
  `git clone --shared` 出一棵私有树（`.work/build/rootfs/buildroot-src`）并应用本目录的
  补丁集；**不写共享源树**。

## 补丁树（与 components 同规）

`patches/` + `series` 沿用 `components/<c>/` 的**同一套**管理机制，只是落点在 `userland/`：

- 形态：`patches/<上游相对路径>.patch`（一文件一补丁、纯镜像），清单 `series`
  一行一个、按路径字典序；manifest 的 `patch_dir` / `patch_series` 指向本目录。
- 规范正文：`docs/Process-01-组件补丁组织与构建编排.md`；导出用
  `tools/infra/make_patch.py buildroot`（从私有源树生成，**禁手改 `.patch`**），
  应用用 `apply_series.py`，校验用 `check_patch_tree.py`（三者不区分
  `components/` 与 `userland/`，路径全取自 manifest）。
- **当前补丁**（`series` 18 条）：
  - `Config.in.patch`：放宽 `BR2_REPRODUCIBLE` 的 `BR2_TOOLCHAIN_GCC_AT_LEAST_4_4`
    依赖为 `... || BR2_TOOLCHAIN_EXTERNAL`。本仓是外部 clang 工具链，Buildroot
    的版本守卫只覆盖自家 GCC；打开后 toolchain-wrapper 会加
    `-fdebug-prefix-map=<output>=buildroot` 并把 `__FILE__`/`__BASE_FILE__`
    置空（无 `BR2_TOOLCHAIN_GCC_AT_LEAST_8`），从而去掉 object 里的绝对构建
    路径（`m23-userland-004` 的 `--check-repro`）。
  - `arch/Config.in.patch`：增加 DADAO 架构（`BR2_dadao`：64 位、大端、
    `BR2_READELF_ARCH_NAME="DADAO"`；上游 2025.02 无该架构）。该符号无 prompt，
    Kconfig 从 arch 默认值重算，defconfig 不能覆盖（`m23-llvm-001`）。
  - `support/gnuconfig/config.sub.patch`：`config.sub` 认 `dadao` CPU。
    上游 2024-01-01 版对 `dadao-unknown-linux-musl` 直接报
    `machine 'dadao-unknown' not recognized`；Buildroot 用这份 `config.sub`
    覆盖每个 autotools 包（`CONFIG_UPDATE`）与 perl 源树，所有交叉 configure
    都经过它，故必须在此补（`m23-userland-005`）。
  - `package/libtirpc/0003-src-Makefile.in-allow-undefined-version-symbols.patch`：
    共享库链接加 `-Wl,--undefined-version`。Buildroot 用 `--disable-gssapi`
    构建，但版本脚本仍列出 GSS/crypt 符号；GNU ld 默认容忍未使用的版本项，
    ld.lld 直接报 `version script assignment of ... failed: symbol not defined`
    （lmbench 在 musl 下依赖 libtirpc；`m23-userland-004`）。
  - `package/libtirpc/libtirpc.mk.patch`：为 staging 额外构建静态
    `libtirpc.a`（target 安装后删掉）。DADAO 的 busybox 是 `CONFIG_STATIC=y`，
    而 Buildroot 只要选中 libtirpc 就把 `pkg-config --libs libtirpc` 传给
    busybox 链接；没有静态库会报 `unable to find library -ltirpc`。
  - `package/coremark-pro/{Config.in,coremark-pro.mk,coremark-pro-sh-run.in}.patch`：
    把上游的 `select BR2_PACKAGE_PERL` 改为可选 `BR2_PACKAGE_COREMARK_PRO_PERL`
    （默认 n）。开时安装上游 Perl 结果解析脚本与 `coremark-pro.sh`（有认证
    分数）；关时只装 benchmark 二进制 + `coremark-pro-sh-run.in` 生成的最小
    sh 驱动（逐 workload 跑一次、按退出码报 PASS/FAIL）。benchmark 本体不需
    perl，关掉后 target 不含 `/usr/bin/perl`（`m23-userland-008`，rootfs
    71 MB→实测值见该任务）。`.mk` 还把
    `usr/share/coremark-pro/logs/*.size.log` 里的 `$(TARGET_DIR)/` 前缀
    去掉：这些日志由 `size $(TARGET_DIR)/usr/bin/<mark>` 生成，绝对构建
    路径会进入目标（`m23-userland-004` 的 `--check-repro`）。
  - `package/file/{file.mk,0002-…}.patch` / `package/xz/{xz.mk,0002-…}.patch`：
    `FILE_AUTORECONF`/`XZ_AUTORECONF` 置 `NO`，直接改 `src/**/Makefile.in`：
    可执行文件绕过 libtool、直接 `-L.../.libs -lmagic`/`-llzma` 链接。否则
    libtool 把构建树 rpath 写进结果，target-finalize 的 patchelf 清空 rpath
    时留下与构建路径等长的 `X` 填充；两棵干净树路径长度不同 ⇒ `usr/bin/file`、
    `usr/bin/xz*` 的 `.dynstr` 必不同（`--check-repro`）。目标本就从 `/usr/lib`
    找库，不需要该 rpath。`file.mk` 另加 `BR2_PACKAGE_ZSTD=y` 时的
    `FILE_DEPENDENCIES += zstd`：configure 自动探测 libzstd，缺依赖会让并行
    构建顺序决定 `libmagic.so` 是否带 zstd（两棵树曾因此不同）。
  - `package/lmbench/lmbench.mk.patch`：`LMBENCH_CFLAGS` 追加
    `-Wno-implicit-function-declaration`。lmbench 3.0-a9 是前 ANSI C（如
    `lib_unix.c` 用 `strcpy` 但没包含 `<string.h>`），clang ≥15 在 C99+ 下把
    隐式函数声明当错误。
  - `package/stress-ng/0001-…patch`：`stress-branch.c` 里
    `#undef HAVE_LABEL_AS_VALUE`，该 stressor 退化为上游的 unimplemented
    桩。PIE 下 label-as-value 产生 `R_DADAO_ABS48` 对本地 label 的重定位，
    lld 拒绝；非 PIE 又需要 lld 未实现的 `R_DADAO_COPY`（stdout/stderr），
    两者都不可行，故只停用这一个 CPU stressor。
  - `package/pkg-autotools.mk.patch`：把 `UPDATE_CONFIG_HOOK` 追加到
    `PRE_CONFIGURE_HOOKS`（autoreconf 之后）。上游只在 patch 后更新一次
    `config.guess/config.sub`，但 `*_AUTORECONF = YES` 的包（tar 等）会在
    configure 前被 autoreconf 用**宿主 automake** 的版本覆盖，宿主版本不认
    `dadao` ⇒ `config.sub dadao-buildroot-linux-musl failed`。追加后 autoreconf
    完再拷一次 Buildroot 的 gnuconfig（含 dadao）即可（`m23-userland-004`）。
  - `package/python3/{Config.in,python3.mk}.patch`：新增
    `BR2_PACKAGE_PYTHON3_CTYPES`（默认 y，选中 `libffi`）。上游把
    `select BR2_PACKAGE_LIBFFI` 写死，而 libffi 按 `configure.host` 的架构表
    逐架构种后端，**无 DADAO 后端**（`src/` 下没有该目录，`configure` 直接
    `libffi has not been ported to …`）。关掉该选项时 python3 不带 `ctypes`
    构建（`py_cv_module__ctypes=n/a`），其余模块不受影响（`m23-userland-005`）。
    `m23-userland-007` 撤掉 `-fno-builtin-log2`/`-Wl,--threads=1`（LLVM 已补
    LOG2/LOG10 libcall、lld 已修并行重定位堆损坏）；两个规避已无必要，继续
    保留会掩盖后端缺口的回归。
  - `package/perl/perl.mk.patch`：目标侧 `-Dccflags="… -DNO_LOCALE"`。musl 的
    `setlocale(LC_ALL,"")` 返回只列值的组合串（`C.UTF-8;C;C;C;C;C`），perl 5.40
    按 glibc 的 `LC_CTYPE=…;…` 解析，启动即 panic（`needs an '=' to split
    name=value`）；目标无 locale 数据，故按 perl 的 `NO_LOCALE` 开关构建
    （`m23-userland-005`）。`m23-userland-004` 追加
    `PERL_FIX_REPRODUCIBLE_PATHS`（仅 `BR2_REPRODUCIBLE=y`）：把
    `Config.pm`/`Config_heavy.pl` 里的 `$(BASE_DIR)` 映射为 `buildroot`
    （与 toolchain wrapper 对 object 的映射同一 token），并把 `perlbug`
    的 `patchlevel_date` 固定为 0；否则两棵干净树的 host 路径/mtime
    会让 `--check-repro` 报差异。

**结论（perl / python3，`m23-userland-005`）**：两者都能由本仓 clang +
musl sysroot 交叉构建并在 `qemu-dadao`（linux-user）下跑通——`perl -e 'print
6*7,"\n"'` 与 `python3 -c 'print(6*7)'` 均输出 `42`、rc=0；perl 走 perl-cross
（`--target-tools-prefix`），python3 用 `host-python3` 作构建期解释器，均不需要
目标侧 GCC。两者只作可行性验证，**未进
`dadao_vast_defconfig`**。移植代价（全部落在上面的补丁里，均已注明成因）：

- python3 无 `ctypes`（libffi 按架构种后端，无 DADAO）；
- perl 以 `-DNO_LOCALE` 构建：musl 的 `setlocale(LC_ALL,"")` 返回
  `C.UTF-8;C;C;C;C;C` 这类「只列值」的组合串，perl 5.40 按 glibc 的
  `LC_CTYPE=…;…` 解析并 panic（`needs an '=' to split name=value`）。

`m23-userland-007` 已撤掉 python3 的两个工具链规避：`m23-llvm-002`/`004`/`005`
补齐 `LOG2`/`LOG10` 的 f32/f64/f128 libcall、`m23-llvm-003` 修好 lld 并行
重定位堆损坏后，无 `-fno-builtin-log2`、无 `-Wl,--threads=1` 的 python3 仍能
编译、链接并运行 `42`。剩下的 `ctypes`（libffi 无 DADAO 后端）与 perl 的
`NO_LOCALE`（musl `LC_ALL` 组合串 vs perl 解析）仍是工具链/上游缺口，不是
本组建树的缺陷。

## 目录

| 路径 | 职责 |
| --- | --- |
| `patches/` | 补丁纯镜像（当前 18 条，见上） |
| `series` | 补丁清单 |
| `external/` | Buildroot external tree（`external.desc`/`external.mk`/`Config.in`、`configs/dadao_vast_defconfig`、`board/dadao/**`、`package/**`） |
| `toolchain/cc-wrapper.sh.in` | 外部工具链 wrapper 模板（clang + musl sysroot → GCC 形状；运行期渲染） |

## 外部工具链（D4）

- **external toolchain = 本仓 clang + musl sysroot**，不下载 GCC/Bootlin 工具链。
- Buildroot 的探测是 GCC 形状；构建入口按模板生成 `<prefix>-gcc/g++/ar/ld/strip/…`
  wrapper（sysroot = musl 公开头 + 锁定内核 uapi + musl 库的 GNU 布局副本），
  探测/编译/链接细节见 `toolchain/cc-wrapper.sh.in` 的头注释与
  `userland/images/rootfs/README.md`。wrapper 同时接受 Buildroot
  toolchain-wrapper 的分离式 `--sysroot <path>`（两参数）并把 staging sysroot
  的 `usr/lib` 纳入链接搜索——目标包（readline→ncurses 等）的库装在 staging，
  只搜外部工具链自带 sysroot 会报 `unable to find library`（`m23-userland-004`）。
- **不编内核**（`BR2_LINUX_KERNEL` off）。
