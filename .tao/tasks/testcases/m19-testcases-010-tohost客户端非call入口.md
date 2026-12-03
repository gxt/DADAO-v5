# m19-testcases-010: tohost 客户端收尾改用非 `call` 入口（ISS-549）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（tohost 客户端）、`m19-fpga-007`（板级发现）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始
**方案**：已定 A（客户端改非 `call` 入口，用户 2026-12-03）

## 背景

`ISS-549`：板上 `call_iiii_ra`/`call_rrii_ra` 的签名与 sim **逐字节一致**（18/18、14/14），但 guest **不退出**——这两例的 RASOF 故障链把返回地址栈打满（`RACNT=63`、`MRPTR=0`），而收尾的 tohost semihosting 入口用 `call`（`tests/shared/asm/signature.inc`），再次触发 RASOF，形成死循环。仿真侧不暴露（DPI/trap 无此路径）。

## 目标

1. 把 tohost 客户端的**进入方式**改为不依赖 RAS 的路径：直接跳转 + 手工保存返回点（或先清/恢复 RAS 状态再 `call`，需说明哪种更安全）。
2. 保持 ABI 与语义不变：`trap` 路径（仿真默认）不受影响；只有 `DADAO_SEMIHOST_TOHOST=1` 的板级路径改变进入方式。
3. 在板上验证两例（`call_iiii_ra`、`call_rrii_ra`）：签名仍与 sim 一致**且能退出**（退出码符合用例期望）。

## 验收（逐条贴真实 rc/输出）

1. 两例在板上跑完：退出码正确、签名与 sim 逐字节一致（贴日志）。
2. 其它抽样例（含一条普通例与一条 swym 例）不回归。
3. **可达 FAIL**：把进入方式改回 `call` ⇒ 这两例超时（贴现场），还原回绿。
4. 门控：`check-tests-index`、`check-case-ledger`、`check-inst-macro-scope`、`check-knowledge-refs` rc=0。
5. **签名数据联动**：本任务改 `tests/shared/asm/signature.inc`（tohost 入口），改完必须跑一次 `make inst-signature-data` 并 `check_inst_sig.py --data-only` rc=0；**注意 `tests/inst` 正被 M20 任务（`m20-testcases-050/051`）改动**——合入前 rebase，若数据再过期由 `m19-testcases-012` 统一收口。
6. 关闭 `ISS-549`；不改 RTL/spec/契约；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级验证按 §5d（自动重烧 ≤3 次，上下电须用户在場）。
