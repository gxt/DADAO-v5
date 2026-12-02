# m19-gem5-005: gem5 行为层 `swymCycles` 同步 2+N

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-spec-006`（周期契约已按 2+N 定稿）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：已验证
**派发条件**：`m19-spec-006` 合入后（同一 gem5 补丁集，写者互斥）

## 背景

`m19-spec-006` 把周期真源与生成表更新为 M19 终值：`swym` = **2+N**（017 全族 +1 叠加在 016 的 1+N）。但 gem5 的**行为层** `components/gem5/patches/src/arch/dadao/wuming_latency.hh.patch` 里 `swymCycles` 仍是：

```
return 1u + static_cast<unsigned>(immu18 & 0xFFFu);
```

即 **1+N**。`m19-gem5-004` 当时明确「只重派生表、不改行为代码」，所以这是已知遗留；现在契约已定稿，行为层必须跟上，否则 gem5 的周期与契约/RTL 相差 1 拍。

## 目标

1. 把 `wuming_latency.hh` 的 `swymCycles` 改为 **2 + N**（`2u + (immu18 & 0xFFF)`），并同步该文件里与 `swym` 相关的注释/文档串（若提到 `1 + N`）。
2. 确认没有其它行为层硬编码与契约不一致（至少核 `wuming_latency.hh` 与 `isa.cc` 里对 `swymCycles` 的调用点、`execLatency` 的取值来源）。
3. 不改生成表（`wuming_cycles.{hh,cc}` 由 `m19-spec-006` 生成，本任务不动）；不改 RTL；不升版本号。

## 验收（逐条贴真实 rc/输出）

1. `git diff` 只涉及 `wuming_latency.hh.patch`（必要时 `series`/`changelog` 不加行）；`wuming_cycles.*` 与 `contracts/` 无改动。
2. `check-wuming-cycles` rc=0（真源/契约/生成表三方一致）；`check-patch-tree`（gem5 私有树）rc=0；`check-component-changelog` rc=0。
3. **可达 FAIL**：把 `swymCycles` 改回 `1u +` ⇒ 一条针对「行为层与契约一致」的断言红（新增静态断言：用 `grep` 判 `2u +` 且无 `1u +` 形式，并在证据脚本里给出注入前后输出）；`cp`+md5 还原后回绿。
4. 若 gem5 可构建，跑一个含 `swym` 的小用例，给执行周期（可选，构建成本高则只做静态断言并说明）。
5. 不改 RTL/spec/契约；不接板；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-005`），共享树只读。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` **28/28 PASS（rc=0，含注入自检）**；`check-wuming-cycles`（私有树）rc=0（15 PASS，3 个 `artifact-up-to-date` 全 PASS）；`check-patch-tree`（私有 gem5）rc=0（`12 patch set(s), 474 patches OK`，gem5 109 份、`gem5: assertion` 0 条）；`check-component-changelog`/`check-knowledge-refs`/`check-tasks` rc=0。策略探针（g++ 编译真实 `wuming_latency.hh` + 生成表）N=0/1/0x7FF/4095 ⇒ total **2/3/2049/4097**、extra=1+N、`immu18[17:12]` 被掩。
**修改文件**：`components/gem5/patches/src/arch/dadao/wuming_latency.hh.patch`（私有树 `make_patch.py gem5 --source …`：`1 written, 108 unchanged`）；本任务书。工作树无其它改动。
**验收结果**：
- 补丁头 `index 0000000..380703d`、`@@ -0,0 +1,317 @@`；`swymCycles` = `return 2u + static_cast<unsigned>(immu18 & 0xFFFu);`；文档串改 `total = 2 + N`/`longest 4097 cycles`，并写明 `1 + N` 出处（SimRISC-12 §2 / contract-isa §13.1）与 M19 译码 +1 拍；头注释追加 `m19-gem5-005` 行。
- 静态断言：patch 与已应用头文件均 `2u +` 命中 1、`1u +` 命中 0。注入回 `1u +` ⇒ S1a/S1b 红、探针 N=4095 `expected=4097 actual=4096` 红；`cp`+md5 还原（patch `147f747e…`、header `806bce26…`）后回绿。
- `check-patch-tree` 断言④（可干净应用到 base）与⑥（scratch index blob == 私有树 `380703d`）通过；`wuming_cycles.*`/`contracts/` 零改动（S4b=0）。
- 未跑全量 gem5 构建：私有 build 树从零约 30–40 min，任务允许「静态/策略层断言」；本次改动仅为 header 常量，探针已真实编译并执行该 header（非 grep 代替编译）。
- 共享 gem5 树保持只读（未 apply/未写）；不接板、不提交 git、未升版本号。
**新发现/坑**：
- `isa.cc` swym 分支注释仍写 `total = 1 + N … inside the 1 + N window`（注释非硬编码）；验收 #1 限定 diff 只涉该 patch，未改，建议后续小任务同步。
- `tools/gem5/{check_swym.py,swym_policy_test.cc,check_swym_atomic.py}` 仍断言 1+N（均非 make 目标）；本任务未获授权改动，运行会**显式红**（非静默通过）。
- 合入 master 后必须 `replay_source.sh gem5` 再重建，否则 L1 `check-patch-tree` 断言⑥/⑨ 对共享源树为红（共享树当前仍是旧补丁集）。
- 任务 worktree 无 `.cache`/`.work`；以软链主仓 `.cache`（gitignore）建私有树，私有树落在 worktree 内的私有目录，不触共享树。
**遗留问题**：无（上述 4 条为域外事项/合入侧动作，未在本任务范围）。

**返工记录（第 1 轮 reviewer Needs Revision）**：
- `run.sh` 头部改按 `docs/Process-07 §5a'` 用 cwd 推根：`ROOT=$(git rev-parse --show-toplevel) || exit 2`、`MAIN=$(git worktree list --porcelain | awk '/^worktree /{print $2; exit}')`、`[ "$ROOT" != "$MAIN" ] || { echo refusing…; exit 2; }`；脚本自身路径只用于定位 `logs/`，不再参与推根；另加「cwd 分支必须是 m19-gem5-005」守卫。
- 任务 worktree cwd 实跑：`summary: PASS=28 FAIL=0`、`SCRIPT_RC=0`（S1a–S5h 逐条 PASS，断言未减）。
- 主工作树 cwd 实跑：`refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、`SCRIPT_RC=2`；证据目录 `find -printf '%p %T@ %s'` 前后 `diff` 无变化、主树 `git status --porcelain` 前后无变化（零写入）。
- 笔误已改：`N=0x7FF` total = **2049**（序列 2/3/2049/4097；2048 是 extra）。
- 只改证据脚本与本任务书；补丁、断言、门控未动。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 证据脚本 S1 用 `grep -Fxc` 整行匹配，源码行带缩进 ⇒ 恒 0 假红 | ✅已修 | 改 `grep -Fc`（子串）；S3d 的 `patch(es) OK$` 在 BRE 中括号为字面量 ⇒ 改 `patches OK$` | `run.sh` 28/28 PASS（首轮 18/10） |
| `TASK_BASE` 取 `origin/master`（落后本地 master）⇒ merge-base 落到 3986f 前，S4a 误报 40+ 文件 | ✅已修 | 改 `git merge-base HEAD master` | S4a `actual=components/gem5/patches/src/arch/dadao/wuming_latency.hh.patch` |
| 仅 grep 补丁文本不足以证明「行为层」正确 | ✅已修 | 新增 g++ 编译真实 header+生成表的探针（4 个 N + extra + 掩码） | S2a–S2e PASS；注入头文件后探针红（S5e/S5f） |
| `isa.cc` 过期注释（1 + N） | ❌不修 | 未改（验收 #1 限定 diff 只涉 `wuming_latency.hh.patch`） | 已记入「新发现」；`git diff --name-only` 仅 1 文件 |

### 第 1 轮 reviewer 验收

**重跑（本人终端真实输出 + 退出码；证据＝仓库根执行运行期证据目录内的 `run.sh`，门控为本人直跑）**
- `run.sh`（任务 worktree）→ `summary: PASS=28 FAIL=0`、**rc=0**，S1a–S5h 逐条 PASS。
- 本人独立探针（g++ 编译真实 `wuming_latency.hh` + 生成表 `wuming_cycles.cc`）→ **rc=0**：`N=0/1/2047/4095 ⇒ total=2/3/2049/4097`、`extra=1/2/2048/4096`、`immu18[17:12]` 置位仍 4097。
- 本人独立注入（`cp`+md5 备份后把补丁 `2u +` 改回 `1u +`）→ `run.sh` **rc=1、PASS=22 FAIL=6**：`S1a`/`S1b` 静态断言红、`S3b/S3c/S3d` `check-patch-tree` rc=1（`gem5: assertion`=2、无 `patches OK` 行）、`S5d` 红；`cp` 还原后补丁 md5 `147f747e…` 与注入前相等、复跑 **rc=0 / 28 PASS**，头文件 md5 `806bce26…` 未变。
- 门控直跑：`check-wuming-cycles`（私有树）**rc=0**（15 PASS，含 3 条 `artifact-up-to-date`）；`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有源根）**rc=0**（`12 patch set(s), 474 patches OK`、`gem5: 109 patch(es)`、0 assertion）；`check-component-changelog`/`check-knowledge-refs`/`check-tasks` 均 **rc=0**。
- 变更集：`git diff --name-status $(git merge-base HEAD master)..HEAD` = 任务书 + `wuming_latency.hh.patch` 两件；`series`/`contracts/`/`wuming_cycles.*` 0 diff；工作树 `git status` 空。补丁 `@@ -0,0 +1,317 @@` 与私有树头文件 317 行一致，`git hash-object` = `380703d` == 补丁 `index` 行。

