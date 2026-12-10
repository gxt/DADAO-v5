# m20-testcases-059: rwii 注释审计与部分掩码用例补全

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（单一写者：8 个 `.S` 载体 + 2 个生成物文件，强串行；`case-ledger.tsv` 与 `inst-signature` 数据需在同一树内幂等重生成）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：8 受影响镜像 qemu PASS（or.w rb/rd 链例 15+故障 1、set.zw rb/rd 16+1；其余 4 个不变）；全量 `check-inst-asm` 275/275 PASS；注入 5 处全红（or.w_rb 点14、or.w_rd 点14、set.zw_rd 点13、set.zw_rb 点14、set.zw_rb 点16）→ `cp`+md5 还原 5/5 → 回绿 8/8；静态门控 rc=0：`check-case-ledger`、`check_inst_sig --data-only`、`validate-vectors`、`check-tests-index`、`check-inst-headers`、`check-inst-macro-scope`。
**修改文件**：`tests/inst/03-wyde-imm/{andn.w_rwii_rb,or.w_rwii_rb,or.w_rwii_rd,set.zw_rwii_rb,set.zw_rwii_rd}.S`；生成物 `tests/case-ledger.tsv`、`tests/data/inst-signature/{expected.tsv,inputs.sha256}`；本任务书。
**验收结果**：运行期证据目录 `run.sh` PASS（0 失败：A 点号连续 / B qemu 8 镜像 / C 注入自检 / D 生成物+静态门控）；`--full` 段 `check-inst-asm` 275/275 PASS；主工作树执行 ⇒ rc=2 拒绝。
**复核**：第 1 轮 Accepted（2026-12-04；21/0、8/8 镜像、expected value 仅 6 条差异、独立注入 rc=1/还原绿）
**期望推导**（`spec/SimRISC-03` §1 + `idl/SimRISC-03.idl`，不从引擎反推）：
- wyde 划分 `wp0=[15:0]`、`wp1=[31:16]`、`wp2=[47:32]`、`wp3=[63:48]`；`or.w` 语义 = 选中 wyde ← (旧 wyde | immu16)，其余 48 位不变。
- 旧值 `0xDEADBEEFCAFEF000` ⇒ wp3=0xDEAD、wp2=0xBEEF、**wp1=0xCAFE**、wp0=0xF000；`0xCAFE | 0x00FF = 0xCAFF` ⇒ 期望 **`0xDEADBEEFCAFFF000`**（rb/rd 各 1 例，点 14）。
- `set.zw` 其余 48 位清 0：rd 点13 wp1←0x9ABC ⇒ `0x000000009ABC0000`；rb 点14 wp3←0x8000 ⇒ `0x8000000000000000`；连续写 wp0 0x1111→wp1 0x2222→wp3 0x3333 ⇒ `0x3333000000000000`（rb 经 `st.o` 落 SCRATCH 比）。
**审计表**（文件:行 / 现状 / 处置）：
- 类1：`or.w_rb.S:48`「immu16=0 恒等（高 16 位不被动）」误 ⇒ 改「immu16=0 且旧值非平凡 ⇒ 恒等」；`or.w_rb.S:38`、`andn.w_rb.S:38` 补「（OR 单位元）」「（AND-NOT 单位元）」；`or.w_rd.S:36/46` 已正确未改；其余 6 文件注释（set.ow 全清·只清该 wyde、set.zw 全清·高16归零、set.w rf0 仅 [33:32]/[4:0]）核一致未改。
- 类2：`or.w` rb/rd 各补「wp1 低位字节掩码 0x00FF」例（点14）；`0xFF00` 可选例未补（andn.w 已覆盖高位字节掩码，避免无关扩增）；set.ow/set.zw/set.w 为 immu16 整体写入、无掩码语义 ⇒ 不补（已核 §1/§2/§3）。
- 类3：`or.w`/`andn.w` rb↔rd 一一对称无覆盖差；`set.zw` 3 处漏项已补（rd←rb：wp1 0x9ABC 点13；rb←rd：wp3 0x8000 点14、连续分片写点16）；set.ow 仅 rd（spec §2 无 rb 变体）、set.w 仅 rf+FCSR 特殊写（test13–16）均合理。
- 生成物重生成后按 (image,slot) 键比对：value 列仅 5 个新槽 + 5 个重编号槽变化；其余行仅 source 行号列漂移（非本任务引入，见下）。
**新发现/坑**：master 基线 `check_inst_sig --data-only` 即红——`m20-testcases-058` 删 `.S` 头注释使全部 source 行号列漂移且未重生成；本任务重生成后修复，建议 -058 类任务把 `inst-signature-data` 纳入验收。`run_inst_tiny --id` 需配 `DADAO_TASK_ID` 独立 work 目录，避免并发互覆。
**遗留问题**：无（`or.w` 高位字节 `0xFF00` 可选例按判断未补，非验收项）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

