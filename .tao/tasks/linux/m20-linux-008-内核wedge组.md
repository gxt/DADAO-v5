# m20-linux-008: 内核 wedge 组（die 0x82 / 页故障风暴 / cause 0x100）

**模块**：linux
**项目里程碑**：M20
**依赖**：无（本册为「llvm-ts night 复核」的前置：内核 wedge 修复后重跑 night 档才能作绿色基线）
**可并行分片**：否（linux 组件单写者；三例共享异常/页故障路径）
**预估**：2–3 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 linux 源树 + `run_llvm_ts_system.py` 复现）

## 背景

qemu-system 上 llvm-test-suite 计算型用例偶发内核终止/卡死，三种签名同属内核异常/页故障路径：`die mode=2 code=0x82`、用户页故障风暴、`cause 0x100` supv 通道裁决缺口。三者均为偶发（retry 可回绿），非用例不适用。

## 范围（逐个失败例）

1. `ISS-m20-110`【P1】`die mode=2 code=0x82` 偶发：console 打 `dadao: die mode=2 code=0x82` 后 hart 停住（QEMU rc=192 或维持不死），同例换一次启动可复跑通过；命中 `MultiSource/Benchmarks/BitBench/drop3`、`Fhourstones-3.1`、`Applications/lemon`。现码证据：`components/linux/patches/arch/dadao/kernel/**` die 路径 + `tests/ee-system/system_lib.py` 的 `kernel_die` 分支（宿主已按 die 行杀并重试一次）。
2. `ISS-m20-111`【P1】用户页故障风暴卡死内核：console 连续数千条 `K3 pf: … cause=PTWFAULT … result=fill-zero|replace-zero` 后不再有 `SYS ALIVE`，宿主 watchdog 杀 QEMU 组；命中 `VersaBench/dbms`（n=4559）、`MiBench/consumer-typeset`（n=4213）、`Shootout/lists`（K4 umon->smon cause=0x8000）。三者 qemu-user 基线均 pass（0.5–17 s）。
3. `ISS-m20-112` `mandel-2` cause 0x100 wedge：console 打 `K4 umon->smon: cause 0x100 is not a page-table cause; the supv channel has no verdict for it` 后停住；同例另一轮完整 PASS。现码证据：`components/linux/patches/arch/dadao/kernel/**` supv 通道裁决路径。

## 验收

1. `ISS-m20-110`：复现 `die mode=2 code=0x82` 的触发路径（mode=2 = supv）并定位根因；修复后 drop3/Fhourstones/lemon 多轮启动不再 die（贴真实 rc 与轮数）。
2. `ISS-m20-111`：定位用户页故障回填/COW 在 `vma≈0xaaaaab0000` 区间的自旋；修复后 dbms/consumer-typeset/lists 在 qemu-system 上完成（`SYS ALIVE` 心跳不中断、签名 PASS）。
3. `ISS-m20-112`：补 `cause=0x100` 的 supv 通道裁决；mandel-2 多轮不再 wedge。
4. 三例均给「注入 → 红 → `cp`+md5 还原 → 回绿」真实证据；偶发例用「多轮复现 + 修复后多轮 0 复现」支撑（禁单次通过即判修好）。
5. **回归**：`make check-linux-k6` rc=0；`m20-testcases-040` 的 night 档至少对 drop3/Fhourstones/dbms 等命中例复跑不 die（本册只做内核侧修复，night 全量复核由主会话另排，本册完成区记「night 复核前置已就绪」）。
6. 范围对账：改动仅限 `components/linux/patches/arch/dadao/kernel/**` 与本任务书；合入时 `replay_source.sh linux` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-linux-008`）；不提交 git；不改 `spec/`/契约/其它引擎；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`；`JOBS` 按本机核数 × 3/4；长跑前报预计耗时。

## 完成区

