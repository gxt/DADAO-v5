# m24-qemu-005: 修复 QEMU 剩余审查问题

**模块**：qemu
**项目里程碑**：M24
**依赖**：无（与其它 QEMU 组件任务串行）
**可并行分片**：否（同一 QEMU 补丁/工具集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；多为推理/核对，先写能失败测试/复现确认再修）：

1. **#24（QEMU 侧）**：页表页在物理内存外时模拟器直接退出；应触发 `PTWFAULT` 同步异常，故障细节为 `PTWACCERR`（`sim/qemu/patches/target/dadao/helper.c.patch:1223-1235`）。
2. **#25（QEMU 侧）**：信号帧按物理下标保存 RA 组，应按逻辑序（按 RAS 基准换算；`sim/qemu/patches/linux-user/dadao/signal.c.patch:124,147`）。
3. **#45**：QEMU `ret` 在弹栈前就写寄存器（`sim/qemu/patches/target/dadao/insn_trans/trans_ctrl.c.inc.patch:341`）；须遵守精确异常语义（先完成弹栈判定/读取再写，异常时 RA/内存保持原状）。
4. **#46**：QEMU 争用 PI 锁时 futex 字的字节序暂时颠倒（`sim/qemu/patches/linux-user/syscall.c.patch:125-185`）；修正字节序/原子更新顺序。
5. **#66**：缺 Linux 源码时 `sim/tools/qemu/check_syscall_abi.py:429` 抛 Traceback；应清晰报错并以非零退出（不裸 Traceback）。

## 目标 / 范围

