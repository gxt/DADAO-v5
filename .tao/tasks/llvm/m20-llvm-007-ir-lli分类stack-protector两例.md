# m20-llvm-007: ir-lli 结构性检查分类 stack-protector 两例（exclude / no-value-entry）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（M20 L2 收口最后一项；非阻塞，独立单文件 `tests/unit/llvm/ir-lli/manifest.yaml`）
**可并行分片**：否（单文件 manifest.yaml，2 条同属一处；且 ir-lli 结构闭包需在完整 manifest 上判等，无分片必要）
**预估**：≤30 min（仅 manifest.yaml 加 2 条 exclude + 跑 `make check-unit` / ir-lli 结构检查 + fail-closed 注入证据；无组件重建）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（install-host；ir-lli 需 host `lli` + DADAO target 工具链）

## 背景（问题根源 + 已核实事实，自包含）

`make check-unit` 的 ir-lli 成员（驱动 `tools/testcases/diff_ir_lli.py`）结构性检查 FAIL：`unclassified=2`，两个文件是
`tests/unit/llvm/lit/CodeGen/DADAO/stack-protector.ll` 与
`tests/unit/llvm/lit/CodeGen/DADAO/stack-protector-guard-tls.ll`。

**根源**：这两个 `.ll` 是 `m14-llvm-002`（提交 `e620c5e6c`，2026-11-14 05:17）引入的 SSP（栈保护）FileCheck 覆盖模块，落在 ir-lli manifest 的 corpus root `tests/unit/llvm/lit/CodeGen/DADAO` 下，但 manifest 的 `include`/`exclude` 都未登记它们 ⇒ 结构闭包断言（`include` ∪ `exclude` 必须等于磁盘全部 `*.ll` 且不相交）判定「未归类」⇒ FAIL。已登记 `ISS-left-005`（`.tao/knowledge/issues-left.yaml`，scope llvm/infra，title 即本红）。

**已核实事实（逐条可复验）**：

1. 两文件 RUN 行均为结构型 `llc | FileCheck`：`stack-protector.ll` 是 `%llc -march=dadao -O0/-O2 ... | %FileCheck --check-prefix=SP`；`stack-protector-guard-tls.ll` 是 `%not %llc ... | %FileCheck --check-prefix=ERR`（负例：TLS guard 须被拒）。两文件均**无 `@main`**（`grep -n "define.*@main"` 两文件 0 命中），故无 `i64 @main()` value channel，值级差分（host `lli` 退出码 vs DADAO 退出码）不适用。
2. manifest 当前状态：`include=20`、`exclude=82`、磁盘 `.ll` 合计 `on-disk=104` ⇒ `104 - 20 - 82 = 2` 未归类，正是这两个 stack-protector 文件（`grep stack-protector manifest.yaml` 0 命中）。
3. 驱动 `CLASS_VOCAB`（`tools/testcases/diff_ir_lli.py:89`）已定义 `no-value-entry` = `"no `i64 @main()` value channel (structural / FileCheck coverage module)"`——**无需新增 class**，复用既有口径。

**处置口径**：归 **`exclude` + `class: no-value-entry`**（**不是 `include`**——include 会要求 `lli` 对无 `@main` 的模块跑出值，语义错）。这与 manifest 既有 (e)–(m) 段对同 corpus root 下其它 `llc|FileCheck` 结构型 lit 测试的分类完全一致（先例：`TESTCASES-040m` 补 8 条、`INTEG-034m` 补 13 条、`ISS-326` 补 11 条、`ISS-336` 补 2 条，均 `no-value-entry`）。

**对照关系（内容溯源，非执行必需）**：无上游参考——本件是对本仓 `m14-llvm-002` 已落盘的两个 lit 测试做 manifest 分类补登记，分类口径（`no-value-entry`）与理由措辞沿用 manifest 内既有同类条目；不改任何判定逻辑（`tools/testcases/diff_ir_lli.py` 不动）。

## 目标（分条，可验收）

