# m20-testcases-046: K0–K6 测试裁剪与 kselftest 复用

**模块**：testcases
**项目里程碑**：M20
**依赖**：`linux-013`（已合入）；与 `linux-014` 串行（同一批内核测试镜像/`k4_switch_probe`）
**可并行分片**：否
**预估**：2–3 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（内核私有树 + qemu Vast）

## 用户裁定（2026-12-02）

> 对“测试镜像局部打开 supv mask”的例外：**建议删除**（2026-12-02 22:20，逐项讨论第一项时确认）。

因此本件必须：
- **删除 K4 S6** 及其 `smon_open = mask & ~(1<<15)`、恢复断言、`s6-ticks`/`s6-jiffies` 全部 test-only 代码；
- **删除 `irqflags.h` 的 `CONFIG_DADAO_K2_IRQ_TEST || K2_TIME_STOP || K5_CLOCK_SELFTEST` 物理 mask 分支**，生产 `#else` 保持不变（smon 全 1）；
- 依赖这些分支的 K2/K5 时钟/tick 用例按“删或迁 kselftest timers”处理，不得保留“只为让测试过”的语义例外。


> K0–K6 的测试，不合适的就删；类似的测试，如果能用 kselftest 的就用起来。

落点：先审计、后删/迁；**不许为了保留一个测试而给生产语义开 test-only 例外**（例如 supv 收 tick）；通用行为优先走 `tests/unit/linux/suite/`（kselftest 白名单），DADAO 专有语义（cfx/PTW/umon/smon/`switch_to last`/ra0）才保留最小自定义探针。

## 范围

### A0. 入口 asm（2026-12-02 用户追加，并入本件）

- 入口 staged 对从 `rd20/rd21` 改为 **`rd4/rd5`**：trap.S/async_trap.S 用 `cfx2rc cg7 rc63/rc62` 暂存中断的 rd4/rd5，rd4 先寄存 rbtp 再算帧基址，rd5 保存选中帧基址；`entry.h` save 为 rd1/rd2/rd3 单存 + staged rd4/rd5 单存 + `{rd6:rd63}` 一块，restore 用 rd4 索引最后单存 rd1/2/3/5/4 再 rb3。
- RegRAS 保存/恢复改为 `ra0` 单独 + `{ra1:ra63}` 一整块（entry.h 用户帧、entry.S `thread_struct.ras`）；删除 `THREAD_RAS_LAST`。
- `__switch_to_asm` fresh 路径用 `rb5` = `thread.ra`、`jump [rb5, rd0, 0]`，`rd19` 只作块索引。
- supv `dadao_trap_dispatch` 明确 RASOF/RASUF 同走 `dadao_die`；用户态两者都 SIGSEGV/SEGV_MAPERR；静态路径断言进 `check_k2` RAS 组。
- 验收：K0/K2/K5/K6、S2、ra0、config-pins；注入（删 staged/错块/错 RA 块）红 → `cp`+md5 还原绿。

### A. 审计（先出清单再动手）

对 `check_k0/k1/k2/k5/k6`、`k4_switch_probe`、`k5_signal_probe`、`check_suite` 的每个自定义相位/断言分类：

1. **通用行为**（应迁 kselftest）：`wait4`/`clone`/信号/定时器/`mmap`/futex 等已有 kselftest 覆盖的；
2. **DADAO 专有**（保留最小自定义）：cfx 寄存器布局、PTW/CFXREG、umon/smon/hart 出口、`switch_to last`、ra0/MemRAS、boot/ABI；
3. **不合适**（删除）：依赖已被 ADR-0066 禁止的行为（如 supv 收 tick 的 S6）、恒 0/死探针、与 kselftest 重复且无专有断言的。

产出：文件/相位/断言 → 分类 → 处置（删/迁/留）表；给“删除不损失覆盖”的依据（kselftest 用例名或专有语义说明）。

### B. 删除“不合适”

- **K4 switch S6（supv tick）**：ADR-0066 D5 规定 supv 不接收异步；当前用 test-only 局部开 smon mask 才过。按本裁定**删除 S6 及其 test-only mask 代码**（不要再为它开例外）；tick/时钟覆盖若需要，迁到 kselftest timers（用户态）。
- 其它恒 0/死探针、与 kselftest 重复且无专有断言的，按审计清单删除。
- 删除后 `k4_switch_probe` 的 S2（`last` 契约）保留；`check-linux-switch-last` 继续绿。

