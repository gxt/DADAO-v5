# m19-chipyard-042: chipyard Tiny 仿真 `cfxtrap_deny_cfxperm` 挂起定位（030/036 交互）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-030`、`m19-chipyard-036`、`m19-chipyard-029`（v9 基线）
**可并行分片**：是（先只读/A-B；修复前不与 038/039/041 同文件）
**预估**：2–4 h
**档位**：大改（若需修 RTL/固件，复核 ≤60 min）
**状态**：待验收
**派发条件**：无（先分析；修 RTL 前与 038/039/041 串行）

## 背景（ISS-m19-008）

merged master（030 semihosting 单形态 + 036 rearm 复位态）的 chipyard Tiny 仿真：

- `cfxtrap_deny_cfxperm` 单独跑 **rc=1**、`no SYS_EXIT line`、8,000,001 cycles 后 `TestDriver $stop`
- 同镜像在**板上**（015 rearm 275/275）PASS
- 029 v9 分支与「master+030/036、不带 029 delta」的基线 sim **同镜像同失败**（readback fnv1a64 `46560853…`）⇒ 非 029 回归
- 疑点：036 的 hmon 入口自复位/`+0x78` 请求字 与 030 的 mailbox semihosting 交互

## 目标

1. 在 029 私有/共享 sim 上复现；用 A/B 隔离：master、去掉 036、去掉 030、036+030；确认引入点。
2. 定位到具体 RTL/固件交互（hmon 入口钩子、请求字、cfx 掩码、mailbox 应答/时序）。
3. 最小修复（不得改 ABI/契约语义）；若改固件/BootROM，按流程重建 canonical/共享 sim。
4. 回归：`cfxtrap_deny_cfxperm` PASS、`cfxreg_deny`/`escape_ciii` 链、58/58、`check_tiny_hmon` 306、`check-idl` 275；必要时板级复测 13 例。
5. 关闭 `ISS-m19-008`；结论写任务书（≤30 行）。

## 验收（逐条贴真实 rc/输出）

1. A/B 表（4 组合）与引入点；修复前后 rc/cycles/console。
2. **可达 FAIL**：去掉修复 ⇒ 挂起重现；还原回绿。
3. 回归全套；若改固件附 canonical md5 / sim 重建。
4. 不改 spec 正文/不升版本号/不提交 git；完成区 ≤30 行。

## 约束

独立 worktree + 私有源树；先只读分析，修 RTL 前与 038/039/041 串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。

## 定位结论（只读 A/B 阶段，2026-12-06）

**引入点 = `m19-chipyard-030`**：它删掉仿真译码短路、把 semihosting 改成真实 `trap cfx_hmon`。**`m19-chipyard-036` 固件不是原因**；它的 hmon 入口钩子（`+0x78=1` 时复位 hmon 自己的 cfxtrap 掩码）恰好把本例在 rearm 场景下救活——所以板上 015 的 275/275 只是 rearm 链的副作用，不能证明“单例冷启动”正确。

A/B（同镜像 readback fnv1a64 `4656085311d1c16c`，max-cycles=100000；证据 `run.sh`）：
- 030 RTL + 036 固件（master，sim `f0ea7733`）：rc=255，`$stop`@100001，签名 0 B，**挂起**
- 030 RTL + pre-036 固件（sim `43f0bc2c`）：rc=255，`$stop`@100001，签名 0 B，**挂起**
- pre-030 RTL + 036 固件（sim `3fdc22a5`）：rc=0，42619 cycles，签名 24 B（md5 `2bbaff33`），**PASS**
- pre-030 RTL + pre-036 固件（sim `735e6aeb`）：rc=0，42272 cycles，签名 24 B，**PASS**

**机制（master sim `+verbose`，150k cycle）**：用例把 hmon `cg3 rc0` 的 bit63 置 1（禁 power→hmon 的 `trap`/`escape`）后，故意的 `trap cfx_hmon,0x10`（0x2140）按预期拒为 CFXPERM（cause=0x80），hmon 正常路径 `escape` 回 `+0x18=0x880`；但收尾 `SIG_DUMP` 的块写也是 `trap cfx_hmon,0x3FF05`（0x2970），**同样被 cfxtrap 拒** ⇒ CFXPERM 重写 cause 槽 ⇒ 回 0x880；落点检查读到新 cause（0x2970≠0x2140）判红走 `__EXIT 4`（0x28f8），该 trap 仍被拒 ⇒ 回 0x880，**死循环**（0x880 在 150k cycle 内执行 242 次、每 ~253 cycle 一次 hmon 入口）。同一 master sim 上：收尾改 app 直写 tohost ⇒ PASS；用例开头模拟 036 rearm 写 `+0x78=1` ⇒ PASS（hmon 入口钩子复位掩码）⇒ 不是 mailbox/030 responder 缺陷，而是 cfxtrap 掩码拒了 semihosting trap。

