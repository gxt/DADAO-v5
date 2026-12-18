# m24-spec-004: 规范线程栈 MemRAS 分配与初始化

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #20（中高，待裁；用户 2026-12-18 消息写 #17，按描述对应清单 #20）：原规范只规定进程初始上下文（`DADAO-21 §3.5`：主线程 `sp_top` 下 64 KiB 为 MemRAS、`ra0.MRPTR=sp_top-8`、随 `sp_top` 随机化），没有规定谁为新线程分配 MemRAS。涉及 `kernel/linux/patches/arch/dadao/kernel/process.c.patch`（clone/copy_thread）、`toolchain/musl/patches/src/thread/dadao/clone.s.patch` 及模拟器。用户 2026-12-18 裁定：**在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化**；并要求上述两条（#20/#21）需同时修订 spec。

## 目标 / 范围

1. 修订 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`（§3.5 进程初始上下文及必要的 ABI/栈布局位置）并同步 `sdd/spec/SimRISC-00-指令系统设计.md` §2.4 的规范指针（如需要），明确规定：
   - 新线程栈由其栈分配器（libc/`pthread_create` 等线程栈分配路径）分配时，在栈顶 `sp_top` 下方保留 **64 KiB** `[sp_top - 0x10000, sp_top)` 作为该线程的 MemRAS；该区随 `sp_top` 的随机化一起移动，不是固定在 `TASK_SIZE` 或线程栈基址。
   - 线程栈数据/TCB/TLS 等可用区不得与该 64 KiB MemRAS 重叠（布局须与主线程规则同构：MemRAS 在顶、线程栈内容在其下方）；`ra0` 初始 `RACNT = 0`、`MRPTR = sp_top - 8`、`ra0[63:54] = 0`，`sp_top - 8` 槽写 0（无效条目，供 `RACNT==0` 的 `ret` 按 `RASUF` 处理）。
   - 写明职责边界：libc/线程栈分配器负责分配/映射该 64 KiB MemRAS 区（并保证可读写、随机化跟随 `sp_top`）；内核 `clone`/线程创建路径（及模拟器对应 clone 路径）为使用新栈的子线程按 `sp_top` 初始化 `ra0`（若现有接口以 `__clone` 的 `newsp` 表达栈顶，须在规范中明确 `sp_top` 的取值/对齐定义，消除与 `SP` 16B 对齐及 `__clone` 预留 16B 的歧义）。
   - 维护 / fork 子进程继承父 `ra` 寄存器的既有规则与线程新栈规则的边界（fork 继承父帧/MemRAS；新线程按新栈顶）。
2. 同步归一化合约 `sdd/contracts/contract-abi.md` §2.4 的线程/进程上下文投影（保持与 spec 一致；如 `sdd/data/abi.yaml` 或其他机器可读投影含该事实则同步）。
3. 版本号：用户未授权升版本号，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按 `sdd/spec/README.md` 与 `sdd/process/Process-02` 的变更记录惯例记录内容改动，只写事实。
4. 验证：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；如契约投影/文档相关生成物有门控要求则同步。

## 验收标准

1. spec/contract 中有清晰、可实现的线程栈 MemRAS 规则：64 KiB、`[sp_top-0x10000, sp_top)`、随 `sp_top` 随机化、`ra0` 初值与 `sp_top-8` 零槽、线程栈内容不重叠、libc/内核/模拟器职责边界明确；版本号未升级。
2. 不修改内核/musl/QEMU/gem5/RTL 代码（只改规范与契约投影及本任务书）；不改其它语义。
3. 相关 spec/contract/知识库门控 rc=0（`make check` 既有基线红逐行 diff 归因）；证据脚本落运行期证据目录内的 `run.sh`：默认 rc=0、至少 1 路文档断言/一致性注入红→`cp`+md5 还原→回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
4. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/SimRISC-00-指令系统设计.md`（仅必要指针）、`sdd/contracts/contract-abi.md`、必要同义文档/任务书；不改实现代码/RTL/测试判据；不改版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 文档遵循 `AGENTS.md` §9；不写运行期/宿主路径。

## 完成区

