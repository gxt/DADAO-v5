# m20-infra-022: 削减交叉引用与重复注释

**模块**：infra
**项目里程碑**：M20
**依赖**：无（阶段 A 可先做；阶段 B 等当前 ADR-0065 迁移合并）
**可并行分片**：否（跨 `components/**`/`tests/**`/`tools/**` 的注释清扫，串行）
**预估**：2–3 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-12-02 指出：仓库里交叉引用与重复注释过多。

- 代码/测试/工具中引用 `§5.x` 的文件 **171 个**；一次章节换序就要全仓扫，成本过高。
- 大量注释重复 spec/契约原文，而不是“为什么这样做”；规范一改，注释就过期。

根因：每个任务/补丁/测试都机械加 `[DADAO-12 §x]`、把 spec 段落抄进注释，没有机械约束。

## 规则（本任务要固化）

1. **代码/测试/工具/`docs/` 注释不得写数字章节引用**（`§5.2`、`§5.3`…）；要指规范就写**章节标题**（如 `DADAO-12「同步异常进入流程」`）或稳定锚点。
2. **不重复 spec 段落**：注释只写“为什么/约束/坑”，不抄规范正文；规范真源只在 `spec/`。
3. **规范/契约/IDL 的规范性引用**保留数字（它们与 spec 同源、同版本维护）；ADR/历史任务书/archive **不改写**（历史事实）。
4. 新增**报告式**盘查工具 `check-comment-refs`（**不入 L1**）：默认打印 `components/**`、`tests/**`、`tools/**`、`docs/**` 的分目录统计与命中，退出 0；`--check` 才在命中时返回 1（阶段 B 收尾用）。豁免 `spec/`、`.tao/contracts/`、`contracts/`、`idl/`、`.tao/adr/`、`.tao/tasks/`、`archive/`。

## 阶段 A（现在可做）

1. **盘点**：统计各目录 `§[0-9]` 的出现文件/行数；给出“保留（规范/契约）/ 改标题 / 删引用”的分类与数量。
2. **盘查工具**：实现 `tools/infra/check_comment_refs.py` + Makefile 报告式目标；自测（注入 `§5.4` ⇒ `--check` rc=1、移除 ⇒ rc=0）。
3. **规则落点**：`docs/Process-09` 或 `AGENTS` 加一条“代码/测试/工具/`docs` 不写数字章节引用”的约束（一行指针，不复制规范正文）。
4. 不改任何代码/测试语义；阶段 A 只加报告式工具与盘点。

## 阶段 B（等迁移合并后，分批，不承诺一次清零）

> **2026-12-02 分工**：`tests/**` 的测试程序注释/数字 `§` 清理移交 `m20-testcases-047`；本件只做 `components/**`、`tools/**`、`docs/**`，避免重复清同一文件。

5. 只处理**注释/文档正文**里的数字 `§`：替换为章节标题或删除；重复 spec 段落删到“为什么/坑”一行。
6. **排除**：机器数据（`*.tsv` 的 `contract_ref` 列、`tests/data/**` 生成数据）、changelog/历史 README、`.patch` 里的源注释（组件补丁归各组件任务，本任务不手改）。
7. 优先顺序：`docs/`（28 文件/388 处）→ `tests/arch`/`tools` 注释 → 其它；分批交付，每批可独立复核。
8. 不改行为、不改断言、不改 spec/契约/IDL/ADR/历史任务书。

## 阶段 B 盘点（2026-12-03，只读；不改代码/门控/状态）

> 口径：`grep -rInE '§[0-9]'` 现场统计「文件/行/处」（处 = 匹配次数）。机器数据（`*.tsv`、`tests/data/**`）、历史（`changelog.md`）、生成文档不进入手改范围。

### 1. `components/**`（合计 279 文件 / 3713 行 / 4706 处）

| 组件 | `.patch`（文件/行/处） | 正文 `README`（文件/行/处） | `changelog.md`（历史，排除） | `.tsv`（机器数据，排除） |
|---|---|---|---|---|
| busybox | 2/2/2 | — | 1/2/2 | — |
| chipyard | 21/579/680 | 1/72/118 | 1/45/98 | — |
| gem5 | 55/997/1215 | 1/16/21 | 1/34/70 | 1/263/266 |
| linux | 74/453/516 | 1/1/1 | 1/40/96 | — |
| llvm-project | 48/438/558 | — | 1/64/129 | — |
| ltp | — | — | 1/1/1 | — |
| musl | 19/72/82 | 1/5/9 | 1/8/13 | — |
| picolibc | 7/15/20 | 1/2/3 | 1/3/4 | — |
| qemu | 35/530/669 | 1/6/9 | 1/62/121 | — |

- 表内 261+6+9+1=277 文件，另加其它正文 md 2 文件 = **279**（行/处同样相加）；机器数据与历史不计入手改。
- **可动（不依赖在跑任务）**：非 linux 补丁 187 文件/2633 行/3226 处 + README 6/102/161 + 其它正文 md 2/3/3（`chipyard-diff-vs-rocket.md`、`kernel-diff-vs-mainstream-isa.md`）⇒ **195 文件/2738 行/3390 处**。
- **等 `046`**：`components/linux/patches/**` 74 文件/453 行/516 处；linux 补丁全集 106 个，046 工作树改动 13 个（其中 12 个命中 130 行/157 处）。
- **046 改动且命中的组件路径**（全部在 linux 补丁集）：
  `components/linux/patches/arch/dadao/include/asm/{cfx,entry,irqflags,ptrace,time}.h.patch`、
  `components/linux/patches/arch/dadao/kernel/{asm-offsets.c,async_trap.S,entry.S,irq.c,k4_switch_selftest.c,k5_clock_selftest.c,trap.S,traps.c}.patch`
  （`asm-offsets.c.patch` 无命中；余 12 个命中）。
- 046 还改 `tests/unit/linux/**`（10 文件/140 行/149 处命中）、`tools/infra/writer_guard.py`、`tools/linux/suite/run_suite.py`（2 文件/4 行/4 处），以及 `docs/Process-07`（与本批已改同一文件，合并时需对齐）。

### 2. `tests/**`（合计 597 文件 / 3645 行 / 4559 处）

| 子目录 | 文件/行/处 | 归属/等待 |
|---|---|---|
| `tests/arch` | 92/795/1089 | **027 范围**；027 工作树 13 文件/197 行/291 处 |
| `tests/inst` | 286/940/1035 | `11-cfx` 4 文件/37/51 属 027；余归 047 |
| `tests/unit` | 158/684/829 | 046 改 `linux/**` 10 文件/140/149；余归 047 |
| `tests/ee-tiny` | 13/46/59 | 047 |
| `tests/ee-user` | 7/19/20 | 047 |
| `tests/ee-vast` | 11/37/40 | 047 |
| `tests/shared` | 6/17/25 | 047 |
| `tests/tset` | 6/9/10 | 047/套件任务 |
| `tests` 根文件（`*.yaml`/`case-ledger.tsv`/`README`） | 7/30/35 | 027 改 `case-ledger.tsv`；余归 047 |
| `tests/data` | 11/1068/1417 | 机器数据，排除 |

- 非 `tests/data` 合计 **586 文件/2577 行/3142 处**。
- **027 工作树当前改动（23 文件/1005 行/1116 处，全部命中）**：
  - `tests/arch/**`：`common/env-{smon,umon}/env.S`、`hart/{cfx15_xcut,escape_escalation}.S`、`modes.yaml`、`pmem/pmem.S`、`ptw/{expected.yaml,ptw_carrier_tlb.py,ptw_sig.S}`、`time/time_rtl.S`、`umon/{m5_perm_mask_cfxperm,m5_trap_escape}.S`、`umon/umon_fence.py`
  - `tests/inst/11-cfx/`：`cfx2rc_crrr_cfx.S`、`cfx2rd_crrr_cfx.S`、`escape_ciii_cfx.S`、`trap_ciii_cfx.S`
  - 其它：`tests/case-ledger.tsv`、`tests/data/cfx/cfx-register-matrix.tsv`
  - `tools/chipyard/cfx/`：`check_m20cfx.py`、`check_moderows.py`、`m20cfx.S`、`moderows.S`
- `tests/**` 的测试程序注释整体归 `047`；027 B 先合入，避免同文件双写。

### 3. `tools/**`（合计 193 文件 / 1167 行 / 1434 处）

| 子目录 | 文件/行/处 | 备注 |
|---|---|---|
| `tools/testcases/arch` | 42/357/466 | 027 B 的 arch 迁移面，等 027 |
| `tools/testcases` 根文件 | 22/111/139 | 027 合入后再动 |
| `tools/testcases/{inst,integ,lib,parity,unit}` | 23/118/132 | 027 合入后再动 |
| `tools/spec` | 13/45/52 | 含 M13-FP checker；判据同步归本批 |
| `tools/chipyard` | 32/109/130 | 4 文件/15/17 在 027 工作树（`cfx/`） |
| `tools/gem5` | 14/205/243 | — |
| `tools/infra` | 27/168/204 | 046 改 `writer_guard.py` |
| `tools/linux` | 7/14/16 | 046 改 `suite/run_suite.py` |
| `tools/llvm` / `qemu` / `host` | 4/8/10、5/23/30、4/9/12 | — |

- **M13-FP 解析差异**：`tools/spec/check_fp_ieee_audit.py` 的 `RE_CLAUSE = re.compile(r"§\d+(?:\.\d+)*")`（第 44 行）要求表 A/B 的 IEEE 列含 `§<数字>`；本批 docs 已改用 `IEEE <条款号>`，故 4b 由 PASS 变 FAIL。该 checker 未进 `Makefile`，当前 rc=1：5 项既有表 A/B 漂移 + 4b。判据改为接受 `IEEE <数字>`（或条款名）须在 tools 批随 `M13-FP` 一起改。
- `tools/**` 整体等 027 B 合入；`tools/testcases/arch`、`tools/chipyard/cfx` 不可提前动。