**最小修复候选（未落地）**：`tests/inst/11-cfx/cfxtrap_deny_cfxperm.S` 在 `__TEST_END` 前把 hmon `cg3 rc0` 写回复位值 `0x7FFF_FFFF_FFFF_FFF7`（cfxreg 轴仍允许 power 写 hmon；3 条指令）。同 master sim 上该 probe **rc=0、签名 md5 `2bbaff33`（与 pre-030 基线一致）**；不改 RTL/固件/共享 sim、无重建成本。`cfxreg_deny_cfxperm.S` 不受影响（其 bit63 在 cfxreg 轴，不拦 semihosting trap）。

## 裁定与执行（2026-12-06）

1. **修复口径**：用户裁定走 (a) 用例侧直接写回 hmon `cfxtrap` mask（`cfxtrap_deny_cfxperm.S`），不改 RTL/spec/共享 sim、不重建。
2. 038/039/041 的 RTL 改动与本修复无文件交集（只改 `tests/inst/11-cfx/` 与期望数据），无需串行。
3. 板级：单例冷启动 + rearm 275（015 口径）待用户在场确认后执行，计划见完成区。

### 只读核对（2026-12-06，未改代码/RTL、未重建）

**① 仍依赖旧 semihosting 短路的用例/宏**（全 `tests/` 扫「短路」+ `cg3 rc0` 写）：
- 唯一真实风险：`tests/inst/11-cfx/cfxtrap_deny_cfxperm.S`。头注释（当前文件 L7，即所指那条）原文「bit63 置 1 后，任何从 cfx_power 到 cfx_hmon 的 `cfx2rd`/`cfx2rc` 都被拒 ⇒ 本例不再回写 mask（无需恢复：其后只走 semihosting 短路 `trap cfx_hmon`，不经 cfx 掩码）」；第 33–34 行把 hmon hypv `cfxtrap` bit63 置 1 后不恢复，030 后收尾 trap 被拒 ⇒ 死循环。
- `cfxreg_deny_cfxperm.S` 有同一句注释，但它写的是 `cg3 rc2`（cfxreg 轴），不拦 `trap cfx_hmon` ⇒ 无同类风险，仅注释过时。
- 过时注释、无代码风险：`trap_ciii_cfx.S:2`（tag=短路的描述）、`trap_semihosting.S:117`（“短路成 semihosting”）、`tests/shared/asm/semihost_tohost.inc:6`（“仿真平台在译码阶段短路”）、`tests/ee-tiny/cfx_hmon_tiny.S:5/11`（“仿真走短路/死代码”——030 后该分支已活）。
- 宏：`signature.inc`/`inst_test.inc` 的 `SIG_DUMP`/`__EXIT` 在未定义 `DADAO_SEMIHOST_TOHOST`（chipyard 构建即此）时直接 `trap cfx_hmon`；这是 semihosting ABI 本身，风险只在“用例先把 hmon 禁掉”。
- 其它写 hmon mask 的位置：`tiny_hmon.S:472–483` 先置 bit63=1 但**随即 `cfx2rc` 恢复**；`perm_hypv.inc` 的 `PERM_OPEN` 写 0（放行）；`tests/arch/common/env-{umon,smon}/env.S` 只清 hmon `cfxtrap` 的 umon/smon 源位（bit63 保持 0）。**没有第二个用例**把 hmon `cg3 rc0` bit63（或 `cg3 rc3` cfxexe 等其它轴）置 1 后不收尾；cfxexe 只挡“直接跳转/取指进入 cfx”，不挡异常向量进入 hmon，且无人置 hmon 的 bit63。

