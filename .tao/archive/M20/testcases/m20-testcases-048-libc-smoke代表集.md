# m20-testcases-048: check-tset-libc-smoke 代表集逻辑失效收口（ISS-m20-034）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（与 `m20-testcases-047` 已合入无冲突；不触碰 `components/**`）
**可并行分片**：否（单文件单点；独立 worktree 即可）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min；收口验证 + 注入 + 关 issue）
**状态**：已验证
**执行环境**：本地（qemu-dadao 用户态 + libc-test 语料）

## 背景（ISS-m20-034，P2）

`check-tset-libc-smoke` 的「代表集」逻辑失效：原 `tests/ee-user/run_libc_test_smoke_user.py:33` `DRIVER` 指向不存在的 `run_libc_test_user_suite.py`，`:36` 的 `import run_libc_test_user_suite as driver` 经 `sys.path` 命中 `tools/testcases/` 下薄 wrapper（import 期 `runpy.run_path` ⇒ `SystemExit`），`main()` 的 `select()` 代表集断言与 `--filter` 转发**从未执行** ⇒ 门控名为「代表集」实际跑全量 337 例且无过滤。

**现状（须核实并收口）**：`m20-integ-008` 已把 `DRIVER` 改为 `tests/ee-user/run_libc_test_user.py` + `importlib.util` 显式加载（不触发 `__main__`），但 issue 未关闭、且未单独立「选错集合 ⇒ 红」的注入证据。本件起手先核实现码是否已修复（`--list` 应 `类别数 5 / 代表数 5`、非 337），再补齐可达 FAIL 注入并关闭 issue。

## 范围

1. 核实 `DRIVER` 指向真实实现 `run_libc_test_user.py`、`importlib` 显式加载（不触发 `__main__`）；若仍指向 wrapper/非存在文件则修复（改 `DRIVER` + importlib）。
2. 端到端验证：`--list` 代表数 = 类别数（5，非 337）；`--filter` 转发生效（实际只跑 5 例，driver 报告 `--filter run (pilot); counts are a subset`）。
3. 给可达 FAIL：把 `DRIVER` 回退到非存在文件（或 `select` 改为选全部）⇒ 红（`SystemExit` / 代表数=337）；`cp`+md5 还原 ⇒ 绿。
4. 关闭 `ISS-m20-034`（`status: closed`、`closed_in: M20`、`resolved_by: m20-testcases-048`）。

## 验收

