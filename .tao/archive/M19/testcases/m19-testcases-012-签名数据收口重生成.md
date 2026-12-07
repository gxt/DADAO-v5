# m19-testcases-012: inst 签名数据随 `tests/inst` 收口重生成

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-testcases-011`
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：已验证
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

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本 `sig_md5` 只读 stdin，传文件路径会算空 md5 | ✅已修 | 增加「文件 / `-`(stdin)」双分支 | 重跑 C 组 3 项 PASS（`bafaa82e…`/`f15c7d3e…`/`3d23a0ed…`） |
| 任务书预估 4695 槽与现场 4700 不符 | ✅查明（非缺陷） | 完成区说明 +5 槽来自 `m20-testcases-059` | `--data-only` 275/4700 且 case-ledger 对账一致 |
| 任务书预期「相对 011 语义零变化」不成立 | ✅查明（前提过期） | 逐条归因 12 槽/1 镜像变动到 015/051/059/013 | 完成区验收结果 2；证据 D1–D5 断言 |
| `--write` 无 diff（数据已由 m20-059 重生成） | ✅查明（非缺陷） | 保留幂等校验并以 011 基线做实质比对 | A1 前后 md5 相同；证据脚本 23/23 PASS |

判决：全部 finding 已处置（3 项为事实澄清），数据无未归因语义变化；状态置「待验收」。

### 第 1 轮 reviewer 验收

- **幂等（我重跑）**：`check_inst_sig.py --write` rc=0（275 镜像 / 4700 槽，relation=39 table=8 value=4653）；写前后 md5 `665c8715…`/`5443d651…` 与 `git show HEAD:` 逐字节相同、`git status` 空。`--data-only` rc=0（275 镜像 / 4700 槽；`.S` 现场 275、数据行 4700、`inputs.sha256` 287 行均现场派生核对）。
- **证据脚本**：运行期证据目录内的 `run.sh` 重跑 rc=0（23 PASS / 0 FAIL）；在主工作树执行 rc=2 拒绝（仓库根判据成立）。
- **独立注入**：改末条数据行（非脚本 E 段的首条）⇒ `--data-only` rc=1 `DATA-FAIL: expected.tsv:4705`；注入态重跑 `run.sh` rc=1（A1 md5 `760184da…`→`665c8715…`）；`cp` 还原 md5 相等 ⇒ `run.sh` rc=0（23/0）、`--data-only` rc=0，工作树 status 空。
- **归因（对 011 `962ad9cac` 现场重算）**：ADDED 13 / REMOVED 1 / CHANGED 9，净 +12 槽 +1 镜像（`trap_semihosting` +5、`rb2rb/rd2rd/rf2rf` 各 +1、`or.w` 2 + `set.zw` 3、`trap_ciii_cfx` −1 且 slot1 `0x5a5a…`→`0x1`），与完成区逐条一致；`git show` 抽查 4 条：`751812db3`、`a599c0800`、`91b86b972`、`35fa7c69d`。
- **语义 md5**：`trap_semihosting` `bafaa82e…`（基线 `751812db3`）、`st.o_rrii_rb` `f15c7d3e…`、`add.si_riii_rb` `3d23a0ed…`（基线 `962ad9cac`）均一致。
- **门控**：check-case-ledger（5911）、check-tests-index（515）、validate-vectors（156/156、275 .S）、check-knowledge-refs、check-inst-macro-scope rc=0；`check-idl` rc=0（275/275）。
- **变更集**：status ∪ `53fc387f7..HEAD` = 仅本任务书；spec/契约/版本号零改动；主树 status 开审/收审逐行相同（各 2 条未跟踪）。
- **约束与完成区**：只读、未提交 git、未占板、未改 RTL/spec/契约；完成区 14 行，如实写「`--write` 无 diff、数据由 `91b86b972`（m20-059）收口」，未声称本次重生成；276/274/10 条 hash 计数与现场一致。
- **判决：Accepted**。任务书验收 2 的「相对 011 语义零变化=0」前提已过期（011 数据本身滞后于已合入的 051），工程师已披露并逐条归因，非规避。

## 完成区

**测试结果**：证据脚本 23/23 PASS，rc=0（含注入红/还原绿）；`--data-only` rc=0；`check-idl` 275/275 rc=0。
**修改文件**：仅本任务书（状态/审阅记录/完成区）；`tests/data/inst-signature/{expected.tsv,inputs.sha256}` 经 `--write` 后与 HEAD 逐字节相同（md5 `665c8715…`/`5443d651…`），无数据改动。
**验收结果**：
1. `--write` rc=0 且幂等：275 镜像 / 4700 槽（value 4653 / table 8 / relation 39）；任务书预估 4695 未计 m20-059 的 5 槽（or.w 2 + set.zw 3）。数据已在 `91b86b972`（m20-testcases-059 合入时）重生成，覆盖 058 头注释批漂移，故本次无新增 diff。
2. 相对 011 基线（`962ad9cac`，274 镜像 / 4688 槽）净 +12 槽、+1 镜像：`trap_semihosting.S` +5（m19-015）；`rb2rb/rd2rd/rf2rf_orri` 各 +1（m20-051，rf2rf 另含 relation 顺延）；`or.w` rb/rd 各 +1、`set.zw` rb +2/rd +1（m20-059）；`trap_ciii_cfx.S` −1 且 slot1 `0x5a5a…`→`0x1`（m19-013 删 semihosting 段）。槽级明细：ADDED 13 = trap_semihosting 1–5（015）+ rb2rb 11/rd2rd 12/rf2rf 12（051）+ or.w rb/rd 15、set.zw rb 15,16/rd 16（059）；REMOVED 1 = trap_ciii 9（013）；CHANGED 9 = rf2rf 10–11 换位（051）+ or.w rb/rd 14、set.zw rb 14、rd 13–15（059）+ trap_ciii 1（013）。`undi_reserved.S` 无槽 ⇒ expected 唯一镜像 274，脚本按 `.S` 计 275。
3. 三方抽查语义 md5 与改前一致：trap_semihosting `bafaa82e…`（基线 015）、st.o_rrii_rb `f15c7d3e…`、add.si_riii_rb `3d23a0ed…`（基线 011）。
4. `inputs.sha256` 287 条（011 为 286）：新增 `trap_semihosting.S`；276 条 hash 变 = 274 个旧 `.S`（058 头注释批，含 013/051/059）+ `inst_test.inc`/`signature.inc`（010/014/016）；10 条不变（lds + 8 册 `.inc` + `machine-tiny.inc`）。
5. 可达 FAIL：expected.tsv 首条 expected 末位 `0→1` ⇒ `DATA-FAIL: expected.tsv:6` rc=1；`cp`+md5 还原 `665c8715…` ⇒ rc=0。
6. 门控 rc=0：check-case-ledger（5911）、check-tests-index（515）、validate-vectors（156/156、275 `.S`）、check-inst-macro-scope、check-knowledge-refs；另 check-idl 275/275。
7. 未改 RTL/spec/契约、未升版本号、未提交 git；主树仓库文件零写入（仅 worktree 内 `.work`/`.dadao` 软链到主树运行期目录，证据落在其中）。
**新发现/坑**：058/059 已在合入时重生成签名数据，本任务开工即 `--data-only` 绿；收口类任务应先看 `tests/data` 最近提交，避免误判「仍有漂移」。`expected.tsv` 数据行 = 槽数，但脚本「镜像数」按 `.S` 计（含 0 槽的 `undi_reserved.S`）。
**遗留问题**：无。