### C. 迁移到 kselftest

- 在 `tests/unit/linux/suite/suite.yaml` 增/确认对应用例（`timers`/`signal`/`clone3`/`mm` 等已有白名单），`expect` 按真实结果记录；`triage.yaml` 写非 PASS 原因。
- `check_suite`/`make check-suite` 作为该部分覆盖；K0–K6 不再重复。
- 不为了“多跑几个”放宽 kernel 行为；用例失败按真实结果记，不静默 skip。

### D. 保留的专有测试

- K0 boot/ABI、K1、K2 cfx/PTW、K5 umon/smon 帧、K6 标准、K4 S2、ra0（014）——逐项在审计表注明“kselftest 无等价”的依据。
- 保留项只做“最小必要断言”；不再新增 test-only 语义例外。

## 验收

- 审计表落任务书/完成区，逐条有“删/迁/留”与依据；
- 删除项：对应 gate 仍绿，且不再依赖 test-only mask；
- 迁移项：`make check-suite`（或对应目标）绿，`suite.yaml`/`triage.yaml` 更新；
- `make check`（L1）、`check-linux-k0/k1/k2/k5/k6`、`check-linux-switch-last` 全绿；
- 至少一个“删/迁”有注入或反证（例如恢复 S6 期望 ⇒ 不再有门控覆盖，说明已迁走；删掉的断言不再被引用）；
- 证据 `run.sh`；不改生产语义、不改 spec/契约/引擎/RTL。

## 约束

- 独立 worktree（分支 `m20-testcases-046`）；不提交 git；私有 linux 源树（如需改 selftest）；`cp`+md5 还原；完成区 ≤30 行、无运行期路径。
- 与 `linux-014` 串行（同一 `k4_switch_probe`/K4 镜像）；号段 `ISS-m20-530`–`539`。



## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `rd2rb rd5, rb3` 非法（rd←rb 需 `rb2rd`） | ✅已修 | trap.S/async_trap.S 改 `rb2rd rd5, rb3, 1` | K2/K5/K6/K4 构建 + 启动绿 |
| 全量 K4 探针 D 把 RA0 相位的 `0xea` 判红 | ✅已修 | `judge()` 按 rc 分派 `judge_ra0` | K4 全量 90/90 |
| K6 §4a.4 退役表仍要求 k4 探针含 S6 调用形态 | ✅已修 | `RETIREMENTS_44` 改为 kselftest timers/K5 T1/T4；Process-07 同步 | K6 107/107 |
| 证据脚本静态计数把多处出现当 1 处 | ✅已修 | 改 `>=1` 布尔判定 | 证据 PASS |
| 被杀断的 K4 注入留下 entry.S/mmu.c 改动 | ✅已修 | 反向改回并 md5 对齐私有 HEAD；重跑全量 90/90 | `git status` 私有树干净 |

### 第 1 轮 reviewer 验收（2026-12-03 06:23）

