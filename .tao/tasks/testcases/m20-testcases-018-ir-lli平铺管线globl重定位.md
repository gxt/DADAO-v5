# m20-testcases-018: ir-lli 平铺管线 `.globl` 重定位收口（值级 0/20 → 20/20）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（与 `m20-llvm-007`（ir-lli 结构闭包，改 `manifest.yaml`）正交、互不阻塞；`.globl` 局部化先例见 `m20-testcases-001`（已验证，`tools/testcases/unit/run_codegen_e2e.py` 的 `_localize_defined_globals`）；`m14-llvm-007`「同节 global 仍发 `R_DADAO_REL26`」行为已合入）
**可并行分片**：否（单驱动脚本 `tools/testcases/diff_ir_lli.py` + 单门控 `make check-unit` 第 4/5 步；20 例共用同一平铺管线，无分片必要）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

- **与 `m20-llvm-007` 分工**：`m20-llvm-007` 收结构闭包（`unclassified=2`，改 `manifest.yaml` exclude）；本件收值级（`hits 0/20`，改 `diff_ir_lli.py`）。两者文件不同、互不阻塞，可并行；收尾都汇入 `make check-unit` 全绿。
- **为何改驱动不改 `.ll` 语料**：`.globl main` 是 `llc` 对合法全局 `@main` 的必然输出，属工具行为非语料缺陷；在驱动侧做 TU 内局部化与 `m20-testcases-001`（test-codegen raw 管线）同口径，不污染语料、不改 linked-ELF 语义（`run_elf_e2e.py`/`test-elf` 有 linker，仍走 `.globl` + 重定位）。
- **fail-closed 边界**：值级 include 用例均单 TU 自包含，理论上无未定义外部名；若某例未来引入外部引用，`.globl` 保留 ⇒ 残留重定位 ⇒ objcopy 丢弃 ⇒ guest 不退出 ⇒ 无 hit ⇒ FAIL，不会被静默判绿。