**② 推荐修复的机制 = 直接写回 hmon cfxtrap mask，不是 `+0x78`**：
- 3 条指令实际是 `set.rd rd5,0x7FFF…F7`、`cfx2rc cfx_hmon,cg3,rc0,rd5`（可选再加一条 `cfx2rd` 回读）。
- 用例只置了 **cfxtrap**（cg3 rc0）bit63；`cfx2rd`/`cfx2rc` 受 **cfxreg**（cg3 rc2）管，bit63 仍为 0 ⇒ 写/读仍被允许。故头注释“bit63 置 1 后任何 cfx2rd/cfx2rc 都被拒”在本文件是**错的**（那句只在 `cfxreg_deny_cfxperm.S` 成立）。
- readback 实跑（master sim，未重建；证据 `probes-readback/`）：置 bit63=1 后 `cfx2rd` 读到 **0xFFFF_FFFF_FFFF_FFF7**（写/读均生效）；再写回 0x7FFF…F7 后 `cfx2rd` 读到 **0x7FFF_FFFF_FFFF_FFF7**；随后 semihosting 收尾 rc=0、SYS_EXIT code=0（5 槽签名）。
- `+0x78=1`（036 rearm 入口自复位）只是备选：实测也能 PASS，但依赖 036 钩子且要先吃一次 CFXPERM 再复位，语义上不是本用例该用的“恢复 mask”，不推荐。

## 完成区

由 M20 主会话（longrace 前置阻塞）代办，2026-12-06。

**测试结果**：引入点=030（删 semihosting 仿真短路）；修复=`cfxtrap_deny_cfxperm.S` 在拒绝断言后回写 hmon hypv `cfxtrap` mask，并把 cause_id 检查改为 `__CHECK_MEM 4`（记录 `0x80`）+ `__CHECK_RD 5` 回读（`SYS_EXIT(5)`）；软件/板级全绿。
**修改文件**：`tests/inst/11-cfx/cfxtrap_deny_cfxperm.S`、`tests/inst/11-cfx/cfxreg_deny_cfxperm.S`（仅注释）、`tests/data/inst-signature/{expected.tsv,inputs.sha256}`（4701→4702 槽）、`.tao/knowledge/issues-m19.yaml`（ISS-m19-008 closed：030 删短路 + 用例自锁 mask 未恢复）、`manifests/issues-counts.lock.toml`、本任务书；未改 RTL/固件/共享 sim。
**仿真验收（逐条 rc）**：
- 单例三平台 `run_inst_tiny.py --id cfxtrap_deny_cfxperm --platforms qemu|gem5|chipyard`：均 rc=0、5 检查点、40 B、exit=0；chipyard `SYS_EXIT code=0x0 cycle=45649`。
- 四方 `idl_four_way.py --platforms qemu,gem5,chipyard --only cfxtrap_deny_cfxperm`：rc=0（槽 5 / 四方 rc 0）。
- `check_func` 58/58（0 FAIL，55 镜像+3 probe；oracle 仅本用例槽 4/5 改动）；`check-idl` 275/275；`check-tiny-hmon` 306（本用例无关，沿用前次）；`cfxreg_deny`+`escape_ciii` 链 2/2；`check-inst-headers` **rc=0（返工后本 HEAD 实测：275 文件/1071 行；`5bf8e537e` 上曾因头注释标签 rc=2）**；`check-inst-macro-scope`/`check-tests-index`/`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs` 全 rc=0。
- 可达 FAIL（`run.sh`，运行期证据目录）：正例 rc=0（5 槽、slot4=`0x80`、slot5=`0x7FFF…F7`、md5 `ecb1f37a`）；砍恢复块 rc=255、无 SYS_EXIT、0 B、`Verilog $stop`；主树执行 rc=2 拒跑。
**板级（已授权；未上下电、未换 bit）**：bit `bdbf4941…`（036 canonical）、host `a5c40430…`、bootrom `b7bbee6e…`。
- 单例冷启动：PASS（checks=5、exit=0、sig=40 B、console md5 `ecb1f37a`、programs=1、22.5 s）。
- rearm 275（015 口径，batches of 40）：**275/275 PASS / FAIL 0**、7 次烧录、22m31s（18:46:24–19:08:55）；本用例链中 PASS（exit=0、40 B、attempts=1、4.4 s）。日志 `board-full-5slot/`（`cases.tsv` 逐例 rc）。
**新发现/坑**：① 030 后 semihosting 走真实 trap，用例自锁 cfxtrap 后收尾被拒 ⇒ 必须恢复；cfxreg 轴仍允许写（readback：置位后 `0xFFFF…F7`、写回后 `0x7FFF…F7`）。② `run_inst_tiny` 的 `pts_ok` 要求检查点号 1..N 连续 ⇒ 回读不能用裸 `__CHECK_RD 5`；把落点 cause_id 的 `__VERIFY_MEM 4` 改为会记录的 `__CHECK_MEM 4`（值 `0x80`，trap 未被拒仍 `SYS_EXIT(4)`），回读才可编号 5。③ `check_func.py` 的 ROOT 由脚本位置推导；从主树跑会读旧源码，58/58 用指向任务树的副本。④ 板级单例 attempts=2（重试一次后 PASS），rearm 链为 1。⑤ 本工作树 `check-milestones-fresh` 红因台账 042 行未随分支移动（主树已在进行中，合并时处理）。
**遗留问题**：按用户裁定未改的过时注释 `trap_ciii_cfx.S:2`、`trap_semihosting.S:117`、`semihost_tohost.inc:6`、`cfx_hmon_tiny.S:5/11`；`contract-semihosting §1` 仍写“仿真实现层译码短路”两形态，建议主会话收口。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-06）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 首次 `timeout 600` 杀 sim 时打印 `TestDriver.v:158 Verilog $finish`（成功路径），易误判为 PASS | ✅已修 | 证据脚本改判 `$stop`/rc/SYS_EXIT；另跑满 8M 预算 | 8M 日志 `TestDriver.v:147 %Fatal`+`$stop`，无 SYS_EXIT |
| F2 issue 写 rc=1，实测原始进程 rc=255（`$stop`+`Aborting`） | ❌不修 | 记为 runner 分类口径差异（“no SYS_EXIT” → rc=1） | 完成区“新发现/坑”① |
| F3 首次编辑任务书误落在主工作树 | ✅已修 | `cp` 主树文件→worktree 后 `cp` 回主树原样（未用 git 还原）；主树现仅剩他人的 milestones 改动 | `git -C 主树 status` 无本任务文件；worktree 仅任务书 M |
| F4 证据脚本初版有“常量==常量”的 BootROM 恒真断言 | ✅已修 | 改为 hex→8 KiB image md5；并从 sim 二进制现场找 8 KiB 镜像 + 反例（n036 不含 036 镜像） | `run.sh` 47 PASS；`sim_embeds` 5 条真判 |
| F5 证据脚本无宿主超时，回归时可能永久挂起 | ✅已修 | `run()` 外层 `timeout ${RUN_TIMEOUT:-1800}` | 重跑 rc=0 |
| F6 A/B 的 FAIL 腿只用 100k budget，未都跑 8M | ⏸延后 | 100k 已能稳定复现死循环（0x880 执行 242 次）；8M 仅 master 跑一次对齐 issue | 任务书已注明 max-cycles=100000 |
| F7 初版 `sed` 解析 `cycles=` 漏了 `rc=` 段，导致整数比较报错 | ✅已修 | 改 `matrix_cycles()` 统一解析 | 重跑全 PASS |
| F8 n030 变体里 WumingCore 的 030 差异只有 3 处 `semiHostDirect` 改名 | ✅已核 | 逐行 diff 030 的 WumingCore patch；其余 7 文件整体回退到 pre-030 | 变体 sim 编译 rc=0、行为 PASS |

