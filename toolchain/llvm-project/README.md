# LLVM 组件（llvm-project）

DADAO 的 LLVM 后端（MC 层 + 后续 CodeGen）。上游基线与补丁序列由 `一级 .manifests.toml 的 [[component]] 段` 锁定；工作树由 `make fetch` + `make apply-series` 在 `.work/source/llvm-project` 建立。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），清单见 `series`。
- 规范：`docs/Process-01-组件补丁组织与构建编排.md`；上位决策：`ADR-0002 D4`（rev. 2026-09-23）。
- 规模：**以 `series` 行数为准**（`wc -l toolchain/llvm-project/series`；不在此写死计数）；新增/修改按各 patch 是否含 `new file mode` 统计。
- 规模（2026-09-23 M1 重整后）：**36 份** = 新增 32 + 修改 4。
- 主要内容：`DADAO` target 注册与骨架、寄存器/指令 TableGen、AsmParser、反汇编器、`wyde-position` 操作数解析修复、ELF `e_flags` 设置；**clang target + driver/sysroot + 聚合 ABI**（`clang/lib/Basic/Targets/DADAO.{h,cpp}`、`clang/lib/Driver/ToolChains/DADAO.{h,cpp}`、`clang/lib/CodeGen/Targets/DADAO.cpp`，`LLVM-063t`）；另有多处对上游既有文件的修改（`llvm/CMakeLists.txt`、`TargetParser/{Triple.h,Triple.cpp,TargetDataLayout.cpp}`、`clang/lib/{Basic,Driver,CodeGen}/…`）。

## 校验

```
make check              # 含 check-patch-tree（五断言）
python3 tools/infra/check_patch_tree.py
```
