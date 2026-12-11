# m21-testcases-008: 随机差分生成器——规则派生与骨架

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-001`（调研，已归档结论见 `.tao/knowledge/m21-random-diff-research.md`）
**可并行分片**：否（`tests/fuzz/rules.py`/`gen.py` 单写者）
**预估**：6–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

调研（`m21-random-diff-research.md`）定的 18 条 legality 规则 + 44 种字段表达式形态，需要从 `contracts/opcodes.yaml`、`contracts/machine.yaml` **现场派生**，不能手抄规则表。落点已定：`tests/fuzz/`（套件目录），生成物不落库。

## 范围

1. `tests/fuzz/rules.py`：从 `contracts/opcodes.yaml` 派生 263 条指令的字段/合法值/legality 约束；覆盖调研 §4.2–§4.3 的 18 条规则（含 `encode_sbz`/`encode_onehot`/`encode_cfx_reserved`/`mreg_range_addr_overlap` 等）。
2. `tests/fuzz/gen.py`：最小生成器骨架——给定种子，从规则约束生成一条合法指令字流（先不含布局/数据区，只出 32 位字序列 + 每字的 `id`）。
3. 自检：263 id 全覆盖、`decode(encode(x))==x`、每条规则至少一个可生成样例与一个反例；`tests/fuzz/test_rules.py` 单测。
4. 不写 `.S`、不写 `tests/inst/`；不建 `tests/fuzz.yaml`。

## 验收

1. `tests/fuzz/test_rules.py` 全绿（>=20 断言），现场打印 263/18 的覆盖计数。
2. 随机种子生成 1000 条指令字，逐条经 `contracts/opcodes.yaml` 反查 id 成功；非法模板反查失败。
3. 注入：把某条规则（如 `encode_onehot` 的 k 集合）改错 ⇒ 单测 FAIL；`cp`+md5 还原回绿。
4. 入门口径：`python3 tests/fuzz/gen.py --seed N --count K` 输出稳定（同种子同结果）。
5. 不改 `spec/`/`contracts/`；不提交/不 push；完成区 ≤30、无运行期路径。

## 完成区

**测试结果**：`python3 tests/fuzz/test_rules.py` → Ran 30 tests / OK（约 8 s）；证据脚本 17/17 检查 PASS、rc=0。
**修改文件**：`tests/fuzz/rules.py`（新增）、`tests/fuzz/gen.py`（新增）、`tests/fuzz/test_rules.py`（新增）、本任务书（完成区/状态）。
**验收结果**：
- 覆盖：现场打印 `ops=263 rules=18`；逐规则计数与调研 §4.1 独立表逐项相等（引用合计 367、有 `rule_refs` 247 条）。
- 反查：种子 99 生成 1000 字，逐条经 `contracts/opcodes.yaml` 反查 `decoded=1000/1000`；`0x0/0xFFFFFFFF/0xDEADBEEF/0xFF000000` 反查均 None。
- 规则：18 条规则各有「合法见证通过 + 反例失败」（4 条 0 引用规则以上下文见证 IALIGN/UNDI/RASOF/RASUF）。
- 注入：`ONEHOT_K_VALUES` 加入 31 ⇒ 单测 rc=1（FAILED）；`cp` 备份 + md5 对账还原 ⇒ md5 前后相等、单测回绿。
- 稳定：同种子 200 行逐字节相同；异种子不同；CLI `gen.py --seed --count` 同参两次逐字节相同。
**新发现/坑**：
- `legality_rules.yaml` 的 `dst_rd0` description 漏列 `clmul.o`（调研已记）；本任务不改契约，按 `rule_refs` 派生 7 条双目的。
- cfxha 已分配集合取 `contracts/cfx-aliases.txt` 的 `scalar` 行；`machine.yaml` 的 `cfx_sram` 是其真子集（含 cfx1/cfx33 只在 aliases，测试断言子集关系）。
- 移位后缀位宽须取末字符：`shr.uw/st/ub/sb` 按完整后缀匹配会漏成 {0}（自审 F1）。
- `.o` 系移位不引用 `encode_sbz` ⇒ 6 位立即数全量合法（0..63），与 `.b/.w/.t` 上界不同。
- `opcodes.yaml` 的 `fields` 与 `mask` 位段互不相交（现场全表校验）⇒ 反编码不改写固定位。
**遗留问题**：无。布局/数据区、trap-mode、prologue 与 RAS 平衡按计划属后续任务，本任务只出字流。

## 审阅记录

#### 第 1 轮 engineer 自审

判决：通过（30/30 单测 + 17/17 证据检查）。逐行审查 findings：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `shr.uw/st/ub/sb` 移位量按完整后缀取宽度，落成 `{0}` | ✅已修 | `encode_sbz` 取后缀末字符 `[-1]` | `legal_values` 分别 16/32/8/8；test_29 |
| F2 `excp_malign` 只有恒真元数据，反例不可达 | ✅已修 | `check_context` 增地址判定，witness/violation 走上下文 | test_20/test_32；反例点名 `ld.uw` 地址未对齐 |
| F3 双目的 op 的 `dst_rd0` 无 per-op 约束 | ✅已修 | 新增 `NotBothZero`（rule=dst_rd0） | test_04 全引用覆盖 + test_23 |
| F4 `encode` 对超宽/缺字段静默处理 | ✅已修 | 越界与缺字段显式抛错 | test_14 |

边界复核：263 条 op 全部 `sample → encode → decode` 闭环且约束零违例；`decode` 对全表无歧义；
孤儿规则（0 引用）仅以上下文判定，未伪造指令级约束；`gen.py` 不建第二张编码表（生成后强制反查）。

#### 第 1 轮 reviewer 验收

判决：**Accepted**（判决基于本人重跑；6 次独立注入均 FAIL、还原后回绿）

**重跑（仓库根、相对路径）**
- `python3 tests/fuzz/test_rules.py` → `Ran 30 tests in 7.962s`、`OK`、退出码 0；现场打印 `ops=263 rules=18` + 18 行逐规则计数（147/1/7/11/40/30/30/3/8/32/0/30/5/21/0/2/0/0），与调研 §4.1 表逐项相等。
- 运行期证据目录内的 `run.sh` → 17 条 `PASS`、`checks failed: 0`、退出码 0（含单测、`decoded=1000/1000`、同种子 200 行逐字节相同、注入 FAIL、还原 md5 相等、回绿）。
- 在主工作树执行同一 `run.sh` → `run.sh: refusing to run in the main worktree`、退出码 2（仓库根门禁有效）。

**独立复算（不采信自测）**
- 自行解析 `contracts/opcodes.yaml`：263 条 op、14 个被引用规则 id、引用合计 367、有 `rule_refs` 247 条；全表 `value ⊆ mask`、`fields ∩ mask = 0`；自建 mask/value 解码表反查种子 99 的 1000 字 → `1000/1000`、0 歧义；`0x0/0xFFFFFFFF/0xDEADBEEF/0xFF000000` → `None`。
- 263 op × 20 次 `sample→encode→decode→check` = 5260 次全过；`riii/oiii/ciii/rwii` 全字段极值组合 125 条 + 全 op min/max 526 条解码均回原 id（18 位立即数与 `set.*` 的 `immu16+wpN` 按契约 `fields[].bits` 落位，`rules.py` 无逐指令表）。

**独立注入（非脚本内置的那条）**
- 工作树 `tests/fuzz/rules.py`：`dst_rf0` 槽集合 `range(1,64)`→`range(0,64)` ⇒ `FAILED (failures=1, errors=1)`、rc=1（test_20 ERROR / test_22 FAIL）；`cp` 备份 + md5 对账还原 ⇒ md5 前后相等、单测 rc=0。
- 获批临时目录的复制树（`contracts/` + `tests/fuzz/`）注入四类契约输入、逐次还原并对账一致：`opcodes.yaml` 去掉 `rev.t` 的 `encode_onehot` 引用 ⇒ `encode_onehot 20≠21`（test_01 FAIL, rc=1）；删 1 条 op ⇒ `ops=262`（test_00 FAIL, rc=1）；`legality_rules.yaml` 改规则 id ⇒ `rule_refs not in legality_rules.yaml`（setUpClass ERROR, rc=5）；`cfx-aliases.txt` scalar 15→16 ⇒ test_30 FAIL（rc=1）；`machine.yaml` tiny base ⇒ test_50 FAIL（rc=1）。四契约文件 `diff`/md5 与原树一致。

**18 条规则语义抽样（对照调研 §4.2–§4.3）**
- `dst_dual_same`：不同时为 0 且两目不相等；反例 `rdha=rdhb=5` 触发；7 条含 `clmul.o_rrrr_rd`（契约 description 漏列，按 `rule_refs` 派生，未改契约）。
- `mreg_range_overlap`：仅 `rd2rd/rb2rb/rf2rf` 三条，同 bank 区间相交（含全等）违例；反例 `rdhb=10, rdhc=12, n=4`。
- `encode_sbz`（30 条）：`escape imms18=0`、`fence/swym immu18<2^12`、`lr` 的 SBZ 字段取契约标 `role=dst` 的 `rdhb`（未被误判成 `dst_rd0`）、移位量按后缀末位宽（`.b/.w/.t`→8/16/32；`.o` 系契约不引用本规则）、`ft2fo/it2fo/ut2fo immu6=0`——30 条与 YAML 引用集合逐条相等。
- `encode_onehot`（21 条）：`rev.{o,t,w,b}` = 2 的幂且 `<S`（64/32/16/8），转换系全六档；反例 `immu6=0`、`immu6=3` 均触发。

**4 条 0 引用规则的见证/反例（具体值）**
- `excp_ialign`：见证 `pc=0xffffff002000`（4 B 对齐，`check_context` 空）/ 反例 `pc=0xffffff000002` → `not 4-byte aligned`。
- `excp_undi`：见证 `word=0x10fa625c`（表内字、可解码）/ 反例 `word=0x00000000` → `not in the opcode table`。
- `excp_rasof`：见证 `push, ra0=0`（RAS 非满）/ 反例 `ra0=63<<48, MRPTR=0` → `RAS full`。
- `excp_rasuf`：见证 `pop, ra0=ra63=1<<48`（可弹出）/ 反例 `ra0=ra63=0` → `RAS empty`（另有 `RACNT=1, 递归计数=0` 的 underflow 反例）。四者均走 `check_context`、非空转。

**边界核验**
- 变更集 = 未提交的 `tests/fuzz/{rules,gen,test_rules}.py` + 本任务书；`git status -uall` 恰为这 4 项，`tests/inst/` 无新增、`spec/`/`contracts/` 0 改；`01f93df89..HEAD` 为空（未提交）、无远端分支（未 push）。
- 完成区 16 行（≤30）、任务书全文无运行期路径；验收区未被改动（diff 仅 状态/完成区/自审）；写入本记录后复跑 `make check-knowledge-refs` → `PASS`、退出码 0。

**非阻塞 finding（交 architect）**：任务书背景行提「44 种字段表达式形态需现场派生」，但范围/验收未列；`rules.py` 按调研 §2.4 只走 `rule_refs`、不解析 `legality[]` 文本（44 形态属静态复审）。若需覆盖另立后续任务，不在本件返工面。
