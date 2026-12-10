# m20-qemu-008: linux-user 初始 SP 下移 64 KiB 与 MemRAS/ra0（Vast ABI）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-spec-012`（ABI `DADAO-21 §3.5`，已写）；用户 2026-12-02 裁定
**可并行分片**：否（qemu 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（qemu 私有树）

## 背景

新 ABI（`spec/DADAO-21 §3.5` / `contract-abi §2.4`）：`sp_top` = 初始栈顶（含栈随机化；ASLR 关闭时 `TASK_SIZE`）；顶端 64 KiB `[sp_top-0x10000, sp_top)` 为 MemRAS；`ra0`：`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`；`sp_top-8` 槽写 0（无效条目）；初始栈数据放在 MemRAS **之下**，`SP` 指向 argc；**不复制**初始向量；**MemRAS 随 `sp_top` 随机化移动**。

`linux-user/dadao/cpu_loop.c` 现在**单独 `target_mmap` 1 MiB** 并把 `MRPTR` 指到其顶端。 这与新 ABI 不一致。

## 目标

1. 删除单独的 1 MiB MemRAS 映射；改为：
   - 初始栈数据放在 `sp_top-0x10000` 之下；
   - `env->rb[1]` 保持 argc（数据已在 MemRAS 之下）；
   - `env->ra[0] = (env->ra[0] & 0x003F000000000000ULL) | (sp_top - 8)`；
   - 在 `sp_top-8` 写 0（big-endian 无效条目）；
   - 确认 `[sp_top-0x10000, sp_top)` 在 QEMU 的 guest stack 映射内（`setup_arg_pages` 等价路径）；若不在，扩 stack VMA 或按 ABI 显式映射，不得落未映射页。
2. exec/`PT_INTERP` 重定位路径（`elfload.c` 里 re-point `ra0` 的地方）同步新规则；删除不再需要的 `DADAO_MEMRAS_SIZE` 或改为 64 KiB 常量。
3. 测试：qemu-user 跑一个**深度 >63 的非递归调用链**（或互递归）程序：基线应正常完成、无 `RASOF`；用探针/内存检查确认 MemRAS 写在 `[sp_top-64K, sp_top)`，argv/env/stack 数据未被覆盖；`RACNT=0` 的 `ret` 仍得 `RASUF`。
4. 注入：把 `ra0` 改回 0（不启用 MemRAS）⇒ 深度 >63 用例 `RASOF` 红；把 MemRAS 固定回 `TASK_SIZE` 而不随 `sp_top`（ASLR 开启时与栈重叠）⇒ 用例红；`cp`+md5 还原 ⇒ 绿。

## 验收

- **栈随机化（ASLR）**：`sp_top` 随机化时 MemRAS 必须同步移动（`[sp_top-64K, sp_top)`），不是固定 `TASK_SIZE`；ASLR 开/关两种都跑深度 >63 用例，均不得 RASOF，且 MemRAS 不覆盖 argv/env。

- `tests/ee-user`/相关 qemu-user 必跑；深度 >63 用例基线绿、注入红；
- 现有 qemu-user 测试不回归（至少 `check-syscall-abi`、代表性用户态集）；
- 私有树单 commit（base+1）、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 不改 spec/契约；不改 gem5/linux/chipyard。

## 约束

独立 worktree（分支 `m20-qemu-008`）；私有 qemu 树；`cp`+md5 还原；禁 `pkill -f`，按进程组收尾；号段 `ISS-m20-560`–`569`。

## 完成区