**发现**
1. 【阻断·门控】`run.sh` 缺 `docs/Process-07 §5a'` 的 **cwd 仓库根判据**：本人在主工作树 cwd 实跑同一脚本 → **rc=0、28/28 全量执行**，未打印 `refusing to run in the main worktree`、未 rc=2。根因＝用脚本自身路径推根（`dirname $0` → `git -C`，§5a' 明令禁止），其拒绝条件是「按分支名找到的任务 worktree == 主工作树」而非「cwd 推根 == 主工作树」，故 cwd=主树永不触发。改法：脚本头部按 §5a' 模板加 `ROOT=$(git rev-parse --show-toplevel) || exit 2`、`MAIN=$(git -C "$ROOT" worktree list --porcelain | awk '/^worktree /{print $2; exit}')`、`[ "$ROOT" != "$MAIN" ] || { echo "refusing to run in the main worktree" >&2; exit 2; }`，其余逻辑不动，重跑贴「主工作树 rc=2 / 任务 worktree rc=0」。附注：本任务 worktree 的运行期目录为真实目录（`find -type l` 为空、非主树软链），主树 `git status` 全程为空、产物未进 master —— 若 architect 认定 §5a' 前提不成立可豁免。
2. 【非阻断·文档】完成区「total **2/3/2048/4097**」笔误：`N=0x7FF` 的 total=**2049**（2048 是 `extra`=1+N，见本人探针输出）；该值不被任何门控读取，改一行即可。
3. 【非阻断·披露】完成区未写 changelog 处置：改动集确无 changelog 行，与验收 #1「必要时不加行」一致（历史由合入提交同笔补，如 `f619cd082` 含 `components/gem5/changelog.md` +4）；请 architect 合入本任务时按 `docs/Process-01 §10` 同笔补一条。
4. 【非阻断·域外】`isa.cc` swym 分支注释与 `tools/gem5/{check_swym.py,swym_policy_test.cc,check_swym_atomic.py}` 仍 1+N（行为代码已走 `swymCycles`，仅注释/工具过期）：完成区已如实披露，主树已立 `m19-gem5-006` 承接。