- 逻辑复核：master 与 n036 只差 BootROM（036）；master 与 n030 只差 030 的 8 个 patch 文件（含 WumingCore 3 行改名）；029 delta 在四者中恒定（且 029 复核已证非回归）。⇒ 引入点归因 030 成立。
- 自主审查范围：`run.sh` 全文件逐条核对（每条断言有可达 FAIL 路径；注入对 rearmreq0/asis 为红、rearmreq1/restore 为绿）；变体构建日志与 sim md5/内嵌 ROM 对账；未提交 git、未动 spec/版本号。

### 第 2 轮 engineer 自审（修复阶段，2026-12-06）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `check_func.py` 用 029 证据目录的副本，`ROOT` 由脚本位置推导 ⇒ 读主树旧源码、本用例假挂起 | ✅已修 | 复制到任务临时目录并把 `ROOT` 指向本 worktree（`fix/check_func_wt.py`） | 58/58，0 FAIL |
| F2 板级单例 `attempts=2`，需确认不是偶发红 | ✅已核 | 记录为一次重试后 PASS；rearm 链中同例 attempts=1 | `board-single/result.json`、`board-full/batch-*.json` |
| F3 初版完成区把 275 记成 18:23–18:39（实为 18:16:30 起） | ✅已修 | 完成区改为实测起止 18:16:30–18:39:10、22m40s | `board-full/m19-chipyard-042-board-full.log` |
| F4 新增 `__CHECK_RD 4` 改变签名槽数（3→4），期望数据必须重生成 | ✅已修 | `make inst-signature-data`（4701 槽）、`inputs.sha256` 更新 | `check-idl` 275/275、四方槽 4 一致 |
| F5 头注释更正时须保留仍成立的“已修；DIV-07 已关闭” | ✅已核 | 只改 L7 错句；L8 未动 | `git diff` 仅 1 行注释 + 7 行代码 |
| F6 工作树 `check-milestones-fresh` 红 | ⏸延后 | 台账 042 行未随分支移动；主树已移入进行中，合并时由主会话处理 | 主树 `milestones-m19.md` L32 已在进行中 |
| F7 未提交 git | ✅已核 | 主会话提交 `0f96d8a1a`；本次板级结果只改任务书，未 add | `git status` 仅任务书 M |