### 4. 建议批次与预估（按现场行数）

> 估算口径：读取/替换 250–350 行/小时（含量点与自审），复核另加 20–30%；不是实测承诺。

1. **components 非 linux 补丁 + README + 其它正文 md**（195 文件/2738 行/3390 处）：8–11 h，可立即开工。
2. **components/linux/patches**（74/453/516）：1.5–2.5 h，**等 046 合入**（13 个文件重叠）。
3. **tests/arch + 027 已改 tests/tools**（23/1005/1116）：3–4.5 h，**等 027 B 合入**。
4. **tests 其余非 data**（563/1572/2026）：5–7 h，**等 027/047 合入**。
5. **tools 其余**（147/795/951，扣 027 的 4 文件与 `tools/testcases/arch`）：2.5–3.5 h，**等 027 B 合入**。
6. **M13-FP checker 判据同步**（1 文件）：0.5 h，随第 5 批。

合计约 1.5–2 个工作日 + 复核，符合原估 2–3 天。**必须等待**：046（linux 补丁、`tests/unit/linux`、`tools/{infra,linux}`、`docs/Process-07` 合并冲突）；027 B（`tests/arch`、`tests/inst/11-cfx`、`tests/case-ledger`、`tests/data/cfx`、`tools/chipyard/cfx`、`tools/testcases/arch`）；047（全部测试程序注释）。

## 验收

- 阶段 A：报告式工具实现 + 自测双向可达（`--check` 注入 ⇒ rc=1、删除 ⇒ rc=0）；盘点数字现场派生；默认 `make check-comment-refs` rc=0 且 `make check` 不因其红；不改代码语义。
- 阶段 B：按批次把范围内的注释/文档正文清到 0；机器数据/补丁/历史不在范围；每批 `check-comment-refs --check` 对剩余批次可见。
- 工具必须能失败：`--check` 注入一处 `§5.4` ⇒ rc=1，删除 ⇒ rc=0。

## 约束

- 独立 worktree（分支 `m20-infra-022`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 阶段 B 与引擎/内核迁移串行，不得趁迁移未合入时大批改同一文件。
- 不新增 issue（清理由本任务跟踪）。

## 完成区

**测试结果**：`--self-test` rc=0（注入 `§5.4` ⇒ `--check` rc=1、删除 ⇒ rc=0、空扫描面 ⇒ rc=2）；默认报告 rc=0；`--check` 基线 rc=1；`make check-comment-refs` rc=0。运行期证据目录内 `run.sh` **25/25 PASS、rc=0**（grep 加 `-I` 后 `expected=1095 actual=1095`）。
**修改文件**：新增 `tools/infra/check_comment_refs.py`；`Makefile`（`.PHONY`/help/目标，**未入 `_locked-check`**）；`docs/Process-09-测试组织规范.md`（§1 一行规则）；本任务书规则/阶段/验收/完成区。
**验收结果**：基线 **1095 文件/8796 行/11059 处**——components 276/3693/4674、tests 598/3648/4563、tools 193/1167/1434、docs 28/288/388（`grep -I` 独立复核逐项相等）。分类口径＝按命中行归类（文件可跨类；机器数据/补丁/历史不计入改标题）：
- `改标题`（注释/文档正文）：**812 文件/4090 行/5060 处**
- `删引用`（`[TAG §N]` 机械标签行）：**6 文件/42 行/63 处**
- `保留-生成数据`（`tests/data/**`、`*.tsv`、`decode-assertions.tsv`）：13/1334/1686
- `保留-历史`（`changelog.md`）：11/257/529
- `保留-补丁`（`.patch`，归组件任务）：259/3073/3721
- `保留-规范/契约/IDL/ADR/tasks/archive`：247/4010/6239
- 校验：三类 in-scope 行数 4090+42+1334+257+3721 = **8796**、处数 **11059**，与报告总数相等；in-scope 去重文件 1095。
**新发现/坑**：① 机器数据不能按注释清扫：`tests/data/GEM5-002t-semantic-matrix.tsv` 的 `contract_ref` 列被 `tools/gem5/{check_b6,check_b7,gen_decode_table,refresh_matrix_notes}.py` 消费，`components/gem5/decode-assertions.tsv` 与 `decode_*.inc.patch` 由其生成 ⇒ 阶段 B 排除，补丁清理归组件任务。② 工具自身文字写具体数字引用会自指命中；用 `§N`/`\u00a7` 拼装（首版曾因 docstring 示例多计 1 处）。③ `.patch` 259 文件/3721 处是最大单一来源，本任务不手改。④ 实跑 `make check` rc=2 停在无关的 `check-temp-dirs`（他人陈旧临时目录 `m21-chipyard-008`/`m19-017-backup`），全输出 0 次提及本工具；未删他人目录。
**合入状态**：阶段 A 已合入（本提交）；阶段 B（按 `docs/` → `tests/arch`/`tools` → 其它，清注释/文档正文数字 `§`）**待派**。
**遗留问题**：阶段 B 按新范围分批：`docs/` 388 处 → `tests/arch`/`tools` 注释 → 其它；排除 `.tsv`/`tests/data` 生成数据、changelog/历史 README、`.patch`。不承诺一次清零，不新增 issue（本任务跟踪）。
- 非阻断 finding（第 2 轮，终审后归档）：① `--classify` 的 `IN-SCOPE-TOTAL files=` 是「扫描文件数」（2194）而非「命中文件数」（1095），口径易误读，建议改名或另打 `hit-files=`；② `keep-generated` 以 `.tsv` 后缀兜底、`keep-history` 只匹配 `changelog.md`，阶段 B 排除的「历史 README」未覆盖，动手前按实际文件复核口径；③ `keep-normative`（247/4010/6239）不在扫描面内、无断言，且不可与 in-scope 五桶相加。

### 阶段 B 第一批（docs，2026-12-03）

**测试结果**：运行期证据目录内 `run.sh` **33/33 PASS、rc=0**；`docs` 数字 `§` 残留 **5 文件/47 行/56 处**，全部为生成/输入文档并已获工具豁免；其余 23 文件清零（阶段 A 基线 28/288/388 ⇒ 清 23/241/332）。
**修改文件**：23 个 `docs/**`（Process-01/02/04–09、DDLN 6 册、TestReports 5 册、core-*、execution-*、fp-oracle、repository-layout）；`tools/infra/check_comment_refs.py`（docs 生成豁免：文件头标记 + 显式列表）；本任务书；证据 `run.sh`（`run-a.sh` 存阶段 A 版）。
**验收结果**：`make check-comment-refs` rc=0；`--check` rc=1 **仅因 tests/components/tools**（无 docs 桶；TOTAL 10699 == 非 docs grep）；`--self-test` rc=0；`check-knowledge-refs`/`check-dirs`/`check-wuming-cycles`/`git diff --check` rc=0。
**新发现/坑**：① `docs/core-wuming-cycle-model.md` 是 `gen_wuming_cycles.py` 的输入，任何编辑都会使 `contracts/wuming-cycles.yaml` 的 `source_doc_sha256` 与共享源树 `wuming_cycles.cc` 失配 ⇒ 本批**整体回退**该册（28 行残留），归 tools/契约批。② 4 份 TestReports 带 `<!-- 现场生成，勿手改 -->`（19 处），改文档须同步 `acceptance_report`/`three_platform_matrix`/`compare_chipyard`/`check_toolchain` ⇒ 归 tools 批。③ `M13-FP` 的 IEEE 列改为 `IEEE <条款号>`（稳定外部锚点）；`tools/spec/check_fp_ieee_audit.py` 的 4b 仍按 `§` 解析（该 checker 本已因表 A 漂移 rc=1 且未入 `make check`），需 tools 批改判据。④ 临时生成器曾误写 `contracts/wuming-cycles.yaml` 的 sha，已用反向补丁还原（该文件无改动）。⑤ 工具新增 docs 生成豁免：`docs/` 文件前 5 行含「现场生成，勿手改」或命中 `EXEMPT_DOCS`（cycle model + 4 报告）⇒ 不计数；自测含「仅豁免文档带 § ⇒ rc=0、手写 doc 注入 § ⇒ rc=1」双向。
**遗留问题**：① 5 文件按生成/输入文档豁免（不改生成器/契约/`.work/source`）。② `M13-FP-IEEE` 的 checker 仍按 `§` 解析 IEEE 列，与 `IEEE <条款>` 记法不符；该 checker 本已 rc=1 且未入 `make check`，判据同步归 tools 批。阶段 B 后续：`components/**`、`tools/**` 批。

### 阶段 B shard A（components 非 linux，2026-12-03）

**测试结果**：运行期证据目录内 `run.sh` **25/25 PASS、rc=0**；shard A 69 文件 / 1205 行 / 1500 处清零；残留 **3 处**字符串字面量（诊断文本，仅注释不改语义）。
**修改文件**：`components/{qemu,chipyard,picolibc,busybox}/**` 69 文件（qemu 36 / chipyard 23 / picolibc 8 / busybox 2；`git diff --stat` 69 文件、1258 行含 index 哈希）。
**验收结果**：`check-patch-tree --source-state` qemu / chipyard(+testchipip) / picolibc / busybox 全 **rc=0**（各自私有树 `apply_series` rc=0）；`check-index-blobs` / `check-comment-refs` / `check-knowledge-refs` / `git diff --check` 全 **rc=0**。
**新发现/坑**：① 改 `.patch` 的 `+` 注释会改变新文件 blob，必须 `check_index_blobs.py --fix` 更新 `index` 新哈希；② 修改版补丁的 index 旧哈希不可由 hunk 重算，`check-index-blobs` 跳过；完整内容一致性须私有树；③ 无 book 上下文的 `§` 直接删除，不猜标题；④ `.cache` 在任务 worktree 建了指向主仓的软链（gitignore，不入改动集）供 `private_source.sh`。
**遗留问题**：3 处语义字符串保留（不可改注释）：`qemu/.../helper.c.patch:377`、`qemu/.../dadao-machine.c.patch:1240`、`chipyard/.../GewuFile.scala.patch:619`。shard B/C（gem5/llvm/musl）与 linux 批不在本批。