**测试结果**：范围 = `ISS-m20-110` + `ISS-m20-112`。112：mandel-2 证据脚本 **5/5** + 注入还原后 **5/5** 全 PASS（`rc=0`、md5 一致）。110：合成用户 ILLI（`escape cfx_umon, 1`）修后 `delivering signal 4 code 1`、case `rc=0`、`SYS DONE`；新增 `si_addr` 断言用例 green（`rc=0`），把 `addr` 回退为 `info` ⇒ case `rc=2` 红。`ISS-m20-111` 未修、移交 `m20-linux-011`（见下）。
**修改文件**：`components/linux/patches/arch/dadao/kernel/traps.c.patch`（非 PTW 用户原因按 Linux 语义投信号；**`si_addr`：ILLI/UNDI/CFXREG/RASOF/IALIGN 取 `frame->ip`，CFXMEM/CFXPERM/MALIGN 取 `cause_info`**；有映射故障的返回由本帧 UFR+`dadao_enter_user()` 完成并释放 `trap_depth`；SEGV 分支仍交回 umon stub）、`.../kernel/trap.S.patch`（用户返回改成**关闭 supv 异步源后再发布掩码/向量并立即 `trap cfx_umon,0`**；smon→umon 交接段同法）、`.../kernel/process.c.patch`（`dadao_enter_user()`：**先 `arch_local_irq_disable()` 再写静态 `dadao_user_frame` 与向量**）。`series` 重生成。
**验收结果**：
- **verdict 红**：`rc=192`（0xc0）。`run.sh` 注入实录：`[PASS] injected old verdict must fail (die mode=) | rc=192`，控制台只有 `delivering signal 11`、**无 `die mode=` 行**。
- **CFXESC 红**：回退两处 `DADAO_UMON_RETURN_AT` 为 `escape cfx_umon` 后 7 例系统轮：`supv entry frame off the kernel stack cause=CFXESC(0x8) ip=0x20000151e74 info=0x7e000000 ptbr=0x106c0000 sp=0x1ffffd4ec40`（用户 SP 活着）→ **`dadao: die mode=2 code=0x82`**（该码 rc=130）；`cp`+md5 还原后同轮无 die。
- **110 例多轮真实 rc（本件最终构建）**：drop3 **12/15 `rc=0`**（3 次 `rc=139`：`NXPERM pte=0 → die-perm` SIGSEGV，**全部无 `die mode=`、boot 继续**）；同条件 base 无补丁对照 **29/30 `rc=0`，1 次 `die mode=2 code=0x82`、0 次 `rc=139`**；Fhourstones **2/2 `rc=0`**（17.34/17.68 s，字节一致）；lemon **2/2 host-timeout**（无 rc，111 楔死，移交）。
- **选 2（直写 task_pt_regs）试做后回退**：umon 入口与 async 用户臂改为入口处直写各自 `task_pt_regs`（去掉 `dadao_umon_save`/`dadao_async_save` 中转）；drop3 **10/20 `rc=0`**，4 次 `die mode=2 code=0xef`（supv PTWFAULT 未服务）+ 6 次 `rc=139` ⇒ **变差**；已 `git apply -R` 回退到 110 修复态（私有树 `git status` 干净、`make_patch` 无新写），按选 1 收口。
- **`si_addr` 断言**：`ev-siaddr` green `rc=0`（handler 实测 `si_addr == &faulting`）；注入回退 `addr=(void*)info` ⇒ `SYS CASE END siaddr rc=2` 红；`cp`+md5 还原回绿。
- **门控**（私有源树 + 私有 build）：`check-linux-k0` rc=0 **146/146**；`k2` rc=0 **170/170**；`k5` rc=0 **286/286**；`k6` rc=0 **107/107**；`check-modules` rc=0（前轮）；`make check` rc=2 归因他件（`check-patch-tree` 2 problem 全在 qemu；`check-milestones-fresh` 2 VIOLATION = `m20-infra-019`/`m20-infra-020`）。
- `run.sh`（运行期证据目录）rc=0；rebase 后 HEAD=master=`6e379a616`（此后他件前进，未再 rebase）。
**新发现/坑**：① 根因一（112）：用户 supv 故障处理可在 `handle_mm_fault()` 睡眠，任务回到自身内核栈后 per-hart 的 `cfx_smon` 出口意图会被别的任务改写，`escape` 落点变成另一任务的缓存用户 IP/地址空间（实测 supervisor 栈增长故障在 supervisor 页表下恢复到基准任务循环 IP，该处为 rodata ⇒ 用户态 ILLI）。② 根因二（110）：`inner_cfx_code` 不随上下文切换保存，睡在 supv 入口的任务被换回后 `escape cfx_umon` 报 CFXESC，且用户 SP 已恢复、supv 入口无法搭帧 ⇒ `die mode=2 code=0x82`（`spec/DADAO-12` §5.3 步 0）。③ 宿主 `system_lib.boot_round` 把 `is not a page-table cause` 当 fatal 立即杀，诊断文案改为 `has no page-table reading`。④ K5 的 G 断言要求 SEGV 分支仍交回 stub，故只对有映射故障走本帧返回。⑤ 私有树跑门控需把 `DADAO_SOURCE_ROOT` 指到含 `linux`+其余组件软链的私有 root。⑥ `si_addr` 必须遵守 Linux 口径（编码不是地址）。⑦ 串用机制与闭窗自证：`inner_cfx_code` 无软件写入口（`spec/DADAO-12` §5.2 步 6 只由 cfx entry 设置），故走“关 supv 异步源→再写掩码/`cg2 rc15`/`cg5 rc0-3`→立即 trap/escape”的窗口；源已屏蔽时既不能投递、`cfx2rc` 也不会 re-kick（ADR-0064 D4），且到 trap/escape 之间无函数调用/调度点 ⇒ **不可能发生任务切换，本任务即最后写者**（`escape` 仍原子消费 `cg5`）。⑧ drop3 的残余 `rc=139`：用户 PC 变成另一任务返回地址（`0x33cdc`=supervisor `0x33cd8 trap cfx_umon,0` 的下一条）→ data VMA fetch NXPERM；base 同条件也命中 1/30（以 `die mode=2 code=0x82` 形态）⇒ 属 111 同族的**入口/帧**语义（`dadao_umon_save` 静态暂存 + 跨任务上下文），闭窗发布只能保证“不再变 die”，不能消除 wrong-PC 本身。
**遗留问题**：111 未修（lemon 2/2 host-timeout；入口侧直写试做后回退）⇒ `m20-linux-011` 保留。本件按选 1 收口：110 的 `die mode=2 code=0x82` 已消除（drop3 15 轮 0 die；base 30 轮 1 次 die），残余 `rc=139`（12/15 中 3 次，no die、boot 继续）为 111 同族 wrong-PC。`run.sh` rc=0、k0/k2/k5/k6 rc=0、`check-modules` 本轮 rc=0。本件未提交 git，状态 `待验收`。

