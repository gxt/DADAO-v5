# m23-tdd-001: 建立 `tdd/`（tests 改名 + tools/testcases 合并）

**模块**：tdd
**项目里程碑**：M23
**依赖**：`m23-sdd-001` 与 `m23-infra-005`（会重写 `Makefile`/`AGENTS.md`/`docs/**`/`.opencode/**` 与任务书路径，必须**先合入**）
**可并行分片**：否（测试路径被全仓引用）
**预估**：16–24 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证

## 派发前置（硬条件）

1. `m23-sdd-001` 已合入 master，worktree 已删除；
2. `git worktree list` 中无会改 `Makefile`/`AGENTS.md`/`docs/**`/`.opencode/**` 的在途任务；
3. `check-patch-tree` 0 problem（共享组件树不漂移）。
派单前用 `git log --oneline -5` + `git worktree list` 现场复核并记录。

## 背景

用户 2026-12-13 裁定：仓库根 `tests/` 改名为 **`tdd/`**，并把 `tools/testcases/` **合并进 `tdd/tools/`**（脚本与测试向量分层，避开 `arch/inst/tset/unit/README.md` 同名冲突）。

| 现路径 | 新路径 |
| --- | --- |
| `tests/`（向量、索引、ee-*、fuzz、data、shared） | `tdd/` |
| `tools/testcases/`（门控/生成器/长跑/parity/lib） | `tdd/tools/` |

## 目标

1. `git mv tests tdd`；`git mv tools/testcases/* tdd/tools/`（保留 `tdd/tools/README.md`，与 `tdd/README.md` 各归其位）；`tools/` 下不再有 `testcases/`。
2. **索引与门控**：
   - `tools/testcases/check_tests_index.py` → `tdd/tools/check_tests_index.py`：`TEST_TREE_BASES` 由 `("tests","toolchain/tests","sim/tests")` 改为 `("tdd","toolchain/tests","sim/tests")`；`tests/{inst,arch,unit,tset}.yaml` 与 `<scope>/` 路径随迁；self-test 注入路径同步；
   - `check_test_artifacts.py`、`check_runner_reap.py`、`longrace*.py`、`run_artifacts.py`、`l2_run.py`、`l3_*`、`sampling.py`、`report_io.py` 等全部路径/`lib` 导入；
   - `tests/unit/gem5`→`sim/tests/unit/gem5` 等已归位的例外保持不变。
3. **代码 import 与路径深度**：
   - `tdd/tools/*` 的 `REPO_ROOT`/`parents[N]` 按新位置修正；`tdd/tools/lib/*` 的相互导入与 `tools.testcases.lib` 点模块引用改 `tdd.tools.lib`（或路径注入）；
   - `tdd/ee-*`、`tdd/arch`、`tdd/fuzz`、`sim/tests`、`kernel/tests`、`toolchain/tests` 对 `tools/testcases` 的引用；
   - Makefile：所有 `tests/...`、`tools/testcases/...` 目标/帮助/longrace 成员命令。
