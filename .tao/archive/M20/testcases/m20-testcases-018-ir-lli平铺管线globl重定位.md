# m20-testcases-018: ir-lli 平铺管线 `.globl` 重定位收口（值级 0/20 → 20/20）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（与 `m20-llvm-007`（ir-lli 结构闭包，改 `manifest.yaml`）正交、互不阻塞；`.globl` 局部化先例见 `m20-testcases-001`（已验证，`tools/testcases/unit/run_codegen_e2e.py` 的 `_localize_defined_globals`）；`m14-llvm-007`「同节 global 仍发 `R_DADAO_REL26`」行为已合入）
**可并行分片**：否（单驱动脚本 `tools/testcases/diff_ir_lli.py` + 单门控 `make check-unit` 第 4/5 步；20 例共用同一平铺管线，无分片必要）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（install-host；ir-lli 需 host `lli` + DADAO target 工具链 `llc`/`llvm-mc`/`llvm-objcopy`/`qemu-system-dadao`）

## 背景（问题根源 + 已核实事实，自包含）

`make check-unit` 的 ir-lli 成员（驱动 `tools/testcases/diff_ir_lli.py`，Makefile `_locked-check-unit` L1826-1833）**值级差分当前 0/20**：`hits: 0/20`、rc=1（结构检查 `unclassified` 正常，见 `m20-llvm-007` 另行处理；本件只管值级）。

**根源**（平铺管线无 linker，`.globl` 重定位被 objcopy 丢弃）：

1. 平铺管线：`llc -march=dadao <ir> → 拼接 crt0_user.s + <prog>.s（合并 TU）→ llvm-mc -filetype=obj → llvm-objcopy -O binary --only-section=.text → QEMU`。
2. `llc` 对全局函数默认输出 `.globl main`（及留在 external linkage 的辅助函数，如 `call_direct_ret.ll` 的 `add3`、`call_multiarg_stack.ll` 的 `sum18` 等）。
3. 现装工具链（含 `m14-llvm-007`「同节 global 仍发重定位」行为）：`llvm-mc` 对 `crt0_user.s` 的 `call [rb0, main]` 发 `R_DADAO_REL26`。
4. `llvm-objcopy -O binary --only-section=.text` 不施加/不保留重定位 ⇒ `call` 目标 = 0 ⇒ guest 不退出（MemRAS 溢出），QEMU 无有效退出码 ⇒ 该例 `dadao` 值为 None ⇒ 无 hit。

2026-10-27 时的 19/19 绿是**旧 LLVM 行为**（旧工具链不对同节 global 发 REL26）；现装工具链下**必现**。

**已核实事实（逐条可复验）**：

- `tests/unit/llvm/ir-lli/` 下无 `.s`；`.globl main` 来自 `llc` 对 `.ll` 的输出（非 corpus 资产，属运行期产物）。
- `tools/testcases/diff_ir_lli.py` 目前**只有** `.text.start → .text` 改写（`_CRT0_TEXT_START_RE`，L122-127，先例：无 linker，crt0 的 `.text.start` 改 `.text`），**没有** `.globl` 局部化处理；拼接步骤在 `target_value()` L303-323。
- manifest `include=20`（`arith_*`/`branch_*`/`call_*`/`mem_*`/`ptr_*` 13 例 + `m6_*` 6 例 + `m10-i64-shift` 1 例）。

**对照关系（内容溯源，非执行必需）**：`m20-testcases-001`（已验证）已在 `tools/testcases/unit/run_codegen_e2e.py`（test-codegen 的 raw 单 TU 管线）用 `_localize_defined_globals` 解决同一类问题——把 TU 内**已定义符号**的 `.globl` 改写为 `.local`（`llvm-mc` 对 `.local` 同节符号自行解析），**未定义外部名保持 `.globl`**（残留重定位由 test-codegen 的 SHT_RELA 断言 fail-closed）。本件把同一修法移植到 `diff_ir_lli.py`（该驱动无 SHT_RELA 断言，残留重定位表现为 guest 不退出 → 无 hit → FAIL，天然 fail-closed）。

## 目标（分条，可验收）

1. `diff_ir_lli.py` 在「crt0+prog 拼接」步骤后、交给 `llvm-mc` 之前，把合并 TU 里**已定义符号**的 `.globl <sym>` 改写为 `.local <sym>`（平铺二进制无 linker，符号可见性无意义）；未定义外部名保持 `.globl`（值级 include 用例均单 TU 自包含，理论上无外部名；若出现则残留重定位 → objcopy 丢弃 → guest 不退出 → FAIL，天然 fail-closed）。
2. **加断言防静默**：改写数必须 > 0（至少 `main` 命中；`== 0` 时打印 `no .globl localized` 并按 FAIL 返回，禁止静默无效）。
3. ir-lli 值级 **20/20 hits、20/20 matched、rc=0**；结构检查 `unclassified=0`、fail-closed 不受影响；不改 manifest include 集合、不改 `.ll` 语料、不改 `llvm-mc`/llc。

