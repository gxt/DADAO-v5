# m20-linux-015: Vast 用户栈顶端 64 KiB MemRAS 与 ra0

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-testcases-046`（同一 linux 私有树/入口汇编，串行）；用户 2026-12-02 裁定
**可并行分片**：否
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（内核私有树 + qemu Vast）

## 用户裁定（2026-12-02）

> 用户态的 sp 应该是内核设置的吧？把 sp 的地址下移 64 KiB，留出来的空间给 MemRAS，并且在设置用户态 sp 的同时，设置用户态的 ra0；Kaiwu-vast 的所有用户态程序按此来做。

`discussing.md` N49 原为「待裁」，本件即该裁定的实现；只覆盖 **Kaiwu-Vast 的 Linux 用户态程序**，不改 Tiny/`tests/arch` 的“不设 MemRAS”口径。

## 设计

1. **`sp_top`**：取 `setup_arg_pages` 收到的初始栈顶（`randomize_stack_top(STACK_TOP)` 的结果）；ASLR 关闭时即 `TASK_SIZE`。需要把它保留到 `start_thread`（例如 `mm_context_t`/`thread_struct` 的新字段，或 exec 路径显式传递），不能硬编码 `TASK_SIZE`。
2. **MemRAS**：`[sp_top-0x10000, sp_top)`，可读写；由专用 VMA 映射或由 stack VMA 覆盖；栈随机化开启时随 `sp_top` 移动。
3. **初始栈数据**：argc/argv/envp/auxv/字符串放在 `sp_top-0x10000` **之下**（最高地址 ≤ `sp_top-0x10000`），`SP` 指向 argc；**不复制**初始向量。
4. **ra0**：`start_thread` 设 `regs->ra[0] = sp_top - 8`（`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`）；`sp_top-8` 槽写 0（无效条目，供 `RACNT==0` 的 `ret` 判 `RASUF`）；`regs->rb[1]` 保持 `sp`（argc）。
5. **fork/exec**：fork 继承父帧；exec 重设；入口保存用户 `ra0`、清内核 `ra0`、出口恢复。
6. **Tiny**：不按此改；Linux 端口只服务 Vast。
7. **模拟器**：qemu-008/gem5-014 用各自 `sp_top` 同布局（含随机化），不复制向量。

## 验收

- **栈随机化（ASLR）**：`sp_top` 随机化时 MemRAS 必须同步移动（`[sp_top-64K, sp_top)`），不是固定 `TASK_SIZE`；ASLR 开/关两种都跑深度 >63 用例，均不得 RASOF，且 MemRAS 不覆盖 argv/env。

- `start_thread` 设置后：新 exec 的用户 `SP` 指向 argc（数据 ≤ `sp_top-0x10000`）、`ra0.MRPTR = sp_top-8`（`RACNT=0`，槽 0）；`/proc/<pid>/stat`/`ptrace` 或探针可读到 frame 的 SP/ra0；
- **深度 >63 的用户调用链不触发 RASOF**，且 MemRAS 条目写入 `[sp_top-64K, sp_top)`，不覆盖 argv/env/stack 数据；深度回到 ≤63 时 RegRAS/MemRAS 弹栈正确；
- 注入：把 `ra0` 设 0（不启用 MemRAS）⇒ 深度 >63 用例 RASOF；把 MemRAS 固定回 `TASK_SIZE` 而不随 `sp_top`（ASLR 开启时与栈重叠）⇒ 用例红；`cp`+md5 还原 ⇒ 绿；
- K0/K2/K5/K6、`check-linux-ra0`（若存在）、`check-linux-switch-last`、`check-modules`（本轮）不回归；
- 证据 `run.sh`；不改 spec/契约/引擎/RTL；若需改 `spec/Kaiwu` 的 MemRAS 区描述，先停「待裁定」。

## 约束

- 独立 worktree（分支 `m20-linux-015`，从 046 合并后的 master 起；linux 单写者）；不提交 git；私有 linux 源树 + `make_patch` 导出；`cp`+md5 还原；完成区 ≤30 行、无运行期路径。
- 号段 `ISS-m20-550`–`559`。

## 完成区

**测试结果**：`check-linux-memras` **136/136 rc=0**。ASLR 开三次 `sp_top` 实测 `0x1fffff10000 / 0x1ffff8b0000 / 0x1ffffa10000`（各次 MemRAS `[sp_top-0x10000, sp_top)`）；关闭（`randomize_va_space=0`）`sp_top=0x20000000000`。每次 `start_thread` 打印 `ra0=sp_top-8`、`slot=0`、`SP(argc) ≤ sp_top-0x10010`；用户 96 层 A↔B 链 `sum=97`、无 RASOF、`spills=38`、`spill_hi=sp_top-16`、`spill_lo≥sp_top-0x10000`、argv/env hash 不变、`limit=sp_top-0x10010`、`data_max≤limit`。
**证据**：运行期证据目录内 `run.sh`（默认 22 checks、fails=0）。注入①`ra0=0` ⇒ `cause=0x400`（用户 RASOF）+ 无 memras 行，gate rc=1；注入②MemRAS 固定 `TASK_SIZE` ⇒ `cannot seed the MemRAS sentinel`，gate rc=1；均 `cp`+md5 还原后 136/136 回绿。主工作树执行 run.sh ⇒ rc=2 拒绝。
**回归**：`check-linux-k0` 146/146、`k2` 88/88、`k5` 149/149、`k6` 107/107、`check-linux-switch-last` 4/4、`check-linux-ra0` 22/22、`check-config-pins` 84/84（23 符号 × 19 脚本），均 rc=0。
**修改文件**：内核源/补丁（`arch/dadao/{Kconfig.debug,include/asm/{processor,setup}.h,kernel/setup.c}`、`fs/exec.c`、新增 `mm/vma_exec.c` 补丁；series 107）；`Makefile`（`check-linux-memras`，L2/GATE_LOCKED）；`tests/shared/init/init.c`（`memras-test` 相位）；`tests/unit/linux/memras_probe.py`（新）；19 个 Linux 探针/工具的 `CONFIG_PINS` 增 `DADAO_MEMRAS_SELFTEST=n`；`components/linux/changelog.md`；本任务书。
**私有树**：base `7b20d05fd` + 单 commit（clean）；`make_patch` 导出 107 补丁。未提交 git；未改 spec/契约/引擎/RTL。
**复核**：第 1 轮 Accepted（2026-12-03；22/22、136/136、独立反例 ra0=sp_top）
**新发现/坑**：①直接改 `vma->vm_end` 扩栈 VMA 会绕过 maple tree，`find_vma` 看不到新范围（实测 sentinel 落在 `vma=0x0-0x0`）；改为 `setup_arg_pages` 释放 mmap 锁后 `vm_mmap(MAP_FIXED_NOREPLACE)` 建独立 MemRAS VMA。②深调用把起始 RegRAS 条目 spill 到 MemRAS 后，`RACNT` 与 `MRPTR` 不必回到起点；正确判据是逻辑深度 `RACNT + (sp_top-8-MRPTR)/8`。③`memras_probe` 必须每次重新 apply config，否则共享构建树会继承上一个 gate 的 `K4_SWITCH_SELFTEST` 镜像。④`memras_strlen_u` 被编译器识别成 libc `strlen`，会触发 initramfs 的 import 白名单；改 `noinline` + volatile 后保持 5 个允许导入。
**遗留问题**：`check-modules`（L2 装共享安装根）未跑（本件未动安装面，按 013/014 同口径由主会话合并后跑）；`check-patch-tree` 对共享源树仍是 master 106 补丁（本分支 107，合并后由主会话重放）。reviewer 3 条非阻断观察（不改代码）：① `fs/exec.c` 的 `arch_stack_data_top()` 无架构守卫，非 dadao 配置会缺宏（本仓只配 dadao，暂不触发）；② `fs/exec.c` 末尾 `CONFIG_EXEC_KUNIT_TEST` 内 `#include <asm/setup.h>` 冗余；③ `exec_binprm` 新增 `K4 exec:` 打印为 test-only。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 直接扩 `vma->vm_end` 后 Maple tree 不认新范围，sentinel 写落在无 VMA 地址 | ✅已修 | `arch_setup_arg_pages` 改为释放 mmap 锁后 `vm_mmap(..., MAP_PRIVATE\|MAP_ANONYMOUS\|MAP_FIXED_NOREPLACE)` | 基线 K4 stack 全部 `slot=0`，用户 136/136 |
| 深递归返回后误要求 `RACNT/MRPTR` 与起点逐位相同 | ✅已修 | 用户相位改为逻辑深度判据 `racnt2 + ((mrptr-mrptr2)>>3) == racnt` | run1–4 均 `racnt=4`、`racnt2=0`、逻辑深度 4 |
| 内核 test block 在 `ra0` 不符时提前 `dadao_early_exit`，注入①看不到用户 RASOF | ✅已修 | 移除 ra0 mismatch 的 early exit，改由 `memras_probe.py` 判 `K4 stack` 行；用户 `mrptr==0` 时直接跑深链 | 注入①日志 `cause=0x400`，gate rc=1 |
| `memras_strlen_u` 被优化为 libc `strlen`，破坏 initramfs import 白名单 | ✅已修 | 函数改 `noinline` + `volatile` 指针扫描 | `llvm-nm -u` 仍只有 5 个允许导入；`make linux-initramfs` PASS |

