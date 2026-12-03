# m20-gem5-019: gem5 SE futex WAKE/REQUEUE EFAULT（上游通用 futexFunc + DADAO fork 同步）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无（DADAO fork ① 已由 `m20-testcases-035` 合入；探针确定性 ② 已由 `m20-qemu-006` 合入；本件主修的是上游通用 `futexFunc` 这一独立缺口）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；与 `m20-gem5-018` 串行/stacked）
**预估**：3 h
**档位**：中改（复核 ≤40 min；上游通用 futexFunc + 全 ISA 编译核对）
**状态**：待开始
**执行环境**：本地（私有 gem5 树；DADAO 实跑 + 全 ISA 编译核对）

## 背景（ISS-m20-004）

`ISS-m20-004` 记 gem5 SE futex 两项：① `FUTEX_WAKE`/`FUTEX_REQUEUE` 对未映射 `uaddr`/`uaddr2` 不返回 `EFAULT`（Linux `get_futex_key` 会，gem5 无宿主内核、须自复刻）；② 探针 `requeue.neg-wake-woken` 依赖 100 ms 停靠窗，高负载偶发假红（`want=2 got=1`，只假红不假绿）。

现状核实（2026-12-03）：**DADAO fork 已覆盖**——① 的 DADAO 侧由 `m20-testcases-035` 合入（`se_workload.cc.patch` WAKE `:4338`、REQUEUE `:4358`(uaddr)+`:4361`(uaddr2) 已 `readGuestWord`⇒EFAULT，含删除校验注入验证）；② 由 `m20-qemu-006` 合入（`futex_probe.c` 改 `wait_parked`/`wait_woke` 确定性握手；根因是 guest LR/SC 非原子、非探针，`ISS-m20-160` 已关）。**仍未修的是上游通用实现**：`src/sim/syscall_emul.hh::futexFunc<>`（riscv/arm/x86/power/mips/sparc 共用）的 WAKE/WAKE_BITSET 不校验 `uaddr`、REQUEUE/CMP_REQUEUE 不校验 `uaddr2`——本件主修，其余 ISAs 只做编译/静态核对（不声称实跑）。

## 范围

1. 上游通用 `src/sim/syscall_emul.hh::futexFunc<>`（`:382-514`）补 EFAULT 触达校验：
   - `FUTEX_WAKE`（`:422-423`）/`FUTEX_WAKE_BITSET`（`:424-425`）：进入 `futex_map.wakeup{,_bitset}` 前先触达 `uaddr`，未映射 ⇒ `-EFAULT`；
   - `FUTEX_REQUEUE`/`FUTEX_CMP_REQUEUE`（`:426-439`）：现只校验 `uaddr`（`:430-432`），补 `uaddr2` 触达校验，未映射 ⇒ `-EFAULT`。
   - **触达机制（关键，勿用 `copyIn`）**：`BaseBufferArg::copyIn` 恒返 `true`（`syscall_emul_buf.hh:80-85`「no EFAULT detection for now」），其内部 `readBlob` 对 fault 直接 `fatal`；须改用 `SETranslatingPortProxy(tc).tryReadBlob(uaddr, &w, sizeof w)`（`translating_port_proxy.cc:89-98` 翻译失败返 `false`），与 `openatFunc` 的 `tryReadString ⇒ return -EFAULT`（`:834-835`）同 idiom；返回值用 `-EFAULT`（与文件内其余 `-EFAULT` 一致；`kern/linux/linux.hh` 无 `TGT_EFAULT`）。语义顺序对齐 Linux：WAKE 先 `get_futex_key` 再读 waiter；REQUEUE 先负计数 `EINVAL`（`:429` 已有）再 `get_futex_key(uaddr1)`、`get_futex_key(uaddr2)`、再 CMP。
2. DADAO fork `se_workload.cc` 同步：WAKE/REQUEUE 的 `readGuestWord` 已合入（见背景），本件**确认**即可并作为注入/实跑目标；仅当核对发现等价校验缺失才补。
3. 补丁落册：`src/sim/syscall_emul.hh` 现为未打补丁的上游文件（`components/gem5/patches/src/sim/` 只有 `Process.py.patch`/`process.cc.patch`），须新增 `components/gem5/patches/src/sim/syscall_emul.hh.patch` 并在 `components/gem5/series` 追加（109→110）；`components/gem5/changelog.md` 加一条记录。

## 验收

1. 未映射 `uaddr`/`uaddr2` ⇒ `EFAULT`，与 Linux/qemu-user 一致：DADAO 实跑 `futex_probe.c` 的 `fault.wake-uaddr`/`fault.requeue-uaddr`/`fault.requeue-uaddr2`（每引擎 3 条 PASS）。
2. 已映射路径不回归：探针 host/gem5/qemu 断言逐行一致；代表集 `arch-*`、`check_tiny_hmon` 不回归。
3. 上游通用改动：gem5 **全树编译通过**（覆盖 riscv/arm/x86/power/mips/sparc 的 SE 实例化）；静态核对 EFAULT 逻辑与 Linux `get_futex_key` 顺序一致；**不声称已实跑**（只有 DADAO 实跑）。
4. 探针 `requeue.neg-wake-woken` 确定性同步：空载/高负载各 5/5 绿（m20-qemu-006 已落地，本件确认）。
5. 注入（DADAO fork 去掉 WAKE/REQUEUE 的 `readGuestWord`）⇒ 探针红；`cp`+md5 还原 ⇒ 绿。
6. `check-patch-tree` gem5 段 0 problem（含新补丁）；证据 `run.sh`；不提交 git；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-gem5-019`，从 master `HEAD`）；私有 gem5 树（`private_source.sh`，用完即清，共享 `.work/source/gem5` 只读）；新增补丁按 `docs/Process-01` 用 `make_patch.py` 重导出 + `series` 追加 + changelog；还原一律 `cp`+md5；不提交 git；证据脚本固定名 `run.sh`。修后由主会话关闭 `ISS-m20-004`（`resolved_by: m20-gem5-019`；其 ①DADAO 侧/② 实由 m20-testcases-035/m20-qemu-006 完成，本件补上游通用 ① 并作最终收口）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
