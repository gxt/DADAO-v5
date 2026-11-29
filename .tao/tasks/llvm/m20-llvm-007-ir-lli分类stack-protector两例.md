# m20-llvm-007: ir-lli 结构性检查分类 stack-protector 两例（exclude / no-value-entry）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（M20 L2 收口最后一项；非阻塞，独立单文件 `tests/unit/llvm/ir-lli/manifest.yaml`）
**可并行分片**：否（单文件 manifest.yaml，2 条同属一处；且 ir-lli 结构闭包需在完整 manifest 上判等，无分片必要）
**预估**：≤30 min（仅 manifest.yaml 加 2 条 exclude + 跑 `make check-unit` / ir-lli 结构检查 + fail-closed 注入证据；无组件重建）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）

## 说明（边界、口径、假设）

- **ISS-left-005 关闭不在本件文件范围**：本件只改 `manifest.yaml` 使 ir-lli 结构闭包转绿；`.tao/knowledge/issues-left.yaml` 里 ISS-left-005 的 `resolved_by`/`closed_in` 更新是否随本件收尾，由主会话 `/complete` 时裁定（本件不写台账、不改知识台账）。
- **为何是 exclude 而非 include**：两文件无 `@main` 值通道（`grep "define.*@main"` 0 命中），值级差分「host exit == dadao exit」无从比较；`include` 会要求 host `lli` 对无 `@main` 模块跑出退出码，语义错。`exclude` + `no-value-entry` 与 manifest 既有结构型 lit 测试同口径，不改判定逻辑、不删文件、不「以排除掩盖能力」（目标侧仍由 lit CodeGen 覆盖）。
- **`stack-protector-guard-tls.ll` 是负例**（`%not %llc`，断言 llc 拒绝 TLS guard），但分类逻辑只看「是否有 `@main` 值通道」，与正/负例无关——仍归 `no-value-entry`。