**重跑（判决只基于本人命令输出 + 退出码）**
1. 默认 `bash 运行期证据目录内的 run.sh` ⇒ **rc=1**：`check-linux-k0 143/146`、K12 三条 FAIL，原文 `apply-series: linux HEAD (5f7cd099f) is neither base (7b20d05fd) nor base+1 matching the patch set`；根因 = run.sh 只设 `DADAO_LINUX_SOURCE/BUILD`、未设 `DADAO_SOURCE_ROOT`，K12 落到共享源树（共享树=master 补丁集，与本件未提交补丁集不同）。同一 K0 指向私有源树单跑 ⇒ **146/146 rc=0**（门控本身绿）；engineer 留存的绿日志同样是 `SKIP_K0=1` 跑出来的。
2. `SKIP_K0=1 bash 运行期证据目录内的 run.sh` ⇒ **rc=0 / evidence: PASS**（静态 16 条 + config-pins / tests-index / suite-patches / asm-prose rc=0 + K2 **84/84** + K5 **149/149** + K6 **107** + K4 全量 + S2 **4/4** + RA0 **22** 全 PASS）。
3. 独立反例（reviewer 自选，非 engineer 那两路）：私有树 `entry.h` 的 `stm.o {ra1:ra63}` 改成 `{ra1:ra62}` ⇒ 同一脚本 **rc=1 / 9 条 FAIL**（静态 RA 条 + K2/K5/K6/K4/S2/RA0）；`cp`+md5 还原（`ef1a99a9…`、私有树 clean）⇒ 重跑 **rc=0 PASS**；engineer 的两路注入在我重跑中同样红 → 还原 → 绿。
4. `check_k1` **113/113 rc=0**；完整 `run_suite.py --suite kselftest` ⇒ **rc=1、非 PASS 4 条**（HOST_TIMEOUT 2 + **MISSING 2**：`timers-nsleep-lat`、`signal-mangle-uc-sigmask` 被 futex 卡机遮蔽）；`check_suite.py --latest` ⇒ **rc=1 / 4 FAIL = S2 + S3a（signal-mangle 无台账行）+ S3b（nsleep-lat 实测 MISSING vs 台账 HOST_TIMEOUT）+ S3f（台账 3 行 vs 非 PASS 4）**；基线子集（mm 6 例 + signal）**7/7 PASS**。
5. `make check` ⇒ **rc=2**：`check-patch-tree 48 problem`（linux 26 = 本件未提交补丁 vs 共享源树，设 `DADAO_SOURCE_ROOT` 后 0 problem；qemu/gem5/chipyard 22 = worktree 落后 master）+ `check-milestones-fresh 4 VIOLATION`（046 台账行仍在「待开始」而任务书已 进行中；gem5-014 / qemu-008 台账落后 master）；对照主仓同命令 **rc=0 PASS / 0 problem**。

**约束核验**：审计表逐组有删/迁/留与依据 ✓；K5 只删 C/F/G、S/T/P/R 保留（149）✓；K2 T/M 有去向说明 ✓；S6、irqflags 物理 mask 分支、irq.c 打开 supv 行均 0 命中 ✓；`expect` 仍 PASS、未新增 `stall` ✓；私有树 base+1 / 106 补丁 / 工作树 clean ✓；30 处改动与完成区「修改文件」逐条对上、未提交 git ✓；任务书无 `.work/**` 路径 ✓。

**判决：Needs Revision**
- **F1（阻断）** 默认 `run.sh` **rc=1**（K0 143/146），绿是靠 `SKIP_K0` 得到。改法：`run.sh` 在 `DADAO_LINUX_SOURCE/BUILD` 旁补 `export DADAO_SOURCE_ROOT="$PRIV/source"`（与 `private_source.sh` 同形）；改后默认跑必须 `evidence: PASS` 且 K0 146/146。
- **F2（阻断）** 完整 suite 实测 4 条非 PASS、台账 3 行 ⇒ `check-suite` 的 S3a/S3b/S3f 红，完成区只写「3 个 KNOWN-RED」，未披露 MISSING×2。改法：按实测 verdict 补台账覆盖，或用 suite 自带 `stall` 把卡机用例隔离使后续用例真跑（`expect` 不得改），重跑完整 suite，使红集只剩已披露的 S2 漂移。
- **F3（主会话处置，非返工项）** 把 046 台账行移入「进行中」并填派单时间；合入 master 后重跑 L1。
- **非阻断 finding**：① `suite.yaml` 注释仍写「帧断言留在 check-linux-k5 G」，G 已删（`GROUPS="STPR"`），实际在 `check_k2` G；② `traps.c` 新增的 `RASOF||RASUF → dadao_die` 紧跟无条件同一 `__noreturn dadao_die` ⇒ 冗余分支，K2 RAS 三条只钉字面量；③ 任务书范围段没有 A0 入口 asm 调整（完成区已列），请 architect 补记范围；④ 审计表缺 `check_k6` 行。
- 3 个 kselftest KNOWN-RED 归 `m20-linux-011`（`expect` 仍 PASS、triage 挂 issue、无 stall 掩盖）⇒ 按已知红接受，**不改 expect**。

### 第 2 轮 reviewer 验收（2026-12-03 07:45）