- 逐行复核修复块：`set.rd rd5,0x7FFF…F7` → `cfx2rc cfx_hmon,cg3,rc0` → `cfx2rd` → `__CHECK_RD 4`；位置在 `__cfxtrap_done` 之后、`__TEST_END` 之前，未改已有断言。
- 可达 FAIL：注入镜像删 4 条恢复指令 ⇒ rc=255/0 B/`$stop`；还原回绿；证据 `run.sh` 16 PASS。

### 第 1 轮 reviewer 验收（2026-12-06 18:55）

**判决：Needs Revision** —— 验收对象在验收期间被并发写者修改（快照不一致 ⇒ 停止验收、报告）；另 1 条门控在任务分支红。

**重跑（本人执行，退出码原样）**
1. `bash 运行期证据目录内 run.sh`（提交态 4 槽，18:41）→ **RC=0**：正例 rc=0 / 32 B / slot4=`7ffffffffffffff7` / md5 `09fbfa2a…`；注入腿 rc=255、0 B、`$stop`×1、无 SYS_EXIT、readback `4656085311d1c16c` ⇒ 可达 FAIL 成立。
2. 主工作树跑同一脚本 → **RC=2**「refusing to run in the main worktree」⇒ 仓库根判据有效。
3. 独立反例（仓库外副本改预算注入）→ **RC=1**，正例 7 项 `[FAIL]`（rc=255 / 0 B / md5 `d41d8cd9`）；默认预算回绿 **RC=0**（40 B、slot4=`0x80`、slot5=`7ffffffffffffff7`、md5 `ecb1f37a…`）⇒ 断言非恒真、注入→FAIL→回绿闭环成立；注入只在副本，未动共享文件。
4. `make check-tests-index check-knowledge-refs check-index-blobs check-component-changelog` → PASS（515 条 / 0 悬空引用 / 365 blob OK / changelog PASS）。
5. `make check-milestones-fresh` → **RC=2 FAIL(2)**：A1「表=待开始 vs 册=待验收」、R1「有 worktree 但台账在待开始」（均 042）；主工作树同门控 RC=0 PASS ⇒ 根因 = 分支基线 `8633284f6`(16:32) 不含主会话台账提交 `a81b4e9db`(17:51)，台账仅主会话可写 ⇒ 合并后复跑。**提交版完成区称其「全绿」与实测不符**（工作树版已改记为坑⑤）。
6. `check_issues.py` → RC=0（3 open/216 closed；本册 1/19 == lock `open=1 closed=19`）。
7. 采信未重跑：`check-idl`/`check_tiny_hmon`/`check_func` 日志 EXIT=0（275/275、306、58 PASS/0 FAIL）——树已变更，此刻重跑只会测到混合状态。

**约束核验**
- 引入点：`ab4` 原始日志与 `summary.md`/`matrix.tsv` 逐项一致（pt1 42270/24 B/rc0；pt2、n036、master `$stop`@200001/0 B/rc255；sim md5 `923c035b`/`51fffc0c`/`43f0bc2c`/`f0ea7733`）；8M pre-fix 日志 `%Fatal…$stop`、EXIT=255 ⇒ 只换 030 RTL 即翻挂，成立。
- 提交 `0f96d8a1a` 范围 = 7 文件（2×`.S`、expected、inputs、issues-m19、issues-counts.lock、任务书）；无 RTL/固件/共享 sim/spec/版本号改动；`inputs.sha256 -c` 现场 OK；expected 行号 20/26/30/63 == 源码 `__CHECK_RD` 行；`cfxreg_deny` 仅注释澄清轴。
- 板级 full：7 批 rc=0、PASS 40×6+35、cases.tsv 275 行全 PASS、EXIT=0、18:16:30–18:39:10；单例 PASS（attempts=2，烧录重试 1 次）。
- 快照对账：**不一致**。18:40 前 `git status` 干净（HEAD `0f96d8a1a`）；验收期间他方改 `.S`/`expected.tsv`/`inputs.sha256`/任务书、改证据 `run.sh`（4 槽→5 槽）、新增 5-slot 板级证据目录，并有在跑进程（5-slot checkfunc、板级 batch、038 check_func）⇒ 违反「同一 worktree 同时一个写者」。

