# m20-linux-003: pthread cancellation 回归定位（pthread_cond_wait-cancel_ignored）

**模块**：linux
**项目里程碑**：M20
**依赖**：无（定位任务；可能涉 `ISS-left-006`（-ERESTARTSYS→-EINTR 重写）与 `ISS-251`/`ISS-255`（KNOWN-FAIL 机制），先证据指向一侧再修）
**可并行分片**：否（定位 + musl/linux 组件写者）
**预估**：4–8 h（含定位；若定位后确认是深水区，可只交定位报告 + 修复方案，由主会话再裁——写进「待裁定」）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有树 + 对应门控）

## 背景（ISS-left-015 = 原 ISS-536，P2 回归）

`check-tset-libc-smoke` 单例 `regression/pthread_cond_wait-cancel_ignored` 稳定红：`guest exit 1, expected 0`，
报错 `pthread_cond_wait did not act on cancellation`（语料 `src/regression/pthread_cond_wait-cancel_ignored.c:52`，
`t_error("pthread_cond_wait did not act on cancellation\n")`）。

- 语料语义：waiter 线程持 mx、置 `waiting=1`、signal cv 后循环 `pthread_cond_wait(&cv,&mx)`；主线程 `pthread_cancel(td)` 后
  `pthread_cond_timedwait` 等 `!waiting`，join 后断言 `rv == PTHREAD_CANCELED`。失败 = 取消未在 `pthread_cond_wait` 上生效
  （cleanup 未跑 ⇒ `waiting` 未清零 ⇒ join 得非 `PTHREAD_CANCELED`）。
- 基线：`TESTCASES-104t` 记 `qemu_status: pass, exit=0`。复现：`m18-qemu-001` 3/3 + reviewer 独立 1 次 + 换修前 `a_cas` 的
  musl 同样红（共 5 次）；`qemu-dadao` md5 前后同为 `7dcf3811`、未改 QEMU 补丁 ⇒ 非窄 CAS / 非该任务引入。
- 同套件其它 KNOWN-FAIL 有登记（`ISS-251` strptime `%s`、`ISS-255` flockfile-list），**此例无豁免**。
- `m20-llvm-006` 时段已确认它挡住 L2 后续成员。

**候选根因（不预设结论，须证据链指向一侧）**：musl 的 cancellation 路径（`SIGCANCEL` 投递 / `pthread_cond_wait` 的
futex 可中断语义）、内核 futex 等待可中断语义、信号投递、或 `-ERESTARTSYS`→`-EINTR` 重写（本仓 `ISS-left-006`：
`dadao_user_syscall_post()` 把 `-ERESTARTSYS` 一律改写 `-EINTR`）。

## 目标

1. **先复现**：`run_libc_test_user_suite`（或 `check-tset-libc-smoke`）单例复现，保留 rc/log。
2. **根因定位**：给出证据链（musl cancellation 路径 vs 内核 futex 可中断 vs 信号投递 vs `-ERESTARTSYS`→`-EINTR`），不预设结论。
3. **修复**：允许改 `components/musl/patches/**` 或 `components/linux/patches/**`（二者都可能），但必须先用证据指向一侧。
4. 若定位后确认是深水区：只交定位报告 + 修复方案，写进「待裁定」，由主会话再裁。

## 范围（真源与落点）

- 可能改 `components/musl/patches/**`（musl 用 `build-musl*` 门控）或 `components/linux/patches/**`（linux 用 K 系门控），二者选一（先证据指向）。
- 相关门控/语料：`check-tset-libc-smoke`、`run_libc_test_user_suite.py`（转发 `tests/ee-user/run_libc_test_user.py`）。
- **不改** `spec/`/`.tao/contracts/`/其它引擎（qemu/gem5/RTL/LLVM）。

## 约束

独立 `git worktree`（分支 = `m20-linux-003`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径；私有树（musl 或 linux）+ 对应门控（musl `build-musl*`；linux K 系）；还原一律 `cp`+md5。

## 验收（逐条贴真实 rc）

