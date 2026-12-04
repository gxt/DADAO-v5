# m19-testcases-019: `tests/ee-vast` 残留 semihosting 收口（3 处 `cfx_umon`）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-testcases-014`（tests/ 收口，漏了这 3 处）、`m19-integ-005`（仿真收紧后会暴露）
**可并行分片**：是（只动 `tests/ee-vast/*.S` 与必要探针/期望）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（`m19-integ-004` 复核发现）

`m19-testcases-014` 声称「`tests/` 非 `cfx_hmon` semihosting = 0」，但仍有 3 处（`.if *_MARK` 守卫内）：

- `tests/ee-vast/hmon_k0_vast.S:51`：`trap cfx_umon, 0x3FF00`（SYS_WRITE0）
- `tests/ee-vast/power_vast.S:64`：同上
- `tests/ee-vast/smon_k0_vast.S:113`：同上

它们依赖「仿真只按 `immu18` 短路」；`m19-integ-005` 把三方收紧为 `cfxha==3` 后，这些会变成普通 trap/ILLI ⇒ 探针失败。

## 目标

1. 把 3 处 semihosting 改为 `trap cfx_hmon, 0x3FF00`（Vast 有 hmon，语义正确）；若是「故意用 cfx_umon 验证 umon 向量」的用例则保留并说明，但必须**不依赖 semihosting 短路**。
2. **全仓重扫**（不只 ee-vast）：`tests/` 内所有形态的 semihosting 调用点（文本 `trap cfx*, 0x3FF`、`.if`/宏内、`.inc`、生成脚本），排除 `__pycache__`；给模式与 0 残留输出。
3. 与 `m19-integ-005` 协调：在收紧后的仿真上跑这 3 个探针 PASS；若 integ-005 未合入，先在本地用其分支验证。

## 验收（逐条贴真实 rc/输出）

1. 3 处改动 + 全仓扫描 0 残留（给模式/输出）。
2. 3 个探针在收紧后的仿真（或 integ-005 分支）PASS；H-MARK/S-MARK 构建各一。
3. **可达 FAIL**：把一处改回 `cfx_umon` ⇒ 收紧后仿真红；还原回绿。
4. 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-knowledge-refs`/`--data-only` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤20 行。

## 约束

独立 `git worktree`；**不提交 git**；与 integ-005 不同组件（tests vs qemu/gem5/chipyard）。