**待返工**
1. 收敛写者：第二轮（`__VERIFY_MEM`→`__CHECK_MEM`、expected 4→5 槽）提交成新 HEAD、在跑批次落盘后再派复核；现树与被审提交不一致，不给 Accepted。
2. 提交版完成区「check-milestones-fresh 全绿」改为如实口径（分支红 / 主树绿 / 根因 / 合并后复跑）。
3. 已核通过项（A/B、diff 范围、可达 FAIL、板级 275、check-idl/tiny_hmon/check_func、issue/lock）无需返工，下轮只复核增量与门控。

### 第 3 轮 engineer 自审（检查点编号，2026-12-06）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 裸 `__CHECK_RD 5` 作第 4 个检查点会被 `run_inst_tiny` 的 `pts_ok` 拒（要求 1..N 连续） | ✅已修 | 把落点 cause_id 的 `__VERIFY_MEM 4` 改为会记录槽的 `__CHECK_MEM 4`（值 `0x80`），回读改为 `__CHECK_RD 5`；检查点 1..5 连续 | 单例三平台均 5 检查点/40 B/rc=0 |
| F2 槽数 4→5、期望数据变化 | ✅已修 | `make inst-signature-data`（4702 槽）；或 `expected.tsv` 仅本用例槽 4/5 变 | `check-idl` 275/275；`check_func` 58/58 |
| F3 证据脚本仍按 32 B/slot4=mask/md5 `09fb…` | ✅已修 | 改 40 B、slot4=`0x80`、slot5=`0x7FFF…F7`、md5 `ecb1f37a`；注入锚点改 `__CHECK_RD 5` | `run.sh` 18 PASS、rc=0 |
| F4 注入腿断言旧镜像 readback digest（`4656…`）不再适用 | ✅已修 | 改为断言存在 `readback fnv1a64=` 行 + 0 B 签名 | `run.sh` rc=0 |
| F5 四方期间共享 sim 被并行会话重建（md5 `15390a5c…`） | ❌不修 | 证据仍用冻结副本 `f0ea7733`；两种构建均给出 40 B 签名、四方 rc=0 | `fourway-cfxtrap.log` |
| F6 槽值变 ⇒ 板级结果需重跑 | ✅已修 | 单例冷启动 + rearm 275 全部重跑 | 275/275、7 次烧录、22m31s |

- 逐行复核：`__CHECK_MEM 4` 记录 cause_id（trap 未拒仍 `SYS_EXIT(4)`）；`__CHECK_RD 5` 记录写回值（失败 `SYS_EXIT(5)`）；恢复块在全部拒绝断言之后。
- 提交：显式 `git add` 本任务书 + 源文件 + `expected.tsv`/`inputs.sha256`，分支 `m19-chipyard-042`。

### 第 2 轮 reviewer 验收（2026-12-06 19:33）

**判决：Needs Revision** —— 本分支 HEAD 上 1 条 L1 门控实测红，而完成区称其 rc=0（门控/退出码类不一致）。

