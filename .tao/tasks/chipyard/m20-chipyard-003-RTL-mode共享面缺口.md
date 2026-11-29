# m20-chipyard-003: RTL mode/共享面缺口（Vast cfx3/cfx4、Tiny cfx3/cfx63；暂不派）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：**`m19-chipyard-005`（迭代除法 RTL）合入后再派**（同一 chipyard 组件写者，避免与 M19 冲突；暂不派）
**可并行分片**：否（chipyard 组件写者）
**预估**：4–8 h
**档位**：大改（RTL，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有树 + 探针；不改其它引擎）

## 背景（ISS-m20-018 的非 cfx1 部分）

RTL 的 mode/共享面缺口（`m20-integ-002` 实测，477 条已登记差异的主体）：

- ① Vast cfx3/cfx4 的 `cg0–cg2`、`cg3 rc12` 返回 `CFXREG`（QEMU/gem5 通过）；
- ② Tiny cfx3/cfx63 同类 mode rows + cfx3 `cg15 rc3`；
- ③ Vast cfx1 `jmon` 未实现 —— **本件不覆盖**（用户 2026-11-29 裁定 Vast 不实现 cfx1，矩阵已由 `m20-testcases-020` 收口）。

期望见 `tests/data/cfx/three-way-report.md`。处置：按 `DADAO-12 §3.1–§3.3` 补 RTL 共享面/模式行（`switch_run_mode`/`excp_vector` 复位 2/0、`cg3 rc12` 委托面、`cg15 rc3` 异步掩码），补探针。

## 目标

1. 补 Vast cfx3/cfx4 的 `cg0–cg2` 共享面 + `cg3 rc12`；Tiny cfx3/cfx63 同类 mode rows + cfx3 `cg15 rc3`。
2. 复位/模式值符合 `DADAO-12 §3.1–§3.3`（`switch_run_mode`=2、`excp_vector`=0 等）。
3. 补探针断言（负控可达 FAIL）。

## 范围（真源与落点）

- `components/chipyard/patches/**`（Wuming RTL 的 cfx 寄存器/decoder；改 patch 源，不直接改工作源码树）。
- 探针（`tools/chipyard/` 或 `tools/testcases/` 对应断言）；`components/chipyard/changelog.md`、本任务书。

## 约束

1. 独立 `git worktree`（分支 = `m20-chipyard-003`）；**暂不派，等 `m19-chipyard-005` 合入后再派**；不提交 git。
2. 届时用私有树：`tools/infra/private_source.sh chipyard m20-chipyard-003` → 改补丁 → 删源树 → fetch → apply_series → rebuild；判据 `check-patch-tree` chipyard 段 0 problem + 探针；不改 qemu/gem5/linux/LLVM/spec/契约。
3. 期望值以 `DADAO-12 §3.1–§3.3` + `tests/data/cfx/three-way-report.md` + 矩阵（cfx1 已 not-applicable）为准。

## 验收（逐条贴真实 rc）

1. 修复后：Vast cfx3/cfx4 `cg0–cg2`/`cg3 rc12`、Tiny cfx3/cfx63 mode rows + `cg15 rc3` 读回符合 `DADAO-12 §3.1–§3.3`。
2. 探针断言 PASS；`check-patch-tree` chipyard 段 0 problem；`check-component-changelog` rc=0。
3. **可达 FAIL ≥1 路**：注入把某共享面改回 `CFXREG` ⇒ 探针红；`cp`+md5 还原重建回绿。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