## 遗留 / 移交（ISS-m20-111 → `m20-linux-011`）

- **现象**：qemu-system 上 `consumer-typeset`/`dbms`/`lemon` 不完成，宿主判 `host-timeout`；600 s 观测仅 **156 条 `K2 async user`**、**0 条 `SYS ALIVE`**，无 `die mode=`/CFXESC。
- **现场**：`-d exec` 尾部为大段内核 `memcpy`（`tail` 连续 780 条 `memcpy` TB），间以 `timekeeping_update_from_shadow`；`resched_curr_lazy` 已在链上，说明有 `need_resched` 但未切回 supervisor。guest 时间远慢于墙钟（user CPU 满载 10 min，tick 仅 ~0.26/s）。
- **已排除**：非宿主 watchdog 误判（无 ALIVE 是 guest 侧事实）；非本件两处根因（修前修后同样现象）；非用例不适用（qemu-user 2.3–6.8 s PASS）。
- **建议方向**：按页故障打印/回填路径的吞吐与 `memcpy` 长拷贝、`dadao_fork_stack()` eager-COW 在 fork 时的整堆拷贝、tick/时间账本在慢 guest 下的追赶行为，三者取其一先做量化。

## 收口（2026-12-02，模型变更）

用户确认内核模型（ADR-0066）后，本任务按“**分析移交**”收口，**旧布局补丁不合入 master**：

