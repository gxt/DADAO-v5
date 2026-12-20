# m24-gem5-011: 修复 gem5 复审 FP 下溢与 LR 清除问题

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-spec-009`（FP tininess 口径先落地；同组件串行）
**可并行分片**：否（同组件 gem5 补丁单写者）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 gem5 问题：

1. **[中] #21 FP 下溢标志与 IEEE/QEMU 不一致（实测）**：`fo2ft(0x380fffffef800000)` 结果 `00800000`，gem5 只置 `NX`（0x10），QEMU 置 `UF|NX`（0x18）；复审判定规范定义/IDL/gem5/RTL 公共舍入函数按目标格式结果判 tiny 有误，应先按 `m24-spec-009` 落地 IEEE after-rounding（指数范围无界舍入后判 tiny）口径。须改 gem5 `sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch` 等公共舍入/FP 路径与 QEMU/新 spec 一致，并补边界回归（0x380fffffef800000 等）。
2. **[小/推理] gem5 的系统调用写内存时不清除 LR 保留；Minor 的清除时机可能偏早**：核查 gem5 syscall 写内存/store 路径与 Minor 的 LR reservation 清除规则（按 spec/ISA 语义：store 写内存应清 LR 保留；Minor 清除时机需对照 spec/其他实现 QEMU/gem5 SE/Atomic），修正确需改的实现并补同步/探针证据。
3. **[备注] #3 只在 QEMU 上测过（gem5 SE 没有实现 `prctl`）**：复核 gem5 SE syscall 表是否需要补齐 `prctl` 支撑 #3 复现；若能小改补齐并加探针则纳入，否则如实记录覆盖缺口与是否另立任务，不伪造测试。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh gem5 m24-gem5-011` 建私有源/构建（不写共享源/构建/安装根）；先复现 FP 下溢边界差异（`fo2ft` 算例）与 LR 清除问题（若可构造），核对 spec/契约/IDL 最新口径。
2. 修复 gem5 FP 公共舍入路径（按 `m24-spec-009` 后的 IEEE 口径；不改其它 FP 语义）、系统调用写内存 LR 保留清除/Minor 清除时机；需要时改补丁经 `make_patch.py` 重导出（禁手改 `.patch`），更新 `sim/gem5/changelog.md`；新增/更新 gem5 回归测试及 POC 复现。
3. 先红后绿 + 至少 2 路注入（撤 UF 判定/撤 LR 清除等）→红→`cp`+md5 还原重建回绿；`series` 不变、无 spec/contracts 越界、版本未升；既有 gem5 decode/tiny-hmon/FP 代表不回归。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-gem5-decode`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务。

## 验收标准

1. gem5 FP 下溢边界与 `m24-spec-009`/IEEE/QEMU 一致并有实测边界回归；syscall 写内存 LR 清除/Minor 时段修正/核实有代码与测试证据；`prctl` 覆盖缺口有明确处置/记录。
2. 补丁非手改导出、`series` 不变、版本未升；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`sim/gem5/patches/**`（私有树导出）、`sim/gem5/changelog.md`、`sim/tests/unit/gem5/**`、`tdd/arch/**`（仅必要 gem5 探针）、必要测试/任务书；不改 spec/contracts/QEMU/LLVM/RTL/内核实现；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：默认段 111/111、注入段 50/50（运行期证据目录内的 `run.sh` 默认+`--inject`；主工作树执行拒绝 rc=2）。
**修改文件**：`sim/gem5/patches/src/arch/dadao/exec/{fp_soft.cc,b7_test.cc}.patch`、`sim/gem5/patches/src/arch/dadao/{isa.cc,isa.hh,process.hh,se_workload.cc}.patch`（私有源树 `make_patch.py` 重导出，6 written / `series` 118 不变）、`sim/tools/gem5/b7_ref.py`、`tdd/tools/lib/fp_spec_arith.py`、`sim/gem5/changelog.md`、本任务书。
**验收结果**：
- 私有树 `build_gem5.py --jobs 32` rc=0；`fo2ft(0x380FFFFFEF800000)` RNE/RNA/RTZ/RDN = `00800000`/`007FFFFF` + `0x18`、RUP = `00800000` + `0x10`；`0x380FFFFFFFFFFFFF` RNE = `00800000` + `0x10`；`uf` 探针 O0/O2 atomic/minor 全 `fcsr=…018` 与 QEMU 一致。
- LR/SC：`lr_syswrite`（SE 写内存清对端保留）与 `lr_signal`（信号入口清本 hart 保留）O0/O2 atomic/minor 与 QEMU 全 `OK`；既有 `lrsc` O0/O2 atomic/minor 与 QEMU 全 `OK`；`isa.handleLockedSnoop` 在 Minor LSQ 发往内存时清同地址同宽度保留（与 `completeElement` 提交点清互补）；`prctl`/`prctl_int` O0/O2 atomic/minor 与 QEMU 全 `OK`。
- 注入（独立 phase、`cp`+md5 还原重建）：I1 关闭边界暂定 tiny ⇒ `uf` O0/O2 atomic/minor 变 `…010`（其余保持）；I2 撤 `writeGuestBlob` 清保留 ⇒ `lr_syswrite` O0/O2 atomic/minor `BUG`、`uf` 仍绿；还原后源树 md5 一致且 clean。
- 回归/门控：`check_decode`（263/263+391/391+30/30+2/2）、`check_b6`（30/30）、`check_b7`（53/53、3994 vectors、mismatch=0）、`check_tiny_hmon`（304 checks/64 records）rc=0；`check-patch-tree`（私有源根 555 patches 0 problem）/`--source-state gem5` content=OK、`make_patch` 0 written、`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` rc=0；`gen_decode_table --check` 仅 `stale: decode_negative.inc` 一行（共享源树同红基线）。
**新发现/坑**：① `b7_ref.py::_round_quantum_rna` 原式 `fl + (a - 1/2)` 且平局按符号取整有误，新边界向量暴露后已改为按 `a - floor(a)` 与 1/2 比较、平局远离零；② 共享 `tdd/tools/lib/fp_spec_arith.py::encode` 仍为旧 tininess 口径，按 `m24-spec-009` 同步并加边界自检；③ Minor 的 SE 多线程共享同一 LSQ，store buffer 转发使 store 提交后同核 load 可见新值，提交点清保留已满足架构序，新增 LSQ 发出时 snoop 清保留覆盖跨核内存可见性窗口；④ `prctl` 按需补齐子集（其余选项 `-EINVAL`），未实现完整 prctl 表。
**遗留问题**：`make check` rc=2 仅 3 项（逐行归因，均非本任务改动）：`check-patch-tree` 32–40 problem(s)（随并发共享源树漂移，以现场为准）= gem5 12 行（本任务 6 补丁未合入共享源树，⑥⑨ 各 6，私有源根 0 problem）+ 他任务 chipyard 6–14 行 + llvm-project 8 行 + musl 6 行；`check-musl-freshness` 4 行 = 共享 musl 源/产物过期（他任务）；`check-milestones-fresh` 2 行 = `m24-chipyard-011` 台账 R1 与他任务 `m24-toolchain-005` 未列台账。QEMU 未改，`fo2ft` 下溢与 `lr_syswrite`/`lr_signal` 探针与 gem5 一致。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`fp_soft.cc::roundPack`（after-rounding tininess、暂定舍入进位、UF/NX 组合、溢出/次正规/零分支）；`b7_ref.py`（`_encode_rna`、`_round_quantum_rna`、新增边界向量）与 `fp_spec_arith.py::encode` 自检；`isa.{hh,cc}` 保留查询/snoop 钩子；`se_workload.cc`（`writeGuestBlob`/`pushRasReturn`/信号入口/`doPrctl`/clone/fork/exec 继承）；`b7_test.cc` 边界断言；注释与文件集。

**判决**：通过（finding 全部已修；无未修项）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 tiny 暂定舍入进位未同时递增暂定指数，导致 RUP/`0x380FFFFFFFFFFFFF` RNE 误判 tiny | ✅已修 | `fp_soft.cc` 暂定舍入进位时 `++qT` 后再算 `eT` | `check_b7` 8 条边界断言 PASS、3994 vectors mismatch=0；`uf` RUP `…010` |
| F2 `b7_ref._round_quantum_rna` 比较式错误且平局按符号取整（方向反），新 RNA 边界向量 oracle 偏 1 ulp | ✅已修 | 改为 `rem = a - floor(a)`，`rem >= 1/2` 进位（远离零），去符号依赖 | `check_b7` oracle mismatch 3→0；RNA 边界 `0x800000` + `0x18` |
| F3 SE 系统调用写 guest 内存不走 CPU store 路径，对端 LR 保留不清；`pushRasReturn` 直写 proxy | ✅已修 | `writeGuestBlob` 成功后按重叠范围清其它 hart 保留；`pushRasReturn` 改走 `writeGuestBlob`；`ISA::reservationOverlaps` | 注入 I2 撤除 ⇒ `lr_syswrite` O0/O2 atomic/minor `BUG`；还原回绿 |
| F4 Minor 清除时机：复核 `completeElement` 在提交 head 调用（非提前），补 LSQ 发出到内存时的 snoop 清除；SE 信号入口未清本 hart 保留 | ✅已修 | `ISA::handleLockedSnoop`（Minor `threadSnoop`/原子 snoop，精确地址+宽度）；`deliverSignal` 入口 `clearReservations()` | `lr_signal` O0/O2 atomic/minor 与 QEMU 全 OK；既有 `lrsc` 不回归 |
| F5 `PR_SET_NAME` 用 `readGuestString` 无界读，15 字符名跨页尾可能误 EFAULT/多读 | ✅已修 | 改为最多 16 字节逐字节 `readGuestBlob`，遇 NUL 止，保留 15 字符+终止 0 | `prctl`/`prctl_int` O0/O2 atomic/minor 与 QEMU 全 OK |
| F6 注释含审查项号/辩解措辞；边界测试/补丁导出需与私有树一致 | ✅已修 | `doPrctl` 注释去编号；补丁均由私有树 `make_patch.py` 重导出；无任务号/运行期路径 | `check_task_number_refs --check`/`check_knowledge_refs`/`check_patch_tree` rc=0 |

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（状态 `待验收`，reviewer 尚未验收）。

**提交号**（engineer 文件，首个提交）：`3944728559cb2e5c1fc73bf6edb8eb9f1ae82334`。

**文件集对账结论**：
- 变更集 10 文件（6 补丁 + `changelog.md` + `b7_ref.py` + `fp_spec_arith.py` + 本任务书）与完成区「修改文件」1:1 对账一致；无漏提/多提；无未跟踪文件；无 spec/contracts/版本升。
- 范围：6 补丁 + `changelog.md` 在允许列表内；`sim/tools/gem5/b7_ref.py`、`tdd/tools/lib/fp_spec_arith.py` 不在显式允许列表，但均为 gem5 B7 测试 oracle 链（`b7_ref.py` 按文件路径加载 `fp_spec_arith`，仅 gem5 `check_b7` 消费、无跨组件影响），已在新发现 ①② 披露 ⇒ 判定「越界披露合理」。
- 6 补丁为 `new file` 整文件导出、`series` 118 不变；`check-manifests-guard`/`check_task_number_refs --check`/`check-knowledge-refs`/`check-component-changelog` 均 PASS；`tdd/.manifests.toml` 不枚举 `tools/lib/`，无需清单更新。
- 注：本分支落后 master（HEAD `3e7561881` 为 master `d87c59d26` 祖先），合并前需 rebase（由主会话处置，本提交不 merge）。

### 第 1 轮 reviewer 验收

**独立重跑（我方命令与真实退出码）**：
- 变更集：未提交 ∪ `BASE..HEAD` = 10 文件，`cmp` 与 `expected-files.txt` EQUAL；`series` 118 行；`BASE=3e7561881`、HEAD `417d0e03b`、`394472855` 均 `git cat-file -t` = commit；无 spec/contracts/manifests/版本改动；任务书无运行期/宿主路径。
- FP（自建 harness，`fp::convert` 5 模式 × 400 随机 + 30 边界，对照 worktree oracle）：值+flags 0 mismatch；`fo2ft(0x380FFFFFEF800000)` RNE/RNA/RTZ/RDN `…018`、RUP `…010`，`0x380FFFFFFFFFFFFF` RNE `…010`；F2 `b7_ref::_round_quantum_rna` 已为 `rem=a-floor(a)`/`rem>=1/2` 进位。
- 默认段（运行期证据目录内的 `run.sh --default`）：`checks=111 failed_checks=0 elapsed=79s`、`EXIT=0`（`check_b7` 53/53/3994/mismatch=0/8 边界、`check_b6` 30/30、`check_tiny_hmon` PASS、`make_patch` 0 written、私有 `check-patch-tree` 0 problem、change-set EQUAL、主树拒绝 rc=2）。
- 注入段（`run.sh --inject`）：`checks=50 failed_checks=0 elapsed=483s`、`EXIT=0`（I1→`uf` 全 `…010`、还原回 `…018`；I2→`lr_syswrite` 全 `BUG`、还原回 `OK`、`uf` 不回归；md5 一致、源树 clean）。
- 独立注入 I3（撤信号入口 `isa->clearReservations()`，非 engineer I1/I2）：`lr_signal` O0/O2 atomic+minor 全 `hsc=0 w=3 BUG` → `cp`+md5 还原重建 → 全 `hsc=1 w=1 OK`，源树 clean。
- 门控：component-changelog/index-blobs/knowledge-refs/dirs/manifests-guard/task-number-refs/milestone-residue 全 rc=0；`gen_decode_table --check` 仅 `stale: decode_negative.inc` 1 行（rc=1 基线红）；`make check` rc=2、仅 3 子项（见下）。

**约束核验**：补丁经私有树 `make_patch` 重导出且 idempotent（0 written）、`series` 118 不变、无 spec/contracts/版本升、无 commit/push、未写共享源/构建/安装根、变更集 10 文件 1:1、注释/任务号引用 gate PASS。**越界**：`b7_ref.py`/`fp_spec_arith.py` 不在「允许改」清单，仅 gem5 B7 oracle 消费（`fp_spec_rnd.py` 为注释、`check_dirs.py` 为签名白名单，均非运行时依赖），同意 architect「越界披露合理」。

**finding（文档级，6.5，不阻断）**：完成区「遗留问题」`check-patch-tree 22 行` 与实测 `32 problem(s)` 不一致且分项不全（漏 musl 6、chipyard 实为 5–6 非 2）；方向正确（gem5 12 = 本任务未合入共享源树、私有源根 0 problem；其余为他任务/并发共享树改动），计数受 `m24-chipyard-012` 并发改共享源树漂移。建议收尾提交改为 `32 problem(s)`（gem5 12 + chipyard 6 + llvm 8 + musl 6）或标注实测漂移。

**判决：Accepted**（无阻断项；FP/LR/prctl 语义、证据脚本、注入红→绿、门控归因均独立核过；`make check` rc=2 三子项均非本任务交付缺陷，已逐行归因）。

### 交叉复核（/complete 步骤 2.5）

**结论**：确认 reviewer **Accepted** 成立，无阻断项、无遗漏关键验收项、无过严过松；按 6.5 最小修正完成区「遗留问题」计数/分项后提交。

**关键核验（快核，不重跑 gem5 全量）**：
- FP：`fp_soft.cc::roundPack` 按 IEEE 754-2019 §7.5 实现无界指数暂定舍入判 tiny（`msbExp < emin-1` → tiny；`emin-1 ≤ msbExp < emin` 时暂定进位后 `eT < emin`），`UF = tiny && inexact`、`NX = inexact`，与 `m24-spec-009` 口径一致；`fp_spec_arith.py::encode` 同步 after-rounding 并加 4 条边界自检（`tiny-RNE …018`/`not-tiny-RNE …010`/`tiny-RUP …010`/`tiny-RDN …018`）；`b7_ref.py::_round_quantum_rna` 已为 `rem = a - floor(a)`、`rem >= Fraction(1,2)` 远离零进位。
- LR/SC：`isa.{hh,cc}` 增 `reservationOverlaps`（区间重叠）与 `handleLockedSnoop`（写包同地址同宽度清保留）；`se_workload.cc::writeGuestBlob` 成功后清重叠其它 hart 保留、信号入口 `clearReservations()`、`pushRasReturn` 改走 `writeGuestBlob`；`doPrctl` 补子集（其余 `-EINVAL`），完整 prctl 表未实现已披露。
- 文件集：`master...HEAD` 变更 10 文件与「修改文件」1:1；`series` 118 行不变；无 spec/contracts/manifests/版本改动；补丁为 `new file` 整文件导出（`fp_soft.cc` 1056→1086 行等为正常整文件重导出）；注释/任务号引用 gate 无本任务号（changelog 历史条目除外）。
- 提交号：`394472855`、`417d0e03b` 均 `git cat-file -t` = commit；本分支 HEAD `417d0e03b`。

**doc finding 处置**：完成区「遗留问题」`check-patch-tree` 计数由「22 行」更新为「32–40 problem(s)」并补分项（gem5 12 + chipyard 6–14 + llvm 8 + musl 6）与并发漂移注（reviewer 实测 32、本次复核实测 40，chipyard 随 `m24-chipyard-013` 并发改共享源树由 6→14）；gem5 12 私有源根 0 problem 方向不变。

**分支落后 master**：本分支基于旧 master `3e7561881`，当前 master 已 `0522e8df3`；合并前须主会话 `rebase`（本提交不 merge、不 push、不删 worktree）。
