# m23-sdd-005: 修复 `check_contract_spec_facts --self-test` 18/19

**模块**：sdd
**项目里程碑**：M23
**依赖**：`m23-sdd-004`（同改 `sdd/tools/check_contract_spec_facts.py`，须先合入）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**依据**：`m23-sdd-003` 审计/验收发现；属 `m23-hdl-001` 改目录后既有基线红

## 背景

`sdd/tools/check_contract_spec_facts.py --self-test` 当前 **18/19**：唯一失败用例为 `--strict 忽略豁免 ⇒ rc=1`（实测 rc 不为 1）。该脚本的 `CODE_EXEMPTIONS` 仍登记 `sim/gem5/patches/src/arch/dadao/exec/b6.cc.patch`（`ISS-m20-048`），文件存在，但 `--strict` 用例的夹具/判定链路失效（需现场定位是夹具树扫描范围、豁免匹配条件还是 `--strict` 传播逻辑）。

## 目标

1. 查清 18/19 的根因（不以改期望值掩盖），修复脚本或自检夹具，使 **`--self-test` 19/19 rc=0**；若根因是 `CODE_EXEMPTIONS` 已过期（对应行为已落地、豁免该删），按脚本自带 STALE 提示口径删除并说明依据。
2. 保持直接调用（真实树）rc/输出语义与修复前一致，不改其它门控判据。
3. 若顺带发现 `CODE_EXEMPTIONS` 指向的旧 `components/` 类路径，如实记录并修到当前路径。

## 验收标准（逐条贴真实 rc/输出）

1. `python3 sdd/tools/check_contract_spec_facts.py --self-test` rc=0、19/19。
2. 真实树 `python3 sdd/tools/check_contract_spec_facts.py` rc=0；`--strict` 的真实树行为如实贴出。
3. `make check`、`check-dirs`、`check-knowledge-refs`、`check-comment-refs`、`check-task-number-refs` rc=0（环境红按基线错误集逐行 diff 证明）。
4. 注入：恢复修复前缺陷（如夹具/匹配回退）⇒ 自检回到 18/19 rc=1；还原后回绿。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `sdd/tools/check_contract_spec_facts.py` 与其自检夹具/本任务书；不改 `sdd/contracts`/`sdd/spec`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sdd-005/`。

## 完成区

**测试结果**：`--self-test` 19/19 rc=0；证据脚本（运行期证据目录内的 `run.sh`）11/11 PASS rc=0；失败原因：无。
**修改文件**：`sdd/tools/check_contract_spec_facts.py`；本任务书。
**验收结果**：根因＝`m23-sim-001` 把 gem5/qemu 补丁迁到 `sim/` 时 `CODE_ROOTS`/`COMPONENT_TREE_PREFIXES`/`_copy_tree_files` 未同步加 `sim`，A9 不扫 `sim/`，豁免夹具未进扫描；非严格用例借 STALE 文案里的 `ISS-m20-048` 假过，`--strict` 得 rc=0。且 `b6.cc.patch` 的 `cfxReserved` 已改派生（`!cfxAllocated`），按 STALE 口径删豁免；顺带修豁免打印引用已删 `task`/`reason` 键的 KeyError。修复后 A9 覆盖 `hdl`/`sim`/`sdd/flow`/`tdd`/`toolchain`（组件树只扫 `*.patch`），真实树直接调用 rc=0（959 文件/行为定义 4/派生 2/无 violation；修复前 727/1/0＋STALE 1 行）；`--strict` 真实树 rc=0（无豁免、无 STALE）；`make check` rc=0；`check-dirs`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs`（`--check`）/`check-manifests-guard` rc=0。
**注入**：回退 `sim` 扫描根并弱化豁免断言 ⇒ `--self-test` 18/19 rc=1；`cp`+md5（`5faa7c69…`）还原 ⇒ 19/19 rc=0；注入阶段用独立 phase 目录。
**新发现/坑**：目录归位（`components`→`hdl`/`sim`/`toolchain`）须同批核对门控扫描面与自检夹具树；豁免记录键被瘦身删掉后打印仍在读旧键，豁免命即 KeyError，旧自检因夹具不在扫描根而未暴露。
**遗留问题**：无（`sim/` 新入扫描暴露的注记性旧值默认仅提示，`--strict-comments` 才判红，未改）。
**合并前置更正**：架构师审计段「merge-base 成立、无需 rebase」与实测不符——master 已前进至 `35f4c2750`（infra-006/tdd-005 合入）；本分支已 `git rebase master`（无冲突），rebase 后复跑 `--self-test` 19/19、`make check` rc=0、`check-knowledge-refs`/`check-task-number-refs` rc=0。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 豁免打印读 `ex['task']`/`ex['reason']`（`m24-infra-002` 已删键） | ✅已修 | 打印改为仅 `ex['issue']`；docstring 同步 | 自检合成豁免条目只带 `path`/`issue` 命中且 rc=0 |
| 自检豁免夹具写入 `sim/` 但扫描根无 `sim`（假过 + `--strict` rc=0） | ✅已修 | `CODE_ROOTS`/组件补丁前缀/排除/`_copy_tree_files` 补 `sim`；夹具走合成豁免条目并断言 `A9 豁免` 且无 `STALE` | `--self-test` 19/19；注入回退 ⇒ 18/19 rc=1 |
| `ISS-m20-048` 豁免已过期（`b6.cc.patch` 已 `!cfxAllocated`） | ✅已修 | 按 STALE 口径清空 `CODE_EXEMPTIONS` | 真实树 `--strict` 无 STALE、rc=0 |
| 扫描面文档/注释与代码同步 | ✅已修 | docstring A9/扫描面、组件前缀注释更新 | `check-comment-refs`/`check-task-number-refs` rc=0 |