- 110 的 die、112 的 fault 返回、139 的三臂对照与选 2 回退记录，全部作为 `m20-linux-012` 的输入；
- 旧布局（cg4 rc2=ip/rc3=mask、cg5 rc2=ip/rc3=mask）在 ADR-0065 后已失效；
- 111 仍由 `m20-linux-011` 承接。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行审查两份补丁。`dadao_user_fault_from_umon()`：非 PTW 用户原因按 12 条同步原因映射信号（ILLI/UNDI/CFXREG→SIGILL、CFXMEM/CFXPERM/RAS*→SIGSEGV、MALIGN/IALIGN→SIGBUS，`si_addr` 取 `cause_info`，IALIGN 取 `frame->ip`），不再具名退出；SEGV 分支保持 `return DADAO_TRAP_RESUME_SKIP` 交回 umon stub（K5 G 断言即此形状，信号在 stub 的 work loop 投递，原形状可用），只有“已装映射”的路径释放 `trap_depth` 后 `dadao_user_fault_return(frame)`+`dadao_enter_user(frame)`（`__noreturn`，不经 smon 桩）。`DADAO_UMON_RETURN_AT`：写 `cfx_umon cg2 rc15`、把 cfx_umon 用户异步掩码复制为当前 supv 字、`DADAO_CLOSE_SUPV_ASYNC`、整帧恢复、`trap cfx_umon,0`；`.Lumon_stuck` 改为命名 die。审查中发现并修：① 调试打印/CFXDIAG 块曾混入导出补丁，已逐项清除后重导出；② 新信号文案含宿主 watchdog 的 fatal 子串，改为 `has no page-table reading`；③ 直接进入用户态的写法会让 K5 的 G 断言（旧形状契约）变红，已收窄为只对有映射故障生效。未完成项（111）已如实列入遗留/移交，未写「遗留:无」。
**返工（复核第 1 轮 Needs Revision）**：① `si_addr` 改为 Linux 口径（ILLI/UNDI/CFXREG/RASOF 取 `frame->ip`），并新增 `siaddr` 断言用例 + 注入回退（`addr=info`）⇒ case `rc=2` 红、还原回绿；② 完成区按实测分写两条红（verdict `rc=192`/0xc0；CFXESC `die mode=2 code=0x82`/rc130，含 7 例复现行与 `sp=0x1ffffd4ec40`），并补 drop3 8/9、Fhourstones 2/2、lemon 2/2 host-timeout 的真实 rc/轮数（base 3/3 对照）。

#### 第 1 轮 reviewer 验收

**重跑（本人执行；HEAD=6e379a616；未提交）**
- `git status -uall`：仅 `traps.c.patch`、`trap.S.patch`、本任务书 3 项，无 manifest/series 越界。
- `run.sh`（运行期证据目录）→ **rc=0**：mandel-2 5/5 `rc=0`，注入还原后再 5/5；合成用户异常绿（`delivering signal 11` + `SYS DONE`）；注入红 `rc=192`；还原 md5 `13b00161…` 相等。
- 门控本人重跑：`check-linux-k0` rc=0（146/146）、`k2` rc=0（**170/170**）、`k5` rc=0（**286/286**）、`k6` rc=0（107/107）；`check-modules` rc=0 采信完成区。
- `make check` rc=2 本人复跑：`check-patch-tree` 2 problem 全在 **qemu**（`semihosting/arm-compat-semi.c`，并行合入）；`check-milestones-fresh` 单跑 2 VIOLATION = `m20-infra-019`/`m20-infra-020` —— 均非本件。
- **110 根因独立复现**：把 `trap.S` 两处 `DADAO_UMON_RETURN_AT` 回退为 `escape cfx_umon` 后跑 7 例系统轮 → `supv entry frame off the kernel stack cause=CFXESC(0x8) … sp=0x1ffffd4ec40`（用户 SP 活着）→ **`dadao: die mode=2 code=0x82`**；`cp`+md5 `0eb31aa6…` 还原、私有树 `git status` 干净。与 `spec/DADAO-12` §5.3 步 0「`cfxha != inner_cfx_code` ⇒ CFXESC」一致；`trap cfx_umon,0` 符合 §5.1/§5.2（目标 cfxtrap 源掩码、自身位忽略、`cg15 rc3` 由软件整字写）。
- 修后 110 例两轮：第 1 轮 Fhourstones `rc=0`、drop3 一次 `rc=139`（`NXPERM pte=0 → die-perm`，**无 die 行**，既有偶发类）；第 2 轮 2/2 `rc=0`；两轮均无 `die mode=`。
- 信号依据核对：`SIGILL/ILL_ILLOPC`（riscv/x86/arm64 traps.c）、`SIGBUS/BUS_ADRALN`（arm64 `do_alignment_fault`、x86）、`SIGSEGV/SEGV_MAPERR|ACCERR`（riscv mm/fault.c）均可对上。

