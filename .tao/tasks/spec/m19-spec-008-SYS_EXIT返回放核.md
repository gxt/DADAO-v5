# m19-spec-008: FPGA 形态下 `SYS_EXIT` 可返回监视器等下一次放核

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-007`（交付机制两形态）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始

## 背景（用户 2026-12-04 裁定）

M19 板级每例都要重烧（~38 s/例），用户批准「多放核」方案（`m19-chipyard-025`）：FPGA 形态下 `SYS_EXIT` 写完全部结果后**返回监视器的放核轮询**，宿主清 `MAILBOX` → 写下一例 → 重新放核。

这改动了一个现行语义：`SYS_EXIT`「写完即停机」。需在 spec 里写清 **FPGA 形态允许实现选择**「停机」或「返回监视器等待下一次放核」，且 `EXIT_BLOCK`/签名/退出码仍须在返回前写完（宿主以「`EXIT_BLOCK` 有效 + `tohost` 应答」判完成）。

## 目标

1. `spec/Kaiwu` §5.5（停机）与 §6.2.1/§6.4：
   - 增加一段「FPGA 形态：`SYS_EXIT` 的结果登记完成后，允许 `cfx_hmon`/runtime **返回放核轮询**而非永久停机；宿主通过 `MAILBOX` 撤销/重写触发下一例」；
   - 明确**不改变** `EXIT_BLOCK`（`+0x30` 原因码、`+0x38` 退出码）、签名与宿主判定顺序（结果必须先落定，再返回）；
   - 明确该形态**不适用于仿真**（仿真仍短路过 trap、按 `IP+=4`/停机原语义）。
2. `.tao/contracts/contract-semihosting.md` 同步（版本不升）。
3. **不升版本号**；不改实现。

## 验收（逐条贴真实 rc）

1. spec 可 grep 到「返回放核轮询」「`MAILBOX` 撤销」「结果先落定再返回」三段语义；与 §5.5 原「停机」表述明确区分形态。
2. `check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-*`、`check-knowledge-refs`、`check-manifests-guard` rc=0。
3. **可达 FAIL**：把「结果先落定再返回」删掉 ⇒ 断言红；还原回绿。
4. 不改 RTL/测试源码；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。
