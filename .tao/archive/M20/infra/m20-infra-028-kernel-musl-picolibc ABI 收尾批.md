# m20-infra-028: kernel/musl/picolibc ABI 收尾批（D01/D02/D06）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-spec-013`（0.9.5 已合入）；musl 与 `m20-infra-024` 串行（等其合入后再派）
**可并行分片**：否（跨 kernel/musl/picolibc 三组件，共享 sysroot 与源树）
**预估**：1–1.5 天（参照 `m20-infra-024` 同类跨组件 ABI 对齐的派单→合入实测）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

0.9.5（`m20-spec-013` 已合入）后，kernel / musl / picolibc 三组件尚有三处 ABI 收尾：

- **D01 `MINSIGSTKSZ` kernel UAPI 2048 → 2376**：`include/uapi/asm-generic/signal.h` 的 `MINSIGSTKSZ=2048` 需改 2376（musl 已是 2376；qemu/gem5 侧由 `m20-infra-027` D19 处理）。含 `sigaltstack` 越界写回归：小栈被 rt_sigframe 越界写（musl 侧判据为 2375 拒 / 2376 收）。
- **D02 `ucontext_t` 对齐**：kernel `struct ucontext` = 2248 B（`uc_mcontext` = `struct sigcontext` = `user_regs_struct` 2048 + `__unused[4]` 32 = 2080 B）vs musl 2216 B（`uc_mcontext` = `mcontext_t` = 2048 B，缺 32 B 保留）。按 kernel 对齐，musl 补 32 B pad；`getcontext/setcontext` 与信号返回（`rt_sigreturn`）验证。
- **D06 picolibc `struct rusage` 32 B → 144 B**：kernel `struct rusage`（64 位）= 144 B（2×`timeval` + 14×`long`）；picolibc `libc/include/sys/resource.h` 目前只有 `ru_utime/ru_stime`（32 B）。扩到 144 B 并核 `getrusage` 不越界写。

## 范围（逐条）

### D01 MINSIGSTKSZ（kernel UAPI）

- kernel UAPI `MINSIGSTKSZ` 2048→2376（在 `arch/dadao/include/uapi/asm/signal.h` 覆写，或改 asm-generic 值并记录差异面）。
- `sigaltstack` 越界写回归：2375 拒 / 2376 收；小栈上投递 rt_sigframe 不越界写（对齐 musl 侧已有判据）。

### D02 ucontext_t（musl 补 pad）

- musl `arch/dadao/bits/signal.h` 的 `ucontext_t`（`uc_mcontext` 用 `mcontext_t` 2048 B）对齐 kernel 2248 B：补 32 B（即 `uc_mcontext` 用 `struct sigcontext` = `mcontext_t` + `__unused[4]`），使 `sizeof(ucontext_t)`=2248、`uc_mcontext` 偏移/大小与 kernel 一致。
- `getcontext/setcontext` 与信号返回（`rt_sigreturn` 恢复现场）验证。

### D06 picolibc rusage

- picolibc `struct rusage` 32 B → 144 B（对齐 kernel 64 位布局：`ru_utime/ru_stime` timeval + `ru_maxrss`…`ru_nivcsw` 14 个 `long`）。
- 核 `getrusage` 不越界（kernel 写 144 B，picolibc 结构 ≥144 B）。

## 验收

1. 每项（D01/D02/D06）有**可达 FAIL 注入**：注入「2048/2216/32B 旧值」⇒ 对应 qemu-system 用例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
2. qemu-system 用例：D01 `sigaltstack` 边界（2375/2376）、D02 `getcontext/setcontext` + 信号返回、D06 `getrusage` 不越界。
3. 三组件结构大小/偏移现场数字：`sizeof`/`offsetof`（kernel ucontext_t 2248 / musl 2248 / picolibc rusage 144），逐条对照真源。
4. 不改 `spec/`/契约（0.9.5 已由 `m20-spec-013` 定）。

## 约束

- 独立 worktree（分支 `m20-infra-028`）；私有源树 `tools/infra/private_source.sh <c> <task-id>` + 私有 build；不写共享源树/安装根、不提交 git。
- 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、无运行期具体路径。
- 号段 `ISS-m20-695`–`697`（D01/D02/D06 各登记 1 条；与 `m20-infra-027` 共用 `ISS-m20-690`–`699` 段）。