判决：无未修 finding，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（worktree 内执行，真实 rc/输出）：
- `python3 sdd/tools/check_contract_spec_facts.py --self-test` ⇒ rc=0，`--self-test: 19/19 符合预期`。
- 真实树直接调用 ⇒ rc=0，`A9 扫描文件 959 个；行为定义 4 条；派生自 X 2 条；注记性提及 61 处`；`结果: PASS`。
- `--strict` ⇒ rc=0，`结果: PASS`，无 STALE。
- `--strict-comments` ⇒ rc=1，`A9 注记性旧值 13 处`（默认仅提示、非门控，本任务未改）。
- `make check` ⇒ rc=0（L1 PASS）。
- `make check-dirs` / `make check-knowledge-refs` / `make check-task-number-refs` / `make check-manifests-guard` ⇒ 均 rc=0。
- `make check-comment-refs`（报告式）⇒ rc=0；`--check` ⇒ rc=1，与基线 `d59343715` 逐行 diff 为空（非本改动引入）。
- 证据脚本 `run.sh` ⇒ 11/11 PASS rc=0；主工作树执行 ⇒ rc=2（拒绝）。

**独立注入**（`cp`+md5 还原，md5 `5faa7c696106ed78a36a059afeebbd89`）：
- ① 移除 `CODE_ROOTS` 的 `sim` ⇒ `--self-test` 17/19 rc=1（豁免命中 + `--strict` 两用例红）；还原 ⇒ 19/19 rc=0。
- ② 豁免匹配要求已删 `task` 键 ⇒ `--self-test` 18/19 rc=1（豁免命中用例红）；还原 ⇒ 19/19 rc=0。
- ③ 恢复过期豁免项 ⇒ 真实树打印 `A9 STALE 豁免未命中：sim/gem5/patches/src/arch/dadao/exec/b6.cc.patch`（rc=0）；还原 ⇒ 无 STALE。
- ④ 注入后重跑 `run.sh` ⇒ FAIL=2 rc=1；还原 ⇒ 11/11 PASS rc=0。

**约束核验**：
- 只改 `sdd/tools/check_contract_spec_facts.py` + 本任务书：变更集 = `d59343715..HEAD` 2 项，`git status` 干净，与完成区「修改文件」逐项一致。
- 无阈值弱化/恒真：diff 仅加 `sim` 扫描根/组件前缀/排除、`CODE_EXEMPTIONS=()`、打印改 `ex['issue']`、自检夹具改合成豁免；无判据改动。
- `CODE_EXEMPTIONS=()` 删除依据成立：`b6.cc.patch:151` `cfxReserved` 返回 `!cfxAllocated(...)`，真实树 `derived` 含该文件。
- A9 对 `sim/` 扫描范围合理：`sim/gem5/`+`sim/qemu/` 仅 `*.patch`（118+72），`sim/tests`+`sim/tools` 全扫（5+35），上游源树不在 `sim/`，无漏扫仓库补丁。
- 完成区 ≤30 行、无运行期路径：6 行，仅「运行期证据目录内的 run.sh」措辞。

**finding**（非阻断）：
- 架构师提交审计「rebase：`git merge-base --is-ancestor master HEAD` 成立」与实测不符：master=`37cede72a` 非 HEAD=`43921f34c` 祖先（rc=1），合并前需 rebase。属合并前置，不影响本任务验收。

**判决**：Accepted。

#### 提交审计（architect）
- 档位：WIP（reviewer 未 Accepted）；提交号 `422111275340523d34495bb795cde80486b0ad75`（`WIP: m23-sdd-005 修复 contract-spec-facts 自检 18/19`）。
- 对账：`git status -uall --short` = 2 项（`sdd/tools/check_contract_spec_facts.py` + 本任务书），与完成区「修改文件」逐项一致；无越界/漏提/游离清单。
- diff 核验：A9 扫 `sim/` 仅组件树 `sim/{gem5,qemu}/` 限定 `*.patch`（`sim/tests`/`sim/tools` 非组件树全扫；上游源树在 `.work/source/` 不在 `sim/`，不涉扫）；`CODE_EXEMPTIONS=()` 删除依据成立——`b6.cc.patch` 的 `cfxReserved` 已 `return !cfxAllocated(...)`（派生），恢复豁免项 ⇒ 真实树打印 STALE 未命中（rc 仍 0）；豁免打印改只用 `issue` 键（旧 `task`/`reason` 键已删，否则命中即 KeyError）；无其它逻辑/阈值改动。
- 独立重跑：`--self-test` 19/19 rc=0；真实树 rc=0（959 文件/行为定义 4/派生 2/豁免 0/无法核验 0/STALE 0）；`--strict` rc=0；`--strict-comments` rc=1（13 处注记性旧值，默认仅提示、非门控，本任务未改，如实贴）；`make check` rc=0（L1 PASS）；`check-dirs`/`check-knowledge-refs`/`check-task-number-refs --check`/`check-manifests-guard` rc=0；`check-comment-refs --check` rc=1（报告式、不入 L1，193+ 文件 §N 引用为基线，非本改动引入）。
- 自检可真失败核验（本人独立注入，`cp`+md5 还原）：① 回退 `CODE_ROOTS` 移除 `sim` ⇒ `--self-test` 17/19 rc=1（豁免命中 + --strict 两用例红）；② `CODE_EXEMPTIONS` 恢复过期项 ⇒ 真实树打印 STALE。还原 md5 `5faa7c696106ed78a36a059afeebbd89` 一致 ⇒ 19/19 rc=0。
- rebase：`git merge-base --is-ancestor master HEAD` 成立（基线 `d59343715` 未过期），无需 rebase。
