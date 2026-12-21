# m25-infra-002: 旧路径与内嵌 provenance 只读盘点

**模块**：infra
**项目里程碑**：M25
**依赖**：无
**可并行分片**：否（只读盘点）
**预估**：20–40 min
**档位**：小改（≤20 min 复核；只读盘点）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-22 批准 M25：`discussing.md`「M23/M24 归档遗留」记有「旧路径与内嵌 provenance」：`idl/SimRISC-04.idl` 注释 2 处仍写 `contracts/opcodes.yaml`；gem5 补丁含旧 `spec/`/`contracts/` 路径 provenance（M23 记为 17 文件，当前树粗扫范围更大）。需先做只读盘点确定真实范围与可执行边界，再决定清理任务如何拆。

## 目标 / 范围

只读盘点（不改除本任务书外的任何文件），在运行期证据目录产出报告（报告内容同时以精简结论写入完成区）：

1. 枚举 `idl/SimRISC-04.idl` 旧路径（当前已见第 72/89 行 `contracts/opcodes.yaml`），核对现行路径真源（`sdd/data/opcodes.yaml` / `sdd/contracts/`）。
2. 扫描全部组件补丁（至少 gem5 / qemu / chipyard / llvm-project / linux / 其它 `*.patch`）与脚本/文档中的旧路径引用（`spec/`、`contracts/` 非 `sdd/` 前缀；注意识别 `sdd/spec/`、`sdd/contracts/` 等合法现行路径，以及普通英文词/注释中的非路径匹配），按「文件:行:上下文分类」列出：纯注释/provenance、诊断字符串/测试断言/功能代码、历史测量/文档叙事、其它。
3. 分类统计每类数量、涉及组件、清理方式（直接改 / 私有树 `make_patch` 重导出 / 需重建或重锁）、预计风险与建议任务拆分（不在此任务执行）。
4. 标明哪些属于 `m25-spec-001`/`m25-infra-001` 已覆盖范围（避免重复拆任务），哪些是新增范围。
5. 运行只读校验确认现状：`check_contract_spec_facts.py` 默认、`check_patch_tree.py`（只读检查）、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`。

## 验收标准

1. 只改本任务书（完成区/自审）；除运行期证据目录外不写仓库文件；不改任何 patch/spec/contracts/代码。
2. 报告含可复算的扫描命令/过滤规则、逐项清单（文件:行:分类）、分类汇总与建议拆分；至少覆盖上述 2 个指定项与全组件补丁扫描、且明确区分旧路径与合法 `sdd/` 路径。
3. 运行期证据目录内有 `run.sh`（只读扫描 + 断言报告计数与清单一致；默认 rc=0、主工作树拒绝 rc=2、变更集口径仅任务书）；注入 1 路（例如把一条清单断言改错 ⇒ FAIL → `cp`+md5 还原回绿）。
4. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；不 commit/push。

## 约束

- 只读：允许改仅本任务书；运行期报告/脚本落运行期证据目录。
- 不 commit/push；不跑长构建/板测；临时目录与日志命名按 `AGENTS.md` §8；注释按 `AGENTS.md` §9。
- 判定以现行树为准，不凭 M23 快照数字；扫描发现需提供可复算命令。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 17/17 通过（rc=0，主工作树拒绝 rc=2）；注入段 9/9 通过（rc=0，报告副本改动 ⇒ 校验 FAIL、`cp`+md5 还原回绿、额外变更集 ⇒ FAIL）。只读校验现状：`check_contract_spec_facts.py` 默认 rc=0、`check_patch_tree.py` rc=0（555 patches OK）、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0；`make check-knowledge-refs` rc=2（脚本 rc=1）为已知基线红（`discussing.md:15 contract-uart.md`，与 BASE 逐行一致）。
**修改文件**：仅 `.tao/tasks/M25/m25-infra-002-旧路径与内嵌provenance只读盘点.md`（未 commit/push；运行期报告与证据脚本落运行期证据目录、未入库）。
**验收结果**：报告见运行期证据目录内的 `report.md`（逐项清单 `file:line:类别` 1242 行 / 221 文件，命中 token 1350 次）。扫描口径：`git ls-files` 跟踪文本 2726 个（`*.patch` 563 个），排除 `.tao/archive/**`、`.tao/tasks/**` 与未跟踪运行期目录；旧路径正则 `(?<![A-Za-z0-9_./-])(spec|contracts)/`，排除合法 `sdd/spec|contracts/` 2010 行与外部 UDB 路径 `spec/std/**`、`spec/schemas` 6 行。补丁命中 181 文件 / 925 行 / 954 token（全为 `+` 行）：A 类注释/provenance 904、B 类诊断字符串/`#error` 14（gem5 10、qemu 2、chipyard 1、linux 1）、D 类 Kconfig help 7；按组件 gem5 47 文件/261 行、qemu 14/133、chipyard 29/274、linux 65/198、llvm-project 17/49、musl 3/3、picolibc 4/5、busybox 2/2。非补丁命中 40 文件 / 317 行：C 类 303（7 个 changelog 191、18 个 ADR 89、discussing 3、现行 sdd 文档/spec 20）、A 类 7、D 类 7（外部 UDB 6、`gen_spec_archive.py:66` 历史路径功能常量 1）。
**指定项**：`idl/SimRISC-04.idl:72/89` 的 `contracts/opcodes.yaml` 应改 `sdd/data/opcodes.yaml`（编码字段真源在 `sdd/data/`，`sdd/contracts/` 为 `contract-*.md`）；同文本生成块 `sdd/spec/SimRISC-04:230/252` 须由 `idl_render.py` 重渲染，改 `.idl` 后必须 `idl_check_anchor.py --update`（operation 正文 sha256 锁）。
**分类与建议拆分**：详见报告 §4/§6；A 类补丁走私有树 `make_patch` 重导出 + replay；建议拆 S1 IDL、S2 现行 spec 文档指针、S3–S8 按组件补丁（gem5/qemu/chipyard/linux/llvm/小尾部）、S9 非补丁测试/脚本文本；不改成项：changelog、ADR、discussing、外部 UDB 路径、`gen_spec_archive.py:66`。与 `m25-spec-001` 重叠：LLVM `DADAOAsmParser.cpp.patch:1613/1632/1714`（3/9 行）+ `contract-asm.md:3`；与 `m25-infra-001` 文件级重叠：gem5 `node_cfx.hh.patch`/`tiny_cfx.hh.patch`（第 128 行同行）、qemu `helper.c.patch` ⇒ 同补丁须串行。
**新发现/坑**：IDL 旧路径注释不是单文件改动（联动 `sdd/spec/SimRISC-04` 生成块与 `idl/data/exec_anchor.toml` body sha 锁）；补丁旧路径全在 `+` 新增行且当前树 gem5 为 47 文件（M23 快照记 17 文件，不沿用）；`--strict-comments` 13 处注记属 `m25-infra-001` 不修；`contract-asm.md:3` 被 `m25-spec-001` 同行改动，需协调。
**遗留问题**：无未完成项（只读盘点完成）；后续清理任务按报告 S1–S9 由主会话拆分；已知基线红 `discussing.md:15` 未修。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 扫描器把 `DadaoNodeTlb.py.patch` 的 Python docstring 误归 B 类，且 md 代码围栏仅在命中行翻转导致 `SimRISC-04` 生成块注释误归 C 类 | ✅已修 | 补 `.py.patch` docstring 判 A；围栏状态对每行更新 | 重生成报告；validator PASS（A=911/B=14/C=303/D=14，行数 1242 一致） |
| 报告 §4.1 交叉引用写 §5（应为 §6）、S7 有「24 页以上仅注释」笔误、缺 M23 17 文件 vs 当前 47 文件说明 | ✅已修 | 修正引用/笔误，补 M23 快照差异说明 | 重生成报告并 grep 核对；validator PASS |
| `run.sh` 注入段误用默认段 phase 的 scan.json（默认段成功 trap 已删），独立运行 --inject 会失败 | ✅已修 | 注入段在独立 phase 目录内重算 scan.json | `run.sh --inject` 9/9 通过（rc=0） |
| `run.sh` 的 `run_gate` 用 awk 反查 rc 较脆 | ✅已修 | 改为直接捕获 `$?` 写 check | 默认段 17/17 通过（rc=0） |
| 完成区初稿缺 N/M 计数与 `make check-knowledge-refs` 真实退出码 | ✅已修 | 改为 17/17、9/9、make rc=2（脚本 rc=1） | 重跑 run.sh 默认段 rc=0；重跑 `make check-knowledge-refs` 仅基线红 |
| 只读边界自检：除任务书外无仓库改动、报告/脚本不落入库路径 | ✅已修/核 | 变更集口径 `BASE..HEAD ∪ 未提交` 仅任务书；证据落运行期证据目录 | `run.sh` changeset taskbook-only rc=0；注入段 repo-worktree-unchanged rc=0 |

### 第 1 轮 architect 提交与文件集审核（2026-12-22）

- 档位：`**状态** = 待验收`（reviewer 尚未判决）⇒ **WIP 提交**；分支 `m25-infra-002`，**未 push**。
- 提交号：`8459e59a1fea187cc7f7619778274a00a9d45b19` — `WIP: m25-infra-002 旧路径与内嵌provenance只读盘点（待验收）`，1 文件 / +18 −7。
- 文件集对账（`git diff --cached --name-only` ↔ 完成区「修改文件」）：**逐项一致，无漏提/多提/越界**——单文件 `.tao/tasks/M25/m25-infra-002-旧路径与内嵌provenance只读盘点.md`；只读边界核验：变更集仅本任务书，无 patch/spec/contracts/代码改动；`git status --porcelain -uall` 无未跟踪残留。
- 抽查/门控：4 门只读校验均 rc=0（`check_contract_spec_facts.py` 默认、`check_patch_tree.py` 555 patches OK、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`）；`run.sh` 默认段 17/17、注入段 9/9（均 rc=0，主工作树拒绝 rc=2）；报告抽核与完成区一致（IDL 旧路径 2 处、`sdd/spec/SimRISC-04` 生成块副本 2 处、`*.patch` 563 文件 / 925 行命中）；`make check-knowledge-refs` rc=2 为已知基线红（`discussing.md:15 contract-uart.md`，非本任务引入，与 BASE 逐行一致）。
- 待主会话处置：`**状态**` 仍为 `待验收`，交 reviewer 独立验收后再 `/complete`；后续清理任务按报告 S1–S9 由主会话拆分。

### 第 1 轮 reviewer 验收

**重跑记录（reviewer 自跑，真实输出/退出码；证据取自运行期证据目录内的 `run.sh` 与 `report.md`）**
- 默认段：`SUMMARY total=17 failed=0`、`RUN_RC=0`；含 `VALIDATE PASS rows=1242 files=221 matches=1350 cats=A:911,B:14,C:303,D:14`、`CHANGESET OK (1 file: task book only)`、`CHECK main-worktree-refuse-rc2 expect=2 actual=2`。
- 主工作树执行同一脚本：`run.sh: refusing to run in the main worktree`、`MAIN_RC=2`（独立复跑，非采信转述）。
- 注入段：`INJECT_SUMMARY total=9 failed=0`、`INJECT_RC=0`；注入段 phase 目录与默认段相互独立（未复用）。
- reviewer 独立注入 1 路（自选：改被测报告汇总行 1242→1240）：`CHECK report.validate-rc expect=0 actual=1`、`VALIDATE FAIL: summary mismatch/absence`、`SUMMARY total=17 failed=1`、`INJ_RUN_RC=1`；`cp` 还原后 md5 `d3471abac4ca01102c77d587e4d758be` 相等（`MD5_MATCH=OK`），复跑 `SUMMARY total=17 failed=0`、`RERUN_RC=0`。
- 独立复算（reviewer 自己的 `git grep -nP`，不跑其脚本）：全范围 221 文件/1242 行/1350 token；`*.patch` 181 文件/925 行/954 token；组件 gem5 47/261、qemu 14/133、chipyard 29/274、linux 65/198、llvm 17/49、musl 3/3、picolibc 4/5、busybox 2/2；类别补丁 A904/B14/D7、非补丁 A7/C303/D7（C 类内 changelog 191/7 文件、ADR 89/18 文件、sdd 文档 20 行）；补丁命中行首字符 925/925 全为 `+`；合法 `sdd/spec|contracts/` 2010 行；跟踪文本 2726（2729−1 缺失−2 含 NUL）、`*.patch` 563——与完成区/报告逐项一致。
- 指定项：`idl/SimRISC-04.idl` 第 72/89 行两处 `contracts/opcodes.yaml`；生成块 `sdd/spec/SimRISC-04-64位数据运算.md:230/252` 同文本；`python3 idl/tools/idl_render.py --check` rc=0。
- 只读四门：`check_contract_spec_facts.py` rc=0、`check_patch_tree.py` rc=0（14 patch set(s), 555 patches OK）、`check_task_number_refs.py --check` rc=0、`check_milestone_residue.py --check` rc=0；`--strict-comments` rc=1（13 处，属 `m25-infra-001`，本任务不修）。
- 基线红：`make check-knowledge-refs` rc=2（脚本 rc=1，1 悬空 `discussing.md:15 contract-uart.md`），与 BASE 主工作树输出 `diff` 为空（逐行一致，非本任务引入）。
- 重叠标注核验：`DADAOAsmParser.cpp.patch` 命中 9 行、其中 1613/1632/1714 为 `spec/Toolchain-01`（与 `m25-spec-001` 任务书一致）；`contract-asm.md:3` 同行；`node_cfx.hh.patch` 35 行、`tiny_cfx.hh.patch` 9 行且第 128 行含 `spec/DADAO-12`、`helper.c.patch` 38 行、`trans_ctrl.c.inc.patch` 0 行（与 `m25-infra-001` 任务书一致）⇒ 串行结论成立。

**约束核验**
- 只读边界：`git diff --name-status BASE..HEAD` 仅本任务书；任务树与主工作树 `git status --porcelain -uall` 均为空；无 patch/spec/contracts/代码改动 ✅
- 验收标准 2：报告含可复算命令/正则/排除项、逐项清单（文件:行:类别）、分类汇总、S1–S9 建议拆分、两指定项与全组件补丁扫描、旧路径与合法 `sdd/` 路径明确区分 ✅
- 验收标准 3：默认 rc=0（17/17）、主工作树拒绝 rc=2、变更集口径仅任务书、注入 1 路 FAIL→`cp`+md5 还原回绿 ✅
- 验收标准 4：完成区 10 行（≤30）、任务书无运行期/宿主路径（`grep -nE` rc=1）、状态 `待验收`、第 1 轮自审已写入、未 push ✅；注释/出处：变更集仅任务书，任务号引用门控 report-only PASS（0 hits）✅

**Findings（文档级，按 §6.5 不阻断，architect 收尾改）**：① 报告 §4.3/§6 写「`sdd/spec` 6 文件 17 行」，实为 5 文件 17 行（加 `contract-asm.md` 才 6 文件/20 行）；② 完成区「未 commit/push」在 architect WIP 提交后已过期。

**判决：Accepted**（快检查全量重跑通过；无长跑证据项；约束无违反）

### 第 1 轮 architect 交叉复核（§2.5 双模型互验，2026-12-22）

**独立复核（architect 自跑，不采信 reviewer 转述）**
- 计数复算（`git grep -nP '(?<![A-Za-z0-9_./-])(spec|contracts)/' -- ':!.tao/archive' ':!.tao/tasks'`）：全范围 1242 行 / 221 文件；`*.patch` 181 文件 / 925 行；`git ls-files '*.patch'` 563——与报告/完成区逐项一致。
- 补丁命中行首字符 925/925 全为 `+`（0 个非 `+`），印证「补丁旧路径全为 `+` 新增行」。
- 类别抽核：B 类 14 行（chipyard 1 `require`、linux 1 `#error`、gem5 10 `fatal`、qemu 2 `error_report`）全为诊断字符串/`#error` 文本，无路径解析/控制流功能代码；A/C/D 汇总 911/303/14 与报告一致。
- 指定项 `idl/SimRISC-04.idl:72/89` 两处 `contracts/opcodes.yaml` + 生成块 `sdd/spec/SimRISC-04:230/252` 两处，与报告一致。
- 判决复核：reviewer Accepted 无遗漏关键验收项、无约束违反、无过松/过严；只读边界/可复算/计数分类/拆分建议四态核验充分。

**Findings 处置（文档级，不阻断）**
- ① 报告 §4.3/§6「`sdd/spec` 6 文件 17 行」已最小修正为「5 文件 17 行」——`sdd/spec` C 类 17 行跨 5 文件（IDL-ISA/Kaiwu/README/SimRISC-00/Toolchain-01；`SimRISC-04` 2 行为 A 类），加 `contract-asm.md` 1 文件 3 行 = 6 文件/20 行；同步改运行期 `report.md` 与生成器 `m25-infra-002-scan.py`（各 2 处，防重生成回退）。
- 重跑校验：`run.sh` 默认段 17/17 rc=0、注入段 9/9 rc=0（`VALIDATE PASS rows=1242 files=221 matches=1350`）。
- ② 完成区「未 commit/push」为 engineer 写完成区当时的历史叙述（先于 architect WIP 提交），非当前状态错误；按「不改写完成区」保留，仅此说明。

**复核结论：确认 Accepted**（与 reviewer 共识；无补充阻断发现；文档级 finding ① 已在运行期报告/生成器最小修正并回绿）。