## 完成区

**测试结果**：运行期证据 `run.sh` **58/58 PASS**（日志 `m20-infra-028-*.log`）。
**修改文件**：`components/linux/{changelog.md,patches/arch/dadao/include/uapi/asm/signal.h.patch,patches/arch/dadao/kernel/signal.c.patch}`；`components/musl/{changelog.md,series,patches/arch/dadao/bits/signal.h.patch,patches/src/thread/pthread_cancel.c.patch(新)}`；`components/picolibc/{changelog.md,series,patches/libc/include/sys/resource.h.patch(新)}`；`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`；本任务书。
**验收结果**：三组件现场数字（kernel headers_install / musl guest / picolibc target 各自测）：kernel `minsigstksz=2376 sigstksz=8192`、`ucontext sizeof=2248 mcontext@=168 mcontext=2080 sigcontext=2080`、`rusage sizeof=144 maxrss@32 nivcsw@136`；musl guest `ucontext sizeof=2248 mcontext=2080 mcontext_t=2048`；picolibc target `sizeof=144 align=8`、`utime@0 stime@16 maxrss@32 … nivcsw@136`、`long=8`。用例：D01 裸 syscall 2375/2376、libc 2375/2376、2376 B 栈投帧 guard=0；D02 handler 拷出上下文交 `rt_sigreturn`（页面末尾放置）恢复 + 原地改写 saved ip 后恢复；D06 裸 `getrusage` 写满 144 B guard=0。三路注入均红、`cp`+md5 还原回绿：D01 kernel 2048（用例 rc=1、UAPI 报告 2048）、D02 musl 2216（`ucontext_t must be 2248 B`，rc=2）、D06 picolibc 32 B（`rusage size`，rc=1）。门控：`check-config-pins` 84/0；`check-patch-tree` 私有根本任务三组件 0 problem（问题集 ⊆ 基线）；`check-index-blobs` 本任务文件 0 mismatch；`check-component-changelog`/`check-no-residue`/`check_issues` rc=0。共享安装根未写：`qemu-system-dadao` `8b507eba…`、安装根 `libc.a` `89241228…`、共享源树 `libc.a` `17831527…`，`.dadao` 本任务未写。
**新发现/坑**：① kernel uapi `_NSIG=64` ⇒ `sigset_t` 8 B，`ucontext.uc_sigmask(8)+__unused[120]` 才凑满 128，与 musl 的 128 B sigset 同槽；② musl **没有** DADAO `getcontext/setcontext` 实现（`<ucontext.h>` 仅声明），D02 用「信号帧捕获 → `rt_sigreturn` 恢复」等价验证（含页面末尾 32 B pad 判据）；③ 基线红（master 同红，非本任务）：`check-index-blobs`/`check-patch-tree` 的 `tests/tset/embench/.../boardsupport.c.patch` 头哈希与内容不符（源树未 replay），已登记 `ISS-m20-698`，`run.sh` 按「本任务文件 0 mismatch + 问题集纯 ⊆ 基线」判定（不要求基线红必须存在，基线修好后不假红）；④ `make_patch` 会刷新无关补丁的 index 行（本次 8 份），已用 `git cat-file blob HEAD:…` 还原；⑤ qemu-user 的 libc-test `regression/sigaltstack|sigreturn` 因他人 `build-qemu` 写权占用被 writer-guard 拒（rc=75），未重试，qemu-system 用例已覆盖。
**遗留问题**：无阻塞。合并后需 `replay_source.sh` 三组件使共享根两门控转绿；`ISS-m20-698`（embench 基线红）待对应任务修。F5 还原方式：本次用了 `git cat-file` 还原 8 份无关 index 行（无损），后续一律 `cp`+md5。
**复核**：第 1 轮 Accepted（2026-12-04；58/58、独立注入 D01/D06 红/还原绿、2248/144 现场数字）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：三组件补丁 + 证据脚本/用例 + 注入与还原路径。
- kernel：`MINSIGSTKSZ`/`SIGSTKSZ` 在 `<asm-generic/signal.h>` 之前定义（generic 的 `#if` 只在两者皆缺时生效，实测 UAPI 输出 2376/8192）；`signal.c` 断言用 `sizeof(struct rt_sigframe)` 钉住，避免硬编码漂移。
- musl：`struct sigcontext` 提到 `_GNU_SOURCE` 之外（ucontext_t 属 POSIX 接口），`uc_mcontext` 用该类型；`mcontext_t` 仍是 2048 寄存器文件；`pthread_cancel.c` 两处取 PC 改 `.regs.MC_PC`，musl 全量构建通过。
- picolibc：只改 `sys/resource.h`，字段顺序/宽度对 kernel `linux/resource.h` 逐项一致；144 B 目标侧断言。
- 证据：每项数字来自目标/生成头现场输出；三路注入各自独立 tag/日志，`cp`+md5 还原；无 `tee`、无 git 还原。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 D02 把 ucontext 直接当 rb1 帧（漏 128 B siginfo 前缀）⇒ guard 用例 SIGSEGV | ✅已修 | 用例改 `struct sigframe{info[128];uc}`，断言 2376/128 | 页面 guard 用例绿、注入 2216 时内核读越界（红） |
| F2 run.sh `$PWD/$EVID`（EVID 已绝对）路径重复 ⇒ 首轮 16 FAIL（含假红） | ✅已修 | 改用 `$EVID/...` | 复跑 58/58 PASS |
| F3 patch-tree「三组件 0 problem」误报（tool stderr 无换行被 grep 拼行） | ✅已修 | 按 `^<comp>: assertion` + sed 拆行 | 私有根 n_ours=0 |
| F4 picolibc `ru_nsignals` 断言写 128（实为 120） | ✅已修 | 断言改 120 | 目标输出 nsignals=120 |
| F5 `make_patch` 刷新 8 份无关补丁 index 行 | ✅已修 | `git cat-file blob HEAD:…` 还原 8 文件 | `git status` 仅本任务 10 改 + 2 新 |
| F6 `pthread_cancel.c` `#ifdef CANCEL_GOT` 分支仍用 `uc_mcontext.MC_GOT` | ❌不修 | 无 | DADAO 全树不定义 `CANCEL_GOT`（唯一引用即该分支），属死代码；启用时需同步 `.regs.` |
| F7 D01 注入 2048 会先撞 kernel 静态断言（编译期红，非用例红） | ✅按设计 | 注入同时移除 `signal.c` 断言（模拟 D01 前状态） | 注入段用例 rc=1（非 2）、报告 2048 |
| F8 共享根是否被写 | ✅核验 | 快照 md5/mtime | `.dadao` 无 11:40 后写入 |

