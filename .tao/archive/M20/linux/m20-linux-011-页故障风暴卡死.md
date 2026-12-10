# m20-linux-011: 用户态页故障风暴卡死内核（ISS-m20-111）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-008`（110/112 已修）、`m20-linux-012`（模型迁移；本件在其分支之后/合并后开工，linux 单写者）
**追加范围（2026-12-02，046 kselftest 迁移暴露）**：`FUTEX_WAIT`/`timers` 用户态等待 HOST_TIMEOUT（`futex-wait-timeout`、`timers-nanosleep`、`timers-nsleep-lat`），与 111/512 的 wait/wake 路径疑同源；`m20-testcases-046` 保留为 KNOWN-RED 并转本件，先判是否同一唤醒缺陷。不通过把 `suite.yaml expect` 改成 HOST_TIMEOUT 来“修绿”。
**追加范围（2026-12-02，M20 收口）**：并入 `ISS-m20-110`（qemu-system 计算型用例偶发 `dadao: die mode=2 code=0x82`）与 `ISS-m20-112`（mandel-2 偶发 `K4 umon->smon: cause 0x100 is not a page-table cause`）；先判它们与 111 风暴/umon 通道是否同源，再统一修。
**追加范围（2026-12-02）**：`ISS-m20-512` 用户态 `wait4(-1)` 挂死并入本件——固定复现 `sh -c 'true & wait'`；旧/新内核**同样挂**（timeout 124，`K4 umon->smon` + `K3 pf` 风暴），先判“唤醒链失败”与“111 风暴”是同一现场还是两因。
**可并行分片**：否
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

`ISS-m20-111`（P1）：qemu-system 上用户态页故障风暴（`K3 pf` 连续 `PTWFAULT sub=MISSDGP/NWPERM`）把内核卡死。`m20-linux-008` 已定位但未修：
- guest 时间远慢于墙钟：600 s 仅 **156 条 user tick**、**0 条 `SYS ALIVE`**；
- `-d exec` 尾部是内核 `memcpy` 长拷贝；
- 尚未定位到具体自旋点。

## 目标

1. **定位自旋点**：用 `-d exec`/`-d int` **限窗**（`-D` 控制 dump 大小）抓到进入卡死前的最后 N 条内核/用户记录，确定是「页故障风暴循环」「内核 `memcpy` 无界」还是「信号投递路径重入」。
2. **修根因**：按定位结果修（内核侧），不许靠 watchdog/超时把用例「救活」。
3. **复现用例**：能按固定输入稳定触发（llvm-ts 的 `SingleSource` 某例或 `039` 的 libc-test 例，以及 `sh -c 'true & wait'`），修复后连跑 ≥5 次全绿。
4. 若根因属 PTW/页表语义（引擎侧），只登记待裁、不擅自改 spec。

## 验收