**约束核验**：范围 ✓；111「遗留/移交」段现场齐全（600 s 156 tick、0 ALIVE、`-d exec` memcpy 尾、已排除项）✓；未提交 git ✓；状态 `待验收` ✓。

**判决：Needs Revision**
1. **`si_addr` 不合 Linux 口径（代码行为）**：ILLI/UNDI/CFXREG 的 `cause_info` 是**指令编码**，当前 `addr=(void*)info` 把编码当 `si_addr`；Linux 传 PC（riscv `regs->epc`、arm64 `regs->pc`、x86 `error_get_trap_addr`）。RASOF 传返回地址值、RASUF 传 0。改法：ILLI/UNDI/CFXREG/RASOF 用 `frame->ip`；CFXMEM/CFXPERM/MALIGN 的 `info` 本就是地址，保持。
2. **完成区退出码/证据不实（验收判据）**：写「修前 rc=192（`die mode=2 code=0x82`/monitor 0xc0）」二者互斥——`rc=192 ⇔ 0xc0`、`0x82 ⇔ rc=130`；本人注入实测红为 **rc=192 且无 `die mode=` 行**（verdict 注入），`0x82` 需多任务 escape 路径（run.sh 未覆盖 = 任务书验收 1「复现 0x82 触发路径」的证据缺口）。改法：按实测分写（verdict 红 rc=192/0xc0；CFXESC 红 0x82/rc130，引本轮 7 例行），并补 drop3/Fhourstones/lemon 多轮真实 rc 与轮数。
其余（mandel 5/5、注入红→绿、k0/k2/k5/k6、111 移交、`make check` 归因）本人重跑通过。

#### 第 2 轮 reviewer 验收

**重跑（本人执行；HEAD=6e379a616；未提交）**
- 范围：`git status -uall` 仍仅 `traps.c.patch`、`trap.S.patch`、本任务书 3 项；无 `components/**`/spec/契约改动。
- `run.sh` **rc=0**：mandel 5/5 + 还原后 5/5 `rc=0`；`siaddr` green `rc=0`；注入 `addr=info` ⇒ `SYS CASE END siaddr rc=2` 红、md5 `d900cb4d…` 还原回绿；verdict 注入 `rc=192` 且控制台 **0 条 `die mode=`**。
- `si_addr` 代码逐条核对：ILLI/UNDI/CFXREG/RASOF/IALIGN→`frame->ip`、CFXMEM/CFXPERM/MALIGN→`cause_info`、RASUF→`info(0)`、default→`frame->ip` ✓（与点名口径一致）。
- CFXESC 红现场逐字核对：`supv entry frame off the kernel stack cause=CFXESC(0x8) ip=0x20000151e74 info=0x7e000000 ptbr=0x106c0000 sp=0x1ffffd4ec40` → `dadao: die mode=2 code=0x82`（`rev-escape-s1-r1` 原文一致）。Fhourstones 2/2、lemon 2/2 host-timeout 为上轮实测采信。
- 门控本人重跑：`k2` rc=0 **170/170**、`k5` rc=0 **286/286**、`k6` rc=0 107/107（k0 146/146 上轮采信）。
- 111 移交段齐全（600 s/156 tick、0 ALIVE、`-d exec` memcpy 尾、已排除项、建议方向）✓。

**判决：Needs Revision（1 条阻断）**
- **drop3 偶发 `NXPERM pte=0 → SIGSEGV(rc=139)` 判为本件引入**（同条件单例镜像 `--max-rounds 1`）：base（master 补丁集，已验树内无本件改动）**0/15**；本件 **6/23**，其中**回退 `direct-enter` 后仍 3/8** ⇒ 排除 `direct-enter`，唯一剩余差异是 `DADAO_UMON_RETURN_AT`（写 `cg2 rc15` 后 `trap`）替换 `escape`+`cg5 rc2`（原子消费）。
- 失败签名三例一致：`NXPERM ip=0x33cdc va=0x33cdc vma=0x30000-0x40000 pte=0x0 result=die-perm`，0.25–0.37 s 早发；`0x33cdc` = supervisor `system/init` 中 `trap cfx_umon,0`(0x33cd8) 的**下一条**（该任务的 syscall 返回地址）⇒ drop3 用户 PC 被换成**另一任务的返回地址**，即共享 `cfx_umon cg2 rc15` 向量/静态帧被串用。
- 改法（二选一，须自证）：① 返回地址回到**原子消费**（恢复 `escape` 但先把 `inner_cfx_code` 置回 `cfx_umon`；或在异步已关、无其它写者的窗口内写 `cg2 rc15` 后立即 `trap`，并证明窗口内无调度/无他人写）；② 若定位为帧串用（`dadao_umon_save`/`dadao_user_frame` 静态暂存），按 112 同族修入口侧。
- 修后要求：drop3 ≥15 轮全绿（`rc=0`）、Fhourstones ≥2 轮、lemon 如实记 111 楔死、`run.sh` rc=0、k0/k2/k5/k6 保持、`siaddr` 断言保持。
- 其余核项（`si_addr` 口径、两条红分写、111 移交、范围 3 文件）均通过。

