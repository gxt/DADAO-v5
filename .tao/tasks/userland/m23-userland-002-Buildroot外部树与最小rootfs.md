# m23-userland-002: Buildroot 外部树与最小 rootfs

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-infra-004`（busybox 迁入 userland、Buildroot 锁/补丁树/源树已就绪）、`m23-linux-001`（内核驱动，供后续挂载）
**可并行分片**：否（Buildroot 构建单点）
**预估**：24–40 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
