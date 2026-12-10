# m20-gem5-014: SE 栈顶 64 KiB MemRAS 与 ra0（随 sp_top 随机化，Vast ABI）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-spec-012`（ABI `DADAO-21 §3.5`，已写）；用户 2026-12-02 裁定
**可并行分片**：否（gem5 单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（gem5 私有树）

## 背景

新 ABI（`spec/DADAO-21 §3.5` / `contract-abi §2.4`）：`sp_top` = 初始栈顶（含栈随机化；ASLR 关闭时 `TASK_SIZE`）；顶端 64 KiB `[sp_top-0x10000, sp_top)` 为 MemRAS；`ra0`：`RACNT=0`、`MRPTR=sp_top-8`、`[63:54]=0`；`sp_top-8` 槽写 0（无效条目）；初始栈数据放在 MemRAS **之下**，`SP` 指向 argc；**不复制**初始向量；**MemRAS 随 `sp_top` 随机化移动**。

`src/arch/dadao/process.cc` 现在单独映射 1 MiB `MemRasBase` 并把 `ra0` 指到其顶端。 这与新 ABI 不一致。

## 目标

1. 删除/替换单独的 `MemRasBase`/`MemRasSize` 映射；按 SE 的 stack 布局：
   - 始终 `sp_top` 顶端 64 KiB 为 MemRAS（`sp_top` 随栈随机化移动）；
   - `ctx.rb[1]` 保持 argc（数据在 MemRAS 之下）；
   - `ctx.ra[0] = (ctx.ra[0] & 0x003F000000000000ULL) | (sp_top - 8)`；
   - 在 `sp_top-8` 写 0（无效条目）；
   - `[sp_top-0x10000, sp_top)` 由专用 MemRAS VMA 覆盖（与栈 VMA 不相交）。
2. SE workload / process 初始化（含 exec/重新加载）同步；删除不再需要的 `MemRasBase` 常量或改为 64 KiB；新增可控的栈随机化（`--stack-randomize`/`--stack-random-seed`，默认关）。
3. 测试：gem5-se 跑一个**深度 >63 的非递归调用链**（或互递归）程序：基线正常、无 `RASOF`；探针确认 MemRAS 写区在 `[sp_top-64K, sp_top)`、argv/env/stack 未被覆盖；`RACNT=0` 的 `ret` 仍得 `RASUF`。
4. 注入：`ra0` 改回 0 ⇒ 深度 >63 用例 `RASOF` 红；栈顶放回 `TASK_SIZE`（ASLR 开启时与随机 MemRAS 重叠/用例红）；`cp`+md5 还原 ⇒ 绿。

## 验收

- **栈随机化（ASLR）**：`sp_top` 随机化时 MemRAS 必须同步移动（`[sp_top-64K, sp_top)`），不是固定 `TASK_SIZE`；ASLR 开/关两种都跑深度 >63 用例，均不得 RASOF，且 MemRAS 不覆盖 argv/env。

- gem5-se 代表性用户态集/深度 >63 用例基线绿、注入红；现有 SE 测试不回归；
- 私有树单 commit（base+1）、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。
- 不改 spec/契约；不改 qemu/linux/chipyard。

## 约束

