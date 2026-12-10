# m23-llvm-001: llvm-readelf 显式显示名 DADAO

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-infra-004`/`m23-userland-002`（Buildroot external toolchain 已用 `<tuple>-readelf` 指向 `llvm-readobj`）
**可并行分片**：否（LLVM 组件 + Buildroot 配置）
**预估**：4–8 h
**档位**：中改/组件（复核 ≤40 min）
**状态**：待开始

## 背景

现状：`EM_DADAO = 0x0DA0`（`contract-elf §1.3`）。Buildroot 的 `TARGET_READELF` 是 `output/host/bin/dadao-unknown-linux-musl-readelf` → `output/toolchain/bin/...-readelf` → 本仓 `.dadao/cross-toolchain/bin/llvm-readobj`。

- 以 `llvm-readobj`（或 `llvm-readelf`）调用：LLVM 风格，`Machine: 0xDA0`。
- 以 `<tuple>-readelf` 调用：LLVM 按 argv[0] 走 **GNU 风格**；`EM_DADAO` 未在 `ElfMachineTypeDefs` 中登记 ⇒ `toStringOrHex(0x0DA0, lower=true)` ⇒ `Machine: da0`（`0xDA0` 的小写 hex，不是名字）。
- Buildroot `BR2_READELF_ARCH_NAME="da0"` 只是迎合该回退；`check-bin-arch` 实际比对该字符串。

用户 2026-12-10 裁定：**显式显示名用 `DADAO`**。

## 目标

1. 在 `components/llvm-project/patches/llvm/tools/llvm-readobj/ELFDumper.cpp.patch` 增加 `ENUM_ENT(EM_DADAO, "DADAO")`（放在机器名表合适位置），使 `llvm-readelf`（GNU 风格）与 `llvm-readobj`（LLVM 风格）都打印 `Machine: DADAO`；机器号仍 `0x0DA0`。
2. `userland/buildroot/external/configs/dadao_vast_defconfig` 的 `BR2_READELF_ARCH_NAME` 改为 `"DADAO"`。
3. **永久门控**：新增/扩展现有静态门控（如 `check-arch-self-test` 或 `check-inst-asm` 附近）断言：
   - 用 `<tuple>-readelf -h` 对一个 DADAO ELF 输出 `Machine: DADAO`（不是 `da0`/`0xDA0`）；
   - `dadao_vast_defconfig` 的 `BR2_READELF_ARCH_NAME="DADAO"`。
   删 LLVM 补丁条目 ⇒ 门控红（回退到 `da0`）。
4. 重建 `install-host`（使 `llvm-readobj` 生效），重建 Buildroot rootfs，确认 `check-bin-arch` 用 `DADAO` 通过（不再依赖 hex 回退）；`file(1)` 仍显示 unknown 属宿主 binutils，记录即可。
5. 不改 `contract-elf` 的机器号/版本语义；不改 QEMU/gem5/内核。

## 验收标准（逐条贴真实 rc/输出）

1. `llvm-readelf -h <DADAO ELF>` 与 `llvm-readobj -h <DADAO ELF>` 均 `Machine: DADAO`；`<tuple>-readelf -h` 同样 `DADAO`。
2. `BR2_READELF_ARCH_NAME` 实测 `"DADAO"`；Buildroot 构建 rc=0，`check-bin-arch` 对该 target 的 DADAO 二进制 PASS（贴日志，证明不是「readelf 失败→跳过」的假绿）。
3. 新门控 rc=0；删 LLVM 枚举补丁条目（或改回 `da0` 配置）⇒ 门控红；`cp`+md5 还原后回绿。
4. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；`check-component-changelog` rc=0（LLVM changelog 一条）。
5. 组件 manifest 版本号（如有）不擅自升级；若需升号，停下写「待裁定」。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、`userland/buildroot/**`、必要门控脚本；不改 spec/契约；不 commit/push；临时目录 `/tmp/opencode/m23-llvm-001/`。
- LLVM 补丁用私有树 + `make_patch` 导出；禁手改 `.patch`。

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