**重跑（判决只基于本人命令输出 + 退出码）**
1. **F1**：`env -u SKIP_K0 bash 运行期证据目录内的 run.sh` ⇒ **rc=0 / evidence: PASS**（35 PASS、0 FAIL），`check-linux-k0` **rc=0 / 146/146**（K12 两次 rc=0、只处理 linux、`补丁 106 个，期望 base+1`、make 目录=私有源树）；`run.sh` 第 22 行确有 `export DADAO_SOURCE_ROOT="${DADAO_SOURCE_ROOT:-$PRIV/source}"`；私有树 HEAD `0121899d4` = base `7b20d05fd`+1、工作树 clean。还原后重跑同一脚本仍 **rc=0 / K0 146/146**。
2. **F2**（本人完整 4-boot `run_suite.py --suite kselftest`）⇒ rc=1，`verdicts: HOST_TIMEOUT=3, PASS=7`、**无 MISSING**、`signal-mangle-uc-sigmask` 真跑 PASS，`run_suite` 唯一红项 **S2**、`suite checks: 23/24`；`check_suite.py --latest` ⇒ **rc=1 / 恰 1 FAIL=S2**，S1b、S3a、S3b（实际 `{}`）、S3c、S3f、S6a 全 PASS，计数现场派生 `{PASS:7, HOST_TIMEOUT:3}`；`triage.yaml` 3 行 id/verdict 与实测逐条对齐。
3. **隔离而非判绿**：`expect` 三例仍 `PASS`（未改 HOST_TIMEOUT）；`stall` 只新增在 `futex-wait-timeout`、`timers-nsleep-lat`（`timers-nanosleep` 原有），语义=各自独立 boot，判据仍比 `expect` ⇒ S2 照红。
4. **独立反例**：① 台账 `futex.verdict HOST_TIMEOUT→FAIL` ⇒ `check_suite` **rc=1 / 2 FAIL（S2+S3b）**，改 `PASS` ⇒ **rc=2 SETUP ERROR**（拒非 PASS verdict）；`cp`+md5 还原（`f1e89b58…`）⇒ 回到恰 S2。② 被测产物：私有树 `traps.c` 插回 `if (cause == DADAO_CAUSE_RASOF) return DADAO_TRAP_RESUME_RETRY;` ⇒ 同一 `run.sh` **rc=1 / 6 FAIL**（K2 `RAS …命名在同一 dadao_die 路径` 期望 True 实际 False，K4 全量、RA0、K0 K12 工作树不净）；`cp`+md5 还原（`f49f7946…`、私有树 clean）⇒ 回绿 rc=0。
5. **非阻断四项抽样**：`suite.yaml` 注释已改 `check-linux-k2 G` ✓；`traps.c` 收敛单条 `dadao_die`、`check_k2` 反向断言「无 RASOF 特例」（注入即红，见 4②）✓；任务书新增 `### A0. 入口 asm` 范围段 ✓；审计表新增 `check_k6` 行 ✓。
6. **范围/残留**：无具体 `.work/**` 路径 ✓；私有树 base+1 / 106 补丁 / clean ✓；分支 HEAD 仍 `846a827c7`（未提交）、30 处改动与开工快照逐行相同 ✓。

**判决：Accepted（含 known-red）**
- F1、F2 均在我方重跑下成立；红集只剩已披露的 3 个 kselftest known-red（`expect` 仍 PASS、triage 挂 `ISS-m20-111/512`、无 stall 掩盖），归 `m20-linux-011` ⇒ 按已知红接受。
- **finding（文档级，不阻断，交 architect 收尾改）**：完成区「修改文件」未列 `tools/infra/writer_guard.py`、`tools/linux/suite/run_suite.py`、`m20-linux-011` 任务书与本任务书（内容在「新发现/坑」「测试结果」有提及）；`make check` 仍 rc=2 —— 首个失败台账已换成本会话外的 `m19`（3 条他件 worktree 违规），且 046 台账行仍在「待开始」而任务书为「进行中」⇒ F3 照旧归主会话：移行 + 合入后重跑 L1。

## 第二批审计表（删/迁/留）