1. `make check-tset-libc-smoke` rc=0，且日志「类别数 5 / 代表数 5」（非 337）、`--filter` 生效。
2. 注入红/还原绿贴真实 rc；`cp`+md5 对账。
3. `check_issues` rc=0（034 已关）；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-testcases-048`）；只改 `tests/ee-user/run_libc_test_smoke_user.py`（如需要）+ issue 台账 + 本任务书；不碰 driver 语义/期望值/分类器；`cp`+md5 还原；不提交 git；证据脚本固定名 `run.sh`；新 issue 号段 `ISS-m20-640`–`649`（派单口径）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 15/15 检查 PASS，rc=0；`make check-tset-libc-smoke` rc=0；`check_issues.py` rc=0。
**修改文件**：`tests/ee-user/run_libc_test_smoke_user.py`（+3 行：代表数=类别数断言）；`.tao/knowledge/issues-m20.yaml`（034 关闭）；`manifests/issues-counts.lock.toml`（m20 open 40→39 / closed 98→99）。
**验收结果**：008 修复已实测到位（`DRIVER=run_libc_test_user.py` + importlib）：`--list` 现场为「发现用例 337 / 结构排除 30 / 类别数 5 / 代表数 5」，5 行代表=5 个类别（非 337）。门控日志 `转发: --filter ^(api/main|functional/clock_gettime|math/ilogb|musl/pleval|regression/iswspace-null)$`、`note: --filter run (pilot); counts are a subset`、实跑 `[n/5]` 共 5 例全 PASS。注入A（DRIVER→不存在）rc=1（FileNotFoundError）；注入B（select 返回全量 337）rc=1（`代表数与类别数不等: 代表 337 / 类别 5`）；两次均 `cp`+md5 还原（b4e78a13…）后 `--list` 与门控回绿。`check_issues`：75 open / 106 closed，rc=0。
**新发现/坑**：原 wrapper 只断言「类别全覆盖/无重复/census」，选全量 337 时这些断言全过（门控照样绿）——这就是缺「可达 FAIL」的原因；新增「代表数==类别数」后才使全量/错集合注入可达红色。注入 A 的失败形态是 import 期 `FileNotFoundError`（`spec_from_file_location` 不校验存在，`exec_module` 才抛），非 `SystemExit`。
**遗留问题**：无（第 1 轮阻断项 `check-knowledge-refs` 已修 rc=0；非阻断项证据脚本 `--filter` 硬锚已按现场派生改修）。wrapper docstring 仍称历史名 `run_libc_test_user_suite.py`，未顺手改（有意保留，非阻断）。
**复核**：第 2 轮 Accepted（2026-12-03；15/15、check-knowledge-refs rc=0、注入可达 FAIL）

## 审阅记录

### 第 1 轮 reviewer 验收

- **重跑（仓库根执行运行期证据目录内的 `run.sh`）**：15/15 `CHECK PASS`、`run.sh: PASS` rc=0（含两次 `make check-tset-libc-smoke` rc=0、注入 A/B 各红一次、还原后回绿）。
- **主工作树拒绝**：同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`，rc=2。
- **现场计数**：`--list` ⇒ `发现用例 337 / 结构排除 30 / 类别数 5 / 代表数 5`，5 行代表 = 5 类（非 337）；门控日志 `转发: --filter ^(api/main|…|regression/iswspace-null)$`、`note: --filter run (pilot); counts are a subset`、`[1/5]…[5/5] PASS` 共 5 例；`DRIVER=run_libc_test_user.py` + `importlib.util.spec_from_file_location` 静态核实到位。
- **独立注入（本人 `cp`+md5，不采信自审）**：① `select` 返回全量 ⇒ rc=1 `代表数与类别数不等: 代表 337 / 类别 5`；② 同一注入下再删掉新增 3 行断言 ⇒ rc=0（证明旧断言对全量选集恒绿，新断言才是可达 FAIL 的来源）；③ `DRIVER`→不存在 ⇒ rc=1 `FileNotFoundError`；三次均 `cp`+md5 还原至 `b4e78a13…` 后 `--list` rc=0。
- **门控**：`make check-tset-libc-smoke` rc=0（日志「类别数 5 / 代表数 5」）；`python3 tools/infra/check_issues.py` rc=0（75 open/106 closed，034 = closed + `closed_in: M20` + `resolved_by` 非空）；计数锁现场核：m20 open 39 / closed 99 / total 138 与 `manifests/issues-counts.lock.toml` 一致（`check_issues` 默认 `--expect` 读该锁）。
- **范围**：`git status -uall` 仅 4 文件（smoke wrapper / issues 台账 / 计数锁 / 本任务书），`spec/`、`.tao/contracts/`、`components/**` 0 改动；`git log master..HEAD` 为空（未提交 git）；注入前后 4 文件 md5 与开工快照逐行相同。
- **阻断（须改）**：`make check-knowledge-refs` **rc=2**，`结果: FAIL (1 具体 .work/** 引用不可复现)` —— 指向本任务书完成区「测试结果」里写死的运行期证据路径（HEAD 版该行无此引用，系本次写入）。违反「任务书不写运行期路径」硬规则并使 L1 `make check` 变红。**改法**：该处改为「运行期证据目录内的 `run.sh`」（参照 m20-testcases-005 措辞），改后重跑 `make check-knowledge-refs` ⇒ rc=0；本轮审阅记录亦不含具体运行期路径。
- **非阻断 finding**：证据脚本「转发 --filter」项 grep 硬锚 `^(api/main|`，若 api 类代表变更会误红（各项计数本身均现场派生，非恒真）。
- **判决：Needs Revision** —— 仅上述 1 项门控红；计数/注入/门控/范围四类其余全部达标。

### 第 1 轮 engineer 自审

- 逐行审 `run_libc_test_smoke_user.py` 改动：新断言位于 coverage 断言之后、逐类 id 校验之前；`corpus_categories` 由 case.sources 路径独立派生，`selected` 由 cid 派生，二者口径不同源，断言非恒真（注入 B 实测 337/5 触发）。
- 证据脚本：每条断言均有可达 FAIL（注入 A/B 已实测红）；计数全部现场派生（类别/代表/发现/行数/实跑数），无写死；`run.sh` 头按 `git rev-parse` 取根并拒绝主工作树；注入用 `cp`+md5 还原，未用 git 还原。
- 判决：改动最小（仅 1 处 3 行断言）+ 台账字段，无未修 finding。

### 第 2 轮 reviewer 验收

- **阻断复验**：任务书全文仅剩 `.work/**` 通配形引用（第 1 轮记录内），无具体运行期路径；本人重跑 `make check-knowledge-refs` ⇒ `结果: PASS (0 具体 .work/** 引用; 0 悬空)`，**rc=0**（上轮 rc=2 已清）。
- **证据脚本**：`grep -c "api/main"` = **0**，「转发 --filter」改为现场派生（`|` 计数 +1，判 `1 ≤ alternatives ≤ N_SEL`，行缺失即 FAIL，可达）；重跑运行期证据目录内 `run.sh` ⇒ **15/15 `CHECK PASS`、`run.sh: PASS`，rc=0**（含注入 A/B 各红一次 + `cp`+md5 还原回 `b4e78a13…`）。
- **门控**：本人单独重跑 `make check-tset-libc-smoke` ⇒ `类别数 5 / 代表数 5`、`结构断言: PASS`、`check-tset-libc-smoke: PASS`，**rc=0**。
- **范围/还原**：`git status -uall` 仍恰 4 文件、3 文件 md5 与前两轮一致；未提交 git；未用 `git checkout/restore/stash`、未 `pkill`。
- **判决：Accepted** —— 上轮唯一阻断项已修且我方重跑全绿；四项只核项逐条达标（第 1 轮其余结论维持不变）。