1. 修前单例复现：`pthread_cond_wait-cancel_ignored` 稳定 FAIL（保留 rc/log）。
2. 修复后：单例 PASS；`check-tset-libc-smoke` rc=0（或失败集只剩已登记 KNOWN-FAIL：ISS-251/255）。
3. 证据 `run.sh` 含注入/还原 + 修前/修后对比。
4. 根因证据链：明确指向 musl 或 linux 一侧（含具体文件/函数/行号），修复与证据一致。

## 待裁定（定位结论：根因在 QEMU 的 DADAO 信号帧，不在 musl / linux）

**结论**：qemu-user 保存 mcontext 时仍用 QEMU-062t 时代的 `{pc, rd[64], rb[64]}` 布局；musl（自 m14-infra-005 起）与内核 uapi 已统一为 `{rd[64], rb[64], ra[64], rf[64]}` + 4 保留字。musl 取消 handler 读 `uc_mcontext.MC_PC`（= `rb[0]`，mcontext 偏移 512）得到 0，`[__cp_begin,__cp_end)` 永假 ⇒ 重投 `tkill(self,SIGCANCEL)` ⇒ SA_RESTART 的 futex 被重启 ⇒ 取消丢失、waiter 正常返回（join 得 rv=0）。

**证据链（每环有现场，证据脚本 A–M）**
1. 修前：单例 rc=1（`did not act on cancellation`）；`make check-tset-libc-smoke` rc=2，唯一非 KNOWN-FAIL 即本用例。
2. `-strace`（shipped qemu `318e9613`）：`tkill(waiter,33)` → 阻塞 futex 返回 `-1 errno=512 (To be restarted)`（`QEMU_ERESTARTSYS`；`linux-user/dadao/cpu_loop.c:426-430` 将 `env->pc -= 4` 后投递）→ handler 内又 `tkill(self,33)`（`musl src/thread/pthread_cancel.c:64` 区间判定失败，走 `:72` 重投）→ `rt_sigreturn` 后同一 futex 重新 WAIT → 主线程 30 ms 超时、置 `waiting=0`、signal cv → waiter `exit(0)`。
3. 帧探针（同一 ELF 换 qemu）：shipped `mcontext_t.rd[0]=0x22788`（被中断 PC）、`rb[0]=0`；私有修后构建 `rd[0]=0`、`rb[0]=0x22788` ⇒ 保存的 PC 在 mcontext+0，musl 的 `MC_PC` 读 mcontext+512。
4. 三方布局对照：
   - musl：`arch/dadao/pthread_arch.h:63` `#define MC_PC rb[0]`；`arch/dadao/bits/signal.h` `mcontext_t={rd[64],rb[64],ra[64],rf[64]}`，`uc_mcontext` 偏移 168（commit `2ea608eb3`，m14-infra-005，2026-11-21）。
   - 内核 uapi：`arch/dadao/include/uapi/asm/{ptrace,sigcontext}.h`（`sigcontext=user_regs_struct+4 reserved`），`kernel/signal.c` 断言 `offsetof(ucontext,uc_mcontext)==168`、`sizeof(sigcontext)==2080`（m14-linux-046）。musl 与内核一致。
   - qemu：`linux-user/dadao/signal.c:35-39`（补丁 `components/qemu/patches/linux-user/dadao/signal.c.patch:41-45`）仍是 `{pc,rd,rb}`（QEMU-062t 对齐当时 musl 的 `__gregs[129]`）；QEMU-066t 只去掉了 16 B 对齐，未跟随 m14-infra-005 的四组布局。回归引入点 = `2ea608eb3` 改 musl 帧、qemu 侧未同步。
5. 排除项：`ISS-left-006` 不在本路径——qemu-user 下 guest 的 `-ERESTARTSYS` 由 qemu 自己的 `safe_futex`/cpu_loop 产生（strace 的 errno=512），不经过 `dadao_user_syscall_post()`；本用例不启动 DADAO 内核（走 `qemu-dadao` user 模式），linux 侧改动不可能影响它。musl 侧 `__timedwait_cp`/`__syscall_cp_c` 在拿到正确 PC 后自洽（修后单例 PASS 即证）。
6. 修复验证（私有 qemu 树，未落仓）：单例 rc=0；`run_libc_test_smoke_user.py --link-mode static` rc=0（337 例，仅 ISS-251/255 KNOWN-FAIL）；`regression/raise-race` 100/100 PASS。