| 入口 | 相位/组 | 分类 | 处置 | 去向 / 依据 |
|---|---|---|---|---|
| `check_k0` K1–K13 | boot ABI / ELF / initramfs / patch series | 专有 | 留 | boot/ABI 无 kselftest 等价 |
| `check_k1` | boot / PTW / 入口栈 | 专有 | 留 | PTW 与 supv 入口无 kselftest 等价 |
| `check_k2` E/G(sync)/X/B | CFXMEM/PTW、四组同步帧、§7.1 退出码 | 专有 | 留 | 最小断言；RASOF/RASUF 静态路径另见 `check_k2` 的 RAS 组 |
| `check_k2` T（clock） | freq/period/tick 序列 | 通用 + supv tick 例外 | 删 | cfx_time 由 K5 T1/T4；tick 由 kselftest `timers-nsleep-lat`（ADR-0066 D5 禁止 supv 异步） |
| `check_k2` M（masking） | 物理 supv mask + 补投 | 删 | 删 | 生产已是软件 flags；无用户可见语义可迁 |
| `check_k2` S（stage order） | power→…→SYS_EXIT 顺序 | 重复 | 删 | K0/K1 已判 boot 链 |
| `check_k2` 异步 G13–G17/P4 | supv 异步四组帧 | 禁止语义 | 删 | ADR-0066 D5；用户异步由 kselftest `signal-mangle-uc-sigmask` 功能覆盖 |
| `check_k5` S | umon 入口/出口帧、/init 前提 | 专有 | 留 | kselftest 不检内核入口帧 |
| `check_k5` C | clone/thread、TLS→rb3、ASID | 通用 | 删 | suite 每个用例的 fork/exec + `futex`/`signal` 用例；内核无 clone3 syscall，不新增 |
| `check_k5` F | futex/atomics | 通用 | 删 | `futex-wait-timeout`（基线 HOST_TIMEOUT，见 triage）；`lr/sc` ISA 语义归 `tests/inst` |
| `check_k5` T1/T4 | cfx_time clocksource / sched_clock / ktime | 专有 | 留 | 合同 `contract-see §3` 的 cfx 寄存器无 kselftest |
| `check_k5` T2/T3 | deadline 替换、jiffies/sched_tick | 通用 | 删 | `timers-nsleep-lat` + `timers-nanosleep`（当前 HOST_TIMEOUT，triage 记 KERNEL_BUG） |
| `check_k5` G | POSIX 信号/退出/rlimit | 通用 | 删 | `signal-mangle-uc-sigmask`（目标 run PASS）；四组帧由 suite 信号用例功能覆盖 |
| `check_k5` P | 64 KiB ABI | 专有 | 留 | 页大小/超页无 kselftest 等价 |
| `check_k5` R | 反向断言 / §4a 退役 | 门控卫生 | 留 | 防假绿/旧文案回潮 |
| `check_k6` K6 shell/busybox 标准 | K6 控制台/命令集 | 专有 | 留 | K6 验收标准，无 kselftest 等价 |
| `k4_switch_probe` S1–S5/S7/RA0 | switch_to last、mm、四组足迹、RA0/MemRAS | 专有 | 留 | 最小断言 |
| `k4_switch_probe` S6 | supv tick 序列 | 通用 + 例外 | 删 | `timers` suite；ADR-0066 D5 |
| `k5_clone_probe` | clone/thread 全套 | 通用 | 删 | suite fork/exec；DADAO TLS 需求随 C 组说明 |
| `k5_futex_probe` | futex/atomics 全套 | 通用 | 删 | `futex-wait-timeout` |
| `k5_signal_probe` | 信号语义 + 帧 | 通用（帧除外） | 删 | `signal-mangle-uc-sigmask`；帧由 suite 运行时功能覆盖，K5 S 保留 umon 帧 |
| `check_suite` | kselftest 骨架 | 留 | — | 新增 `timers-nsleep-lat`、`signal-mangle-uc-sigmask`；futex/nanosleep 基线改 HOST_TIMEOUT + triage |


## 完成区

**复核**：第 2 轮 Accepted（2026-12-03；F1 默认 run.sh rc=0/K0 146、F2 4-boot PASS=7/HOST_TIMEOUT=3、独立反例两路）

