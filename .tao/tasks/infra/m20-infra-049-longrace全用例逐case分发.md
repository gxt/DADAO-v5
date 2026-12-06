# m20-infra-049: longrace 全用例逐 case 分发（取消整成员项）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-046`（worker 池调度，已合入）
**可并行分片**：否（调度层 + 6 个驱动共用同一套 case 清单元数据）
**预估**：4–6 h
**档位**：大改（跨调度层 + 6 驱动 + 覆盖面断言，复核 ≤60 min）
**状态**：待验收
**执行环境**：本地

## 背景

**用户裁定（2026-12-06 20:35）**：「这个分 case 的事情，我说的不够明确吗？你按整个成员项，你觉得哪个平台能跑完？」——**任何平台都跑不完**：`tiny-chipyard:inst` 整成员 275 例在 RTL 上单例就 10 分钟级，首轮正是因此 900 s 全超时；gem5 同样跑不完；只有 qemu 勉强。

**已核实事实（2026-12-06 20:30 实测，`m20-infra-046` 合入后的行为）**

1. 本轮 `longrace` 启动打印 `items=622`，而「全 case」至少应为 inst 275×3 + arch 50×3 = 975 再加各套件。
2. 现场复算（用与 run 相同的 `items_from_members(members, run_keys, _case_history(...), ...)`）：
   - `inst` 三个引擎各只拆出 **38** 个 item（应为 275）；
   - `arch` 三个引擎各 50（正确）；
   - `libc-test` 只有 `user-gem5-se-atomic` 拆成 337，其余两个引擎各 1 个整成员项；
   - `llvm-ts`/`embench`/`ansibench`/`picolibc`/`kselftest`/`ltp`/`idl`/`hint` 全部 1 个整成员项。
3. 根因 A：`items_from_members()` 的取数顺序是「上轮 `cases.tsv` 有就用，没有才用静态清单」——上轮 inst 只留了 38 条（早期分块时代的 case 键），于是 38 之外的 237 例被**静默丢弃**。
4. 根因 B：`catalog_cases()` 只覆盖 `inst`/`arch`，其余套件没有「列 case」接口，只能整成员一项；因此同一套件在不同引擎间覆盖不一致（libc-test 只有 atomic 被拆）。
5. 现有驱动情况：只有 `tests/ee-user/run_llvm_ts_user.py` 有列表参数；`run_libc_test_user.py`、`run_embench_tiny.py`、`run_ansibench_user.py`、`run_picolibc_tests_tiny.py`、`tools/linux/suite/run_suite.py` 都没有「只列 case、不构建不执行」的入口。

## 范围

1. **驱动加 `--list-cases`**（6 个）：只做发现、不构建、不执行，stdout 一行一个 case id；id 必须与该驱动 `--filter`/`--only`/`--id` 接受的键一致（即实际会跑的 case 名）。
   - `run_libc_test_user.py`（复用现有 musl libc-test 发现逻辑，排除规则保持一致：`EXCLUDED` 的 dlopen 类不进清单）
   - `run_llvm_ts_user.py`（已有列表能力则对齐输出格式）
   - `run_embench_tiny.py`、`run_ansibench_user.py`、`run_picolibc_tests_tiny.py`
   - `tools/linux/suite/run_suite.py`（`--suite ltp|kselftest ...`）
2. **`longrace_sched.catalog_cases()`**：`inst`/`arch` 用静态清单；其余调对应驱动的 `--list-cases`（带超时；失败即 fail-closed 报成员名与命令）。
3. **`items_from_members()`**：**每 case 一个 item**；`case_history` 只用来给 item 带墙钟估计，**不再决定枚举范围**；成员既无静态清单又拿不到 `--list-cases` ⇒ **报错退出**（禁止静默回到整成员项）。
4. **`matrix.Member` 增加 `single_case: bool = False`**：只有确实「整个成员就是一个用例」的成员才置 True（逐一点名，禁止用默认值兜底），并在任务书完成区列出名单。
5. **覆盖断言（fail-closed）**：`Σ items 的 case 数 == Σ catalog(member) 大小`；不等即 FAIL，并在 `manifest.tsv`/`coverage.tsv` 落每成员 catalog 大小与 item 数。
6. **`idl` 成员**：按 `tests/inst` 的 case id 逐个 `--only` 拆（当前整成员 274 例）。

