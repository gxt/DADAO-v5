# m21-gem5-025: gem5 README 信号帧口径对齐与 CANCEL_GOT 死分支记录

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-testcases-021`（合入后）；`m21-gem5-024` 等同组件 gem5 任务按主会话串行排序
**可并行分片**：否（`sim/gem5` 文档/组件）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m21-testcases-021` reviewer 发现：
1. `sim/gem5/README.md` 仍描述旧 1200 B 信号帧/`__gregs[129]`/`uc_mcontext.MC_PC`；`m21-gem5-021` 合入后 SE 信号帧实际为 **2376 B**（`ucontext` 2248、`mcontext_t` 2080、`uc_mcontext@168`，`rd/rb/ra/rf@0/512/1024/1536`，`MC_PC=rb[0]`），musl 头已由 `m21-testcases-019` 修正（`__dadao_user_regs` 2048）。
2. `pthread_cancel.c` 的 `#ifdef CANCEL_GOT` 分支（`uc_mcontext.MC_GOT`）仅 `arch/sh` 定义，DADAO 未定义、未编译到；属既有死分支，记录口径（不擅自改 musl 源）。

## 目标

1. 更新 `sim/gem5/README.md` 信号帧/`mcontext_t`/字段说明到现行 musl 布局（2080/2248/168/2048/`regs.MC_PC` 等），去除旧 1200 B 与旧字段引用；与 `m21-testcases-019/021`、`toolchain/musl` 头/内核 uapi 真源一致。
2. 在合适文档/任务书登记 `CANCEL_GOT` 死分支事实与处置（不修改 musl 源；若未来启用需 `regs.MC_GOT` 与扩槽）；仅记录不扩 scope。
3. 若仓库其它 gem5 文档/注释仍有旧帧尺寸，只最小同步受影响处并列出（不改历史归档正文）。

## 验收

