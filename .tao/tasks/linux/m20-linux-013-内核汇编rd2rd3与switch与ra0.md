# m20-linux-013: 内核汇编清理——rd2/rd3 退出内核、switch_to 汇编化、ra0 初始化与 RASOF 处理

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-012`（模型迁移；本件在其分支/合并之后开工，linux 单写者）
**可并行分片**：否（同一批入口/切换汇编）
**预估**：2–4 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**复核**：第 2 轮 Accepted（2026-12-02；3 条非阻断已处理）
**执行环境**：本地（内核私有树 + qemu/gemv Vast）

## 用户裁定（2026-12-02）

1. **`rd2`/`rd3` 不应在内核中被使用**：把内核汇编里的这类使用清理掉（`rd2–rd3` 在 `contract-abi` §1.2 是 reserved：调试/测试保留、编译器不得分配）。
2. **`switch_to` 改为汇编实现**，用**参数寄存器**（`rb16`/`rb17`）承载 `prev`/`next`，返回值走 ABI 指针返回寄存器 `rb8`（`contract-abi` §4.4；`rd0` 是硬连零，不能用）。不再用 `thread_struct.last` 内存通道，也不再用 C 局部 `prev` 当返回值。
3. **内核在最开始的汇编就初始化 `ra0`，不使用 MemRAS**：内核上下文 `RACNT=0`、`MRPTR=0`；**若仍触发异常（RASOF/RASUF），`cfx_smon` 要做出相应处理**（识别、诊断、不能静默或写坏内存）。

## 现状（现场派生）

- `rd2`/`rd3` 在内核汇编中的出现（行数）：`trap.S` 93、`async_trap.S` 47、`include/asm/entry.h` 45、`k4_switch_asm.S` 37、`entry.S` 21、`head.S` 5；合计约 250 行。
- 入口 bootstrap 目前**依赖 cfx `cg7` scratch** 暂存 `rb3`/`rd2`/`rd3`（`entry.h` 注释与 `trap.S` 头注释；spec §2.2.5「进程上下文切换」第 4 步也要求保存/恢复 `cg7` 暂存寄存器）。本件要改掉“用 `rd2`/`rd3` 当 staged 寄存器”的形状，需要先设计替代的 staged 寄存器对（例如 `rd30`/`rb31`，其用户值先落到 `cg7` scratch），并证明用户 `rd2`/`rd3` 仍逐位往返。
- `switch_to` 现状：C `__switch_to()` 调 `dadao_switch_to_asm(prev_thread,next_thread)`，`return prev` 的 C 局部是坏的；已用 `thread_struct.last` 临时修（`m20-linux-012`），本件改为汇编返回值并删除该字段。
- `ra0` 现状：内核从未设置 `MRPTR`，`thread_struct.ras` 对新任务清零；trap 入口把用户 `ra0` 原样存入 `pt_regs.ra[0]`，**未把内核自己的 `ra0` 清零**。`RASOF`/`RASUF` cause 已定义（`trap.h` 1<<10/1<<11），`traps.c` 有名字表与用户异常分类；内核态 RASOF 的处理路径需核实并补齐。

## 目标

### A. `rd2`/`rd3` 退出内核汇编

1. 选一对**可 staged 的替代寄存器**（不得是 `rd2`/`rd3`；建议 `rd30`/`rb31`，其用户值在最早入口处先写 `cfx_* cg7` scratch，再作为 base/index 使用），重写 `entry.h` 的 save/restore、`trap.S`/`async_trap.S` 的 bootstrap、`entry.S` 的 switch、`head.S` 的 .bss 循环、`k4_switch_asm.S` 的自测 staging。
2. 保证用户 `rd2`/`rd3` 仍通过 `pt_regs.rd[2]/rd[3]` **逐位往返**（K5/M46 的寄存器快照检查必须过）；不得因为“内核不用”而丢失用户值。
3. 完成后 `grep -nE '\\brd[23]\\b' arch/dadao/kernel/*.S arch/dadao/include/asm/*.h` **内核 scratch 为 0**；字面命中 **29 行**（`trap.S` `.rodata` 用户测试程序 24、`entry.h` 用户 `rd2`/`rd3` 存/恢复 4（A.2 必留）、`ptrace.h` 注释 1），完成区须按此归因、不得写成「字面 0」。
4. 若替代方案需要改 `spec/DADAO-12 §2.2.5` 的 cg7 暂存语义，**先停**：版本号与规范语义由用户裁定。

### B. `switch_to` 汇编化

1. `__switch_to(prev,next)`：`rb16=prev`、`rb17=next`；保存/恢复 `sp/fp`、`rd32–rd63`、`rb32–rb63`、完整 RAS；**不写 `rd2`/`rd3`**。
2. 返回值：asm 在恢复 incoming 后把 **`prev` 任务指针**放进 `rb8`（指针返回寄存器），`ret` 回 C；C 侧 `last = __switch_to(prev,next)` 拿到本次换出的任务。
3. fresh task（`thread.ra != 0`）：asm 把 `prev` 放进 `rb16`（第一个地址参数）后跳到 `thread.ra`；`dadao_ret_from_fork(struct task_struct *prev)` 直接 `schedule_tail(prev)`。跳转基址用**非 rd2/rd3 的零基址寄存器**（如 `rb5`/`rb4`），不得用 `rb0`（它是 IP，不是零）。
4. 删除 `thread_struct.last` 与 `dadao_current_after_switch()`；`__switch_to` 的 C 半只保留 `dadao_user_stack_top`/`irq_flags` 的 bookkeeping（或按需挪进 asm，但不得再引入 C 局部返回值）。
5. 证明：K6 启动不再出现 `local_prev != outgoing`；K5/K6/K0/K2 全绿。
6. **补门控覆盖（linux-012 复核缺口）**：`m20-linux-012` 的注入②（把 `last` 改回旧形态）在现有 `run.sh --kernel` 内**不可达**——唯一断言 S2 在 `k4_switch_probe.py`，未接任何 `check-*`。本件必须把“切换后 `last == 本次 outgoing`”做成**可达 FAIL** 的断言（把 `k4_switch_probe.py` 的 S2 或等价探针接进 `check-linux-k4`/`check_k6`），并注入旧形态证明红、还原回绿。
7. **顺带收 ⑤**：`k5_signal_probe.py` 新增的两条静态断言（无 `trap cfx_smon` 下沉、返回走 `escape cfx_umon`）纳入 `check_k5` 的 `GROUPS`（或等价门控），否则它们只在独立运行时可达。④ 两个 m18 async 探针在删打印后行计数恒 0：接入门控或删掉死探针，二选一并说明。

### C. `ra0` 初始化、禁用 MemRAS、RASOF 处理

1. **最早汇编初始化**：内核启动的最早汇编（`head.S` `_start`）显式 `ra0 = 0`；每次 trap/async 入口在**保存用户 `ra0` 到帧之后**，把内核上下文的 `ra0` 置 0（`RACNT=0`、`MRPTR=0`），出口从帧恢复用户 `ra0`。内核永不使用 MemRAS。
2. **RASOF/RASUF 处理**：确认 supv 下的 RASOF 同步异常进入 `cfx_smon`；在 `traps.c` 里给出明确诊断（cause/cause_ip/当前深度），不得静默返回或写坏内存。若是内核 bug 导致的深度超限，按 panic 处理（给出可定位信息）。
3. **回归用例**：用户态用 `rd2ra` 设置 `MRPTR != 0`（指向自己的缓冲区），再触发一次深内核调用；证明内核不会向用户缓冲区写 RAS 条目；另造一个内核深度 >63 的注入用例，证明进入 `cfx_smon` 且诊断正确。
4. 与 `ISS-m20-513` 对齐，完成后关闭或注明剩余。

> **范围移交（2026-12-02 用户裁定）**：ra0 的两个**运行时**回归（用户 MRPTR 深调用、内核深度 >63）需 `CONFIG_DADAO_RA0_SELFTEST` 专用镜像 + config-pins 同步 + M46 新相位，移交 `m20-linux-014`；本件只保留代码实现与静态复核，不阻塞。

## 验收

- `grep` 证据：`rd2`/`rd3` 内核 scratch 0 处；字面 29 行按「用户程序 / 用户寄存器存恢复（A.2）/ 注释」逐项归因；
- `switch_to` 汇编返回值：K6 启动 mismatch 0；新任务 `ret_from_fork(prev)` 正确；删除 `thread_struct.last` 后 K0/K2/K5/K6 全绿；
- `last` 门控：旧形态注入（`schedule_tail(current)`/`return prev`）⇒ 门控红；还原 ⇒ 绿；
- ⑤ 两条静态断言纳入 `check_k5` 组；④ m18 async 探针接门控或删除；
- `ra0`: 启动/入口清零、出口恢复；用户 `MRPTR != 0` 不进内核；RASOF 用例进入 `cfx_smon` 有诊断；
- `check-linux-k0/k2/k5/k6`、`check-modules`；注入（回退 `ra0` 清零 / 回退 `rb8` 返回）各红，`cp`+md5 还原回绿；
- 证据 `run.sh`；不改 spec/契约/引擎/RTL；若要改 spec 语义/版本，先停「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-013`，从 `m20-linux-012` 合并后的 master 起）；不提交 git；私有 linux 源树；还原 `cp`+md5；完成区 ≤30 行、无运行期路径。
- 号段 `ISS-m20-520`–`529`。

## 完成区

**测试结果**：K0 **146/146 rc=0**；K2 **170/170 rc=0**（含 R 组）；K5 **288/288 rc=0**；K6 **107/107 rc=0**；全量 k4 switch 探针（S1–S7）**54/54 rc=0**；S2 门控 `check-linux-switch-last` **rc=0，4/4**（S2 三行 + 内核无自报 FAIL）；S6 `s6-ticks/s6-jiffies` 均 **3/3**，`smon_mask` 前后均 `0xffffffffffffffff`。注入：S2 删 `rb2rb {rb8},{rb18}` ⇒ 红，`cp`+md5 还原 ⇒ 绿 4/4；9 处 needle（K2 6、k4 3）逐一 `count==1`、注入红、还原绿；k4 还原红集为空。
**证据**：运行期证据目录内 `run.sh`（默认 **11/11**；`--inject` **14/14** = 默认 11 + S2 delta + K2 6 路 + k4 3 路，均 cp+md5 还原）。
**已做**：删孤儿声明 `dadao_current_after_switch`（源+补丁）；9 处注入 needle 改用 `rd20`/`rd19`；`judge_s2_only` 增「内核无自报 FAIL 行」断言；S6 在 `CONFIG_DADAO_K4_SWITCH_SELFTEST` 镜像内**局部**打开 smon 物理 TIMER 位（进 S6 先断言全 1、只开 bit15、结束恢复并断言全 1；test-only，ADR-0066 D5 例外；**生产内核 `cfx_smon cg15 rc2` 仍全 1**；S6 新增的两行 `dadao_early_printf` 为 test-only 自检报告、非生产调试打印），并加 `s6-smon-mask-closed/restored` 两条检查；`cfx.h`/`ptrace.h` staged 对注释改 `rd20`/`rd21`；`no-ra-restore` 判据接受更早的 RASUF/RASOF 具名终止。既有 rd2/rd3 清理、`switch_to` 汇编、ra0 入口清零/出口恢复保持不改。
**修改文件**：`components/linux/patches/arch/dadao/**`（entry.h/processor.h/setup.h/async_trap.S/entry.S/head.S/k4_switch_asm.S/k4_switch_selftest.c/process.c/trap.S/cfx.h/ptrace.h）；`tests/unit/linux/{k4_switch_probe.py,check_k2.py,check_k5.py}`；删 `tests/unit/linux/{m18_async_return_probe.py,m18_async_ret_probe.py}`；`Makefile`（`check-linux-switch-last`）；`components/linux/changelog.md`；本任务书。
**已移交**：rd2/rd3 用户往返无可达 FAIL 断言（reviewer 反例：删 `entry.h` 的 `st.o rd2` 后 `check_k5 --only G` 仍 31/31）→ `m20-linux-014`（`ISS-m20-521` 已登记）；ra0 两个运行时回归 → 014；`wait4(-1)`/111 → 011。
**遗留**：`ISS-m20-513` 保持 `open`——MemRAS **按用户裁定不启用**（内核不分配、`MRPTR=0`），RASOF/RASUF 进 `cfx_smon` 现有 `dadao_die` 诊断；两个运行时回归（用户 MRPTR 深调用、深度 >63）已移交 `m20-linux-014`，由 014 关闭，或按「设计不启用 MemRAS」在 014 完成后关闭。`m20-linux-014`/`m20-linux-011` 两项如上；`check-modules` 未跑（L2 装共享根，本件未动安装面），S2 门控本身已绿。S6 不再 known-red。
**新发现/坑**：K0 clean replay 需同级 `musl` 与 `build/busybox` 产物，否则 K7/K8 报 SetupError（非内核红）；`make` 用 `$(SDK_DIR)/writers` 覆盖 `DADAO_WRITER_STATE_DIR`；K2 `--inject` 只支持整批，定向注入用证据目录 harness；`grep rd2/rd3` 内核源 **29** 处＝trap.S 24（`.rodata` 用户程序）+ entry.h 4（用户 rd2/rd3 存/恢复，A.2 必留）+ ptrace.h 1（注释），内核 scratch 0（复核时 30 含 cfx.h 注释，已改 rd20/rd21）。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-02，大改档）

**重跑（reviewer 亲自执行，均在仓库根；被测源树注入一律 `cp` 备份 + md5 对账后还原）**
- `make check-linux-switch-last` → **rc=0，3/3**（S2 行存在 / 4/4 / back_bad=0）。
- 注入：删 entry.S 的 `rb2rb {rb8},{rb18}` → **rc=2**、`[FAIL] S2 双任务行存在`；`cp` 还原 md5 相等 → 复跑 **rc=0，3/3**。
- `python3 tests/unit/linux/check_k5.py --only G` → **rc=0，31/31**；注入 `escape cfx_umon`→`trap cfx_umon,0` → **rc=1（23/31，`⑤ 用户返回走 escape cfx_umon` 红）**；还原 md5 相等 → **rc=0，31/31**。
- `make check-linux-k0` / `k2` / `k5` / `k6` → **全 rc=0**：**146/146**、**170/170**（含 R 组 4/4）、**288/288**（G 31/31）、**107/107**。
- `grep -nE '\brd[23]\b'`（内核源树 `arch/dadao/kernel/*.S` + `include/asm/*.h`）**30 处**：trap.S 24（`.rodata` 用户程序）、entry.h 4（用户 rd2/rd3 存/恢复，A.2 必留）、cfx.h 1、ptrace.h 1（后两者为注释）⇒ **内核 scratch 0 处**；完成区「30 处全在 trap.S .rodata」归因有误。
- ④ 两个 m18 探针已删，仓库内无活引用（仅 archive/旧任务书/changelog 历史行）。
- 独立反例①：staged 对改回 `rd2` ⇒ 上述 grep 30→32，还原回 30、md5 相等；独立反例②：删 entry.h 用户 `st.o rd2` 存帧 ⇒ **`check_k5 --only G` 仍 31/31 rc=0**（构建确已生效）⇒ 用户 rd2 往返**无可达 FAIL 断言**，记为门控缺口（转 014 或补断言），不作本件失败。
- 采信项：完成区的 106 补丁与私有树 base+1 clean 由我方独立复核（100 个 new-file 补丁逐行与源树一致、`rev-list --count`=1、`status` 空）；`check-modules` 未跑（L2 装共享根，本件未动组件安装面）。

**约束核验**：16 文件、未提交、无 spec/契约/引擎/RTL/tests-arch 改动、无新增调试打印 ✓；`thread_struct.last` 与 `dadao_current_after_switch()` **定义**已删 ✓；`rb16/rb17`+`TASK_THREAD`、旧路径 `rb8=prev`+`ret`、fresh `rb16=prev`+`rb5` 零基址跳 `thread.ra`、`schedule_tail(prev)` ✓；asm-offsets 由 `asm-offsets.c` 现场 `offsetof` 生成、每次构建重算 ✓；`_start` 首条 `rd2ra ra0,rd0,1`、入口先存用户 ra0 再清、出口 `ldm {ra0:ra62}` 恢复、未启用 MemRAS、RASOF/RASUF 仍进 `traps.c` 的 `dadao_die` ✓。

**判决：Needs Revision**（三项指名）
1. **残留（阻断）**：`arch/dadao/kernel/process.c` 仍留孤儿声明 `static noinline struct task_struct *dadao_current_after_switch(void);`，构建实报 `warning: unused function 'dadao_current_after_switch' [-Wunused-function]` —— 违反本件「无 `dadao_current_after_switch` 残留」。改法：删该行 → 重导 `components/linux/patches/arch/dadao/kernel/process.c.patch` → 重跑 K0/K2/K5/K6。
2. **注入点失效（门控/断言，阻断）**：9 处 needle 未随 staged 对改名——`check_k2.py` 6 条（no-ra-save / no-rf-save / no-rf-save-irq / no-rf-restore / no-ra-restore / ra-last-slot-off-by-one）与 `k4_switch_probe.py` 3 条（no-rd32-save / restore-wrong-order / no-rbtp-save）仍写 `rd2`，实为 `rd20`/`rd19`；`--inject` 会报「注入点不唯一（0 处）」/「注入点不存在」而由绿转红。改法：needle 改为现行文本，各跑一次注入→红→还原→绿。
3. **S2 门控镜像自报 FAIL 被忽略（需 architect 裁定）**：我方实测 console `K4 check s6-ticks want=0x3 got=0x0 FAIL` + `K4 switch FAIL: s6-ticks=0x0 code=0x44`（退出 68），门控只判 S2 三行故 rc=0；工程师首版含「S2 镜像正常退出」断言、见 68 后删除。S6/S7 不在本件验收且无基线、无法判定是否本件回归，但门控至少应判「内核无自报 FAIL 行」，S6 归属交 architect。

### 第 2 轮 engineer 自审（2026-12-02，返工后）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 孤儿声明（阻断） | ✅已修 | `process.c` 删除声明并重导补丁 | 源/补丁 grep `dadao_current_after_switch` 0 命中；K0/K2/K5/K6 复跑绿 |
| R2 9 处 needle 失效（阻断） | ✅已修 | `check_k2.py` 6 + `k4_switch_probe.py` 3 改 `rd20`/`rd19`；`no-ra-restore` 判据接受前置 RASUF/RASOF | 9×`needle count=1`；K2 6 路注入红、还原回绿；k4 3 路注入红、还原失败集==基线（仅 `s6-ticks`） |
| R3 S2 忽略内核自报 FAIL（阻断） | ✅已修 | `judge_s2_only` 增「内核无自报 FAIL 行」断言；S6 加 test-only smon TIMER mask 例外，镜像不再自报 FAIL | 基线 **rc=0 4/4**；删 `rb2rb {rb8},{rb18}` ⇒ 红、`cp`+md5 还原 ⇒ 4/4；S6 `ticks=3/jiffies=3`、mask 恢复全 1 |
| D1 完成区归因/计数错误 | ✅已修 | K2 改 170/170、K5 改 288/288；29 处归因 + 注释口径 | `grep -nE '\brd[23]\b'` 现场统计 |
| D2 staged 对注释过时 | ✅已修 | `cfx.h`、`ptrace.h` 注释改 `rd20`/`rd21` | grep 命中；补丁重导 |
| S6 与 ADR-0066 D5 冲突 | ✅已修 | `k4_switch_selftest.c` 的 S6 局部打开 smon 物理 TIMER 位、跑完恢复全 1，新增 closed/restored 检查 | `s6-ticks=3`、`s6-jiffies=3`、mask `0xffff…ffff` 前后一致；全量探针 54/54；S1–S5/S7 与生产镜像不改 |
| L2 rd2/rd3 往返无可达 FAIL 断言 | ⏸转 014 | 记录 reviewer 反例（删 `st.o rd2` 仍 31/31） | 建议 `ISS-m20-521`；用户已定 014 承接 |

### 第 2 轮 reviewer 验收（2026-12-02，大改档）

**上轮 3 阻断逐条（均我方实跑）**
1. **孤儿声明已清**：源树/补丁/`tests`/`Makefile` 中 `grep dadao_current_after_switch` **0 命中**；四门控构建日志无 `unused function` 警告；证据 `run.sh` 静态断言「孤儿声明/定义已删」PASS。
2. **9 处 needle 已修**：带 `DADAO_LINUX_SOURCE` 现场 `count` **全=1**（K2 6 + k4 3）；`run.sh --inject` **rc=0，checks=14 fails=0**，逐条明细——K2：`no-ra-save`/`no-ra-restore`/`ra-last-slot-off-by-one` → RASUF 具名终止、`no-rf-save` `frame_first=64`、`no-rf-save-irq` `frame_mm=17 at=64`、`no-rf-restore` `after_first=96`，均「G 组真红 → `cp`+md5 `d1a8cfdf` 相等 → 还原后 0 失败」；k4：baseline red=`[]`，`no-rd32-save`→`s1-roundtrip` 红+died、`restore-wrong-order`→died、`no-rbtp-save`→`s5-a-frame` 红，均「md5 相等 → 还原红集 `[]==baseline`」。
3. **S2 门控已收口**：`judge_s2_only` 现 4 断言（新增「内核无自报 FAIL 行」，扫 `K4 switch FAIL` 与 `K4 check … FAIL`）；纯默认 `run.sh` **rc=0，checks=11 fails=0**（S2 `PASS=4 FAIL=0`、S6 三行命中）；`s2_inject` baseline 4/4 → 删 `rb2rb {rb8},{rb18}` ⇒ `S2 双任务行存在` FAIL → 还原 md5 `67dc753f` 相等 → `fails=[]` == baseline。

**再核（现场派生/我方实跑）**：K0 **146/146**、K2 **170/170**、K5 **288/288**、K6 **107/107**、全量探针 S1–S7 **54/54 rc=0**；`run.sh` 默认 **rc=0 (11/11)**、`--inject` **rc=0 (14/14)**。字面 `rd[23]` **29** = trap.S 24（行 729–1321 全在 `.rodata`）+ entry.h 4（用户 rd2/rd3 存/恢复）+ ptrace.h 1（注释），内核 scratch **0**；`cfx.h`/`ptrace.h` 注释已改 `rd20`/`rd21`；A.3 口径已改为「scratch 0 + 29 行逐项归因」。S6 test-only：`k4_switch_selftest.c` 仅 `CONFIG_DADAO_K4_SWITCH_SELFTEST` 编译，mask 语义 1=屏蔽，`smon_open=mask&~(1<<15)` 只开 TIMER、进断言 `~0UL`、恢复写回并断言全 1；生产分支注释明写 stays all ones、本件未碰 `irqflags.h`；任务书/changelog 已写 test-only 与 ADR-0066 D5 例外。范围：20 文件、无 spec/契约/引擎/RTL 越界；私有树 base+1 clean（`rev-list`=1、`status` 空）、补丁与 `series` 均 106；未提交（HEAD 未动、staged 0）；完成区 10 行。证据脚本审核：`run.sh` 仓库根判据我方在主工作树实跑 **rc=2 拒绝**；三 harness 断言均有可达 FAIL、无恒真、`cp`+md5 还原。

**独立反例（自选：删 S6 的 mask 恢复行）**：注入 `dadao_irq_mask_row_write(smon_mask)` → **rc=2，`[FAIL] S2 内核无自报 FAIL 行`：`s6-smon-mask-restored want=0xffffffffffffffff got=0xffffffffffff7fff` + `K4 switch FAIL … code=0x44`**；`cp`+md5 `d2f4f474` 相等 → **rc=0，4/4**。

**判决：Accepted**（3 阻断全清、再核项全过、独立反例红→绿）。非阻断 finding：① `ISS-m20-513` 仍 `open`，任务书 C.4「完成后关闭或注明剩余」未落实到完成区，交 architect 关闭或注明（ra0 运行时回归已在 014）；② rd2/rd3 用户往返仍无可达 FAIL 断言（上轮反例 rc=0），已转 014，建议的 `ISS-m20-521` 尚未落册；③ 文档级——changelog/任务书建议直述一句「生产 `cfx_smon cg15 rc2` 仍全 1」，S6 新增两行 `dadao_early_printf` 为 test-only 自检报告（断言依据），非生产调试打印。