**测试结果**：全绿。运行期证据目录 `run.sh` 67 项检查全 PASS（ASLR 开 3 次 + 关 2 次、2 组注入→红→`cp`+md5 还原→绿）；`user_mode_smoke` 94/94；libc-test 代表集 5/5（其驱动带 `-R 4G`）；`check-syscall-abi` rc=0。
**修改文件**：`components/qemu/patches/linux-user/{elfload.c（新）,qemu.h}`、`components/qemu/patches/linux-user/dadao/{cpu_loop.c,target_mman.h}`、`components/qemu/series`（69→70）、`components/qemu/changelog.md`、本任务书；私有 qemu 树 base+1 单 commit，已 `make_patch` 导出（`--source-state` OK）。
**验收结果**：
- **ASLR 开**：3 次 `sp_top` = `0x1c10a550000` / `0x1fadac80000` / `0x1d081a50000`（互异），每次 `ra0.MRPTR = sp_top-8`；**ASLR 关**（`setarch -R`）：两次均 `sp_top = 0x20000000000 = TASK_SIZE` 且稳定。
- **深度 80**：开/关均 rc=0，16 项断言 `1111111111111111`（`SP`=argc 且 < `sp_top-64K`；`sp_top-8` 哨兵=0；17 个溢出槽在 `[sp_top-64K, sp_top)`；argv/env 512B 快照不变；链后 RACNT/MRPTR 复原）。
- `RACNT=0` 的 `ret`：SIGSEGV（`RASUF`，无 NOFAULT）；把 `sp_top-8` 写有效条目 `{1,landing}` 后同一条 ret 落到 landing（`POP-OK`）。
- 注入 A（`ra0=0`）：80 链在第 64 层 SIGSEGV、仅 CHAIN-TRY（rc=139）⇒ 红。注入 B（MemRAS 固定 `TASK_SIZE`）：ASLR 开 3 次观测 `sp_top` 恒 `0x20000000000`（不随 ASLR）⇒ 红；还原后 3 次互异 ⇒ 绿。
- 不回归：`user_mode_smoke` 94/94；libc-test 5/5（含 `-R 4G`）；`check-syscall-abi` rc=0。`check-patch-tree` 任务分支 KNOWN-RED：仅 ⑥⑨ 差本次 4 个文件（共享树未合并）。
**复核**：第 1 轮 Accepted（2026-12-03；ASLR 开/关、深度 80、RASUF、注入 A/B/C 全过）
**新发现/坑**：
1. linux-user `-R`（libc-test 驱动用 `-R 4G`）小于 `TASK_SIZE` 时，`sp_top` 须以 `guest_addr_max+1` 为顶、随机窗口按剩余空间截断，否则栈落 VA 外（`mmap stack: Cannot allocate memory`）；已修（`-R 4G` 下 3 次 sp_top 互异、16/16）。
2. 任务书所述「`elfload.c` 里 re-point ra0」在本树不存在：ra0 只在 `init_main_thread` 初始化。
3. `clone` 线程继承父 MRPTR ⇒ 共享 MemRAS（旧 1 MiB 实现同样如此），真实内核应每线程一套。
4. 构建命令：首次传绝对 `DADAO_SOURCE_ROOT` ⇒ configure 拼接失败（rc=2）；改相对源根重建 rc=0（重试 1 次）。
**遗留问题**：无未完成项；`check-patch-tree` ⑥⑨ 待合并后回绿（非本件缺陷）。

## 审阅记录

### 第 1 轮 engineer 自审

