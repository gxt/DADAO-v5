# m19-testcases-012: inst 签名数据随 `tests/inst` 收口重生成

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-testcases-011`
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始
**派发条件**：`tests/inst` 的并行改动（M20 的迁移/注释清理）收口后
**已知在跑**：`m20-testcases-051`（寄存器复制 32 元素边界）**已合入**（`a599c0800`，就是让本任务数据过期的那笔）；`m20-testcases-050`（cfx02 期望表重派生）**仍在跑**，等它收口再动。

## 背景

`m19-testcases-011` 已重生成过一次签名数据（274 镜像 / 4688 槽）。但 `tests/inst` 是**共享目录**，并行会话仍在改：合入后 `check_inst_sig.py --data-only` 又报不一致——

- `expected.tsv:1084`：`02-reg-copy/rb2rb_orri_rb.S` 的来源行号 `21 → 30`
- `inputs.sha256:60`：同一文件的内容 hash 变化（`c40890f3… → 0bafe296…`）

说明该文件在 `m19-testcases-011` 生成数据之后又被改过。**每次 `tests/inst` 变动都会让签名数据过期**，需要在下一次稳定点重生成，否则该比对不可信。

## 目标

1. 等 `tests/inst` 的并行改动停下（`git log --oneline -5 -- tests/inst` 至少 30 分钟无新提交、且无其它 worktree 正在改该目录）。
2. 重跑 `make inst-signature-data`，直到 `check_inst_sig.py --data-only` rc=0。
3. 逐类核对这次变化：只应是**来源行号/hash**，`kind/value/detail` 语义零变化；若有语义变化，逐条追溯到来源提交。
4. 与 `m19-testcases-011` 的数据比较，说明新增/删除槽（预期 0）。

## 验收（逐条贴真实 rc/输出）

1. `--data-only` rc=0；`expected.tsv` 行数与槽数与 011 一致（除行号）。
2. 语义零变化的证据：按 path/slot/kind/value/detail 与 011 逐行比对，ADDED/REMOVED/CHANGED 均为 0（行号列除外）。
3. **可达 FAIL**：把某条 hash 改回旧值 ⇒ DATA-FAIL；还原回绿。
4. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-knowledge-refs`、`check-idl` rc=0。
5. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；**只在共享目录静止时做**，避免与并行会话互相覆盖。
