# m20-llvm-008: LLVM 小修批（fence immu18[17:12] SBZ 反汇编检查 / swym 符号操作数干净诊断）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（先例 `m20-llvm-005`（swym SBZ 双方向）、`m18-spec-007`（escape SBZ）、`ADR-0044`（fence SBZ）均已合入，非阻塞）
**可并行分片**：否（LLVM 组件单写者；与任何动 `components/llvm-project/` 或 `tests/unit/llvm/lit/` 的任务串行）
**预估**：2–4 h（含删源树→fetch→apply_series→rebuild→install-host 一次）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（build-mc / install-host；lit）

## 背景（2 个 issue，逐条现状 + 真源）

### ① ISS-m20-007：fence 的 `immu18[17:12]` SBZ 反汇编器缺检查

`fence` 的 `immu18[17:12]`（`hb`）为 SBZ、非 0 ⇒ ILLI。当前**只汇编器有检查**：
`components/llvm-project/patches/llvm/lib/Target/DADAO/AsmParser/DADAOAsmParser.cpp.patch`（`matchAndEmitInstruction`
内 `Mnemonic == "fence"` 分支，`m20-llvm-005` 已引用，约 L2417–2430）报 `fence: reserved encoding (hb = immu18[17:12] must be zero)`。
**反汇编器无对应检查**：`Disassembler/DADAODisassembler.cpp.patch` 全文无 fence/SBZ 分支，手工构造 `hb != 0` 的字会被反汇编成合法 `fence`（应为 ILLI 字）。
先例：`escape` 有 `hasInvalidEscapeImm`、`swym` 有 `hasInvalidSwymImm`（`m20-llvm-005`，约 L353–362）。处置：加 `hasInvalidFenceImm` + lit 负例。

### ② ISS-m20-008：swym 符号操作数崩溃（rc=134 LLVM ERROR）

`swym` 用符号操作数（前/后向标签、外部符号）时汇编器**崩溃**：`rc=134`、`LLVM ERROR: no PC-relative fixup kind`
（`m20-llvm-005` 复核实测，改动前后同 rc；`swym L`、`swym extsym` 均复现）。oiii 格式本不支持符号/重定位操作数，
正确行为应是**干净诊断**（不可编码，rc≠0、非 ICCrash）而非断言退出。处置：AsmParser 对 oiii 立即数拒绝非 Absolute 符号并给诊断；补 lit 负例（断言 rc≠0 且非 ICCrash）。

## 目标

1. ① 反汇编器：新增 `hasInvalidFenceImm`（`MI.getOpcode()==DADAO::fence_*` 且 operand 的 `immu18[17:12] != 0` ⇒ Fail），在 `getInstruction` 中 `hasInvalidSwymImm`/`hasInvalidEscapeImm` 之后调用，返回 `MCDisassembler::Fail` 使上层打印 `<unknown>`；合法 `fence`（`hb=0`）正常解码。
2. ① lit：负例 `.dd.t32 0x47Axxxxx`（`hb != 0`）反汇编 `<unknown>`；正例合法 `fence` 往返。
3. ② AsmParser：`swym` 符号/可重定位操作数拒绝并给诊断（rc≠0、非 rc=134 崩溃）；`swym 0`/`swym 4095` 等立即数行为不变。
4. ② lit：负例 `swym L`（前/后向标签）、`swym extsym` 断言 rc≠0 且非 ICCrash。

## 范围（真源与落点）

- `components/llvm-project/patches/llvm/lib/Target/DADAO/{Disassembler/DADAODisassembler.cpp,AsmParser/DADAOAsmParser.cpp}.patch`（改 patch 源，不直接改工作源码树）。
- `tests/unit/llvm/lit/MC/DADAO/`（负例建议新建 `fence-sbz.s`、`swym-sym.s`；正例并入 `oiii.s`/`fence.s`）；**禁手改** `DADAO-gen/gen-*.s`（生成物）。
- `components/llvm-project/changelog.md`（按 M20 追加，体例 `check-component-changelog`）；本任务书。