7. **测试程序统一落到 `.dadao/tests`（用户 2026-12-06 20:39 追加）**：审计发现 4 类不在其中（picolibc 218 elfs 在 `.work/build/picolibc-tests-run`、ansibench-tiny 在 `.work/build/ansibench-tiny`、ansibench-user 在 `.work/tests/ansibench-*`、Linux 套件 728 MB 在 `.work/build/linux-suite`）：
   - 各驱动默认 `--work-dir` 改为 `paths.test_artifacts_dir()/<name>`（picolibc-tests / ansibench-tiny / ansibench-user / linux-suite）；
   - `manage_tests.SCOPE_MAP` 登记新目录（`clean-tests` 能清、`repro` 能覆盖）；
   - longrace 的 prebuild / 矩阵命令里给用例传的 `--work-dir` 同步改到 `.dadao/tests/...`（组件构建仍在 `.longrace`）；
   - 加机械门控：这些驱动的默认 work-dir 表达式里出现 `.work` ⇒ FAIL（可脚本化 grep/import 断言）。
8. ~~前置新鲜度检查~~ —— **移出到 `m20-infra-050`**（用户 2026-12-06 21:20 裁定：049 范围冻结，先落地再谈新鲜度与构建缓存）。
9. **前置并行：按「资源冲突」分道，冲突的串行（用户 2026-12-06 21:22）**：
   - 每组的 `PREFLIGHT_GROUPS` 条目显式声明 `res`（它独占的构建/工作资源），例如 `libc-test-user`、`linux-suite`、`chipyard-tiny-sim`；
   - 调度按**冲突图**分 lane：资源共享的组必须落在同一 lane（lane 内串行），不冲突的 lane 并行；默认并发数 = lane 数（可 `--preflight-jobs` 覆盖，但**不得超过 lane 数**）；
   - 运行期断言：任意时刻并发的两组 `res` 不相交（违反即 FAIL 并指名两组）；
   - `preflight.tsv` 增加 `lane` 列；`desc` 注明「lane 内串行、lane 间并行，wall 不可横比」；
   - 组内独立 timeout、chipyard 成对等待 `SKIP(shared-tree-busy)`、整体 fail-closed 语义均不变。


## 验收

1. dry-run 打印的 item 数 == 现场派生期望值（inst 275×3 + arch 50×3 + libc-test 367×3 + 其余套件 catalog 之和）；给出每个成员的 `catalog 大小 / item 数` 表。
2. 覆盖断言可失败：临时从某成员 catalog 删 1 条 ⇒ 断言红并指名成员；还原回绿。
3. 抽 3 个代表成员（`user-qemu-user:libc-test`、`tiny-qemu-system:embench`、`vast-qemu-system:kselftest`）各跑 1 个单 case item，rc 与日志正确。
4. 不再出现任何 `cases=0` 的 item（除非在 `single_case=True` 名单内）。
5. `longrace --self-test` / `longrace_sched --self-test` 全绿；证据脚本「运行期证据目录内 `run.sh`」，正例 PASS + 注入 FAIL。

## 追加验收（已移出）

新鲜度与构建缓存见 `m20-infra-050`，不在本任务验收。

## 约束

