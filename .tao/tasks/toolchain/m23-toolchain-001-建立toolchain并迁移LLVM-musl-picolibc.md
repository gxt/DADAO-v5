# m23-toolchain-001: 建立 `toolchain/` 并迁移 LLVM/musl/picolibc 代码、测试与脚本

**模块**：toolchain
**项目里程碑**：M23
**依赖**：`m23-kernel-001`（同类目录归位先例）、`m23-firmware-001`
**可并行分片**：否（跨目录引用单点）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证

## 背景

用户 2026-12-11 裁定：仓库根建立 **`toolchain/`**，把 LLVM、musl、picolibc 的组件补丁、测试与脚本全量迁入（1:1 镜像）：

| 现路径 | 新路径 |
| --- | --- |
| `components/llvm-project/` | `toolchain/llvm-project/` |
| `components/picolibc/` | `toolchain/picolibc/` |
| `components/musl/` | `toolchain/musl/` |
| `tests/unit/llvm/` | `toolchain/tests/unit/llvm/` |
| `tests/unit/picolibc/` | `toolchain/tests/unit/picolibc/` |
| `tests/tset/libc-test/` | `toolchain/tests/tset/libc-test/` |
| `tests/tset/llvm-ts/` | `toolchain/tests/tset/llvm-ts/` |
| `tools/llvm/` | `toolchain/tools/llvm/` |
| `tools/infra/{build_musl.py,build_picolibc.py,check_musl_freshness.py,test_picolibc_smoke.py}` | `toolchain/tools/infra/`（同名） |

这会打破「上游组件都在 `components/`」的约定，必须同步 manifest、门控、索引与文档；**不改补丁/测试判据内容**（`git mv` 纯迁移，脚本只改路径/导入）。

## 目标

1. 上述路径 `git mv` 到 `toolchain/`；新增 `toolchain/README.md`（归属、构建入口、与 `manifests/` 的关系）。`components/` 只保留 chipyard/gem5/qemu。
2. **manifest**：`manifests/components.lock.toml` 的 llvm-project/picolibc/musl/libc-test `patch_dir`/`patch_series` 改指 `toolchain/...`；相关注释同步；`components/.manifests.toml` 从 `subdirs`/`subdir_owners` 删除 `llvm-project`、`picolibc`、`musl`。
3. **索引/门控**（活文件，禁改 `.tao/archive/**`）：
   - `tests/tset.yaml` 中 `file: tset/libc-test/...`、`tset/llvm-ts/...` 的条目：因 `check_tests_index` 要求 `file` 位于 `tests/` 下，迁出后必须删除/改造这些条目（保留 tset 其它成员），并同步 `tools/testcases/check_tests_index.py` 的对应规则/注释；
   - `tools/infra/check_component_changelog.py`：扫描面加入 `toolchain`（注意 `toolchain/*/changelog.md` 与 `toolchain/tests/tset/*/changelog.md` 两层），更新 9 类自测注入；
   - `tools/infra/check_writer_guards.py`、`check_comment_refs.py`、`check_test_artifacts.py`、`check_install_tools.py` 等对 `tools/llvm`、`components/{llvm-project,musl,picolibc}` 的引用；
   - `tools/testcases/{longrace_matrix,longrace_sched,validate_mc_vectors}.py` 等命令串/常量。
4. **代码 import 与路径深度**：
   - `toolchain/tools/llvm/*` 内相互 import 与 `from tools.infra ...`（保留仓库根 `tools/infra` 可用）；
   - 4 个 infra 脚本：`import paths`/`toolchain_id` 改为 `from tools.infra import paths, toolchain_id`（或入 sys.path），`REPO_ROOT` 深度 +1；
   - `toolchain/tests/unit/{llvm,picolibc}/*` 的 `parents[N]` +2（`tests/unit/llvm/x.py` 3 层 → `toolchain/tests/unit/llvm/x.py` 5 层）、对 `tools/llvm`/`components/llvm-project` 的路径；
   - `tests/ee-user/*`（run_libc_test/run_llvm_ts 等）对 `tests/tset/{libc-test,llvm-ts}` 与 `tools/llvm` 的引用；
   - `tests/unit/host/*`、`tests/ee-system/*` 对 `components/llvm-project`/`tools/llvm` 的引用。
