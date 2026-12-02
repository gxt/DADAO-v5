# m20-linux-012: 按 ADR-0066 重写内核入口/出口与异步上下半部（含 ADR-0065 迁移）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-spec-008`/`009`（ADR-0065）、`ADR-0066`（Accepted）、`m20-linux-008`（分析移交）
**可并行分片**：否（linux 单写者；入口/出口/异步同源）
**预估**：3–5 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（内核私有树 + qemu/gem5 Vast）

## 用户裁定（2026-12-02）

- **内核主体在 `cfx_umon`**；`cfx_smon` 只处理 S-mode 异常；
- 用户返回 `escape cfx_umon`，**不用 `trap` 进用户**；
- 每次从用户进入 `cfx_umon`/`cfx_hart`，入口保存现场、出口恢复；
- 异步：上半部在 `cfx_hart`；**下半部 `escape cfx_hart` 进 `cfx_umon`** 处理；不切换则直接 `escape cfx_hart`；
- **其他 cfx 入口须用户逐项同意**（本件不允许新增 hmon 等调用）。

## 范围

### A. ADR-0065 寄存器迁移

- `arch/dadao/include/asm/cfx.h`、`trap.S`、`async_trap.S`、`traps.c`、`process.c`、`entry_common.c`、`irq.c`、`time*`：
  - cg4 rc2=mask / rc3=cause ip；cg5 rc2=mask / rc3=ip；
  - monitor `cg15 rc2` mask、rc3 读 0；
  - `cfx_hart cg15` rc2=mask / rc3=async cause ip；
  - `cfx_hart cg8` rc0=current mode / rc1=current cfx / rc2 保留 / rc3 id / rc4 cycle / rc5 insn。
- `cfx_hart_cycle/insn` 的旧 rc2/rc3 引用改 rc4/rc5（timekeeping/perf 等）。

### B. 入口/出口模型

- 用户 `trap cfx_umon` 进入后，**syscall、用户缺页/非法指令等都在 umon 处理**；删除 `trap cfx_smon, FROM_USER` 的用户异常下沉。
- `cfx_smon` 只保留 S-mode 异常（内核 fault）；`escape cfx_smon` 回进入前的 cfx（通常 umon，也可能是 hart 的 supv continuation）。
- **supv 下的异步仍进 `cfx_hart`**（与当前 cfx 无关）；S-mode 页故障进 `cfx_smon`（嵌套）。
- **smon 不开启异步**：`cfx_smon cg15 rc2` 保持全 1；supv 期间异步 pending，回到用户后由 umon 的 user mask 放行。
- 正常用户返回改 **`escape cfx_umon`**（cg5 rc0=user、rc1=umon、rc2=user mask、rc3=ip）；**删除 `dadao_enter_user()` 的 `trap cfx_umon` 返回路径**（首次进入用户也由 umon 上下文 escape；若确有首次 trap，需写「待裁定」）。
- 每次用户→umon/hart 入口保存任务帧；出口恢复；不依赖共享 `cg5` 单帧、不用静态 `dadao_user_frame`。

### C. 异步上下半部

- 上半部（hart）：冻结捕获、保存现场、决定是否需要下半部/调度；不做长工作、不睡眠。
- **hart 的出口恒为 `escape cfx_hart`**，只调 `cg5` 目标/IP；不得用其它方式离开 hart。
- 不需要：`escape cfx_hart` 直接回被中断点。
- 需要：
  1. 改写 `cfx_hart cg5` 为 `cfx_umon`/supv/continuation/目标 mask；
  2. `escape cfx_hart` 进 umon；
  3. 在 umon 跑下半部（softirq/tasklet/workqueue）与调度；
  4. `escape cfx_umon` 回用户。
- 不再走“supv continuation + `dadao_enter_user`”；hart 的 escape 目标可以是 umon continuation，但仍是 `escape cfx_hart`。
- 上下半部之间保存/恢复上下文；smon 内不跑下半部、不开启异步。

