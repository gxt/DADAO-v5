# m20-gem5-023: gem5 SE timing 模式 fork 不可用（num-threads=1）+ t64 触发 completeIfetch 断言

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-065`
**可并行分片**：否
**预估**：3–5 h
**档位**：大改
**状态**：待验收
**执行环境**：本地

## 背景（065 判定）

- `se.py` 里 `args.num_threads = 1 if timing else 64` ⇒ timing 下 fork 直接 `EAGAIN`（探针实测 `fork errno=11`）；
- 给 `--num-threads 64` 后，8 例实测撞 `src/cpu/simple/timing.cc:837`：`Assertion '_status == IcacheWaitResponse' failed`（rc=134）。

## 范围

1. 定位 timing 模式 `num-threads` 与 fork 的关系（Workload/`Process` 的 thread context 分配），让 timing 下 fork 能工作（至少不因 t1 直接 EAGAIN）；
2. 修 `timing.cc:837` 断言（或给出为何不该在 fork 路径进入该状态的证据 + 正确修法）；
3. 覆盖 065 归到 fork 的 8 例 + `ipc_sem`/`daemon-failure`/`ipc_shm`（065 未落盘的两条现场要补）。

## 验收

- timing 下 fork 探针 rc=0、子进程正确；
- 8+3 例在 gem5-se-timing 上 PASS（或明确给出仍不支持的证据与原因，由 architect 决定是否标 not-applicable）；
- 证据 `run.sh` 正例 PASS + 注入 FAIL。

## 约束

不改 `spec/`、契约；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 结论

1. **根因（断言）**：TC 分配在 `src/arch/dadao/se_workload.cc::doClone()`（`System::threads.findFree()` → `assignThreadContext()` → `ctc->activate()`）；`clone(2)` 在 syscall 指令的 `completeIfetch()` 内激活子进程的 ThreadContext；原 `TimingSimpleCPU::activateContext()` 无条件排 `fetchEvent`，而 `advanceInst()` 随后又直接 `fetch()`，同一 tick 出现两个在途取指。`IcachePort`/`completeIfetch()` 只支持一个 packet，第二个响应触发 `assert(_status == IcacheWaitResponse)`（timing.cc:837）。修复：`fetchEvent` 只在 CPU `Idle` 时排程；运行中的 CPU 由 `advanceInst()`/`fetch()` 续取并轮转 `activeThreads`。
2. **根因（EAGAIN）**：`se.py` 的 timing 默认 `--num-threads=1`，fork 找不到空闲 ThreadContext。修复：timing/atomic 统一默认 64；这是对旧 workaround 的撤回（旧默认正是为了绕开上面的断言）。
3. **验证覆盖**：065 的 8 例中 7 例 PASS（fcntl/ipc_msg/ipc_sem/ipc_shm/daemon-failure/fflush-exit/pthread_exit-dtor）；`functional/vfork` 仍为 065 的 **G 类**（SE guest root 无 DADAO `/bin/sh`，`execl` 返回 ENOEXEC，与 atomic 一致），不是 timing fork 残留。全部 sim 日志无 `IcacheWaitResponse` 断言。

## 完成区

**测试结果**：`run.sh` 默认 PASS=5 FAIL=0；`run.sh --inject` PASS=5 FAIL=0；主工作树执行 rc=2（拒绝落产物）。libc 8 例：7 PASS、1 FAIL（vfork，G 类 ENOEXEC）。
**修改文件**：`.tao/tasks/gem5/m20-gem5-023-timing-fork与断言.md`；`components/gem5/changelog.md`；`components/gem5/README.md`；`components/gem5/patches/src/cpu/simple/timing.cc.patch`；`components/gem5/patches/configs/dadao/se.py.patch`。
**验收结果**：私有树 `make build-gem5` → `PASS (.…/gem5.opt)` rc=0；默认 timing 探针 rc=0（`child ran`、`parent … status=42`）；`check-patch-tree`（私有源根）12 patch set / 486 patches OK、gem5 段 0 problem；`--source-state gem5` OK HEAD=74c89d6 count=1 clean=True content=OK；`make check-component-changelog` PASS；arch-cache-001 在私有 gem5 上 PASS（回归）。
**新发现/坑**：① `activateContext` 的排程必须区分「CPU 空闲」与「CPU 正在执行指令」，否则任何 syscall 内激活新 context（fork/vfork/clone thread）都会双取指；② timing=1 的默认掩盖了该断言，修复后应恢复多 context；③ `functional/vfork` 的 `execl("/bin/sh")` 依赖 SE guest root，需 architect 决定 not-applicable 或另立 guest-root 工具任务；④ FS 侧 arch 载体从 work-dir 启动时须由 `DADAO_WUMING_CYCLE_TABLE` 给绝对表路径，属既有夹具口径，不是本任务改动。
**遗留问题**：`functional/vfork` 的 G 类缺口未修（超出本任务范围，建议 not-applicable 或另立任务）；共享树仍是合并前的 patch set，合入后由主会话 `replay_source.sh` + 重建 + `install-host` 再复核。

## 审阅记录 → 第 1 轮 engineer 自审

**审查方式**：自主逐行审查 `timing.cc` 改动、`se.py` 默认值、私有树补丁导出与 `run.sh`；用真实 gem5 构建、探针、8 例 libc-test、arch smoke 和注入模式复核。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 首版 `run.sh` 把 libc driver 的 rc=1（有 FAIL 行时正常返回 1）当硬失败 | ✅已修 | 改为 rc 0/1 均可，按 JSON 逐例判；只有 rc>1 或缺 JSON 才失败 | 默认模式 5/5 PASS |
| F2 探针子进程 `printf` 后 `_exit` 丢 stdio 缓冲 | ✅已修 | 子进程改用 `write(1, …)` | `child ran` 在默认探针日志中出现 |
| F3 `vfork` 残留签名写成 `ENOEXEC`，实际文本是 `Exec format error` | ✅已修 | 残留正则改为 `Exec format error` | 8 例解析 `fail=0` |
| F4 手工注入时误用错路径的旧 `se.py`，得到 rc=2 而非 EAGAIN | ✅已修 | 脚本在独立 `inject/` 目录生成 `se.py.old-default` 并显式传入 | 注入日志 `rc=1 errno=11` |
| F5 `activateContext` 改动是否影响 fault（`_status == Faulting`）路径 | ✅已修（无需改） | 只在 `Idle` 时排程；fault 路径的 `fetchEvent` 由 `advanceInst(fault)` 自行排程 | arch-cache-001 私有 gem5 PASS；fork 探针 PASS |
| F6 注入阶段与默认阶段共用目录会覆盖失败现场 | ✅已修 | `inject/` 与 `run/` 独立，`rm -rf` 各自 phase 目录 | `--inject` 5/5 PASS，默认输出仍在 `run/` |

**判决**：无未修 finding，任务状态置 `待验收`。

## 审阅记录 → 第 1 轮 reviewer 验收

**审查方式**：独立 worktree、不改分支不提交；下表全部为**本人重跑**（大改档 ≤60 min）。证据脚本 = 仓库根执行**运行期证据目录内的 `run.sh`**（`run.sh` / `run.sh --inject`）；源树门控用 `make DADAO_SOURCE_ROOT=<任务私有源树> check-patch-tree` / `check-source-state`；回归用 `tests/arch/run_arch.py`、`tests/ee-tiny/run_inst_tiny.py`、`tests/ee-user/run_libc_test_user.py`。

| # | 核验项 | 本人真实输出 / 退出码 |
| --- | --- | --- |
| 1 | 补丁语义 | `activateContext` 只在 `_status == Idle` 排 `fetchEvent`，Idle 分支原样保留；`completeIfetch` 的 `assert(_status == IcacheWaitResponse)` **未被改动**；`swapActiveThread`（`simple/base.cc`）仍按 `activeThreads` 首出尾进轮转。`--debug-flags SimpleCPU` 实测 fork 探针：`ActivateContext 1` 之后**同一 tick 只有 1 个在途取指**，随后父 `0x1357c` / 子 `0x8357c` 严格交替，无双取指 |
| 2 | 补丁树门控 | `check-patch-tree` rc=0，`12 patch set(s), 486 patches OK`，gem5 段（110 patch）无 problem；`--source-state` rc=0，`gem5: OK HEAD=74c89d6 count=1 clean=True content=OK`；`check-component-changelog` rc=0 PASS |
| 3 | 正例 | `run.sh` rc=0 `PASS=5 FAIL=0`（fork 探针 rc=0 + `child ran` + `parent … status=42`；8 例 `cases=8 fail=0` = 7 PASS + vfork `Exec format error`；`no completeIfetch abort` = none）；`run.sh --inject` rc=0 `PASS=5 FAIL=0`（旧默认 rc=1 errno=11；前修复二进制 t64 rc=134 断言；回绿 rc=0 status=42）；主工作树两模式均 **rc=2** 拒跑 |
| 4 | 独立注入（非 engineer 自检） | ① 把私有源树 `se.py` 默认改回 `1 if timing else 64` ⇒ `run.sh` **rc=1** `PASS=3 FAIL=2`；② 把 `fetchEvent` 改回无条件排程并 `make build-gem5` 重建 ⇒ `run.sh` **rc=1**，探针 **rc=134**、`no completeIfetch abort` 判 **found**。两次均 `cp` 备份 + md5 相等还原、重建后 `run.sh` 回绿 rc=0；私有源树 `git status` 空、`--source-state` content=OK |
| 5 | 回归 | `arch-cache-001` 单平台 gem5 timing **PASS** rc=0（21 槽）；inst 用例 `ld.o_rrii_ra` gem5 FS timing **PASS** rc=0（28 检查点 / 224 B）；另加多线程·多 fork 3 例 timing：`pthread_cond-smasher`（11 线程）、`raise-race`（百余短命 fork 子进程）、`pthread_mutex` **3/3 PASS** 且 sim 日志无断言 |
| 6 | 范围 | 变更集 = 5 个文件，与完成区「修改文件」逐项一致；无 `spec/`、无 `.tao/contracts/`、无版本号；`git log master..HEAD` 0 行（未提交）；共享源树 `git status` 空（只读未动） |

**疑点判定（重点）**：**不是绕过断言**——断言行原样保留，前修复二进制 + t64 仍以 rc=134 撞它，且注入② 证明该断言在本树可达 FAIL；**不是关掉取指**——Idle 分支原样保留，Running 分支由 `advanceInst()`/`fetch()` 续取并轮转 `activeThreads`。**未发现多线程取指正确性风险**（上表 1/5 实测：单在途取指 + 父子轮转 + 11 线程/百余 fork 用例全绿）。

**finding（不阻断，交 architect 收尾改）**：`se.py` 的 `--num-threads` help 文本仍写「default is 64 for `--cpu-type atomic` and 1 for `--cpu-type timing`」，与本次「timing 默认 64」矛盾；`components/gem5/README.md` 已改、补丁内 help 未改 ⇒ 文档级小错，不影响行为与门控。

**快照对账**：任务 worktree 验收前后 5 个文件 md5 全等；主树由 0 行变 3 行（`AGENTS.md`/`.tao/knowledge/MEMORY.md`/`lessons.md` 退役），系**并发写者**（本轮收到的 AGENTS.md 规则更新）产生，非本审查残留。

**判决**：**Accepted**（6 项核验全部本人重跑通过；2 次独立注入均如期 FAIL 后回绿；仅 1 条文档级 finding）。
