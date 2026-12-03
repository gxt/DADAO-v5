# m20-linux-016: 剩余内核与长尾批（6 条 open issue 承接）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-009`（mode-switch 首因，已验证）——本件修同根第二实例；gem5 SE 子项独立树
**可并行分片**：否（同写 linux 私有树入口汇编；gem5 SE 子项独立树，可与内核子项并行）
**预估**：12–15 h（6 条按条累计，见逐条）
**档位**：大改（内核恢复路径 + gem5 SE 信号/fork 交互定位，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（内核私有树 + qemu Vast；gem5 SE 私有树）

## 背景

本批承接 `issues-m20.yaml` 中**仍 open 且属内核 / 长尾**的一批 issue，防上下文压缩丢失。统一口径：不改 spec/契约语义；每条独立验收、每条有可达 FAIL。

## 覆盖 issue（逐条）

### ISS-m20-114 · mode-switch 同根第二实例（smon 睡眠任务恢复）
- **范围**：`components/linux/**`（`arch/dadao` 的 smon 睡眠任务恢复路径，做与 `m20-linux-009` 同款的 cfx 再建立或证明其不可达）。
- **现码**：`m20-linux-009` 已修 `dadao_umon_enter_user` 的实例（S8 覆盖），但同根另一实例未修：睡在 `cfx_smon` 的任务在 hart 被移回 `cfx_umon` 后，恢复自身时仍执行 `escape cfx_smon`；其 SP 在内核栈、不会出现 `supv entry frame off the kernel stack`，与 `ISS-m20-110` 现场可区分。
- **要做**：在 smon 睡眠任务的恢复路径做同样的 cfx 再建立（或证明其不可达），并加探针。
- **验收**：smon 睡眠任务在 hart 移回 umon 后恢复自身不再执行 `escape cfx_smon`；探针可证明（或证明路径不可达并落档）。
- **可达 FAIL**：注入「去掉 cfx 再建立」⇒ 恢复时仍 `escape cfx_smon`；修复 ⇒ 不执行。

### ISS-m20-380 · gem5 SE `raise-race` livelock（fork-in-signal 丢信号）
- **范围**：`components/gem5/**`（`src/arch/dadao` 的 RT signal 投递与 fork 交互）。
- **现码**：`regression/raise-race` 主线程发 100 次 `pthread_kill(SIGRTMIN+1)`、handler 内 `fork()` 计数 `c1`、最后 `while(c1<100);` 忙等；gem5 SE 上 livelock（38.7 h 100% CPU、guest 0 B、stats 未写），5 次迭代探针 `c1` 卡在 3/5 且 spins 持续增长 ⇒ 丢信号/不前进（gem5 SE 的 fork-in-signal-handler 路径）。
- **要做**：定位 gem5 SE DADAO 的 RT signal 投递与 fork 交互（`c1` 不前进根因），修复后重跑原例 100 次。
- **验收**：`raise-race` 在 gem5 SE 上 `c1` 前进到 100 且退出（100 次重跑无 livelock），或定位到根因并登记 KNOWN-RED（贴 run.log + 根因）。
- **可达 FAIL**：注入「回退修复」⇒ `c1` 卡住/超时；修复 ⇒ 100 次通过。

### ISS-m20-551 · M45 自检项 `e4-irq-from-kernel` 结构性不可满足（P2）
- **范围**：`components/linux/**` M45 探针（`m45_entry_selftest.c:405` 的 `m45_expect_ge("e4-irq-from-kernel", 1, ...)`）+ 探针代码注释。
- **现码**：`m45_note_irq()` 仅在 `kernel/entry_common.c:247` 用户态异步入口调用（`user_mode(regs)` 真 ⇒ `m45_irq_user`），ADR-0066 D5 规定 supv 不收硬件异步 ⇒ `m45_irq_kernel` 恒 0，`m45_expect_ge(..., 1, ...)` 必 FAIL；`m20-testcases-053` soak 2000/2000 红即此原因，并使 soak 探针自评 rc=1。
- **要做**：按 ADR-0066 D5 与 spec 重定该自检项期望——内核态 IRQ 计数改为「不适用/条件断言」或改由**可满足的等价覆盖**替代（例如在同一异步入口验证 user→kernel 的 `get_irq_regs()`/`in_hardirq()` 语义），**不得**放宽成恒真、不得删除对 e1/e2/e3 的覆盖；探针代码注释须写明依据（ADR-0066 D5）。
- **验收**：soak 探针不再因该项自评 rc=1；128 启小样本 + 现成 2000 启归档重采计数；`check-linux-k6` rc=0。
- **可达 FAIL**：注入「把期望改回硬 ≥1」⇒ 该项红（复现）；重定期望 ⇒ 不红。

## 关闭 issue 的时机

- 每条 issue：**修完 + reviewer 复核 Accepted 后**由主会话关闭（`resolved_by: m20-linux-016` + `python3 tools/infra/check_issues.py --update` 刷新 `manifests/issues-counts.lock.toml`）。

## 追加条目（覆盖自检 2026-12-03，3 条）

