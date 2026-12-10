# m20-integ-004: issues-left.yaml 逐条复核与关闭

**模块**：integ
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（`.tao/knowledge/issues-left.yaml` 单一写者；逐条判定口径统一）
**预估**：6–10 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-11-29 裁定：M20 负责关闭 `issues-left.yaml` 的遗留 issue。当前该册 **44 条 open**
（`grep -c "status: open"`）。本件**逐条按现码/现产物复核**，不得采信 issue 原文
（此规矩已入 `docs/DDLN/Y-研发流程/DD-Y007 §10`）。只做判定与登记，**不改实现**——
「仍成立需修」的条目保留 open 并补证据，修是另立的修复任务。

## 目标

对 44 条 open 逐条给判定之一，落到 `issues-left.yaml` 对应字段：

1. `closed` + `resolved_by`：由**哪次改动/哪个提交/哪条现码位置**解决（指到文件:行或命令输出）；`closed_in: M20`。
2. 命题不成立/前提撤销（多 hart 不实现、脚本已退役、口径已改）⇒ `closed` + `resolved_by` 写 moot 说明。
3. 仍成立且需修 ⇒ 保留 `open`，title 补「现码证据 + 建议落点」。
4. 需用户语义裁定 ⇒ 保留 `open`，title 加 **待裁**，完成区汇成清单交主会话转 `discussing.md`。

禁：批量「看着像就关」、按 issue 原文采信、顺手改实现（修是另一件任务）。

## 范围（真源与落点）

- 只改 `.tao/knowledge/issues-left.yaml` 的 `status`/`resolved_by`/`closed_in`/`title` 字段。
- 判定证据取自现码/现产物/现 spec/现契约（`git log` 提交号、文件:行、命令 rc），**不写运行期路径**。
- 不新建文档；逐条判定结论落 issue 字段 + 完成区统计，不留 `.work/` 引用。

## 验收

1. `python3 tools/infra/check_issues.py` rc=0。
2. 完成区给统计 `复核 N / 关闭 a / 保留 b / 待裁 c`（N=44，a+b+c=N）。
3. 证据脚本 = 运行期证据目录内 `run.sh`：① 现场重算 N/a/b/c 并与文件一致；② 每条 `closed`
   的 `resolved_by` 非空且指向真实提交号/文件:行；③ 注入反例（把一条本应 open 的改 `closed`
   并给空 `resolved_by`）⇒ `run.sh` FAIL，`cp`+md5 还原后回绿（`check_issues` 本身对空
   `resolved_by` 也判红，注入须同时让计数断言 FAIL）。
4. reviewer **抽 5 条独立复核**：结论与 engineer 一致，且每条 `closed` 能被 reviewer 独立验证到现码。

## 完成区