## 修法（定死一种，不留两套）

在 `tools/testcases/diff_ir_lli.py` 的 `target_value()` 内：

1. 移植 `run_codegen_e2e.py` 的 `_GLOBL_DIRECTIVE_RE` + `_LABEL_DEFINITION_RE` + `_localize_defined_globals` 逻辑（本文件无同名函数，需新增；`run_codegen_e2e.py` 是 `tools/testcases/unit/` 下独立脚本，不 import，直接移植并注明来源），把返回改为 `(text, n_localized)` 以带出改写计数。
2. 拼接步骤改为：先拼出合并 TU 文本 `combined = crt0_text + ("" 或 "\n" 补齐) + prog_text`，再 `combined, n_localized = _localize_defined_globals(combined)`，**再**写入 `comb_s`。改写只作用于「`.globl X` 且文本中有 `X:` 标签定义」的符号；`llc` 每名一行、无异常形态漏改（非法名/未定义名一律原样保留 → 由第 3 步的 FAIL 兜底，不静默"修"）。
3. `if n_localized == 0:` 打印 `no .globl localized` 并按 FAIL 返回（`return (None, ..., (r_llc, None, None))`，理由串写清"expected >=1 (.globl main)"）。合并 TU 内 `crt0_user.s` 的 `.globl _start` 一并局部化为 `.local _start`（无害：无 `call [rb0, _start]` 引用，不产生重定位；bootrom 按位置进入 `.text` 首指令，不依赖符号名）。

（只此一种做法；不保留「只局部化 prog / 局部化合并 TU」两套并存，不引入 `llvm-mc`/llc 额外参数。）

## 范围（真源与落点）

- `tools/testcases/diff_ir_lli.py`（新增 `.globl` 局部化 + 断言；`target_value()` 拼接段）。
- 本任务书。
- **不改**：`tests/unit/llvm/ir-lli/manifest.yaml` 的 include 集合、`tests/unit/llvm/**/*.ll` 语料、`tests/ee-user/crt0_user.s`、`llvm-mc`/`llc`/`llvm-objcopy`/`qemu`、`spec/`、`.tao/contracts/`、引擎、`Makefile`、门控。**不升版本号**。

## 约束（硬约束）