1. `sim/gem5/README.md` 与 musl 头/内核 uapi/019/021 口径一致（列出改前后对照/出处）；活文件旧 1200B/旧字段 grep 0（历史/归档豁免）。
2. 可达 FAIL：`run.sh` 检查 README 口径（注入改回旧 1200B/旧字段 ⇒ FAIL；`cp`+md5 还原绿）。
3. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs` 等 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
4. 证据固定运行期证据目录 `run.sh` + 日志/`*_EXIT`；主树执行拒绝 rc=2。

## 约束

- 只改 `sim/gem5/README.md`（及必要最小文档/任务书）；不改 musl/`sdd/`/gem5 代码语义；不提交/不 push。

## 待裁定

- 无。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 `checks=15 fails=0 rc=0`（改前几何 oracle/活引用/记录 4 项 + 门控 8 项 + 主树拒绝 rc=2 2 项）；`--inject` 段 `checks=25 fails=0 rc=0`（i1 旧 1200B/`__gregs` 段、i2 旧 `uc_mcontext.MC_PC` 字段、i3 去 `CANCEL_GOT` 记录各自断言红，`cp`+md5 还原回绿）。
**修改文件**：`sim/gem5/README.md`；本任务书（证据脚本/日志仅在运行期证据目录与运行期日志目录）。
**验收结果**：改前 README 信号帧为 `128 B siginfo_t + 1200 B ucontext_t`、`uc_mcontext@168 = {pc,rd[0..63],rb[0..63]}`、`uc_mcontext.MC_PC`、`RAS 不在信号帧内`；改后对齐 musl `arch/dadao/bits/signal.h`（`__dadao_user_regs` 2048、`struct sigcontext`=mcontext_t 2080、`ucontext` 2248、`MINSIGSTKSZ=2376`、`uc_mcontext@168`）、`pthread_arch.h`（`MC_PC=rb[0]`）、内核 uapi `asm/{sigcontext,ucontext,ptrace,signal}.h` + `kernel/signal.c` 静态断言（168/2248/2080/2048/2376、`rd/rb/ra/rf@0/512/1024/1536`）、gem5 `se_workload.cc` 常量（帧 2376、`uc_mcontext@168`、四组偏移、`ra[0]` 掩 `0x003F_FFFF_FFFF_FFFF`）；`sigreturn` 按投递记录帧栈（回退 `rb1`）恢复 PC（`rb[0]`）/rd/rb/ra/rf/掩码/备用栈；尾注改为信号帧镜像四组含 `ra/ra0`、`rasBase` 依赖 handler push/pop 平衡；`CANCEL_GOT` 死分支（仅 `arch/sh` 定义，DADAO 未定义未编译，`mcontext_t` 无 `MC_GOT`）已写入 README 信号段。活文件旧 1200B/`__gregs`/`uc_mcontext.MC_PC` 扫描 0 命中（2594 文件）。门控 `check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-comment-refs`/`check-component-changelog`/`check-run-artifacts`/`check-archive` 全 rc=0；`sdd/` 0 改；未提交/未 push；变更集恰 2 文件。
**新发现/坑**：① `sim/gem5/changelog.md` 旧 M11 条目与 `.tao/archive/**` 仍含旧 1200 B/`__gregs` 描述，属 append-only 历史快照，仅登记不改正文；② 旧 `RAS 不在信号帧内` 与新四组 `ra/rf` 帧镜像矛盾，已同步修正；③ 证据脚本的活文件扫描豁免 `.tao/**`、`**/changelog.md` 与补丁 `-` 删除行（历史 diff），其余 active tracked 文件全扫；④ `CANCEL_GOT` 记录不进 musl 源，未来启用需 `regs.MC_GOT` 与寄存器文件扩槽。
**遗留问题**：无阻塞；`CANCEL_GOT` 仅记录与建议，未改 musl 源（删改另立任务）；运行期证据见运行期证据目录内的 `run.sh`；**非阻断 finding 处置（记档）**：reviewer finding「README `sigreturn` 恢复 rd/rb」已顺手精确为 `rd[1..63]`/`rb[1..63]`（`rd[0]` status 不回读、内核侧显式置 `DADAO_STATUS_USER`），与 gem5 实现/musl/内核 uapi 一致。

## 审阅记录

#### 第 1 轮 engineer 自审

自审方式：逐行审查 README diff 与证据脚本 `run.sh`（源真值 oracle、活引用扫描、CANCEL_GOT 记录、注入红/还原绿、门控与主树拒绝），并对照 musl 头/内核 uapi/gem5 补丁与 `m21-gem5-021` 新事实；不混用旧任务上下文。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 README 尾注仍称「RAS 不在信号帧内」，与四组 `ra/rf` 帧镜像及恢复矛盾 | ✅已修 | 改为信号帧镜像四组（含 `ra` 组与 `ra0`），隐藏 `rasBase` 依赖 handler push/pop 平衡 | 默认段 `readme-geometry-vs-source-oracle` 18 token PASS；与 `se_workload.cc` 四组保存/恢复及 021 结论一致 |
| F2 旧 1200 B/`__gregs[129]`/`uc_mcontext.MC_PC` 与几何未对齐 | ✅已修 | README 信号帧段改为 2376/2248/2080/2048/168、`rd/rb/ra/rf@0/512/1024/1536`、`regs.MC_PC`、`MC_PC=rb[0]`、`MINSIGSTKSZ`、`ra[0]` 掩码 | 默认段 `readme-geometry-vs-source-oracle` PASS；`live-old-1200B-and-old-fields-zero` 0 命中/2594 文件；i1/i2 注入红+md5 还原绿 |
| F3 `CANCEL_GOT` 死分支无处留痕 | ✅已修 | README 信号段记录事实与处置（仅 `arch/sh`、DADAO 未定义未编译、无 `MC_GOT`、未来需 `regs.MC_GOT`+扩槽）；完成区记档 | 默认段 `cancel-got-source-fact`/`cancel-got-recorded-in-readme` PASS；i3 注入去记录红+还原绿 |
| F4 证据脚本初版从 `uapi ptrace.h` 找 offsetof 断言致几何 oracle 假红 | ✅已修 | 改从 `kernel/linux/patches/arch/dadao/kernel/signal.c.patch` 解析 rd/rb/ra/rf offset 并派生 168/2248/2080/2048/2376 | 默认段 15/15 PASS（首跑 1 FAIL 已消除） |
| F5 活文件扫描需区分历史快照与补丁删除行，避免 `changelog.md`/`.tao/**`/`-` 行假红 | ✅已核实 | 扫描 `git ls-files`，豁免 `.tao/**`、`**/changelog.md`、补丁 `-` 删除行；注入旧段仍命中 3 处 | i1 注入命中 3 处红、i2 命中 1 处红，还原后 0；完成区登记历史快照豁免 |
| F6 README 若保留字面 `uc_mcontext.MC_GOT` 易被旧字段扫描误伤且 `MC_GOT` 非现行字段 | ✅已修 | README 改写为「`#ifdef CANCEL_GOT` 分支…`mcontext_t` 也没有 `MC_GOT` 字段…`regs.MC_GOT`」 | 默认段活引用 0；`cancel-got-recorded-in-readme` PASS |