- 复现用例修前稳定红、修后 ×5 全绿（贴 console 与 `cfx_time`/tick 证据）；
- `make check-linux-k0/k2/k5/k6`、`check-suite`、`make check`、`make check-modules` rc=0；
- 注入（回退修复）⇒ 复现红；
- 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-linux-011`）；不提交 git；组件补丁走私有源树 + 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue `ISS-m20-330`–`339`。

## 追加（2026-12-02，来自 m20-testcases-046）

046 在迁移 K5 timer/futex 测试到 kselftest 时命中三条 `HOST_TIMEOUT`，与 `ISS-m20-111`/`ISS-m20-512`（用户态 wait/wake/页故障风暴）同现场，046 不改内核定时器/futex，移交本件：

- 命令（私有树，`SUITE_HOST_TIMEOUT=90`）：
  - `python3 tools/linux/suite/run_suite.py --suite kselftest --only futex-wait-timeout`
  - `python3 tools/linux/suite/run_suite.py --suite kselftest --only timers-nanosleep`
  - `python3 tools/linux/suite/run_suite.py --suite kselftest --only timers-nsleep-lat`
- 结果：三者均 `verdict=HOST_TIMEOUT status=not-finished`，`run_suite` rc=1（`suite.yaml` 基线仍为 PASS）；详见 `triage.yaml` 三行（KERNEL_BUG，issue 指向本件）。
- 现场：
  - futex：`global.waitv_abi` 在 `va=0xaaaaaffff8`/`ip=0x25ccc` 反复 `PTWFAULT MISSDGP fill-zero → NWPERM replace-zero`，无 `SUITE CASE END`。
  - nanosleep/nsleep-lat：TAP `1..12` 后无 `SUITE CASE END`，`clock_nanosleep` 永不唤醒。
- 046 侧另证：`signal-mangle-uc-sigmask` 与 `mm-pfnmap` 同一 suite 镜像 PASS；K5 S/T/P、K2、K6、S2、ra0 全绿，故不是测试架子/入口帧问题。

## 完成区

**测试结果**：3 个 kselftest 各 5/5 PASS（15/15）；`true & wait` 5/5 `wait-any-rc=0`；注入 A（`arch_cpu_idle` 直接 return）⇒ futex `HOST_TIMEOUT`，`cp`+md5 还原 ⇒ PASS；注入 B（busybox `SIGCHLD`→`SIG_DFL`）⇒ 无 `wait-any-rc`、rc=137，还原 ⇒ PASS。`check-linux-k0/k2/k5/k6`、`check-linux-switch-last`（S2 4/4）、`check-linux-memras`、`check-config-pins` 全 rc=0；full suite 10/10 PASS、24/24 checks。
**修改文件**：`components/linux/patches/arch/dadao/kernel/time.c.patch`；`components/busybox/patches/shell/ash.c.patch`；`components/busybox/{config.min,README.md,changelog.md}`；`tests/unit/linux/suite/{suite.yaml,triage.yaml}`；`tools/linux/build_busybox.py`；本任务书。证据脚本在运行期证据目录（`run.sh` + `wait_image.py` + `apply_cfg.py`）。
**验收结果**：`run.sh` 真实输出 `FAILS=0`、46 项 PASS、rc=0；主工作树执行 `run.sh` ⇒ `refusing to run in the main worktree`、rc=2。
**复核**：第 1 轮 Needs Revision（仅证据口径）→ 第 2 轮 Accepted（2026-12-03；F1 16/0/absent 三条一致、check-suite 24/24）
**新发现/坑**：① 111 不是页故障风暴：根因是 ADR-0066 D5 下 supv 不收异步，timer 在无用户任务时永远 pending；`arch_cpu_idle()` 同步轮询该源后 jiffies/timer wheel 恢复，三例 HOST_TIMEOUT 转 PASS。② 512 的阻塞 `wait4` 正常；挂死来自 busybox `wait` 内建（WNOHANG+sigsuspend）配合 m18 遗留 `SIGCHLD=SIG_DFL`，恢复 handler 即绿。③ 110/112 与本件非同源：分别属 supv entry/mode-switch 与 cause 0x100 裁决，现模型已无 “not a page-table cause” 文案；K2/K5/K6/full suite/20+ boots 未见 0x82/0x100，但 llvm-ts 计算语料本机无现成快照，未复现。④ 私有跑的 writer 锁是组件级；用 `DADAO_WRITER_STATE_DIR` 私有注册表避免与并行 015 冲突。⑤ `build_busybox.py` 原无私有树 override，已加 `DADAO_BUSYBOX_SOURCE/BUILD` 与非仓库路径显示。
**证据/计数（F1）**：复核时默认共享根 `cd <工作树> && python3 tools/infra/check_patch_tree.py` = **12 = 基线 8（gem5/embench/chipyard）+ 本件 4**（`linux: arch/dadao/kernel/time.c`、`busybox: shell/ash.c` 各 ⑨/⑥）；本件收尾重跑时并行会话又推进了 qemu，默认变 **16 = 外来 12 + 本件 4**。私有根 `DADAO_SOURCE_ROOT=<私有根>`（本件 linux/busybox 私有 + llvm-project/ltp 共享；确切值见运行期证据 C 段）= **0 problem + 8 absent、rc=0**。逐行 diff 见运行期证据 `check-patch-tree-counts.txt`（F、G 两段分别证明「8+4=12」与「+qemu 4=16」）。合并后 `replay_source.sh linux` + `replay_source.sh busybox` 即去掉本件 4，余下为 master 现场（复核时 8，现 12；也可能为 0）。
**遗留问题**：`make -k check` 只有三项基线红且与本件无关——`check-patch-tree` 默认复核 12（=基线 8 + 本件 4）、收尾 16（=外来 12 + 本件 4，qemu 被并行会话推进；见上）、`check-milestones-fresh` 3 项（m19-gem5-006/m19-fpga-003/005）、`check-temp-dirs` 5 个他任旧 `/tmp/opencode/*`；其余 L1 目标全绿。**check-modules（L2）未跑（L2 装共享安装根，本件未动安装面），由主会话合并后跑**。`ISS-m20-110/112` 保持 open，待 llvm-ts night 复核（见待裁定）。reviewer 第 2 轮自纠（非阻断，记录）：① 环境口径——先裸跑（未带私有 env、落到共享树、`arch_cpu_idle`=0 无修复）得三例 HOST_TIMEOUT、21/24、rc=1，后带私有 env 重跑得 10/10 PASS、24/24、rc=0（独立复现本件原始缺陷，非回归，有据重跑 1/2）；② 完成区运行期路径已改 `<私有根>` 占位（确切值留运行期证据 C 段）。
**遗留/观察（F4）**：`arch_cpu_idle()` 在 IRQ 关态直接轮询硬件 pending（不依赖中断）；`set_irq_regs(task_pt_regs(current))` 对 idle 任务并非真实被中断帧（tick 只读 `user_mode`/记账）。单 hart + tick 常开下 5+ 门控稳定；若引入 idle 停 tick 或多 hart，需重新评估该自旋与帧来源。

## 待裁定

- `ISS-m20-110`（`die mode=2 code=0x82`）/`ISS-m20-112`（`cause 0x100`）：本件已判定与 111/512 非同源，当前模型下 20+ boots 未复现；但 llvm-ts 计算语料本机无 baseline/snapshot，无法按原复现条件跑 night。请裁定：直接按「已被 m14-spec-009 `inner_cfx_code` + ADR-0066 入口模型覆盖」关闭，还是另排 llvm-ts night 复核后再关。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 idle 轮询首次传 `set_irq_regs(NULL)`，`tick_periodic()` 解引用 0 | ✅已修 | 改传 `task_pt_regs(current)` | 注入前 `die mode=2 code=0xef ip=0x…1f9a20 va=0`；修复后 3 例 PASS |
| F2 busybox patch hunk 行数/尾随上下文手写错误，⑧/⑨ 红 | ✅已修 | 按 `git diff` 重写 hunk 头与 6 行上下文 | `check-patch-tree` 私有根：本件 linux/busybox 0 problem |
| F3 `build_busybox.py` 无私有树 override，任务会写共享 build | ✅已修 | 加 `DADAO_BUSYBOX_SOURCE/BUILD` 与非仓库路径显示 | 私有构建 rc=0，sha256 756324… |
| F4 私有 build/busybox 曾是指向共享的软链 | ✅已修 | 删软链、建真实私有目录 | 共享产物回到 5fb2…；私有 756324… |
| F5 triage 三条已 PASS 的过期行 | ✅已修 | 删三行，保留 expect=PASS/stall | full suite S3c/S3f PASS、24/24 |

### 第 1 轮 architect 提交

- 档位：正常提交（engineer 报 `待验收`，reviewer 尚未入场 → 按「待验收」仍属 WIP 前态；本件约定以完整 message 提交，不冠 `WIP:`，待第 1 轮 reviewer 收口）。
- commit：本次提交 `m20-linux-011: idle 轮询 pending timer + ash SIGCHLD 恢复（wait/kselftest 收口）`（分支 `m20-linux-011`，未 push）。
- 文件集对账：显式 staging 9 文件 == 完成区「修改文件」声明 == 任务范围，无漏提/多提/越界；`git status` 无 untracked 残留。
- 私有树：`source/linux` `source/busybox` 均 base+1（各 1 个 `dadao: … patch series` 提交）、`git status --porcelain` 干净；patch 计数 linux 107 / busybox 3（两补丁均为原地修改，未新增 patch 文件）。

### 第 1 轮 reviewer 验收（2026-12-03）

**重跑（我独立执行；下列输出/退出码均取自我自己的终端）**
- 仓库根执行运行期证据目录内的 `run.sh` 整链：`== summary: FAILS=0 ==`、`RUNSH_EXIT=0`、46 项 `[PASS]`/0 `[FAIL]`，断言行与完成区所附输出逐行 diff 相同；同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2。
- 三例 kselftest 各 5/5 `verdicts: PASS=1`（futex-wait-timeout / timers-nanosleep / timers-nsleep-lat，15/15）；`sh -c 'true & wait'` 5/5 `wait-any-rc=0`。
- 注入 A（`arch_cpu_idle` 直接 return）⇒ `verdicts: HOST_TIMEOUT=1 status=not-finished`，`cp`+md5 还原重建 ⇒ `PASS=1`；注入 B（`setsignal(SIGCHLD)`→`SIG_DFL`）⇒ 控制台 0 条 `wait-any-rc=`、boot rc=137，还原 ⇒ `wait-any-rc=0`（两路均我方现场跑通）。
- 回归我方 rc 全 0：`check-linux-k0` 146/146、`k2` 88/88、`k5` 149/149、`k6` 107/107、`check-linux-switch-last` 4/4、`check-linux-memras` 136/136、`check-config-pins` 84 项 0 失败、`check-suite` 10/10 PASS + 24/24 checks + 0 ledger 行。
- 验收项 `make -k check` 我方实测 **rc=2**（三个红目标与完成区同名，内容见 F1）。

**范围/文件**：`git show --stat HEAD` = 9 文件 == 完成区声明；无 `spec/`、`.tao/contracts/`、引擎、RTL；验收开始时 `git status --porcelain -uall` 空、9 文件 md5 对快照全 `OK`（本记录写入后仅本任务书一文件变更，其余 8 文件 md5 不变，已复核）。`suite.yaml` 三例 `expect: PASS` 未动（仅注释）；`triage.yaml` `rows: []` 与全 PASS 实测一致（S3c 要求 PASS 例不留行）；`config.min` 仅改注释、无符号变化；`ash.c.patch` 只恢复 `setsignal(SIGCHLD);` + 注释（hunk 6→13 自洽、私有树应用干净，上游 `wait` 自带「SIG_DFL handler does not wake sigsuspend()」互证）；`build_busybox.py` 只加 `DADAO_BUSYBOX_SOURCE/BUILD` 重定向 + `_display`，override 下不写共享源树。

**`arch_cpu_idle()` 定性**：只读 `dadao_timer_pending() & DADAO_SRC_EVENT_BIT0`，ack 后走与异步路径同一 `dadao_timer_interrupt()`（`irq_enter_rcu`/`set_irq_regs(task_pt_regs(current))`/`irq_exit_rcu` 对称），不写 `cg15 rc2`/源 mask（ADR-0066 D5「smon cg15 rc2 保持全 1」）；ack 先于 handler、handler 经 `set_next_event` 重排 ⇒ jiffies 每次到期只 +1。调用点已核 `do_idle → cpuidle_idle_call → default_idle_call`（`CONFIG_CPU_IDLE` 未开、`!CONFIG_NO_HZ`、`HZ_PERIODIC`），忙等与原 `cpu_idle_poll` 等价，`need_resched` 由本路径 `scheduler_tick` 置位后返回。

**约束**：独立 worktree 分支=任务号 ✓；组件补丁走私有源树（base+1、`status` 空）✓；还原 `cp`+md5 ✓；完成区 ≤30 行且无运行期路径 ✓；engineer 未提交（提交为 architect）✓；无 `pkill`/`checkout`/`restore`/`stash` ✓。

**阻断 finding**
- **F1（门控/计数不一致）**：`make -k check` 我方 rc=2、`check-patch-tree: 12 problem(s)`，对完成区记录做逐行 diff = **+4 行，全部点名本件补丁目标**（`linux: arch/dadao/kernel/time.c ⑨/⑥`、`busybox: shell/ash.c ⑨/⑥`）：本分支改补丁、共享源树仍是 master 状态（共享 linux/busybox 的 HEAD 与 worktree 至今无本件改动；补丁文件自 09:04/09:24 起为新版）。完成区「与本件无关 / 8 problem」两次独立重跑均不成立。
- **F1 附（证据不可复现）**：证据目录内 `check-patch-tree-private.log` 记 8 problem 且 0 行 `source worktree absent`；我按 `DADAO_SOURCE_ROOT=<本件私有根>` 实跑为 **0 problem + 8 行 absent**，按默认共享根实跑为 **12 problem** —— 两者都不是该文件的内容。另：该 L1 日志的 `check-temp-dirs` 项集把运行时间钉在 ~10:20（`m14-linux-017` mtime 08:09 记 2.2 h；`m20-testcases-046` 其记 2.6 h、我方 11:20 记 3.6 h），而 8-problem 只在补丁文件仍是旧版时才可能产生 ⇒ 两处矛盾。
- **F1 改法**：给出可复现的完整命令（含 env/工作树）重生成证据，或按实测改写完成区为「12 problem = 基线 8 + 本件 4（合并后 `replay_source.sh` 重放即回 8，按 015 同口径披露）」，并按基线红判据附与基线的逐行 diff；`check-milestones-fresh`（其 3 项/我 5 项）与 `check-temp-dirs`（各 5 项但集合不同）的项集随并发活动变化，需另附「与本件无关」的论证。

**非阻断 findings**
- F2 验收清单含 `make check-modules`（L2）：未跑也未披露（未见本轮 L2 报告）；按 013/014/015 已接受口径补写「未跑（L2 装共享安装根，本件未动安装面），由主会话合并后跑」。
- F3 `triage.yaml` 解除注释未点名 `ISS-m20-111/512`（`suite.yaml` 注释与 time.c.patch 有），建议补一句。
- F4 观察：轮询在 IRQ 关态忙等、且 idle 的 `task_pt_regs` 非真实帧（`user_mode()` 可能把 idle 的 tick 记成 user 时间）；本模型 supv 无异步源、无门控计数依赖，非本轮问题。

**建议（`ISS-m20-110/112` 裁定，交主会话）**：112 **建议关**——`is not a page-table cause` 在内核补丁集与 qemu 中 grep 均无命中，症状串已不可打印，根因属旧 smon 模型、随 ADR-0066/`m20-linux-012` 重写消除（`resolved_by: m20-linux-012`）。110 **建议带复开条件关**——ADR-0066 Context 已点名「`inner_cfx_code` 不保存 ⇒ escape 目标错（110）」并由 012 按 D1–D6 修复，本轮 K0/K2/K5/K6、full suite、20+ boots 无 `0x82`；唯一缺口是 llvm-ts 计算语料本机无快照、无法按原条件复跑，复开条件写「llvm-ts night 再命中 `die mode=2 code=0x82`」。若主会话坚持原条件复现才关，则保留 open 并把唯一待办写进 issue，勿挂无行动项的 P1。

**判决：Needs Revision**（仅 F1 挡门；代码与测试本身我方全量重跑通过，F2–F4 为文档级）

### 第 2 轮 engineer 自审（复核 F1–F4）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 check-patch-tree 计数/时间戳不可复现 | ✅已修 | 完成区改写为「复核 12=基线8+本件4；收尾 16=外来12+本件4；私有根 0 problem+8 absent」；证据保留 `check-patch-tree-{shared,private-only}.log` 与 `check-patch-tree-counts.txt`（含逐行 diff） | 三份日志均现场重跑；私有根 rc=0 |
| F2 check-modules（L2）未披露 | ✅已修 | 完成区「遗留问题」写明按 013/014/015 口径留主会话合并后跑 | 文本可见 |
| F3 triage 注释未点名 issue | ✅已修 | `tests/unit/linux/suite/triage.yaml` 解除注释段加 `ISS-m20-111 / ISS-m20-512` | full suite S1–S6 仍全绿 |
| F4 IRQ 关态忙等 / idle 帧非真实帧 | ✅已修（记录，不改实现） | 完成区新增「遗留/观察（F4）」 | 见任务书 |

### 第 2 轮 reviewer 验收（2026-12-03）

**F1 三条现场（我独立执行，与运行期证据 `check-patch-tree-counts.txt` F/G 段对账）**
- 默认共享根 `python3 tools/infra/check_patch_tree.py` ⇒ rc=1、`16 problem(s)`，按组件 `gem5`4 + `embench-iot`2 + `chipyard`2 + `qemu`4（外来 12）+ `linux`2 + `busybox`2（本件 4：`time.c`/`ash.c` 各 ⑨/⑥）；本件 4 行与 counts F 段 `+4` 逐字相同 ⇒ 与完成区「16 = 外来 12 + 本件 4」一致。
- `DADAO_SOURCE_ROOT=<本件 srcroot-8>` ⇒ rc=0、`0 problem`、`8 absent`、`12 patch set(s), 475 patches OK`；8 行 absent 恰为 qemu/gem5/embench-iot/picolibc/chipyard/chipyard:testchipip/musl/libc-test（srcroot-8 内 linux/busybox/llvm-project/ltp 不 absent）⇒ 与完成区及 counts C 段一致。
- counts G 段 `12 → 16` 只加 qemu 4 行，与我实测 16 的构成吻合；我的两份输出与证据目录内 `check-patch-tree-{shared,private-only}.log` **diff 无差异**。

**F2/F3/F4**：F2 遗留问题已写「check-modules（L2）未跑（L2 装共享安装根，本件未动安装面），由主会话合并后跑」✓；F3 `triage.yaml` 注释已点名 `ISS-m20-111 / ISS-m20-512` ✓；F4「遗留/观察（F4）」段已落 ✓。

**不回归**：`git show --stat 27cdd45b1` = 仅任务书 + `triage.yaml` 2 文件，实现未动；我第 1 轮 `run.sh` 重跑日志仍在（46 `[PASS]`、`FAILS=0`、`RUNSH_EXIT=0`）；本轮我全量 `run_suite.py --suite kselftest`（带 `run.sh` 同款私有树 env）= `verdicts: PASS=10`、`0 ledger row(s)`、`suite checks: 24/24`、rc=0。附：我先裸跑一次（未带私有 env ⇒ 落到共享树、源树 `arch_cpu_idle`=0 无修复）得三例 `HOST_TIMEOUT`、21/24、rc=1——根因是我的环境口径，同时独立复现了本件原始缺陷（非回归；有据重跑 1/2）。

**findings（文档级，不阻断，交 architect 收尾改）**：完成区新增具体运行期路径 `/tmp/opencode/<任务ID>/srcroot-8`，与本件约束「完成区 …无运行期路径」冲突（`check-knowledge-refs` 只扫 `.work/**`、rc=0，无门控红）；建议改 `<私有根>` 占位、确切值留在运行期证据 `check-patch-tree-counts.txt` C 段。

**判决：Accepted**（F1 三条现场一致、F2–F4 已落实、抽核无回归；实现部分第 1 轮已全验）