- 不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义（只加「列 case」入口与调度粒度）。
- 不进 `.work` 引用；日志 `<任务ID>-<purpose>.log`；不提交 git（主会话合入）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **EXIT=0（PASS=31 FAIL=0）**；`longrace_sched --self-test` 76/76、`longrace --self-test` 37/37、`check_longrace_report --self-test` 14/14；dry-run **28 成员 / 3656 items**，每成员 `catalog==items`，`cases=0` 仅 `ansibench:hint`（`single_case=True` 名单）。
**修改文件**：8 驱动加 `--list-cases`（libc/llvm/embench_tiny/embench_user/ansibench_tiny/ansibench_user/picolibc、`tools/linux/suite/run_suite.py`）、`tools/testcases/{longrace_sched,longrace,longrace_matrix,manage_tests,check_longrace_report}.py`、新增 `tools/testcases/check_test_artifacts.py`、`tools/linux/suite/suite_paths.py`、`Makefile`。
**验收结果**：
- 逐 case：inst 275×3、arch 50×3、idl 275、libc 337×3、llvm 214×3、embench 19×2+38×3、ansibench 4×2+6×3、picolibc 235×2、kselftest 10、ltp 94（`api/main` 现 BLOCKED，取 `functional/basename` 为 libc 代表例）；manifest/coverage 增 `catalog/items` 列。
- 覆盖断言注入：删 `tests/inst/01-load-store/ld.o_rrii_rd.S` ⇒ `覆盖断言 FAIL：tiny-four-way:idl catalog=274 != 独立清单=275`；`cp`+md5 还原 ⇒ 绿。
- 单 case item：`user-qemu-user:libc-test functional/basename` rc=0；`tiny-qemu-system:embench aha-mont64` rc=0；`vast-qemu-system:kselftest mm-map-fixed-noreplace` rc=0（日志在证据目录）。
- 落点：4 类默认（不带 `--work-dir`）实跑 rc=0，新产物在 `.dadao/tests/{picolibc-tests,ansibench-tiny,ansibench-user,linux-suite}`；`clean --scope tset --dry-run` 列出 4 目录；默认值改回 `.work` ⇒ 门控红并指名文件，还原 ⇒ 绿。
- 前置 lane：11 组 → 8 lanes（01/02/03/04/05/06 各一；07+08+09=`libc-test-user`；10+11=`linux-suite`），默认并发 8；一次跑 `PASS=11 SKIP=0 FAIL=0`，**总墙钟 226.1 s**（串行基线 456.8 s）；注入 08 换 lane ⇒ `preflight 资源冲突：07…与 08…同时使用 .dadao/tests/libc-test-user`，还原 ⇒ 绿；坏 01 用例 id 注入 ⇒ 该组 FAIL、04 组仍 PASS、整体 FAIL；`preflight.tsv` 有 `lane` 列。
- `tiny-four-way:idl` 改直调 `idl_four_way.py --platforms qemu,gem5,chipyard --jobs 48 --only <id>`（`make check-idl-full` 不收 `--only`），单 case 超时按 RTL 7200 s。
**新发现/坑**：① 范围 1 列 6 驱动不够，`run_embench_user.py`/`run_ansibench_tiny.py` 也必须加 `--list-cases`（否则对应用户成员无法枚举，只能 fail-closed）；② 正则选择器（libc `--filter`、llvm `--only`、user-embench `--filter`）逐 case 必须锚定+转义，否则 `Fhourstones-3.1` 的 `.` 会多命中；③ user-embench 一个 case 是 (bench,opt)，catalog id 用 `<bench>/<opt>`，命令为 `--filter '^bench$' --opt opt`；④ 任务书期望 libc 367，现场 `--list-cases` 337（以现场为准）；⑤ 10/11 都写 kernel 树，按 lane 串行后无需 `--reuse-kernel`；⑥ 任务书 01/02/03「pid 天然唯一」按 21:22 裁定改为 `res` 分道（不设显式 work-dir）。
**遗留问题**：① `libc api/main` 当前 BLOCKED（musl 头与 `src/api/signal.c` 的类型不符；本轮代表例改用 `functional/basename`，非本任务）；② 旧默认留下的运行期构建产物仍在（如 `.work/build/**` 下的旧套件目录），由后续清理；③ `check-private-dirs` 基线红（外部陈旧私有目录，与 master 逐字相同）。