5. **Makefile**：`check-lit`/`check-unit`/`check-musl-freshness`/`build-musl*`/`build-picolibc`/`test-picolibc-smoke`/`check-install-tools`/`tset` 目标等全部路径；帮助文本。
6. **文档**：`docs/Process-07`、`docs/Process-08`、`README.md`、`.tao/knowledge/MEMORY.md`、各 README 自指路径。
7. 行为不变：补丁内容、测试判据、脚本逻辑除路径/导入外不变。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 全量（不带 pathspec）显示 8 组目录内容为 rename，补丁 `100%`；脚本仅路径/导入改动；完成区文件集与 `git status` 一致。
2. `python3 tools/infra/check_patch_tree.py` rc=0；`--source-state` 对 llvm-project/picolibc/musl 均 `content=OK`；`apply_series --component libc-test` 在私有源根可应用。
3. `make check-musl-freshness` rc=0；`make check-picolibc-smoke`（或对应目标）rc=0；`make check-lit` rc=0；`make check-unit` 中 `diff_ir_lli`/`check_tests_index` 等 rc=0。
4. `check-component-changelog`（含 `--self-test`）/`check-writer-guards`/`check-comment-refs`/`check-tests-index`/`check-test-artifacts`/`check-dirs`/`check-tasks`/`check-knowledge-refs`/`check-root-entries` rc=0；`check-manifests-guard` 若仍为 M24 基线红，记录 KNOWN-RED 并证明无关。
5. 活文件旧路径 0 命中（排除 `.tao/archive/**`、历史任务书/ADR/changelog/补丁正文，逐条列豁免、无目录通配）。
6. 注入：把 `Makefile` 某目标指回旧 `tools/llvm/...` ⇒ 对应门控红；把 `toolchain/tools/llvm` 某脚本 `parents[N]` 改错 ⇒ 红；`cp`+md5 还原后回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述路径相关文件 + `toolchain/**` + 本任务书；不改补丁内容、不改 `spec/`/`.tao/contracts/`、不改编译器/库行为。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-toolchain-001/`。
- 主工作树可能有他会话在途修改：不要动；只在 worktree 内提交。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 全绿（35/35，rc=0）。注入 3 组均「红 → `cp`+md5 还原 → 回绿」：①`Makefile` 的 `check-instrinfo` 指回旧 `tools/llvm/…` ⇒ rc=2；②`toolchain/tools/llvm/gen_isa_coverage.py` 的 `parents[3]→[2]` ⇒ rc=2；③活文件写回旧路径 ⇒ 旧路径扫描 rc=1。`check-manifests-guard` 为 M24 基线红（见遗留，非本任务）。
**修改文件**（与 `git status -uall` 对账：819 rename + 55 M + 1 新增）：
- `git mv` 迁移（`git diff -M --summary` 819 条 rename；153 个 `.patch` 全 100%，其余差异只在路径/导入）：`components/{llvm-project,picolibc,musl}`→`toolchain/`（159）、`tests/unit/{llvm,picolibc}`→`toolchain/tests/unit/`（313）、`tests/tset/{libc-test,llvm-ts}`→`toolchain/tests/tset/`（329）、`tools/llvm`→`toolchain/tools/llvm`（14）、4 个 infra 脚本→`toolchain/tools/infra/`（4）。
- 新增：`toolchain/README.md`（归属/构建入口/与 manifest 关系）。
- manifest/索引：`manifests/components.lock.toml`（四条 `patch_dir`/`patch_series` + 注释）、`components/.manifests.toml`（删三个子目录）、`tests/tset.yaml`、`tests/case-ledger.tsv`（`--write` 重生成）、`.gitignore`。
- 门控脚本：`tools/infra/{check_case_ledger,check_comment_refs,check_component_changelog,check_contract_spec_facts,check_dirs,check_interface_alignment}.py`；`tools/testcases/{check_tests_index,check_lit_gen,generate_lit_vectors,diff_ir_lli,validate_codegen_vectors,validate_elf_vectors,validate_m5_vectors,validate_m6_vectors,validate_mc_vectors,check_semihosting_timebase,README.md,unit/run_codegen_e2e.py,unit/run_elf_e2e.py}`；`tools/spec/{check_asm_list_consistency,check_asm_list_drift,check_scope,check_spec_codeblocks,gen_legality_list}.py`；`tools/qemu/{check_syscall_abi,semantics_gate}.py`。
- 驱动/资产引用：`tests/README.md`、`tests/INVENTORY.md`、`tests/inst/{README,MIGRATION}.md`、`tests/arch/umon/{README,expected.yaml}`、`tests/ee-user/{run_embench_user,run_libc_test_user,run_llvm_ts_user,gem5se_ref_split_user}.py`、`tests/unit/linux/{k5_syscall_probe,m18_pthread_probe}.py`、`userland/busybox/build.py`。
- 文档/规则文本：`Makefile`、`docs/Process-01/02/05/06/07/09`、`docs/repository-layout.md`、`docs/TestReports/M20-语料判读结论.md`、`.tao/knowledge/MEMORY.md`、本任务书。
**验收结果**（真实 rc）：
- `check_patch_tree.py` rc=0（13 patch set / 536 patches OK；`--self-test` 13/13）；`--source-state {musl,picolibc,llvm-project}` 均 `clean=True expected=1 content=OK`；`apply_series --component libc-test`：私有树 skipped（已收敛）、**干净树 `1 applied, 0 skipped`** rc=0。
- `make check-musl-freshness` rc=0（源/工具链/builtins 戳记 + 安装副本 sha256 全 PASS）；`make test-picolibc-smoke` rc=0（printf `42` / libm `0` / clock）；`make check-lit` rc=0（199/199）；`make check-unit` rc=0（lit+codegen+elf+ir-lli+picolibc fast）。
- `check-component-changelog` rc=0（12 文件 × 4 断言）与 `--self-test` rc=0（两套件根删 changelog 各红）；`check-tests-index` rc=0（517 条；落点 tests=329 / toolchain/tests=188）与 `--self-test` rc=0（新增两例）；`check-writer-guards` 35/35；`check-comment-refs`、`check-test-artifacts`、`check-dirs`、`check-root-entries`、`check-tasks`、`check-knowledge-refs`、`check-case-ledger`（5998 条）rc=0。
- 另跑 rc=0：`check-interface`（89 项）、`check-index-blobs`、`check-scope`、`check-semihosting-timebase`、`semantics_gate --form-check`、`check-install-tools --sha-tools llvm-nm`（105 项）；活文件旧路径扫描 0 命中（6 条逐条豁免见遗留）。
**新发现/坑**：
- `tests/{unit,tset}.yaml` 若按「迁出即删条目」处理会丢 **186 条 unit 注册**（只剩 1 条）⇒ 改为「两棵测试树」解析（`tests/` 与 `toolchain/tests/`；两处同时命中=FAIL、都不命中=FAIL），条目零删减；门控打印两棵树落点计数，防静默缩水。
- 生成物头行与生成器输出**逐字节绑定**：`.tao/contracts/contract-asm-list.md`、`contracts/cfx-aliases.txt` 不能随迁移改写（否则 `check-asm-list-drift` / `gen_cfx_alias_table --check` 红）⇒ 生成器保留原文并在两处加「冻结」注释。
- 只扫字面路径会漏 `os.path.join(REPO,"tests","unit","llvm")` 这类**逐段拼接**（共 11 处，`check-interface` 一度红）⇒ 证据脚本加 split-join 检测（token 拼接后套同一正则）。
- `make check-unit` 的子门控与 `writer_guard` 会等同一把 `flock`（正常串行，非死锁）；首次跑顺带重建 compiler-rt builtins。
- `tools/testcases/check_runner_reap.py` 的 `LLVM_RUNNER` 指向 `tools/testcases/tset/llvm-ts/run_llvm_ts_user.py`（m15 起即不存在）——先于本任务的历史遗留。
**遗留问题**：
- `.tao/contracts/{README,contract-asm,contract-asm-list}.md` 与 `contracts/cfx-aliases.txt` 仍写旧生成器路径：任务明令不改 `.tao/contracts/`，且生成物头行须与生成器逐字节一致 ⇒ 建议单开「一行级」任务刷新（含是否升版口径），本任务不擅自改。
- 两项**基线红**（与本任务无关，已在 `run.sh`/台账证据中证明）：①`check-manifests-guard`——`.tao/knowledge` 未登记 `milestones-m24.md`（引入提交 `99ea3cbfe` 是 BASE 祖先）；②`check-milestones-fresh`——仅 `m21-testcases-009`/`m24-testcases-005` 的「有 worktree 但台账待开始」（别的会话在途；本任务行与状态一致、台账未改）。
- `contracts/tests-matrix.yaml` 的 `tset/libc-test`/`tset/llvm-ts` 是**套件逻辑 id**（非路径，`machine_profile` 只做字符串比较），未改。
- `AGENTS.md` §3/§5 仍以 `components/<c>/` 表述组件目录与技术分析落点；改规则须用户认可，本任务只在新 `toolchain/README.md` 与 `docs/repository-layout.md` 写清归属。
- `check_runner_reap.py` 的历史遗留路径未修（越出本任务文件范围）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：`git diff -M --summary` 819 rename（补丁 153 全 100%）、55 改动、1 新增逐文件过；重点复核 6 个门控脚本、4 个 infra 脚本的导入/深度、11 处逐段拼接路径与两棵测试树解析。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `check_musl_freshness` 改 `from tools.infra import build_musl` 失败（同伴脚本已随迁） | ✅已修 | 保留同目录 `import build_musl`，另加仓库根 `from tools.infra import paths/toolchain_id` | `make check-musl-freshness` rc=0（11 PASS） |
| F2 逐段拼接路径未被字面扫描覆盖（11 处，`check-interface` 红） | ✅已修 | 逐处加 `"toolchain",…`；证据脚本加 split-join 检测 | `check-interface` 89 项 rc=0；旧路径扫描 hits=0 |
| F3 删 `tests/{unit,tset}.yaml` 条目会丢 186 条注册 | ✅已修（改造） | 双测试树解析 + 两处命中即 FAIL + 自检两例 | `check-tests-index` rc=0（517；188 落 toolchain/tests）＋`--self-test` PASS |
| F4 生成物头行随迁移改写会破 drift 门控 | ✅已修（冻结） | 生成器保留原文 + 「冻结」注释；contracts 未改 | `check-asm-list-drift` / `check-cfx-alias-table` rc=0（在 check-unit 内） |
| F5 `toolchain/README.md`、`docs/repository-layout.md` 用 scope 相对路径被扫描判红 | ✅已修 | 改仓库根相对全路径 | 旧路径扫描 hits=0 |
| F6 `tests/README.md`/`INVENTORY.md` 表格内裸 `unit/llvm`、`tset/libc-test` 残留 | ✅已修 | 逐处改 `toolchain/tests/…`；3.5 小节重写 | 旧路径扫描 hits=0 |
| F7 `tests/arch/umon/README.md`、`README-m5.md` 出现「从 X 迁入、旧路径 X 保留符号链接」自指 | ✅已修 | 改成「工具链层 X 迁入；迁入后曾保留符号链接占位」 | 人工复核 + 扫描 hits=0 |
| F8 `check_runner_reap.py` 的 `LLVM_RUNNER` 指向不存在文件 | ❌不修 | 先于本任务（m15 迁走），不在任务文件范围 | `git ls-tree HEAD tools/testcases/tset/` 仅 embench |
| F9 `check-manifests-guard` 红 | ❌不修（KNOWN-RED） | M24 基线：`milestones-m24.md` 未登记 | 失败项唯一且为 BASE 祖先引入 |

**判决**：无未修 finding（F8/F9 属越界/基线，已登记）⇒ 状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（全部由 reviewer 在任务 worktree 仓库根独立执行，命令 + 真实 rc/输出）**
- 文件集：`git diff -M --summary d1f6dcb5e` → **875 = 760 R(100%) + 59 RM + 55 M + 1 A**（819 rename、0 delete）；`.patch` 153 条全 100%；55 个 M 与完成区「修改文件」**逐项 55/55 对上**。
- 补丁字节：抽 10 个 `.patch`（llvm/musl/picolibc/libc-test/llvm-ts 各取首尾）`git show d1f6dcb5e:<old> | cmp - <new>` → **pass=10 fail=0**。
- 59 RM：42 个剥离 `toolchain/` 后与 BASE 逐字节相同；余 17 个残差逐条判读 = `parents[2]→[3]`(+1)、`import paths`→`from tools.infra import paths`、`components/`→`toolchain/`、两处「冻结」注释、README 措辞 ⇒ **只改路径/导入/深度/注释，无判据或逻辑改动**；`gen_isa_coverage.py` `parents[3]` 逐个重算 = 仓库根 ✓。
- 两棵测试树：`tests/unit.yaml` **未改**（187→187，id 集合 `diff` 为空）；`tests/tset.yaml` 仅 +6 行注释（3→3，id 集合一致）⇒ **条目零删减**；`check-tests-index` rc=0「517 条；tests=329 / toolchain/tests=188」（329+188=517）。
- `check_tests_index.py` 两断言实读+实跑：L662 `not found`→「不存在」FAIL、L666 `len(found)>1`→「歧义」FAIL；`--self-test` rc=0，`case10 落在 toolchain/tests` 绿 / `case11 两棵同时存在` 红 / `case32 file 不存在` 红。
- 门控重跑（下列除注明外 rc=0）：`check_patch_tree` **536 OK**、`--source-state`{musl,picolibc,llvm-project} 三份 `content=OK`、`apply_series --component libc-test` 私有树 skipped + **干净树 `1 applied, 0 skipped`**、`check-musl-freshness`、`test-picolibc-smoke`、`check-lit` **199/199**、`check-unit`（lit+codegen+elf+ir-lli **20/20**+picolibc fast）、`check-component-changelog`（12×4=48）+`--self-test`、`check-tests-index`+`--self-test`、`check-writer-guards` **35/35**、`check-comment-refs`、`check-test-artifacts`、`check-dirs`、`check-root-entries`、`check-tasks`、`check-knowledge-refs`、`check-case-ledger` **5998**、`check-interface`、`check-asm-list`、`check-asm-list-drift`、`gen_cfx_alias_table --check`、`gen_isa_coverage --check`。
- `check-interface` **实测 86 项**（1.ELF 5 + 2.ADR 35 + 3.Schema 38 + 4.Opcodes 8），rc=0；`check-comment-refs --check` 单独实跑 rc=1，证明该门控有可达 FAIL（Makefile 目标为 report-only，本任务未改该口径）。
- 证据脚本仓库根判据：在**主工作树**执行运行期证据目录内的 `run.sh` → `refusing to run in the main worktree` **rc=2**，且主树 `Makefile` md5 前后相同、`git status` 0 条。
- **独立注入 4 组**（reviewer 自己 `cp`+md5，均「红 → 还原 → 回绿」）：①`Makefile` 指回 `tools/llvm/validate_instrinfo.py` ⇒ **rc=2**；②`gen_isa_coverage.py` `parents[3]→[2]` ⇒ **rc=2**；③`gen_asm_list.py` 输出头行改写 ⇒ `check-asm-list-drift` **rc=1**（MISMATCH line 3）；④`gen_cfx_alias_table.py` 头行改写 ⇒ `--check` **rc=1**（first difference line 3）。四组还原后 md5 相等、rc=0。

**约束核验**：`spec/`+`.tao/contracts/`+`contracts/` 改动 **0**；153 补丁 100%；完成区 27 行 ≤30、未写运行期路径；审查前后 `git status -uall` 均 0 条、875 项集合逐行一致、6 个关键文件 md5 一致；未 commit/未 push。
**基线红 2 项（判与本任务无关）**：①`check-manifests-guard` rc=1，唯一失败 = `milestones-m24.md` 未登记——该文件在 `d1f6dcb5e` 已存在，本任务对 `.tao/knowledge/` 仅改 `MEMORY.md`；②`check-milestones-fresh` rc=1，唯一 VIOLATION = `m24-testcases-006`「有 worktree 但台账待开始」（他会话在途；本任务行在 m23 册「进行中」段、状态一致）。
**architect 两处小口径**：①`components/.manifests.toml` 保留 `linux`/`ltp` —— **正确**（任务目标 2 只要求删 llvm-project/picolibc/musl；`components/{linux,ltp}/` 实存 115+4 个跟踪文件且归 m23-kernel-001）；②完成区「`check-interface` 89 项」实测 **86 项** —— 计数笔误，非门控读取的写死值 ⇒ 记 finding、不阻断。
**finding（均文档级，交 architect 收尾修正，不判返工）**
- F-A 完成区两处计数笔误：`check-interface 89 项` 实测 **86 项**；`run.sh 全绿（35/35）` 实为 **36/36**（35 `[PASS]` + 1 `[KNOWN-RED]`，`checks=36 fails=0`、rc=0，reviewer 已整跑一遍）。
- F-B `.tao/contracts/{README,contract-asm,contract-asm-list}.md` 与 `contracts/cfx-aliases.txt` 共 4 处仍写旧 `tools/llvm/…`；由注入③④证明生成器头行一改即红 ⇒ **应另立「一行级」任务**刷新（含是否升版口径），本任务不擅自改（符合任务约束）。
- F-C 审阅记录把基线红②记作 `m21-testcases-009`/`m24-testcases-005`，本轮实跑为 `m24-testcases-006`（在途任务号漂移）；「与本任务无关」结论不变。
- F-D 任务书目标 4「`toolchain/tests/unit/{llvm,picolibc}/*` 的 `parents[N]` +2」前提不成立：这些文件在 BASE 与 HEAD **均无 `parents[`**（改用向上找 `manifests/install-dirs.lock.toml` 的 walk，对迁移不敏感）；实际 `parents` 改动只在 `toolchain/tools/{llvm,infra}/*`（+1，已逐个重算正确）。
- F-E 旧路径扫描按目录跳过 `.tao/tasks/`（非按「历史」状态过滤）；实测该目录命中 10 本任务书全部为 `已验证`（9）+ 本任务书（1），无在途任务书带失效命令，实质等价于验收口径。
**判决：Accepted** —— 875 项与完成区对账一致、两棵测试树零删减、23 项门控 reviewer 重跑全绿、6 条豁免成立（生成物门控反例证明非借口）、4 组独立注入红→绿、2 项基线红与本任务无关；F-A~F-E 均为文档级，不构成返工理由。

#### 提交审计（architect）
- **档位**：`WIP:`（reviewer 尚未 Accepted，任务状态 `待验收`）。
- **提交**：`3129b67c7`（`WIP: m23-toolchain-001 建立 toolchain/ 并迁移 LLVM/musl/picolibc`），落在分支 `m23-toolchain-001`，未 push。
- **文件集对账**（与完成区声明逐项一致，无 delete、无越界）：`git status -uall` 875 条 = 819 rename（760 R + 59 RM）+ 55 M + 1 新增 `toolchain/README.md`。819 rename 与完成区「159+313+329+14+4」吻合；153 个 `.patch` 全 100%（150 在 `toolchain/{llvm-project,musl,picolibc}` + 3 在 `toolchain/tests/tset/{libc-test,llvm-ts}/patches`，逐字节 `cmp` 全等）；59 RM diff 仅路径/导入/文档措辞（抽核 `gen_isa_coverage.py`、`check_musl_freshness.py`、`lit.cfg.py`、`manifest.yaml`、README、`.ll/.test/.c/.s`）。
- **两棵测试树**：`tests/{unit,tset}.yaml` 条目零删减（unit 187→187、tset 3→3，四 scope 共 517 条与 BASE id 集合逐行一致）；`check_tests_index.py` `TEST_TREE_BASES=("tests","toolchain/tests")`，「两处同时命中=FAIL、都不命中=FAIL」断言与 self-test 两例（「file 落 toolchain/tests」绿、「两棵同时存在」红）均在。
- **manifest**：`components.lock.toml` 4 条 `patch_dir`/`patch_series` 改指 `toolchain/...`；`components/.manifests.toml` 删除 llvm-project/musl/picolibc（chipyard/gem5/linux/ltp/qemu 保留——linux/ltp 属 m23-kernel-001，非本任务）；`.gitignore` 三行路径改指。`case-ledger.tsv` 6002 行、仅第 2 列路径变化（566 行，其余列逐行一致）。
- **门控 rc（全绿）**：`check_patch_tree` 536 OK；`--source-state`×3 content=OK；`apply_series libc-test` 干净私有树 `1 applied, 0 skipped`；`check-musl-freshness`、`test-picolibc-smoke`、`check-lit` 199/199、`check-unit`（lit+codegen+elf+ir-lli 20/20+picolibc）均 rc=0；`check-component-changelog`(12×4)+self、`check-tests-index`(517)+self、`check-writer-guards` 35/35、`check-comment-refs`、`check-test-artifacts`、`check-dirs`、`check-root-entries`、`check-tasks`、`check-knowledge-refs`、`check-case-ledger`(5998)、`check-interface`(86) rc=0；另 `check-asm-list-drift`/`gen-cfx-alias-table --check`/`check-asm-list-consistency` rc=0。
- **基线红（两项，均与本任务无关）**：①`check-manifests-guard` rc=1——唯一失败 `.tao/knowledge` 多出 `milestones-m24.md`（存在于 BASE、由 99ea3cbfe 引入、本任务 0 改动）；②`check-milestones-fresh` rc=1——`m21-testcases-009` 与 `m24-testcases-005`「有 worktree 但台账待开始」（他会话在途；本任务 m23 台账行「进行中」状态一致，m23 册 rc=0）。
- **豁免 6 条**（逐条核）:`.tao/contracts/{README,contract-asm,contract-asm-list}.md` + `contracts/cfx-aliases.txt` + 两个生成器（`gen_asm_list.py`/`gen_cfx_alias_table.py`）仍含旧 `tools/llvm/...`；其中生成物头行与生成器输出**逐字节一致**（`check-asm-list-drift` 与 `--check` 均 rc=0，drift 门控非借口）。另 2 处 Makefile `llvm/tools/llvm-{ar,readobj}` 为上游源码路径（误报）、1 处 docs/Process-09「迁移前快照」为历史注记。
