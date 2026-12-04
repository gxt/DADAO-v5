# m19-testcases-017: `trap_semihosting` 三条哨兵按交付形态收口

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-spec-007`（两形态）、`m19-chipyard-024`（FPGA 经 hmon）
**可并行分片**：是（只动 `tests/inst/00-isa-design/trap_semihosting.S` 与必要宏；不与组件写者冲突）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（`m19-fpga-010` 板级实测暴露）

`tests/inst/00-isa-design/trap_semihosting.S` 有 3 条「hmon 帧未被改写」哨兵断言：

- L48 `__VERIFY_MEM 1, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, SEMI_FRAME_SENT`
- L49 `__VERIFY_MEM 1, HMON_DATA_BASE, HMON_FRAME_CAUSE_INFO, SEMI_FRAME_SENT`
- L101 `__VERIFY_MEM 5, HMON_DATA_BASE, HMON_FRAME_CAUSE_ID, SEMI_FRAME_SENT`

它们断言的是**仿真形态**语义（译码短路、不进向量）。而 `contract-semihosting §1` 明文：**FPGA 形态正常执行 trap 进 hmon 向量（CFXTRAP）**，硬件必然写 `excp_cause_id/info` 帧 ⇒ 哨兵被破坏。板上实测：原版用例 case1 检查点 1 失败即早退（FAIL/exit 1/console 0B，槽0=8 已写），`m19-fpga-010` 只能用**删掉这 3 条的派生副本**跑板（未入库）。

## 目标

1. 用例按**交付形态**条件收口，不再是「仿真专属断言」：
   - 仿真形态（译码短路）：保留「哨兵不变」断言；
   - FPGA/hmon 形态：改为**正向断言**——帧被写成 CFXTRAP，且 `cause_info` 携带 `immu18[17:8]==0x3FF` 的标记；同时保留「返回 `trap+4`」的 IP 差 8 断言。
   - 形态开关用宏（如 `DADAO_SEMIHOST_VIA_HMON`，由板级构建定义），**不得**用 `DADAO_SEMIHOST_TOHOST` 代替（本用例要发**原始 trap**，不是 `SEMI_TOHOST`）。
2. 修正文件头注释中「哨兵断言不变」的旧口径。
3. 回归：四方 275 例不回退（仿真签名不变），master 用例在板上 5 槽仍 `28fb70e5…`（**用未修改用例直接跑板**，不得再派生副本）。

## 验收（逐条贴真实 rc/输出）

1. 仿真：`trap_semihosting` 四方（IDL/QEMU/gem5/chipyard）PASS，签名 `bafaa82e…` 不变；`check-idl 275/275`。
2. 板级：**master 用例原样**跑板 5 槽 PASS（console/sig 40 B `28fb70e5…`），INV 形态（hmon）断言生效；给板级日志。
3. **可达 FAIL ≥2**：① 把 hmon 形态期望的 `cause_info` 标记改错 ⇒ 板上/仿真红；② 仿真形态删一条哨兵断言 ⇒ 红；均还原回绿。
4. 门控：`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope`/`check-knowledge-refs` rc=0；`--data-only` rc=0（计数不变）。
5. 不改 RTL/spec/契约、不升版本号；不提交 git；主树零写入；完成区 ≤30 行；门控在完成区写完后重跑。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d（最小载荷、用完即清、自动重烧 ≤3、不上下电）。
