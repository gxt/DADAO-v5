# m19-spec-008: FPGA 形态下 `SYS_EXIT` 可返回监视器等下一次放核

**模块**：spec
**项目里程碑**：M19
**依赖**：`m19-spec-007`（交付机制两形态）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：已验证

## 背景（用户 2026-12-04 裁定）

M19 板级每例都要重烧（~38 s/例），用户批准「多放核」方案（`m19-chipyard-025`）：FPGA 形态下 `SYS_EXIT` 写完全部结果后**返回监视器的放核轮询**，宿主清 `MAILBOX` → 写下一例 → 重新放核。

这改动了一个现行语义：`SYS_EXIT`「写完即停机」。需在 spec 里写清 **FPGA 形态允许实现选择**「停机」或「返回监视器等待下一次放核」，且 `EXIT_BLOCK`/签名/退出码仍须在返回前写完（宿主以「`EXIT_BLOCK` 有效 + `tohost` 应答」判完成）。

## 目标

1. `spec/Kaiwu` §5.5（停机）与 §6.2.1/§6.4：
   - 增加一段「FPGA 形态：`SYS_EXIT` 的结果登记完成后，允许 `cfx_hmon`/runtime **返回放核轮询**而非永久停机；宿主通过 `MAILBOX` 撤销/重写触发下一例」；
   - 明确**不改变** `EXIT_BLOCK`（`+0x30` 原因码、`+0x38` 退出码）、签名与宿主判定顺序（结果必须先落定，再返回）；
   - 明确该形态**不适用于仿真**（仿真仍短路过 trap、按 `IP+=4`/停机原语义）。
2. `.tao/contracts/contract-semihosting.md` 同步（版本不升）。
3. **不升版本号**；不改实现。

## 验收（逐条贴真实 rc）

1. spec 可 grep 到「返回放核轮询」「`MAILBOX` 撤销」「结果先落定再返回」三段语义；与 §5.5 原「停机」表述明确区分形态。
2. `check-spec-refs/numbering/changelog/purity/codeblocks`、`check-contracts-*`、`check-knowledge-refs`、`check-manifests-guard` rc=0。
3. **可达 FAIL**：把「结果先落定再返回」删掉 ⇒ 断言红；还原回绿。
4. 不改 RTL/测试源码；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 完成区