### 阶段 B shard B（gem5 + llvm-project，2026-12-03）

**测试结果**：运行期证据目录内 `run.sh` **25/25 PASS、rc=0**（含注入 `§5.4` ⇒ FAIL、`cp`+md5 还原 ⇒ PASS；主工作树拒绝 rc=2）；shard B 103 文件 / 909 处清零（gem5 54：53 `.patch` + `README.md`；llvm 49 `.patch`）。
**修改文件**：`components/gem5/**`、`components/llvm-project/**`（只改补丁 `+` 新增行与 README；未碰 changelog/tsv/其它组件）。
**验收结果**：私有树 `check-patch-tree --source-state` gem5 `HEAD=cd7395a09b50 count=1 clean=True`、llvm-project `HEAD=84025c812cdb`，均 **rc=0**；全量 `DADAO_SOURCE_ROOT=私有树` **12 set / 474 patches OK**；`make_patch` 幂等（gem5 `0 written, 109 unchanged`、llvm `0 written, 99 unchanged`）；`check-comment-refs`/`check-knowledge-refs`/`check-index-blobs`/`git diff --check` rc=0。
**新发现/坑**：① 只编辑补丁 added-lines（由 `git diff -U0` 解析），避免误改上游上下文；② 删除引用后要 `rstrip`、重算边界，避免双空格/吃掉 `*/` 前空格；③ `§10②`/`§5.2(一)` 这类要连标记一起吞掉；④ `Triple.h.patch` 仅 `index` 行被 `make_patch` 规范化重写，非语义改动。
**遗留问题**：558 行非注释残留——生成表 `decode_assertions.inc`(275)/`decode_table.inc`(263)（源自 out-of-scope 的 `decode-assertions.tsv`，改产物会被重生成回退）、字面量字符串 20 行（gem5 `fs_workload.cc` 9 / `wuming_cycles.cc` 2 / `b7_test.cc` 1 / `fs_machine.cc` 1；llvm `DADAO.cpp` 4 / `Relocations.cpp` / `DADAOAsmParser.cpp` / `DADAOISelLowering.cpp` 各 1）。

### 阶段 B shard C（musl + 零散，2026-12-03）

**测试结果**：运行期证据目录内 `run.sh` **21/21 PASS、rc=0**（含注入 `§9.9` ⇒ 命中、`cp` 还原回绿）；`components/musl/**` 20 文件 / 91 处清零（README + 19 `.patch`）；`components/ltp/**` 0 命中。
**修改文件**：`components/musl/README.md` + 19 个 `components/musl/patches/**/*.patch`。
**验收结果**：`private_source.sh musl m20-infra-022-c` → `apply_series` 26 applied / 0 skipped；复跑幂等；`check-patch-tree --source-state musl` `HEAD=0b7834fb92be count=1 clean=True` rc=0；另建干净树重放 26 补丁 tree hash `6b959824a98f…` 与私有树完全一致；`make_patch` 幂等（`0 written, 26 unchanged` 两次 md5 逐行相同）；`check-comment-refs`/`check-knowledge-refs`/`check-index-blobs`/`git diff --check` rc=0。**未重建 musl/sysroot**。
**新发现/坑**：① 3 处数字引用原已失效（`pthread_arch.h §1.2/§1.5`、`__set_thread_area.s §1.2`、`atomic_arch.h SimRISC-11 §4.2/4.1`），改指实际存在的小节标题（「RB 寄存器角色」「M1 可分配/不可分配集合」「LR-SC 指令」「屏障指令」）；② 新 worktree 无 `.cache` 软链，`private_source.sh` 前需建。
**遗留问题**：`components/{musl,ltp}/changelog.md` 9 处按范围保留（历史）。

### 阶段 B 复核修复（B1/B2，2026-12-03）

**测试结果**：B1 回退 gem5 `wuming_cycles.{cc,hh}.patch` **6 行 / +8 处**；两文件生成表残留合计 **8 行 / 10 处**（另 2 行/2 处为 master 既有生成数据，非 shard B 改动）。gem5 私有树 `gen_wuming_cycles.py --check --source …` **rc=0**；`check-patch-tree --source-state gem5` **rc=0**。
**修改文件**：上述 2 个 gem5 补丁（仅 6 行注释 + index 回退）；三 shard `run.sh` 与 docs `run-docs.sh` 的变更集口径（运行期证据目录，不入 git）；本任务书。
**验收结果**：shard A `run.sh` **26 PASS rc=0**；shard B **27 PASS rc=0**；shard C **19 PASS rc=0**（`--inject` 另跑 PASS）；docs `run-docs.sh` **35 PASS rc=0**；变更集口径 = `git diff --name-only $(git merge-base bdec09329 HEAD)..HEAD` ∪ `git status --porcelain`，文件数现场派生 69/101/20（shard B 在 B1 回退后为 101；103 为回退前旧值）。
**新发现/坑**：① 三 shard 的裸 `git status`/`git diff` 在提交后假红，已统一改为 BASE..HEAD ∪ 工作树；② B1 后 `wuming_cycles` 生成注释仍有 8 行/10 处 §，其中 6/8 为本次回退、2/2 为 master 生成表；生成器模板同步归 tools 批；③ 重跑 shard B 前需重建其私有 gem5/llvm 树，否则 `make_patch` 会用旧树覆盖回退。
**遗留问题**：`wuming_cycles` 生成注释 8 行/10 处待 tools 批同步生成器；docs `M13-FP` checker 判据待 tools 批；不提交 git。

### 阶段 B tools 批（2026-12-03）

**测试结果**：`git merge master` 完成；`docs/Process-07` 自动合并保留 046 表格 + 本任务标题引用；5 个组件补丁冲突逐 hunk 解（master 代码/2+N 语义 + 本任务注释清理），无冲突标记。tools 改 **189 文件 / 1870 行（insertions 996 + deletions 874，`git diff --numstat master...HEAD -- tools`）/ 1089 处**；`tools/` 残留 **347 处 / 57 文件**（字面量/生成模板/机器数据，见下），注释+docstring 命中 **0**。证据 `run-tools/run.sh` **20/20 PASS、rc=0**。
**修改文件**：`tools/**` 189 文件；`tools/infra/check_comment_refs.py`（token 正则 + Python 注释/docstring 扫描 + 自测）；`tools/spec/check_fp_ieee_audit.py`（4b 接受 `IEEE <条款号>`）；2 个 docs/DDLN 盲区行；本任务书。
**验收结果**：`make check-comment-refs` rc=0；`--check` rc=1 **无 tools/docs 桶**（仅 components/tests，TOTAL 4398）；`--self-test` rc=0；`check-knowledge-refs`/`check-index-blobs`/`check-dirs`/`check-tests-index` 514/`check-arch-self-test`/`git diff --check` 全 rc=0。M13-FP checker rc=1：4b PASS，红项 5 项均为既有表 A/B 漂移（2b/2c/3a/3b/3c）。
**新发现/坑**：① 新 token 正则须限定 1–3 位数字，否则在 `tests/tset/llvm-ts/refs/*.stdout` 长数字串上灾难性回溯；② `check-comment-refs` 对 `.py` 只扫注释+docstring，字符串/正则/机器数据不计；`[section N]` 结构标签跳过；③ 合并后 2 处 docs/DDLN `第 N 节` 盲区（DD-E002/DD-Y001）按标题清理；④ `check-index-blobs --fix` 重算合并冲突补丁的 new-file 哈希。
**残留清理**：另修 29 文件删除引用残迹（`spec/Kaiwu `、`(/)`、`（ 步骤`、`见）`、空括号/斜杠残留），并清 009t 尾随空格；`git diff --check` rc=0。

**遗留问题**：tools 字面量/生成模板/机器数据 347 处保留（逐条见下）；M13-FP 表 A/B 漂移为既有问题，不在本批修；`gen_wuming_cycles` 生成器 § 模板与 gem5 补丁仍留待生成器同步（B1 已披露）。

### tools 保留项（347 处 / 57 文件）