**授权原话**（任务书背景所载用户裁定）：在线程栈分配时分配 MemRAS，位于栈顶下方 64 KiB，随 `sp_top` 随机化；并要求上述两条（#20/#21）需同时修订 spec。
**测试结果**：运行期证据目录内的 `run.sh` 默认+注入全过（52/52）；失败原因：无。相关门控 `check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-knowledge-refs`/`check-manifests-guard`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`tdd/arch/run_arch.py --self-test` rc=0。`make check` 止于既有基线红 `check-patch-tree`（20 problem，当前错误集与基线逐行 diff 相同，源树补丁不一致，与本任务无关）。
**修改文件**：`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/spec/.manifests.toml`（两册 sha256 重算）、`sdd/contracts/contract-abi.md`、`.tao/tasks/M24/m24-spec-004-规范线程栈MemRAS分配与初始化.md`。
**验收结果**：`DADAO-21 §3.5` 已明确 `sp_top` 16B 对齐、`[sp_top-0x10000, sp_top)` 64 KiB MemRAS、随 `sp_top` 随机化、`ra0`（`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`、`sp_top-8` 槽 0）与 `ra1`–`ra63` 全 0、线程数据/TCB/TLS/启动参数不重叠、`sp_top = newsp + 0x10010`（`__clone` 16B 槽在 MemRAS 下）、libc/内核/模拟器职责边界、fork/非 `CLONE_THREAD` clone 边界；`contract-abi §2.4` 投影同步并附变更记录；`SimRISC-00 §2.4` 加规范指针；三册版本号未升级。运行期证据目录内的 `run.sh`：默认 rc=0、注入（改错公式→文档断言与 `check-manifests-guard` 红→`cp`+md5 还原→回绿）rc=0、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件。
**新发现/坑**：用户空间 `__clone` 对齐并预留 16B 后 `newsp` 为子线程初始 SP，故用固定换算 `sp_top = newsp + 0x10010`；`posix_spawn`（`CLONE_VM|CLONE_VFORK`，栈为父函数内小数组）非 `CLONE_THREAD`，不得套用线程栈 MemRAS（仅带新栈 `CLONE_THREAD` 线程按新 `sp_top` 初始化）。证据脚本临时目录若取任务 worktree 的父目录会误删 worktree，应取其子目录（本次已重建 worktree 并重放改动复验）。
**遗留问题**：无；运行时/实现联调按依赖任务（musl/kernel/qemu/gem5）推进。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑正确性：逐条核对 §3.5 六项要求与 `contract-abi §2.4` 投影，`sp_top`/`newsp`/`sp_top-8` 槽/16B 对齐/随机化/职责边界/继承边界一致；`SimRISC-00 §2.4` 仅加规范指针，不改 ISA 语义。
- 设计与惯例：版本号未升级（DADAO-21 0.9.5、SimRISC-00 0.5.8-rc、contract-abi 0.9.5）；变更记录按 spec 段追加事实、contract-abi 增附录 B；未改实现/RTL/组件补丁/测试判据。
- 防造假：门控与证据脚本真实执行；注入后公式断言与 `check-manifests-guard` 均红，`cp`+md5 还原后回绿；变更集按 `BASE..HEAD`∪未提交核对。
- 文档纯度/路径：spec/contract 正文无任务号/日期/运行期路径；完成区与审阅记录无运行期或宿主绝对路径。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 线程布局段「全部位于以下」与「TCB/TLS 也可独立映射」措辞冲突 | ✅已修 | 改为「位于栈映射内时均在 `sp_top - 0x10000` 以下（TCB/TLS 等也可位于独立映射）」 | `run.sh` 文档断言+全门控 rc=0 |
| F2 `CLONE_THREAD`/`CLONE_VM` 是否区分原未明示 | ✅已修 | spec/contract 明确仅带新栈 `CLONE_THREAD` 线程套用；非 `CLONE_THREAD`（含 `posix_spawn`）沿用父 `ra` | `run.sh` 断言 `spec-clone-thread`/`spec-nonthread-boundary` rc=0 |
| F3 版本号与只读锁同步 | ✅已修 | 三册版本号未动；`sdd/spec/.manifests.toml` 同步两册 sha256 | `check-manifests-guard` rc=0 |

**判决**：通过；所有 finding 已修，状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

- **档位**：WIP（reviewer 未验收）。
- **H1**：`b683cd7dae251495791990a7ce45ec01d7294a78`（显式 staging 5 文件）。
- **文件集对账**：`git status -uall` 与 `git diff --stat 0439641c3` 恰 5 文件 = `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/spec/.manifests.toml`（两册 sha256 重算，与 `sha256sum` 实测一致）、`sdd/contracts/contract-abi.md`、本任务书；无未跟踪文件，无越界/漏提/多提；`sdd/contracts/` 无 `.manifests.toml`，`contract-abi.md` 不在清单，无需登记。
- **抽核**：三册版本号未升（DADAO-21 0.9.5、SimRISC-00 0.5.8-rc、contract-abi 0.9.5）；`sp_top` 16B 对齐 / `[sp_top-0x10000, sp_top)` 64 KiB MemRAS 随 `sp_top` 随机化 / `ra0`（`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`、顶槽 0）/ `sp_top = newsp + 0x10010` / `CLONE_THREAD` 职责边界 / fork 与非 `CLONE_THREAD` 继承 均与用户裁定一致。
- **门控 rc**：`check-knowledge-refs`=0、`check-spec-drift`=0、`check-contract-spec-facts`=0、`check-manifests-guard`=0。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 仓库根执行，除注明外）：