1. 对应 QEMU 侧用 `sdd/flow/private_source.sh qemu m24-qemu-005` 建私有源树，先逐项核对规范/写失败复现或单测确认（#24/#25/#45/#46 按代码与规范；#66 直接构造缺源码场景），确认后修改；用 `make_patch.py` 重导出补丁（禁手改 `.patch`；`series` 按实际），更新 `sim/qemu/changelog.md`；`sim/tools/qemu/check_syscall_abi.py` 直接改任务 worktree；不改 spec/contracts/其它组件。
2. 私有构建 `qemu-system-dadao`/`qemu-dadao`（不写共享源/构建树），用最小探针/既有 QEMU 测试验证各项修复：越界页表触发 `PTWFAULT` 同步异常且故障细节为 `PTWACCERR`；信号帧 RA 逻辑序；`ret` 异常/正常精确语义；futex PI 锁争用字节序正确；缺 Linux 源码报错清晰且非零。既有 QEMU smoke/回归不回归。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥5 路）撤修复后对应测试红，还原重建回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-qemu-forms`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」交主会话。

## 约束

- 允许改：`sim/qemu/patches/**`（私有树导出）、`sim/qemu/changelog.md`、`sim/tools/qemu/check_syscall_abi.py`、必要测试/本任务书；不改 spec/contracts/LLVM/gem5/内核/RTL/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建树；注释遵循 `AGENTS.md` §9。

## 待裁定

- **F1（#66 缺源码语义）**：`check_syscall_abi.py` 的 kernel width 断言在「无 live Linux 源且 `syscall.h.patch` 也缺」时的口径：reviewer 第 1 轮指出按旧 docstring/L1 新克隆可跑契约应为 SKIP；本任务返工按任务书口径实现为清晰报错到 stderr 并 rc=2（不裸 Traceback），并覆盖「补丁在⇒照常判定」与「双缺⇒rc=2」两例。请 architect/用户裁定最终口径：SKIP 还是硬红 rc=2；若裁定 SKIP，则改 `skip(...)` 并同步测试/changelog/docstring。
- **F2（PI futex 优先级继承）**：`do_futex_pi` 在 guest 目标序字上原子维护 owner/flags，等待用宿主 plain `FUTEX_WAIT_BITSET`/`FUTEX_WAKE`，不模拟内核 RT-mutex 优先级继承（qemu-user 用户态语义范围）。已在 `sim/qemu/changelog.md` 如实声明限制；本任务不为此重写实现，是否接受该限制或另立任务请裁定。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认 38/38 PASS（rc=0；第 1 轮 36/36，返工新增 #66 两例断言）：`check_ptw_oob.py` 2/2（L1/L2 PTE 越界 → `PTWFAULT`+`PTWACCERR`，`cause_info`=PTE PA）、`check_ret_precise.py` 3/3（normal / RASUF D1 / MemRAS PTW，异常时 rd 与 RA 保持原值）、`check_sigframe_ra.py`（RA 帧逻辑序读/写 PASS）、`check_pi_futex.py` 27/27（默认私有模式；共享模式由 reviewer 补跑 27/27；争用期间 guest 字保持目标序及 WAITERS/EDEADLK/EPERM/EAGAIN/超时）、`check_syscall_abi_missing.py`（补丁退路 rc=0 与 live 源+补丁双缺清晰报错 rc=2 无 Traceback，两例均 PASS）；回归 `check_gpf_fragment.py` 2/2、`ptw_carrier_tlb.py` 36/36、`user_mode_smoke.py` 94/94、`check_qemu_trans.py` 263/263 均 rc=0。
**修改文件**：`sim/qemu/patches/target/dadao/helper.c.patch`、`sim/qemu/patches/target/dadao/insn_trans/trans_ctrl.c.inc.patch`、`sim/qemu/patches/linux-user/dadao/signal.c.patch`、`sim/qemu/patches/linux-user/syscall.c.patch`、`sim/qemu/changelog.md`、`sim/tools/qemu/check_syscall_abi.py`、新增 `sim/tests/unit/qemu/{check_ptw_oob,check_ret_precise,check_sigframe_ra,check_pi_futex,check_syscall_abi_missing}.py`、本任务书。
**验收结果**：私有源根 `check-patch-tree` rc=0（14 patch set(s), 553 patches OK，qemu 非跳过）；`--source-state qemu` OK（`HEAD=05103987e5c9 count=1 clean=True expected=1 content=OK`）；`make_patch.py` 重导出 4 written / 68 unchanged，复跑 0 written、patch md5 不变；`series` 72 未变；`check_component_changelog`/`check_index_blobs`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_qemu_forms` 均 rc=0。证据脚本 `--inject` 44/44 PASS（第 1 轮 43/43，返工新增 #66 patch-fallback 断言）：5 项逐一撤修复→对应探针红→`cp`+md5 还原→重建回绿；主工作树执行 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明文件。`make check` 归因见下。
**make check 归因**：`make check` rc=2，停在 `check-patch-tree` 10 problem：qemu 8 条（`linux-user/dadao/{signal.c,syscall.c}`、`target/dadao/{helper.c,insn_trans/trans_ctrl.c.inc}` 各 ⑥/⑨，本任务分支补丁未 replay 到共享源，合并后 `replay_source.sh qemu` 消除）；gem5 2 条（`src/arch/dadao/se_workload.cc` ⑥/⑨，非本任务改动，共享源与 master 补丁既有/并发不一致）。其余 L1 目标见下一行。
**make -k check 其余目标**：`make -k check` rc=2，共 5 个失败目标，逐条归因：① `check-patch-tree`（10 problem：qemu 8 条=本任务 4 文件 ⑥/⑨ 待合并后 replay 共享源，gem5 2 条=`se_workload.cc` 共享源既有/并发不一致，非本任务文件）；② `check-isa-coverage`（2 项 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与 `llvm-project` 补丁行号漂移，本任务不改 toolchain）；③ `check-cfx-aliases`（`sdd/contracts/contract-cfx-aliases.md` 1 行 `DADAO-12:464/465` 偏移，本任务不改 spec/contracts）；④ `check-milestones-fresh`（1 项 R1：`m24-spec-008` 有 worktree 仍在待开始，另一并发任务，非本任务）；⑤ `check-temp-dirs`（5 个其他任务陈旧临时目录，非本任务）。其余 L1 目标全绿；本任务 12 个声明文件均不在上述失败路径。
**新发现/坑**：① 私有源树 `make_patch` E1 要求 HEAD=base+1 且 clean，改源后须 amend；工作树缺本地 mirror 时 `private_source.sh` 需借主仓库 mirror。② PI futex 改为目标序 guest 字上的原子 CAS 状态机（owner/WAITERS/OWNER_DIED）+ 宿主 plain `FUTEX_WAIT_BITSET`/`FUTEX_WAKE` 等待/唤醒，阻塞期间 guest 字保持目标序；不模拟内核 RT-mutex 优先级继承（qemu-user 用户态语义范围）。③ `check_syscall_abi.py` 内核宽度断言：live Linux 源码头在则读 live；缺 live 源但 `kernel/linux/patches/arch/dadao/include/asm/syscall.h.patch` 在则读补丁并打印来源 `patch`（新克隆/L1 照常判定）；两者都缺清晰报错到 stderr 并 rc=2（不裸 Traceback）；「SKIP vs 硬红 rc=2」口径见 `## 待裁定`。④ qemu-user PI futex 不模拟内核 RT-mutex 优先级继承（只维护 guest 字 owner/WAITERS + 宿主等待/唤醒），属用户态语义限制，见 `## 待裁定`。
**遗留问题**：共享源 `replay_source.sh qemu`、重建与 `install-host` 由主会话合并后执行；`make check` 的共享源红按上文归因；无其它未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

- **逻辑/边界**：① #24 `dadao_ptw_walk` 新增 `*err_pa` 回传 L1/L2 失败 PTE PA（两个调用点都已接线），`dadao_cpu_tlb_fill` 的 `<0` 分支不再 `exit(1)`，按 `DADAO-12「cfx_ptw - page table walker」` / `contract-tlb TLB-16/TLB-32/TLB-33` 置 `PTWFAULT`+`PTWACCERR`+`cause_info=PTE PA`，探测模式仍返回 false；② #25 保存/恢复 RA 组改走 `helper_ra_load`/`helper_ra_store` 逻辑下标（`ra0` 掩码由 helper 保持），与 `ras_base` 无关；③ #45 `ret` 先 `gen_ras_pop` 再写 `rdHA`，pop 内 `cpu_loop_exit_restore` 跳出后后续 TCG 不执行，RASUF/PTW 异常时 rd/RA 不变；④ #46 `LOCK_PI/LOCK_PI2/TRYLOCK_PI/UNLOCK_PI` 均在 guest 字上用目标序原子 CAS 维护状态，等待用 plain `FUTEX_WAIT_BITSET`（`val` 经 `tswap32`）与 `FUTEX_WAKE`，超时时钟按 `LOCK_PI`（绝对 CLOCK_REALTIME）/`LOCK_PI2`（可选 `FUTEX_CLOCK_REALTIME`）映射，`UNLOCK_PI` 校验 owner 后清字并唤醒；⑤ #66 缺 Linux 源码头时报错 rc=2。
- **设计/风格**：PI 状态机复用现有 `do_safe_futex`/`safe_kill`/`lock_user`，不新增外部依赖；新增注释只留契约指针/不变量/非显然约束，无任务号/日期/辩解句；4 份补丁均由私有源树 `make_patch` 导出，`series` 未变。
- **自审 finding 与处置**：
  | finding | 处置 | 改了什么 | 复验证据 |
  |---|---|---|---|
  | 新增注释写 `DADAO-12 §数字` 违反 `AGENTS.md §9` | ✅已修 | helper.c / trans_ctrl.c.inc 注释改规范节名 | 私有源重建 rc=0；patch 重导出 |
  | `dadao_ptw_read_pte` 上方注释误述 `*err_pa` 归属 | ✅已修 | 注释改为“walk 记录失败 PA” | 重建 rc=0；补丁重导出 |
  | `check_syscall_abi_missing.py` 在相对 `--work-dir` 下子进程路径二次拼接致 clear_error=False | ✅已修 | `work_dir` 与 `--script` 均 `.resolve()` | 默认与注入 phase 复跑 rc=0 |
  | `check_pi_futex.py` 断言 `got` 因 C 实参求值序显示 0（PASS 但显示不一致） | ✅已修 | 先用局部 `int` 接 `wait_flag` 再原子读 flag | 复跑 27/27 fails=0 |
  | 证据脚本 grep 未匹配 `[PASS]/[FAIL]` 前缀 | ✅已修 | 改为匹配 `\[PASS\]`/`\[FAIL\]` | 默认 36/36、注入 43/43 PASS |
- **防造假/口径**：探针期望独立取自 spec/futex(2)，非从 QEMU 反推；修复前基线已实测红（PTW 退出 0x01；ret RASUF/MemRAS 0x64/0x76；signal 帧错位；futex 争用字字节颠倒）；5 路注入独立 phase/独立私有源根，`cp`+md5 还原、无 git checkout/restore/stash；主工作树拒绝 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明文件；无共享源/构建/安装根写入。
- **判决**：无未修 finding；状态改「待验收」。

### 第 1 轮 architect 提交 + 文件集审核

- **档位**：WIP（reviewer 尚未验收，状态 `待验收`）。
- **文件集对账**：`git status --porcelain -uall` 变更集 12 文件与完成区「修改文件」逐项一致，无漏提/多提/越界：4 补丁（`target/dadao/helper.c.patch`、`target/dadao/insn_trans/trans_ctrl.c.inc.patch`、`linux-user/dadao/signal.c.patch`、`linux-user/syscall.c.patch`）+ `sim/qemu/changelog.md` + `sim/tools/qemu/check_syscall_abi.py` + 5 新增 `sim/tests/unit/qemu/check_{ptw_oob,ret_precise,sigframe_ra,pi_futex,syscall_abi_missing}.py` + 本任务书。`series` 72 不变（`git diff $BASE -- sim/qemu/series` 空），4 补丁文件名均在 `series`（行 17/38/54/62），为 `make_patch.py` 重导出（非手改）。受管清单：`check_manifests_guard.py` PASS（rc=0）；`sim/.manifests.toml` 为 metadata-only（files 登记 0 / subdirs 登记 0），新增测试无需改清单。
- **提交**：首个提交 `84d8b1b272e645288ac684f317f8106259361132`（`WIP: m24-qemu-005 修复 QEMU 剩余审查问题`，11 文件）；本任务书随后单独提交（`WIP: m24-qemu-005 审核记录`）。只 commit 不 push；不 merge master、不删 worktree、不改主工作树台账。
- **finding 处置**：engineer 自审 5 项 finding 均已修且附复验证据，判决「无未修 finding」；本轮无新增 finding。

### 第 1 轮 reviewer 验收

**判决：Needs Revision**。功能修复经 reviewer 实跑全部成立（默认/注入 phase、私有构建、探针与回归均绿），但有 1 条阻断：#66 把 `check_syscall_abi.py` 的缺源码从 L1 成员 `check-syscall-abi` 的 SKIP/补丁树退路改成 rc=2（无源码的新克隆必红），任务未获门控/契约语义变更授权。

- **输入绑定与文件集**：`git status --porcelain -uall` 空（12:57 前后快照）；`BASE=$(git merge-base HEAD master)=922718ea1`，`$BASE..HEAD` 12 文件 = 完成区声明（filter rc=1 即无越界）；`sim/qemu/series` diff 空（72）；4 补丁均 `make_patch.py` 导出（默认 phase 复跑 0 written，`helper.c.patch` md5 `2300f5db…` 不变）；`sim/.manifests.toml` metadata-only；提交 `00938bbe4`/`84d8b1b27`/`922718ea1` 存在。
- **快检查重跑（仓库根执行运行期证据目录内的 `run.sh`）**：
  - `run.sh --default` rc=0（37 PASS，0 FAIL，50.9 s；首跑与删 `check-temp-dirs` 私有树后的第二跑同绿）；`run.sh --inject` rc=0（43 PASS，56 s，5 路撤修复→红→md5 相等→重建回绿）；主工作树 `run.sh` 拒绝 rc=2（默认 phase 自检行与手工在主控仓执行均 rc=2）。
  - 独立抽样（私有 build/qemu，reviewer 自选）：`check_ptw_oob` 2/2、`check_ret_precise` 3/3、`check_sigframe_ra` rc=0（`frame1=1111… after30=7777…`）、`check_pi_futex` private 27/27 与 `--mode shared` 27/27、`check_syscall_abi_missing` rc=2 无 Traceback（脚本 rc=0）。
  - 门控：`check_component_changelog`/`check_index_blobs`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-qemu-forms` 全 rc=0（run.sh 内与手工重跑）；`check_knowledge_refs` 写记录后重跑 rc=0。
  - `make -k check` rc=2，6 个失败目标逐条核：`check-patch-tree`（qemu 8 条 ⑥/⑨ = 本任务 4 补丁未 replay 共享源；gem5 2 条 `se_workload.cc` 既有）、`check-isa-coverage`、`check-cfx-aliases`、`check-milestones-fresh`、`check-temp-dirs` 均非本任务文件，与完成区归因一致；`check-run-artifacts` 的 4 条非法名是 reviewer 自己写的 `.time` 日志，改名 `.EXIT/.log` 后 `tdd/tools/check_run_artifacts.py` rc=0（无残留）。`check-temp-dirs`/`check-private-dirs` 默认会删 `.work/private/<已验证任务>/`，私有树两跑间被删，证据脚本可完整重建（首跑 26 s）。
- **独立注入**：未另做第 6 路。理由：5 项修复互相独立，engineer 的 5 路注入本就落在独立私有源根 + `phase-inject` 下，reviewer 已全量重跑并核每路日志的红/绿真实输出（`l2_outside` 0x01、`rasuf_d1` 0x64、`memras_ptw` 0x76、`sigframe_ra` rc=3、`contend.word-guest-order` got=1、#66 `traceback=True`），并自建 probe 进程重跑 5 项修复后行为；视为独立复核充分。
- **技术核对（规范侧）**：#24 `PTWFAULT`(1<<15) + `cg8 rc4 PTWACCERR` + `cause_info=PTE PA`（DADAO-12 §4.5/§3.5、contract-tlb TLB-16/32/33/34），probe 逐项断言 cause/detail/info/IP 与不退出 ✅；#25 逻辑序经 `helper_ra_load/store`（`ras_base` 无关，probe `racnt=5` 时 ra1/2/30 可读写）✅；#45 先 pop 后 `store_rd`，RASUF(D1)/MemRAS PTW 时 rd 与 RA 不变（SimRISC-00 §2.4.2、contract-isa §8.6）✅；#46 guest 字始终目标序，等待用 `FUTEX_WAIT_BITSET`+`tswap32`，UNLOCK 校验 owner 后清字并 `WAKE`（与 musl `pthread_mutex_timedlock_pi`/`pthread_mutex_unlock` 的使用方式一致）✅。
- **阻断 finding F1（门控/契约语义）**：旧 `check_syscall_abi.py` 缺源码退路 = 读 `kernel/linux/patches/arch/dadao/include/asm/syscall.h.patch`。该补丁第 59 行有完整 `#define DADAO_SYSCALL_ARGMASK_BITS\t6`，可判 ⇒ 旧代码在现存树（live 源或补丁在）均不抛 Traceback；真正抛 FileNotFoundError 的是「无 live 源且补丁缺」（全新克隆）这一路径，脚本对该路径的契约是 SKIP（docstring「checks 1-3 and 6 work from patches」；L1 成员 `check-syscall-abi` 须新克隆可跑，见 Makefile 目标注释）。现改 `return 2`：① 新克隆跑 `make check` 必在 `check-syscall-abi` 红；② `check_syscall_abi_missing.py` 覆盖不到该路径（`LINK_DIRS` 恒链补丁树）。属改门控/契约语义，未获授权（AGENTS §1 封闭清单）。
- **F1 修改建议（engineer 改脚本）**：`kernel_syscall_h` 不存在时先判补丁：补丁可判 ⇒ 照常 `check(...)`（注明来源为补丁）；补丁也缺 ⇒ `skip(...)` + 清晰提示。要判「缺源码=硬红非零」须先裁定。测试改为覆盖「补丁也缺」与「live 源缺、补丁在 ⇒ 不 rc=2」两例。同步完成区、changelog、docstring 的「以 2 退出」口径。
- **非阻断 finding**：F2（设计层，交 architect 定夺）`do_futex_pi` 不做优先级继承，changelog 未声明；F3 文档级：完成区写「`check_pi_futex` 私有/共享模式」，实际只跑默认 private（共享模式由 reviewer 补跑，27/27）；F4 文档级：docstring 的「check 4/5 报 SKIP」与 #66 新口径未同步。
- **约束核验**：版本未升；无 spec/contracts/其它组件改动；注释无任务号/日期/辩解句；无 `.work`/宿主绝对路径；临时目录合规（reviewer 私有根由 `check-private-dirs` 回收）。
- **待裁定**：F1「缺 Linux 源码是 SKIP 还是硬红 rc=2」交 architect/用户定夺后再返工。

### 第 2 轮 engineer 自审

- **F1 阻断处置（#66）**：`sim/tools/qemu/check_syscall_abi.py` 的 kernel width 断言改为三路：① live 源码头在 ⇒ 读 live（打印 `# kernel width header: tree`）；② live 源缺但 `kernel/linux/patches/arch/dadao/include/asm/syscall.h.patch` 在 ⇒ `patch_added_lines()` 读补丁并打印 `# kernel width header: patch`，照常 PASS/FAIL，不 rc=2/Traceback；③ 两者都缺 ⇒ 清晰 ERROR 到 stderr、返回 rc=2、不裸 Traceback。docstring 同步（check 4/5 SKIP 说明保留并补内核宽度断言来源/退出码）；`sim/qemu/changelog.md` 摘要同步；口径分歧（SKIP vs 硬红 rc=2）入 `## 待裁定`。
- **F1 单测双例**：`sim/tests/unit/qemu/check_syscall_abi_missing.py` 重建临时 root（不写共享树）覆盖：case1 无 live 源、补丁在 ⇒ rc=0、`# kernel width header: patch`、`[PASS] kernel routing: the entry's width constant is 6`、无 Traceback；case2 live 源与补丁都缺（复制 `kernel/linux/patches` 后删 `syscall.h.patch`）⇒ rc=2、stderr `Linux source header not found`、无 Traceback。实跑 rc=0，两例均 `[PASS]`；注入旧 `read_text()` 代码后两例 `[FAIL]`（case1 rc=1 traceback=True；case2 rc=1 traceback=True）。
- **F2（非阻断）**：`do_futex_pi` 不模拟优先级继承，已在 changelog 与 `## 待裁定` 如实声明，不改实现。
- **F3（文档口径）**：完成区测试结果已改为「默认私有模式；共享模式由 reviewer 补跑 27/27」，不再称默认跑双模式。
- **F4（docstring）**：check 4/5 SKIP 说明与 #66 新口径（补丁退路/rc=2）已同步。
- **复验**：私有源根 `check-patch-tree` 0 problem、`--source-state qemu` OK（content=OK）；`make_patch.py` 0 written、补丁 md5 不变；私有 QEMU 重建成功；`run.sh --default` 38/38 PASS（rc=0）、`run.sh --inject` 44/44 PASS（rc=0；5 路注入含 #66 双例，`cp`+md5 还原）；主工作树拒绝 rc=2；`check_syscall_abi.py` 正常树 86/86 PASS rc=0；门控均 rc=0。
- **自审 finding 与处置**：

  | finding | 处置 | 改了什么 | 复验证据 |
  |---|---|---|---|
  | F1 缺 live 源时直接 rc=2，新克隆 L1 必红 | ✅已修 | check_syscall_abi.py 补丁退路分支 + 来源打印 | case1 rc=0 patch_origin=True；默认 phase PASS |
  | F1 测试未覆盖双路径 | ✅已修 | check_syscall_abi_missing.py 双例 + run.sh 断言 | 测试 rc=0；注入后两例 FAIL |
  | F4 docstring/changelog 未同步新口径 | ✅已修 | docstring + changelog 摘要 | check_component_changelog rc=0；门控 rc=0 |
  | F3 完成区「私有/共享模式」失实 | ✅已修 | 完成区最小修正为默认 private、共享 reviewer 补跑 | 与默认 phase 日志一致（仅 private 跑） |
  | F2 优先级继承未声明 | ✅已修（声明+待裁定） | changelog 摘要声明 + 任务书待裁定 | 不重写实现 |
- **判决**：阻断 F1 已按返工口径修复并双测覆盖；F2–F4 已处置；`## 待裁定` 待 architect/用户最终确认。状态改「待验收」。

### 第 2 轮 architect 提交 + 文件集审核

- **档位**：WIP（reviewer 最新判决仍为 Needs Revision，任务状态 `待验收`，第 2 轮验收未进行）。
- **文件集对账**：本轮返工未提交改动 4 文件 = 本任务书 + `sim/qemu/changelog.md` + `sim/tests/unit/qemu/check_syscall_abi_missing.py` + `sim/tools/qemu/check_syscall_abi.py`，全部落在任务书「约束·允许改」范围（changelog / check_syscall_abi.py / 必要测试 / 本任务书），无越界。完整分支变更集 `$BASE..HEAD`（`$BASE=922718ea1`）+ 未提交 = 完成区「修改文件」声明 12 文件（4 补丁 + changelog + check_syscall_abi.py + 5 新增测试 + 本任务书），逐项一致，无漏提/多提。`series` 72 不变（`git diff $BASE -- sim/qemu/series` 空）；本轮返工无 `.patch` 未提交改动（4 补丁为第 1 轮 `make_patch.py` 导出，非手改）。受管清单：`check_manifests_guard.py` PASS（rc=0）；`sim/.manifests.toml` 为 metadata-only（files 登记 0 / subdirs 登记 0），新增/修改测试无需改清单。
- **提交**：首个提交 `d43e1f7ca9778252095ec2ba341e1154c9c5cd36`（`WIP: m24-qemu-005 返工修正 #66 缺源补丁退路与文档口径`，3 文件：changelog + check_syscall_abi.py + check_syscall_abi_missing.py）；本任务书随后单独提交（`WIP: m24-qemu-005 审核记录`）。只 commit 不 push；不 merge master、不删 worktree、不改主工作树台账。
- **finding 处置**：第 2 轮 engineer 自审 5 项 finding（F1 退路、F1 测试双例、F4 docstring/changelog、F3 完成区口径、F2 优先级继承声明）均已修且附复验证据；阻断 F1 已按返工口径三路实现并双测覆盖。`## 待裁定` 两项（F1 SKIP vs 硬红 rc=2、F2 PI 优先级继承限制）留待 architect/用户最终裁定，本轮不阻断 WIP 提交。

### 第 2 轮 reviewer 验收

**判决：Accepted**（无阻断 finding；`## 待裁定` 的 F1 口径、F2 限制仍待 architect/用户定夺，不属本轮阻断）。

- **输入绑定与文件集**：`git status --porcelain -uall` 空；`BASE=922718ea170460cd773de7da236c2cf0abbb18d9`，`$BASE..HEAD` 12 文件 = 完成区「修改文件」；`sim/qemu/series` diff 空（72）；4 补丁由私有源树 `make_patch.py` 重导出，复跑 `0 written, 72 unchanged`，`helper.c.patch` md5 `2300f5dbb60028b1f9db8726d45e07dc` 不变；`git cat-file -t` 对 `d43e1f7ca9778252095ec2ba341e1154c9c5cd36`/`62816e225895dbd387ff9f3c59dffe433fcf27bf`/`922718ea170460cd773de7da236c2cf0abbb18d9` 均为 `commit`。
- **快检查重跑（仓库根执行运行期证据目录内的 run.sh）**：`run.sh --default` rc=0（38 PASS/0 FAIL，15 s）；`run.sh --inject` rc=0（44 PASS/0 FAIL，53 s，5 路撤修复→红→`cp`+md5 还原→重建回绿）；主工作树执行同一脚本 rc=2（`refusing to run in the main worktree`）。`make check-syscall-abi` rc=0（86/86）；`check_syscall_abi_missing.py` rc=0（case1 rc=0/`# kernel width header: patch`/无 Traceback，case2 rc=2/stderr 清晰错误/无 Traceback）；`check_syscall_abi.py` 正常树 rc=0（86/86）。
- **F1 复核**：`tree`/`patch`/双缺 rc=2 三路逻辑与 docstring/changelog/完成区/`## 待裁定` 一致；case1 证明「无 live 源、补丁在」照常 PASS，新克隆/L1 不红（未改 L1 新克隆语义）；双缺场景 rc=2 且非裸 Traceback，符合任务书「清晰报错并以非零退出」。SKIP vs rc=2 口径仍留待裁定，不阻断。
- **独立注入（未沿用 engineer 注入点）**：备份被测 `check_syscall_abi.py`（md5 `b25f96b0dfcf5af11e178939cc5671ed`），将补丁退路分支改为恒假后跑 `check_syscall_abi_missing.py`：case1 期望 rc=0 实得 rc=2、`[FAIL] syscall_abi_patch_fallback`，case2 仍 PASS，整体 rc=1；`cp` 还原后 md5 `b25f96b0dfcf5af11e178939cc5671ed` 相等，复跑 rc=0 两例 PASS，`git status --porcelain -uall` 空。
- **技术核对**：独立重跑 `check_ptw_oob` 2/2、`check_ret_precise` 3/3、`check_sigframe_ra` rc=0（logical RA frame）、`check_pi_futex` private 27/27 与 shared 27/27（SUMMARY fails=0、order=True）；default phase 回归 `check_gpf_fragment` 2/2、`ptw_carrier_tlb` 36/36、`user_mode_smoke` 94/94、`check_qemu_trans` 263/263 均绿。
- **门控**：`check_component_changelog`/`check_index_blobs`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check-qemu-forms` 均 rc=0。
- **make check 归因**：`make -k check` rc=2，6 个失败目标：`check-patch-tree`（10 problem = qemu 8 条本任务 4 补丁未 replay 共享源，合并后 replay 消除；gem5 2 条既有/并发）、`check-isa-coverage` 2 项、`check-cfx-aliases` 1 行、`check-milestones-fresh` 3 个其它任务 worktree、`check-temp-dirs` 5 个其它任务陈旧目录；另见 `check-run-artifacts` 5 个并发任务非法日志名（非本任务）。均无本任务声明文件。
- **非阻断 finding**：F5 文档级：`check_ptw_oob.py:4`、`check_ret_precise.py:4` docstring 写 `DADAO-12 §数字`，与 `AGENTS.md §9`「写名称，不写 §数字」字面不符；建议 architect 收尾改规范节名，不阻断（6.5 文档级小错）。
- **约束核验**：版本未升；无 spec/contracts/其它组件改动；无共享源/构建/安装根写入；注释无任务号/日期/辩解句；临时目录合规；完成区 ≤30 行且无运行期路径。

### 交叉复核（/complete 步骤 2.5）

**判决：确认 Accepted**。第 2 轮 reviewer 判决不偏松不偏严；无遗漏关键验收项、无约束违反。`## 待裁定` F1 口径（#66 缺源 SKIP vs rc=2）、F2（PI futex 优先级继承限制）两项不自行裁定，保留交主会话/用户。

- **关键核验（独立抽查，非照抄 reviewer）**：F1 三路逻辑确认（`check_syscall_abi.py` 434/436/440–447：live tree / patch 退路 / 双缺→stderr 报错 rc=2 无 Traceback）；`check_syscall_abi_missing.py` case1（补丁退路 rc=0）+ case2（双缺 rc=2）双测；#24 `dadao_ptw_walk` 回传 `*err_pa`、`dadao_cpu_tlb_fill` 不再 `exit(1)` 改置 `PTWFAULT`+`PTWACCERR`+`cause_info=PTE PA`；#25 信号帧 RA 组 `helper_ra_load/store` 逻辑序；#45 `gen_ras_pop` 先于 `store_rd`；#46 `do_futex_pi` 目标序原子 CAS + 宿主 plain `FUTEX_WAIT_BITSET`（不模拟优先级继承）。版本未升（`master...HEAD` diff 无 spec/contracts）；`series` 72 未变（`git diff master...HEAD -- sim/qemu/series` 空）；完成区 7 行 ≤30 且无运行期/宿主路径；`sim/.manifests.toml` metadata-only（files/subdirs 均登记 0，新增测试无需改清单）；代码/测试无任务号引用（`grep m24-qemu-005` 空）；补丁新增注释均为规范名称指针（`DADAO-12「cfx_ptw - page table walker」` 等）。
- **F5 处置**：`check_ptw_oob.py:4`、`check_ret_precise.py:4` docstring 的 `§数字` 改为规范节名（`DADAO-12「虚实地址转换」/「cg4 - 同步异常现场寄存器」/「cfx_ptw - page table walker」`；`DADAO-12「异常进入与异常退出」`、`contract-isa「压栈 / 弹栈流程（RegRAS / MemRAS）」`），只改注释、不改行为/断言。复验：`py_compile` rc=0；5 个新测试文件 `grep '§[0-9]'` 无残留；对私有修复 binary 复跑 `check_ptw_oob` 2/2、`check_ret_precise` 3/3 均 rc=0（共享 binary 未 replay 为基线红 0x01/0x64/0x76，与本任务「合并后 replay 消除」归因一致）。F5 提交 `0c8d93ab6bd48885b13acef95139c4efdbdadb49`。
- **提交**：F5 文档小修与审阅记录各一提交；只 commit 不 push、不 merge master、不删 worktree、不改主工作树台账。