- `tools/gem5/gen_wuming_cycles.py`：54 处，生成器输出模板/源标签
- `tools/gem5/check_b7.py`：53 处，校验器期望/标签数据
- `tools/infra/check_contract_spec_facts.py`：41 处，校验器期望/标签数据
- `tools/gem5/gen_decode_table.py`：23 处，生成器输出模板/源标签
- `tools/infra/check_archive.py`：18 处，校验器期望/标签数据
- `tools/testcases/arch/min_rom_probe_m18qemu009.py`：17 处，探针期望/诊断字符串
- `tools/infra/check_spec_refs.py`：15 处，校验器期望/标签数据
- `tools/chipyard/excp/check_causeid.py`：12 处，校验器期望/标签数据
- `tools/spec/check_d7_consistency.py`：7 处，校验器期望/标签数据
- `tools/infra/check_contract_relocs.py`：6 处，校验器期望/标签数据
- `tools/gem5/refresh_matrix_notes.py`：6 处，生成器输出模板/源标签
- `tools/gem5/compare_chipyard.py`：6 处，生成器输出模板/源标签
- `tools/testcases/parity/three_platform_matrix.py`：5 处，生成器输出模板/源标签
- `tools/testcases/parity/acceptance_report.py`：5 处，生成器输出模板/源标签
- `tools/testcases/integ/cfx3/run_probe.py`：5 处，探针期望/诊断字符串
- `tools/testcases/inst/merge_fragments.py`：5 处，诊断/错误消息字符串
- `tools/testcases/arch/min_rom_probe_035t.py`：5 处，探针期望/诊断字符串
- `tools/testcases/arch/min_rom_probe_m18qemu008.py`：4 处，探针期望/诊断字符串
- `tools/testcases/arch/min_rom_probe_integ047t.py`：4 处，探针期望/诊断字符串
- `tools/chipyard/swym/check_swym.py`：4 处，校验器期望/标签数据
- `tools/testcases/arch/build_tiny_bootrom.py`：3 处，生成器输出模板/源标签
- `tools/qemu/k0_boot_probe.py`：3 处，探针期望/诊断字符串
- `tools/infra/check_interface_alignment.py`：3 处，校验器期望/标签数据
- `tools/testcases/validate_m5_vectors.py`：2 处，校验器期望/标签数据
- `tools/testcases/manage_tests.py`：2 处，诊断/错误消息字符串
- `tools/testcases/lib/gem5_se_engine.py`：2 处，诊断/错误消息字符串
- `tools/testcases/check_l3_report.py`：2 处，校验器期望/标签数据
- `tools/testcases/arch/min_rom_probe_integ050t.py`：2 处，探针期望/诊断字符串
- `tools/testcases/arch/min_rom_probe_044t.py`：2 处，探针期望/诊断字符串
- `tools/spec/gen_cfx_aliases.py`：2 处，生成器输出模板/源标签
- `tools/linux/suite/build_ltp.py`：2 处，生成器输出模板/源标签
- `tools/infra/writer_guard.py`：2 处，诊断/错误消息字符串
- `tools/testcases/validate_vectors.py`：1 处，校验器期望/标签数据
- `tools/testcases/test_anti_forgery_008t.py`：1 处，诊断/错误消息字符串
- `tools/testcases/run_artifacts.py`：1 处，探针期望/诊断字符串
- `tools/testcases/parity/fp_diff.py`：1 处，校验器期望/标签数据
- `tools/testcases/parity/engine_parity_report.py`：1 处，校验器期望/标签数据
- `tools/testcases/lib/run_qemu_test.py`：1 处，探针期望/诊断字符串
- `tools/testcases/integ/check_cfx_coverage.py`：1 处，校验器期望/标签数据
- `tools/testcases/integ/cfx3/gen_probe.py`：1 处，生成器输出模板/源标签
- `tools/testcases/check_tests_index.py`：1 处，校验器期望/标签数据
- `tools/testcases/check_night_report.py`：1 处，校验器期望/标签数据
- `tools/testcases/arch/min_rom_probe_integ049t.py`：1 处，探针期望/诊断字符串
- `tools/testcases/arch/min_rom_probe_integ046t.py`：1 处，探针期望/诊断字符串
- `tools/testcases/arch/min_rom_probe_013t.py`：1 处，探针期望/诊断字符串
- `tools/testcases/arch/min_rom_probe_012t.py`：1 处，探针期望/诊断字符串
- `tools/spec/cfx_allocation.py`：1 处，诊断/错误消息字符串
- `tools/qemu/semantics_gate.py`：1 处，校验器期望/标签数据
- `tools/qemu/check_syscall_abi.py`：1 处，校验器期望/标签数据
- `tools/llvm/gen_asm_list.py`：1 处，生成器输出模板/源标签
- `tools/linux/toolchain_matrix.json`：1 处，机器输入(JSON)
- `tools/infra/submodule_patches.py`：1 处，诊断/错误消息字符串
- `tools/infra/check_test_reports.py`：1 处，校验器期望/标签数据
- `tools/infra/check_contracts_pending.py`：1 处，校验器期望/标签数据
- `tools/infra/check_code_range.py`：1 处，校验器期望/标签数据
- `tools/chipyard/excp/check_prevcfx.py`：1 处，校验器期望/标签数据
- `tools/chipyard/dcache/gen_vastdcache_tables.py`：1 处，生成器输出模板/源标签

### 阶段 B components/linux 批（2026-12-03）

**测试结果**：`git merge master` 完成（011 已合入）。冲突实际落在 qemu README 与 2 个 qemu 补丁 index（非 linux）：README 取 master 的 m19-qemu-003 放核握手/MAILBOX 语义 + 本任务标题引用；index 冲突取 master 后由 `check-index-blobs --fix` 重算。`time.c.patch` 的 `arch_cpu_idle`/pending 轮询代码完整，`git diff master` 仅注释+index。linux 清 **80 文件 / 清除 522 处、保留 1 处**（`git diff --numstat master -- components/linux/patches components/linux/README.md` = 80 文件、746+746 行）；`components/linux/patches` + README 残留 **1 处**（`pgtable.h.patch` 的 `#error` 字符串字面量，逐条列下）。证据 `run.sh` **19/19 PASS、rc=0**（§/`6.1 节` 注入各自红、还原绿）。
**修改文件**：`components/linux/patches/**` 79 个补丁 + `components/linux/README.md`；合并冲突的 qemu README/2 补丁；本任务书。
**验收结果**：`make check-comment-refs` rc=0；`check-knowledge-refs`/`check-index-blobs`（362 OK/113 skip）/`check-dirs`/`git diff --check` rc=0；私有树 `apply_series` 107 applied、`check-patch-tree --source-state linux` rc=0（`HEAD=8798765c9c8f count=1 clean=True`）。
**新发现/坑**：① `#error` 诊断串里的 § 属语义字面量，保留；② 删除引用后会留下 `; .`、`(,)`、`- /`、空括号/双空格，已用 `clean_line` 二次清理；③ 每轮改 `+` 注释后必须 `check_index_blobs --fix`（linux 100 new-file 哈希）；④ 合并后 qemu README 也需按 master 代码语义重解，不能整文件选边。
**遗留问题**：`pgtable.h.patch` 1 处 `#error` 字符串保留；linux `changelog.md` 98 处历史按范围排除；不提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 脚本 docstring/自测 fixture 直接含 `§5.4`，会被门控自指命中 | ✅已修 | 改用 `SIGN="\u00a7"` 拼装，脚本内无字面 `§[0-9]` | `--all` 输出无 `check_comment_refs.py` |
| F2 目录分组把 `docs/<file>.md` 当成目录 | ✅已修 | `key` 仅在深度 >2 时取二级目录 | 复核输出 `docs 13 files/228 occ` |
| F3 扫描根存在但零文件时 vacuous PASS | ✅已修 | `scan()` 返回已读文件数，0 ⇒ rc=2 | `--self-test` 空树 rc=2 |
| F4 Makefile help 初稿用 `(section-sign-N)` 占位不直观 | ✅已修 | 改为 `§N`（`N` 非数字，不自指） | `make help` 实际输出 |
| F5 `.tsv` 数据列被生成链消费，阶段 B 直接改会破 | ⏸延后 | 阶段 A 不改数据；记入「遗留问题」 | 消费方 grep：`check_b6/check_b7/gen_decode_table` |

### 第 2 轮 engineer 自审（用户裁定：改为报告式）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F6 L1 硬门控使 `make check` 立即全红（1095 文件，非 171） | ✅已修 | 从 `_locked-check` 移除；默认报告 rc=0，`--check` 才 rc=1 | `make check-comment-refs` rc=0；`make -n check` 无该工具；`--check` rc=1 |
| F7 阶段 B 范围过宽（9.3k 替换） | ✅已修 | 任务书改为只清注释/文档正文，排除数据/补丁/历史，分批优先级 | 任务书阶段 B 第 5–8 条 |
| F8 不得登记 issue | ✅已修 | 删除完成区与约束中的 issue 计划 | 任务书「约束」末条 |
| F9 docs/Process-09 仍写「L1」 | ✅已修 | 改为报告式 + 阶段 B `--check` | `grep` 规则行 |

### 第 1 轮 reviewer 验收（2026-12-02，小改档）