**判决**：finding 全部已修（F6 以证据不修），状态标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内 `run.sh`，共 4 次，退出码均取自命令自身）：
- 基线 A：`PASS (58 checks)`、`RC=0`（11:59:49→12:01:46）；与完成区留存输出 `diff`，58 条 check 行**完全一致**（无改写/美化/估算）。
- 注入① D01（reviewer 独立做）：私有 kernel `MINSIGSTKSZ 2376→2048` 并去 `_Static_assert`（md5 `5a907fa…→b838d31…`、`0fb9753…→74ca03b…`，与 engineer 注入逐字节同）⇒ `FAIL (11/58)`、`RC=1`；真红：`FAIL kernel sigaltstack(2375) must fail ENOMEM`、`kernel: 2375 errno=0`、UAPI `minsigstksz=2048`。
- 注入② D06：私有 picolibc `struct rusage` 回 32 B（`c22f4c8…→074c4b7…`，与 engineer 同）⇒ `FAIL (7/58)`、`RC=1`；目标侧 `sizeof(struct rusage)==144` 报 `32 == 144`、`no member named 'ru_maxrss'`。
- 两路均 `cp` 还原、md5 逐一相等、三私有树 `status=0`；复跑 ⇒ `PASS (58 checks)`、`RC=0`（12:19:54→12:21:54）。
- 基线红：`check_index_blobs`/`check_patch_tree` 在 master 主工作树均 rc=1，问题集仅 embench（`5c1ab4e≠6feb3b6`；⑥/⑨ 两条），与本件无关；本任务三组件 mismatch=0、私有根三组件 problem=0、`comm` extra=0 ⇒ `ISS-m20-698` 属实。
- 守卫：同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、`rc=2`。