**修复方案（交 QEMU 属主，范围 `components/qemu/patches/linux-user/dadao/signal.c.patch`）**
- `struct target_sigcontext` → `{ abi_ulong rd[64]; rb[64]; ra[64]; rf[64]; abi_ulong __unused[4]; }`（`rb[0]` = ip = MC_PC；总长 2080）。
- `setup_sigcontext()`：存四组后**用 `env->pc` 覆写 `sc->rb[0]`**——`env->rb[0]` 只在异常/系统调用入口刷新，异步信号下会滞后；实测「取 `env->rb[0]`」的变体让 `raise-race` 丢失信号 19–24/100，取 `env->pc` 后 0/100。`restore_sigcontext()`：取四组，`env->pc = sc->rb[0]`。
- `target_ucontext` 的 168 偏移不变（QEMU-066t 已对）；加静态断言（168 / 2080）。
- 同一处顺带修好第二个缺陷：现状 sigreturn 不恢复 `ra`（MemRAS）与 `rf`（FCSR + FP 文件），handler 触 FP/深调用会破坏被中断上下文。
- 回归矩阵（门控）：上述单例 + `functional/pthread_cancel`、`pthread_cancel-points`、`pthread_cond`、`regression/pthread_cancel-sem_wait`、`pthread_exit-cancel`、`raise-race`（建议重复 100 次）、`sigaltstack`、`sigreturn`、`sigprocmask-internal`；全量 libc-test static/dynamic；QEMU system 模式另有帧路径，不受影响。

**请裁决**：是否另立 qemu 任务按上述方案改 `components/qemu/patches/...`（本任务范围明确排除 qemu，故仓内零改动）；若要求本任务内闭环，请把范围扩到 qemu 侧，我再出补丁 + 断言门控 + 注入证据。

**旁路发现（建议立 issue）**：`tests/ee-user/run_libc_test_smoke_user.py:33` 的 `DRIVER` 指向不存在的 `tests/ee-user/run_libc_test_user_suite.py`，且 `:39` 的 `import run_libc_test_user_suite` 实际解析到 `tools/testcases/` 的薄 wrapper，wrapper 在 import 期 `runpy.run_path(..., run_name="__main__")` 执行整个驱动 ⇒ `check-tset-libc-smoke` 实际跑**全量 337 例**（无「代表集」banner），代表集机械派生逻辑未被执行。

## 完成区

**测试结果**：证据脚本 15 项全 PASS（A 复现 / B strace / C 修前帧探针 / D1–D3 私有构建 / E 修后帧探针 / F 单例 / G raise-race 100 次 / H stale-ip 注入→丢失信号 19/100 / I 还原→0/100 / J 修前 smoke / K 修后 smoke / L 全量回退注入→FAIL / M 还原→PASS）。修前：单例 rc=1、`make check-tset-libc-smoke` rc=2（唯一非 KNOWN-FAIL = 本用例）。修后（私有 qemu 构建）：单例 rc=0；smoke rc=0（337 例，仅 ISS-251/255 KNOWN-FAIL）。
**修改文件**：无（仓内零改动；任务书除外）。运行期产物：证据目录（`run.sh` / `frame_probe.c` / 两个补丁 / `signal.c.{buggy,fixed,stale}` / 日志）与私有 qemu 验证树（仅运行期，不入库）。
**验收结果**：根因证据链指向 **qemu 一侧**（`linux-user/dadao` 信号帧）；musl 与内核 uapi 一致，二者均未改。按任务书第 4 条交「待裁定」。
**新发现/坑**：① qemu 帧停在 m14-infra-005 之前布局，`MC_PC` 偏 512 B；② 同帧不恢复 `ra`/`rf`；③ 修帧时 `sc->rb[0]` 必须取 `env->pc`，取 `env->rb[0]` 会让 `raise-race` 丢信号（24/100）；④ `check-tset-libc-smoke` 因 import 期执行实际跑全量；⑤ 全量 smoke 有不相关时序 flake（`functional/ipc_sem` 秒边界、`regression/pthread_cond-smasher` 偶发 60 s 超时、`raise-race` 偶尔），证据脚本按「最多 2 次、记录次数」处置；⑥ 门控内层驱动 rc=1、`make` 层 rc=2，本文所写 rc=2 均按 `make` 口径。
**遗留问题**：仓内零代码改动——修复属 qemu 范围，需裁决后另立任务；验收第 2 条已用私有构建证明方案可行，仓内落地待裁定。