**判决**：全部 finding 已修/核实；默认段 15/15、注入段 25/25、门控 8 项 rc=0、主树拒绝 rc=2、`sdd/` 0 改、未提交未 push，状态置「待验收」。

#### 第 1 轮 reviewer 验收

重跑（workdir = 任务 worktree 仓库根，跑运行期证据目录内的 `run.sh`）：
- 默认段：`SUMMARY phase=default checks=15 fails=0` rc=0（几何 oracle 18 token、活文件旧串 0 命中/2594 文件、CANCEL_GOT 源事实+记录、8 门控 rc=0、主树拒绝 rc=2 两项）
- `--inject` 段：`SUMMARY phase=inject checks=25 fails=0` rc=0（i1 旧段红 3 处、i2 旧 `uc_mcontext.MC_PC` 红 1 处、i3 去 `CANCEL_GOT` 记录红；三例 `restore-md5-equals-backup` 与改前 `9502f7e6…` 相等后回绿）
- 主树直跑：输出 `refusing to run in the main worktree`，rc=2
- 独立注入 A（README 新几何改回 1200 B 并删 `CANCEL_GOT` 记录）：rc=1 `checks=15 fails=3`（geometry / live-refs / cancel-got-record 三 FAIL）；`cp` 备份 + md5 还原 `9502f7e6…` 后重跑 rc=0
- 独立注入 B（改源补丁 `GuestUcontextSize 2248→2240`）：`readme-geometry-vs-source-oracle` rc=1（并触发 changeset 越界红）⇒ oracle 真读源、非写死自比；`cp`+md5 还原（`169646b1…` 相等）后重跑 rc=0

几何逐项自读对源：musl `arch/dadao/bits/signal.h`（4×64=2048、`sigcontext`=寄存器文件+4 保留字=2080、`MINSIGSTKSZ 2376`）、`pthread_arch.h`（`#define MC_PC rb[0]`）、内核 uapi `sigcontext.h`/`ucontext.h`（`uc_mcontext` 末置）与 `kernel/signal.c` 补丁静态断言（128/2248/168/2080、`rd/rb/ra/rf@0/512/1024/1536`、`MINSIGSTKSZ>=sizeof(rt_sigframe)`）、gem5 `se_workload.cc` 补丁（`GuestSigframeSize=2376`、`GuestUcMcontext=168`、四组常量、`ra[0]&=0x003F_FFFF_FFFF_FFFF`、帧栈记录缺省回退 `rb1`、handler 入口 `rb1/rd16/rb16/rb17`、`ra` 组含 `ra0` 一并写帧）逐项一致；本机复刻布局实测 `stack_t=24 ⇒ uc_mcontext@168、ucontext=2248`。活动文件 `1200 B/__gregs/uc_mcontext.MC_PC` 自扫 0 命中（`sim/gem5/changelog.md`、`.tao/archive/**`、补丁 `-` 删除行为登记的 append-only 历史，未改）。
`CANCEL_GOT` 事实自核：全 musl 源仅 `arch/sh/pthread_arch.h` 定义该宏（`MC_GOT gregs[12]`），`pthread_cancel.c` 分支在 `#ifdef CANCEL_GOT` 内；DADAO `pthread_arch.h` 无此宏、`mcontext_t` 无 `MC_GOT` ⇒ README 记录（arch/sh、未编译、无字段、扩槽前置）准确，未动 musl 源。

约束核验：变更集恰 2 文件（README + 任务书）、`sdd/` 0 改、HEAD 仍 `a1f8a4d88`（未提交未 push）、完成区 9 行 ≤30、本轮 ≤40 行、任务书无运行期/宿主绝对路径、`check-task-number-refs` 0 命中、README 新增行无任务号/日期、注入用独立 phase 目录、验收前后 README 与源补丁 md5 快照逐一相等。
finding（非阻断，收尾提交可顺手改）：README「`sigreturn` …恢复 rd/rb」按 gem5 实现为 `rd[1..63]`/`rb[1..63]`（`rd[0]` status 不回读，内核侧显式置 `DADAO_STATUS_USER`），组级表述可接受。

判决：**Accepted**（快检查全量重跑 + 独立注入红/还原绿闭环；长跑证据不适用本任务）。剩余队列建议：`m21-chipyard-061`（进行中，继续跑）；`m21-chipyard-060`、`m21-fpga-002` 维持「等 058 合入」待开始不动。