1. 独立 worktree（分支 = `m20-testcases-018`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、**无运行期路径**（禁 `.work/**` 具体路径/绝对路径/构建树/安装根/家目录）。
2. 只动上节「范围」列出的文件；**不改** `.ll` 语料/manifest include/crt0_user.s/spec/契约/引擎/Makefile/`llvm-mc`/llc；**不升版本号**。
3. 本件无组件补丁/源树改动，**不重建 LLVM**；仅依赖已就绪的 host 工具链跑 ir-lli。若 `install-host` 缺失按需 `make install-host`，但本件不改任何补丁/源码。
4. 语义以「平铺二进制无 linker ⇒ 已定义符号须 TU 内解析」+ `m14-llvm-007` 行为派生，不从 QEMU/实测反推；改写只做「已定义 `.globl` → `.local`」，未定义名保留。
5. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`。
6. 术语红线：`bank`=寄存器组（本件不涉寄存器组，注释措辞留意）。

## 验收（逐条贴真实 rc）

1. **修复前复现**：跑 `make check-unit`（或直接 `python3 tools/testcases/diff_ir_lli.py --work-dir <运行期证据目录内 work>`）记录 `hits: 0/20`、rc=1——留真实输出作对照（当前工具链）。
2. **修复后**：ir-lli 值级 `hits: 20/20`、`matched: 20/20`、`diff_ir_lli: PASS`、rc=0；`make check-unit` rc=0（若 `check-lit`/`test-codegen`/`test-elf`/`check-picolibc-tests` 等其它成员有基线红 ⇒ 逐行归因，与本件改动无关，完成区记 KNOWN-RED + issue）。
3. **结构检查不受影响**：`structural: ... unclassified=0 ... overlap=0 missing=0`；fail-closed 仍生效（删一条 exclude ⇒ 该 `.ll` 变 unclassified ⇒ FAIL，`cp`+md5 还原 ⇒ 绿）。
4. **可达 FAIL ≥1 路（注回 `.globl`）**：把局部化步骤禁用（`_localize_defined_globals` 调用改成 `pass` / 拼接后不回写 `.local`，锚点命中恰 1 处）⇒ 该例 FAIL（guest 不退出、`dadao` 值 None、无 hit）→ `cp`+md5 还原 → 回 20/20 绿——留真实输出与 md5 闭合（捕被检命令自身退出码，禁 `tee` 吞码）。
5. `make check-knowledge-refs` rc=0（本件不引入 `.work/**` 具体引用、悬空引用）。
6. 约束逐条核：`git status -uall` 与完成区「修改文件」对账一致；无 `.ll` 语料/manifest include/crt0_user.s/spec/契约/引擎/Makefile 改动；未提交 git。

## 完成区

**测试结果**：证据脚本 5/5 项通过（rc=0）；ir-lli 值级改前/禁用局部化 0/20、改后 20/20（matched 20/20，rc=0）；`make check-unit` 在结构闭合后 rc=0（真源未改时唯一红为 m20-llvm-007 的 `unclassified=2`）。
**修改文件**：`tools/testcases/diff_ir_lli.py`（+49/−4：新增 `.globl` 局部化正则/函数，`target_value()` 拼接后局部化并断言改写数 >0）；本任务书。
**验收结果**：
- 基线（真源 manifest 未改）：`structural: on-disk=104 include=20 exclude=82 unclassified=2`（`stack-protector*.ll`，属 m20-llvm-007），value 阶段未进入，driver rc=1；日志留运行期证据目录。
- 值级（临时 manifest 仅补 2 条 exclude 做结构闭合；真源 manifest/语料/crt0 未改）：`hits: 20/20`、`matched: 20/20`、`diff_ir_lli: PASS`、rc=0；结构 `on-disk=104 include=20 exclude=84 unclassified=0 overlap=0 missing=0`。
- fail-closed：临时 manifest 删 1 条 exclude ⇒ `unclassified=1`、rc=1；`cp` 还原（md5 `9cbc6f7b…`）⇒ 回绿。
- 可达 FAIL（禁用局部化，即注回 `.globl`）：driver md5 `f1e29f09…` → `33927b63…`，rc=1、`hits: 0/20`；`cp` 还原 md5 `f1e29f09…` ⇒ `hits: 20/20`、rc=0。
- `check-knowledge-refs` rc=0；运行期证据目录内 `run.sh` rc=0（含注入→FAIL→还原→回绿自检）。
- `make check-unit`（真源 manifest 未改）：lit 188/188、test-codegen、test-elf、picolibc fast 均 PASS；仅 `[4/5] ir-lli` 在结构阶段 FAIL（`unclassified=2`）⇒ 外层 rc=2。
- 合并门控（临时补 m20-llvm-007 两条 exclude；`cp`+md5 还原，交付态 manifest md5 `8c947843…` 前后一致）：`make check-unit` rc=0、`hits: 20/20`、`diff_ir_lli: PASS`、`check-unit: PASS`。
**新发现/坑**：`llc` 的 `.globl` 行带 `@@ -- Begin function` 尾注释，正则须允许 `@@…` 尾（照搬先例正则；已验证 20 例合并 TU 中已定义符号残留 `.globl` = 0）；`crt0_user.s` 的 `.globl _start` 一并局部化无害（bootrom 按位置进入）。
**遗留问题**：无代码遗留；`make check-unit` 的真源全绿需 m20-llvm-007 两条 exclude 合入（合并门控已实测 rc=0），本件 driver 在结构闭合后值级 20/20 rc=0。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 只改本 TU 已定义名；未定义外部名须保留 `.globl` | ✅已修 | `_localize_defined_globals` 以标签集合过滤 | 专项：仅外部名 n=0 原文不变；定义名 n=1 → `.local`；混合 n=1 |
| `llc` 的 `.globl` 带 `@@ -- Begin function` 尾注释，正则漏匹配会静默失效 | ✅已修 | 正则保留 `(?:@@[^\n]*)?` 尾 | 20 例合并 TU 中已定义符号残留 `.globl` = 0；`_start`/`main`/辅助函数均 `.local` |
| 改写数 0 必须 FAIL，禁静默 | ✅已修 | `n_localized==0` 返回 `no .globl localized` 的 FAIL | helper 构造 n=0 可达；端到端禁用局部化 rc=1、0/20 |
| `_start` 局部化是否破坏 bootrom 入口 | ✅已修 | 按定死修法一并局部化 | 值级 20/20 绿，入口按位置、不依赖符号名 |
| 是否越界改 manifest/语料/crt0/llvm 工具 | ✅已修 | 仅 driver + 任务书 | `git status -uall` 仅列这两项 |
| 计数断言是否恒真、证据脚本能否失败 | ✅已修 | 命中数现场派生（`$N/$N`）；注入前后 md5 必须不同 | 注入分支 md5 变化且 0/20 FAIL，还原回 20/20 |

判决：全部 finding 已处置，状态置 `待验收`；合并门控 rc=0，真源未合入 m20-llvm-007 时的红归因其结构条目。

#### 第 1 轮 reviewer 验收

**重跑记录（reviewer 亲自执行，命令均在任务 worktree 内）**

1. 证据脚本：`bash 运行期证据目录内/run.sh` ⇒ **rc=0，17/17 PASS**（helper 局部化 `n_undefined=0 n_defined=1`、include 集合 20=20、结构 fail-closed `rc=1/unclassified=1`、临时 manifest md5 `9cbc6f7b…` 还原一致、值级 `rc=0 hits=20/20 matched=20/20 unclassified=0`、注入 md5 `f1e29f09…→33927b63…` 后 `rc=1 hits=0/20`、还原 md5 回 `f1e29f09…` 后 `rc=0 20/20`、`check-knowledge-refs rc=0`）。
2. **独立注入①**（改写函数保留计数但返回原文 ⇒ 局部化实际未生效、绕过 `n_localized==0` 断言）：`rc=1`、`structural unclassified=0`、`hits: 0/20 matched: 0/20`、`diff_ir_lli: FAIL`；`cp` 还原 md5 `f1e29f09…` ⇒ `rc=0 hits: 20/20`。
3. **独立注入②**（`n_localized=0`）：`rc=1` 且逐例打印 `no .globl localized (expected >=1, …)` ⇒ 断言分支非静默、可达；还原 md5 `f1e29f09…` 一致。
4. `make check-unit`（真源 manifest，未合 m20-llvm-007）：**rc=2**，lit 188/188、test-codegen/test-elf PASS，仅 `[4/5] ir-lli` 结构阶段 `unclassified=2`（`stack-protector*.ll`，逐行归因 m20-llvm-007，与本件无关）。
5. `make check-unit`（临时补 007 两条 exclude，`cp`+md5 还原）：**rc=0**、`hits: 20/20 matched: 20/20`、`diff_ir_lli: PASS`、`check-unit: PASS (lit + codegen + elf + ir-lli + picolibc fast)`；manifest 还原 md5 `8c947843…`（与改前相同，无 `reviewer temp closure` 残留）。
6. 代码审读：`_localize_defined_globals` 仅改写「名字 ∈ 文本标签集合」的 `.globl`，未定义外部名原样保留（helper 专项 `n=0` 原文不变）；`n_localized==0` 返回 FAIL 分支在 `target_value()` 拼接后、写 `comb_s` 前。

**约束核验**

- 范围：`git status -uall` 仅 `tools/testcases/diff_ir_lli.py` + 本任务书（`+72/−10`），manifest md5 `8c947843…`、`.ll`/crt0/spec/契约/Makefile/llvm 工具均未改；HEAD 仍 `3bae8dd74`（未提交）。
- 注入还原纪律：两次注入均 `cp` 备份 + md5 前后对账，未用 `git checkout/restore/stash`；工作区快照（前后各 `git status -uall` + 目标文件 md5）与完成区「修改文件」声明一致。
- 完成区 12 行（≤30），无具体运行期路径；证据脚本断言计数现场派生、注入非空且有可达 FAIL。

**判决：Accepted**（验收命令在 reviewer 重跑下全部通过，硬约束无违反；`check-unit` 真源全绿待 m20-llvm-007 合入，已按基线红逐行归因）。

## 说明（边界、口径、假设）

- **与 `m20-llvm-007` 分工**：`m20-llvm-007` 收结构闭包（`unclassified=2`，改 `manifest.yaml` exclude）；本件收值级（`hits 0/20`，改 `diff_ir_lli.py`）。两者文件不同、互不阻塞，可并行；收尾都汇入 `make check-unit` 全绿。
- **为何改驱动不改 `.ll` 语料**：`.globl main` 是 `llc` 对合法全局 `@main` 的必然输出，属工具行为非语料缺陷；在驱动侧做 TU 内局部化与 `m20-testcases-001`（test-codegen raw 管线）同口径，不污染语料、不改 linked-ELF 语义（`run_elf_e2e.py`/`test-elf` 有 linker，仍走 `.globl` + 重定位）。
- **fail-closed 边界**：值级 include 用例均单 TU 自包含，理论上无未定义外部名；若某例未来引入外部引用，`.globl` 保留 ⇒ 残留重定位 ⇒ objcopy 丢弃 ⇒ guest 不退出 ⇒ 无 hit ⇒ FAIL，不会被静默判绿。