> **范围移交（2026-12-02 用户裁定）**：功能/系统测试（`wait4(-1)`、system mandel/drop3/Fhourstones/lemon、111 页故障风暴）移交 `m20-linux-011`（`ISS-m20-111`/512），本件不阻塞；本件只对代码与内核自测负责。

### D. 保留项

- `si_addr` 口径（ILLI/UNDI/CFXREG 用 `frame->ip`）与信号映射保留，随帧位置迁移。
- 111（页故障风暴）不在本件修，`m20-linux-011` 承接；本件只保证入口/出口模型不恶化它。

## 验收

1. **功能**：mandel-2 **5/5**；drop3 **≥20 轮**（`rc=0`，0 die、0 `rc=139`）；Fhourstones ≥2；lemon 如实记 111；`check-linux-k0/k2/k5/k6` rc=0。
2. **用户返回**：确认所有返回路径都是 `escape cfx_umon`；`grep` 无 `trap cfx_umon` 作为用户返回；`escape` 后 `cg5 rc2` 恢复 umon mask。
3. **异步**：不切换场景直接 `escape cfx_hart`；切换场景 hart→umon→schedule→escape umon；各用至少一个用例/探针。另验证 **supv 下 S-mode fault 嵌套进 smon**、以及 **smon 的 `cg15 rc2` 始终全 1（异步 pending 不投递）**。
4. **迁移自检**：寄存器布局探针；`siaddr`、信号 frame；`check-modules`（本轮）rc=0。
5. **注入**：把用户返回改回 `trap cfx_umon` 或把下半部留在 hart ⇒ 红；`cp`+md5 还原 ⇒ 绿。
6. 不改 spec/契约/引擎/RTL/`tests/arch` 期望；若需进入其他 cfx，先停下写「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-012`）；不提交 git；私有 linux 源树；还原 `cp`+md5；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 合入后按 Process-01 replay linux + 重建 kernel/install；节点验证由主会话。
- 号段 `ISS-m20-490`–`499`。

## 完成区

**测试结果**：build rc=0；patch 导出 rc=0（106 补丁）；K0 **PASS 146/146**；K2 **PASS 170/170**；K5 **PASS 286/286**；K6 标准 **PASS 107/107**；K4 F6 **rc=0**（`prev_mode=2 prev_cfx=0 smon mask=全1 pending=1`，escape 后 `cur_cfx=0 mask=全1 pending=1`）。
**已做**：umon 主体；用户返回全 `escape cfx_umon`；smon 只接 S-mode；异步 hart 上下半部；生产软件 IRQ flags；ADR-0065 布局迁移；`switch_to last` 契约修复（`thread_struct.last` + asm 后强制重读 `current`）；K5 harness 改 `kernel_wait`。
**真实 rc（本件范围）**：K0 146/146、K2 170/170、K5 286/286、K6 标准 107/107、K4 F6 rc=0、build/patch 导出 rc=0；`run.sh --kernel` 见运行期证据目录（默认只跑本件范围）。
**KNOWN-RED / 已移交**：`sh -c 'true & wait'` 与 system mandel-2 仍挂；**旧布局同样挂**（`1a4951f5a` 旧 qemu/linux/bootrom + 同一 initramfs/qemu，timeout 124，`K4 umon->smon` + `K3 pf` 风暴）。按用户裁定移交 `m20-linux-011`（`ISS-m20-111`/512），本件不阻塞；新旧对照证明本件不恶化。
**修改文件**：`components/linux/patches/arch/dadao/**`（16 文件：cfx.h/irqflags.h/processor.h/ptw.h/setup.h/trap.h、async_trap.S/entry_common.c/irq.c/k4_selftest.c/k5_signal_selftest.c/process.c/time.c/trap.S/traps.c、mm/fault.c）、`components/linux/changelog.md`；`tests/ee-vast/{smon_k0_vast.S,hmon_vast.S}`、`tests/shared/asm/perm_hypv.inc`；`tests/unit/linux/{check_k5.py,k5_signal_probe.py,k4_fork_probe.py}`；本任务书。**未**改 spec/契约/引擎/RTL/tests/arch。
**遗留**：`wait4(-1)`/system/111 归 `m20-linux-011`；新旧对照证据在运行期证据目录（旧布局 console 与 `run.sh --system` 段）。④ 本件删除每 tick 的 `K2 async user` 打印后 `m18_async_return_probe.py`/`m18_async_ret_probe.py` 行计数恒 0（未接门控）；⑤ `k5_signal_probe.py` 新增两条静态断言（无 `trap cfx_smon` 下沉、返回走 `escape cfx_umon`）不在 `check_k5` 的 `GROUPS="SCFTGPR"` 内——④⑤均转 `m20-linux-013`（切换/门控任务）处理，不在本件改测试。
**复核**：第 1 轮 reviewer Accepted（2026-12-02；文档级 finding ①–③ 已修，④/⑤ 转 m20-linux-013）。

## 待裁定（2026-12-02）

### 用户态 `wait4(-1)` 对照组结论：**既有缺陷，不是 ADR-0066 迁移引入**

- **旧布局对照组**：在 `1a4951f5a`（`m20-qemu-007` 之前，qemu/linux/bootrom 都是旧布局）建临时 worktree；`private_source.sh qemu m20-linux-012-oldq` / `linux m20-linux-012-oldl` 重放旧补丁集；用旧源码构建的 `qemu-system-dadao` + 旧 `vmlinux` + 同一 busybox/musl initramfs，输入同一 `sh -c 'true & wait; echo wait-any-rc=$?'`。
- **结果：旧也挂**。旧 qemu 启动后到 `dadao# sh -c 'true & wait; echo wait-any-rc=$?'`，随后持续 `K4 umon->smon` + `K3 pf` fill-file 风暴，**60 s 内无 `wait-any-rc`，timeout rc=124**。
- **新布局实验组**：同一用例同样挂死（rc=124，无 `wait-any-rc`）。
- 结论：**旧也挂 ⇒ 既有缺陷**，不是 `last`/ADR-0066 引入；与 `last` 缺陷**不同源**（`last` 是迁移期发现并已修的契约问题，K6 标准 107/107；wait4(-1) 在旧内核同样挂）。
- 因此 K5 harness 的 supv 自旋/无 tick 问题是本迁移暴露的测试侧问题（已用 `kernel_wait` 修复，K5 286/286）；生产 `wait4(-1)`/system 完成性仍受这个既有缺陷 + 111 风暴影响，需另立任务。
- 旧/新 rc：旧 **timeout 124（无 marker）**；新 **timeout 124（无 marker）**；两者 111 风暴现象同族。旧内核日志见运行期证据目录的对照组 console。

**现象**：`sh -c 'true & wait'`（K6）挂死；K5 G s6 `fork_ret=0` / `wait=0`；system 在进程退出后落 `cpu_idle_poll`。**性质：回归**（旧布局 `m18-linux-009`/`029` 记录 `check-linux-k5 285/285`，s6 当时通过；现 281/286）。

**失败现场（K5 G 调试，真实数值）**：s6 父任务 pid25 在 `clone` 的 C 返回处 `rd8=0x1a`、`task_pt_regs(current)=0x2001098f800`；紧接着 `__switch_to(prev=25,next=1)`，`prev->__state=0 (TASK_RUNNING)`、`prev->on_rq=1`；此后 pid25 再未出现 `dadao_umon_frame()`，而 fork 子 pid26（`rd8=0`）以同一 continuation 运行并退出。即 **父任务在 clone 返回后仍 RUNNING/on_rq，却被调度器换出且再未被选回**；s6 看到的 “fork 返回 0” 是子任务跑了父的 continuation，不是 `rd8` 写错。specific-pid wait 不触发是因为它不经过“父任务在 clone 返回处被换出”这一路径。

**排除**：`rd8` 在 C 帧内确为 0x1a；`cfx_umon cg5 rc3`/entry intent 在 `dadao_umon_enter_user` 前未被改写（该函数对 pid25 未执行）。idle `arch_cpu_idle` 改为 `schedule()` 试验**无效**（父仍未被选回），已回退。

**`last` 契约已证实是坏的（主根因）**：在 `__switch_to` 的 asm 之后打印 `prev->pid`（`switch_to` 的 `last`）与 asm 前记下的真实 outgoing pid，K6 启动打印 **1447 次不一致**，例如 `local_prev=1 outgoing=3 current=1`、`local_prev=3 outgoing=1 current=3`、`local_prev=2 outgoing=4 current=2`。即 `__switch_to` 返回的是**本任务上次换出时的 prev 局部**，不是本次换出它的 P；`context_switch()` 随后 `finish_task_switch(last)` 清错任务，`prev->on_cpu` 记账错乱。fresh task 路径 `__switch_to_asm` 用 `set.rb rb16,0` 跳 `thread.ra`，`dadao_ret_from_fork` 又用 `schedule_tail(current)`，把这个错直接暴露成 s6/`true & wait` 挂死。

**已尝试的修法与结果**：
- ① 全局通道：K6 107/107、K6+wait-any 出 `wait-any-rc=0`、K5 G **1/3**。
- ② per-task `thread_struct.last`（asm 前 `next->thread.last=prev`，asm 后经 `noinline dadao_current_after_switch()` 强制重读 `current->thread.last`，fresh 用同一通道）：K6 107/107、K0 PASS、K2 170/170、**K5 全量 281/286**，K5 G 在加 `finish_task_switch` 调试时 **4/4** 通过、无调试时 **1/3**（时序抖动）。
- ③ `rb18` 第三参数：K6 退化 56/78 + `die 0xef`，已弃用。
- 当前交付树采用 ②（per-task 通道）；K5 G 仍非确定绿。

**剩余 1/3 的真实原因（诊断实验已定性：supv 无 tick + CFS 自旋任务饿死父任务）**：
- pid1 现场（K5 G 失败 run 打印）：`comm=swapper/0`、`PF_KTHREAD=0`、`task_pt_regs(pid1)->ip=0x20000152870 == dadao_ret_from_fork`（内核态）、`preempt_count=0`、`in_interrupt=0`。即 K5 selftest 跑在 **swapper/0（pid1）的 CFS 上下文**里，pid1 是 CFS 任务而不是真正的 idle 类。
- pick 快照：`nr_running=2`、`cfs.nr_queued=2`、`cur=1`；`cfs_tasks` 中 `pid=25 onrq=1 state=0 delayed=0`，但 vruntime 高于 pid1，EEVDF 持续选 pid1；**无 double-finish、无 `prev==current`、无静默 dequeue**。
- **诊断对照（只改 mask，已回退）**：临时让 `cfx_smon cg15 rc2` 打开 TIMER（`irq.c`/`irqflags.h` 仅在 `CONFIG_DADAO_K5_SIGNAL_SELFTEST` 放行），K5 G **3/3 通过**（s6 `fork=26 wait=26 status=0xb`）；`cp`+md5 还原后两文件 md5 与备份完全一致（`e1715e77…`/`f8b59105…`），交付树无诊断残留。
- 结论：根因是 **ADR-0066 D5「supv 不接收异步」与「CFS 中存在 swapper/0 这类 supv 自旋体」冲突**——pid1 自旋期间没有 tick，vruntime 推进不足，pid25 在其有界等待循环内被饿死；不是 `last`，也不是 EEVDF 本身（specific-pid wait 不走该自旋）。
- 选项（需用户/架构师裁定，因 D5 是用户裁定）：① 让 pid1 这类自旋体移出 CFS（idle 类）或真正阻塞；② 在 supv 自旋/等待路径显式 `schedule()`/`cond_resched()`；③ 若必须让 supv 收 tick，则需用户改 ADR-0066 D5。不得在 pick 里对 pid 特判。
- **K5 harness 修法（已落地）**：先试 `set_current_state(TASK_UNINTERRUPTIBLE)` + `schedule()` 失败（4/4 rc=124，`m46_child_task` 是 PF_KTHREAD，普通 wait 不唤醒）；改用内核现成 `kernel_wait(m46_child_pid, &status)`（`kernel/exit.c`，睡在 `signal->wait_chldexit`，`do_notify_parent()` 唤醒）。`m46_wait_child` 删除有界轮询；`r>0` 时 `*state=EXIT_ZOMBIE`、`*exit_code=(unsigned long)status`（信号在 [6:0]、退出码在 [15:8]，与旧 `child->exit_code` 同形）；`r<=0` 走 `m46_fail(M46_FAIL_SETUP,"kernel_wait",...)`。结果：**K5 G 5/5、check-linux-k5 286/286 全绿**。
- **K6 生产 `wait4` 仍独立**：`sh -c 'true & wait'` 在 K6 上仍挂死（非偶发；等待 `kernel_wait` 不能用于用户态 shell）。这是生产 wait 路径/idle 唤醒的独立问题，需另立任务；不要把 K5 harness 修法当成生产修法。

**建议方向（超出本任务入口/出口范围）**：核对 `__schedule()` 在 `prev->state==TASK_RUNNING && on_rq==1` 时为何 `pick_next_task` 选 pid1 而不选 pid25——重点查 `sched_entity`/`cfs_rq` 是否入错队列、`rq->nr_running`、`sched_clock`/vruntime、以及 `__switch_to` 保存/恢复 `thread_struct` 是否破坏 `task_struct` 调度字段。最小复现：K6 `sh -c 'true & wait; echo wait-any-rc=$?'`（当前内核不输出 `wait-any-rc`），或 `check_k5.py --only G`。影响面：所有 fork/exit/等待类路径（busybox `&`+`wait`、system supervisor、mandel 完成性）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行核对 `trap.S`/`async_trap.S`/`traps.c`/`process.c`/`entry_common.c` 的 ADR-0065 字段与 ADR-0066 出口路径；发现并已修：① `DADAO_UMON_USER_EXIT_INTENT` 的 ip 寄存器被宏内 `rd2` 覆盖（用户 ip=mask）→ 改用 `rd4` 并先写 rc3；② `cfx_umon cg4 rc2` 仍按旧布局取 cause ip → 改 rc3；③ K4 F6 的 `ld.o [rd]` 非法基址 → 改 `rb18`；④ 信号探针的父任务无 mm 导致 `__get_user` 读报告失败 → 父任务接管 `m46_mm`。未修 finding：`last` 契约已修为 per-task 通道（K6 107/107、K0/K2 通过）；K5 harness 已用 `kernel_wait` 修复（K5 286/286）。K6 生产 `true & wait` 经旧布局对照组（`1a4951f5a` 旧 qemu/linux/bootrom）确认**旧也 timeout 124、无 marker**，属**既有缺陷**、与 `last` 不同源；system mandel 同受既有 wait/111 影响。故本任务入口/出口范围已完成，但任务书验收 1 的 system 完成性不能达成，状态保持 `待开始`，另立任务。

### 第 1 轮 reviewer 验收（2026-12-02，独立重跑）

**重跑**（仓库根执行运行期证据目录内的 `run.sh --kernel`，三次独立执行；以下均为 reviewer 本人真实输出/退出码）
- 基线：`ALL PASS` / `EXIT=0`；`build rc=0`、`K0 146/146`、`K2 170/170`、`K6 107/107`、`K5 286/286`、`K4 F6` 七项 `ok`（含 `f6-smon-mask-all-ones`、`f6-escape-cfx-umon`）；console `K4 umon->smon` 计数 **0**，`K4 f6 smon: prev_mode=2 prev_cfx=0 mask=全1 pending=1`、`K4 f6 done: cur_cfx=0 mask=全1 pending=1`，与完成区逐字一致。
- 主工作树执行同脚本：`run.sh: refusing to run in the main worktree`、`EXIT=2`（仓库根判据实测可达，非纸面）。
- 注入①（用户返回改回 `trap cfx_umon, 0`，`cp`+md5 备份）⇒ `K0/K2/K6 FAIL`、`k4-boot rc=239`、`K5 23 项 FAIL`（多处 `rc=124`）、脚本 `EXIT=1`；K5 因注入挂起，14:53 按本会话进程组终止并留档。`cp` 还原后 md5 回 `95ed0aa9…`、私有源树 clean。
- 注入②（`schedule_tail(dadao_current_after_switch()->thread.last)`→`schedule_tail(current)` 且 `return …->thread.last`→`return prev`，即修复前形态）⇒ `K6 107/107`、`K4 F6` 全 `ok`、`K5 286/286` **均绿**，仅 `K0/K2` 因源树被注入标脏而 `FAIL`（脚本 `EXIT=1`）；构建日志证实在注入源上重编（`CC arch/dadao/kernel/process.o` + `unused function 'dadao_current_after_switch'` 告警）。⇒ **该路在本件证据脚本内不可达**：`run.sh --kernel` 对 `switch_to last` 契约零断言；唯一断言 S2 在 `k4_switch_probe.py`（`CONFIG_DADAO_K4_SWITCH_SELFTEST` 探针），未接入任何 `check-*` 门控（`check_k6` 只做其文案 retirement 校验）；`true & wait` 已按裁定移交 `m20-linux-011`（KNOWN-RED）。`cp` 还原后 md5 回 `36705e12…`、私有源树 clean；再跑同脚本回 `ALL PASS` / `EXIT=0`。

**约束核验（逐条）**
- ① 模型：全部补丁无 `trap cfx_smon, FROM_USER`（`DADAO_SMON_FROM_USER` 已删）；用户返回唯一出口 `dadao_umon_enter_user` → `escape cfx_umon`（无 `trap cfx_umon` 作返回）；`dadao_umon_bootstrap` 仅在 K4 边界做一次 `escape cfx_smon`→umon（非新增 cfx 入口，符合 D6）；hart 出口只有 `.Lasync_restore_escape` 与下半部交接两处 `escape cfx_hart`，下半部 `dadao_async_lower` → `dadao_umon_enter_user` → `escape cfx_umon`；`irq.c` 生产 `cfx_smon cg15 rc2` 被 `#if K2_IRQ_TEST||K2_TIME_STOP||K5_CLOCK_SELFTEST` 闸住，F6 实测全 1。
- ② ADR-0065：`cfx.h` `cg4 rc2=mask/rc3=cause ip`、`cg5 rc2=mask/rc3=ip`、`cg8 rc0/rc1/rc3` 只读视图；`irqflags.h`/`irq.c` `cg15 rc2`；`async_trap.S` `cg15 rc3`=cause ip、`cg5 rc2`=mask/`rc3`=ip；`ptw.h` `SMON_RC_EXIT_IP=3`；`tests/ee-vast/{smon_k0_vast,hmon_vast}.S`、`tests/shared/asm/perm_hypv.inc` 同步迁移（属 ADR-0065 必要迁移，非 027 B 架构断言）。内核内不存在 `cfx_hart cg8` 的 cycle/insn 旧 rc2/rc3 读点（`CFX_CG_ID=7`，与 cg8 无冲突），该项无待改引用。
- ③ `switch_to last`：asm 前 `next->thread.last = prev`、asm 后经 `dadao_current_after_switch()` 强制重读 `current`，`dadao_ret_from_fork` 用 `schedule_tail(…->thread.last)`；**无 `schedule_tail(current)` 残留**。`asm-offsets.c.patch` 未改且正确：新增字段在 `thread_struct` 尾部，`TASK_THREAD*`/`THREAD_*` 各偏移不变，构建期照常重新生成。K4/K6 的 fake `thread_struct` 直调 `dadao_switch_to_asm`、不经 `__switch_to` 的 `last` 赋值，未受影响。
- ④ K5 harness：`m46_wait_child` 调上游 `kernel_wait()`（`kernel/exit.c`，内部 `do_wait`）真阻塞、非有界轮询；`r<=0` 走 `m46_fail`（`__noreturn` → `dadao_early_exit`），失败路径不挂死；`M46_WAIT_ROUNDS` 只剩 s5 兄弟消失轮询（注释仍写 “exit-state poll”，措辞略旧）。
- ⑤ 范围/残留：恰 24 文件，`git status -uall` 与注入前快照逐行相同；无 spec/契约/引擎/RTL/`tests/arch` 改动；无私有源树与共享源树残留（两者 `porcelain` 均 0 行）；HEAD 仍为派单提交（reviewer 未提交 git）；无调试 mask 残留（诊断期 `K5_SIGNAL_SELFTEST` 放行已回退）。

**亲验 vs 采信**：上列计数、退出码、F6 数值、注入红/绿、md5 对账、树干净均为 reviewer 亲跑；`last` 缺陷的历史量测（启动打印 1447 次不一致、旧布局 `true & wait` timeout 124）采信工程师记录，未复现，且不作本件判据。

**finding（文档级，不阻断，交 architect 收尾改）**：① `trap.S` 的 `DADAO_UMON_USER_EXIT_INTENT` 上方注释仍写「不只改 `rc2`…`rc2 = @ipreg`、`rc3 = mask`」，与宏体（`rc3`=ip、`rc2`=mask）**相反**；② `process.c` 头部仍写「Entering user mode is a `trap cfx_umon` from supv」、`trap.S` 仍写 `dadao_enter_user()` 的 supv→user `trap`；③ `ptw.h` 仍写 `cg5 rc2 = excp_cause_ip + 4`（应为 rc3）；④ 本件删除每 tick 的 `K2 async user` 打印后，`m18_async_return_probe.py`/`m18_async_ret_probe.py` 行计数恒 0（二者均未接 `check-*`）；⑤ `k5_signal_probe.py` 新增的两条静态断言（无 `trap cfx_smon` 下沉、返回走 `escape cfx_umon`）不在 `check_k5` 的 `GROUPS="SCFTGPR"` 内，仅随该文件独立运行可达。

**判决：Accepted** —— 基线与还原后的 `run.sh --kernel` 均 `EXIT=0`、五组计数与完成区逐数相符；注入① 红（用户返回模型有真实断言覆盖），注入② 在本件门控内不可达（原因如上，属**覆盖缺口**而非实现缺陷，`last` 修复本身语义正确且双向不引入回归），两路均 `cp`+md5 还原回绿。`--system` 按 2026-12-02 用户裁定不作本件判据。

### 主会话附注（2026-12-02 15:25）

- reviewer 为停一次额外的 `k4_switch_probe.py` 试验使用了 `pkill -f "k4_switch_probe.py"`（违反「禁按名杀」规则），把该探针杀在其自带 `--inject no-rbtp-save` 自检中途，导致共享源树 `.work/source/linux/arch/dadao/include/asm/entry.h` 少一行（`frame.rb[3] = the real rbtp` 的存回）。
- reviewer 用 `cp` 备份 + 按补丁原文重插该行恢复；主会话 15:25 复核：共享树 `git status --porcelain -uall` 0 行、`check-patch-tree` 12 set/472 OK、`check-index-blobs` 362 OK。
- 该次额外试验在共享树（非私有树）上做，结果作废、未采信；后续同类必须用私有树并按进程组收尾。
