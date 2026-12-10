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
- **当前补丁**：`arch/Config.in.patch` 增加 DADAO 架构（`BR2_dadao`：64 位、大端、
  `BR2_READELF_ARCH_NAME="DADAO"`；上游 2025.02 无该架构）。该符号无 prompt，
  Kconfig 从 arch 默认值重算，defconfig 不能覆盖（`m23-llvm-001`）。

## 目录

| 路径 | 职责 |
| --- | --- |
| `patches/` | 补丁纯镜像（当前 `arch/Config.in.patch`） |
| `series` | 补丁清单 |
| `external/` | Buildroot external tree（`external.desc`/`external.mk`/`Config.in`、`configs/dadao_vast_defconfig`、`board/dadao/**`、`package/**`） |
| `toolchain/cc-wrapper.sh.in` | 外部工具链 wrapper 模板（clang + musl sysroot → GCC 形状；运行期渲染） |

## 外部工具链（D4）

- **external toolchain = 本仓 clang + musl sysroot**，不下载 GCC/Bootlin 工具链。
- Buildroot 的探测是 GCC 形状；构建入口按模板生成 `<prefix>-gcc/g++/ar/ld/strip/…`
  wrapper（sysroot = musl 公开头 + 锁定内核 uapi + musl 库的 GNU 布局副本），
  探测/编译/链接细节见 `toolchain/cc-wrapper.sh.in` 的头注释与
  `userland/images/rootfs/README.md`。
- **不编内核**（`BR2_LINUX_KERNEL` off）。
