# m23-sim-002: 收尾：gem5 SE 引擎适配迁入 `sim/` + 清空旧 `tools/{qemu,gem5}`

**模块**：sim
**项目里程碑**：M23
**依赖**：`m23-sim-001`（目录级迁移）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m23-sim-001` 按目录迁走了 `tools/qemu`、`tools/gem5` 的**全部 tracked 脚本**（12 + 24 个，旧目录已 0 tracked 文件）；但 gem5 的**引擎适配层** `tools/testcases/lib/gem5_se_engine.py` 位于共享的 `tools/testcases/lib/`，不在迁移目录内，仍留在原处（9 个消费者：`tests/ee-user/*`、`sim/tools/gem5/compare_chipyard.py`、`userland/tests/check_userland.py` 等）。chipyard 的对称文件 `chipyard_engine.py` 已在 `m23-hdl-001` 计划迁入 `hdl/`。

另：`tools/qemu/`、`tools/gem5/` 现只剩 gitignored 的 `__pycache__`（`git status --ignored` 为 `!!`），应删除空目录。

`tools/testcases/parity/**`（qemu/gem5/chipyard 三平台对拍）**不迁**：它是跨引擎套件，不属单一引擎。

## 目标

1. `git mv tools/testcases/lib/gem5_se_engine.py sim/tools/gem5/gem5_se_engine.py`（保留模块名，减少 import 改动）。
2. 更新 9 个消费者：`tests/ee-user/{run_gem5se_baseline_user,run_libc_test_user,run_ansibench_user,run_llvm_ts_user,run_embench_user,gem5se_sample_insts_user,run_gem5se_ratio_user}.py`、`sim/tools/gem5/compare_chipyard.py`、`userland/tests/check_userland.py`（含 `gem5se_sample_insts_user.py` 里 `ENGINE_MODULE` 的逐段路径，以及各脚本的 `sys.path.insert` 目标）。
3. 删除空目录 `tools/qemu/`、`tools/gem5/`（只含 `__pycache__`；删除前 `git ls-files` 应为 0）。
4. 不改引擎行为、不改判据。

## 验收标准（逐条贴真实 rc/输出）

1. `git ls-files tools/qemu tools/gem5` = 0；两目录不存在；`git diff -M --summary <BASE>` 显示该文件为 rename。
2. `grep -rn "tools/testcases/lib/gem5_se_engine\|tools/testcases.*gem5_se_engine.py"`（活文件）0 命中。
3. 消费者可运行：`python3 tests/ee-user/run_libc_test_user.py --help`、`run_embench_user.py --help`、`run_llvm_ts_user.py --help`、`userland/tests/check_userland.py --help` 均 rc=0；`make check-userland` PASS=104 FAIL=0 SKIP=1。
4. gem5 SE 实跑抽验 1 例（如 `run_embench_user.py --engine gem5 ...` 或对应 smoke），rc=0。
5. `check-comment-refs`/`check-dirs`/`check-tests-index`/`check-tasks`/`check-knowledge-refs` rc=0；`check-patch-tree` 的 chipyard 红若仍是他会话在途，记录 KNOWN-RED。
6. 注入：把某消费者指回旧路径 ⇒ 对应命令失败；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述文件 + 本任务书；不改引擎逻辑/补丁、不改 `spec/`/`.tao/contracts/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sim-002/`。

## 完成区

**测试结果**：通过 13/13（运行期证据目录内的 `run.sh`，含 C4/C6 两组注入自检）；失败：无
**修改文件**：`sim/tools/gem5/gem5_se_engine.py`（rename；内部 `GUEST_SH_SRC` 改指 `tools/testcases/lib/guest_sh.c`）、`tests/ee-user/{run_libc_test_user,run_embench_user,run_llvm_ts_user,run_ansibench_user,run_gem5se_ratio_user,gem5se_sample_insts_user,run_gem5se_baseline_user}.py`、`sim/tools/gem5/compare_chipyard.py`、`userland/tests/check_userland.py`、`tests/data/cost-model.yaml`（2 处 basis 路径）、`tests/arch/PLAN.md`（迁移表）、本任务书
**验收结果**：
- C1 `git ls-files tools/qemu tools/gem5`=0，两目录不存在（本 worktree 已无残留，无需删）
- C2 `git grep -E "tools/testcases/lib/gem5_se_engine|tools/testcases.*gem5_se_engine\.py" -- . ':!.tao'`=0 命中
- C3 4 个 `--help`（libc/embench/llvm-ts/check_userland）rc=0；另 5 个消费者 `--help` 亦 rc=0
- C4 `make check-userland` PASS=104 FAIL=0 SKIP=1（EXIT=0）
- C5 import 门控：模块 realpath=`sim/tools/gem5/gem5_se_engine.py` 且 `GUEST_SH_SRC` realpath=`tools/testcases/lib/guest_sh.c` 且该文件存在；注入 `GUEST_SH_SRC`→不存在 ⇒ `[FAIL] c4-engine-import`、`run.sh` rc=1；`cp`+md5 还原后 rc=0
- C6 gem5 SE 实跑 `check_userland --engines user-gem5 --cases embench-crc32`：PASS=15 FAIL=0 rc=0，且日志含 `user-gem5/embench-crc32/rc: expected='0' actual='0'`
- C7 门控 rc：check-comment-refs 0 / check-dirs 0 / check-tests-index 0 / check-tasks 0 / check-knowledge-refs 0 / check-manifests-guard 0 / check-patch-tree 0（13 套 540 补丁 OK）
- C8 注入：`run_embench_user.py` 指回旧路径 ⇒ `--help` rc=1；`cp` 还原后 md5 与原值一致 ⇒ rc=0
- C9 `git diff -M --summary BASE`：`rename {tools/testcases/lib => sim/tools/gem5}/gem5_se_engine.py (99%)`
- C10 自检：sample_insts `--self-test` 22/22、ratio 63/63、baseline 22/22，均 rc=0
**新发现/坑**：① 引擎内 `GUEST_SH_SRC` 原按 `__file__` 同目录取 `guest_sh.c`，迁移后必须改由 `_REPO_ROOT` 指回（`_REPO_ROOT` 四级 dirname 在新位置仍=仓库根）；② 引擎 `sys.path.insert(dirname(__file__))` 只为软导入 `proc_reap`，后者在 `tools/testcases/`、原本就靠消费者路径解析，行为不变；③ 宽正则 `tools/testcases.*gem5_se_engine.py` 会跨整行命中文档中两处独立记号，文档改写须避免同段共现。
**遗留问题**：无。越界披露：`tests/data/cost-model.yaml`、`tests/arch/PLAN.md` 仅把指向被迁文件的引用改到新路径。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行核对 diff（rename 1 文件 + 9 消费者 + 2 处文档引用）：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 引擎 `GUEST_SH_SRC` 依赖同目录，迁移后指向不存在文件（`provision_guest_bin` 会断） | ✅已修 | 改 `_REPO_ROOT/tools/testcases/lib/guest_sh.c` | C5 门控断言 + c4a 注入→FAIL / c4b 还原回绿；`make check-userland` 104/0/1 |
| `tests/arch/PLAN.md` 把该文件列为「不迁」，与事实冲突且触发 C2 宽正则 | ✅已修 | 从「不迁」删去，单列一行说明已迁 | run.sh C2 由 1 命中转为 0 |
| `tests/data/cost-model.yaml` 两条 `basis` 指向旧路径 | ✅已修 | 改 `sim/tools/gem5/gem5_se_engine.py` | git grep 0 命中 |
| `git mv` 后 index=rename、worktree=modified（`RM`），未提交 | ⏸延后 | 不 commit；由 architect 显式 staging | `git status -uall` 见 `RM` |
| 证据脚本首版 C2 用 `wc -l` 判定且无 `.tao` 排除 ⇒ 会假红/假绿 | ✅已修 | 排除 `.tao`、0 命中判定、注入段独立 phase 目录 | run2/run3 全绿，注入段 rc=1 |

判决：finding 全部处置（无未修项），任务置「待验收」。

#### 第 1 轮 reviewer 验收

判决：**Needs Revision**（仅证据脚本 C4 断言不可达 FAIL；实现、门控、任务验收标准 1–7 全绿）

**重跑记录**（基线 `41f5bb477`；变更集 = 未提交 ∪ `41f5bb477..HEAD` = 13 项，与完成区逐项一致，`git status --porcelain -uall` 空）：
- rename：`git diff -M --summary 41f5bb477` → `rename {tools/testcases/lib => sim/tools/gem5}/gem5_se_engine.py (99%)`；旧/新引擎逐字节 diff 唯一 hunk = 第 373 行 `GUEST_SH_SRC`（`__file__` 同目录 → `_REPO_ROOT` + `tools/testcases/lib`），`_REPO_ROOT` 在 BASE 已存在（四级 dirname = 仓库根）⇒ 指向的绝对路径与迁移前逐字相同，`tools/testcases/lib/guest_sh.c` 存在 ⇒ **行为未变，判该越界改动合理**（迁 `guest_sh.c` 反而扩大任务范围）。
- 9 消费者 `python3 <文件> --help` 全 rc=0（含 `sim/tools/gem5/compare_chipyard.py`、`userland/tests/check_userland.py`）；`git grep -E "tools/testcases/lib/gem5_se_engine|tools/testcases.*gem5_se_engine\.py" -- . ':!.tao'` = 0 命中；`git ls-files tools/qemu tools/gem5` = 0 且两目录不存在；`tools/testcases/parity/**` 0 改动；2 披露文件仅改路径/迁移表文字（cost-model 2 处 basis、PLAN.md 去「不迁」）。
- `make check-userland` → `PASS=104 FAIL=0 SKIP=1`，`EXIT=0`；gem5 SE 实跑 `userland/tests/check_userland.py --engines user-gem5 --cases embench-crc32` → rc=0、`PASS=15 FAIL=0`、含 `user-gem5/embench-crc32/rc expected=0 actual=0`。
- 门控 rc：check-comment-refs 0（REPORT 模式）/ check-dirs 0 / check-tests-index 0（517 条 PASS）/ check-tasks 0 / check-knowledge-refs 0 / check-patch-tree 0（13 套 540 补丁 OK）/ check-manifests-guard 0；自检 C9：sample_insts 22/22、baseline 22/22、ratio 63/63，均 rc=0。
- 证据脚本：主工作树实跑 → `refusing to run in the main worktree` rc=2（ISS-left-019 守卫生效）；任务 worktree 内 `run.sh` rc=0（checked=10 fails=0）、`run.sh --gem5` rc=0（checked=11 fails=0），与完成区 11/11 一致。
- 独立注入：`run_embench_user.py` 指回旧路径 → `--help` rc=1（`ModuleNotFoundError: No module named 'gem5_se_engine'`）；`cp` 还原后 md5 `14e45731729b6f37bbbbefc0cc5797fd` 与注入前一致 → rc=0。

**约束核验**：未 commit/push、未改 `spec/`/`.tao/contracts/`/组件补丁；改动集 13 项 = 完成区「修改文件」逐项相等；完成区 17 行、无运行期路径；注入残留已还原（引擎 md5 `1cb6579d72cc3155b665925f34e16952`、消费者 md5 同上，均与注入前相等），`git status -uall` 空。

**阻断 finding（证据脚本）**：运行期证据目录内的 `run.sh` C4 期望写作 `sim/tools/gem5 + guest_sh.c present`，但门控只取 python 片段退出码，`guest_sh_exists` 仅打印不判定 ⇒ 该子断言无可达 FAIL。实测：把 `GUEST_SH_SRC` 改指 `guest_sh_MISSING.c` 后重跑同一脚本，C4 仍 `[PASS] … 'guest_sh_exists': False`、`fails=0 rc=0`（注入未 FAIL）；还原后同绿。而完成区/自审恰以「C4 import 检查 guest_sh_exists=True」作为引擎唯一代码改动的复验证据 ⇒ 违反 `AGENTS.md §4`「每条断言有可达 FAIL」。**改法**：C4 的 python 片段在 `not out["guest_sh_exists"]`（或 realpath 未落到 `tools/testcases/lib/guest_sh.c`）时 `sys.exit(1)`，补「注入→FAIL→还原→回绿」真实输出，完成区 C4 措辞同步为门控。非阻断备注：C7 只门控 rc，未断言日志含 `user-gem5/embench-crc32/rc` 的 PASS 行（被 SKIP 也绿），建议一并加。

**采信说明**：完成区 C1–C9 数值全部由我独立重跑复现、无出入；architect 留痕的 `c75c4044…`/`51b0cfe7…` 与 `git log --oneline` 一致。

#### 第 2 轮 reviewer 验收

判决：**Accepted**（第 1 轮唯一阻断 finding 已修；注入→FAIL→还原→回绿由我独立复现；`check-patch-tree` 记 **KNOWN-RED**，根因=分支落后 master 的他任务合入，非本交付物）

**静态核**：运行期证据目录内的 `run.sh` C4 走 `probe_c4()`，显式断言 模块 realpath=`sim/tools/gem5/gem5_se_engine.py`、`GUEST_SH_SRC` realpath=`tools/testcases/lib/guest_sh.c`、`guest_sh_exists` 三者，任一不满足即 `sys.exit(1)`；`"guest_sh.c")` 在引擎内唯一命中 1 处（C4a 注入不会误伤别处）；C4a/C4b 用 `cp`+md5；C7 同时要求 rc=0 **且**日志含 `user-gem5/embench-crc32/rc: expected='0' actual='0'`；主工作树守卫仍在（实跑 rc=2）。

**三条 rc（我亲自跑）**：
- 绿跑 `run.sh <tag> --gem5` → **rc=0，checked=13 fails=0**（c4/c4a/c4b/c6a/c6b/c7 全 PASS，c7 `rc-line=present PASS=15`）
- 外部注入 `GUEST_SH_SRC`→`guest_sh_REVIEWER.c`（引擎 md5 `1cb6579d…`→`03c27787…`）→ **rc=1**，`[FAIL] c4-engine-import … guest_sh_exists: False`（同轮 c4a/c4b 亦 FAIL，checked=12 fails=3，属注入态连带、自洽）
- `cp` 还原 → md5 `1cb6579d72cc3155b665925f34e16952`（与 HEAD 版本逐字节相等）→ **rc=0，checked=13 fails=0**

**C7 反例（独立 mock）**：用 `PYTHON` 包装器滤掉 `check_userland` 输出中的该用例行（底层 rc 仍 0、日志 14 PASS、无该行）→ `run.sh --gem5 --no-inject` **rc=1**、`[FAIL] c7-gem5-se-run … rc=0 rc-line=missing`；静态分支同判（`[ -n "$hit" ]`）⇒「被 SKIP 也绿」已堵死。

**门控重跑**：check-comment-refs 0（REPORT）/ check-dirs 0 / check-tests-index 0（517 条）/ check-tasks 0 / check-knowledge-refs 0 / check-manifests-guard 0 全绿；**check-patch-tree rc=2（KNOWN-RED）**：148 problems（⑨74 + ⑥74；linux 73 + ltp 1），有据重试 1/3 结果逐条相同。根因：master 于 08:47:35 合入 `26047dbbb m24-linux-001`（改 76 个 `kernel/linux/patches/*` 与 `kernel/ltp/patches/lib/safe_macros.c.patch`），本分支基线 `41f5bb477` 仍持旧补丁而共享源树已是新补丁态 ⇒ 失败文件集 ⊆ 该合入改动集（74 个⑨中 73 个直接命中，余 1 个 ltp 补丁同在该合入内）；**主工作树（master）同命令 rc=0「13 patch set(s), 540 patches OK」、⑨=0**；本任务变更集碰 `kernel/`、`components/` = 0 文件 ⇒ 门控读取的补丁/源树输入与 BASE 逐字节相同，红非本交付物。**合并前置**：分支须先 rebase 到 master 并复跑 `check-patch-tree`（architect 执行）。

**约束核验**：未 commit/push、实现零改动（引擎与消费者 md5 与 HEAD 版本相等）；临时目录已删；工作树仅任务书（完成区 / 自审 / 两轮审阅记录）一处改动。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，第 1 轮验收「待填」）。
- 提交号：`c75c404410aaa2444c51e309618048a631ab4d77`（`WIP: m23-sim-002 gem5 SE 引擎适配迁入 sim/`），落分支 `m23-sim-002`，未 push。
- 文件集对账：`git status -uall --short` = 1 rename（`RM`，index 已 staged R100 纯移动 + worktree 再叠 `GUEST_SH_SRC` 改动）+ 11 M + 本任务书（共 13 项），与完成区「修改文件」逐项一致；显式逐项暂存后 `git diff --cached --name-only` 同为 13 项，无漏提/多提/越界。
- 重点核：`git diff -M --summary 41f5bb477` = `rename {tools/testcases/lib => sim/tools/gem5}/gem5_se_engine.py (99%)`；引擎仅 `GUEST_SH_SRC` 一行改动（`__file__` 同目录 → `_REPO_ROOT/tools/testcases/lib`，旧/新逐字节 diff 唯一差 373 行）；9 消费者 import/sys.path/`ENGINE_MODULE` 全部指 `sim/tools/gem5`；`tools/qemu`、`tools/gem5` 不存在且 `git ls-files`=0；`tools/testcases/parity/**` 0 改动；2 越界披露（cost-model.yaml 2 处 basis、PLAN.md 迁移表）仅改路径。
- 抽核 rc（独立重跑）：3 个 `--help`（libc/embench/check_userland）rc=0；`make check-userland` PASS=104 FAIL=0 SKIP=1 rc=0；`check-manifests-guard`/`check-comment-refs`(report)/`check-dirs`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-patch-tree`（13 套 540 补丁 OK）全 rc=0。
- 结论：文件集与完成区一致、门控全绿，提交 `WIP: m23-sim-002 gem5 SE 引擎适配迁入 sim/`。

#### 第 2 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| reviewer：C4 的 `guest_sh_exists` 只打印不判定 ⇒ 子断言无可达 FAIL | ✅已修 | C4 片段在模块 realpath / `GUEST_SH_SRC` realpath 不符或文件缺失时 `sys.exit(1)`；新增 C4a/C4b 自注入（`cp` 备份 + md5）与 `--no-inject` 开关 | 绿跑 rc=0（checked=13 fails=0）；外部注入 `GUEST_SH_SRC→guest_sh_MISSING.c` 后 `run.sh run8 --no-inject` rc=1 且 `[FAIL] c4-engine-import`；`cp` 还原 md5 `1cb6579d…` 后 rc=0 |
| reviewer（非阻断）：C7 只门控 rc，被 SKIP 也能绿 | ✅已修 | 追加日志断言：必须存在 `user-gem5/embench-crc32/rc: expected='0' actual='0'` | `run.sh run7 --gem5` 的 c7 `rc-line=present`、rc=0 |

判决：无未修 finding，任务保持「待验收」。