**重跑记录（均本人在任务 worktree 仓库根执行）**
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ **EXIT=1，19 PASS / 1 FAIL**，末行 `EVIDENCE: FAIL`；唯一红项 `[FAIL] files (gate vs grep) expected=1125 actual=1095`。完成区「20/20 PASS、rc=0」**不可复现**。
2. 同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`，**rc=2**（仓库根判据有效，已实跑）。
3. `make check-comment-refs` ⇒ rc=0，`TOTAL files=1095 lines=8796 occurrences=11059`；`--check` ⇒ rc=1；`--self-test` ⇒ rc=0（注入 `§5.4` ⇒ rc=1、删除 ⇒ rc=0、空扫描面 ⇒ rc=2 逐条 PASS）。
4. `make -n check` 输出 0 处提及该工具；目标在 `.PHONY`，不在 `_locked-check` 前置、不在 `GATE_LOCKED_TARGETS`；`make help` 有该行。
5. 独立 grep 复核（`grep -rlIE`）：components 276/3693/4674、tests 598/3648/4563、tools 193/1167/1434、docs 28/288/388，与工具 `--all` HIT 派生**逐项相等**（合计 1095/8796/11059）；抽查组 `tests/arch` 报告 `files=92 occurrences=1088` == grep `92 / 1088`。
6. 独立注入（`cp` 备份 + md5，未用 git 还原）：把工具 `--check` 的 `return 1` 改 `return 0` ⇒ 重跑 `run.sh` **5 FAIL**（`fixture injected hit --check`、`baseline --check`、`self-test` 等）；还原后 md5 `5fbb2386802ff2f02db505f989057dcf` 相等，重跑回到与注入前**完全相同的 19/20**。另自建干净树：0 命中 rc=0 → 注入 `§5.4` rc=1 → 删除 rc=0；空扫描面 rc=2。
7. 快照对账：`git status --porcelain -uall` 4 项与完成区「修改文件」一致；注入前后工具 md5 一致。
8. 约束：`docs/Process-09` 规则恰 1 行；变更集仅 Makefile / Process-09 / 本任务书 / 新工具，未动 `components/**`、`tests/**`；阶段 B 已收窄为「仅注释/文档正文」并排除 `.tsv`/生成数据/changelog/历史 README/`.patch`。

**阻断**
- **B1 证据脚本红**：`run.sh` §3 两处 `grep -rlE`（第 54、68 行）未加 `-I`，把 30 个 gitignored `__pycache__/*.pyc`（二进制、含 `§` 字节、mtime 晚于原证据运行）计入 ⇒ 1125≠1095；行数/处数因 grep 对二进制静默而恰好相等，故只 files 项暴露。**改法**：两处改 `grep -rlIE`（或加 `--exclude-dir=__pycache__`），预期 `expected=1095 actual=1095`、20/20 PASS rc=0（`-I` 口径已实测合计 1095）。
- **B2 盘点分类缺失**：阶段 A 第 1 条要求「保留（规范/契约）/ 改标题 / 删引用」的**分类与数量**，完成区与证据目录均无（只有总数与分目录统计）。**改法**：完成区补三类各多少处，现场派生并注明口径。

**非阻断 finding**
- `EXEMPT_TOP`/`EXEMPT_PREFIXES` 为死代码（扫描面固定四棵，`rel.parts[0]` 永不命中），`--self-test` 中 spec/.tao/contracts 两条断言删掉豁免逻辑照样 PASS（无区分力）；真正生效的豁免只有 `archive` 段。建议自测只断言 `archive`，docstring 注明其余靠扫描面结构性排除。
- 报告按二级目录分组、完成区按一级根汇总，复核需自行归并（数字本身已核对一致）。

**判决：Needs Revision** —— B1、B2 修后重跑 `run.sh` 应 20/20 rc=0 即可复审；其余核项本轮全部通过。

### 第 2 轮 reviewer 验收（2026-12-02，小改档）

**重跑记录（均本人在任务 worktree 仓库根执行）**
1. 仓库根执行运行期证据目录内的 `run.sh` ⇒ **25/25 PASS、EXIT=0**（`files (gate vs grep) expected=1095 actual=1095`、`lines 8796`、`occurrences 11059` 全绿）；主工作树执行仍 `refusing to run in the main worktree`、rc=2。
2. `make check-comment-refs` rc=0；`--check` rc=1；`--self-test` rc=0；`make -n check`、`_locked-check` 前置、`GATE_LOCKED_TARGETS` 三处均 0 处提及该目标；`make help` 有该行。
3. 分类**现场派生**：`--classify` 实跑 retitle 812/4090/5060、delete-tag 6/42/63、keep-history 11/257/529、keep-generated 13/1334/1686、keep-patch 259/3073/3721、keep-normative 247/4010/6239；in-scope 五桶 4090+42+257+1334+3073=**8796**、5060+63+529+1686+3721=**11059** 与报告 TOTAL 相等；`run.sh` 内 grep 无 1095/8796/11059/812 等写死值。
4. 独立复算：桶文件**并集 == 1095**（与报告命中文件集合逐个相等），桶文件数之和 1101 ⇒ 跨类 6 个文件，完成区「文件可跨类」口径成立。
5. 抽查 grep（`-I`）：`tests/arch` 报告 92 files/1088 occ == grep 92/1088；`docs` 28/288/388；四根 276/3693/4674、598/3648/4563、193/1167/1434、28/288/388 与工具逐项相等。
6. 独立注入 ×3（`cp` 备份 + md5，未用 git 还原）：① `--check` 的 `return 1→0` ⇒ 4 FAIL；② `_bucket` 改返 `retitle-x` ⇒ `bucket lines/occurrences sum` 2 FAIL（8796→4706、11059→5999）；③ 只改 `scan()` 漏 `.patch` ⇒ 5 FAIL（含 `classify … cover report`）。三次还原后 md5 `7ea7e96c224eff0177f5f2552c698172` 相等，均回到 25/25 rc=0。
7. 约束：`EXEMPT_TOP`/`EXEMPT_PREFIXES`/`_is_exempt` 已删除、docstring 改为「扫描面结构性排除」；`docs/Process-09` 恰 1 行规则；`git status` 仅 4 项、无 `components/**`、`tests/**` 改动，与验收前快照逐项一致。

**非阻断 finding**
- `IN-SCOPE-TOTAL files=2194` 是「扫描文件数」，与报告 `files=1095`（命中文件）口径不同，易误读；建议改名或另打 `hit-files=`。
- `keep-generated` 以 `.tsv` 后缀兜底（`GENERATED_FILES` 项冗余），未来非生成 `.tsv` 会被一并划入保留；`keep-history` 只匹配 `changelog.md`，阶段 B 排除的「历史 README」未覆盖 ⇒ 阶段 B 动手前按实际文件复核口径。
- `keep-normative` 247/4010/6239 不在扫描面内、`run.sh` 未对其设断言，且不可与 in-scope 五桶相加。
- 桶 sum 断言只对「桶键漂移」敏感，对「归类错误」不敏感，归类正确性仍靠人工抽查。

**判决：Accepted** —— 阶段 A 各核项在本人重跑下全部通过，B1/B2 已修且修复处均经注入证明可达 FAIL。

### 第 3 轮 engineer 自审（复核 Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F10 `run.sh` 的 `grep -rlE` 把 `__pycache__/*.pyc` 计入（1125 vs 1095） | ✅已修 | 所有 grep 加 `-I` | `run.sh` 25/25，files expected=1095 actual=1095 |
| F11 缺三类盘点数量 | ✅已修 | 工具新增 `--classify`；完成区给出按命中行的三类+保留细项 | 分桶行/处数求和 == 8796/11059 |
| F12 `EXEMPT_TOP/EXEMPT_PREFIXES` 为死代码 | ✅已修 | 删除；扫描面固定四棵，仅保留 `archive/` 段豁免 | 脚本无该常量，`--self-test` 通过 |
| F13 `--self-test` 中 `spec/`、`.tao/contracts` 两条断言无区分力 | ✅已修 | 保留并注明“不在扫描面”；`docs/archive` 承担豁免可达性 | 注释 + baseline 3 hits（若豁免失效则为 4） |
| F14 `--classify` 首版与报告总数差 1 | ✅已修 | 脚本 docstring 的字面 `§5.2` 改为 `§N`（自指） | 分类覆盖断言 lines=8796/occ=11059 |

### 第 4 轮 engineer 自审（阶段 B docs 批）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F15 核心周期册是门控输入，直接改使 `check-wuming-cycles` 红 | ✅已修 | 反向补丁整体回退该册；28 行残留列「遗留」 | `make check-wuming-cycles` rc=0；`contracts/wuming-cycles.yaml` 无改动 |
| F16 4 份生成报告标「勿手改」 | ✅已修 | 不改；列为 machine docs 豁免 | 残留仅 5 文件/47 行；`run.sh` 断言 |
| F17 `Process-06/07` 把「§1–§5 MUST」误写成「各节 MUST」 | ✅已修 | 改为逐节标题列举（含 4a） | 人工复核标题 MUST 范围 |
| F18 `Process-09` 标题 `### §12/§15.1` 本身命中 | ✅已修 | 改为 `### 12.`/`### 15.1` | `check-tests-index` rc=0 |
| F19 FP audit 改 IEEE 列后 checker 4b 由 PASS 变 FAIL | ⏸延后 | 未改 checker（属 tools 批）；该 checker 本已 rc=1 且未入 make check | 完成区「新发现」③；`make check` 0 处提及 |
| F20 临时生成器误写 `contracts/wuming-cycles.yaml` sha | ✅已修 | 反向补丁还原 | `git status` 该文件无改动 |
| F21 docs 验收 0 与「不碰 tools/tests、生成物勿手改」冲突 | ✅已裁定 | 用户按「生成文档豁免」收口；不改生成器/契约 | 完成区「遗留」① |
| F22 `--check` 仍因 5 份生成/输入 docs 红 | ✅已修 | 工具加 `EXEMPT_DOC_MARKER` + `EXEMPT_DOCS`，docs 生成文件跳过计数；`--check` 无 docs 桶 | `--self-test` rc=0；`--check` rc=1 仅非 docs；TOTAL==非 docs grep |
| F23 `M13-FP` 的 checker 4b 仍按 `§` 解析 IEEE 列 | ⏸延后 | 不改 checker（属 tools 批）；已记「遗留」② | checker 未入 `make check`；完成区 ③ |
| F24 改 `.patch` 的 `+` 行使 new-file `index` 哈希陈旧 | ✅已修 | `check_index_blobs.py --fix` 重算 84 个新文件哈希 | `check-index-blobs` rc=0（362 OK / 112 skip） |
| F25 删除 `§` 后留下尾随空格 | ✅已修 | 仅对改动行 `rstrip`；重建 chipyard 私有树 | `git diff --check` rc=0；chipyard state rc=0 |
| F26 3 处 `§` 在字符串字面量（诊断文本） | ⏸保留 | 不改语义；逐条列「遗留」 | 残留 3 行，均含 `"`；`run.sh` 断言 |
| F27 无 book 上下文的 `§` 可能被错配标题 | ✅已修 | 无同书/续行上下文时直接删除，不猜标题 | 抽样 diff；无 `对应章节` 占位 |
| F28 B1 生成产物补丁 6 行生成注释被手改 | ✅已修 | 按 BASE 原文回退 6 行/+8 处 + index；生成器不改 | `gen_wuming_cycles --check --source` rc=0；gem5 state rc=0；两文件 md5 与 BASE 相等 |
| F29 B2 三 shard/docs 证据用裸 `git status`/`git diff` | ✅已修 | 变更集 = `git diff --name-only $(git merge-base bdec09329 HEAD)..HEAD` ∪ `git status --porcelain`；计数现场派生 | A 26 / B 27 / C 19 / docs 35 PASS，rc=0；C `--inject` PASS |
| F30 master 合入时 5 个组件补丁冲突 | ✅已修 | 逐 hunk 取 master 代码/2+N 语义 + 本任务注释清理；`@`/index 重算 | 无冲突标记；`check-index-blobs` rc=0；`make check-comment-refs` rc=0 |
| F31 新 token 正则在长 `.stdout` 上回溯超时 | ✅已修 | 数字限 1–3 位；`--check` 由 >3 min 降至数秒 | `--check` rc=1；无 tools/docs 桶 |
| F32 tools 字面量/模板/数据保留 | ⏸保留 | 346+1 处逐条列「tools 保留项」；不改变期望/生成物 | 注释/docstring 命中 0；`--check` 无 tools 桶 |
| F33 删除引用留下悬空 slash/空括号/尾随空格 | ✅已修 | 29 文件清理 `spec/Kaiwu `、`(/)`、`（ 步骤`、`见）`、斜杠残留；009t 去尾随空格 | `git diff --check` rc=0；`run.sh` 20/20 |
| F34 linux 批合并冲突在 qemu（非 linux） | ✅已修 | qemu README 取 master 握手/MAILBOX 语义 + 标题引用；2 补丁 index 取 master 后 `--fix` | `time.c.patch` diff 仅注释+index；`check-index-blobs` rc=0 |
| F35 删除 § 后留下 `; .`/`(,)`/斜杠/空括号 | ✅已修 | `clean_line` 二次清扫；`check-comment-refs`/私有树 state 绿 | 残留仅 1 处 `#error` 字面量；`run.sh` 19/19 |
| F36 7 行 C 代码被吞 `;`/`)`（复核 B1） | ✅已修 | 按 `ddb0efee0` 原文恢复 `*ptep = __pte(0);`×2、`pte_mkold(pte);`、k4 4 处 `);` | 私有树 `apply 107/0` + state rc=0；三文件 grep 断言通过 |
| F37 非注释代码差异漏检（复核 B2） | ✅已修 | 新增 `tools/infra/check_comment_code_equiv.py --component linux`：634 对改动行去注释后代码 token 比对，非注释差异 0（Kconfig help 豁免） | `run.sh` 19/19；脚本 rc=0；注入缺 `;` 可红 |

**判决**：23 份正文清零；5 份生成/输入文档按豁免处理；状态保持 `进行中`（components/tools 批待做）。

### 第 1 轮 reviewer 验收（阶段 B 第一批：docs + components 三 shard，2026-12-03，大改档）

**重跑记录（均本人在任务 worktree 仓库根执行；BASE = merge-base `bdec09329`，HEAD `a7bebdf6a`）**
1. 证据重跑：运行期证据目录内四份 `run.sh` —— docs ⇒ **32 PASS / 1 FAIL，rc=1**（唯一红 `check-wuming-cycles rc=2`，见非阻断①）；shard A ⇒ **24 PASS / 1 FAIL，rc=1**（`components changed files expected=69 actual=0`）；shard B ⇒ **24 PASS / 1 FAIL，rc=1**（`diff section deletions expected>0 actual=0`）；shard C ⇒ **19 PASS，rc=0**。主工作树执行 ⇒ `refusing to run in the main worktree`、**rc=2**（仓库根判据实跑）。完成区「25/25 PASS rc=0」在本人重跑下**不可复现**（差异见 B2）。
2. 只动注释：`git diff --check` rc=0；变更集 217 文件 = 192 组件 + 23 docs + 工具 + 任务书，无 `tests/`、`spec/`、`contracts/`、`linux`；组件补丁 diff **2075 对全部落在补丁 `+` 行**（hunk 上下文 0、补丁 `-` 行 0、`index` 行 174 对，披露内），2075 对逐行「首个差异点必在注释区」扫描 **0 命中**；docs 删除行 240 行**全部含 `§`**（非 `§` 删除 0），MUST/不得 语句抽样均改写保留。
3. 补丁可应用（七组件全亲跑）：`private_source.sh <c> m20-infra-022-review` 新建私有源树全 rc=0、**0 skipped**（qemu 70 / chipyard 35+testchipip 2 / picolibc 18 / busybox 3 / gem5 109 / llvm 99 / musl 26 applied），`check-patch-tree --source-state` 七组件+子模块全 **rc=0**（`count=1 clean=True`）；chipyard/picolibc/busybox 另经证据脚本 §3 复跑 PASS（采信，未另建第二棵树）。
4. 计数（现场 grep，`-I`）：docs **5 文件/47 行/56 处**（全部为已豁免生成/输入文档，与披露一致、未说成 0）；qemu 2 + chipyard 1 = 3 处诊断字符串（逐行含 `"`，与披露一致）；gem5 **551 行**（decode 表 275+263、字符串 13）+ llvm **7 行** = **558 行**与披露一致；picolibc/busybox/musl/ltp 非 changelog **0**；changelog 分支零改动（musl 13 处 = master 基线）。
5. docs 豁免：`EXEMPT_DOCS` 恰 5 个点名文件；marker 只取前 5 行——实测手写册 marker 在第 50/418/18 行（不中），仅 5 份快照首行带 marker ⇒ **不过宽**；`--check` rc=1 且输出 **0 个 docs 桶**（TOTAL 889/6350/7879 全为 components/tests/tools）；`--self-test` rc=0 双向（注入→1、删除→0、手写 doc 注入→4、空树→rc=2）。
6. 门控亲跑：`check-comment-refs` / `check-knowledge-refs` / `check-index-blobs`（362 OK/112 skip）/ `check-component-changelog`（44 项 PASS）/ `check-dirs`（PASS）/ `check-tests-index`（514 条 PASS）全 **rc=0**。
7. 独立反例：`cp` 备份 musl README（md5 `fb729b90…`）注入 `§9.9` ⇒ shard C `run.sh` **rc=1、6 项 FAIL**（scoped grep 等全红）；`cp` 还原 md5 相等 ⇒ 复跑 **rc=0**、`git status` 空；全程未用 git checkout/restore/stash。
8. 快照对账：验收前/后 `git status --porcelain -uall` 均 **0 行**，与完成区「修改文件」逐项一致；未提交 git。

**阻断**
- **B1 生成产物补丁被改，合并 replay 后 `check-wuming-cycles` 必红**：shard B 改了 `components/gem5/patches/src/arch/dadao/wuming_cycles.{cc,hh}.patch` 共 **6 行生成注释**（去 `§`），而生成器模板（分支未改，master 版同）仍发出含 `§` 原文，`gen_wuming_cycles.py --check` 为**整文件字节比对**。实证：从分支补丁提取产物内容指向临时源树跑 `--check` ⇒ `.hh/.cc` 双 `[FAIL] 不一致（需重跑生成器）`、rc=1；主工作树同门控 rc=0（master 自洽）。修法二选一、architect 定夺：① 回退这 6 行、按生成表残留披露（+6 行/+8 处）；② 同步改生成器模板（属 tools 批）。与本任务 F15 同类（docs 批已为该门控整体回退周期册）。
- **B2 证据脚本用裸 `git status`/`git diff` 作变更集断言**：shard A/B `run.sh` 提交后重跑各 **24/1、rc=1**（见核 1），完成区「25/25 PASS rc=0」不可复现；违反 AGENTS.md「变更集 = 未提交 ∪ `$BASE..HEAD`、禁裸 git status/diff」。改法：两脚本变更集改 `git diff --name-only <merge-base>..HEAD` ∪ `git status --porcelain`，预期复跑 25/25 rc=0；docs `run.sh` §6 同口径（现空集已 vacuous）。

**非阻断**
- ① docs `run.sh` 的 `check-wuming-cycles rc=2` 系**并发推进**非本批缺陷：fork→master 期间 master 改了周期模型册/生成器/补丁且共享 gem5 源树已 replay，本分支未动这三者（BASE..HEAD 为空），主工作树同门控 rc=0；合并 master 后复跑即可（有据观察 1 次，不计返工）。
- ② 任务书阶段 B 第 6 条「`.patch` 里源注释本任务不手改」与「阶段 B 盘点/批次建议（组件补丁入本任务）」自相矛盾，建议收尾统一口径。
- ③ `EXEMPT_DOC_MARKER` 理论可被「前 5 行引用该标记」的手写册套用，当前无实例（实测无），建议维持现状并在后续批次留意。

**判决：Needs Revision** —— B1、B2 修后复审；其余核项（只动注释、七组件补丁可应用、计数、豁免、六门控、注入、快照）本轮全部通过。

### 第 2 轮 reviewer 验收（B1/B2 修复复核，2026-12-03，小改档）

**重跑记录（均本人在任务 worktree 仓库根执行；BASE = `bdec09329`，HEAD = `5895406d1`）**
1. **B1**：`wuming_cycles.{cc,hh}.patch` md5 与 BASE **逐字节相等**（cc `cad121b1b504017efafe145869e260dd`、hh `99d333cc43c22be7215ae21cfe96d98c`）；`gen_wuming_cycles.py --check --source`（工程师私有 gem5 源树）三产物全 PASS、**rc=0**；`apply_series gem5` **rc=0**（already applied/matches）、`check-patch-tree --source-state gem5` **rc=0**；残留现场统计 cc 3 行/4 处 + hh 5 行/6 处 = **8 行/10 处**，与「回退 6 行/8 处 + 既有 2 行/2 处」披露一致。
2. **B2**：四脚本均 `BASE=$(git merge-base bdec09329 HEAD)`，变更集 = `git diff --name-only $BASE..HEAD` ∪ `git status`，grep 无写死 69/103/20。本人重跑：docs **35 PASS / rc=0**（docs 变更集现场派生 23）；shard A **26 PASS / rc=0**（`shard A count == diff` 双侧派生 **69**，residual 3 串、qemu/chipyard/picolibc/busybox apply+state 全 0）；shard B **27 PASS / rc=0**（`diff section deletions>0`=829、`patch+md lines` 564==grep、generated 8 行/10 处断言、注入→还原 md5 `08b8c284…` 相等）；shard C **19 PASS / rc=0**，`--inject` **19 PASS / rc=0**（musl 变更集派生 **20**）。docs 批的 `check-wuming-cycles` 本轮亦 rc=0（第 1 轮环境红已消）。
3. **不回归**：`check-comment-refs`/`check-knowledge-refs`/`check-index-blobs`（362 OK/112 skip）/`check-component-changelog`/`git diff --check` 全 **rc=0**；变更集 215 文件 = 190 组件 + 23 docs + 工具 + 任务书（B1 回退使 2 个 gem5 补丁退出变更集，无越界新增）。补丁可应用：gem5 本轮亲跑全 0；qemu/chipyard/picolibc/busybox/llvm-project/musl 复用第 1 轮亲跑全绿结论（本轮未改其补丁，仅 2 个 gem5 补丁回退并已亲验）。
4. 快照：验收前后 `git status --porcelain -uall` 均 **0 行**；未提交 git。

**非阻断 finding**
- 修复说明写「文件数现场派生 69/103/20」，shard B 现场派生实为 **101**（103 为 B1 回退前旧值；任何脚本未写死、未读取该数）⇒ 文档级数字笔误，architect 收尾改。
- shard B `run.sh` 定义了变更集变量但未使用（死变量，不影响断言口径）。

**判决：Accepted** —— B1/B2 修复项在本人重跑下全部通过，其余核项无回归；主会话可置「已验证」。

### 第 3 轮 reviewer 验收（阶段 B tools 批 + merge master，2026-12-03，大改档）

**重跑记录（均本人在任务 worktree 仓库根执行）**
1. 证据：仓库根执行运行期证据目录内的 `run.sh` ⇒ **20/20 PASS、EXIT=0**（conflict markers 0、tools 注释/docstring 命中 0、retained files=57 occurrences=347、`--check` rc=1 且 0 tools/docs 桶、M13-FP rc=1 且 4b PASS、五门控 rc=0、fixture `§`/`6.1 节` 各 rc=1、字符串字面量 rc=0）；主工作树执行 ⇒ `refusing to run in the main worktree`、**rc=2**（仓库根判据实跑）。
2. **merge 正确性**：`git diff master HEAD -- components docs` 增删 **2344/243 对完全配对**；删除行不含 `§` 的仅 `index` 行 175 + 3 行注释折行（musl atomic_arch），**0 行 master 代码/语义被回退**；`enterHmonMem(ip, addr)`（WumingCore 补丁 1995 行）在 HEAD，chipyard/gem5/qemu 的 `cg8 rc2`/`cg15 rc3` CFXREG 迁移在（`isHartReserved`/`isAsyncReserved` 0 命中）；5 个冲突补丁的 master 侧语义（swym `2+N`、4097、m19-chipyard-019 TSI 块）逐条在；`docs/Process-07` 046 表格 2 行 == master、022 标题引用 8 处在（36/36 对 §→标题改写），全仓冲突标记 0。
3. **只改注释（全查非抽样）**：tools 189 文件 —— 163 个 `.py` 剔 docstring 后 AST 逐个对比 master：**161 个完全相同**，仅 `check_comment_refs.py`（盲区正则+扫描器）、`check_fp_ieee_audit.py`（4b 判据）两处预期改动；26 个非 py（8 `.S`/6 `.lds`/2 `.sh`/2 `.cc`/2 `.h`/1 `.c`/5 `.md`）diff 逐行审，全为 `@@`/`//`/`/* */`/`#`/正文注释改写，无逻辑/正则/阈值变化；`git diff --summary` **0 mode change**（exec 位净效果与 master 一致）。
4. **盲区正则**：`TOKEN_RE` 含 `N 节`/`第 N 节`/`section N`/`ch.N`；`[section N]` 由 `(?<!\[)` + `STRUCTURAL_RE` 豁免（仓内 4 文件均为镜像布局标签，豁免合理）；`--self-test` rc=0 双向（注入 `§5.4` ⇒ FAIL、删除 ⇒ 0、`6.1 节`/`section 6`/`ch.6` 计数、字面量 0、空树 rc=2）；`--check` rc=1、**0 tools/docs 桶**、TOTAL 4398。
5. **M13-FP**：4b `期望 含 IEEE <条款号>（或 §<数字>）` **PASS**；整体 rc=1 的 5 红项（2b/2c/3a/3b/3c）与 **master 同 checker 实跑逐字相同**（本人临时 detached 树跑 master：rc=1、同 5 条、4b 亦 PASS）⇒ 既有表 A/B 漂移，非本批引入。
6. **保留项**：任务书 57 条/347 处与现场 `git grep` **逐文件逐计数全等**（0 缺 0 多 0 差异）；全部位于字符串字面量/元组期望/生成模板（tools `.py` 注释+docstring 命中 0）+ 1 个机器输入 JSON，无普通注释留作保留。
7. **门控（本人直接跑、取被检命令 rc）**：`check-comment-refs` 0、`--check` 1（预期）、`--self-test` 0、`check-knowledge-refs` 0、`check-index-blobs` 0（362 OK/113 skip）、`check-dirs` 0、`check-tests-index` 0（**514 条**）、`check-arch-self-test` 0、`git diff --check` 0。
8. **补丁可应用**：新建本任务私有源树（`private_source.sh` chipyard/gem5）⇒ apply **35+2 / 109 applied、0 skipped**；`check-patch-tree --source-state` chipyard(+testchipip)/gem5 全 **OK、rc=0**；全量 `check-patch-tree`（私有源根）**12 set / 475 patches OK、rc=0**。
9. **独立反例**（`cp`+md5，未用 git 还原）：tools shell 注释注入 `6.1 节` ⇒ 报告出现 `tools/infra files=1`；再注入 `§5.4` ⇒ occurrences=2；`cp` 还原 md5 `564ac050…` 相等 ⇒ tools 桶消失、`git status` 0 行。
10. 快照对账：验收前 `git status --porcelain -uall` **0 行**，本记录写入前仍 0 行；未提交 git。