## 审阅记录

#### 第 1 轮 engineer 自审
- 逐项核对：`--list-cases` 只发现（早退，不 require 工具/不建目录）；`catalog_cases` fail-closed 报成员+命令+rc；`items_from_members` 1 case/item 且逐成员断言 `Σitem==len(catalog)`；idl 另与 manifest 交叉断言；`single_case` 仅 `ansibench:hint`；`_case_command` 对正则选择器锚定转义、对 `bench/opt` 拆 `--opt`。**✅**
- 落点门控：驱动默认值 import 校验 + SCOPE_MAP + `.dadao/tests` 顶层无未归属 + longrace 用例路径；注入 `.work` ⇒ 红指名文件。**✅**
- lane 调度：静态断言（同 `work` ⇒ 同 `res`）+ 运行期 `active[work]` 守卫 + 并发数夹到 lane 数；行序按组号；SKIP 不计 FAIL；预检全部跑完再判。**✅**
- 造假防护：证据 31 项含 3 处「注入→红→cp+md5 还原→绿」；11 组真实跑 `PASS=11`；计数现场派生；无 `git checkout/restore`；`run.sh` 主工作树拒跑。**✅**
- 判定：无未修 finding；状态置 `待验收`。

#### 第 2 轮 reviewer 验收（独立 worktree；下列命令与输出均本人执行，rc 取被检命令自身）
**重跑记录**
- `longrace.py --dry-run` ⇒ rc=0；本人解析得 **28 个 runnable 成员 / 3656 items**，逐成员 `catalog==items` 零失配，`zero-case items: 1 ['ansibench-hint-m28']`，`single_case` 名单仅 `ansibench:hint`；逐成员表与完成区一致（inst 275×3、arch 50×3、idl 275、libc 337×3、llvm 214×3、embench 19×2+38×3、ansibench 4×2+6×3、picolibc 235×2、kselftest 10、ltp 94、hint 1）。
- `--self-test`：`longrace_sched` **76/76**、`longrace` **37/37**（FAIL=0）、`check_longrace_report` **14/14**，均 rc=0。
- 运行期证据目录内 `run.sh` ⇒ **EXIT=0，PASS=31 FAIL=0**（含 3 处注入→红→`cp`+md5 还原→绿）；**在主工作树执行 ⇒ rc=2**「refusing to run in the main worktree」。
- 覆盖断言独立注入：`cp` 备份 → 删 `tests/inst/01-load-store/ld.o_rrii_rd.S` → dry-run **rc=1**，输出 `覆盖断言 FAIL：tiny-four-way:idl catalog=274 != 独立清单=275` → `cp` 还原、md5 相等 → dry-run rc=0。
- 落点门控独立注入：把 `run_ansibench_tiny.py` 默认值改回组件工作根 ⇒ `check_test_artifacts` **rc=1** 并指名该文件；还原 md5 相等 ⇒ rc=0。`manage_tests clean --scope tset --dry-run` rc=0，列出 picolibc-tests / ansibench-tiny / ansibench-user / linux-suite 四目录；4 类驱动不带 `--work-dir` 实跑 rc=0，新产物均在 `.dadao/tests/*`。
- 前置分道：11 组**全部声明 `res`**，`preflight_lanes` = **8 lanes**（07+08+09 同 `libc-test-user`、10+11 同 `linux-suite`）；默认 jobs=8，`--preflight-jobs 99` 与 `LONGRACE_PREFLIGHT_JOBS=99` 均夹到 8；同 `work` 异 `res` 注入 ⇒ `SchedulerError: preflight 资源冲突：07-user-qemu-libc 与 08-user-gem5-atomic-libc 同时使用 .dadao/tests/libc-test-user`（指名两组）。
- 全量并行一次（`run.sh` 内）：`jobs=8 lanes=8 groups=11 total_wall=223.6s PASS=11 SKIP=0 FAIL=0`（最慢 lane 墙钟 223.6 s，与总墙钟吻合 ⇒ lane 真并行）；另跑串行 `--preflight-jobs 1` ⇒ rc=0、11 组全 PASS、打印 `concurrency limited to 1 (lanes=8)`、**Σ wall=451.8 s**（对照完成区串行基线 456.8 s，差 5 s 属轮次波动）；`preflight.tsv` 表头含 **`lane` 列**，11 行 lane 值正确。
- `--list-cases` 一致性（抽 2 驱动各实跑 1 例）：libc `--list-cases`=337 行，取 `functional/basename` 跑 `--filter '^functional/basename$'` ⇒ rc=0 且 JSON `cases=1`；ansibench-tiny `--list-cases`=4 行，取 `coremark` 跑 `--only` ⇒ rc=0、`1/1 PASS`；未知 id ⇒ rc=2（fail-closed）。**libc 337 vs 任务书 367**：`discover()` census `discovered_with_main=367`、`excluded=30`、`337+30=367`、`census_ok=True` ⇒ **337 为准**（367 含 30 条结构排除：dlopen 类 4 + `math/gen` 26）。`api/main` 现场复跑 ⇒ `verdict=blocked`（`signal.c:97 incompatible pointer types`，rc=1），本任务未碰 musl/语料 ⇒ 属既有状态。
- `tiny-four-way:idl`：275 item 逐条 `idl_four_way.py --platforms qemu,gem5,chipyard --jobs 48 --only <tests/inst case id>`，`stm.w_rrri_rd.S` 确在 `tests/inst/`（前置 01 组同 id 实跑 PASS）。
**约束核验**：`git diff --stat master...HEAD` 为空（分支无超前提交），变更集=未提交 17 项，与完成区「修改文件」逐项对齐（`run_suite.py` 在完成区被列两次，仅笔误）；未动 `spec/`、`.tao/contracts/`、版本号；新增行无 freshness/stamp/build-cache 残留；`Makefile` 未删任何既有 check；注入后 17 文件 md5 与分支工作树逐项相等、主工作树 `git status` 干净。
**阻断项（Needs Revision）**：任务书第 41 行把 ansibench-user 的旧默认产物路径写成**具体文件名**、第 84 行遗留问题里写了具体 `.work/<…>` 路径 ⇒ 我在交付态跑 `make check-knowledge-refs` ⇒ **rc=2**「FAIL (2 具体 `.work/**` 引用不可复现)」，master 基线 **rc=0**（具体路径 0）；违反本任务约束「不进 `.work` 引用」。第 41 行 master 已由 `4ce0e8812` 改成通配形，分支工作树未同步，**合入会回退该修复**。**修法**：两处改通配形/去前缀（照 `4ce0e8812` 口径），改后 `make check-knowledge-refs` rc=0。
**非阻断 finding**：① `longrace_sched.py` 中 `preflight_jobs` 定义两次（首个为死代码，docstring 仍写「默认 = len(groups)」）；② `_SELECTOR["llvm"]="--filter"` 而 llvm 驱动并无 `--filter`（矩阵成员均带 `selector="--only"` 覆盖，当前不可达）；③ `run_preflight` 的运行期 `active[work]` 守卫在现行静态断言+分道下不可达（有效守卫是静态那条，已实测可红并指名）；④ 完成区 `run_suite.py` 重复计数。
**判定：Needs Revision** —— 仅上列 `.work` 引用一项（门控 rc=2 + 硬约束违反）；其余验收项在我本人重跑下全部通过。

