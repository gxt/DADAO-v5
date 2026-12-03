# m20-testcases-049: futex 证据脚本注入阶段独立 phase 目录（ISS-m20-161）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（只改 `.opencode/agents/` 规则 + 示例脚本，不触碰 `components/**`/`tests/**` 生产代码）
**可并行分片**：否（单点规则 + 一份示例；独立 worktree 即可）
**预估**：0.5–1 h
**档位**：小改（复核 ≤20 min；规则两句 + 可达 FAIL 演示）
**状态**：已验证
**执行环境**：本地（规则改动 + 最小示例脚本，无需引擎/构建）

## 背景（ISS-m20-161，P3）

`m20-testcases-035` 的证据脚本 `run.sh`（futex EFAULT 探针）注入阶段（`--inject`）**复用**默认段的 `runN` tag/目录，把默认段 driver 日志覆盖。复核实测：默认段 `ISS-m20-004 runtime` 红一次（run2 `driver rc=1`），随后同 tag 的注入阶段把现场覆盖，只剩注入后的 20/20 日志——默认段失败**无从定位**。这是证据脚本结构的通病，不是单一脚本的一次性疏漏：规则层没有「注入阶段必须独立 phase 目录」的约束。

## 范围

1. `.opencode/agents/engineer.md`「证据脚本与还原纪律」的「一键证据脚本」条（现 L91）追加一条：**注入阶段（`--inject`/自检反例）必须用独立 phase 目录或 tag（如 `<默认段>/runN` 与 `<注入段>-inj/runN`，或 `futex/runN` 与 `futex-inj/runN`），不得复用默认段 tag/目录**；目的写清：保证默认段失败现场（driver 日志/断言行/退出码）在注入阶段跑完后仍可定位。措辞与 L93「仓库根按 cwd 推、遇主工作树拒绝」同级、一行式。
2. `.opencode/agents/reviewer.md`「证据脚本审核与独立注入」段（现 L96 起）同步一条：审核时核「注入阶段是否复用默认段 tag/目录」，复用即 Needs Revision（要求分 phase 目录）。
3. 可达 FAIL 演示（本任务自己的证据 `run.sh`，运行期证据目录内固定名）：构造一个最小两阶段示例——默认段故意写一个失败现场（红）→ 注入阶段跑——断言**默认段的失败现场在注入阶段跑完后仍存在且可定位**（新行为：分目录 ⇒ 现场保留 ⇒ PASS）；反向注入（把注入阶段目录改回与默认段同 tag ⇒ 现场被覆盖）⇒ 现场缺失 ⇒ FAIL；`cp`+md5 还原 ⇒ 回绿。

## 验收

1. `grep -n '注入阶段' .opencode/agents/engineer.md .opencode/agents/reviewer.md` 命中新增两句；措辞与既有条目风格一致（一行式、给出反例形态 `futex-inj/runN`）。
2. 证据 `run.sh` 含「默认段失败现场在注入阶段后仍可定位」断言，且该断言**有可达 FAIL**：把注入目录改回复用默认段 tag ⇒ 现场缺失、判 FAIL（贴真实 rc）；`cp`+md5 还原 ⇒ 现场可定位、回绿。
3. 不改任何生产代码 / `spec/` / 契约 / `components/**`；`git status -uall` 只含 `.opencode/agents/{engineer,reviewer}.md` + 本任务书。

## 约束

独立 worktree（分支 `m20-testcases-049`）；只改 `.opencode/agents/engineer.md`、`.opencode/agents/reviewer.md` + 本任务书；不提交 git；还原一律 `cp`+md5；证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期路径；新 issue 号段 `ISS-m20-522`–`529`（派单口径）。

## 完成区