**非阻断 finding**
- 完成区「189 文件 / **1262 行** / 1089 处」：189 ✓、1089 ✓（master tools 1436 处 → HEAD 347 处），但「1262 行」各口径均复现不出（numstat 1870=996+874、sum-max 1000、insertions 996、含 § 行 865）⇒ 数字来源不明，architect 收尾订正口径。
- 若干改写留语法残迹（`` `spec/Kaiwu ` `` 尾随空格、`spec/Kaiwu //`、`（ 步骤 0`、`(spec /)`），均为注释、无门控影响，后续批次收口。
- 证据脚本 §3 只断言 retained `>0`，未断言 347/57 与任务书逐条一致（本人已独立全量比对）。

**判决：Accepted** —— 6 项核验在本人重跑下全部通过：merge 无 master 语义回退、tools 仅注释、盲区正则与 M13-FP 判据达标、保留项逐条属实、六门控 + 证据 + 独立反例全绿；主会话可置「已验证」。

### 第 1 轮 reviewer 验收（components/linux 批 + 第二次 merge master，2026-12-03，组件档）

**重跑记录（均本人在任务 worktree 仓库根执行；master=`ddb0efee0`，HEAD=`07c3a05ef`；验收前/后 `git status --porcelain -uall` 各 0 行，未提交 git、未用 checkout/restore/stash）**
1. 证据：仓库根执行运行期证据目录内的 `run.sh` ⇒ **17 PASS / 0 FAIL、EXIT=0**；同脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2（仓库根判据实跑）。完成区「16/16」实测 17 项，见非阻断①。
2. 门控亲跑真 rc：`check-comment-refs` **0**（`--check` 1，基线即红）、`check-knowledge-refs` **0**、`check-index-blobs` **0**（362 OK/113 skip）、`check-dirs` **0**、`git diff --check` **0**。
3. 补丁可应用：新建任务私有源树后 `apply_series --component linux` ⇒ **`linux 107 applied, 0 skipped`、rc=0**；`check-patch-tree --source-state linux` ⇒ `count=1 clean=True`、**rc=0**。`check_index_blobs.py --fix` 连跑两次同为 `362 new-file patch(es) fixed; 113 modification skipped`、rc=0，两次后 `git status` 0 行、`diff -r` 与备份相等（幂等成立，措辞见②）。
4. 011 语义未回退：`time.c.patch` master↔HEAD **去注释后 956 行逐字节相等**，`arch_cpu_idle` 与 `dadao_timer_pending()` 轮询在（第 938/941 行），`git diff master` 该文件仅注释 + `index`；busybox 变更仅 `Kbuild.src.patch`/`const_hack.c.patch` 两处 `#`/`/* */` 注释，**ash 相关补丁 0 改动**。
5. merge 正确性：`git diff ddb0efee0..HEAD` = **486 文件**（`.tao`1/components270/docs25/tools190，全为本任务各批已披露范围）；**`tests/`、`fpga/`、`manifests/`、`.tao/knowledge`、`spec/`、`contracts/`、`.tao/adr`、`.dadao` 与 master diff 0 行**（027/047 的 tests、m19-qemu-003 的 `MAILBOX`/放核握手段、`docs/Process-07` 046 表格与 L2/L3 判据均在）；全量删除行 4209 条现场分类：3716 含数字引用、261 meta、**232 其余逐条审毕**（linux 注释改写 / 工具批改动 / README 空行 / 任务书状态行）⇒ **0 行 master 代码或语义被回退**；`git merge-tree` 自动合并仅 3 处冲突（qemu README + `dadao-machine.c.patch` + `cpu.h.patch`），master 侧内容全保留。
6. 只改注释（全量非抽样）：linux 80 文件、补丁行改动 **670 对全部为原地改写**（patch 增行=删行=670，无整行增删、无 hunk 头/上下文/`-` 行变化、`index` 重算 229 行）；两种独立算法（整文件重建+逐字符注释状态标注、`git diff` 逐行配对）交叉核验同得 **40 对非注释改动**：33 对为 Kconfig `help` 文本与 `#` 注释（缩进未变、无 config 语义），**7 对为 C 代码**（阻断 B1）。
7. 注入反例（`cp` 备份 + md5，未用 git 还原）：向 `time.c.patch` 的 `+` 注释注入 `§5.4` ⇒ 证据 `run.sh` **rc=1、3 项 FAIL**（`residual § lines 1→2`、`apply_series rc=1`、`check-index-blobs rc=2`）；`cp` 还原 md5 相等 ⇒ 复跑 **17 PASS、rc=0**，`git status` 0 行。`make check-comment-refs` 注入前后均 rc=0（报告式按设计不红）。
8. 残留：linux `§[0-9]` 由 master **523 处 → HEAD 1 处**，唯一残留 = `pgtable.h.patch` 的 `#error "… spec/DADAO-12 §2.2.2"` 字符串字面量（保留项一致）；等价式（`N 节`/`section N`/`ch.N`）**0**；`changelog.md` **0 改动**；无新增 issue。