### 第 1 轮 reviewer 验收（2026-12-03）

**判决：Accepted**（中改档；以下均为 reviewer 亲跑输出与退出码，未采信完成区转述）

**重跑记录**
- 运行期证据目录内 `run.sh` 第 1 次：`== summary: checks=22 fails=0 ==`、`evidence: PASS`；第 2 次专取退出码：`RUNSH_EXIT=0`、`checks=22 fails=0`、`evidence: PASS`。在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree`、`EXIT=2`（仓库根判据有效）。
- `make check-linux-memras`（reviewer 自跑，用证据脚本同款私有树环境）：`memras probe: 136/136 checks`、`memras probe: PASS`、`GATE_RC=0`。
- ASLR：`A 开启时至少两次 sp_top 不同 实际=3`（三次互异）；`A 关闭时 sp_top == TASK_SIZE 期望=2199023255552 实际=2199023255552`；`每次开启态 MemRAS 都随 sp_top 移动 实际=True`。
- 四条 `memras:` 行：`depth=96 sum=97 spills=38 spill_hi=sp_top-16 spill_lo≥sp_top-0x10000 bad=0 hash_ok=1 rc=0`，且 `mrptr=sp_top-8`、`racnt=4`、`sentinel=0`、`sp ≤ limit`、`data_max ≤ limit=sp_top-0x10010`。
- 注入① `ra0=0` ⇒ gate rc=1 + `cause=0x400`；注入② MemRAS 固定 `TASK_SIZE` ⇒ gate rc=1 + `cannot seed the MemRAS sentinel`；两次 `cp`+md5 还原后均回绿（`checks=22 fails=0`）。
- 独立反例（reviewer 自选，非工程师那两处）：`regs->ra[0] = sp_top - 8` 改成 `= sp_top` ⇒ `memras probe: 55/68`、`FAIL ra0 == sp_top - 8`、`FAIL 四次 memras-test 都有报告 期望=4 实际=0`、guest 4×`Segmentation fault`、`make … Error 1`（非零）；`cp` 回写后 md5 与注入前逐位相等 ⇒ `GATE_RC=0`、`136/136`。
- 回归（证据脚本内自跑，均 rc=0）：config-pins 84/84、switch-last 4/4、ra0 22/22、k0 146/146、k2 88/88、k5 149/149、k6 107/107。

**约束核验**
- ABI（`spec/DADAO-21 §3.5`、`contract-abi §2.4` 逐条对上）：`sp_top` 取 `binfmt_elf` 的 `randomize_stack_top(STACK_TOP)`，`PAGE_ALIGN` 后记入 `thread_struct.stack_top`（不硬编码 `TASK_SIZE`）；`arch_setup_arg_pages` 以 `MAP_FIXED_NOREPLACE` 映射 `[sp_top-64K, sp_top)` 可读写，失败则 `stack_top=0` 并让 exec 报错退出（不猜顶）；`setup_arg_pages` 先 `arch_stack_data_top` 下移数据 VMA、`create_init_stack_vma` 再留 `STACK_TOP_INIT_GAP=0x10` ⇒ 数据 ≤ `sp_top-0x10010`；补丁内无复制初始向量的代码；`start_thread` 置 `ra[0]=sp_top-8`（RACNT=0、`[63:54]=0`）并 `put_user(0)` 于 `sp_top-8`，`rb[1]=sp`；fork 继承父帧与 MemRAS VMA、exec 重设。
- 范围：`git diff --name-only` 恰 31 文件；无 `spec/`、`.tao/contracts/`、引擎、RTL 改动；`components/linux/series` 107 行 ↔ 107 个补丁文件一一存在；逐文件比对「私有树单 commit 的 diff」与「按 series 拼接的补丁」⇒ 107/107 键相同、内容全等（仅 1 处 index 行缩写差异）；私有树 `base 7b20d05fd` + 单 commit、`git status` 空。
- 还原：验收前后快照 `git status --porcelain -uall` 均 0 行且 `diff` 一致；注入前/还原后 md5 相等；私有树 status 空。全程未用 `git checkout/restore/stash`、未 `pkill -f`、未写共享源树。
- 遗留：`check-modules`（L2 装共享安装根）、`check-patch-tree` 合并后重放，任务书已声明，不计返工。

**非阻断观察**（留 architect 收尾酌处）：① `fs/exec.c` 的 `arch_stack_data_top()` 调用无架构守卫，非 dadao 配置会缺宏（本仓只配 dadao，暂不触发）；② `fs/exec.c` 末尾 `CONFIG_EXEC_KUNIT_TEST` 内那行 `#include <asm/setup.h>` 冗余；③ `exec_binprm` 新增 `K4 exec:` 打印为 test-only。三者均不动门控/退出码/断言语义。
