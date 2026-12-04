# m20-testcases-059: rwii 注释审计与部分掩码用例补全

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单一写者：8 个 `.S` 载体 + 2 个生成物文件，强串行；`case-ledger.tsv` 与 `inst-signature` 数据需在同一树内幂等重生成）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（目标镜像 QEMU 跑批 + 静态门控；不涉 gem5/chipyard；`check-inst-asm` 可限定 8 个受影响镜像）

## 背景

用户 2026-12-04 发现，并随后扩大范围到「类似的 rwii 指令都检查一下」：

1. `tests/inst/03-wyde-imm/or.w_rwii_rb.S:48` 注释「`immu16=0 恒等（高 16 位不被动）`」有误，应与其 rd 镜像 `or.w_rwii_rd.S:46` 一致：「`immu16=0 且旧值非平凡 ⇒ 恒等`」。
2. `andn.w` 已有「wp1 低位字节掩码」用例（`immu16=0x00FF`），而 `or.w` 的 test13 仍是 `immu16=0x0000` 平凡恒等，**缺**「immu16 非零但只落在 wp1 低字节」的部分掩码覆盖。

本任务把范围扩大为对 `tests/inst/03-wyde-imm/` 下**全部 8 个 rwii 载体**的三类问题审计：
`andn.w_rwii_{rb,rd}.S`、`or.w_rwii_{rb,rd}.S`、`set.ow_rwii_rd.S`、`set.w_rwii_rf.S`、`set.zw_rwii_{rb,rd}.S`。

语义真源：`spec/SimRISC-03-16位立即数操作.md` §1/§2/§3 与 `idl/SimRISC-03.idl`（rwii 五条指令都在 **SimRISC-03**，不在用户口述的 SimRISC-12——SimRISC-12 是「其它指令」，此处指 SimRISC-03）。

## 目标 / 口径

三类审计 → 修注释 + 补缺失的部分掩码用例 + 重生成受影响生成物；不改 spec/契约、不顺手改无关向量。期望值一律从 `spec/SimRISC-03`/`idl/SimRISC-03.idl` 独立派生，不从引擎输出反推。

## 审计结论（三类，逐条「文件:行 / 现状 / 处置」）

### 类 1：注释与判据不一致

- **必须改**：`or.w_rwii_rb.S:48`「`immu16=0 恒等（高 16 位不被动）`」→「`immu16=0 且旧值非平凡 ⇒ 恒等`」（对齐 `or.w_rwii_rd.S:46`；「高 16 位不被动」措辞不当——or.w 任何 wpN 都只动选中 wyde，非本用例特有）。
- **核**：`or.w_rwii_rd.S:46` 已正确（「`immu16=0 且旧值非平凡 ⇒ 恒等`」），无需改。
- **风格差异（非判据错误，可选统一）**：rb 侧缺 rd 侧的括号注——`or.w_rwii_rb.S:38`「`immu16=0 ⇒ 恒等`」vs `or.w_rwii_rd.S:36`「`immu16=0 ⇒ 恒等（OR 单位元）」；`andn.w_rwii_rb.S:38`「`immu16=0 ⇒ 恒等`」vs `andn.w_rwii_rd.S:36`「`immu16=0 ⇒ 恒等（AND-NOT 单位元）」。建议统一（rb:38 各补括号注），非强制。
- 其余 6 文件注释（`set.ow`「只清该 wyde/全清」、`set.zw`「全清/高 16 位归零」、`set.w`「rf0 写无效/只写 [33:32]/[4:0]」等）与语义一致，无需改。

### 类 2：缺 immu16 部分掩码用例（按语义判断，不机械复制）

- `or.w`/`andn.w`：immu16 与旧 wyde **组合**（`|` / `& ~`）⇒ 字节粒度掩码（`0x00FF`/`0xFF00`）有意义。
- `set.ow`/`set.zw`/`set.w`：immu16 **整体写**入选中 wyde（其余置 1/置 0/保持），**无掩码语义** ⇒ 部分掩码用例不适用，**无需补**（写 `0x00FF` 即写 `0x00FF`，非掩码）。

结论：
- **必须补**：`or.w`（rb + rd 各 1）「wp1 低位字节掩码」`immu16=0x00FF`（andn.w test13 已有、or.w 缺）。
- **可选（对称性，建议非强制）**：`or.w` 补「高位字节掩码 `0xFF00`」（andn.w test5 有、or.w 缺）；由 engineer 判断，补则完成区说明并独立派生期望，不补则留待后续。
- `andn.w`（rb+rd）已覆盖 `0x00FF`/`0xFF00`/`0x0F0F`，无需补。

### 类 3：rb/rd（及 rf）覆盖差（只列，不在本件补）

- `or.w` rb↔rd、`andn.w` rb↔rd：测试项一一对称，**无覆盖差**（仅注释措辞差异，见类 1）。
- `set.zw` rb↔rd（语义一致，应为对称；现有 3 处**漏项**）：
  - `set.zw_rwii_rb.S:12`「wp1 0x9ABC 高 16 位归零（地址溢出检测用法）」——rd 缺非平凡 wp1 立即数用例。
  - `set.zw_rwii_rd.S:13`「wp3 0x8000 最高位单置」——rb 缺（rb 的 wp3 只测 `0x7FFF`/`0xFFFF`）。
  - `set.zw_rwii_rd.S:15`「连续分片写 rd19（后写覆盖先写）」——rb 缺整寄存器覆盖/连续分片写用例。
