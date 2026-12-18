# m24-spec-004: 规范线程栈 MemRAS 分配与初始化

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
