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
- **当前补丁**（`series` 5 条）：
  - `arch/Config.in.patch`：增加 DADAO 架构（`BR2_dadao`：64 位、大端、
    `BR2_READELF_ARCH_NAME="DADAO"`；上游 2025.02 无该架构）。该符号无 prompt，
    Kconfig 从 arch 默认值重算，defconfig 不能覆盖（`m23-llvm-001`）。
  - `support/gnuconfig/config.sub.patch`：`config.sub` 认 `dadao` CPU。
    上游 2024-01-01 版对 `dadao-unknown-linux-musl` 直接报
    `machine 'dadao-unknown' not recognized`；Buildroot 用这份 `config.sub`
    覆盖每个 autotools 包（`CONFIG_UPDATE`）与 perl 源树，所有交叉 configure
    都经过它，故必须在此补（`m23-userland-005`）。
  - `package/python3/{Config.in,python3.mk}.patch`：新增
    `BR2_PACKAGE_PYTHON3_CTYPES`（默认 y，选中 `libffi`）。上游把
    `select BR2_PACKAGE_LIBFFI` 写死，而 libffi 按 `configure.host` 的架构表
    逐架构种后端，**无 DADAO 后端**（`src/` 下没有该目录，`configure` 直接
    `libffi has not been ported to …`）。关掉该选项时 python3 不带 `ctypes`
    构建（`py_cv_module__ctypes=n/a`），其余模块不受影响（`m23-userland-005`）。
  - `package/perl/perl.mk.patch`：目标侧 `-Dccflags="… -DNO_LOCALE"`。musl 的
    `setlocale(LC_ALL,"")` 返回只列值的组合串（`C.UTF-8;C;C;C;C;C`），perl 5.40
    按 glibc 的 `LC_CTYPE=…;…` 解析，启动即 panic（`needs an '=' to split
    name=value`）；目标无 locale 数据，故按 perl 的 `NO_LOCALE` 开关构建
    （`m23-userland-005`）。

**结论（perl / python3，`m23-userland-005`）**：两者都能由本仓 clang +
musl sysroot 交叉构建并在 `qemu-dadao`（linux-user）下跑通——`perl -e 'print
6*7,"\n"'` 与 `python3 -c 'print(6*7)'` 均输出 `42`、rc=0；perl 走 perl-cross
（`--target-tools-prefix`），python3 用 `host-python3` 作构建期解释器，均不需要
目标侧 GCC。两者只作可行性验证，**未进
`dadao_vast_defconfig`**。移植代价（全部落在上面的补丁里，均已注明成因）：

- python3 无 `ctypes`（libffi 按架构种后端，无 DADAO）；
- python3 追加 `-fno-builtin-log2`：clang 把 `log2()` 变成 `llvm.log2.f64`，而
  DADAO 后端只注册了 `LOG`/`LOG10` libcall，codegen 直接报
  `no libcall available for flog2`；
- python3 链接追加 `-Wl,--threads=1`：ld.lld 并行重定位扫描在共享 libpython
  （700+ 对象）上堆损坏（`realloc(): invalid old size`）；
- perl 以 `-DNO_LOCALE` 构建：musl 的 `setlocale(LC_ALL,"")` 返回
  `C.UTF-8;C;C;C;C;C` 这类「只列值」的组合串，perl 5.40 按 glibc 的
  `LC_CTYPE=…;…` 解析并 panic（`needs an '=' to split name=value`）。

后三条是工具链/上游的缺口，不是本组建树的缺陷；对应修复建议见任务书
`m23-userland-005` 的「遗留问题」（LLVM 侧补 libcall、lld 并发修复、perl 的
LC_ALL 解析或 musl 组合串格式）。

## 目录

| 路径 | 职责 |
| --- | --- |
| `patches/` | 补丁纯镜像（当前 5 条，见上） |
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