- `set.ow`：仅 rd 变体（spec §2「rb 无 set.ow」），**合理**。
- `set.w`：仅 rf 变体 + rf0(FCSR) 特殊写语义用例（test13–16），**合理**（不同寄存器类）。

## 范围

1. **修注释**（类 1 必须项）：`or.w_rwii_rb.S:48` 一行；可选统一 rb:38 两处括号注。
2. **补用例**（类 2 必须项）：给 `or.w_rwii_rb.S` 与 `or.w_rwii_rd.S` 各加 1 条「wp1 低位字节掩码」：
   - `immu16 = 0x00FF`，`wp = wp1`，旧值取**非平凡**（建议 `0xDEADBEEFCAFEF000`，其 `wp1=0xCAFE` 非平凡）。
   - 期望**独立派生**（`spec/SimRISC-03` §1 + `idl/SimRISC-03.idl` `or.w_rwii_{rd,rb}`）：
     - wyde 划分 `wp0=[15:0]`、`wp1=[31:16]`、`wp2=[47:32]`、`wp3=[63:48]`（spec §1）。
     - `old[31:16]=0xCAFE`；`or.w` 语义 = `wyde ← (旧wyde | immu16)`，其余 48 位不变。
     - `0xCAFE | 0x00FF = 0xCAFF` ⇒ 期望 `0xDEADBEEFCAFFF000`。
   - **编号顺延（保持「链例 1..N、故障例 N+1」不跳号，`scan_source.pts_ok`）**：新链例插 boundary 末（现 test13 之后、overlap 之前），编号 **14**；原 overlap `14`→`15`；原 fault `15`→`16`（「新增后最大号 = 16」即用户口述「新增 16」）。若再补 `0xFF00` 则编号继续顺延。
   - 目的寄存器选未占用普通寄存器（建议 rb19/rd19），避开保留寄存器（rb3/rb16/rb21/rb24/rb27/rb29/rb30；rd4/rd16/rd20–rd26）。
3. **重生成生成物**（改 `.S` 后必须，否则门控红）：
   - `python3 tools/infra/check_case_ledger.py --write`（重生成 `tests/case-ledger.tsv`）。
   - `make inst-signature-data`（= `check_inst_sig.py --write`，重生成 `tests/data/inst-signature/{expected.tsv,inputs.sha256}`）。
4. **跑门控**：`check-inst-asm`（可 `--id` 限定 8 个受影响镜像）真实 PASS；`check-tests-index` / `validate-vectors` / `check-case-ledger` rc=0。
5. **审计表落证据**：三类审计结论（含「一方有、另一方缺」覆盖差清单）写入完成区。

## 验收标准

1. `or.w_rwii_rb.S`/`or.w_rwii_rd.S` 新「wp1 低位字节掩码」用例在 QEMU（对应 inst 门控）真实 PASS；注入（把新用例 immu16 改回 `0x0000` 或改期望）⇒ 红，`cp`+md5 还原回绿。
2. 期望值独立派生：完成区给出从 `spec/SimRISC-03`/`idl/SimRISC-03.idl` 的推导过程（wyde 划分 + `|` 运算），不从引擎输出反推。
3. `check-inst-asm`（8 个受影响镜像）真实 PASS；`check-tests-index` / `validate-vectors` / `check-case-ledger` rc=0。
4. 生成物已重生成并一致：`check-case-ledger` rc=0；`inst-signature` 数据与现场派生一致（`check_inst_sig.py --data-only` rc=0）。
5. 编号不跳号：`validate-vectors` 的 pts 连续断言通过（新链例 14、fault 16）。
6. 审计表落证据；完成区 ≤30 行；证据 `run.sh`（运行期证据目录内）；日志 `<TASK-ID>-<purpose>.log`；不提交 git。

## 约束

独立 worktree（分支 `m20-testcases-059`）；只改 `tests/inst/03-wyde-imm/` 下 8 个 `.S`（本任务范围内的注释 + 用例行）+ `tests/case-ledger.tsv` + `tests/data/inst-signature/{expected.tsv,inputs.sha256}`（生成物，重生成）+ 本任务书；**不改** spec/契约（`spec/`、`contracts/`、`components/` 零改动）、不改 `tests/inst.yaml`/`inventory.md`（本任务只增改 `.S` 内用例，不新增/删除载体文件，索引无需动）；不顺手改无关向量；`cp`+md5 还原，禁 git 还原；不提交 git；任务树 `.work`/`.dadao` 必须主工作树软链；完成区 ≤30 行、无运行期路径。

## 待裁定 / 口径

1. **用户示例期望值字段错位（需主会话转达确认）**：用户点 ② 示例「旧值 `0xDEADBEEFCAFEF000` ⇒ 期望 `0xDEADBEEFCAFEF0FF`」实为 **wp0（LSW）** OR `0x00FF` 的结果（`0xF000 | 0x00FF = 0xF0FF`），与「wp1 低位字节掩码」字段矛盾。按用户两次强调的「wp1」（且对齐 andn.w test13），正确期望应为 **`0xDEADBEEFCAFFF000`**（`wp1 0xCAFE | 0x00FF = 0xCAFF`）。本任务按 wp1 实现；若用户本意是 wp0，请主会话转达，engineer 相应改 wp0 并调整注释/编号。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（按轮次追加）