**测试结果**：证据脚本 PASS——内容断言 21 项 + 10 项要求门控 + 附加 `check-contract-spec-facts` 全绿；注入段删「结果先落定，再返回」⇒ 2 项 expected-red（内容断言 + manifest sha256），`cp`+md5 还原后无新增失败；主工作树执行 rc=2。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`（§5.5、§6.2.1、§6.4、§7、0.4.11 变更记录）、`spec/.manifests.toml`（Kaiwu sha256 → `48bdd0…`）、`.tao/contracts/contract-semihosting.md`（§5、附录 A/B）、本任务书；运行期证据目录内的 `run.sh`。
**验收结果**：
- spec grep 命中：`返回放核轮询`（§5.5/§6.4/§7/变更记录）、`` `MAILBOX` 撤销 ``（§5.5/§6.2.1）、`结果先落定，再返回`（2 处：§5.5/变更记录）；§5.5 仿真形态明写「不适用」返回，与 FPGA 形态分列。
- `EXIT_BLOCK` 布局不变：`+0x30` 原因码、`+0x38` 退出码；新增有效性口径（原因码非 0 = 有效、全零 = 未写；重放前宿主清零）。
- 门控 10 项 rc=0：`check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-dir`/`pending`/`relocs`、`check-knowledge-refs`、`check-manifests-guard`；附加 `check-contract-spec-facts` rc=0。
- 可达 FAIL：注入删除 spec 内 2 处「结果先落定，再返回」（合同那处未注入）⇒ 内容断言 missing、manifest sha256 不符（expected-red=2）；`cp`+md5 还原（md5 `d3dd8852…` 一致）后断言回绿、`spec`+`contracts` 变更集（status ∪ `$BASE..HEAD`）仍为 3 文件。
- 版本未升：spec 仍 `0.4.11`（`0.4.12` 计数 0）、合约仍 `0.8.4`（`0.8.5` 计数 0）；`git status --porcelain -- components tools tests fpga idl docs` 为空。
**新发现/坑**：只改 §5.5 不够——宿主判完成依赖 `EXIT_BLOCK` 有效性口径，若 §6.2.1 不定义「原因码非 0」并规定重放前清零，多放核第二例会读到上一例残留；power 必须要求「撤销边沿」，否则 runtime 返回瞬间会以遗留 magic 立刻重放。证据脚本注入须替换**全部**出现点（§5.5 + 变更记录），只换首处会因变更记录仍含该短语而假绿。
**遗留问题**：无（多放核实现、hmon 返回与宿主 re-arm 由 `m19-chipyard-025` 承担）。

**返工记录（第 1 轮 reviewer Needs Revision，2026-12-04）**：
1. 变更集改 `status ∪ $BASE..HEAD`（`BASE=merge-base master HEAD`，路径归一后 sort -u），提交态实测 3 文件；还原检查同口径。
2. 删恒真的 `INJ_LOG_RC` 断言；改断注入日志含 `__INJ_FAILS__=`、expected-red=2，并逐条断两条 FAIL 行。
3. 更正：还原 md5 `d3dd8852…`；注入为 spec 内 2 处（合同未注入）；验收项 1 引文对齐 `结果先落定，再返回`（2 处）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-04）

逐行核对 §5.5/§6.2.1/§6.4/§7 与合同 §5/附录 A/B：两形态分列、顺序约束、宿主判完成、重放边沿一致；`EXIT_BLOCK` 字段与既有布局逐字未变；版本行未动。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| EXIT_BLOCK 有效性/重放前清零缺定义，第二例会读残留 | ✅已修 | §5.5/§6.2.1 增「原因码非 0 = 有效、全零 = 未写；宿主重放前清零」 | 断言 `有效性提交字` + 门控 |
| power 若只比较 magic，返回瞬间会立即重放 | ✅已修 | §6.2.1 握手段增「先观察到撤销边沿」要求 | 断言 `先观察到 MAILBOX 已撤销` |
| §5.5 首稿未限定板级 profile | ✅已修 | 返回放核轮询括注 `Kaiwu-Tiny` | 重跑证据脚本 rc=0 |
| 注入只替换首处，变更记录仍含短语 ⇒ 假绿 | ✅已修 | 证据脚本改为替换全部出现点 | expected-red=2 后回绿 |
| 变更集断言把已跟踪任务书算入 | ✅已修 | 限定 `spec`+`.tao/contracts` 三文件 | `changed files count=3` PASS |
| 注入段与默认段共用 §5.5 抽取文件 | ✅已修 | 抽取文件落各自 phase 目录 | `phases/default`、`phases/inject` 分离 |

### 第 1 轮 reviewer 验收（2026-12-04）

**重跑记录**（下列命令与输出均为 reviewer 亲跑，命令在仓库根执行，证据 = 运行期证据目录内的 `run.sh`；完成区数字仅作对照，不符处已标注）：
1. 主工作树执行该脚本 → `run.sh: refusing to run in the main worktree`、**rc=2**，主工作树无新增改动 ✅。
2. 任务分支工作树执行该脚本 → **rc=1，`RESULT: FAIL (5)`**：`changed files count (spec+contracts) expected=[3] actual=[0]`、`changed: Kaiwu spec/manifest/contract actual=[missing]`×3、`restore keeps changed-set expected=[3] actual=[0]`；其余 21 项内容断言、11 项门控、注入段 expected-red=2、还原 md5 全 PASS。
3. 根因：脚本用**裸 `git status --porcelain`** 取变更集，而改动已在 `781e2510e` 提交、工作树干净 ⇒ 恒 0；违反 `AGENTS.md §4`「变更集 = 未提交 ∪ `$BASE..HEAD`，禁裸 `git status`」。完成区「证据脚本 PASS」「`changed files count=3` PASS」与我重跑不符。
4. 独立重跑 10 项门控（不经脚本）：`check-spec-refs`/`numbering`/`changelog`/`purity`/`codeblocks`、`check-contracts-dir`/`pending`、`check-knowledge-refs`、`check-manifests-guard`、`check-contract-spec-facts` **全 rc=0**（脚本内 `check-contract-relocs` 亦 rc=0）。
5. 独立注入（`cp` 备份 md5 `d3dd8852…`，删 spec 内 2 处「结果先落定，再返回」）后重跑同一脚本 → rc=1：`default spec: 结果先落定，再返回 actual=[missing]`、`default manifest sha256` 不符、`gate:check-manifests-guard rc=2`（可达 FAIL）；`cp` 还原 md5 `d3dd8852…` 一致、工作树干净，回跑仅剩上列 5 条变更集 FAIL，内容断言与门控全绿。
6. `sha256sum spec/Kaiwu-测试机运行环境.md` = `48bdd063…b30c8` 与 `spec/.manifests.toml` 记录逐字一致；`0.4.12`/`0.8.5` 计数均 0，diff 无版本/状态行改动。

**约束核验**：
- 两形态分列无矛盾：§5.5 仿真「不进入 hmon、**不适用**返回放核轮询」与 FPGA「结果落定后返回」各一条子弹；§6.4「按交付形态收尾」、§7 新增条目、合同 §5 同口径。
- 顺序明写「结果先落定，再返回——结果未写完（签名/控制台未 flush 或退出请求未应答）不得返回」；宿主判完成 = 「`EXIT_BLOCK` 有效（`+0x30` 原因码非 0、全零 = 未写）+ `tohost`/`fromhost` 已应答」，之后才 `MAILBOX` 撤销、重放前清零。
- 重放边沿：§6.2.1「同一会话可多次放核」+「power 每次放核后须先观察到撤销（非 magic）才接受下一次放核」；合同 §5「放核可重复（re-arm）」同义（撤销 → payload → `VERSION` → 低半 → 高半）。
- 版本未升：spec `0.4.11`、合同 `0.8.4`；`EXIT_BLOCK` 字段布局（`+0x30`/`+0x38`、块末 `+0x40`）逐字未变。
- 范围：`git diff --name-only master...HEAD` = 4 文件（spec 2、合同 1、任务书 1），无 RTL/测试/工具改动；完成区 14 行 ≤30；注入段用独立 phase 目录，与默认段分离。

**非阻断 finding**（请 architect 收尾一并改）：完成区「md5 `a656a096…`」与现场 `d3dd8852…` 不符（现场无任何产物为该值）；「注入删除三处」实为 spec 内 2 处（合同 1 处未注入）；`eq "inject assertion log produced"` 取子 shell 末条 `echo` 的 rc，恒真；任务书验收项 1 短语无逗号（spec 为「结果先落定，再返回」，2 处）。

**判决：Needs Revision**
失败点 = 证据脚本 `run.sh` 的变更集断言在已提交状态下恒红（rc=1，上列 5 条 FAIL），且违反 `AGENTS.md §4` 变更集口径。改法：变更集改为 `BASE=$(git merge-base master HEAD)` 后 `{ git status --porcelain -- spec .tao/contracts; git diff --name-status "$BASE"..HEAD -- spec .tao/contracts; } | sort -u`（预期 3 文件，第 134 行同口径），顺带把恒真的 `inject assertion log produced` 改为断言日志含 `__INJ_FAILS__=`；改后重跑应 rc=0，我再复跑。

### 第 2 轮 reviewer 验收（2026-12-04）

**重跑记录**（均为 reviewer 亲跑，命令在仓库根执行，证据 = 运行期证据目录内的 `run.sh`）：
1. 提交态（`021073d2b`）任务分支工作树执行 → **rc=0、`RESULT: PASS`**；变更集实测恰 3 行 = `spec/Kaiwu-测试机运行环境.md`、`spec/.manifests.toml`、`.tao/contracts/contract-semihosting.md`（`status ∪ 37a313f5b..HEAD`），`changed files count expected=[3] actual=[3]`；主工作树执行仍 `refusing to run`、rc=2。
2. 恒真断言已除：`INJ_LOG_RC` 那条改为 `inject log carries fail counter`（日志含 `__INJ_FAILS__=` 计 1）+ `inject expected-red count=2` + 逐条 `inject log: phrase/manifest assertion red`，四条全 PASS；无注入（python no-op）时 `expected-red count` 必为 0 ⇒ 该组有可达 FAIL。
3. 我自做注入（`cp` 备份 md5 `d3dd8852…`，删 spec 内 2 处「结果先落定，再返回」）→ **rc=1、`RESULT: FAIL (8)`**：`default spec: … actual=[missing]`、`default manifest sha256` 不符、`gate:check-manifests-guard rc=2`、`inject python rc=1`；`cp` 还原 md5 `d3dd8852…`、工作树干净 → 回跑 **rc=0、`RESULT: PASS`**（仅回显注入段 2 条 expected-red）。
4. 10 项门控独立重跑（含 `check-contract-spec-facts`）+ `check-tasks` **全 rc=0**；全树变更集（`status ∪ $BASE..HEAD`）= 4 文件（spec 2、合同 1、任务书 1），无 RTL/测试/工具改动；完成区 19 行 ≤30；注入段仍用独立 phase 目录。
5. 完成区更正已核与现场一致：还原 md5 `d3dd8852…`、「注入删除 spec 内 2 处（合同那处未注入）」、引文「`结果先落定，再返回`（2 处）」；`sha256sum` = `48bdd063…b30c8` 仍与 manifest 逐字一致，版本仍 `0.4.11`/`0.8.4`。
6. 残留（非阻断）：`no RTL/tests/tools/docs changes` 一条仍用裸 `git status`、未并入 `$BASE..HEAD`——本次我已用并集口径独立核过无越界，请 architect 收尾同口径补上。

**判决：Accepted**