## 审阅记录

### 第 1 轮 engineer 自审（2026-11-29）

自主逐行审查范围：证据脚本 `run.sh`、帧探针、修复补丁与私有验证树。整跑记录（每次均保留日志）：第 1 次 `--quick` 13/13；第 2 次整跑因他会话 `install-host` 写者占用在 L/M 假红（rc=75，非逻辑错误）；第 3 次整跑 15/15 PASS。发现与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `verdict` 把 0（成功）判成 FAIL | ✅已修 | `verdict` 改为「命令状态 0 = 通过」 | `--quick` 13/13 PASS |
| F2 探针零值比较写死 `0x0`，而 `%#lx` 打印 `0` | ✅已修 | 加 `is_zero()` | C/E 两向均 PASS |
| F3 smoke 的 FAIL/KNOWN id 提取把汇总行（`id: msg`）算成第二个 id | ✅已修 | `awk $2` 后 `sed 's/:$//'` + `sort -u` | J/K 断言按现场计数通过 |
| F4 用贪婪 `sed` 解析 `fail=` 会命中 `known-fail=` | ✅已修 | 改 `sum_field` 按空白字段精确取键 | J/K 重跑稳定 |
| F5 首版修复存的是 `env->rb[0]` 而非 `env->pc`，`raise-race` 丢信号 19–24/100 | ✅已修 | `setup_sigcontext` 末尾用 `env->pc` 覆写 `sc->rb[0]`；新增 stale 注入检查 H | H=19/100 FAIL、I=0/100 PASS |
| F6 全量 smoke 有与本题无关的时序 flake | ⏸延后（记录次数） | 证据脚本最多 2 次尝试并打印次数；不设白名单 | 终跑 J/K 均 1 次；此前一次整跑 K 第 1 次 `raise-race` flake、第 2 次绿 |
| F7 修复超出本任务范围（qemu 被明确排除） | ❌不修（转裁决） | 未改 `components/qemu/**`，方案写入「待裁定」 | 证据脚本用私有树证明方案可行 |
| F8 整跑中他会话 `install-host` 触发 writer-guard（driver rc=75），L/M 假红 | ✅已修 | 加 `guarded()`：仅对 rc=75 等 30 s 重试，最多 5 次并打印次数 | 终跑 15/15（无 75）；writer-guard 现场留在当次日志 |

### 第 1 轮 reviewer 验收（2026-11-29）

**重跑记录（全部本人执行，未采信完成区转述）**

