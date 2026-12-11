# Buildroot（userland/buildroot）changelog

列表式（不用表格）+ 按里程碑分节；体例见 `docs/Process-01`，形态由 L1
`check-component-changelog` 校验。

## M23

- **2026-12-11 `m23-userland-008`**
  - 摘要：拆掉 coremark-pro 对 target perl 的强依赖，给 rootfs 瘦身。新增
    `package/coremark-pro/Config.in.patch`：把上游 `select BR2_PACKAGE_PERL`
    改为可选 `BR2_PACKAGE_COREMARK_PRO_PERL`（默认 n）；新增
    `package/coremark-pro/coremark-pro-sh-run.in.patch`（最小 sh 驱动，逐
    workload 跑一次并按退出码报 PASS/FAIL）；`coremark-pro.mk.patch` 只在
    该选项打开时依赖 perl / 安装上游 Perl 结果解析脚本，否则装 sh 驱动。
    重建 rootfs 后 target 无 `/usr/bin/perl`、无 `/usr/lib/perl5`，
    `--check-repro` rc=0，cjpeg-rose7-preset 等可直接运行。
  - 执行者：engineer
- **2026-12-11 `m23-userland-007`**
  - 摘要：撤掉目标侧 `-fno-builtin-log*`/`-Wl,--threads=1` 规避。删除
    `package/stress-ng/stress-ng.mk.patch`（内容只有
    `-fno-builtin-log10{,f,l}`/`-fno-builtin-log2{,f,l}`）并从 `series`
    移除；`package/python3/python3.mk.patch` 去掉 `-fno-builtin-log2` 与
    `-Wl,--threads=1`，只保留 `ctypes` 条件。依据 `m23-llvm-002/004/005`
    已补 `LOG2`/`LOG10` 的 f32/f64/f128 libcall、`m23-llvm-003` 已修
    lld 并行重定位堆损坏。重建 rootfs（两棵干净树 `--check-repro` rc=0），
    stress-ng 无 flag 编译/链接/运行 rc=0；私有树 python3 无 flag 编译、
    libpython 默认多线程链接 rc=0。
  - 执行者：engineer
- **2026-12-11 `m23-userland-004`**
  - 摘要：rootfs 增**构建工具集 + 可再分发基准**（`dadao_vast_defconfig`：
    `BR2_PACKAGE_BUSYBOX_SHOW_OTHERS` + make/bash/coreutils/util-linux/file/
    which/tar/gzip/xz/zstd，及 dhrystone/whetstone/lmbench/coremark-pro/
    stress-ng）。新增 `package/libtirpc/0003-…patch`（ld.lld 需要
    `-Wl,--undefined-version`，lmbench 在 musl 下依赖 libtirpc）、
    `package/libtirpc/libtirpc.mk.patch`（busybox 静态链接需要 staging 里的
    `libtirpc.a`）、`package/lmbench/lmbench.mk.patch`（前 ANSI C 的隐式函数
    声明在 clang ≥15 下是错误）、`package/stress-ng/{stress-ng.mk.patch,0001-…patch}`
    （DADAO 后端缺 log10/log2 libcall，关 builtin 走 libm；`branch` stressor
    的 label-as-value 在 PIE/非 PIE 下都撞 lld 未实现的重定位，退化为桩）与
    `package/pkg-autotools.mk.patch`（autoreconf 后用宿主 automake 的
    `config.sub` 覆盖了 Buildroot gnuconfig，再补一次，`dadao` 三元组才过）。
    `toolchain/cc-wrapper.sh.in` 支持 Buildroot toolchain-wrapper 的分离式
    `--sysroot <path>`，并把 staging sysroot 的 `usr/lib` 纳入 `-L`
    （readline→ncurses 首次暴露）。为恢复 `--check-repro`：新增
    `Config.in.patch` 放宽 `BR2_REPRODUCIBLE` 对 GCC 版本的依赖（外部
    clang 工具链同样支持路径映射），defconfig 打开 `BR2_REPRODUCIBLE`；
    `package/perl/perl.mk.patch` 追加 `PERL_FIX_REPRODUCIBLE_PATHS`
    （把 Config*.pl 的 `$(BASE_DIR)` 映射为 buildroot、固定 perlbug 日期），
    并新增 `package/coremark-pro/coremark-pro.mk.patch`（`.size.log` 去掉
    绝对构建目录）、`package/{file,xz}/0002-…patch`（绕开 libtool 直接链接
    `libmagic.so`/`liblzma.so`：patchelf 清 rpath 后留下的 X 填充长度随构建
    路径变化，是 `file`/`xz` 二进制差异的根因；对应 `.mk` 关掉 AUTORECONF
    以使用打补丁后的 Makefile.in）。`file.mk` 另声明 `FILE_DEPENDENCIES +=
    zstd`（configure 自动探测 libzstd，缺依赖时并行顺序决定 libmagic 特性）。
    构建入口 `build_rootfs.py` 固定 `BR2_VERSION_FULL=<锁 tag>`：patch-set
    本地 commit 哈希经 Buildroot `setlocalversion` 会进入 perl `Config` 的
    `myuname` 与 `/etc/os-release`，两棵树每次补丁集改动后都不同。
  - 执行者：engineer