#### 第 2 轮 engineer 返工（Needs Revision 处置）
- 任务书 2 处具体 `.work/**` 引用（第 41/84 行）：**✅已修** —— 第 41 行 ansibench-user 改 `.work/tests/ansibench-*`（同 master `4ce0e8812`），第 84 行去掉具体前缀、改「运行期构建产物（`.work/build/**`）」占位；`make -s check-knowledge-refs` ⇒ **rc=0**（具体路径 0）。
- `preflight_jobs` 定义两次（首份死代码）：**✅已修** —— 删 `longrace_sched.py` 首份（旧 1973–1987 行），保留 lane 版（现 2008 行）；`longrace_sched --self-test` 76/76。
- `_SELECTOR["llvm"]="--filter"` 与驱动不符：**✅已修** —— 改 `--only`（`longrace_sched.py:102`；矩阵成员本已 `selector="--only"` 覆盖，行为不变）。
- 完成区 `run_suite.py` 重复：**✅已修** —— 「修改文件」行重写，`run_suite.py` 只出现一次。
- 运行期 `active[work]` 守卫注释：**✅已修** —— 加「纵深防御；常规路径由静态断言 + 同 res 分 lane 串行保证」（`longrace_sched.py:2053`）。
- 已 `git merge master`：返工时 HEAD = `79c4b88e7`（合并后、提交前）；本任务提交后 HEAD = **`57dbfd6d7`**，`git diff --stat master...HEAD` = 17 文件，未回退 `4ce0e8812`；`make check-test-artifacts` rc=0、`compileall` rc=0、两 self-test 76/76 + 37/37。