**重跑记录（本人执行，独立复核 worktree @`5bf8e537e`，退出码原样）**
1. 范围对账：`git diff --stat 8633284f6..5bf8e537e` → 7 文件（2×`.S`、`expected.tsv`、`inputs.sha256`、`issues-m19.yaml`、`issues-counts.lock.toml`、本任务书），与完成区「修改文件」逐项一致；无 `spec/`、`.tao/contracts/`、版本号、RTL/固件/共享 sim 改动。
2. 独立 oracle：本用例 5 槽逐条 == `.S` 内联常量（`:20/:26/:30/:45/:63` → `7ffffffffffffff7 / …f6 / …f7 / 0x80 / …f7`）；`inputs.sha256` 中本用例 `2d7be108…` == 现场 `sha256sum`；`check_inst_sig.py --write` 重生成后 `git diff` 为空（275 镜像 / 4702 槽，与生成器打印一致）⇒ 非实测反填。
3. 检查点连续性是真约束：`run_inst_tiny.py:264` `pts == list(range(1, len(pts)+1))`、`:593-594` 不连续即 rc=2；`CHAIN_CASE_RE`（`:94`）只认 `__CHECK_*`、不认 `__VERIFY_*`。副本树把 `__CHECK_MEM 4` 换回 `__VERIFY_MEM 4` → 实测 `ERROR: cfxtrap_deny_cfxperm.S 检查点号不是 1..N 连续` rc=2 ⇒ 该改动必要而非随意改判据。
4. 重跑 rc：单例三平台 `run_inst_tiny --id cfxtrap_deny_cfxperm --platforms qemu,gem5,chipyard` **rc=0**（检查点 5 / 三方各 40 B / rc 全 0）；`idl_four_way --platforms qemu,gem5,chipyard --only cfxtrap_deny_cfxperm` **rc=0**（槽 5 / idl,qemu,gem5,chipyard 全 0）；`make check-idl` **rc=0**（275/275）；`make check-tiny-hmon` **rc=0**（`306 checks, 64 records`）；`check_func` **rc=0**（`0 FAIL (55 images + zero + cfx + ras), 0 KNOWN-RED`）；`cfxreg_deny`+`escape_ciii` 链 **rc=0**（2/2）；`check-tests-index`/`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs`/`check-inst-macro-scope` **rc=0**。
5. **阻断**：`make check-inst-headers` **rc=2**：`[FAIL] tests/inst/11-cfx/cfxtrap_deny_cfxperm.S: 出现白名单外字段标签 检查点` → `check-inst-headers: FAIL（1 项，275 文件，1071 头注释行）`；主树同门控 rc=0（275 文件、1070 行）。该 `@@ 检查点：…` 行是本任务新增（基线 8 行 → HEAD 9 行，`0f96d8a1a` 引入），`check-inst-headers` 是 L1 `check` 成员（Makefile:1331）⇒ HEAD 上 L1 红；完成区「…check-inst-headers…全 rc=0」与实测不符（最后一次绿日志停在 18:20，5 槽阶段未复跑）。
6. 可达 FAIL：仓库根执行运行期证据目录内的 `run.sh`（md5 与被审脚本一致）→ 正例 **rc=0**（40 B、slot4=`0x80`、slot5=`7ffffffffffffff7`、md5 `ecb1f37a`）；**本人 `cp` 备份后砍掉恢复块复跑 → rc=1**：`fixed rc=255 / 0 B / 无 SYS_EXIT / Verilog $stop` ⇒ 挂起复现；`cp` 还原（md5 `038af790…` == 注入前）→ 复跑 **rc=0** 回绿（未用 checkout/restore）。
7. 板级（只核证据、未动板）：`board-full-5slot/cases.tsv` 275 行 **PASS=275 FAIL=0**，本用例 `PASS/exit0/checks5/40 B/attempts1/4.44 s`；7 批 rc=0；`bit bdbf4941… host a5c40430… rom b7bbee6e…`；18:46:24–19:08:55 = 22m31s；烧录 7 次（每批 programs=1）。`board-single-5slot` PASS（attempts=2、22.5 s、md5 `ecb1f37a`）⇒ 与完成区逐项一致。
8. `ISS-m19-008`：`status: closed` / `closed_in: 'M19'` / `resolved_by: m19-chipyard-042：…`；现场 `grep -c` open=1、closed=19 == lock `open=1 closed=19 total=20`；`tools/infra/check_issues.py` **rc=0**（3 open / 216 closed，resolved_by/closed_in 约束 OK）。

**约束核验**：未提交 git、未改被审分支、未动主工作树与他任务 worktree；注入只在复核树（`cp`+md5 对账）；无 `pkill -f`；板级未重跑烧录。
**快照对账（真实输出）**：验收前/后 `git status --porcelain -uall` 分支树 = 仅本任务书 ` M`（HEAD `5bf8e537e` 前后相同）、主树 = 空；6 个交付文件 md5 前后相同（`038af790… cdd4754e… 353b69f6… 09967d38… 957b52a0… af8c564a…`），与完成区「修改文件」7 项对齐。`make check-milestones-fresh` 分支树 rc=2（042 台账行 vs 任务书状态），主树 rc=0，根因 = 分支基线 `8633284f6`(16:32) 早于台账提交 `a81b4e9db`(17:51)、非分支祖先，完成区坑⑤已披露 ⇒ 非阻断，合并后复跑。

**待返工**：① 把 `.S` 第 7 行 `@@ 检查点：…` 改成不带「短标签+冒号」的自由注释（`check_inst_headers.py:47` `LABEL_RE`；口径 N18 选 A 只允许 id/语义/清单三字段），改后 `make inst-signature-data` 重生成 `expected.tsv`/`inputs.sha256` 并复跑 `make check-inst-headers`（期望 rc=0、275 文件）+ `check-idl` + 单例/`run.sh`（仅注释、bit 不变，无需重烧板）；② 完成区「check-inst-headers rc=0」改如实口径。其余项本轮已核通过，下轮只复核该增量。

