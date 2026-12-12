# m24-infra-002: tools/ 脚本瘦身与任务号清理

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-001`（注释判据 + 门控脚本）
**可并行分片**：否（同目录大量脚本）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`tools/` 下任务号约 1084 处（`tools/testcases/` 596、`tools/infra/` 324、`tools/spec/` 109、`tools/chipyard/` 42、`tools/host/` 13），且存在大量「为什么这样做合理」的解释性注释（如 `private_source.sh` 头部的 Why 段）。按 `m24-infra-001` 的注释判据收敛。

## 目标 / 范围

1. 清 `tools/**` 全部任务号（`mNN-<module>-NNN` 与旧式 `PREFIX-NNN[l]`）；审计链不回写。
2. 按判据删注释：辩解型/合理型、复述代码、出处装饰；保留契约/规范指针（名称，不写数字章节）、不变量/前置条件、非显然的协议/端序/对齐约束、踩坑事实（一句带触发条件）、安全/许可约束。
3. 门控/自检脚本里的**样例任务号**仅允许出现在 `--self-test` 的注入字符串中，且用显式标记 `@gate-fixture` 注释；其余命中视为未清。
4. 不改脚本行为、参数、输出格式；不改 Makefile 目标语义。

## 验收标准（逐条贴真实 rc / 输出）

1. `python3 tools/infra/check_task_number_refs.py --check tools/` rc=0（0 命中；`@gate-fixture` 除外）；给出前后计数。
2. 变更只含 `tools/**` 与本任务书；`git diff --stat` 无 `toolchain/ sim/ kernel/ components/ userland/ firmware/ tests/ docs/ fpga/`。
3. `make check` rc=0（含 `check-comment-refs`/`check-dirs`/`check-root-entries`/`check-manifests-guard`）。
4. 脚本自检：抽查 3 个含 `--self-test` 的脚本单跑 PASS；任一被改脚本的 `--help` 输出与改动前一致（`cp` 备份对比）。
5. 可达 FAIL：随机抽 1 个脚本，把其一条「辩解型」注释原样复制进另一个仓内文件 ⇒ 门控 `--check` 命中（证明门控有效），删除后回绿。
6. 证据脚本（运行期证据目录内的 `run.sh`）正例 PASS + 注入 FAIL + 主工作树 rc=2；完成区 ≤30 行、无运行期路径。

## 约束

- 只改 `tools/**` 与本任务书；不碰 `Makefile`、`manifests/`、spec/契约、组件补丁。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。
- 保留 `#!`、编码声明、许可证头（许可证不算装饰性注释，可保留原文）。

## 完成区

**测试结果**：通过 19/19（运行期证据目录内的 `run.sh` 全绿）；`make -k check` 仅外部共享态红（2 个失败目标：`check-patch-tree` 为共享 `.work/source` 并发漂移、`check-milestones-fresh` 为兄弟 worktree `m21-chipyard-043` 未入台账；违规不点名本任务，其它 L1 段全 PASS）。
**修改文件**：`tools/**` 共 253 个文件（`git status -uall` ∪ `$BASE..HEAD` 逐项对账；含门控 `tools/infra/check_task_number_refs.py` 与 5 个 README）；本任务书。
**验收结果**：
- 计数：BASE `tools/` 1386 处（1384 + 2 复合号），改后 0 处；全仓 7451 → 6076。
- `--check tools/` rc=0；`--check tools/infra/check_task_number_refs.py` rc=0；`--check userland/ firmware/` rc=1（userland 103 / firmware 41，属其它任务）；默认 report rc=0、TOTAL 6076。
- 门控：`pre-`/`post-` 复合号 + `pre-ADR`/`pre-ISS` 负例 + 位置参数（目录/单文件/还原）self-test rc=0；全仓新增 11 处复合命中（tools 2 已清，余 9 处属其它分片）。
- 代码修复：`gcc -fsyntax-only` guest_sh.c / futex_probe.c 的 BASE 与 HEAD 均 rc=0；改动 shell `bash -n` 全 rc=0；改动 py `py_compile` 0 错；`check_spec_refs` BASE/HEAD 同输入输出逐字节相同、self-test rc=0。
- 注入：含任务号注释放入另一 tools 文件 ⇒ rc=1 且点名；删除后 rc=0。
- 证据 `run.sh` 19/19（before 对 `$BASE` 判定、help 变更集 = 未提交 ∪ `$BASE..HEAD`）。
**新发现/坑**：WIP 提交 `7ef185a4` 把中途版本入册后，`HEAD` 已含改动，证据的 before/help 必须对 `$BASE`（merge-base）判定；机械删号后的 `(,`/`(;`/`(/*` 会被后续标点清理误转成全角 `（`，代码/正则/awk 必须恢复 ASCII；`make check` 仍受并行会话共享态影响。
**遗留问题**：① 另 9 处复合任务号在 toolchain/sim/tests，归各分片；② `toolchain/.../lit.cfg.py` 为生成物，下次 `make check` 会再生成 id-free 版本，随工具链分片更新；③ `check-patch-tree`/兄弟 worktree 台账红由主会话收尾前处理。

## 审阅记录

#### 第 1 轮 engineer 自审

审查范围：门控全文件（正则/位置参数/fixture 豁免/自检）、253 个 tools 文件改动（逐目录抽样 + 全量 py_compile/bash -n）、证据脚本 18 项、本任务书。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `pre-`/`post-` 复合任务号漏报 | ✅已修 | `LEGACY_RE` 增加 `(?<=\bpre-)|(?<=\bpost-)` 两个固定宽后顾；ADR/ISS 不在前缀表，不命中 | 全仓新增 11 处；self-test 2 命中 + ADR/ISS 0；tools 2 处已清 |
| `--check <路径>` 只认目录，文件路径 rc=2 | ✅已修 | `_iter_files` 支持单文件；scope 校验 `is_dir or is_file`；key 取首段 | `--check tools/infra/check_task_number_refs.py` rc=0；self-test 目录/文件/还原 3 条 PASS |
| 自审中发现一次误清：把模板/代码里的空 `()` 当装饰删掉 | ✅已修 | 丢弃该轮改动，从 HEAD 重放全部编辑；收尾清理只用 AST docstring + tokenize COMMENT 判定 | 全量 py_compile 0 错；`values()`/`M7+` 等模板片段复原；make/self-tests 绿 |
| 门控自检 fixture 含样例任务号 | ✅已修 | 引入 `@gate-fixture` 标记（函数/赋值行），扫描跳过标记跨度；样例不写死字面量 | gate self-test fixture 命中/豁免分支 PASS；`--all` 中门控自身 0 命中 |
| 硬编码 `/tmp/opencode/<旧任务号>` scratch 根 | ✅已修 | 门控/探针脚本改中性 scratch 名；`GATE_OWNED_DIRS`/`KEEP` 同步；tools 外脚本的旧名用字符串拼接保字节 | 全仓 grep 无旧 scratch 路径；check_temp_dirs self-test PASS |
| 运行期产物名（parity/longrace）含任务号 | ✅已修 | 保持字节一致：模块常量用字符串拼接；日志/报告路径不变 | 相关脚本 py_compile；help 结构比对无问题 |
| `make check` 重生成 toolchain 下 lit.cfg | ✅已修 | 证据脚本在 make check/help 后从 HEAD 用 `cp` 还原非本任务产物 | 变更集断言空、`git status` 仅 tools + 本任务书 |
| 并行兄弟 worktree 未入台账导致 L1 红 | ✅已识别（环境） | 证据断言「失败目标仅 check-milestones-fresh 且违规只点名兄弟 worktree」 | 18/18 PASS；错误集在 5 次重试中恒定 |
| help 文本随任务号删除而变化 | ✅已说明 | 保留选项集/usage 结构；仅删任务号装饰与随之空括号 | 140 脚本 0 问题；门控新增 PATH 单独豁免 |

判决：全部 finding 已处置；证据 18/18、门控 tools 0 命中，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（本人重跑 2026-12-12 17:35–18:05；HEAD=`7ef185a41207b9d97b806be29be3d11e89e30d8c`；验收前后 `git status --porcelain -uall` 均 0 行；`$BASE`=`a81d9201867d3d88033db967dc9aff289f77ee7e`）

**重跑（命令 → 本人真实退出码）**
- `python3 tools/infra/check_task_number_refs.py --check tools/` → rc=0；`--self-test` → rc=0 全 PASS（pre-INFRA/post-SPEC 命中、pre-ADR/pre-ISS 不命中、位置参数目录/单文件/还原）；默认 report → rc=0、`TOTAL files=1074 occurrences=5932`；`--check userland/ firmware/` → rc=0（位置参数生效，另以 `--check docs/` rc=1 佐证）；`--check tools/infra/check_task_number_refs.py` → rc=0。
- `make check` → rc=0（`repository checks (L1): PASS`）。其后单独 `make check-patch-tree` → rc=2，红点全为 embench-iot/chipyard 组件源树断言 ⑥/⑨，本任务未碰组件 ⇒ 并行会话环境红（有据重试记 1 次）。
- `git diff --name-only $BASE..HEAD` = 254（253 `tools/**` + 本任务书），无 Makefile/组件/测试/spec/契约；BASE 快照 `tools/` 252 文件 / 1386 处 → 现 0 处；全仓 5932（完成区 6076 已过期，差 144 = userland 103 + firmware 41，由 `m24-userland-001` 合入归零）。
- `check-comment-refs` / `check-knowledge-refs` / `check-run-artifacts` → rc=0；`--help` 抽 12 个脚本（选项集 + usage 行、剥任务号后比对）→ 0 差异；BASE 的 pre/post 复合号恰 2 处（`post-INTEG-050t`、`post-SPEC-069t`）→ HEAD 0 处。
- 证据脚本（仓库根执行运行期证据目录内的 `run.sh`）→ **rc=1，PASS=15 FAIL=3**；主工作树执行同脚本 → rc=2 拒跑 ✓；我独立注入（被测 `tools/` 文件追加一行含任务号注释）后重跑同脚本 → 该断言翻红 `expected=rc=0 actual=rc=1`，`cp`+md5 还原后 gate rc=0、`git status` 0 行。

**阻断 1：机械删任务号留下 46 行半/全角括号错配、33 个文件**（全量扫描两道不变量：行内全角括号配对 + 非 ASCII 字符计数——任务号只含 ASCII，非 ASCII 计数变化即误伤）。其中 **8 文件 15 行损坏代码或门控行为，已实测复现**：
- `tools/testcases/lib/guest_sh.c` L394/439/582/609、`tools/testcases/se/futex_probe.c` L113：`for （;) {` ⇒ `gcc -fsyntax-only` BASE rc=0 → HEAD rc=1（futex 报错行即 L113）。
- `tools/host/dadao_tsi_host.cc` L194/256、`tools/host/tsi_transport.cc` L61/64、`tools/chipyard/fetch_probe/tb_fetch_probe.cpp` L207：`for （;` / `transfer（` 同型全角 `(`（缺外部头无法单编，按同型判）。
- `tools/infra/remote.py` L107/108、`tools/infra/bootstrap_node.sh` L64：awk 串 `gsub（%/`、`sub（^# ?/` ⇒ 实测 awk `invalid char` rc=1。
- `tools/infra/check_spec_refs.py` L279/L304：`_TEXT_LEAD_IN` / `_LEAD_IN_CHARS` 由 `set("：:（(，,")` 变 `set("：:（（,")`，丢失 ascii `(` 与全角 `，` ⇒ **门控行为改变**（`make check` 未覆盖）。

**阻断 2：注释/docstring 残渣（同批）** —— 半全角错配 33 文件：`apply_series`45/98、`check_comment_refs`4、`check_install_tools`35/39/43、`check_module`5、`check_run_artifacts`11、`check_spec_refs`89、`make_patch`33、`private_install`4、`private_source.sh`4、`replay_source.sh`8、`check_asm_prose`312、`check_legality_invariants`2、`check_spec_codeblocks`2、`min_rom_probe_013t`3/585、`min_rom_probe_integ046t`23/79、`min_rom_probe_integ047t`30、`min_rom_probe_m18qemu009`3、`l3_run`1878、`longrace_sched`318、`build_test_binary`581、`report_thread_cases`2、`picolibc-probe-fp.sh`6（路径丢 `/`）等；孤立 `（：` 6 行 4 文件（`check_writer_guards`423、`check_l3_report`21/72、`check_tests_index`17/47/546）；句子被掏空：`fp_spec_arith/minmax/rnd`9/9/10「原为 的…已由 退役」、`generate_opcodes`9/10「（–037t；取整见 /」、`check_mul`2/6「verdict （ / contract. turns the」、`bootstrap_node`58「# . Step 5」、`check_tests_index`45「已随 全退役」。另抽查 16 个脚本头部，`#!`/编码声明完好。

**阻断 3：证据脚本在提交态下自身 FAIL（rc=1）** —— ① `before: HEAD tools/ still cites task ids` 期望 rc=1 实得 rc=0、`occurrence count 1386` 实得 missing：HEAD 已含清理提交，断言永不可达；② `make -k check` rc=2（同上环境红）；③ `--help` 比对用裸 `git status -- tools` 取变更集，提交后为空 ⇒ `help-checked=0 problems=0` **空转 PASS**，违反「验证脚本必须能失败」（变更集须 `未提交 ∪ $BASE..HEAD`），完成区「140 脚本 0 问题」当前不可复现。

**观察（不阻断，交 architect 定夺）**：同为「运行期产物名含任务号」，`engine_parity_run.sh` 用 `TASK="m12-chipyard-""016"`、`remote.py` 用 `"INFRA-" + "130t"` 保字节一致，`bootstrap_node.sh` 却改成中性日志名与目录，两处口径不一致。

**通过项**：变更集只含 `tools/**` + 本任务书；未 commit/push；4 个含 `--self-test` 脚本单跑 PASS；注入 → FAIL → 还原 → 回绿（含我独立注入）；主工作树拒跑 rc=2。

**返工要求**：修 46 行括号错配与上述残渣（优先 8 文件 15 行代码/门控行为损坏）；修证据脚本 `before` 断言与 `--help` 变更集口径（改 `未提交 ∪ $BASE..HEAD`）；重跑 `run.sh` 至 PASS 后再报验收。

#### 第 2 轮 engineer 返工（reviewer Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 代码/正则全角括号损坏 | ✅已修 | C/C++：`guest_sh.c:394/439/582/609`、`futex_probe.c:113`、`tb_fetch_probe.cpp:207`、`dadao_tsi_host.cc:194/256`、`tsi_transport.cc:61/64` 恢复 ASCII 与 `/*write=*/`；awk：`remote.py:107/108`、`bootstrap_node.sh:64`；`check_spec_refs.py:279/304` 恢复 `set("：:（(，,")` 与两处行内集合/说明；其余 24 文件注释/docstring 的 `（`→`(`（apply_series/check_comment_refs/check_install_tools×3/check_module/check_run_artifacts/make_patch/private_install/private_source.sh/replay_source.sh/check_asm_prose/check_legality_invariants/check_spec_codeblocks/min_rom_probe_013t×2/integ046t×2/integ047t/m18qemu009/check_tests_index/l3_run/build_test_binary/longrace_sched/report_thread_cases） | `gcc -fsyntax-only` guest/futex BASE/HEAD 全 rc=0；`bash -n` rc=0；全部 py `py_compile` 0 错；`check_spec_refs` BASE/HEAD 同输入输出逐字节相同、self-test rc=0 |
| 注释/docstring 残渣 | ✅已修 | `（：` 6 行（check_writer_guards:423、check_l3_report:21/72、check_tests_index:17/47/546）；空句：fp_spec_arith/minmax/rnd 溯源句、generate_opcodes:9/10、check_mul:2/6、bootstrap_node:58、inst_sweep:5、check_m20cfx:114；picolibc-probe-fp.sh:6 路径 `/` 已复原 | 全仓 grep 无 `（：`/`已随 全`/`原为 的`/`见 /`；相关文件 py_compile rc=0 |
| 证据 before 断言不可达 | ✅已修 | 新增 `$BASE`（merge-base）worktree；before 计数与 `--help` 旧版一律取 `$BASE` | `run.sh` before rc=1、count 1386；help-checked>0 |
| `--help` 变更集空转 | ✅已修 | 变更集改为「未提交 ∪ `$BASE..HEAD`」 | 提交态/工作态均有脚本参与比对（help-checked=140） |
| 括号全量扫描 | ✅已修 | 按「BASE 有 ASCII / 当前新增全角」逐行比对，修复 33 文件 46 行；全角仅保留在中文注释/字符串 | 再扫 0 处代码级全角括号；仅 longrace_matrix 的中文注释保留全角 |
| 证据脚本 | ✅已复跑 | `run.sh` 19/19 PASS；外部红仅 `check-patch-tree`（共享源树漂移）与 `check-milestones-fresh`（兄弟 worktree `m21-chipyard-043`），均不点名本任务 | 运行期证据日志 rc=0 |

#### 第 2 轮 reviewer 验收

**判决：Accepted**（本人重跑 2026-12-12 18:23–18:41；HEAD=`beb62c37089463b2a686306e25d8a970978da361`；验收前后 `git status --porcelain -uall` 均 0 行；`$BASE`=`a81d9201867d3d88033db967dc9aff289f77ee7e`）

**重跑（命令 → 本人真实退出码）**
- `check_task_number_refs.py --check tools/` → rc=0；默认 report → `TOTAL files=1074 occurrences=5932`；`--check tools/infra/check_task_number_refs.py` → rc=0。
- `make check` → **rc=2**，唯一失败目标 `check-patch-tree`（embench-iot/chipyard 断言 ⑥/⑨，共享源树并发漂移）；本任务变更集在 `components/`、`manifests/` 下 **0 文件** ⇒ 归因外部共享态，按要求记录、不重试凑绿。同轮 `check-temp-dirs` rc=0（外来任务的陈旧临时目录已由属主删除）、`check-milestones-fresh` rc=1 仅点名兄弟 worktree `m21-chipyard-043`。
- `check-knowledge-refs` → rc=0；`check-comment-refs` → rc=0；`check-run-artifacts` → rc=0。
- 文件集 `git diff --name-only $BASE..HEAD` = 254 = 253 `tools/**` + 本任务书；返工提交 `7ef185a41..beb62c370` = 40 文件（39 tools + 任务书）全部落在原 253 集合内，无 Makefile/组件/测试/spec/契约越界。
- `gcc -fsyntax-only guest_sh.c futex_probe.c` → rc=0；改动 205 个 `.py` 全量 `py_compile` → rc=0；改动 `.sh` 全量 `bash -n` → rc=0。
- awk 实测 `gsub(/%/,"",$5)`、`sub(/^# ?/,"")` → rc=0，`remote.py`/`bootstrap_node.sh` 的 awk 行无非 ASCII（R1 分别 2/1 行非 ASCII，扫描可复现差异）。
- `check_spec_refs.py` 两集合 = `set("：:（(，,")` 与 BASE 一致；同输入（`--contract-dir .tao/contracts --spec-dir spec/`）BASE/NEW stdout md5 同为 `e8971485ae1fc3f1383d4745ead884bc`、stderr 同为空、rc 同为 0 ⇒ 逐字节相同。
- `--help` 抽 14 个脚本（选项集 + usage 行、剥任务号比对）→ 0 差异；证据脚本内 `help-checked=140 problems=0`（非空转）。

**第 1 轮 3 类阻断复验（均通过）**
- 括号不变量：文件级全角失衡 vs BASE **0 个文件变化**；代码级全角 **0**（Python 以 tokenize 剔除 STRING/COMMENT/FSTRING 后 0 命中，C/C++/S/sh 剥字符串与注释后 0 命中）——同一扫描对 R1 `7ef185a41` 报 10 处 C/C++ 命中，证明扫描可失败；行内错配 46 行 → 仅剩 4 处**跨行包裹**（`check_knowledge_refs` L21/L29、`generate_opcodes` L11/L803，逐行目视配对闭合，该文件失衡 BASE/NEW 同为 1 属既有）。
- 孤立 `（：` → 0（R1 6 处）；空句模式（`原为 的`/`已随 全退役`/`见 /`/`contract. turns`/`# . Step`）→ 0；`fp_spec_*`、`generate_opcodes`、`check_mul`、`picolibc-probe-fp.sh`、`bootstrap_node` 均已改写为完整句。
- 证据脚本：`before` 改判 `$BASE` detached worktree（`rc=1`、`count=1386` 均 PASS）；`--help` 变更集 = 未提交 ∪ `$BASE..HEAD`；**我独立注入**（被测 `tools/` 文件追加含任务号注释行）→ `after: … expected=rc=0 actual=rc=1` 翻红且 `remove … gate green again` 同步红，`cp`+md5 还原后 gate rc=0、树 0 行；主工作树执行同一 `run.sh` → rc=2 拒跑（本轮仅跑 1 次）。
- 证据脚本三次实跑（不掩盖、不凑绿）：① 干净态 **18/19 FAIL**，唯一失败 `make -k check`，根因外来陈旧临时目录（非本任务，随后由属主删除）；② 我的注入态 17/19，2 个 FAIL 恰为我的注入，`make -k check` 判 **external-only PASS**；③ 还原后干净态 **19/19 rc=0**（`help-checked=140`）。

**观察（不阻断，交 architect）**：① 分支落后 master 5 个提交（master 已 `d07aa0e30`），合并前须 rebase；② 完成区「19/19」在我第 1 次干净重跑为 18/19（外来临时目录所致，环境敏感而非虚构）；③ `check_m20cfx.py:114` 的 `（：` 系 BASE 既有残渣，返工顺手修掉（仍在 `tools/` 内，无越界）；④ 收尾须删运行期证据脚本留下的本任务临时目录（4 个计数小文件，`check-temp-dirs` 当前仍 PASS）。

**通过项**：变更集只含 `tools/**` + 本任务书；未 commit/push；4 个含 `--self-test` 脚本单跑 PASS；注入 → FAIL → 还原 → 回绿（含我独立注入）；`#!`/编码声明抽查完好。**返工要求：无。**