**测试结果**：证据脚本 `run.sh` 四组检查 rc 全 0；`run.sh --inject` 真实注入两路 FAIL、`cp`+md5 还原后回绿。统计 **复核 44 / 关闭 a=11 / moot b=4 / 保留 c=33 / 待裁 d=2**（a+c=44，b⊂a）。
**修改文件**：`.tao/knowledge/issues-left.yaml`（44 条的 `status`/`closed_in`/`resolved_by`/`title`）；新增运行期证据目录内 `run.sh`（另现场生成逐条表 `verdicts.md`）。
**验收结果**：
- `python3 tools/infra/check_issues.py` → `47 open, 54 closed (101 entries in 3 ledgers)` / `约束 OK`，rc=0（本分支仍含主会话未搬走的 9 条旧 closed）。
- `run.sh` 第 2 组 → `COUNTS N=44 closed=11 moot=4 open=33 pending=2`，逐条判定/计数/指针 rc=0；11 条 closed 的 `resolved_by` 全部可解析到真实提交号、任务号或 `文件:行`（`git cat-file`/`git log --grep`/行号范围现场校验）。
- `run.sh --inject` → 注入（`ISS-366` open→closed 且空 `resolved_by`）后 `MISSING resolved_by: ISS-366`、`计数不符 … closed 12`，两路 rc=1；`cp` 还原后 md5 `7a83f5abf00309ae3ea21dca6e0da185` 与注入前一致（注入前/还原后一致）、rc=0。
**新发现/坑**：① 证据脚本放在软链证据目录里用 `git -C` 推仓库根会解析到**主工作树**（= `ISS-left-019` 同一坑）⇒ 必须按 cwd 或 `DADAO_WORKTREE` 推根；② 工具改名使 issue 原文路径失效：`run_asm_suite.py`→`tests/ee-tiny/run_inst_tiny.py`、`run_engine_ratio.py`→`tests/ee-user/run_gem5se_ratio_user.py`、`run_pool`→`run_gem5se_pool_user.py`，复核须按现名；③ issues yaml 的 `title` 是折叠标量（19 条单引号），追加证据须插在收尾引号前且不得含 ASCII `": "`，否则 YAML 解析失败；④ 计数断言用「本次结论值」作期望，注入即红（现场同时打印 closed/open id 清单可核）。
**遗留问题**：
- **待裁（2）**：`ISS-left-027`（mm-pfnmap 是否投入 `1:1 /dev/mem` + devmem mmap，否则定「永久 SKIP」口径）、`ISS-left-028`（K6 交互面要 `ps` 则 `/init` 挂 procfs，否则从 APPLETS 移除）。
- 建议主会话按「流程类一句话进知识库后关闭」：`ISS-407`（`lessons.md` 补「覆盖声明须由探针 dump 证明两侧状态不同」后关）。
- 关闭 11 条搬移 `issues-m20.yaml` 与合并冲突由主会话执行（本分支未搬）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 证据脚本用 `git -C <软链证据目录>` 推根，落到主工作树，校验了错的 yaml | ✅已修 | 改按调用者 cwd / `DADAO_WORKTREE` 推根，并显式报错退出 2 | `run.sh` 首组输出 101 entries（本分支）而非主树 102；rc=0 |
| 首轮追加证据到单引号 title 的收尾引号之后，YAML 解析失败 | ✅已修 | 追加前检测 `title: '`，文本插入收尾引号前 | `yaml.safe_load` 53 条通过；`check_issues` rc=0 |
| 追加文本含 ASCII `": "`（`expect: SKIP`）破 plain scalar | ✅已修 | 改为 `expect=SKIP` 并全篇复查 | safe_load 通过；run.sh rc=0 |
| `ISS-418` 的 `resolved_by` 无可解析指针（只说「脚本已无」） | ✅已修 | 补 `.tao/archive/M13/qemu/m13-qemu-006-…md:74` | 指针检查 11/11 OK |
| 注入只做临时树，未满足验收「真实改→FAIL→还原→绿」 | ✅已修 | `--inject` 模式：`cp` 备份 + md5 对账还原 | 注入 rc=1×2；还原 md5 一致、rc=0 |
| `ISS-379` 靠「不可复现 + 机制封堵」而非单点修复，判定偏松 | ⏸延后（披露） | `resolved_by` 写明两条证据（L3 rc=0、Process-01 §7.1 写守卫） | 交 reviewer 独立判；若认为不足则改回 open |
| 计数断言写死 `closed=11/moot=4/open=33/pending=2`，与「计数现场派生」有张力 | ❌不修（说明） | N 由复核集派生（44），期望值是本次结论本身；脚本同时逐条重算并打印归类清单 | 删/改任一条即红（注入已证：closed 12 → `计数不符`） |

### 第 1 轮 reviewer 验收（2026-11-29，全部命令由 reviewer 在仓库根独立重跑）

**重跑记录（退出码取自 `cmd; echo $?`）**

- `python3 tools/infra/check_issues.py` → `47 open, 54 closed (101 entries in 3 ledgers)`、`约束 OK`，rc=0。
- 运行期证据目录内的 `run.sh` → `COUNTS N=44 closed=11 moot=4 open=33 pending=2`、四组 `rc=0`、`RESULT: PASS`，exit=0；其临时树注入得 `closed=12` + 3 条 `VIOLATION` → rc=1，未注入回绿 rc=0。
- 同一 `run.sh --inject`（改真实产物）→ `MISSING resolved_by: ISS-366`、`计数不符 … closed 12` 两路 rc=1；`还原后 md5 一致` rc=0；跑后 `md5sum .tao/knowledge/issues-left.yaml` = `7a83f5abf00309ae3ea21dca6e0da185`，与注入前逐字节一致，exit=0。
- `make check-knowledge-refs` → `PASS（0 具体运行期目录引用）` rc=0；**本记录写入后复跑同 rc**。

**抽 5 条独立复核（先查现码、后对逐条表；5/5 结论一致）**