**阻断**
- **B1 本批删掉了 7 处 C 代码的分号/右括号（改了代码语义，内核编译必失败）**：`pgtable.h.patch` 2 处 `*ptep = __pte(0);` → `*ptep = __pte(0)`（`pte_clear` 函数体内，下一行即 `}`）、`mmu.c.patch` 1 处 `*ptep = pte_mkold(pte);` → 缺 `;`（下一行 `return 1;`）、`k4_selftest.c.patch` 4 处 `*(unsigned long *)__va(child_pa));` / `…, K4_FAIL_CHILD);` → 缺 `;`（下一行起新语句）。**决定性证据**：新建私有源树 apply 后，`pte_clear` 体为 `{\n\t*ptep = __pte(0)\n}`，而 `__pte` 展开为 `((pte_t) { (x) })`（无分号）⇒ 语法错误；master 与 merge 第一父 `a92069f51` 三文件均带 `;`/`)`，**缺陷由本批引入**（与 `pgtable.h` 的 `#error` 保留项同文件，勿混淆）。**改法**：7 行按 master 原文恢复 `;`/`)` → `check_index_blobs --fix` → 证据 `run.sh` 应 17 PASS rc=0 + `apply_series`/`--source-state` 复绿（无需重建组件）。根因疑似清理脚本对被改写行吞掉尾随标点，请顺带复核同批 670 行的尾随标点（见⑤）。