### 第 4 轮 engineer 自审（返工：头注释标签，2026-12-06）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 `@@ 检查点：…` 被 `check_inst_headers.py` 的 `LABEL_RE` 判成白名单外字段标签 ⇒ L1 rc=2 | ✅已修 | 改为自由注释 `@@ 检查点 1–3 = …`（不带「标签+冒号」）；仅 1 行、无语义变化 | `make check-inst-headers` rc=0（275 文件/1071 行） |
| R2 完成区曾写「check-inst-headers 全 rc=0」但 5 槽阶段未复跑 | ✅已修 | 完成区改为「返工后本 HEAD 实测 rc=0；`5bf8e537e` 上曾 rc=2」；并记录规则：每条 rc=0 必须在交付 HEAD 上重跑 | 本轮全部 rc 均在本 HEAD 现场复跑 |
| R3 注释变化是否影响槽值 | ✅已核 | `make inst-signature-data` 重生成：`expected.tsv` **0 diff**，仅 `inputs.sha256` 变化 | `git diff expected.tsv` 空；`check-idl` 275/275 |
| R4 返工后回归 | ✅已修 | 单例三平台 + `run.sh` + `check-idl` 重跑 | qemu/gem5/chipyard rc=0（5 检查点/40 B）；`run.sh` 18 PASS rc=0 |
| R5 板级是否需重跑 | ❌不修 | 仅注释、bit/镜像逻辑不变，按用户裁定沿用 | `board-full-5slot/cases.tsv` 275/275 |

- 提交：显式逐项 `git add` 源文件 + `inputs.sha256` + 本任务书（含 reviewer 记录），分支 `m19-chipyard-042`；状态保持 `待验收`。

### 第 3 轮 reviewer 验收（2026-12-06 19:42）

**判决：Accepted** —— 返工增量全部在新 HEAD `293029792` 现场复跑通过，上一轮阻断项（`check-inst-headers` rc=2）已消除。

**重跑记录（本人执行，独立复核树 checkout `293029792`，rc 原样）**
1. `git diff --stat 5bf8e537e..293029792` → **3 文件**（`.S`、`inputs.sha256`、本任务书）；`git diff … -- tests/data/inst-signature/expected.tsv` **空** ⇒ 真无 diff；`.S` 仅第 7 行去「标签+冒号」。
2. `make check-inst-headers` → **rc=0**：`check-inst-headers: OK（275 文件，1071 头注释行）`（上一轮 `FAIL（1 项）` rc=2 已消除）。
3. `inputs.sha256` 本用例 `dc0c2d73…` == 现场 `sha256sum`；全量 `sha256sum -c` **287 OK、0 非 OK**。
4. `make check-idl` → **rc=0**（`275/275 例四方一致`）；单例三平台 `run_inst_tiny --id cfxtrap_deny_cfxperm --platforms qemu,gem5,chipyard` → **rc=0**（检查点 5 / 三方各 40 B / rc 全 0）。
5. 运行期证据目录内 `run.sh` → **rc=0**，`[PASS]` 恰 **18** 条、0 条 `[FAIL]`、`RESULT: PASS`；脚本 md5 `1022ee68…` 与上一轮一致（未偷换证据）。
6. 完成区「`check-inst-headers` rc=0（返工后本 HEAD 实测）」属实：其日志 19:37:41 晚于 `.S` 修复 19:37:39、早于提交 19:39:10，且本人在 `293029792` 复跑同结果，非 18:20 旧日志。
7. `check_inst_sig.py --write`（275 镜像 / 4702 槽）重生成后跟踪文件 **0 diff** ⇒ `expected.tsv`/`inputs.sha256` 与生成器一致、非手改。

**板级沿用判定：可接受。** 用上一轮备份的旧源与新源分别汇编链接，ELF md5 均 `7fd7307b…`、`cmp` 逐字节相同 ⇒ 仅头注释变化、镜像与板上 payload 不变，`board-full-5slot`（275/275、bit `bdbf4941…`、18:46:24–19:08:55、7 次烧录）与 `board-single-5slot` 结论继续有效，**无需重烧**。

**约束核验**：本轮未改分支、未提交、未动主工作树与他任务 worktree、未动板。快照对账：验收前分支树 `git status --porcelain -uall` 空（HEAD `293029792`）、主树空；本记录写入后仅本任务书 ` M`，并已复跑 `check-knowledge-refs` rc=0。其余项沿用第 2 轮结论（`check_func` 58/58、四方、`check-tiny-hmon` 306、板级、ISS 关闭、可达 FAIL 闭环）。