- **2026-12-10 `m23-llvm-001`**
  - 摘要：**`BR2_READELF_ARCH_NAME` 改为 `DADAO`**：`patches/arch/Config.in.patch`
    的 `BR2_dadao` 默认值由 `da0` 改为 `DADAO`，使 Buildroot 的 `check-bin-arch`
    与 LLVM `readelf -h` 的机器名（本任务的 LLVM 枚举补丁）一致。该符号无
    prompt，Kconfig 会重算默认值，`dadao_vast_defconfig` 的赋值无效（只留注释）。
- **2026-12-10 `m23-userland-005`**
  - 摘要：perl / python3 交叉编译可行性验证（只验证，不进主线 defconfig）。
    新增 `support/gnuconfig/config.sub.patch`（`config.sub` 认 `dadao` CPU，
    否则每个 autotools/perl-cross 的交叉 configure 在主机三元组处就报
    `machine 'dadao-unknown' not recognized`）、
    `package/python3/{Config.in,python3.mk}.patch`（`BR2_PACKAGE_PYTHON3_CTYPES`
    选项，默认 y 保持上游语义；DADAO 无 libffi 后端时关掉即可构建无 `ctypes`
    的 python3；另加 `-fno-builtin-log2` 与 `-Wl,--threads=1` 两个目标侧规避，
    成因见补丁注释）与 `package/perl/perl.mk.patch`（`-DNO_LOCALE`：musl 的
    `setlocale(LC_ALL,"")` 组合串格式与 perl 5.40 的 glibc 式解析不兼容，会让
    perl 启动即 panic）。`toolchain/cc-wrapper.sh.in` 补 `<prefix>-cpp` 语义
    （GCC 的 cpp 只做预处理；否则 autoconf 的预处理器探测会走链接而失败）。
  - 执行者：engineer
- **2026-12-10 `m23-userland-003`**
  - 摘要：rootfs 只读 EROFS 的 Buildroot 侧改动：defconfig 增
    `BR2_PACKAGE_HOST_EROFS_UTILS`（`mkfs.erofs`/`fsck.erofs` 来自 Buildroot host
    包，不依赖宿主）与 `BR2_PRIMARY_SITE`（Buildroot 备份镜像；上游 github
    下载在本机会挂死）；`board/dadao/rootfs-overlay/{init,var/.keep}`（只读根 +
    tmpfs /tmp,/var 的校验型 `/init`）；post-build 断言 `/init` 存在且可执行。
    镜像/启动入口在 `userland/images/rootfs/`（`build.sh`、`make_image.py`、
    `make_boot_initramfs.py`、`build_boot_kernel.py`、`boot.py`）。
  - 执行者：engineer
- **2026-12-10 `m23-userland-002`**
  - 摘要：Buildroot external tree + 外部工具链适配 + 最小 rootfs。新增
    `arch/Config.in.patch`（DADAO 64 位大端 arch，`BR2_READELF_ARCH_NAME="da0"`）、
    `external/**`（`dadao_vast_defconfig`、busybox 复用 `userland/busybox` 的
    `OVERRIDE_SRCDIR` + `config.min`、coremark/embench/自建 C/C++ 三个负载、
    `board/dadao/**` overlay 与 post-build 的 `ld-musl-dadao.so.1`）、
    `toolchain/cc-wrapper.sh.in`（GCC 形状 wrapper → clang/llvm + musl sysroot），
    以及构建入口 `userland/images/rootfs/{build_rootfs,make_manifest}.py`。
    不编内核；`SOURCE_DATE_EPOCH=0` + 逐文件 sha256 manifest（无时间戳）。
  - 执行者：engineer
- **2026-12-10 `m23-infra-004`**
  - 摘要：**建立 Buildroot 补丁树空首态**（`ADR-0071 D1/D2`）：`patches/.gitkeep` + `series` 零条目（合法首态，`docs/Process-01`「空补丁集首态」）；manifest 新增 `buildroot` 条目（GitLab `buildroot.org/buildroot`，tag `2025.02.20` → peeled commit，`shallow = true`），`patch_dir`/`patch_series` 指向本目录。上游只在 `.cache`/`.work/source`；external tree 与外部工具链适配由后续任务落地。
  - 执行者：engineer