- 主工作树执行运行期证据目录内的 `run.sh` → `run.sh: refusing to run in the main worktree (...)`，rc=2（拒绝）。
- 任务 worktree 执行运行期证据目录内的 `run.sh` → `== summary: PASS=52 FAIL=0 ==`，rc=0。
- 独立注入（reviewer 自选，非脚本内置）：`cp` 备份 `sdd/contracts/contract-abi.md` 并记 md5；将 `sp_top = newsp + 0x10010` 改为 `sp_top = newsp + 0x10000`；重跑同一 `run.sh` → `FAIL default:contract-formula expected=present actual=MISSING rc=1`，`== summary: PASS=51 FAIL=1 ==`，rc=1；`cp` 还原后 md5 相等；重跑 → `== summary: PASS=52 FAIL=0 ==`，rc=0。
- 门控逐个重跑（rc=0）：`check-spec-drift`、`check-contract-spec-facts`、`check-spec-refs`、`check-contract-relocs`、`check-spec-numbering`、`check-spec-changelog`、`check-spec-purity`、`check-knowledge-refs`、`check-manifests-guard`、`check-dirs --strict-worktrees`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`tdd/arch/run_arch.py --self-test`、`check-run-artifacts`、`check-spec-cite-targets`。
- `make check` → rc=2，止于 `check-patch-tree`（chipyard 20 problem）；主工作树同命令错误集逐行 `diff` rc=0（21 行相同），属既有基线红，与本任务无关。
- `check_temp_dirs` → rc=1（5 项，均为其它任务遗留临时目录，非本任务产生；门控只报告不删除）。

**约束核验**：

- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 5 文件，与完成区「修改文件」逐项一致；无未跟踪文件。
- spec/contract 线程 MemRAS 规则完整：64 KiB、`[sp_top-0x10000, sp_top)`、随 `sp_top` 随机化、`ra0` 初值（`RACNT=0`/`MRPTR=sp_top-8`/`[63:54]=0`/顶槽 0）、`sp_top = newsp + 0x10010` 换算、线程栈内容不重叠、libc/内核/模拟器职责边界、fork/非 `CLONE_THREAD` 边界均明确；`contract-abi §2.4` 投影与 `DADAO-21 §3.5` 一致。
- 版本号未升（DADAO-21 0.9.5、SimRISC-00 0.5.8-rc、contract-abi 0.9.5）；`sdd/spec/.manifests.toml` 两册 sha256 与 `sha256sum` 实测一致。
- 变更文件无任务号/运行期路径/辩解型注释；未改实现代码/RTL/组件补丁/测试判据。
- 完成区 9 行 ≤30 行、无运行期/宿主路径；`**状态**` = 待验收。

**判决**：Accepted。

### 第 1 轮 architect 交叉复核

- **变更集核对**：`git merge-base HEAD master` = `0439641c3`；`$BASE..HEAD` 恰 5 文件，与完成区「修改文件」逐项一致——`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md`、`sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/spec/.manifests.toml`、`sdd/contracts/contract-abi.md`、本任务书；无未跟踪文件、无漏提/多提/越界。
- **规则完整性**：`DADAO-21 §3.5` 已覆盖 64 KiB `[sp_top-0x10000, sp_top)`、随 `sp_top` 随机化、`ra0` 初值（`RACNT=0`/`MRPTR=sp_top-8`/`[63:54]=0`/`sp_top-8` 槽 0）与 `ra1`–`ra63` 全 0、`sp_top = newsp + 0x10010` 换算、线程栈数据/`func`/`arg`/TCB/TLS/guard 不重叠、libc/内核/模拟器职责边界、fork 与不带新栈或非 `CLONE_THREAD` clone 的继承边界；`contract-abi §2.4` 投影同步并附附录 B 变更记录；`SimRISC-00 §2.4` 仅加规范指针，ISA 语义不变。均与用户裁定一致。
- **版本号未升**：DADAO-21 = 0.9.5、SimRISC-00 = 0.5.8-rc、contract-abi = 0.9.5（三册均未升级，内容改动记入各自变更记录，版本号字段未动）。
- **manifest sha256**：`sdd/spec/.manifests.toml` 中两册 sha256 与 `sha256sum` 实测值逐字节一致（DADAO-21 = `5eaeed6d…`、SimRISC-00 = `ddddddca…`）。
- **抽核门控 rc**：`make check-knowledge-refs`=0、`make check-spec-drift`=0（12 合约错误 0）、`make check-manifests-guard`=0（10 清单、sha256 全符）。
- **判决**：Accepted（状态置「已验证」）。