#### 第 3 轮 reviewer 复验（只验阻断项与返工改动；其余沿用第 2 轮结论；命令与 rc 均本人执行）
- **范围**：`git diff --stat master...HEAD` ⇒ **17 文件**（任务书、`Makefile`、8 驱动、`suite_paths`、`check_longrace_report`、新增 `check_test_artifacts`、`longrace`、`longrace_matrix`、`longrace_sched`、`manage_tests`），与完成区一致；完成区「修改文件」中 `run_suite.py` **只出现一次**；任务书第 41 行与 master 同行**逐字节相同**（`4ce0e8812` 修复未回退），第 84 行已改占位措辞。
- `make -s check-knowledge-refs` ⇒ **rc=0**（扫描 387 文件、具体路径 0、悬空 0）。
- `make -s check-test-artifacts` ⇒ **rc=0**（含 `preflight lanes (8, 默认并发=8)` 全段 PASS）；`python3 -m compileall -q tools tests/ee-tiny tests/ee-user tests/shared` ⇒ **rc=0**。
- `longrace_sched --self-test` ⇒ **76/76 rc=0**；`longrace --self-test` ⇒ **37/37 rc=0**（含「jobs override never exceeds the lane count」）。
- 代码抽查：`grep -c "def preflight_jobs"` = **1**（只余 lane 版）；`_SELECTOR["llvm"]` = **`--only`**；`run_preflight` 内 `active[work]` 上方新增 2 行「纵深防御」注释。
- 返工 diff 逐行核：相对第 2 轮复核态，`longrace_sched.py` **只**有上述 3 处改动（删死定义 14 行、`llvm` 1 行、注释 2 行）；其余 **15 个交付文件 md5 全部未变**（无夹带改动）。
- 快照对账：分支 HEAD `57dbfd6d7` 未变、分支 `git status -uall` 空、主工作树 `git status -uall` 0 行。
**第 2 轮非阻断项处置**：① 重复 `preflight_jobs` ✅已消除；② `_SELECTOR["llvm"]` ✅已消除；④ 完成区重复计数 ✅已消除；③ 运行期守卫不可达**仅补注释**、行为未改（有效防线仍是静态守卫，已实测可红并指名两组）⇒ **不阻断**。
**新增记录笔误（不阻断）**：返工记录末行写「HEAD = `79c4b88e7`、`git diff --stat master...HEAD` 为空」，与现场不符（HEAD=`57dbfd6d7`、diff 17 文件）——属提交前时点笔误，请收尾一并改。
**判定：Accepted** —— 阻断项已修、返工未引入新问题；第 2 轮其余验收结论继续有效。