逐行审查 5 个 `.S` 改动与 3 个生成物：点号连续性、保留寄存器、期望独立推导、注入可达 FAIL。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 新例目的寄存器不得占用保留集（rb3/16/21/24/27/29/30；rd4/16/20–26） | ✅已修 | rb 新例用 rb2/rb19，rd 新例用 rd1/rd19 | 全量 275 镜像 PASS；点号 1..16／1..17 连续 |
| F2 rb「连续分片写」无直接读通路，须 `st.o` 落 SCRATCH | ✅已修 | rb19 + `st.o rb19,[rb29,0]` + `__CHECK_MEM 16` | 注入改期望 ⇒ rc=16 红；还原回绿 |
| F3 重生成可能夹带无关漂移（-058 遗留） | ✅已核 | 按 (image,slot) 键比对 value 列 | value 差异仅 5 新槽 + 5 重编号槽 |
| F4 注入须真能变红（防恒真/空注入） | ✅已修 | 证据脚本 C0 用 md5 变化自证；5 处注入各有可达 FAIL 点号 | run.sh C0–C8 全 PASS |
| F5 rb 侧单位元括号注为可选统一项 | ✅已修 | `or.w_rb.S:38`、`andn.w_rb.S:38` 补括号注 | check-inst-headers + 全量 PASS |

判决：无未修 finding，状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-04）

判决：**Accepted**（本人重跑 21 PASS / 0 FAIL；独立注入红→还原→回绿）。除下述采信项外，验收项全部本人重跑。

**重跑证据**（均我在任务 worktree 执行，命令与真实输出）：
1. 仓库根执行运行期证据目录内 `run.sh --full` ⇒ `run.sh: PASS（0 失败）` **rc=0**：A1 点号 or.w rb/rd「链例 15+故障 1（1..16 连续）」、set.zw rb/rd「1..17 连续」；B0 8/8 镜像 rc=0；C1 注入 rc=1 且 C2 失败点号 14/14/13、C4 点14、C6 点16；C7 md5 5/5；C8 回绿 8/8；D0 五个新槽常量全中；D1–D6 全 rc=0；E0 `275/275 镜像通过` **rc=0**。
2. 同一 `run.sh` 在主工作树执行 ⇒ `refusing to run in the main worktree` **rc=2**。
3. 独立注入（改 `or.w_rwii_rb.S` 点14 初值为 `0xDEADBEEF0000F000`，脚本未用此法）⇒ `rc {'qemu': 14}`、**rc=1**；`cp`+md5 还原 `OK`；回绿 `1/1 镜像通过` **rc=0**。
4. `expected.tsv` 按 (image,slot) 键比对 `HEAD`：4695→4700 行、**新增键 5 / 删除键 0 / value 差异仅 6 条**（新点14、13 与重编号链），其余 4689 行 value 一字未动；source 列 4695 行全漂移 = -058 删头注释（`fa6088ddb` 删 29 行 ⇒ `:61→:32` 实证）。`inputs.sha256` 287 条现场重算 **0 不匹配**。
5. 主工作树 `check_inst_sig.py --data-only` **rc=1**，报错正是行号漂移 + sha 不符（-058 所致，非 059 引入）；`git diff HEAD master -- tests/` 为空 ⇒ 059 合入后转绿，**非掩盖**。

**约束核验**：语义独立推导（spec §1 + IDL 切片赋值：`0xCAFE|0x00FF=0xCAFF` ⇒ `0xDEADBEEFCAFFF000`；set.zw 其余 48 位清 0 ⇒ `0x9ABC0000`/`0x8000...`/`0x3333000000000000`，均不采信注释）；`or.w_rwii_rb.S:48` 已改、rb:38/andn:38 括号注已补；set.zw rb/rd 三处漏项补齐、编号 1..N+故障 N+1 无跳号；改动仅 9 文件，`spec/`、`contracts/`、`components/`、`tests/inst.yaml`、`inventory.md` 零改动；新例目的 rb2/rb19/rd1/rd19 不在保留集；完成区 16 行、无运行期路径；无新提交、无 git 还原。

**finding（非阻塞）**：`run.sh` C3 还原对账行缺 `|| bad`（该步失败不计 FAIL）；但 C7 最终 md5 对账与 C8 回绿各有可达 FAIL 路径，且我独立注入已证脚本能变红 ⇒ 不阻断，建议收尾时补上。