**测试结果**：通过 6/6（默认段 3 项 + `--inject` 3 项）；失败原因：无
**修改文件**：
- `.opencode/agents/engineer.md`（新增「注入阶段独立 phase 目录」条）
- `.opencode/agents/reviewer.md`（新增「注入阶段目录核验」条）
- 本任务书；运行期证据目录内固定名 `run.sh`（非入库）
**验收结果**：
- `bash <运行期证据目录>/run.sh` rc=0：engineer 4 短语 / reviewer 3 短语；两阶段 demo 默认段失败现场保留（futex/run2 rc=1 + `[FAIL]` 行，注入段写 futex-inj/run2）
- `bash <运行期证据目录>/run.sh --inject` rc=0：规则删除注入 ⇒ red_rc=1、`cp`+md5 还原 ⇒ green_rc=0；反向注入把 `INJ_PHASE` 改回 `futex` ⇒ 默认段现场被覆盖（rc=0、fail_lines=0）⇒ red_rc=1，还原后 green_rc=0
- 主工作树执行 ⇒ rc=2 拒绝
- `make check-run-artifacts` / `make check-knowledge-refs` / `git diff --check` rc=0
- `git status -uall` 仅两规则文件 + 本任务书
**新发现/坑**：注入阶段复用默认 tag 的根因在规则层缺约束，非单脚本疏漏；证据脚本自注入 `run.sh` 时须 `cp` 备份 + md5 对账，并以 `bash <path>` 子进程运行（父进程 fd 指向旧 inode，`sed -i` 换 inode 不影响父进程）。
**遗留问题**：无
**复核**：第 1 轮 Accepted（2026-12-03；PASS=3/6、独立注入两路红/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审

- 审查文件：`.opencode/agents/engineer.md`、`.opencode/agents/reviewer.md`、运行期证据脚本。
- 逻辑：demo 两支结果可达且不同（分目录 ⇒ 现场在 rc=1/fail_lines=1；同 tag ⇒ 覆盖 ⇒ rc=0/fail_lines=0），非恒真。
- 防造假：规则 grep、反向注入 changed=1、md5 还原均实跑，输出见完成区。
- 设计：两条规则一行式，与既有条目同级；未触碰生产代码/`spec/`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 无 | — | — | — |

### 第 1 轮 reviewer 验收

- 分析文件：两规则文件 diff、任务书、运行期证据目录内 `run.sh`（144 行，逐条核断言均有可达 FAIL，无恒真/同源自比）。
- 规则核验：`grep -n '注入阶段'` 两文件各命中 1 行（engineer L92「必须…独立 phase 目录或 tag…不得复用默认段」+ 反例 `futex-inj/runN`；reviewer L101「复用 ⇒ Needs Revision」），与既有条目同级一行式。
- 重跑 `bash <运行期证据目录>/run.sh`：`PASS=3 FAIL=0 rc=0`；`--inject`：`PASS=6 FAIL=0 rc=0`（三项 `changed=1 red_rc=1 restored=1 green_rc=0`）。
- 重跑证据（贴真实输出）：默认段 `rc=1 + [FAIL]` 行、注入段写 `futex-inj/run2`，`default scene after injection rc=1 fail_lines=1`；反向注入（`INJ_PHASE` 改回 `futex`）红日志 `rc=0 fail_lines=0 … phase-demo rc=1`；`cp`+md5 还原后 `phase-demo rc=0`。
- 独立注入 1：`sed -i '/注入阶段独立 phase 目录/d' engineer.md` ⇒ `phrases=0`、`[FAIL]`、`inj_rc=1`；`cp` 还原 md5=`6593cb85…` 相等 ⇒ `rc=0`。
- 独立注入 2：`sed -i 's/^INJ_PHASE="futex-inj"/INJ_PHASE="futex"/' run.sh` ⇒ `phase-demo rc=1`；`cp` 还原 md5=`dce4dff9…` 相等 ⇒ `rc=0`。
- 主工作树执行 ⇒ `refusing to run in the main worktree` `rc=2`。
- 门控：`make check-run-artifacts` `rc=0`（`PASS`，3399 行输出）；`make check-knowledge-refs` `rc=0`（`0 悬空`）；`git diff --check` `rc=0`。
- 范围：`git status --porcelain -uall` 仅两规则文件 + 本任务书；无代码/测试/spec 改动；未用 `pkill`/`git checkout`/`restore`/`stash`；未提交 git。
- 快照对账：验收前后三文件 md5 一致（`6593cb85…` / `599b99ba…` / `b749e205…`），无 `.preinject` 残留。
- 判决：**Accepted**
