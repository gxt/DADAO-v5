# m23-sdd-001: 建立 `sdd/` 并迁移 spec、契约、规范工具与 Process 文档

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-hdl-001`（目录归位先例）、`m23-sim-001`/`m23-toolchain-001`
**可并行分片**：否（规范路径被全仓引用）
**预估**：16–24 h
**档位**：大改/契约（复核 ≤60 min）
**状态**：已验证

## 背景

用户 2026-12-13 裁定：仓库根建立 **`sdd/`**（规范驱动开发层），按语义子目录（**不用 `-` 连接**）迁移：

| 现路径 | 新路径 |
| --- | --- |
| `spec/`（规范正文，自带 sha256 `.manifests.toml`） | `sdd/spec/` |
| `contracts/`（机器可读契约：`opcodes.yaml`、`machine.yaml`、`cfx-aliases.txt` 等） | `sdd/data/` |
| `.tao/contracts/`（`contract-*.md` 文本契约） | `sdd/contracts/` |
| `tools/spec/`（`check_asm_prose`、`gen_legality_list`、`check_scope` 等） | `sdd/tools/` |
| `docs/Process-01..09`（流程规范） | `sdd/process/` |

新增 `sdd/README.md`。**不改任何规范语义、契约字段、版本号**；`git mv` 纯迁移 + 路径/导入更新。

## 目标

1. 上述五个目录 `git mv` 到 `sdd/`；`docs/` 下其余文档不动。
2. **清单**：
   - 根 `.manifests.toml` 的 `[gate].dir_guard_roots` 中 `"spec"` → `"sdd/spec"`（按需新增 `sdd` 或其子树登记）；`sdd/spec/.manifests.toml` 随目录迁移（sha256 值不变，因内容不变）；
   - `.tao/.manifests.toml` 从 `subdirs` 删除 `contracts`。
3. **引用更新**（三种形态都要处理）：字面 `spec/`、`contracts/`、`.tao/contracts`、`tools/spec`、`docs/Process`；`from tools.spec import ...` 点模块形；`Path(...) / "spec" / ...` 分段拼接形。范围：`Makefile`、`tools/**`、`tests/**`、`kernel/**`、`sim/**`、`hdl/**`、`toolchain/**`、`userland/**`、`firmware/**`、`.opencode/**`、`AGENTS.md`、`docs/**`、`.tao/knowledge/**`。
4. **生成物**：`tools` 内生成器的默认输出/输入路径（如 `gen_legality_list.py` 的 `contracts/opcodes.yaml`/`legality_rules.yaml`、`gen_asm_list.py`、`gen_cfx_alias_table.py`）改到 `sdd/data`；生成物头行若含旧路径，按既有“生成器输出逐字节一致”规则处理（改生成器与生成物同批，或按既有豁免记录）。
5. **AGENTS.md / `.opencode/commands` / `docs/Process-06`（spec 保护规范）**：只把路径改成 `sdd/...`，不改规则语义。
6. 历史材料（`.tao/archive/**`、`.tao/tasks/**`、ADR 历史、`changelog.md`）不改写；作为豁免逐条列出。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量（不带 pathspec）显示五个目录为 rename；spec 文件 sha256 与 BASE 一致（`.manifests.toml` 校验通过）。
2. `check-manifests-guard` rc=0（含 `sdd/spec` 清单、无游离清单）；`check-root-entries` rc=0；`check-dirs` rc=0。
3. 规范/契约门控全 0：`check-asm-prose`、`check-asm-list-consistency`、`check-asm-list-drift`、`check-scope`、`check-spec-codeblocks`、`check-legality-drift`、`check-contract-spec-facts`、`check-fx-aliases`、`check-d7-consistency`、`check-fp-contract`、`check-fp-ieee-audit`、`check-index-blobs`、`check-comment-refs`、`check-knowledge-refs`、`check-task-number-refs`、`manifest-check`。
4. `make check`（L1）rc=0；若有他会话基线红（如 chipyard 在途），按 `diff` 逐行判 KNOWN-RED 并证明与本任务无关。
5. 活文件旧路径 0 命中：`spec/`、`contracts/`、`.tao/contracts`、`tools/spec`、`docs/Process`（排除 `.tao/archive/**`、`.tao/tasks/**`、ADR、changelog、`*.patch`、生成物 provenance——逐条列豁免、无通配）。
6. 注入：把某门控的 `contracts/opcodes.yaml` 指回旧路径 ⇒ 红；把 `spec/` 引用改回旧路径 ⇒ `check-asm-prose`/`check-scope` 红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `sdd/**` + 本任务书；不改规范/契约语义与版本号；不改 `manifests/components.lock.toml` 的组件版本。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-001/`。
- 主工作树可能有他会话在途修改（如 `m24-chipyard-001` 改 `hdl/chipyard` 补丁）：不要动；本任务改动与其文件集不相交，合并前 rebase。

## 完成区

**测试结果**：`make -k check` 除 `check-temp-dirs`(3 项)/`check-private-dirs`(1 项) 外全 PASS；这 4 项红全是**他会话 / 历史任务**的运行期临时目录（mtime 08:57–09:22，早于本任务派单），基线树复跑同集同红；`check-run-artifacts` 在对方日志清理后转 PASS。
**修改文件**：五目录 87 个文件 rename（`spec/`→`sdd/spec/`、`contracts/`→`sdd/data/`、`.tao/contracts/`→`sdd/contracts/`、`tools/spec/`→`sdd/tools/`、`docs/Process-0*`→`sdd/process/`）+ 658 个活文件引用更新（Makefile、tools/tests/kernel/sim/hdl/toolchain/userland/firmware/idl/docs/.opencode、AGENTS.md、`.tao/knowledge/**`）；新增 `sdd/README.md`；根清单 `dir_guard_roots` 的 `spec`→`sdd/spec`，`.tao/.manifests.toml` 删 `contracts`；4 个生成器与 4 个生成物同批重生成。
**验收结果**：`git diff -M30% --summary` rename 87、无 create/delete 残留；spec 24 册 100% rename 且逐文件 blob 与 BASE 相同（`hash-object` 对比 0 差异）；`check-manifests-guard`/`check-root-entries`/`check-dirs`/`manifest-check` rc=0；规范门控 asm-prose/asm-list-consistency/asm-list-drift/scope/spec-codeblocks/legality-drift/contract-spec-facts/cfx-aliases/d7/fp-contract/index-blobs/comment-refs/knowledge-refs/task-number-refs 逐项 rc=0（日志在运行期证据目录）；注入 2 组（data 路径回退 `contracts/opcodes.yaml`、spec 路径回退 `spec`）均红→`cp`+md5 还原→绿；旧路径命中 39 行 == 39 条逐行豁免（无通配，0 额外 / 0 过期），清单见运行期证据目录内的 `run.sh`。
**新发现/坑**：①`git diff --summary` 判 rename 须 `-M30%`（Process-02/06 相似度 34%/45%，默认阈值退化成 delete+create）；②带 pathspec 的 summary 会关闭跨路径 rename 识别，核 spec 须同时给 `-- spec sdd/spec`；③`grep -q` 在 `pipefail` 下对 `git diff` 触发 SIGPIPE 假红，先落文件再 grep；④sha256 锁定文件（`sdd/spec/**`、`idl/SimRISC-04.idl`）里的旧路径不能改，只能逐行豁免；⑤工具链诊断原文含旧路径（LLVM 补丁文本），报告须按矩阵重生成、不得手改；⑥`wuming-cycles.yaml` 的 `source_doc_sha256` 随源文档路径改动而变，须重跑生成器（`--source` 指向临时目录，不写共享源树），而 gem5 补丁内嵌 `.cc/.hh` 的 provenance 文本须与补丁逐字节一致、本次不重导出；⑦`check_fp_ieee_audit`、`check_sync_nonmaskable --self-test`、`check_contract_spec_facts --self-test` 末项在 BASE 即红（已用基线树复跑确认）。
**遗留问题**：①两个目录陈旧门控因他会话目录红，未清理（收尾只清自己的进程组 / 目录）；②`idl/SimRISC-04.idl`、`sdd/spec/**` 文内旧路径与 gem5 补丁内嵌 provenance 属锁定/补丁内容，彻底更新需用户授权重锁或同批重导出组件补丁（建议另立任务）。
**更正（返工轮，以本行为准）**：`check-temp-dirs` 实测 **4 项**（上方「3 项」为笔误）；活文件引用文件数 **658**、旧路径豁免 **39/39**（上方「657」与自审 F11「37/37」为笔误）；既有段落不改写。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行复查 87 个 rename 与 657 个引用改动文件；发现并处置如下。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `.tao" / "contracts"` 分段形被二次替换成 `"sdd" / "sdd" / "data"`（25 文件 37 处） | ✅已修 | 逐文件回改为 `"sdd" / "contracts"`（`Path(".tao")` 同步） | `git grep '"sdd" / "sdd"'` 0 命中；kernel/tests 相关门控 rc=0 |
| F2 模块名 `spec` 被误改（`check_archive.MODULES`、`check_milestones_fresh` 自检、`.tao/tasks/spec` 引用） | ✅已修 | 还原为模块名；`SCAN_ROOTS` 只加 `sdd/tools` 保持扫描面 | 两脚本 `--self-test` rc=0 |
| F3 根清单 `[reference].key_files` 的 UDB 路径被改（`spec/std/isa`、`spec/schemas`） | ✅已修 | 还原参考仓库路径 | `check-manifests-guard` rc=0 |
| F4 `.tao/README.md` 仍列 `contracts/` 子目录；`sdd/data/README.md`、`sdd/contracts/README.md` 相对链接深度错 | ✅已修 | 删 `.tao` 子目录项；改 `../contracts/`、`../data/` | 目录/引用门控 rc=0 |
| F5 `sdd/tools/check_scope.py` 的 `SCAN_DIRS` 被逗号规则拼坏（`"sdd","data","sdd","spec"`） | ✅已修 | 改为 `("tools","sdd/data","sdd/spec","sdd/tools",…)` | `make check-scope` rc=0 |
| F6 生成物头行仍含旧路径（opcodes.yaml / cfx-aliases.txt / contract-cfx-aliases.md / contract-asm-list.md） | ✅已修 | 4 个生成器与生成物同批重生成 | `check-opcodes-repro`/`check-cfx-alias-table`/`check-cfx-aliases`/`check-asm-list-drift` 均 byte-identical |
| F7 `check_spec_cite_targets.py` 自检 `case_dir.mkdir()` 缺父目录（两层路径） | ✅已修 | `mkdir(parents=True)` | `--self-test` rc=0 |
| F8 `idl/SimRISC-04.idl` 注释被改导致 idl 清单 sha256 不符 | ✅已修 | 还原该文件（锁定语义源） | `make check-manifests-guard` rc=0；列入逐行豁免 |
| F9 `contract-asm.md` 引用被改成 `§附：与上游 sdd/spec/ 的关系`，与锁定 spec 标题不再匹配 | ✅已修 | 还原为标题原文 | `make check-spec-refs` rc=0 |
| F10 `check-linux-toolchain` 报告与矩阵不同源（矩阵里的规避法路径已更新） | ✅已修 | 按矩阵 `--report` 重生成报告（生成时间/指纹为易变行） | `make check-linux-toolchain` rc=0；诊断原文行保留旧路径并豁免 |
| F11 旧路径扫描漏新文件（`git ls-files` 不含未跟踪） | ✅已修 | 证据脚本改用 `--cached --others --exclude-standard` | 旧路径命中集 == 逐行豁免集（37/37） |
| F12 证据脚本 `grep -q` 在 `pipefail` 下 SIGPIPE 假红 | ✅已修 | summary 先落文件再 grep | 证据脚本 rc=0 |

| F13 曾用 `git checkout --` 撤销自己刚犯的两处误改（锁定 IDL、工具链报告），违反 `cp` 还原纪律 | ✅已修 | IDL 恢复为 BASE 原文（`git diff` 空）；报告按 F10 由矩阵重生成；此后所有注入/还原一律 `cp`+md5 | `make check-manifests-guard`/`check-linux-toolchain` rc=0 |

判决：全部 finding 已修，无未修项；状态置「待验收」。

#### 第 1 轮 engineer 返工（reviewer 判决 Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| R1 `run.sh` 用 `git diff HEAD` 当变更集锚点：WIP 提交后 HEAD 已含迁移 ⇒ rename=0、7 项 FAIL | ✅已修 | 锚点改为 `git diff "$BASE"`；`BASE=merge-base HEAD master` 并加派单 commit 祖先守卫（`M23_SDD_BASE` 可覆盖），启动即打印 BASE 与题名 | 绿跑 rc=0；`git diff HEAD` rename=0 vs `git diff BASE` rename=87（根因对照）；`M23_SDD_BASE=<派单父提交>` ⇒ 守卫 rc=2 |
| R2 create/delete 断言写成合计==0，未按「delete=0 且 create 恰为 `sdd/README.md`」现场派生 | ✅已修 | 用 `awk` 分别派生 delete 条数与 create 路径集合，名称精确比对 | 绿跑输出 `delete 条目=0` / `create 集合恰为 {sdd/README.md}` |
| R3 完成区 `check-temp-dirs(3 项)`、`657`、自审 F11 `37/37` 与实测不符 | ✅已修 | 只在完成区追加一行「更正」，不改写既有段落 | 更正行：4 项 / 658 / 39/39 |
| R4 返工只动证据脚本与任务书数字，机器实现零改动 | ✅ | 改动仅 `run.sh`（4 处）与本任务书 | `git status -uall` 仅任务书 1 项；`git diff <WIP>` 不含实现文件 |

#### 第 1 轮 reviewer 验收

**判决：Needs Revision**（唯一阻断 = 证据脚本；其余全部核过）。以下均为 reviewer 亲自在仓库根、相对路径重跑的真实输出与退出码。

**重跑记录**
1. `git diff -M30% --summary 69c871c5e` = 87 rename + 1 create（`sdd/README.md`）+ 0 delete；`--name-status` = 746 行（658 M + 87 R + 1 A）；`git status --porcelain -uall` = 0 行。
2. spec 24 册逐份 `git rev-parse 69c871c5e:<f>` vs `git rev-parse HEAD:sdd/<f>` ⇒ **0 mismatch**；`sdd/spec/.manifests.toml` 与 BASE 内容逐字节相同；五目录 24/11/15/28/9 = 87 全对上。
3. 抽样 11 份 M（Makefile、AGENTS.md、`.opencode`×4、`sdd/tools/check_scope.py`、`sdd/tools/gen_legality_list.py`、`kernel/.manifests.toml`、`sim/gem5/decode-assertions.tsv`、`hdl/README.md`、`tests/inst/00-isa-design/atomic_rmw.S`）逐行只改路径/导入/措辞；代码文件断言行 **删 59 / 增 59** 且全为路径改写，无弱化断言。
4. 生成物仅 provenance/路径：opcodes 1 行、legality 3 行、wuming-cycles 2 行（`source_doc_sha256` = 现行 `docs/core-wuming-cycle-model.md` 实测 `c518cdf8…`）、machine 4 行、cfx-aliases.md 4 行、asm-list 3 行；263/156/65/0/1/7/34 计数不变。
5. 清单：根 `dir_guard_roots` `spec`→`sdd/spec`、`.tao/.manifests.toml` 删 `contracts`、`sdd/spec/.manifests.toml` 随迁；`check-manifests-guard` rc=0（清单 10/受检 10/文件 87/sha256 36 PASS）、`--self-test` rc=0（34/34）。
6. 门控重跑 rc=0：check-root-entries、check-dirs、manifest-check、check-asm-prose、check-asm-list（12 spec OK）、check-asm-list-drift（byte-identical）、check-scope、check-spec-codeblocks（511 行）、check-legality-drift（12 章）、check-contract-spec-facts、check-cfx-aliases、check-index-blobs（399+145）、check-comment-refs(REPORT)、check-knowledge-refs(PASS)、check_task_number_refs(REPORT，61 命中文件 ∩ 746 变更集 = 空)、check-patch-tree（13 补丁集 544 OK）。
7. `make -k check` rc=2，**仅** check-temp-dirs(4)/check-private-dirs(1) 红，其余全 PASS。
8. 独立注入（reviewer 自做、`cp`+md5 还原）：`check_scope.py` 默认回 `contracts/` ⇒ 直跑 rc=1、`make check-scope` rc=2，还原 md5 `3165e394…` ⇒ rc=0；`check_spec_cite_targets.py` SPEC 回 `spec/` ⇒ rc=1（383 dangling）、`make` rc=2，还原 md5 `cc6fd331…` ⇒ rc=0；还原后 `git status -uall` 0 行。
9. 证据脚本仓库根判据：在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree` **rc=2** ✓。

**阻断项（唯一）**：运行期证据目录内的 `run.sh` **重跑 rc=1、7 项 FAIL**（第 1 段）：`[FAIL] rename 条数=0（expected 87）`、5 个 rename 目标缺失、`[FAIL] spec 100% rename=0（expected 24）`。根因：L27/L35 用 `git diff HEAD` 锚定（WIP 提交后工作树==HEAD ⇒ 空 diff），未按「变更集 = 未提交 ∪ `$BASE..HEAD`」；另 L30-31 断言 `create|delete == 0` 与本任务必建的 `sdd/README.md` 相抵（当时靠该文件未跟踪才侥幸绿）。**改法**：L27/L35 的 `HEAD` 改 `$BASE`；L30-31 改为现场派生 `delete==0` 且 create 集合恰为 `sdd/README.md`。**预期结果**：`git diff -M30% --summary "$BASE"` ⇒ rename 87 / create 1 / delete 0，`-- spec sdd/spec` ⇒ 24/24 (100%)，全脚本 rc=0。第 2–6 段（门控、基线红、39==39 豁免、2 组注入红绿）重跑全 PASS，无需改。

**约束核验**：未 commit/push（HEAD 仍 `a17f6ae06`/`50b4c158f` WIP）✓；未改规范语义/版本号/`manifests/components.lock.toml` ✓；0 个 D 文件、无越界文件 ✓；完成区 5 行 ≤30 且无运行期路径 ✓。
**3 项基线红**：reviewer 自建 `69c871c5e` 分离树复跑，失败集 `diff` **逐行 IDENTICAL**（5 条 / 4 BAD / 18-of-19）。**他会话红**：check-temp-dirs 4 项 = m22-chipyard-008-review、m24-llvm-001-review、m21-chipyard-046-review、m23-sim-002；check-private-dirs 1 项 = m21-canonical-046，均非本任务。
**F13 `git checkout --` 核验**：`idl/SimRISC-04.idl` blob `199a5b5ea…` 与 BASE 相同、工作树 md5 同 blob；`docs/TestReports/M14-K0-toolchain-gaps.md` 重跑 `--report` 与现文件**仅差生成时间一行**（还原 md5 `69404609…`）⇒ 确为重生成非手改；旧路径扫描 `extra=0` ⇒ 无因 checkout 丢失的改动，746 变更集完整。
**39 条豁免**：命中集与豁免集**完全相同、无通配** —— sha256 锁定 21、UDB 上游路径 4、补丁/生成器 provenance 2、相对链接 2、锁定节标题 3、自检 fixture 2、任务模块目录名 2、诊断原文 1、历史快照树路径 2；`*.patch`/changelog/`.tao/{archive,tasks,adr}` 系任务书明列的类别排除。
**非阻断 finding（architect 收尾处置）**：①完成区写 `check-temp-dirs(3 项)` 而同句与实测均为 4 项；②自审表 F11 记 `37/37`、正文记 `657` 个引用文件，终值为 39/39、658；③`run.sh` 第 4 段只覆盖 3 项基线红中的 1 项，另 2 项的基线同一性证据只在临时目录（收尾即删），建议补进脚本或落非易失位置；④任务书「约束」段（architect 撰写、BASE 即有）含临时目录绝对路径，与「任务书不写运行期路径」相抵；⑤`.opencode/agents/reviewer.md` 「契约/spec/测试」→「契约/规范/测试」属措辞，规则语义未变。
**快照对账**：验收前 `git status --porcelain -uall` = 0 行；写入本记录后 = 1 行（仅本任务书自身，已在 746 变更集内）⇒ 变更集仍 746 个文件、与完成区「修改文件」声明逐项一致；`git worktree list` 无 reviewer 残留分离树；HEAD 未变（`50b4c158f`），两个 WIP 提交 `git cat-file -t` 均为 commit；reviewer 临时目录已删。

#### 第 2 轮 reviewer 验收

**判决：Accepted**（返工项全部核过；`make -k check` 两条新红已取证为「分支落后 master」的环境红、非本任务缺陷，按 AGENTS §7 合并前 rebase 即消）。以下均为 reviewer 亲自重跑的真实输出与退出码。

**1. 静态核 `run.sh`（返工 4 处）**：`grep 'git diff HEAD|git status|HEAD~|"HEAD"'` ⇒ **0 命中**；变更集锚点仅 L32/L42 `git diff "$BASE" -M30% --summary`（L175 `git diff --name-only -- <file>` 只判注入生效，非变更集）；L11-16 守卫 `DISPATCH=69c871c5e…` + `git merge-base --is-ancestor` 否则 **exit 2**、L16 打印 BASE 与题名；L35-38 create/delete 用 `awk` **现场派生**（delete 条数、create 路径集合）后精确比对，非合计写死。

**2. 亲自绿跑**（运行期证据目录内的 `run.sh`）⇒ **rc=0、47 PASS / 0 FAIL**；首行 `BASE=69c871c5e…（M23：立并派 m23-sdd-001…）`；关键行 `[PASS] rename 条数=87` / `delete 条目=0` / `create 集合恰为 {sdd/README.md}` / `spec 24 册全部 100% rename` / `spec files=24 diff=0` / `hits=39 allow=39 extra=0 stale=0`。我另跑 `git diff "$(git merge-base HEAD master)" -M30% --summary` 现场统计 = **rename 87 / create 1（`sdd/README.md`）/ delete 0**，与脚本同源同值。

**3. 守卫负例（亲自）**：`M23_SDD_BASE=$(git rev-parse 69c871c5e^)` = `fcbf410a2…` ⇒ **rc=2**，stderr `run.sh: BASE=fcbf410a2… 不含派单提交 69c871c5e…（分叉点异常，拒绝出证据）`，其后 0 条检查被执行。附加负例 `M23_SDD_BASE=$(git rev-parse master)`（含派单提交、守卫放行）⇒ **rc=1** `[FAIL] delete 条目=2` ⇒ 守卫放行时也**不静默绿**。

**4. 亲自注入 A/B（`cp`+md5、独立 phase 目录）**：A `sdd/tools/check_scope.py` 默认 `sdd/data`→`contracts` ⇒ 直跑 **rc=1**（`opcodes.yaml 未找到: …/contracts/opcodes.yaml`）、`make check-scope` **rc=2**，还原 md5 `3165e394…` ⇒ **rc=0**；B `sdd/tools/check_spec_cite_targets.py` `SPEC`→`spec/` ⇒ 直跑 **rc=1**（`FAIL (383 dangling cite(s))`）、`make check-spec-cite-targets` **rc=2**，还原 md5 `cc6fd331…` ⇒ **rc=0**。还原后 `md5sum -c` 两文件 OK、`git status -uall` 仅任务书 1 行；**再跑 `run.sh` ⇒ rc=0、47/0（回绿）**。

**5. 关键门控重跑**：`check-manifests-guard` rc=0（清单 10/受检 10/文件 87/sha256 36 PASS）+ `--self-test` rc=0（**34/34**）、`check-root-entries` rc=0、`check-dirs` rc=0、`check-asm-prose` rc=0（0 violations）、`check-scope` rc=0、`check-legality-drift` rc=0（12 章）、`check-contract-spec-facts` rc=0、`check-cfx-aliases` rc=0（byte-identical）。

**6. 两条新红 = 分支落后 master（已取证，非本任务）**：`make -k check` rc=2，失败目标**仅** `check-patch-tree`、`check-milestones-fresh`（第 1 轮同命令只有 temp/private dirs 红，本轮这两项已转 PASS）。
- `check-patch-tree` rc=2、**102 problem 全属 chipyard**（100 + `chipyard:generators/testchipip` 2）；本任务对 `hdl/chipyard/patches` 改动数 = **0**；fork 后 master 唯一碰该目录的提交 `6b95b2467`（12:12:50，m24-chipyard-001 合入，50 files changed），共享源树 mtime 12:12；**同一共享源树下主工作树（master `743b38d9e`、干净）跑同命令 ⇒ rc=0、`13 patch set(s), 544 patches OK`、assertion 0 行**；第 1 轮（12:05–12:10，早于该合并）亦 rc=0。
- `check-milestones-fresh` rc=2、1 项：`m24 台账 ## 待开始 L21 m24-infra-005: 有 worktree 但台账在「待开始」` —— 该行移入「进行中」发生在 master `743b38d9e`（12:16:48），`git merge-base --is-ancestor 743b38d9e HEAD` = **NO**；本任务 m23 台账块 **PASS**、`m23-sdd-001` 在「进行中」（派单 11:19）。
- 判据：`git merge-base --is-ancestor master HEAD` = **FALSE** ⇒ 分支落后；AGENTS §7「合并前置」要求主会话 rebase 后再 merge，届时两条即消。**不据此卡本任务验收**。

**约束核验**：未 commit/push，HEAD 仍 `50b4c158f`；`git diff HEAD --name-only` **仅本任务书**（+32/−1），机器实现零改动；完成区已追加「更正」行（4 项 / 658 / 39/39），既有段落不改写。
**第 1 轮非阻断 finding 复查**：①②已由更正行处置；③`run.sh` 第 4 段仍只覆盖 3 项基线红中的 1 项 —— 保留为收尾建议；④任务书「约束」段临时目录绝对路径、⑤`.opencode/agents/reviewer.md` 措辞 —— 未处置，仍记给 architect。
**快照对账**：验收前后 `git status --porcelain -uall` 均 = 1 行（仅本任务书）；`git worktree list` 无 reviewer 残留分离树；reviewer 临时目录已删；本记录写入后 `make check-knowledge-refs` rc=0。

#### 提交审计（architect）

档位：`WIP`（reviewer 未验收，按 `WIP:` 前缀提交）。提交号 `a17f6ae061f4b6a7c8ca775cfeac89c62277af01`（`git rev-parse HEAD` 原样）。

文件集对账：`git status -uall --short` = 746 行（658 M + 60 RM + 27 R + 1 `??`）；显式暂存后 `git diff -M30% --summary` = 87 rename + 1 create（`sdd/README.md`）+ 0 delete；提交 748 文件、+3443/−3394。无越界文件（改动集 = 五目录迁移 + 活文件路径/导入更新 + 清单调整，与任务范围一致）。

spec 核验：`spec/`→`sdd/spec/` 24 文件 100% rename，`git hash-object` 逐文件与 BASE `69c871c5e` 对比 **0 mismatch**；索引无 `spec/` 残留。

门控抽核 rc=0：check-manifests-guard（+self-test 34/34）、check-root-entries、check-dirs、manifest-check、check-asm-prose、check-asm-list（consistency）、check-asm-list-drift、check-scope、check-spec-codeblocks、check-legality-drift、check-contract-spec-facts、check-cfx-aliases、check-index-blobs、check-knowledge-refs、check-comment-refs（report-only）、check-task-number-refs（report-only）、check-patch-tree（544 patches OK）。

3 项基线红在 BASE 同集（已 `worktree add --detach` 复跑逐行比对）：①`check_fp_ieee_audit` rc=1 同 5 条（2b/2c/3a/3b/3c）；②`check_sync_nonmaskable --self-test` rc=1 同 4 条 BAD（SOFT_RESET/TIMER 注入点 + PMEM_DMA 白名单）；③`check_contract_spec_facts --self-test` rc=1 同「--strict 忽略豁免」18/19。

`check-temp-dirs`(4 项)/`check-private-dirs`(1 项) 红 = 他会话目录（m21/m22/m24/m23-sim-002，mtime 08:57–09:38，早于本任务派单 11:19），非本任务、只报告不删除。

旧路径豁免：裸 `spec/`（非 `sdd/spec/`）命中 18 文件，均为 changelog、sha256 锁定 spec/idl（`sdd/spec/**`、`idl/lib/fp.idl`）、self-test fixture、上游 diff 报告、生成器字面量、LLVM 诊断原文（`spec/Toolcha…`）——逐行豁免、无通配；`.tao/archive`/`.tao/tasks`/`.tao/adr`/`*.patch` 补丁 provenance 另计。

F13 `git checkout --` 过程核验：`idl/SimRISC-04.idl` 现与 BASE 逐字节相同（锁定文件，还原正确）；`docs/TestReports/M14-K0-toolchain-gaps.md` 按矩阵 `--report` 重生成（时间戳/指纹为易变行 + 路径更新，非手改）；工作树无因 checkout 丢失的改动（变更集完整，0 unstaged/0 untracked）。