1. `ISS-426` closed：`components/qemu/patches/target/dadao/helper.c.patch:1521,1529` 定义 `RA0_WRITE_MASK` 并在 `helper_ra_store` 对 `idx==0` 掩位；`translate.c.patch:409-412` `store_ra→gen_helper_ra_store`；`components/gem5/patches/src/arch/dadao/inst.cc.patch:279-280` `if (Ra && idx==0) val &= 0x003F…` ⇒ 两平台现码已修。
2. `ISS-469` closed：`helper.c.patch:2555-2558` `cfx_raise_perm(env,pc)` → `cfx_raise(…, pc, pc)`；`node_cfx.cc.patch` 现场 `grep -c "CauseCfxPerm, s.runMode, pc,"` = **5** ⇒ cause_info 已是指令地址。
3. `ISS-373` closed：`tools/infra/check_writer_guards.py:2` 文件头即标 `ISS-373`；`Makefile:1251` `_locked-check` 含 `check-writer-guards`、`:1416` 目标、`:287 install-host-private`；`docs/Process-07:52,84 §2.1`；`tools/infra/private_install.py` 在。
4. `ISS-433` open：`spec/Kaiwu-测试机运行环境.md:164`「`cfx_power`（cfx63）按 DADAO-12 §5.2 通用 trap 规则处理」；`WumingCore.scala.patch:2043-2052` `if (!params.useVM)` 只放 `monitorHa→CFXTRAP`、其余 `enterHmon(ILLI)`（`:2064` useVM 分支才 `enterTrapTo`）⇒ 仍成立。
5. `ISS-448` open：`WumingDecoder.scala.patch:828` `rfRows = Seq(0x4B,0x4B,0x7F,0x7F,…)`；我从 `contracts/opcodes.yaml` 的 opc=0x44 条目**独立推导**契约位图 = `0x4b,0x4b,0xff,0xff,0xc3,0xc3,0xff,0xff`，差异恰在 ftsgnj(ha 0x17)/fosgnj(ha 0x1F) 两格；同文件 `:927/:929` 独立 `is(0x17/0x1F)` 分支 ⇒ 行为无差异、命题仍成立。

**其余核验**

- 关闭 11 条逐条验到现码/产物：`356`→`check_milestone_tasks.py:3-10`；`373/426/469`→见上；`379`→`apply_series.py:140-155` 共享根 rc=2 守卫 + `docs/Process-01:120 §7.1` + `git cat-file a1f850a` = commit；`418`→归档 `m13-qemu-006-…md:74` 且全仓已无 `run_asm_suite.py`；`463`→`private_source.sh` 在、`make_patch.py:57,92` 同守卫；`505`→两份归档在、`m15-retrospective.md:44` 记 ISS-505；`535`→`tests/arch/pmem/pmem_dma.S` + `WumingPmem.scala.patch`；`left-006`→`contract-syscall.md:128` + `syscalls.c.patch:137-143` 选 `-EINTR`；`left-007`→`fetch.py:422-425` 显式拒绝。moot 4 条（356/418/left-006/left-007）前提撤销说明具体可判。
- 待裁 2 条确需用户语义裁定且可判定：`left-027`（投 1:1 `/dev/mem`+devmem mmap，否则定永久 SKIP）、`left-028`（K6 要 `ps` 则 `/init` 挂 procfs，否则从 APPLETS 移除）；实证 `triage.yaml:45-46` SUITE_ENV/SKIP、`suite.yaml:42` expect=SKIP、全仓无 `devmem_is_allowed`；`components/busybox/README.md:22,40` 首版不做 `/proc` + `config.min:34 CONFIG_PS=y`。
- 范围与快照：`git status -uall` 验前/验后均仅 `M .tao/knowledge/issues-left.yaml`、`M 本任务书` 两行；yaml 53 条 id 无增删，改动恰 44 条且只动 `status/resolved_by/closed_in/title`；`ISS-m20-*` 0 条；运行期目录引用 19 条与 HEAD 相同（历史条目，未新增）；完成区 14 行、无运行期路径；reviewer 未做任何 git 提交。
- 脚本口径认可：脚本 `SCOPE` 的 44 个 id 与 HEAD 时该册 `status: open` 集合**逐条相同**（我独立比对，对称差为空）；`EXPECT` 是本次结论值而非现场统计的替代，且注入已证可达红 —— 采纳 engineer 的说明。

**Findings（均非阻断，交 architect 收尾改）**

- F1 完成区「a+b+c=44」记法错（11+4+33=48）：实为 `a+c=44`、`b⊂a`、`d⊂c`；四个计数值本身与现场一致。
- F2 完成区 `--inject` 所记 md5 `899667f4…` 与现文件 `7a83f5ab…` 不符（该次运行无留存日志，疑为末次 yaml 编辑前的旧值）；我已对现文件独立跑 `--inject` 证「注入→双 FAIL→还原→回绿」成立，建议改成现场值或删该 hash。
- F3 行号小偏：`left-027` 的 SUITE_ENV/SKIP 实在 `triage.yaml:45-46`、`expect=SKIP` 在 `suite.yaml:42`（标题写的 44/38 是条目首行）；`ISS-433` 的 `:2042-2053` 实为 `2043-2053`。
- F4 `ISS-379` 的「现码 `make check-arch` rc=0」我**未独立重跑**（需 `install-host`+`build-bootrom` 长构建，未获用户确认），属采信；其机制性指针已独立验到。上列其余证据均为我自跑所得。

**判决：Accepted**（验收 1–4 在 reviewer 自己的重跑下全过；抽样 5/5 一致；硬约束无违反）