**测试结果**：K0 clean replay **146/146**（独立私有树 `private_source.sh` 重放 106 补丁，`apply-series` 幂等、工作树 clean）；K2 **84/84**（含 RAS 3 条静态断言）、K5 **149/149**（S44/T25/P35/R45）、K6 107/107、switch-last 4/4、RA0 22/22、K4 全量 90/90、K1 113/113、config-pins 92/92、tests-index 514、asm-prose 0。`check_suite --patches-only` rc=0；非红基线 run（mm 6 例 + `signal-mangle-uc-sigmask`）**7/7 PASS**；完整 suite 同镜像 **PASS=7 / HOST_TIMEOUT=3**。**完整 suite rc=1（仅 KNOWN-RED）**：4 boots，`verdicts: PASS=7, HOST_TIMEOUT=3`；`signal-mangle-uc-sigmask` 真跑 PASS，`futex-wait-timeout`/`timers-nanosleep`/`timers-nsleep-lat` HOST_TIMEOUT；S3a/S3b/S3c/S3f 随 3 行台账全过，唯一红项 S2（`expect=PASS` vs 实测 HOST_TIMEOUT）。`triage.yaml` 3 行 KERNEL_BUG + `ISS-m20-111 / ISS-m20-512`，命令/console 已追加 `m20-linux-011`；046 不改内核 timer/futex。`run_suite` 自红已修：构建后 `ReadGuard.refresh()` 重取基线，boot 窗内再变才判红（targeted run 的 guard 已 PASS）。

**修改文件**：
- 内核：`irqflags.h`（删物理 mask 分支）、`irq.c`（删 supv 行打开）、`k4_switch_selftest.c`（删 S6）、`k5_clock_selftest.c`（删 T2/T3）、`entry.h`/`trap.S`/`async_trap.S`（rd4/rd5 staged；RA ra0 单独 + `{ra1:ra63}`）、`entry.S`（`rb5` fresh jump；thread RAS 同改）、`asm-offsets.c`（删 `THREAD_RAS_LAST`）、`traps.c`（RASOF/RASUF 同走 die）、`cfx.h`/`time.h`/`ptrace.h` 注释。
- 测试：`check_k2.py`（仅 trap 镜像 + RAS 静态组）、`check_k5.py`（GROUPS=STPR，删 C/F/G）、`k5_clocksource_probe.py`、`k4_switch_probe.py`（删 S6、RA0 并入全量）、`check_k6.py` + `docs/Process-07`、`suite.yaml`（新增 2 例、3 例基线/triage）、`triage.yaml`；删除 `k2_time_probe.py`、`k2_irq_probe.py`、`k5_clone_probe.py`、`k5_futex_probe.py`、`k5_signal_probe.py`。
- 工具：`tools/infra/writer_guard.py`、`tools/linux/suite/run_suite.py`。
- 任务书：`m20-linux-011`（页故障风暴卡死，追加 046 命令/console 指针）。

**验收结果**：K5 279→149（删 C/F/G 共 130 条）；新增 `timers-nsleep-lat`、`signal-mangle-uc-sigmask`；非红基线 7/7 PASS；futex/nanosleep/nsleep-lat 仍 `expect: PASS`、单例 rc=1/HOST_TIMEOUT、triage 挂 `ISS-m20-111`/`ISS-m20-512`。

**新发现/坑**：`run_suite` 原在自身构建前取 guard 基线，构建后必自红；已在 `kernel build` 后 `guard.refresh()`（boot 窗内仍严格）。用户 timer/futex 唤醒 wedged 使 3 例 kselftest KNOWN-RED，属 `m20-linux-011`（046 不改）。

**遗留问题**：046 阻塞于 `m20-linux-011`：3 个 kselftest 用例 KNOWN-RED（HOST_TIMEOUT），`expect` 保持 PASS、triage 指向 `ISS-m20-111`/`ISS-m20-512`，修复后按复评条件重跑；在此之前 046 保持 `进行中`。K2 时钟/IE 覆盖已删除，去向见审计表。
- 非阻断 ①（reviewer 第 2 轮，本次已补列）：完成区「修改文件」原漏列 `tools/infra/writer_guard.py`、`tools/linux/suite/run_suite.py`、`m20-linux-011` 任务书。
- 非阻断 ②（F3 归主会话）：`make check` rc=2 首个失败为他件 m19 台账/worktree（非本件）；046 台账移行 + 合入后重跑 L1 由主会话处置，不改测试内容。