1. **manifest.yaml 追加 2 条 `exclude`**（`class: no-value-entry`），`ir` 路径存在、class 在 `CLASS_VOCAB` 内、`reason` 写明「stack-protector 的 FileCheck 覆盖模块，无 value channel；目标侧由 lit CodeGen 覆盖」。建议在文末 (m) 段之后新增 (n) 段，条目如下：

   ```yaml
   # (n) m14-llvm-002 栈保护 FileCheck 覆盖模块（SSP guard 降级），无 @main 值通道；
   #     已登记 ISS-left-005；归 exclude（no-value-entry），目标侧由 lit CodeGen 覆盖。
   - ir: tests/unit/llvm/lit/CodeGen/DADAO/stack-protector.ll
     class: no-value-entry
     reason: "stack-protector 的 FileCheck 覆盖模块，无 value channel；目标侧由 lit CodeGen 覆盖。"
   - ir: tests/unit/llvm/lit/CodeGen/DADAO/stack-protector-guard-tls.ll
     class: no-value-entry
     reason: "stack-protector 的 FileCheck 覆盖模块，无 value channel；目标侧由 lit CodeGen 覆盖。"
   ```

2. **结构闭包转绿**：`include` 仍 20、`exclude` 82→84、`unclassified` 2→0，且 include/exclude 不相交（overlap=0）、missing=0；值级差分 `20/20 matched` 不受影响（本件不动 include）。

3. **fail-closed 仍生效**：删掉一条新 exclude ⇒ 结构检查 FAIL（`unclassified=1`、rc=1）；还原 ⇒ 绿。给出真实输出 + `cp`+md5 闭合。

4. **不回归**：`make check-unit` rc=0（若 `check-picolibc-tests` 的 `math_test` 等其它基线红仍在，逐行归因——与 `m20-llvm-006` 复核记录一致，非本件引入）；`make check-knowledge-refs` rc=0。

## 范围（真源与落点）

- `tests/unit/llvm/ir-lli/manifest.yaml`（`exclude` 追加 (n) 段 2 条 `no-value-entry`）。
- 本任务书。
- **不改**：`tests/unit/llvm/lit/CodeGen/DADAO/stack-protector*.ll` 两个源文件本身、`tools/testcases/diff_ir_lli.py`（判定逻辑/`CLASS_VOCAB`）、spec/`.tao/contracts/`/引擎/Makefile/门控、`include` 段任何条目。**不升版本号**。

## 约束（硬约束）