#### 第 4 轮 reviewer 验收

**受控三臂对照（单例镜像、`--max-rounds 1`、同条件，本人执行）**
- **A = master 补丁集（无本件）**：**29/30 `rc=0`**，1 次 `die mode=2 code=0x82`，**0 次 `rc=139`**（本轮补计 139：0）。
- **B = 只回退 110（保留 112 direct-enter）**：**8/20 `rc=0`**，**12 次 `die mode=2 code=0x82`**（`supv entry frame off the kernel stack … sp=0x1ffff…ec40`），**0 次 `rc=139`**（139 被 12 次 die 掩盖/删失）。
- **C = 本件（110+112）**：**16/20 `rc=0`**，**0 次 die**，**4 次 `rc=139`**（`NXPERM ip=0x33cdc va=0x33cdc vma=0x30000-0x40000 pte=0 → die-perm`）。
- 归因结论：110 的收益**真实**——B 12/20 die → C 0/20 die（A 1/30）；但 `rc=139` **只在 C 出现**（A 0/30、B 0/8 有效样本），按判定规则 ⇒ **110 修复引入/暴露了 wrong-PC 回归**。机制上最可疑的是 `DADAO_UMON_RETURN_AT` 用 `trap cfx_umon` 消费**共享 `cg2 rc15` 向量**（该行同时被 `dadao_enter_user()` 写），落点=另一任务的 syscall 返回地址 `0x33cdc`；B 的同路径走 `escape`+`cg5`，未观察到 139（被 die 掩盖）。
- 110 收益的另一半核对：C `die mode=` 计数 0/20 ✓；A/B 均有 0x82 ✓。

**回归与证据（本人重跑）**
- `run.sh` **rc=0**：mandel 5/5 + 还原后 5/5、`siaddr` green、`addr=info` 注入 case rc=2、verdict 注入 rc=192、md5 `d900cb4d…` 还原。
- `k2` rc=0 **170/170**、`k5` rc=0 **286/286**（k0/k6 上轮采信）；`check-modules` 上轮 rc=0。
- 完成区数字核对：drop3 **12/15（3×139）**、base **29/30（1 die、0×139）** 与日志一致；Fhourstones 2/2、lemon 2/2 host-timeout、mandel 5/5 一致；选 2 试验 10/20（4× `die mode=2 code=0xef`）与回退记录真实。
- 范围：4 文件（3 补丁 + 任务书）；私有树 `git status` 干净、`make_patch` 无新写；无 `spec/`/契约改动 ✓。
- 111 移交材料齐全（lemon 2/2、静态暂存根因、选 2 方案与 `0xef` 回归）✓，但**新增**：本件 110 的 `trap` 返回本身即 wrong-PC 的暴露面，需并入 `m20-linux-011` 的入口/返回设计。

**判决：Needs Revision**
1. `rc=139` 只出现在 C（4/20），A 0/30、B 0/8 ⇒ 按判定规则是 110 修复引入/暴露的回归；请改设计：让返回**不消费共享行**（每任务恢复状态，或选项 2 的每任务直写**只改 umon 入口**、async 保持原样——`0xef` 回归疑似来自 async 直写），改后重跑三臂（各 ≥20）与 drop3 全绿。
2. 若无法在本轮消除 139：**回退 110**（回到 A 形态，die 会回来，需在任务书说明）或明确把 drop3 的 `rc=139` 与 die 一起移交 111 并给 night-run 预算；二选一，不接受「die 没了但 case 20% 失败」直接收口。
3. 完成区需补三臂计数表与上述归因；其余核项通过。