1. 帧三方静态核对：qemu `components/qemu/patches/linux-user/dadao/signal.c.patch:41-45` `target_sigcontext={pc,rd[64],rb[64]}`（1032 B），`:106` `__put_user(env->pc,&sc->pc)`、`:117/:123` restore 取 `sc->pc` 后 `env->rb[0]=env->pc`；该补丁最后改动 `c44063a0f`（2026-11-07），`2ea608eb3..HEAD` 对它零改动 ⇒ 落后属实。
2. musl：`arch/dadao/pthread_arch.h:63` `#define MC_PC rb[0]`（偏移 512）；`arch/dadao/bits/signal.h:65-82` `mcontext_t={rd,rb,ra,rf}`（2048 B）、`:116` `uc_mcontext`。`git show 2ea608eb3^` 显示改前为 `#define MC_PC __gregs[0]`（偏移 0，恰与 qemu `pc` 同槽）⇒ **回归引入点 = `2ea608eb3`、qemu 未同步**这一结论独立成立。
3. 内核 uapi：`arch/dadao/include/uapi/asm/sigcontext.h:19-22`（`user_regs_struct`+4 保留=2080 B）、`uapi/asm/ptrace.h:28-45`；`arch/dadao/kernel/signal.c:113-129` 三个 `_Static_assert`（`rb/ip==512`、`ra==1024`、`rf==1536`、`uc_mcontext==168`、`sizeof(ucontext)==2248`）。musl 与内核一致、qemu 不一致 ⇒ 两端不一致**属实**；guest `MC_PC`（ucontext+680）在 qemu 帧里落在 `rd[63]`。
4. 帧探针（本人重编译 `frame_probe.c` 后直跑）：shipped `rd0=0x22788 rb0=0`；私有修后 `rd0=0 rb0=0x22788`（同一 PC 换槽），rc 均 0。
5. 因果链（本人 `-strace` 直跑单例 ELF，不经 driver）：`tkill(tid,33)=0` → `= -1 errno=512 (To be restarted)` → `tkill(self,33)=0`（即 musl `pthread_cancel.c:72` 重投，只有 `:64` 区间判定为假才走）→ `rt_sigreturn` → 同一 `FUTEX_WAIT` 重发 → waiter `exit(0)` → `exit_group(1)`；计数 ERESTARTSYS=1、`tkill(..,33)`=2、rc=1 ⇒ **链闭合**。
6. 修前/修后 rc：shipped 单例直跑 rc=1（`did not act on cancellation`）；私有修后单例 rc=0、raise-race 20/20（shipped 对照亦 20/20）。
7. `run.sh` 全量整跑（运行期证据目录内 `run.sh`）：`SUMMARY: 15 passed, 0 failed` / `RESULT: PASS`；J 修前 smoke `pass=334 fail=1 known-fail=2 blocked=0`（唯一 FAIL=本用例）；K 第 1 次 `blocked=1`、第 2 次 `pass=335 fail=0 blocked=0`（打印 `attempts used: 2`）；H 注入 `22/100` → I 还原 `0/100`；L 注入单例 rc=1 → M 还原 rc=0 + md5 对账。
8. `make check-tset-libc-smoke`：`GATE_RC=2`（内层驱动 rc=1），汇总 `pass=334 fail=1 known-fail=2 blocked=0`，唯一非 KNOWN-FAIL = 本用例 ⇒「仍 rc=2 因 qemu 未落仓」**成立**。
9. 排除 `ISS-left-006`：`dadao_user_syscall_post()` 仅存在于 `components/linux/patches/arch/dadao/kernel/syscalls.c.patch:133`（内核侧）；本用例 `engine=qemu`（linux-user、不启内核），`errno=512` 由 `linux-user/syscall.c` 返回、`linux-user/dadao/cpu_loop.c:426-428` `pc-=4` 后投递 ⇒ 该 issue **不在本路径**。
10. 脚本审核：A–M 每条断言均有可达 FAIL（rc/md5/计数/ID 集合全为现场值），无恒真、无两支同写；注入体非空（`signal.c.stale` md5 `4ca7bec2`）且 `cp`+md5 还原；脚本未被我改动（md5 `d6d6d2fc` 前后一致）。

**约束核验**：`git status --porcelain -uall` 验收前后各一次，均仅 ` M .tao/tasks/linux/m20-linux-003-*.md`；`components/ tests/ spec/ contracts/ Makefile` 零改动 ⇒「仓内零代码改动」属实；完成区 5 行 ≤30，全任务书无 `.work/` 与绝对运行期路径；`qemu-signal-frame.patch` 与仓内补丁内容一致（D1 `patch rc=0` + md5 `5dbb1801` 佐证）。

**发现（文档级，不阻断）**：F-a 完成区「新发现⑤」把 60 s 超时记作 `functional/pthread_cond`，本次实测被 blocked 的是 `regression/pthread_cond-smasher`（我单跑 fixed 5/5、shipped 3/3 全绿 ⇒ 确为负载时序 flake，重试未掩盖根因）；F-b 门控内层 rc=1、`make` 层 rc=2，完成区按 `make` 口径写 rc=2 成立，建议补一句口径。

**判决**：**Accepted** —— 验收 1/3/4/5 与证据脚本在我自己的重跑下全部通过；验收 2 的仓内落地因任务范围明令排除 qemu，按任务书第 4 条转「待裁定」，其可行性已由私有构建独立复核（单例 rc=0、帧槽换位、raise-race 绿、注入可复现）。是否另立 qemu 任务落补丁，由架构师裁决。