**非阻断 finding**
① 完成区「证据 16/16 PASS」实测 **17 PASS / 0 FAIL / rc=0**（数字笔误，architect 收尾订正）。② 完成区「`--fix` 复跑 0 written」实测两次均打印 `362 … fixed`，幂等成立但措辞与工具输出不符。③ 完成区「清 523 处」= master 基线值，**实际清除 522 处、保留 1 处**。④ Kconfig `help` 文本 33 处改写严格说不是「注释行」（缩进未变、零语义影响），建议任务书「只改注释」口径补一句豁免。⑤ 尾随残迹：`defconfig.patch` `Toolchain-01 ;`、`pgtable.h.patch` `superpage ;`、`Kconfig.debug` `(contract-syscall).\`CLONE_THREAD\`` 与 `time.c.patch` `TIMER.\`cause_info\`` 缺空格。⑥ qemu README 的 `bit0`–`bit7MISS*`、`dadao_cause_check()`→`dadao_cause_check` 为 shard A 既有（非本批），随本次 merge 复核到，建议收尾顺手修。

**约束核验**：独立 worktree/分支 ✓；不提交 git ✓（HEAD 仍 `07c3a05ef`）；证据脚本 = 运行期证据目录内 `run.sh` ✓；不新增 issue ✓；`tests`/`spec`/契约/ADR 零改动 ✓；「不改代码语义」**被 B1 违反**。
**判决：Needs Revision** —— B1 修后复审（复审面：7 行恢复 + 证据 17 PASS rc=0 + 六门控 + 私有树 apply/state 复绿）；其余核项（linux 只改注释主体、011 语义未回退、merge 无 master 回退、补丁 107/0 可应用、注入反例可达 FAIL、六门控、快照对账）本轮**全部通过**。**本批不可合入**。

### 第 2 轮 reviewer 验收（linux 批 B1–B3 修复复核，2026-12-03，组件档，≤30 min）

**重跑记录（均本人在任务 worktree 仓库根执行；master=`ddb0efee0`，HEAD=`110c46039`；未提交 git、未用 checkout/restore/stash、未用 pkill）**
1. **B1**：三补丁对 master 的差异 = **代码行 0**（`pgtable.h.patch` 14 对 / `mmu.c.patch` 4 对 / `k4_selftest.c.patch` 7 对，全为注释改写 + `index`）；7 处 `;`/`)` 全在（`__pte(0);`×2、`pte_mkold(pte);`×1、k4 `);`×4，缺分号形态 0 命中）；抽 2 处亲验任务私有源树源码：`pte_clear` 体 `{ *ptep = __pte(0); }`、k4 `*(unsigned long *)__va(child_pa));` 后接 `k4_expect(...)`；三补丁按 `+` 行重建与该树目标文件**逐行 equal=YES**。
2. **B2 新工具**：`check_comment_code_equiv.py --component linux` ⇒ `changed_patch_files=79 changed_line_pairs=634 non_comment_diffs=0`、**rc=0**（口径现场对齐：总改动 663 对 = 计入 634 + Kconfig help 豁免 29）；**注入缺 `;` ⇒ `non_comment_diffs=1`、rc=1**（`code differs: '*ptep = pte_mkold(pte);' != '*ptep = pte_mkold(pte)'`）⇒ `cp`+md5 还原 ⇒ rc=0；**注入字符串字面量改 1 字节 ⇒ rc=1**（字符串未被当注释）；**注入 Kconfig help 正文 ⇒ rc=0**（按设计豁免）。只读性：仅 `git diff`/`git show` + `read_text`，无写调用、不碰共享树、未入 `Makefile`。
3. **B3**：`§` master **523 → HEAD 1**（完成区「清除 522、保留 1」与现场一致）；4 处点名残迹已清（`Toolchain-01 ;`、`superpage ;`→`superpage；`、`(contract-syscall)` 后补空格、`TIMER` 后补空格）；qemu README 的 `bit7\` MISS\*` 粘连与 `dadao_cause_check()` 已按 master 原文恢复（见「合入前必办」）。
4. **不回归**：复用任务私有源树 `apply_series linux` ⇒ `already applied (base+1, matches patches)` **rc=0**（树内分号 2/1/1 齐）、`--source-state` `count=1 clean=True` **rc=0**；仓库根执行运行期证据目录内的 `run.sh` ⇒ **19 PASS / 0 FAIL、EXIT=0**；`check-comment-refs`/`check-knowledge-refs`/`check-index-blobs`（362 OK/113 skip、无 `FIXED`）/`check-dirs`/`git diff --check` **全 rc=0**。
5. **抽 20 对改动行**（663 对等间隔取样）：20/20 均为注释改写（`§`→章节标题或删除），**无一处标点/缩进进入代码**；29 对 Kconfig 豁免逐条列验 **semantic=0**（全是 help 正文）。
6. 快照对账：验收前/后 `git status --porcelain -uall` 各 **1 行**，均为 `components/qemu/README.md`。

**合入前必办**：`components/qemu/README.md` 的⑥ 修复**只在工作树、未进 `110c46039`**（与派单「工作树干净」不符）；请 architect 显式 staging 提交该 1 文件，否则⑥ 残迹原样进 master。

**非阻断 finding**
① `help_exempt` 判据比 docstring 宽：实测注入 `+	bool "…" // x` ⇒ **rc=0**（`bool`/`default`/`depends on` 等 Kconfig 语义行同样被豁免）；本批 29 对豁免实测全为 help 正文、不影响交付，建议后续收窄到 `help` 块内。② 证据 §3b 的 `grep '^[-+][^-+]'` 看不到补丁 `-+`/`++` 行（该断言对补丁行改动不可达），现由 §3 新工具兜住。③ 新发现 3 处注释残迹：`trap.S.patch:543` 行首孤 `. `、`entry.h.patch:164` `here).\`cg4 rc0\`` 缺空格、`ucontext.h.patch:16` 行尾 ` /` 被删（均注释、零语义）。

**判决：Accepted** —— B1/B2/B3 与不回归项在本人重跑下全部通过，注入反例可达 FAIL、`cp`+md5 还原回绿，快照与派单仅差上述 1 个未提交 README。**可合入**（合入前先提交那 1 个未提交文件）；主会话可置「已验证」。
