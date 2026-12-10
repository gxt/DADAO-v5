# Buildroot（userland/buildroot）changelog

列表式（不用表格）+ 按里程碑分节；体例见 `docs/Process-01`，形态由 L1
`check-component-changelog` 校验。

## M23

- **2026-12-10 `m23-llvm-001`**
  - 摘要：**`BR2_READELF_ARCH_NAME` 改为 `DADAO`**：`patches/arch/Config.in.patch`
    的 `BR2_dadao` 默认值由 `da0` 改为 `DADAO`，使 Buildroot 的 `check-bin-arch`
    与 LLVM `readelf -h` 的机器名（本任务的 LLVM 枚举补丁）一致。该符号无
    prompt，Kconfig 会重算默认值，`dadao_vast_defconfig` 的赋值无效（只留注释）。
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
