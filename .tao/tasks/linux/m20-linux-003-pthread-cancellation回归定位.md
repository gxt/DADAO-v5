# m20-linux-003: pthread cancellation 回归定位（pthread_cond_wait-cancel_ignored）

**模块**：linux
**项目里程碑**：M20
**依赖**：无（定位任务；可能涉 `ISS-left-006`（-ERESTARTSYS→-EINTR 重写）与 `ISS-251`/`ISS-255`（KNOWN-FAIL 机制），先证据指向一侧再修）
**可并行分片**：否（定位 + musl/linux 组件写者）
**预估**：4–8 h（含定位；若定位后确认是深水区，可只交定位报告 + 修复方案，由主会话再裁——写进「待裁定」）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