## 约束

1. 独立 worktree（分支 = `m20-llvm-008`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
2. 组件补丁走私有树：`tools/infra/private_source.sh llvm-project m20-llvm-008` → 删源树 → `make fetch` → `apply_series.py --component llvm-project` → `make build-mc` → `make install-host`；判据 `check-patch-tree` 该组件段 0 problem、`check-module COMPONENT=llvm-project` 验证。
3. 期望值以 `spec/SimRISC-12 §2` + `contracts/opcodes.yaml`（`fence` 的 `legality` / `swym_oiii_imm` / `encode_sbz`）为准，不从实现反推。
4. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`；源码还原后重建。**不升版本号**；不改 `spec/`/`.tao/contracts/`/`Makefile`/其它任务书/其它引擎。

## 验收（逐条贴真实 rc）

1. 修复前复现：`echo 'fence'` 构造 `hb != 0` 字（如 `0x47Axxxxx`）被反汇编成合法 `fence`；`swym L`/`swym extsym` rc=134 —— 留真实输出对照。
2. 修复后：`hb != 0` 字反汇编 `<unknown>`；合法 `fence` 正常解码；`swym L`/`swym extsym` rc≠0 且诊断明确（非 rc=134 崩溃）；`swym 0`/`swym 4095` 行为不变（`m20-llvm-005` 语义不回归）。
3. `make check-lit` 全绿（或红集与基线逐行相同并登记 KNOWN-RED）；`make test-codegen` rc=0；`make check-patch-tree` llvm-project 段 0 problem；`check-component-changelog` rc=0。
4. **可达 FAIL ≥2 路**：注入①删 `hasInvalidFenceImm` 调用 ⇒ `hb != 0` 字反汇编非 `<unknown>` 红；注入②关掉符号拒绝 ⇒ `swym L` 回 rc=134 崩溃；均 `cp`+md5 还原重建后回绿。

## 完成区

**测试结果**：`check-lit` 190/190 PASS（=188 基线 + 新增 `fence-sbz.s`/`swym-sym.s`；用例数由 `llvm-lit --show-tests` 现场派生）；`test-codegen` 19/19 PASS rc=0；`check-instrinfo` `0 errors`（263 records）；`check-cfx-alias-table` OK；`check-component-changelog`/`check-case-ledger` rc=0；`check-patch-tree` llvm-project `99 patch(es) 0 problem`；`make check-module COMPONENT=llvm TASK_ID=m20-llvm-008` rc=0。
**修改文件**：`components/llvm-project/patches/llvm/lib/Target/DADAO/Disassembler/DADAODisassembler.cpp.patch`、`.../AsmParser/DADAOAsmParser.cpp.patch`、`components/llvm-project/changelog.md`、`tests/unit/llvm/lit/MC/DADAO/fence-sbz.s`（新）、`tests/unit/llvm/lit/MC/DADAO/swym-sym.s`（新）、`tests/case-ledger.tsv`（生成器重生成）；本任务书。
**验收结果**：修复前：`0x79001000` 反汇编为 `fence cfx_umon, 4096`；`swym L`/`swym extsym` rc=134 + `LLVM ERROR: no PC-relative fixup kind`。修复后：`0x79001000`/`0x79FC1000`/`0x79FFF000` ⇒ `<unknown>`，`0x79FC0FFF` ⇒ `fence cfx_power, 4095`；`swym 0`/`4095` 字节 `47 88 00 00`/`47 88 0f ff` 不变、`swym 4096` 仍 `reserved encoding`；`swym extsym`/前向标签/后向标签、`fence cfx0, extsym` ⇒ rc=1 + `symbolic operand is not supported`、无 `LLVM ERROR`。`run.sh` 默认 30/30、`--inject` 40/40：注入① 删 fence 判据调用 ⇒ 该字回 `fence cfx_umon, 4096` 红；注入② 关符号拒绝 ⇒ `swym extsym` 回 rc=134 红；`cp`+md5 还原（`cf929cf5…` / `8348fe73…`）重建后回绿。
**新发现/坑**：① `cp -p` 还原源文件保留旧 mtime，ninja 判 up-to-date 不重建，造成「还原后仍红」假象；还原用 `cp`（新 mtime）+ md5 对账。② `llvm-lit --show-tests` 输出含 `-- Available Tests --` 表头，计数须按 ` :: ` 行派生。③ `fence` 符号操作数与 swym 同源崩溃（`getFixupKindForInstr` 白名单外 `report_fatal_error`），已一并改为诊断（ciii 同样无重定位形）。④ `check-lit -v` 摘要为 `Total Discovered Tests`/`Passed`，不是 `Expected Passes`。
**遗留问题**：无（ISS-m20-007/008 台账收口由主会话 `/complete` 裁定）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `fence` 唯一 opcode/操作数布局（operand0=cfxHA、operand1=immu18） | ✅已修 | `hasInvalidFenceImm` 按 `DADAO::fence` + operand1 判 `>>12` | 编译通过（错误名会被编译器拒绝）；`0x79001000` ⇒ `<unknown>`，`0x79FC0FFF` 合法 |
| F2 符号拒绝会否误伤绝对表达式 | ✅已修 | 以 `getImmExpr()` 为空区分「解析期已折成常量」 | `.set N,42` 在前的 `swym N` rc=0 编码 `42`；前置 `.set` 本轮未改 |
| F3 `fence` 符号路径同缺陷，是否一并修 | ✅已修 | fence 块同样对 `getImmExpr()` 报错 | `fence cfx0, extsym` rc=1 干净诊断（原 rc=134） |
| F4 run.sh 还原后未重建（`cp -p` mtime） | ✅已修 | 还原改 `cp`（不保留 mtime） | `--inject` 由 2 项红 → 40/40 PASS；还原 md5 与备份相同 |
| F5 lit 计数/摘要解析口径 | ✅已修 | `--show-tests` 按 ` :: ` 计数、摘要按 `Total Discovered Tests`/`Passed` | `passes=190 total=190 bad=0` rc=0 |
| F6 新增 lit 的 `@@ OBJ:` 是否扰动用例哨兵 | ✅已修 | `check_case_ledger.py --write` 重生成（+1 行合法字身份） | `check-case-ledger` rc=0；diff 仅 1 行增 |
| F7 改动范围 | ✅已修 | 只动任务书列出的 patch/lit/changelog + 生成器 ledger | `git status --porcelain -uall` 仅 6 项（见修改文件） |

#### 第 1 轮 reviewer 验收

以下均为 reviewer 在本 worktree 亲自执行（仓库根、相对路径），非采信完成区转述。

1. **范围/快照对账**：`git status --porcelain -uall` = 2 份 DADAO patch + `components/llvm-project/changelog.md` + `tests/case-ledger.tsv` + 本任务书 + 新增 `fence-sbz.s`/`swym-sym.s`（共 7 行），与完成区「修改文件」逐项一致；无 `spec/`、`.tao/contracts/`、`Makefile`、其它组件改动；本任务书 `git diff` 只动状态行 + 完成区 + 审阅记录，**验收段一字未改**；分支 `m20-llvm-008`、未提交。
2. **fence 反汇编**（私有 `llvm-mc`/`llvm-objdump` 亲跑）：`0x79001000`/`0x79FC1000`/`0x79FFF000` ⇒ `<unknown>`，`0x79FC0FFF` ⇒ `fence cfx_power, 4095`，asm/dis 均 rc=0；`fence cfx0, 4096` ⇒ rc=1 + `fence: reserved encoding`。
3. **符号操作数**：`swym extsym`、前向 `L`、后向 `L`、`fence cfx0, extsym` 均 rc=1 + `symbolic operand is not supported`，stderr 无 `LLVM ERROR`/`PLEASE submit`（非 rc=134）；`swym 0`/`4095` 字节 `47 88 00 00`/`47 88 0f ff` 不变、`swym 4096` rc=1 `reserved encoding`；`.set N,42` + `swym N` rc=0 编码 `47 88 00 2a`（绝对 equate 未被误伤）。
4. **重跑证据脚本**（仓库根执行运行期证据目录内的 `run.sh`）：默认 → `RESULT: PASS (all 30 checks green)` rc=0；`--inject` → `RESULT: PASS (all 40 checks green)` rc=0，其中注入① 该字回 `fence cfx_umon, 4096`、注入② rc=134 + `LLVM ERROR`，还原 md5 `cf929cf5…`/`8348fe73…` 相等后回绿。
5. **独立注入（reviewer 自做，非脚本自测）**：关掉私有源树中 **fence** 符号拒绝分支（脚本自测的是 swym 分支，非同一处）⇒ `fence cfx0, extsym` 回 rc=134 + `LLVM ERROR`；同一 `run.sh` → `RESULT: FAIL (3/30 check(s) failed)` rc=1（红项 `fence_external_symbol_clean_diag`、`lit_fence-sbz.s_green`、`make_check-lit_all_green`）；`cp`+md5 还原（`8348fe73…`）→ 重建+安装 → `RESULT: PASS (all 30 checks green)` rc=0；私有源树 `git status --porcelain` 为空，`--source-state llvm-project` = `OK HEAD=ec926beb4dcf count=1 clean=True`。
6. **门控**：`make check-module COMPONENT=llvm TASK_ID=m20-llvm-008` rc=0（`check-lit` `Total Discovered Tests: 190` / `Passed: 190`，`fence-sbz.s`、`swym-sym.s` 均 PASS；`test-codegen` `Results: 19/19 passed`；`check-instrinfo` `0 errors`、263 records；`check-cfx-alias-table` OK），共享安装根 4 个工具 md5 before=after（`llvm-mc 227e2f8c… [PASS]`）；`check-component-changelog` rc=0；`check-case-ledger` 现场 5890 条 rc=0，`--write` 后 md5 不变、`git diff` 仅 `fence-sbz.s 79fc0fff` +1 行；`check-tests-index` rc=0；`check-index-blobs` llvm 无失配（3 失配全在 chipyard，非本件）。
7. **补丁机制**：`DADAO_SOURCE_ROOT=<私有 source 父目录> make check-patch-tree` rc=0、`llvm-project: 99 patch(es)`、llvm 段无 `source worktree absent`（⑥⑦⑧⑨ 实跑通过）、`12 patch set(s), 466 patches OK`。
8. **finding（不阻断，交 architect）**：① 证据脚本把 `DADAO_SOURCE_ROOT` 指到组件目录而非其父目录 ⇒ 该条 check 只跑结构断言、跳过⑥⑦⑧⑨；本条已由 reviewer 用正确根复跑坐实 0 problem，请修脚本传参。② 共享根 `make check-patch-tree` rc=2、4 个 llvm problem 全是本件 2 个改动补丁对**共享源树**的⑥/⑨失配——共享源树单写者（合并时主会话 apply-series），本件不可写，合并后须重放复跑。③ `make check-knowledge-refs` rc=2，2 条不可复现引用全在 `m20-infra-007` 任务书（HEAD 既有、本件未改 ⇒ 基线红）。④ 自审表 F7 写「6 项」，实为 6 文件 + 本任务书 = 7 行（笔误）。

**判决：Accepted**——验收命令块在 reviewer 自己的重跑下全绿（含独立注入 FAIL → 还原 → 回绿），硬约束（独立 worktree/不提交、只动任务书列出的 6 文件 + 本任务书、不改 `spec/`/契约/`Makefile`/版本号、组件补丁走私有树、证据脚本落运行期证据目录、完成区 7 行无运行期路径）逐条守住；finding ②③ 属合并时序与他件基线，不归本件。