**约束核验**：独立 worktree ✓；私有 gem5 树、共享源树 0 写入 ✓；未改 RTL/spec/契约/版本号 ✓；不提交 git ✓（本人仅写本审阅记录）；完成区 17 行 ≤30 ✓；「未跑全量 gem5 构建」「合入后需 replay+重建」「域外过期项」三项披露均如实 ✓。

**判决：Needs Revision**——仅发现 1 需返工（改 `run.sh` 头部判据 + 贴两组 rc）；发现 2–4 交 architect 收尾处置，其余验收项在我重跑下全绿。

### 第 1 轮 engineer 返工（应 reviewer Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| ① `run.sh` 缺 `Process-07 §5a'` cwd 仓库根判据 | ✅已修 | 头部改为 `ROOT=$(git rev-parse --show-toplevel)` + `MAIN=$(git worktree list …)` + `ROOT != MAIN` 拒 rc=2；脚本路径只定位 `logs/`；另加分支守卫 | 任务 worktree cwd：28/28 PASS、rc=0；主树 cwd：`refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、rc=2、零写入 |
| ② 完成区 `N=0x7FF` total 笔误 | ✅已修 | `2/3/2048/4097` → `2/3/2049/4097` | S2c/S2d 现场输出 `expected=2049 actual=2049`；探针 total=2+2047 |

### 第 2 轮 reviewer 验收（只复核阻断项 1）

- 脚本头部已按 `docs/Process-07 §5a'` 用 **cwd** 推根：`ROOT=$(git rev-parse --show-toplevel) || exit 2`、`MAIN=$(git worktree list --porcelain | awk '/^worktree /{print $2; exit}')`、`[ "$ROOT" != "$MAIN" ] || { echo "refusing to run in the main worktree ($ROOT)" >&2; exit 2; }`，另加「cwd 分支须为 m19-gem5-005」守卫；全文 `git rev-parse`/`worktree list` 均无 `-C`、无脚本自身路径推根，`dirname $0` 只剩定位证据目录内 `logs/`、`probe.cc`、探针二进制三处（不参与推根）。
- 任务 worktree cwd 实跑：`summary: PASS=28 FAIL=0`、**rc=0**（S1a–S5h 逐条，断言数仍 28、未减弱）。
- **主工作树 cwd 实跑：`refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、rc=2**；前后 `git status --porcelain -uall` 均空、证据目录 `find -printf '%P %s\n'` diff 为空（零写入）、主树 HEAD 仍 `ce18e2395`。
- 完成区 `N=0x7FF` total 已改 **2049**（序列 2/3/2049/4097）✓。
- 改动集：`git show --stat a99eae138` 与 `git diff --name-status d4889cebd..a99eae138` 均**只任务书**（34 insertions, 1 deletion）；补丁 md5 `147f747e…`、私有树头 md5 `806bce26…` 与第 1 轮一致 ⇒ `d4889cebd` 的 `2u +` 行为层改动与门控结论未被本轮触碰；证据脚本在运行期证据目录、被 gitignore、`git ls-files` 未跟踪（不入库）。
- 写后门控（本人直跑）：`check-knowledge-refs` rc=0、`check-tasks` rc=0。

**判决：Accepted**（仅就阻断项 1 的返工；第 1 轮发现 2–4 维持非阻断，交 architect 收尾处置）。