**可达 FAIL（非恒真）**：本任务 new-file 补丁 index 行改 1 位 ⇒ `check-index-blobs` 报 `components/musl/…`、`n_ours=1`；D01/D06 预注入 ⇒ `private tree clean` FAIL、`n_ours=3/2`、`n_extra=1`。`check-config-pins` **84/0**、`check-component-changelog`/`check-no-residue`/`check_issues` rc=0（均本人自跑，计数现场取自工具输出）。

**现场数字/真源**：kernel uapi `MINSIGSTKSZ 2376`+`SIGSTKSZ 8192`，`arch/dadao/kernel/signal.c` `_Static_assert(MINSIGSTKSZ >= sizeof(struct rt_sigframe))`（编译期生效：不去掉断言则无法带 2048 构建）；kernel `struct ucontext`=8+8+24+8+120+2080=**2248**、`uc_mcontext`@**168**（与 musl 128 B sigset 同槽）；musl guest `2248/168/2080/2048`；picolibc `144`、`maxrss@32…nivcsw@136`（2×16+14×8），与 `include/uapi/linux/resource.h` 字段逐项同序。
- D01 用例：裸 syscall 2375 拒/2376 收、libc 同、2376 B 栈投帧 `guard_bad=0`；D02：页面末尾 rt_sigreturn 恢复 + 原地改写 saved ip 恢复；D06：裸 `getrusage` 144 B `guard_bad=0`。`MC_PC=rb[0]`（arch/dadao/pthread_arch.h）⇒ `.regs.MC_PC` 正确；`CANCEL_GOT` 仅 sh 定义，DADAO 侧死分支（F6 不修成立）。

**约束核验**：分支与 master 同 commit、0 新提交（未提交 git）；`git status` 13 项与完成区「修改文件」逐一对账。共享安装根 `libc.a` mtime 11:24:30 早于本任务两次跑，`qemu-system-dadao 8b507eba…`、`89241228…`、`17831527…` 跑前后一致；四共享源 HEAD 不变、dirty=0；reviewer 4 个跑窗内 `.dadao` 无本任务写入（12:17:56 bootrom、12:18:19 gate.lock 属 m20-integ-015）。
- issue：695/696/697 `closed`、698 `open` 且哈希与 master 实测一致；lock `1/155/156`、`check_issues` rc=0；号段 695–698 与 `m20-infra-027`（690–694）不撞。
- qemu-user 两条 rc=75：写者登记表存在 `build-qemu`（11:24 起、duration 4 h）⇒ 环境占用属实；拒绝输出未落盘，未重试可接受（任务要求即 qemu-system，已绿）。

**findings（不阻断）**：① 完成区「`.dadao` 无 11:40 后写入」字面不准（同期他会有 harness/gate.lock/bootrom 写入），应收窄为「本任务未写」；② F5 用 `git cat-file blob HEAD:…` 还原 8 份无关补丁 index 行，属 AGENTS.md 禁用的还原形式（本例 worktree 由本任务独占、还原后 13 项对账无损，建议改 cp 备份+md5）；③ musl 全树无 `getcontext/setcontext` 实现（POSIX.1-2008 已删该接口，spec/契约 0 提及）⇒ 以「信号帧捕获→`rt_sigreturn`」验 D02 **判据充分**（直接对内核读写面），能力面缺口仅记于完成区，是否立任务由 architect 定；④ 证据脚本把 embench 基线红写成「必须存在」，基线修好后会假红，建议改纯 ⊆ 判据。

**判决：Accepted** —— 验收命令在本人重跑下全绿（2 次 58/58）、两路独立注入均红且 `cp`+md5 还原回绿、门控与基线红逐条实测、约束无违反。

## 现状说明（后续变更）

本册完成区「musl guest `... mcontext_t=2048`」为 D02 当时的历史快照。后续 musl 头类型修复后：2048 B 寄存器文件名为 `__dadao_user_regs`，`mcontext_t` 别名 `struct sigcontext`（2080 B），`ucontext_t` 2248 B（`uc_mcontext@168`、`regs@0`），取 PC 走 `uc_mcontext.regs.MC_PC`（`rb[0]` @512）。后继复跑以现行 musl 头与 `tools/infra/musl_sigframe_probe*` 为准。