1. 独立 worktree（分支 = `m20-llvm-007`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、**无运行期路径**（禁 `.work/**` 具体路径/绝对路径/构建树/安装根/家目录）。
2. 只动上节「范围」列出的文件；**不改** `.ll` 源文件、spec/契约/引擎/Makefile/`diff_ir_lli.py`；**不升版本号**。
3. 本件无组件补丁/源树改动，**不重建 LLVM**；仅依赖已就绪的 host 工具链（`lli`/`llc`/`llvm-mc`/`qemu-system-dadao`）跑 ir-lli。若 `install-host` 缺失按需 `make install-host`，但本件不改任何补丁/源码。
4. 分类语义以「无 `@main` ⇒ `no-value-entry`」为准，从磁盘文件内容派生（`grep @main`），不从实测反推；class 必须落在 `CLASS_VOCAB` 内。
5. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`。
6. 术语红线：`bank`=寄存器组（本件不涉寄存器组，注释措辞留意）。

## 验收（逐条贴真实 rc）

1. **修复前复现**：跑 `make check-unit`（或直接跑 ir-lli 驱动 `tools/testcases/diff_ir_lli.py`）记录 `structural: on-disk=104 include=20 exclude=82 unclassified=2`、两文件为 `stack-protector.ll`/`stack-protector-guard-tls.ll`，rc=1——留真实输出作对照。
2. **修复后**：`make check-unit` 的 ir-lli 段 `unclassified=0`、`overlap=0`、`missing=0`、`hits 20/20 matched`，`check-unit` rc=0；若 `math_test`（picolibc）等其它基线红仍在 ⇒ 逐行归因（基线文件在场对照，非本件引入，完成区记 KNOWN-RED + issue）。
3. **可达 FAIL ≥1 路**：删掉一条新 exclude（如 `stack-protector.ll` 条目）⇒ 重跑 ir-lli 结构检查 ⇒ `unclassified=1` + rc=1；`cp`+md5 还原 ⇒ `unclassified=0` + 绿——留真实输出与 md5 闭合。
4. `make check-knowledge-refs` rc=0（本件不引入 `.work/**` 具体引用、悬空引用）。
5. 约束逐条核：`git status -uall` 与完成区「修改文件」对账一致；无 `.ll` 源文件/spec/契约/引擎/Makefile/`diff_ir_lli.py` 改动；未提交 git。

## 完成区

**测试结果**：修复前 driver `structural: on-disk=104 include=20 exclude=82 unclassified=2`（两文件）rc=1；修复后 `on-disk=104 include=20 exclude=84 unclassified=0 overlap=0 missing=0` rc=0。`make check-unit` **rc=2**：check-lit 188/188 PASS、test-codegen 19/19 PASS、test-elf 5/5 PASS、check-picolibc-tests PASS(fail=0,blocked=0)，**唯一红**为 ir-lli 值级 `hits 0/20 (qemu timeout 30s)`——既有工具链回归，非本件引入（下方坑①）。fail-closed：删 1 条 exclude ⇒ `unclassified=1` rc=1；`cp`+md5 还原 ⇒ md5 相同、`unclassified=0` rc=0。`make check-knowledge-refs` rc=0；证据脚本 9/9 检查 PASS rc=0。
**修改文件**：`tests/unit/llvm/ir-lli/manifest.yaml`（(n) 段 2 条 exclude）；本任务书（状态/完成区/自审）；运行期证据目录内 `run.sh`（非入库）。
**验收结果**：`structural: on-disk=104 include=20 exclude=84 unclassified=0 overlap=0 missing=0`；`include=20 exclude=84 targets_in_exclude=2/2`；`define_@main_total=0`；注入 md5 `07ccf4f9…`→还原 md5 `547970d2…`（HEAD 为 `8c947843…`）；check-knowledge-refs 输出 `结果: PASS`（0 引用、0 悬空互指）。
**新发现/坑**：① ir-lli 值级通道在**现装工具链**下整批失效：`llvm-mc` 对 `.globl` 目标 `call [rb0, main]` 发 `R_DADAO_REL26` 而非就地解析，而 ir-lli 的 `objcopy --only-section=.text` 平铺管线不应用重定位 ⇒ call 目标=0 ⇒ MemRAS 溢出，guest 不退出（20/20 qemu timeout）。独立复现（不改仓库文件）：同一 `.s` 把 `.globl main` 换成 `.local main` ⇒ 无重定位，qemu rc=118，与 host 值 118 相同。该红早于本件、此前被 structural 门遮挡（ISS-left-005 只记结构分类），与 include 未动无关。② 2026-10-27 的 ir-lli 19/19 绿是在旧 LLVM 下取得；现装 llc/llvm-mc md5 已变（`718096fe…`/`227e2f8c…`）。
**遗留问题**：① 值级 20/20 无法在现装工具链下复现，`check-unit` 无法回绿，需主会话裁定并另立任务（候选修法：LLVM 解析同节 `.globl` REL26 / ir-lli 走 ld / crt0 用 local 别名；均超出本件「只动 manifest」范围）。② ISS-left-005 台账收口由主会话 `/complete` 裁定。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 新增条目位置/缩进/YAML 合法性 | ✅已修 | 文末 (n) 段，2 空格条目 + 4 空格键 | `yaml.safe_load` 成功（include=20/exclude=84） |
| F2 分类口径须由文件内容派生、class 在词表内 | ✅已修 | class 复用 `no-value-entry` | `grep define.*@main` 两文件 0 命中；structural 无 bad-class |
| F3 fail-closed 可能因脚本吞码假绿 | ✅已修 | run.sh 逐命令 `rc=$?` 断言，无 `tee` | 删条 rc=1/unclassified=1；还原 rc=0 |
| F4 check-unit 红是否被掩盖 | ✅已修 | 实跑并逐成员归因 | 真实 rc=2，唯一红 ir-lli 值级；自测复现 REL26 根因 |
| F5 越界改动风险 | ✅已修 | 只改 manifest | `git status -uall` 仅 manifest（+本任务书） |

#### 第 1 轮 reviewer 验收

以下输出均为 reviewer 亲自执行（本任务 worktree 内、相对路径），非采信工程师转述。

1. **范围/快照对账**：`git status --porcelain -uall` = 仅 `tests/unit/llvm/ir-lli/manifest.yaml` + 本任务书；`git diff --numstat` manifest `10 0`（纯追加、0 删除 ⇒ include 段与既有条目未动）；分支 `m20-llvm-007`、HEAD `6088ef499 派单 m20-llvm-007`，**未提交**。`.ll` 源文件 / `diff_ir_lli.py` / Makefile / spec / 契约均无改动；与完成区「修改文件」声明一致。
2. **分类正确性**：新增 (n) 段 2 条 `class: no-value-entry`，该 class 在 `CLASS_VOCAB`（`tools/testcases/diff_ir_lli.py:89`）内、`reason` 非空且写明「FileCheck 覆盖模块、无 value channel、目标侧由 lit CodeGen 覆盖」；reviewer 独立 `grep -c 'define.*@main'` 两文件均 `0` ⇒ 归 exclude（非 include）口径成立。
3. **重跑证据脚本**（运行期证据目录内的 `run.sh`）→ `RESULT: PASS (all checks green)`、`EXIT=0`：`structural: on-disk=104 include=20 exclude=84 unclassified=0 overlap=0 missing=0`、`include=20 exclude=84 targets_in_exclude=2/2`、`define_@main_total=0`；脚本内 fail-closed：删 1 条 ⇒ `exclude=83 unclassified=1` rc=1 → `cp`+md5 还原（`547970d287462e2f935a747b627e67d8`）⇒ 回绿；`make check-knowledge-refs` `结果: PASS` rc=0。
4. **脚本审核**：断言直接调驱动自身 `load_manifest`/`structural_check`（无重复实现、计数现场派生、无写死 104/20）；逐命令取 `rc`、无 `tee` 吞码；「删条 → FAIL → 还原 → 回绿」路径可达、非恒真。
5. **独立注入复证（reviewer 自做，非脚本自测）**：注入**另一条** `stack-protector-guard-tls.ll` 条目（脚本自删的是 `stack-protector.ll`）⇒ `independent_injection_removed=1`，同一 `run.sh` → `RESULT: FAIL (4 check(s) failed)`、`INJECTED_EXIT=1`；`cp` 备份还原后 md5 与注入前逐字节一致（`547970d287462e2f935a747b627e67d8`）⇒ 重跑 `RESULT: PASS`、`EXIT=0`。
6. **与 `m20-testcases-018` 正交**：该任务书明写「与 `m20-llvm-007`（结构闭包，改 manifest）正交、互不阻塞」「本件只管值级（改 `diff_ir_lli.py`）」；值级 `hits 0/20`（`llvm-mc` 发 `R_DADAO_REL26`）源自工具链平铺管线，本件不动 include 集合与驱动 ⇒ **不因值级红判本件**。
7. **`check-knowledge-refs`**：重跑 rc=0（`结果: PASS`，0 具体 `.work/**` 引用、0 悬空互指）。

**判决：Accepted**——验收命令在 reviewer 自己的重跑下全绿（含独立注入 FAIL→还原回绿），硬约束（只动两文件、不改 include/`.ll`/驱动、不升版本号、未提交）逐条守住；值级 0/20 归 `m20-testcases-018`。

## 说明（边界、口径、假设）

- **ISS-left-005 关闭不在本件文件范围**：本件只改 `manifest.yaml` 使 ir-lli 结构闭包转绿；`.tao/knowledge/issues-left.yaml` 里 ISS-left-005 的 `resolved_by`/`closed_in` 更新是否随本件收尾，由主会话 `/complete` 时裁定（本件不写台账、不改知识台账）。
- **为何是 exclude 而非 include**：两文件无 `@main` 值通道（`grep "define.*@main"` 0 命中），值级差分「host exit == dadao exit」无从比较；`include` 会要求 host `lli` 对无 `@main` 模块跑出退出码，语义错。`exclude` + `no-value-entry` 与 manifest 既有结构型 lit 测试同口径，不改判定逻辑、不删文件、不「以排除掩盖能力」（目标侧仍由 lit CodeGen 覆盖）。
- **`stack-protector-guard-tls.ll` 是负例**（`%not %llc`，断言 llc 拒绝 TLS guard），但分类逻辑只看「是否有 `@main` 值通道」，与正/负例无关——仍归 `no-value-entry`。