覆盖自检发现以下 open issue 无既有任务书承接、属本批（linux）范围，追加如下。

### ISS-left-009 · `handle_softirqs` `die=0xe4`/`pf-va=0x0` 变体（随 soak 复现抓证）
- **范围**：linux soak 复现时抓 `ip`/`rb4`/`va` 与 `handle_softirqs` percpu 基址（随 soak，预估 0）。
- **现码**：`die=0xe4`（PTWMEM，坏指针取数）的 `pf-va=0x0` 变体（`ISS-left-022` 是 `pf-va=0x10` 独立签名），`m18-linux-029` 后无新样本；逐启 console 归档已落地。
- **要做**：并入下次 linux soak，按原文抓 `ip`/`rb4`/`va` 与 `handle_softirqs` percpu 基址。
- **验收**：复现时抓到定位所需现场（或明确无新样本并落档）。
- **可达 FAIL**：注入「不抓 percpu 基址」⇒ 复现时无从定位（不可诊断）；抓 ⇒ 可定位。

### ISS-left-011 · K1 门控「阶段顺序」证据间接（BootROM 三阶段无 semihosting 标记）
- **范围**：`tests/shared/bootrom/**`（实际 `tests/ee-vast/{power,hmon_k0_vast,smon_k0_vast}.S`）+ `tools/qemu/k0_boot_probe.py`（`build_firmware` 增 `power_defs` defsym 入口）。
- **要做**：给三阶段各加 1 行 semihosting 标记（`--defsym` 默认 0 门控，仅 K0/K1 打开；chipyard 侧 `power_vast.S` 与签入 bootrom hex 逐字节不变），`check-linux-k1` 改为直接断言顺序。
- **验收**：K1 可直接观测三阶段相对顺序；`check-linux-k0`/`k1` rc=0；chipyard bootrom hex 逐字节不变。
- **可达 FAIL**：注入「不加 defsym 标记」⇒ K1 仍只能间接证明顺序；加标记 ⇒ 直接断言。

### ISS-left-012 · `TASK_UNMAPPED_BASE` 页对齐无断言（R1 未落地）
- **范围**：`components/linux/**`（补 `k5_pagesz_selftest` 打印 exec 后 `mm->mmap_base` 并断言页对齐）。
- **现码**：`processor.h.patch:113` 有 `TASK_UNMAPPED_BASE`，但全仓无「exec 后 `mm->mmap_base` 页对齐」断言；用户态不可观测，须内核侧探针。
- **要做**：补 `k5_pagesz_selftest` 探针，断言 exec 后 `mm->mmap_base` 页对齐，接 `check_k5`。
- **验收**：探针覆盖「exec 后 mmap_base 页对齐」（区别于 A2 的 `mm_alloc` 路径）。
- **可达 FAIL**：注入「去掉页对齐」⇒ 探针红；还原 ⇒ 绿。

## 未覆盖 open 清单（待主会话另立）

以下 open issue **不属本三份书范围**（llvm / picolibc / idl / spec·docs 模块），无既有任务书承接，留给主会话另立任务：

- **ISS-425**（llvm）：`DADAORegisterInfo.cpp:44` 仍以 `DADAO::RBSP` 作 RA 寄存器，与 MC 侧 `ra63` 不一致（无消费者）；统一 ra63 + 断言。
- **ISS-506**（picolibc）：`sysconf(_SC_CLK_TCK)` 仍返 `SYS_TICKFREQ`（1e9），与 `times()` 的 `CLOCKS_PER_SEC`（1e6）不一致；新增 `sysconf.c.patch` 返 `CLOCKS_PER_SEC`。
- **ISS-left-002**（idl）：`idl/docs/trace-format.md:78` 引用不存在的 `check_trace_parity.py`；改为运行期工具名或不指名。
- **ISS-left-014**（spec/docs）：`docs/DDLN/C-资源管理/DD-C009` L66/L68 仍写「两层掩码」「编号小的先处理」，与 DD-C008 矛盾；改两行（③互斥说明待 architect）。

## 验收标准

1. 逐条按上面「验收」跑通，贴真实 rc；每条有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
2. 不改 `spec/`、`.tao/contracts/` 语义；不改引擎生产语义（ISS-m20-380 的 gem5 修复本身除外）。
3. 范围对账：`git status -uall` 只含 linux/gem5 受控文件 + 任务书 + `issues-m20.yaml` + `issues-counts.lock.toml`；无越界。
4. 收尾跑受影响门控（`check-linux-*`、`check-gem5-*`）rc=0（基线红按 AGENTS §4 记 KNOWN-RED）。

## 约束

- 独立 worktree（分支 = `m20-linux-016`）；不提交 git（工程师）；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径、无 `.work/**` 具体路径；证据脚本 = 运行期证据目录内 `run.sh`。
- 内核子项在 linux 私有树 `make_patch` 导出；gem5 SE 子项在 gem5 私有树；共享源树只读。
- 禁 `pkill -f`、禁 `git add -A`；术语 `bank` = 寄存器组。
- **新发现只能用预留号段 `ISS-m20-760`–`779`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
