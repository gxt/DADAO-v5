# m19-testcases-014: semihosting 调用点统一改写为 `trap cfx_hmon`

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-spec-007`（spec 收紧；用户已裁定 A）
**可并行分片**：否
**预估**：2–4 h
**档位**：中改
**状态**：待开始

## 背景

用户 2026-12-04 裁定 **A**：semihosting 必须是 `trap cfx_hmon`。当前仓库有 **77 个文件**用 `trap cfx0, 0x3FFxx`（`tests/arch/hart/cfx15*.S`、`tests/arch/time/*`、`crt0`、`signature.inc`、`inst_test.inc` 等）。

## 目标

1. 机械改写：`trap cfx0,` → `trap cfx_hmon,`（**仅** semihosting 窗口的调用点，即 `immu18[17:8]==0x3FF` 那些；`trap cfx0` 的其它用途不动——先 grep 判定，逐条分类）。
2. 确保**语义不变**：仿真侧短路判定不看 cfxha（改后仍短路）；QEMU/gem5 也不看 cfxha。三方逐例对拍证明「改前/改后签名一致」。
3. 重生成 `tests/data/inst-signature/` 与 `tests/case-ledger.tsv`；`--data-only` rc=0。
4. 列出完整改写清单（文件数、命中行数）与「判定为其它用途、未改」的清单。

## 验收（逐条贴真实 rc/输出）

1. 改写前后 `git diff` 摘要；`grep -rn "trap[[:space:]]*cfx0,[[:space:]]*0x3FF"` 后为 **0 命中**。
2. 三方（IDL/QEMU/gem5/chipyard）**逐例签名一致**（改前 vs 改后）：抽 ≥5 例（含 `tests/arch/hart/cfx15.S`、`crt0`/`signature` 驱动的 inst 例）给 md5 对照。
3. `--data-only` rc=0（槽数不变）；`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope` rc=0。
4. **可达 FAIL**：把某一处改回 `cfx0`（在**新 spec** 下应为非法）⇒ 该例在 enforcing 平台上红（若平台尚未 enforcing，则用 grep 断言 + 说明）；还原回绿。
5. 不改 RTL/spec 正文、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；`tests/inst` 是跨会话共享面（M20 也在改）——合入前 rebase，数据由统一收口任务核对。
