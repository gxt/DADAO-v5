# m19-testcases-011: 重生成 inst 签名数据（`tests_inst_tiny.lds` 漂移）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-006`（增加了 `.text.semihost_tohost` 段）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始

## 背景

`m19-fpga-006` 给 `tests/ee-tiny/tests_inst_tiny.lds` 增加了 `.text.semihost_tohost` 段（板级 tohost 客户端），但**没有重新生成 inst 签名数据**。现场：

```
python3 tools/testcases/inst/check_inst_sig.py --data-only
check-inst-sig: DATA-FAIL: inputs.sha256:1 行不一致：
  生成='a1cd9f8b…  tests/ee-tiny/tests_inst_tiny.lds'
  入库='22d4a6e1…  tests/ee-tiny/tests_inst_tiny.lds'
```

即 `tests/data/inst-signature/inputs.sha256` 记录的 lds sha 与现场不符。该执行门控已退役（`m17-testcases-003`），现在只有 `make inst-signature-data` 负责重生成；但**数据漂移本身是事实**，会让任何按该数据比对的路径失真。

## 目标

1. 用 `make inst-signature-data`（或 `check_inst_sig.py --write`）重生成 `tests/data/inst-signature/` 下的槽级判据与 `inputs.sha256`。
2. 核对：重生成**只**改变与 `.text.semihost_tohost` 相关的期望（lds sha 及其影响到的槽），**逐槽签名值**是否真的不变——若变，逐条解释（板级客户端段不参与 inst 用例执行，预期不变）。
3. 用 `--data-only` 复核 rc=0；并跑一次 `check-idl`（L2 承担槽级判据）确认没被这次重生成带红。

## 验收（逐条贴真实 rc/输出）

1. 重生成前后 `git diff` 的**逐文件摘要**：哪些文件变了、变了几行；`inputs.sha256` 的 lds 行由旧 sha 变为 `a1cd9f8b…`。
2. `check_inst_sig.py --data-only` rc=0。
3. **可达 FAIL**：手工把 `inputs.sha256` 改回旧值 ⇒ DATA-FAIL（贴输出）；还原回绿。
4. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-knowledge-refs` rc=0。
5. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。