逐行复核 `setup_arg_pages`/`dadao_initial_stack_top`/`init_main_thread`、探针与驱动；判决：可交付。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 MemRAS 固定 `TASK_SIZE`，未随栈随机化 | ✅已修 | `setup_arg_pages` 计算 `sp_top` 存入 `struct image_info.stack_top`；`init_main_thread` 用 `sp_top-8`/`sp_top-64K` | ASLR 开 3 次 sp_top 互异，16/16 |
| F2 `-R 4G` 小于 `TASK_SIZE` 时栈落 VA 外 | ✅已修 | 以 `guest_addr_max+1` 为顶，随机窗口按 `top-need` 截断 | `-R 4G` 3 次 16/16；libc-test 5/5 |
| F3 无 `-R` 时 `guest_addr_max=~0` 被当 cap（sp_top=0） | ✅已修 | 仅 `guest_addr_max != -1` 时取 cap | 94/94 smoke；libc 5/5 |
| F4 上一轮“复制初始向量”被否决 | ✅已修 | 删除复制与 SP 下移；SP=argc，数据在 MemRAS 之下 | 94/94；探针 c5/c6/c15 |
| F5 误加的 `-fstack-protector-strong` 用例 | ✅已修 | 未纳入 `run.sh`，探针源码已删除 | `ls` 无残留；run.sh 无该项 |
| F6 注入可能“空注入”假红 | ✅已修 | `run.sh` 断言注入后源 md5 变化 | A `58ea…`、B 变化均 PASS |
| F7 哨兵是否真被读取（整页为 0 时易假绿） | ✅已修 | v 模式在 `sp_top-8` 写有效条目，同一条 ret 必须落到 landing | `POP-OK`（基线 `RASUF-TRY`+SIGSEGV） |
| F8 `check-patch-tree` 红 | ❌不修（非本件缺陷） | 共享树只由合并侧写（Process-01 §7.1） | 共享树未动；合并后 `replay_source.sh` 回绿 |
| F9 `clone` 共享 MRPTR | ❌不修（独立 issue） | 记录，真实内核应每线程一套 | 旧 1 MiB 实现同缺陷，非本件回归 |

### 第 1 轮 reviewer 验收

**重跑**（仓库根、相对路径；证据脚本 = 运行期证据目录内 `run.sh`）：
- `bash 运行期证据目录/run.sh` ⇒ `run.sh: PASS`、`EXIT=0`、**67 PASS / 0 FAIL**：ASLR 开 3 次 sp_top 互异 `0x1c384460000/0x1c8882d0000/0x1c9eb880000`、关 2 次 `0x20000000000` 稳定；深度 80 `CHAIN-TRY|CHAIN-OK|`；`RACNT=0` ret rc=139 `RASUF-TRY`、写有效条目后 `POP-OK|`；注入 A rc=139 且仅 `CHAIN-TRY|`、注入 B 3 次 sp_top 恒 `0x20000000000`、两次 `cp`+md5 还原（`ba3e0988…`）后回绿；`user_mode_smoke` 94/94、libc 5/5、`check-syscall-abi` rc=0、`--source-state qemu` OK、`make_patch` 重导出幂等。
- 主工作树执行同脚本 ⇒ `refusing to run in the main worktree`，rc=**2**。
- `-R 4G` 3 次 ⇒ rc=0、`1111111111111111`、sp_top `0xbf630000/0xef5b0000/0x26dc0000`（互异、≤4G、SP<sp_top-64K）；`check-syscall-abi` 另跑 rc=0（86/86）。
- `make check-patch-tree` ⇒ rc=2、**8 problem = ⑥⑨ × 本次 4 文件**（`linux-user/elfload.c`、`linux-user/dadao/{cpu_loop.c,target_mman.h}`、`linux-user/qemu.h`），共享树未合并的已知红，与完成区声明一致。
- **独立反例（注入 C，自选）**：`env->rb[1] = info->start_stack` → `info->stack_top`（SP 不指 argc）⇒ 重建后探针 deep `RC=139` 红；`cp`+md5 还原（与 good 同 `ba3e0988…`）⇒ 重建 rc=0、16 项 `1111111111111111`、私有树 `git status` 空。

**约束核验**：布局/ASLR/深度 80/RASUF/POP 逐条见上；变更集 = 未提交 7 文件（qemu 补丁 4 + `series` + `changelog` + 本任务书），`master..HEAD`=0（未提交）、无 spec/契约改动；私有树 base+1（`rev-list --count` = 1）、`series` 70、无 stack-protector 残留、无 `pkill`；验收前后 `git status` 快照与 7 文件 md5 逐行一致（`STATUS_SAME`/`MD5_SAME`）——全部守住。

**判决：Accepted**（工程师达标；终审在架构师）。
