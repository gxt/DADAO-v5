# m24-spec-009: 修复浮点下溢 tininess 口径与契约/IDL 同步

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（规范/契约/IDL 语义单写者）
**预估**：2–4 h
**档位**：大改/契约（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 #21 未修（实测）：`fo2ft(0x380fffffef800000)` 结果均为 `00800000`，QEMU 置 `UF|NX`（0x18），gem5 只置 `NX`（0x10）。复审指出 `sdd/spec/SimRISC-07-浮点运算.md` 第 84 行把 after-rounding tininess 写成「按目标格式舍入后结果为零或次正规数」；IEEE 754-2019 要求在**指数范围无界**舍入后判断 tiny，两者在最小正规数附近不同；QEMU 符合 IEEE。复审建议：既然用户已裁定按 IEEE 754-2019（2026-11-12/2026-12-18），应改规范定义、IDL、gem5 和 RTL 公共舍入函数并去掉 `hdl/tools/chipyard/fp_unit/unit_run.py:185` 的 `is_uf_boundary` 豁免（gem5/RTL 实现另立耦合任务，本任务先修规范/契约/IDL）。

## 目标 / 范围

1. 独立核对 IEEE 754-2019 §7.5 原文与当前 spec/contract-fp/IDL（`idl/lib/fp.idl`、`idl/tools/idl_fp.py`、IDL 文档/夹具）的 tininess 口径；用最小算例验证 `0x380fffffef800000` → f32 在 after-rounding(IEEE unbounded exponent) 下应置 UF|NX（以 IEEE 文本/独立推导为准，不盲从复审/实现）。
2. 修订 `sdd/spec/SimRISC-07-浮点运算.md`（及引用处）、`sdd/contracts/contract-fp.md`、`sdd/spec/SimRISC-00`/IDL-ISA 相关口径段（如需要）与 `sdd/spec/.manifests.toml` sha256 锁；同步 `idl/lib/fp.idl`、`idl/tools/idl_fp.py` 及必要 IDL fixture/文档，使 IDL oracle 的 tiny/UF 判定与 IEEE after-rounding 定义一致（不改指令编码/语法/其它语义）。不升版本号；记录「内容改（版本不变）」。
3. 补可达 FAIL 测试/自检：构造复审算例及最小正规数边界（`0x380fffffef800000`/`fo2ft` 等），旧口径下红、新口径绿；至少 1 路 `cp`+md5 还原注入验证门控/测试可真失败；不改 gem5/RTL/QEMU 实现文件（分别由依赖任务处理），但要在完成区写出对下游任务的精确口径要求（含 `hdl/tools/chipyard/fp_unit/unit_run.py` 豁免移除）。
4. 门控：`check-spec-drift`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-spec-refs`/`check-spec-cite-targets`/`check-contract-spec-facts`/`check-idl-parse`/`check-idl-sync`/`check-idl-exec-anchor`/`check-idl`（可跑范围）/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不改版本号；若发现 IEEE 解释/口径仍有歧义写「待裁定」。

## 验收标准

1. spec/contract-fp/IDL 对 after-rounding tininess 的定义与 IEEE 754-2019 精确一致（指数无界舍入后判断），删改错误措辞并与四实现实际行为核对结论写清；IDL 同步且测试夹具一致；不升版本号。
2. 新边界算例在旧口径红、新口径绿；受影响 spec/IDL/证据门控全绿或既有基线红逐行归因；变更集仅 spec/contracts/IDL/manifests/任务书，不触 gem5/RTL/QEMU 实现。

## 约束

- 允许改：`sdd/spec/SimRISC-07*`、`sdd/spec/SimRISC-00*`、IDL-ISA 规范文档、`sdd/contracts/contract-fp.md`、`sdd/spec/.manifests.toml`、`idl/**`、必要测试/fixture、本任务书；不改 gem5/QEMU/RTL/LLVM/内核实现与版本号；不 commit/push；临时目录 `AGENTS.md §8`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 rc=0（PASS=43 / FAIL=0）；`python3 idl/tools/idl_fp.py tininess` rc=0（668 项检查、0 mismatch）、`selfcheck 1000` rc=0（0 mismatch）、`divrem 100`/`rndsclb 100` rc=0；注入 1（oracle `_round_mag` 改回按最终结果判 tiny）⇒ `tininess` 红（rc=1），`cp`+md5 还原 ⇒ 回绿；注入 2（spec 去掉「无界指数范围」措辞）⇒ 文档断言红，`cp`+md5 还原 ⇒ 回绿；主工作树执行 `run.sh` rc=2；变更集仅 12 个声明文件。
**修改文件**：`sdd/spec/SimRISC-07-浮点运算.md`、`sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/spec/IDL-ISA语义描述语言与语义库.md`、`sdd/spec/.manifests.toml`、`sdd/contracts/contract-fp.md`、`idl/lib/fp.idl`、`idl/tools/idl_fp.py`、`idl/data/exec_anchor.toml`、`idl/data/idl_parse_fixture.json`、`idl/docs/diff-vs-udb.md`、`idl/.manifests.toml`、本任务书；无版本号升级，无 gem5/QEMU/RTL/LLVM/内核实现与测试向量改动。
**验收结果**：`make check` rc=0（L1 全 PASS）；`make check-idl` rc=0（275/275 四方一致，parties=idl,qemu）；定向门控 check-spec-drift/numbering/changelog/purity/refs/cite-targets、check-contract-spec-facts/relocs、check-idl-sync/parse/exec-anchor、check-fp-contract、check-knowledge-refs、check-dirs、check-manifests-guard、check_task_number_refs --check、check_milestone_residue --check 全 rc=0。IEEE 754-2019 §7.5 原文核对：after rounding = 非零结果按目标精度、以无界指数范围舍入后严格落于 ±b^emin 之间；本 ISA 修订为同口径，旧「按目标格式舍入后为零或次正规数」措辞作废；版本号不变，SimRISC-00 0.5.8-rc 与 IDL-ISA 0.1.1-rc 变更记录标注「内容改，版本仍 …」。
**新发现/坑**：① 边界差异只在最小正正规数下方一个暂定 ulp 内：`fo2ft(0x380fffffef800000)` 按 RNE/RNA/RTZ/RDN 均 tiny（RNE 结果 `0x00800000` 且 UF|NX=0x18；RTZ/RDN 结果 `0x007fffff`）；但按 RUP 终点距最小正正规数不足一个暂定 ulp、无界指数舍入已到最小正正规数 ⇒ 不 tiny，仅 NX（0x10）；`0x380FFFFFFFFFFFFF` 按 RNE 同样仅 NX；② 旧 IDL oracle `_round_mag` 的 `tiny = not normal`、`softfloat_roundPackToF32/F64` 的 `z` 指数域判据与 `fo_to_ft` 的 `z[30:23]==0` 均按最终目标格式结果判 tiny，与 IEEE after-rounding 不符，已改；③ QEMU 实测符合新口径，gem5/RTL 待依赖任务修。
**遗留问题**：无未完成项。下游口径要求：gem5 `sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch` 公共舍入/UF 判定、RTL `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch` 公共舍入/underflow 改按「目标精度 + 无界指数范围暂定舍入后严格小于最小正正规数」判 tiny，并移除 `hdl/tools/chipyard/fp_unit/unit_run.py` 的 `is_uf_boundary` 豁免、补上述两边界用例；QEMU 保持现状并按两边界核对（RNE⇒UF|NX、RUP⇒仅 NX）；IDL 执行器经 `idl_fp.py` 自动继承。本任务不改这些实现文件。

## 审阅记录

### 第 1 轮 engineer 自审

改动逐行核对：spec §1.3 口径段（IEEE 原文无界指数暂定舍入 + 两个边界例）、FMA 下溢结果形态、SimRISC-00 FCSR 段与集中变更记录、IDL-ISA §4 语义库说明与 0.1.1-rc 记录、contract-fp §1/§2/§4/§20、`idl/lib/fp.idl` 三个 UF 判定点、`idl_fp.py` 精确/位级两路 tininess、锚点/fixture/清单 sha；无版本号升级；无禁用注释/任务号/运行期路径。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `selfcheck_tininess` 初稿含无效表达式与未用 import | ✅已修 | 删去无效 `if False` 分支与未用 import | `idl_fp.py tininess` rc=0（checks=668 mismatches=0） |
| F2 spec 初稿 `±` 与「最小正正规数」间有空格、措辞需与 IEEE 原文严格一致 | ✅已修 | 改为 `±最小正正规数`，对照 IEEE 754-2019 §7.5 原文核对「非零结果按目标精度、无界指数范围舍入后严格小于 ±b^emin」 | check-spec-* 全 rc=0；`run.sh` 文档断言 PASS |
| F3 IDL 语义库与说明初稿仍带「打包结果指数域判 tiny」口径 | ✅已修 | `softfloat_roundPackToF32/F64` 去 `z` 指数域条件、`fo_to_ft` 改无界指数 tiny、IDL-ISA 与 `diff-vs-udb.md` 同步 | check-idl-sync/parse/exec-anchor、check-fp-contract、check-manifests-guard rc=0 |
| F4 边界方向不可简化为「最终结果=最小正正规数⇒UF」 | ✅已修 | 以独立 Fraction 推导与锚点锁定 RNE=0x18、RUP=0x10、`0x380FFFFFFFFFFFFF` RNE=0x10，并修正注释 | `idl_fp.py tininess` 668 项 PASS；`selfcheck 1000` 0 mismatch |
| F5 测试/注释含复审过程字样，违反 §9 简洁与出处约束 | ✅已修 | 改中性算例名与物理说明 | `check_task_number_refs --check`、check-spec-purity rc=0 |

### 第 1 轮 architect 提交 + 文件集审核（WIP）

**档位**：待验收（reviewer 尚未验收）⇒ `WIP:` 前缀提交；不 merge/push/删 worktree/改台账。

**文件集对账**：显式 staging 11 文件（禁 `git add -A`），`git diff --cached --name-only` 与完成区「修改文件」及任务范围逐项一致：`sdd/spec/{SimRISC-07,SimRISC-00,IDL-ISA,`.manifests.toml`}`、`sdd/contracts/contract-fp.md`、`idl/lib/fp.idl`、`idl/tools/idl_fp.py`、`idl/data/{exec_anchor.toml,idl_parse_fixture.json}`、`idl/docs/diff-vs-udb.md`、`idl/.manifests.toml`；无漏提/多提/越界；无 gem5/QEMU/RTL/LLVM/内核实现改动。

**语义与 IEEE 一致性**：spec/contract-fp 修订方向与 IEEE 754-2019 §7.5 一致——after-rounding tininess 改为「非零精确结果按目标精度、以无界指数范围舍入后严格小于最小正正规数」，与最终按目标格式（含次正规间距）舍入分离；`softfloat_roundPackToF32/F64` 去掉「最终打包结果指数域==0」判据、`fo_to_ft` 改无界指数 tiny；边界例 RNE=UF|NX(0x18)、RUP=仅 NX(0x10) 与 IEEE 独立 Fraction 推导及 QEMU 实测一致。版本号未升（SimRISC-00/07 仍 0.5.8-rc、IDL-ISA 仍 0.1.1-rc，变更记录标注「内容改，版本仍 …」）。

**门控/清单核验（architect 现场重跑）**：`check-manifests-guard` PASS（10 清单双向集合+sha256 全符）；`fp.idl`/`SimRISC-07`/`SimRISC-00`/`IDL-ISA` 四份 sha256 与 `sdd/spec/.manifests.toml`+`idl/.manifests.toml`+`exec_anchor.toml` 现场值逐字一致；`check-spec-drift/numbering/changelog/purity/refs/cite-targets`、`check-contract-spec-facts/relocs`、`check-fp-contract`、`check-idl-parse/sync/exec-anchor/idl`、`check-knowledge-refs`、`check_task_number_refs --check` 全 rc=0；`check-idl` 四方 275/275 一致。

**finding 处置**：无新增 finding。engineer 自审 F1–F5 均有处置与复验证据，文件集/语义/清单/门控核对一致。

**提交号**：`014845f20a0b7a2028f8bf6ef2a65719f96bca7a`（engineer 文件，本任务书另行提交）。

### 第 1 轮 reviewer 验收

**判决**：Accepted（无阻断 finding；1 条非阻断文档 finding 见末）。

**重跑记录（仓库根执行）**：
- `python3 idl/tools/idl_fp.py tininess` ⇒ rc=0（`checks=668 mismatches=0`）；`selfcheck 1000` ⇒ rc=0（`20560 (input, mode) pairs, 0 mismatches`）；`divrem 100` ⇒ rc=0（`mismatches=0`）；`rndsclb 100` ⇒ rc=0（`mismatches=0`）。
- `make check-idl` ⇒ rc=0（`check_four_way: 275/275 例四方一致（parties=idl,qemu）`、`check-idl: PASS`）；`make check` ⇒ rc=0（`repository checks (L1): PASS`）；`make check-contract-relocs` ⇒ rc=0；`make check-contract-spec-facts` ⇒ rc=0。
- 运行期证据目录内的 `run.sh` 默认段 ⇒ rc=0（`PASS=43 FAIL=0`），含 spec 六项、contract-spec-facts、idl-sync/parse/exec-anchor、fp-contract、knowledge-refs、dirs、manifests-guard、task-number-refs、milestone-residue 全 rc=0；主工作树执行该 `run.sh` ⇒ rc=2（拒绝）。长输出见运行期证据目录内 `run.sh` 日志。
- 独立反例（与 engineer 两路不同）：`idl/tools/idl_fp.py` 的 `_tiny_after_rounding` 中 `< emin` 改为 `<= emin` ⇒ `tininess` rc=1（`mismatches=5`），运行期证据目录内的 `run.sh` rc=1（`PASS=40 FAIL=3`）；`cp`+md5 还原（`f63a5c3f80c0db67c51f4122febeac9f`）后 `tininess` rc=0、`run.sh` rc=0（`PASS=43 FAIL=0`），`git status --porcelain -uall` 0 行。

**独立算术推导**：用 Fraction 按 IEEE 754-2019 §7.5「非零结果按目标精度、无界指数范围舍入后严格小于 ±b^emin」独立推导 fo→ft 两算例：`0x380FFFFFEF800000` RNE/RNA/RTZ/RDN ⇒ UF|NX（0x18）、RUP ⇒ 仅 NX（0x10）；`0x380FFFFFFFFFFFFF` RNE ⇒ 仅 NX（0x10）（RTZ/RDN 亦 tiny，0x18）；与 spec/contract-fp/IDL 锚点及 `idl_fp.py` 实测逐项一致。

**约束核验**：变更集（`git diff --name-only 9029972a133a2a0006bfb568e6deb5fe6b0fc998..HEAD`）12 项与完成区「修改文件」逐项一致，`git status --porcelain -uall` 0 行；无 gem5/QEMU/RTL/LLVM/内核实现改动；版本未升（SimRISC-00/07 0.5.8-rc、IDL-ISA 0.1.1-rc、contract-fp 0.5.7）；`sdd/spec/.manifests.toml`、`idl/.manifests.toml`、`idl/data/exec_anchor.toml` 的 sha256 与现场文件一致（`check-manifests-guard` rc=0）；任务书/变更文档无运行期或宿主绝对路径（`check-knowledge-refs` rc=0）；完成区 5 行；提交号 `014845f20a0b7a2028f8bf6ef2a65719f96bca7a` 真实存在（`git cat-file -t` = commit）；reviewer 未 commit/push。

**非阻断 finding**：`docs/DDLN/A-指令系统/DD-A009-指令系统--浮点运算.md:142` 仍写旧口径「按目标格式舍入后再判是否小于最小正规数」；该文件不在本任务允许改动清单内（`docs/**`），未越权修改，建议 architect 收尾提交中更新或另立文档任务。规范/契约/IDL 三处口径已一致，不影响验收。

### 第 1 轮 architect 交叉复核 + 提交（Accepted 收尾）

**复核判决**：Accepted 维持（reviewer 验收无遗漏关键验收项/约束违反/过严过松）。

**关键核验（现场）**：
- 变更集 `git diff --name-only 9029972a1..HEAD` 12 项与完成区「修改文件」逐项一致；无 gem5/QEMU/RTL/LLVM/内核实现越界；`sdd/**`/`idl/**` 变更无任务号/宿主或运行期绝对路径。
- 版本未升：SimRISC-00/07 仍 0.5.8-rc、IDL-ISA 仍 0.1.1-rc、contract-fp 仍 0.5.7；SimRISC-00/IDL-ISA 变更记录均标「内容改，版本仍 …」。
- `check-manifests-guard` rc=0（清单 10、sha256 36 全符）；`python3 idl/tools/idl_fp.py tininess` rc=0（checks=668 mismatches=0）。
- 提交号 `014845f20a0b7a2028f8bf6ef2a65719f96bca7a` 真实存在（`git cat-file -t` = commit）；HEAD `d010f706f3132b633d096c5c7c049483065751c2` 之上仅有 reviewer 验收记录未提交。

**doc finding 处置**：已按最小修正把 `docs/DDLN/A-指令系统/DD-A009-指令系统--浮点运算.md:142` 的「按目标格式舍入后再判是否小于最小正规数」改为「非零精确结果按目标格式精度、以无界指数范围舍入后严格小于最小正正规数即 tiny；最终结果可为次正规数或最小正正规数」，与 spec/contract-fp/IDL 一致（docs/DDLN 无 `.manifests.toml`、不在 spec/contracts 版本锁内，不改版本号、仅同步该句）。该文件其余「tininess 检测点在舍入后」表述（137/145 行）无旧口径错误、未动。

**提交号**：`<待提交>`