独立 worktree（分支 `m20-gem5-014`）；私有 gem5 树；`cp`+md5 还原；禁 `pkill -f`，按进程组收尾；号段 `ISS-m20-570`–`579`。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh --full` = **53 checks / 0 failed，rc=0**。ASLR：off `sp_top=0x1000000000000`；on seed1 `0xffffffec0000`、seed2 `0xffffffc50000`（MemRAS base 分别 `0xffffffeb0000` / `0xffffffc40000`）；两种均 depth-80 rc=0、无 RASOF，探针 22/22、23/23。RASUF 探针 rc≠0 且 stderr 含 `raised RASUF`；`check_se_futex.py --skip-leak` 20/20。
**修改文件**：私有 gem5 树 `configs/dadao/se.py`、`src/arch/dadao/process.{cc,hh}`、`src/arch/dadao/se_workload.cc`、`src/sim/Process.py`；导出 `components/gem5/patches/{configs/dadao/se.py,src/arch/dadao/process.cc,src/arch/dadao/process.hh,src/arch/dadao/se_workload.cc,src/sim/Process.py}.patch` + `components/gem5/series`；证据 `gen_probe.py`/`check_probe.py`/`run.sh`。
**验收结果**：私有源树 `HEAD=370c86821308`（base+1，clean；注释 `[63:60]→[63:54]` 修订后 amend，comment-only）；在私有源树上运行 `check_patch_tree.py --source-state` rc=0（109 patches）。注入：`ra0=0` ⇒ depth rc≠0 且含 `RASOF`（检查实测 True）；`stack_base=TaskSize`（ASLR on）⇒ 无断言失败、gem5 正常退出 rc=0，红由探针 `stack-data-below-memras`/`argv0-in-stack-data` 两条 FAIL（21/23）触发（检测 True）；`cp`+md5 还原（`ad62e0aa…`）后 off/on 均回绿。共享树 `check-patch-tree` 仍红（未 replay，权限归主会话）。
**新发现/坑**：① 64 KiB 页下 `roundUp(getStackSize())` 会把栈 VMA 顶抬过随机 `sp_top-64K`，与 MemRAS 重叠触发 `isUnmapped` 断言；改为按 `stack_base-stackLo` 显式定长。② gem5 无原生 ASLR，新增 `--stack-randomize/--stack-random-seed`（默认关）与两个 `Process` 参数；fork/exec 子进程复制该配置。③ `RACNT` 是 `[53:48]`、`[63:54]` 为 SBZ，mask 用 `0x003F000000000000` 并额外断言高 10 位为 0。④ ra0 注入（`ra0=0`）实测为 `RASOF`（与 ISA b5 `MRPTR==0 ⇒ RASOF` 一致），非 SIGSEGV。
**遗留问题**：`src/sim/Process.py` 是通用文件（新增两个 DADAO 专用参数，默认关，其他 ISA 无行为变化）；fork 子进程仍先按自身随机布局 initState、再由 clone 覆盖，ASLR 开启时留下额外映射（既有 clone 架构问题，本任务范围外）。
**复核**：第 1 轮 Accepted（2026-12-03；53/53、注入、独立反例全过）

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 固定 MemRAS 不随 ASLR 移动 | ✅已修 | `stackTop`/`memRasBase` 成员 + `randomizedStackTop()`；`ra0.MRPTR=stackTop-8` | off/seed1/seed2 三组 sp_top，MemRAS base 同步；53/0 |
| 64 KiB 页舍入顶过 `sp_top-64K` 致 VMA 重叠 | ✅已修 | 栈 VMA 改为 `mapRegion(stackLo, stack_base-stackLo)` | seed2 由 assert 红转为 23/23 绿 |
| fork/exec 子进程丢失 ASLR 配置 | ✅已修 | `se_workload.cc` 两处复制 `stackRandomize/stackRandomSeed` | 编译通过；futex/rep 不回归 |
| 通用 `Process.py` 增参数的影响面 | ⏸延后 | 参数默认 `False/0`，其他 ISA/配置无行为变化；改 DADAO workload 需另起结构 | 现有 SE 代表集 20/20 |
| `validateElf` 仍用默认 `StackBase` 做 stack_limit | ❌不修 | 镜像段在低地址，ASLR 仅下移栈；保守检查不影响加载 | 31 例 SE 代表集与探针均绿 |

### 第 1 轮 reviewer 验收（2026-12-03）

**重跑记录**（任务 worktree 仓库根执行，reviewer 独立输出目录；命令均取被检命令自身退出码）
- 运行期证据目录内 `run.sh --full` ⇒ **`53 checks, 0 failed`，rc=0**；关键项：`depth-aslr-off/on1/on2-rc=0`、`inj-ra0-depth-rc-nonzero/inj-ra0-RASOF=True`（stderr `inst.cc:758 panic: … raised RASOF`）、`inj-overlap-not-green/detected=True`、`after-ra0/after-overlap` 全回绿；探针 22/22、23/23；`aslr sp_top: off=0x1000000000000 seed1=0xffffffec0000 seed2=0xffffffc50000`；`check_se_futex.py --skip-leak` 20/20。
- 在**主工作树**执行同一脚本 ⇒ `refusing to run in the main worktree`，**rc=2**（ISS-left-019 拒跑）。
- **独立反例**（reviewer 自选）：`cp` 备份 + md5 `ad62e0aa…` → 把 `randomizedStackTop()` 改为恒返 `TaskSize`（ASLR 开 ⇒ sp_top 不随机）→ `run.sh --baseline` ⇒ **rc=1，28 checks/4 failed**（`aslr-on-sp-top-below-task-size`、`depth-aslr-on1/on2-invariants`、`aslr-sp-top-moves-with-seed`、`aslr-sp-top-seed1-not-task-size`）→ `cp` 还原 + md5 相等、私有树 clean → `run.sh --baseline` ⇒ **rc=0，28 checks/0 failed**。
- `check_patch_tree.py` **rc=0**（gem5 109 patches，12 套 473 OK）；`--source-state` **rc=0**（`HEAD=1f0131a8b842 count=1 clean=True expected=1`，base+1）；`make_patch.py gem5` **rc=0** `0 written, 109 unchanged`（110 个 md5 前后全等 ⇒ 导出幂等）；`make check-knowledge-refs` **rc=0 PASS**、`check-no-residue` rc=0、`check-component-changelog` rc=0。
- 快照对账：验收前后 `git status -uall` 均恰 7 项（5 份 gem5 补丁 + `series` + 本任务书，无暂存）；5 份补丁与 `series` md5 与开工逐一相同；`ps` 无残留 gem5/run.sh 进程。

**约束核验**：`sp_top` = SE 初始栈顶（ASLR 关 = `TASK_SIZE`、开则随机，两态互异/稳定）✓；1 MiB `MemRasBase` 独立映射已删，顶端 64 KiB 专用 MemRAS VMA 与栈 VMA 不相交、随 `sp_top` 移动 ✓；`SP` 指向 argc、栈数据在 MemRAS 之下、无第二份向量 ✓；depth-80 两态无 `RASOF`，溢出槽/argv/env 未被覆盖（`memras-nonzero-words=17`、`stack-magic-survives`、`argv0-in-stack-data`）✓；`RACNT=0` 的 `ret` ⇒ `RASUF` ✓；范围仅 gem5 补丁/`series`/任务书，无 stack-protector 残留，spec/契约/qemu/linux/RTL 未动 ✓；无 `pkill`、未提交 git ✓。

**finding（非阻断，收尾处置）**：① 完成区「验收结果」overlap 注入写「`isUnmapped` 断言失败、rc≠0」，与 reviewer 实跑不符——实际无断言、gem5 正常退出（`GEM5_EXIT_CAUSE=…ApplicationExit`，rc=0），红由探针 `stack-data-below-memras`/`argv0-in-stack-data` 两条 FAIL（21/23）触发，脚本判据 `rc≠0 || crc≠0` 由 `crc≠0` 成立；请改为「探针 21/23 红」。② `components/gem5/changelog.md` 缺本任务条目（Process-01 §10「模块 = gem5」命中），须与改动同批提交补一条。③ `process.cc` 注释「zero [63:60]」应为 `[63:54]`（mask 本身正确）。④ ra0 注入实测为 `RASOF`（与任务书目标 4 一致；提示口径 SIGSEGV 与 ISA b5「MRPTR==0 ⇒ RASOF」不符，不作缺陷）。

**判决：Accepted** —— 验收命令块在 reviewer 自己的重跑下全部通过、硬约束无违反；上述 finding 由 architect 收尾处置。