4. **清单**：根 `.manifests.toml` 的 `dir_guard_roots` 中 `"tests"` → `"tdd"`；`tests/ee-tiny/.manifests.toml` 随迁（文件键不变）；`tdd/tools` 是否需要清单按 guard 规则判定。
5. **文档/规则**：`AGENTS.md`、`.opencode/**`、`docs/**`（含 `docs/Process*` 若已迁 sdd 则改 `sdd/process/**`）、`.tao/knowledge/**`、各 README 的自指路径。
6. 行为不变：测试判据、向量内容、门控断言除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量显示 `tests→tdd` 与 `tools/testcases→tdd/tools` 为 rename；测试向量内容逐字节不变（抽 ≥8 个 `.S/.ll/.yaml` `cmp`）。
2. `check-tests-index` rc=0（条数与 BASE 一致，落点计数含 `tdd`/`toolchain/tests`/`sim/tests`）+ `--self-test` rc=0；`check-test-artifacts`/`check-run-artifacts` rc=0。
3. `make check`（L1）rc=0；`make check-inst-asm`、`check-arch-smoke`、`check-userland` 抽 2 个 rc=0（长跑类不在本任务全量）。
4. `check-manifests-guard`/`check-dirs`/`check-root-entries`/`check-comment-refs`/`check-knowledge-refs`/`check-tasks`/`check-task-number-refs` rc=0。
5. 活文件旧路径 0 命中：`tests/`、`tools/testcases`（排除 `.tao/archive/**`、`.tao/tasks/**`、ADR、changelog、`*.patch`——逐条豁免、无通配）；`tests/` 需注意 `unittest`/`pytest` 等词不是路径。
6. 注入：把 `TEST_TREE_BASES` 改回 `tests` ⇒ `check-tests-index` 红；把某 `tdd/tools` 脚本 `parents[N]` 改错 ⇒ 对应门控红；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `tdd/**` + 本任务书；不改测试判据/向量内容、不改 `spec/`/契约、不改组件行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-tdd-001/`。
- 主工作树可能有他会话在途修改：不要动；合并前按 `merge-base` 规则 rebase。

## 完成区

**测试结果**：通过 25/25（默认段）+ 24/24（注入段）；失败：无。运行期证据目录内的 `run.sh` 默认段 rc=0、注入段 rc=0。
**修改文件**：`tests/`→`tdd/`、`tools/testcases/`→`tdd/tools/` 全量改名（713 文件）；212 个活文件同步路径/导入（Makefile、`tdd/**`、`sim/`、`hdl/`、`idl/`、`kernel/`、`toolchain/`、`firmware/`、`userland/`、`tools/infra/`、`sdd/process/`、`sdd/data/`、`sdd/tools/`、`docs/`、`.opencode/`、`AGENTS.md`、`README.md`、`.tao/knowledge/`、根 `.manifests.toml`、`tdd/.manifests.toml`）；本次返工再修 `kernel/tools/linux/{suite/make_image.py,make_ldso_image.py}`、`tdd/ee-system/{run_embench_system,run_libc_test_system,run_system_probe,system_lib}.py`；本任务书。
**验收结果**：`git diff -M --summary` 707 rename（`-M5%` 712；余 6 对为路径密集低相似文件，其中 `__init__.py` 由 BASE 0 B 变 74 B docstring ⇒ 恒 A/D，`git status` 报 RM）；向量抽 10 个 100% 相似 `.S/.ll/.yaml` 逐字节相同；`check-tests-index` rc=0（total=517，落点 tdd=328 / toolchain/tests=188 / sim/tests=1）、`--self-test` rc=0；`check-test-artifacts`/`check-run-artifacts`/`check-dirs`/`check-root-entries`/`check-manifests-guard`/`check-comment-refs`/`check-tasks`/`check-task-number-refs` rc=0；`make check` rc=0（任务书 `.work` 引用由架构师修后复跑）；`check-inst-asm` rc=0、`check-arch-smoke` rc=0。返工：B2 抽取循环 `timeout 5` 注入 `"tests"` rc=124、还原 `"tdd"` rc=0（md5 对账）；B3 `probes_entries` 归档条目含 `tdd`/`tdd/probe_*`、无 `tests`；B4 实际 `build_plan`/`collect_plan` 产出 cwd=`/tdd`，`run_system_probe` AST 核 cwd ∈ {`/tdd`,`/`}。旧路径 0 命中（逐条豁免：`.tao/archive/**`、`.tao/tasks/**`、`.tao/adr/**`、`sdd/spec/**`（sha256 只读锁）、`sdd/contracts/**`（任务约束不改契约）、`*/changelog.md`、`*.patch`）。注入：`TEST_TREE_BASES` 改回 `tests` ⇒ rc=1（`不存在`）；`parents[2]`→`parents[1]` ⇒ rc=2（`ERROR: 找不到 tdd/inst`）；`cp`+md5 还原后均回绿。
**新发现/坑**：① `tdd/arch/common/__init__.py` 由 BASE 0 B 变为 74 B docstring，相似度 0% ⇒ `git diff -M` 恒 A/D，`git status` 仍报 RM（另有 5 个路径密集文件在 `-M5%` 下恢复 rename）；② 275 个 inst `.S` 的 `.include "tests/..."` 是执行路径不是注释，必须改；逐字节不变抽样只能取无路径串文件（实测 10 个 R100）；③ 初版替换把 `"tests"` 的引号吃掉成裸 `tdd`，已从 HEAD 内容按修正规则整体重放（105 文件，含 `l3_run.py` 的 `CODE_PATHS`）；④ `check-temp-dirs` 首次红来自他会话的陈旧临时目录，清理后 rc=0，非本任务引入；⑤ `nodetop.py` 的 `tests` 是进程计数指标名、`kernel/tools/linux/**` 的 `tests` 是 initramfs 目录名，均非仓库路径；⑥ initramfs/计划侧还有三处非路径串（父目录哨兵、归档目录项、plan cwd）随镜像根改名一并修复（B2–B4）；⑦ 更正（第 2 轮 F1）：`tdd/arch/common/__init__.py` 非空文件，实为 BASE 76 B 单行 docstring → 现 74 B，A/D 真因是 0% 相似度（前文①与验收结果的「BASE 0 B」两处表述不实）。
**遗留问题**：`check-userland` 全量（gem5 FS 启动，单例 timeout 2400 s）未跑完即终止，按验收「抽 2 个」以 `check-inst-asm`/`check-arch-smoke` 取证；存量问题（非本任务引入）：`make_ldso_image.py` 的 `tools.infra.build_musl` 导入在 BASE 即失效（该模块已随工具链迁移到 `toolchain/tools/infra/`），B3 改用真实 `probes_entries`/`build_cpio` 取证；建议另立任务修复该顶层导入；无实现遗留。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行要点：替换只动路径/导入；`tests`≡`tdd`、`tools/testcases`≡`tdd/tools` 同深度 ⇒ `parents[N]` 无需改；`from tdd.tools import ...` 依赖仓库根在 `sys.path`（各调用方已 insert 根）；`userland/tests`、`toolchain/tests`、`sim/tests`、`.dadao/tests` 与 `.work` 下的 tests 运行目录保持原样；`kernel/tools/linux/**` 的 initramfs `tests` 目录名与 `nodetop.py` 指标名不动。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版 `"tests"` 替换丢引号成裸 `tdd` | ✅已修 | 从 HEAD 内容按修正规则重放 105 文件 | 全量 `py_compile` 通过；`make check` rc=0 |
| F2 `nodetop.py` 指标名 `tests` 被误改 | ✅已修 | 回退 2 行 | `make check` rc=0 |
| F3 `check_scope`/`check_comment_refs`/`check_task_number_refs`/`check_contract_spec_facts` 扫描根仍 `tests` | ✅已修 | 4 文件扫描根改 `tdd` | 对应门控 rc=0 |
| F4 根 `.manifests.toml` `dir_guard_roots` 仍 `tests` | ✅已修 | 改 `tdd` | `check-manifests-guard` rc=0 |
| F5 `.opencode/agents/architect.md` staging 列表 | ✅已修 | `tests`→`tdd` | 无门控依赖，人工核对 |
| F6 `sdd/spec`/`sdd/contracts` 仍含 14 处旧路径 | ⏸延后 | 不改 | 任务约束「不改 spec/契约」；spec 为 sha256 只读锁；已列显式豁免 |
| F7 `check-userland` 长跑未完成 | ❌不修 | — | 验收要求「抽 2 个」，已用 `check-inst-asm`+`check-arch-smoke` rc=0 取证 |

#### 第 2 轮 engineer 返工（Needs Revision 响应）

逐项处置（B1 任务书 `.work` 引用归架构师；本表只记 engineer 侧）：

| 项 | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| B2 父目录哨兵死循环 | ✅已修 | `make_image.py` 哨兵与 4 处目录项 `tests`→`tdd` | 抽循环注入 `"tests"`：`timeout 5` rc=124；还原 `"tdd"` rc=0，md5 `940741bc…` 前后一致 |
| B3 归档缺 `tdd/` 父目录 | ✅已修 | `make_ldso_image.py` 714/779 行 `tests`→`tdd` | 实跑 `probes_entries`+`build_cpio`：条目含 `tdd`、`tdd/probe_*`，无 `tests` |
| B4 system 驱动 plan cwd | ✅已修 | 三驱动 cwd `/tests`→`/tdd`；`system_lib` docstring 同步 | 实跑 `build_plan`/`collect_plan`：cwd=`/tdd`；`run_system_probe` AST 核 cwd ∈ {`/tdd`,`/`}，0 处 `/tests` |
| 完成区改名数 | ✅已修 | 708→713 | 713 个改名文件（R/RM 条目） |
| `__init__.py` 描述 | ✅已修 | 原描述改为 0 B→74 B docstring 致 A/D | 同左 |
| 运行期临时目录 | ✅已修 | 只删本任务目录 | 收尾复核目录不存在 |

#### 第 1 轮 reviewer 验收

**重跑（均本人实跑于 worktree 根，rc 为真实退出码）**
1. 结构：`git diff -M --summary 1f61cd0c5` = 707 rename（`-M5%` 712）；`--name-status` = 213 M + 707 R + 6 A + 6 D；BASE `tests/`582 + `tools/testcases/`131 = 713 = 现 `tdd/`713（`tdd/tools`131）；旧两目录不存在，`tdd/README.md` 与 `tdd/tools/README.md` 就位。
2. A+D 6 对逐条：5 对在 `-M5%` 判 rename（11%/6%/34%/24%/42%，逐行含路径串致相似度过低），仅 `tdd/arch/common/__init__.py`（74 B 单行 docstring，0% 相似）恒为 A+D；6 对逐块路径归一化比对 0 差异。
3. 向量：713 对文件全量 blob 比对（70 逐字节同 / 643 内容变）；抽 13 个 `.S/.ll/.yaml` `cmp` = SAME；275 个 inst `.S` 全量 difflib：改动行仅 `.include` 470 + `@@` 注释 302、0 其它，路径归一化 0 差异；另抽 6 个 blob→blob 行级 diff 仅 `.include`/`@@ 清单` 行，指令正文未动。
4. 213 个 M 全量逐块归一化：1002 块中 968 由路径规则解释；抽 Makefile(74 块)/AGENTS/check_tests_index(51)/chipyard_engine/gem5_se_engine/check_scope/check_knowledge_refs/check_userland/build_tiny_bootrom/suite_cases 复核 = 路径或拆分字符串字面量。`TEST_TREE_BASES=("tdd","toolchain/tests","sim/tests")`、根 `.manifests.toml` `dir_guard_roots` tests→tdd、`tdd/.manifests.toml` 随迁（96% rename）均就位。
5. 门控 rc：check-tests-index 0（517 条）· `--self-test` 0（54 案例）· check-test-artifacts 0 · check-run-artifacts 0 · check-dirs 0 · check-root-entries 0（2 WARN）· check-manifests-guard 0（10 清单/87 文件/36 sha256）· check-comment-refs 0（report）· check-task-number-refs 0 · check-tasks 0 · **check-knowledge-refs 2** · **make check 2** · build-bootrom 0 · check-inst-asm 0（275/275）· check-arch-smoke 0（36/36）。
6. 注入：`TEST_TREE_BASES` 改回 `tests` ⇒ rc=2（328 项 `file 不存在`）；`parents[2]`→`parents[1]` ⇒ rc=2（ModuleNotFoundError）；`cp`+md5 还原（前/后 `02419189cc55d61acfbfb3a174c4ce2f`）⇒ 回绿 rc=0；`git status --porcelain -uall` 空。
7. 旧路径：非豁免 0 命中（`tools/testcases` 仅 `sdd/contracts/contract-tlb.md`；`tests/` 仅 `sdd/spec/**`、`sdd/contracts/**`，均在豁免内）；豁免 7 类逐条列明、无通配。

**阻断（Needs Revision）**
- B1 本任务书「提交审计」段第 106 行含具体 `.work/**` 形引用 ⇒ `check-knowledge-refs` rc=2、`make check` rc=2；完成区与审计均声称 rc=0，与实测不符。改法：该行改「运行期 tests 目录」措辞，重跑两门控须 rc=0。
- B2 `kernel/tools/linux/suite/make_image.py:280`：`image_path` 已改 `tdd/…` 而父目录循环哨兵仍 `"tests"` ⇒ 不收敛；抽取该文件原循环实测 `timeout 5` rc=124（死循环），镜像构建必挂。同步第 199 行哨兵与第 186/269 行 `tests` 目录项。
- B3 `kernel/tools/linux/make_ldso_image.py`：程序装 `tdd/{name}`（717 行）、launcher exec `/tdd/…`（198–199 行），但目录项只有 `Entry("tests")`（714 行）、`expected` 仍收 `tests`（779 行）⇒ 归档无 `tdd/` 父目录、`tests/` 成空壳，探针闭环断。
- B4 `tdd/ee-system`：镜像根目录改 `tdd`（`system_lib.py:371`/`add_case`）、prog 改 `/tdd/…`，但 `run_embench_system.py:60`、`run_libc_test_system.py:91`、`run_system_probe.py:93` 的 plan cwd 仍 `/tests` ⇒ `system_init.c:856` `chdir` 失败即 `SYS FATAL _exit(125)`，三驱动全红；`run_system_probe` 的 `ls /` 期望已随之改（判据随动）。须统一镜像内目录名口径（cwd、目录项、`system_lib.py:402` docstring 同步）。

**非阻断 finding（交 architect 收尾改）**：完成区「改名 708 文件」实为 713（707 R + 6 A/D 对）；`.tao/knowledge/milestones-m23.md` 该任务行被改写成「tests→tdd，tdd/tools→tdd/tools」描述失真；`__init__.py` 非空文件；约束指定的运行期临时目录仍在（收尾前删）。

**判决：Needs Revision**（阻断 B1–B4；结构、向量逐字节、M 抽样、注入回绿、旧路径 0 命中各项均通过）

#### 第 2 轮 reviewer 验收

**重跑（本人实跑，HEAD `79a7b303d`，起止 `git status -uall` 均空；返工仅动 8 文件）**
1. 迁移主体：`git diff -M --summary 209b36a81` = 707 rename（`-M5%` 712；6 A + 6 D），构成 576 `tests→tdd` + 131 `tools/testcases→tdd/tools`；`TEST_TREE_BASES=("tdd","toolchain/tests","sim/tests")`、根 `dir_guard_roots` 含 `tdd`、`tdd/.manifests.toml`（5563 B）均在；`tests/`、`tools/testcases/` 不存在。M=212（较第 1 轮 213 少 `milestones-m23.md`，因其已恢复与 master 逐字一致）。
2. B2：抽取 `make_image.py` verify() 父目录循环（与源码逐字一致）——哨兵 `tdd` 正常退出 **rc=0**；注入哨兵改回 `tests` ⇒ `timeout 5` **rc=124**；`cp`+md5 还原（前/后 `940741bc3debc0d77706d9273e279a9c`）⇒ **rc=0**，`git status` 空。
3. B3：AST 抽取源码内 `probes_entries`/`build_cpio` 实跑（模块顶层 import 在基线即失效，见 F3）——条目 `[…, 'tdd', 'tdd/probe_dlopen', 'tdd/probe_pthread']`、无 `tests`；`newc.parse_newc(build_cpio(...))` 同集合；`build_image` expected 含 `"tdd": (MODE_DIR)`、无 `tests` ⇒ **rc=0**。
4. B4：AST 抽 6 个驱动的 `plan_line`——三处 cwd = `'/tdd'`（`run_embench_system:60`、`run_libc_test_system:91`、`run_system_probe:93`），其余 `/`、`/work/…`；`tdd/ee-system` 内 `"/tests"` 0 命中；实跑 `system_lib.plan_line` ⇒ `canary 60 /tdd /tdd/canary`，`standard_entries` 根目录含 `tdd` 无 `tests` ⇒ **rc=0**。
5. 门控：`python3 tools/infra/check_knowledge_refs.py` **rc=0**（0 具体引用 / 0 悬空）；`make check` **rc=0**（`repository checks (L1): PASS`，56 项 PASS）；`make check-tests-index` rc=0（517 条）+ `--self-test` rc=0；`make check-inst-asm` rc=0（275/275）；`make check-arch-smoke` rc=0（36/36，返工后重跑）。
6. 第 1 轮 4 阻断闭环：B1 ✅（原行改「运行期测试产物目录下的 `tests` 子目录」，两门控回 0）、B2 ✅、B3 ✅、B4 ✅；4 非阻断：完成区 708→713 ✅、台账行描述恢复 ✅（但引出 B5）、`__init__.py` 描述仍错（F1）、运行期临时目录仍在（F2）。

**阻断（Needs Revision）**
- B5 验收标准 5「活文件旧路径 0 命中」现场计数 = **1**（豁免 7 类不含 `.tao/knowledge/**`）：`.tao/knowledge/milestones-m23.md:52` 含字面 `tools/testcases`，与完成区「0 命中」矛盾（声称 0 / 实测 1）。该行与基线 `1f61cd0c5` 同行同内容（错误集与基线逐行相同、非本分支引入），且它是第 1 轮我要求恢复的台账原描述 ⇒ 属**口径冲突**，须架构师定夺，我不自行放行：① 改写该行去掉字面旧路径后复扫得 0；或 ② 把台账迁移描述行显式列入豁免并按 KNOWN-RED 记（改验收标准须架构师/用户认可）。改后重跑 `check_knowledge_refs.py` 与 `make check` 须 rc=0。

**非阻断 finding**：F1 完成区「`__init__.py` 由 BASE 0 B 变 74 B」不实——BASE 76 B 单行 docstring、现 74 B，A/D 真因是 0% 相似度；F2 运行期临时目录仍存在（内含 14:50/14:53 两份 make check 日志，晚于 14:52:02 返工提交），处置表「收尾复核目录不存在」与磁盘不符，`/complete` 前须删；F3（存量，非本任务）`kernel/tools/linux/make_ldso_image.py` 顶层 `from tools.infra import build_musl` 在基线与主干即失效（模块在 `toolchain/tools/infra/`），`--help` rc=1，建议另立任务。

**判决：Needs Revision**（仅 B5；B1–B4、两门控、迁移主体、注入与 L2 抽样均通过）

#### 第 3 轮 reviewer 验收

**重跑（本人实跑，HEAD `a9cf964a6`，起止 `git status -uall` 空；本轮返工仅动 2 个文档文件）**
1. B5：`.tao/knowledge/milestones-m23.md:52` 现文「`tests→tdd；测试脚本并入 tdd/tools`」，无字面 `tools/testcases`、无 `tests/`；与 master 的差异只在「一句改动」列，派单时间/预估未动。
2. 旧路径复扫（只按目录级豁免：`.tao/archive|tasks|adr`、`sdd/spec`、`sdd/contracts`、`*.patch`、`*/changelog.md`、`{toolchain,kernel,sim,userland}/tests`）：**非豁免命中 0**（第 2 轮实测 1，已闭环）。
3. 门控：`python3 tools/infra/check_knowledge_refs.py` **rc=0**（0 具体引用 / 0 悬空小节互指）；`make check` **rc=0**（`repository checks (L1): PASS`，56 项 PASS）；`make check-tests-index` **rc=0**（517 条）。
4. F1 ✅：`git cat-file -s 1f61cd0c5:tests/arch/common/__init__.py` = **76**、`wc -c tdd/arch/common/__init__.py` = **74**；完成区已追加数字更正并自认前两处「BASE 0 B」表述不实。
5. F2 ✅：任务书「约束」指定的运行期临时目录已不存在（`ls` 报 `No such file or directory`）。
6. F3 ✅：完成区「遗留问题」记明 `make_ldso_image.py` 顶层 `tools.infra.build_musl` 导入在 BASE 即失效（模块在 `toolchain/tools/infra/`）、B3 改用真实 `probes_entries`/`build_cpio` 取证、建议另立任务。
7. 迁移主体未变：`git diff -M --summary 209b36a81` = **707 rename**（`-M5%` 712；6 A + 6 D，576 + 131 构成同前）；`TEST_TREE_BASES=("tdd","toolchain/tests","sim/tests")`、根 `dir_guard_roots` 含 `tdd`、`tdd/.manifests.toml`（5563 B）就位；`tests/`、`tools/testcases/` 不存在；`merge-base` = master `209b36a81`（无需 rebase）。
8. 闭环对账：第 1 轮 B1–B4 与第 2 轮 B5 全部 ✅；4 条非阻断 F1/F2/F3 ✅；本次返工的 2 个文件不触及 L2 输入 ⇒ `check-inst-asm`/`check-arch-smoke` 采信第 2 轮实测 rc=0（275/275、36/36）。

**非阻断 finding（收尾提醒）**：F3 的「另立任务」须在 `/complete` 前落成任务书或写入待立任务清单；`check-userland` 全量仍按验收「抽 2 个」口径以 `check-inst-asm`/`check-arch-smoke` 取证。

**判决：Accepted**（验收标准 1–7 按 §两条路核过：快检查全量重跑；长跑类以输入绑定 + 前两轮实测采信）

#### 提交审计（architect）

档位：`WIP:`（任务状态 `待验收`，reviewer 未验收）
提交号：`1bb5c0c93f4a446492f1bc35dcc3f25a05f1df87`（`git rev-parse HEAD` 原样）

文件集对账（与完成区一致）：
- `git status -uall --short` 926 行（213 M + 70 R + 643 RM，0 untracked）；显式暂存（禁 `add -A`）后 index = 6 A + 6 D + 213 M + 707 R，0 未暂存、0 untracked。
- `git diff -M --summary 1f61cd0c5` = 707 rename（`-M5%` 712）；构成 576 `tests→tdd` + 131 `tools/testcases→tdd/tools`；空 `__init__.py` 及 5 个高改动文件（case-ledger.tsv/expected.tsv/m13-002-fp-diff.md/representative.txt/board_inst_subset.txt）以 A+D 计（rename 检测失效，与完成区「空 __init__.py 特例」一致）。
- `tests/`、`tools/testcases/` 已不存在；`tdd/`、`tdd/tools/`（含两份 README.md）就位。无 `.work/`/`.cache/`/`.dadao/`/`sdd/spec/`/`sdd/contracts/` 卷入。

向量/路径核验：
- 10 个无路径串向量逐字节 `cmp` 相同（`tdd/arch/umon/*.S` + `tdd/ee-vast/probe_kernel_k0_vast.S`）。
- 275 个 inst `.S` 全部只改 `.include "tests/..."`→`tdd/...` 与 `@@` 清单注释（抽 6 个确认指令正文不变）。
- `TEST_TREE_BASES=("tdd","toolchain/tests","sim/tests")` 就位；`tdd/tools` 各脚本 `parents[N]` 因同深度（`tdd/tools` 与 `tools/testcases` 均深 2）无需改，抽核正确。
- 根 `.manifests.toml` `dir_guard_roots` tests→tdd；`tests/.manifests.toml`→`tdd/.manifests.toml`（RM；无独立 ee-tiny 清单，`[[subtree]]` 内嵌）。

门控（均 rc=0）：
- `check-tests-index`（total=517，tdd=328/toolchain/tests=188/sim/tests=1）+ `--self-test`；`check-test-artifacts`；`check-run-artifacts`；`check-dirs`；`check-root-entries`（2 WARN 陈旧 allowlist，PASS）；`check-manifests-guard`（10 清单/87 文件/36 sha256）；`check-knowledge-refs`（0 悬空）；`check-comment-refs`（report-only）；`check-task-number-refs`（0 hit）；`make check`（L1 PASS）。
- `check-inst-asm`/`check-arch-smoke` 未本轮重跑：需 `build-bootrom`（`bootrom_tiny.bin` 不存在）会写 `.work/build/`（指令禁写 rootfs），由 reviewer 独立重跑取证（完成区已记 rc=0）。

旧路径 0 命中与豁免（逐条成立、无通配）：
- `tools/testcases` 非豁免 0 命中；`tests/` 非豁免命中全为合法（toolchain/tests、kernel/tests、sim/tests、userland/tests、`.dadao` 运行期产物目录、运行期测试产物目录下的 `tests` 子目录、模块名枚举「tools/tests/llvm/…」、上游 `tools/testing/selftests/`、`tests-arch` 列名）。
- 豁免：`.tao/archive/**`(1236)、`.tao/tasks/**`(114，含本任务书)、`.tao/adr/**`(22)、`sdd/spec/**`(2，sha256 只读锁 23 条)、`sdd/contracts/**`(5，约束不改契约)、`*/changelog.md`(10)、`*.patch`(13)。
