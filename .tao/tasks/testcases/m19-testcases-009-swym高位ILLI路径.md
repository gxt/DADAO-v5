# m19-testcases-009: `swym` 高位非零的 ILLI 路径与 hmon 返回策略（ISS-542）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-chipyard-003`（新语义）、`m19-testcases-007`
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待开始

## 背景

`ISS-542`：`tests/inst/12-misc/swym_oiii_imm.S` 在 chipyard 手跑**超时**——新语义下高位非零的 `swym` 进 `ILLI`，hmon 默认返回后回到 BootROM 重启，用例等不到 `SYS_EXIT`。

## 目标

1. 先定性：该用例**应有的期望路径**是什么——
   - 若「高位非零 = 非法」是 spec 语义，则用例应断言 `ILLI`（例如进入 hmon 后被框架终止并给出退出码），**不是**重启；
   - 若该编码合法，则 RTL/解码器有 bug（另立任务）。
   给 spec 条款出处（`SimRISC-*` 的 `swym` 编码 + `Kaiwu §4.4`/`§7.1` 的 ILLI 退出码）。
2. 按定性结果二选一落地：
   - 用例侧：把该例改为断言 ILLI 路径（hmon 处理 → 固定退出码），并更新签名/期望；
   - 框架侧：hmon 默认返回策略改为「非法指令 ⇒ 终止并报告」而非重启（限 Tiny 测试形态）。
3. 同步 `tests/inst` 代表集（若改动该例）与 `m19-testcases-007` 的签名数据。

## 验收（逐条贴真实 rc/输出）

1. 该用例在 chipyard 上**不再超时**：给退出码与签名，且与 QEMU 一致（或明确说明两平台差异及原因）。
2. 定性依据：spec 条款 + 现有实现行为对齐，写进完成区。
3. **可达 FAIL**：把期望退出码改一字节 ⇒ 该例红；还原回绿。
4. 门控：`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-inst-macro-scope` rc=0。
5. 关闭 `ISS-542`；不改 RTL 语义（若确属 RTL bug，停下列任务并写「待裁定」）；不升版本号；不提交 git。
6. 完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；向量与期望值须独立派生自 `spec/`。
