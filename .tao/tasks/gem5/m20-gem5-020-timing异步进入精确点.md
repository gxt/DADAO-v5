# m20-gem5-020: gem5 timing 异步进入未在 `jump` 目标边界命中（ISS-m20-701）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-060`（证据来源：timing 5/5 FAIL、atomic 11/11 PASS、QEMU 32 槽 PASS）
**可并行分片**：否（`components/gem5` + `.work/source/gem5` 单写者；与其它 gem5 任务串行/stacked）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**关联 issue**：ISS-m20-701（P2，open，M20）
**执行环境**：本地（私有 gem5 树；DADAO 实跑 + trace 对比）

## 背景（ISS-m20-701）

gem5 `--cpu-type timing` 下异步进入未在 `arch-hart-003` 的 `jump` 目标边界命中。已核实事实（全部真实证据，来源 `m20-testcases-060` 第 1 轮复核）：

- 复现：`make check-arch-smoke-gem5`（原代表例 hart-003）→ `arch-hart-003` 在 timing 下 **5/5 复现 FAIL**：`jump` 精确点搜索 64 次 cycle 偏移全落空，slot26=`0xBAD00002`（载体 `jump_fail` 的 64 次上限标记）、slot27–31=`0xDEADBEEF` 未写、slot0–25 全过。
- 同一 case：**QEMU PASS**（32 槽）、**gem5 atomic PASS**（11/11）⇒ 非用例/驱动问题，是 **timing 侧行为差异**。
- 载体：`tests/arch/hart/cfx15_xcut.S`（S2 异步跨切面：user 产生事件 → 异步进入 cfx_hart/supv 单向量 → handler ack 后用硬件捕获的出口意图返回 user；另测双掩码与 jump 精确点/不重放）。
- 判据：`tests/arch/hart/check_cfx15_xcut.py`（`jump hit: cause_ip = jump target`、`prev_run_mode = user`、`src_frame/src_pending = TIMER bit`、`jump target executed exactly once`、`jump return: umon mask restored whole-word`）。
- gem5 DADAO 侧文件：`components/gem5/patches/src/arch/dadao/`（`DadaoCPU.py.patch`、`DadaoFsCPU.py.patch`、`DadaoInterrupts.py.patch`、`DadaoISA.py.patch`、`decoder.{cc,hh}.patch` 等）；timing 走 gem5 `TimingSimpleCPU` 类路径（DADAO 派生）。
- 当前规避：`check-arch-smoke-gem5` 代表例已改为 `arch-hart-004`（`m20-testcases-060` 落地）；`arch-hart-003` 暂无 `smoke_platforms`。

## 目标

1. **定位根因**：timing 下 TIMER 中断投递时刻与 `jump` 目标边界的关系——是延迟一拍、提前一拍，还是 `initiateAcc`/`completeAcc` 的 commit 点与 QEMU 不同；用 `-d cpu` / 现有 trace 通道对比 atomic vs timing 的 `cause_ip` 与目标首条指令执行次数。
2. **修复**：按根因改 gem5 DADAO 侧（事件投递/中断采样点/timing 下边界判定），**不改用例、不改判据、不改 QEMU/RTL**。
3. **回归**：`arch-hart-003` timing 下 32 槽全 PASS；atomic 保持 11/11；`arch-hart-004` 仍 PASS；`check-arch-smoke-gem5` 全绿；`check-arch-smoke`（QEMU）与 `check-arch-smoke-chipyard` 不回归。
4. **代表性**：修复后把 `arch-hart-003` 加回 gem5 代表集（与 004 并存或二选一，按耗时决定并写明依据）。

## 范围

1. **定位根因**（第 1 步，产出结论落完成区「根因」）：复现 timing FAIL → 对比 atomic/timing 的 `cause_ip`、`jump` 目标首条指令执行次数、TIMER 中断投递与精确点采样的相对拍序；落到具体 gem5 DADAO 侧文件/类路径（事件投递、中断采样点、`initiateAcc`/`completeAcc` commit 语义）。
2. **修复**（第 2 步，仅动 `components/gem5/patches/**` 与私有 gem5 树）：按根因改；**禁改** `tests/arch/**` 用例与判据、`spec/`、`.tao/contracts/`、QEMU/RTL、任何版本号。
3. **回归**（第 3 步）：`arch-hart-003`（timing 32 槽）+ `arch-hart-004` + `arch-ptw-002` 在 gem5 timing 全 PASS；`arch-hart-003` atomic 11/11；`check-arch-smoke`（QEMU 11 例）、`check-arch-smoke-gem5`、`check-arch-smoke-chipyard` 均 rc=0。
4. **代表性**（第 4 步）：改 `tests/arch.yaml` 把 `arch-hart-003` 加回 gem5 `smoke_platforms`（与 `arch-hart-004` 并存或二选一，按耗时实测决定并写明依据）；同步 `tests/arch/PLAN.md §11`。

## 验收标准

1. `ISS-m20-701` 关闭依据（证据 `run.sh`）：含注入——回退修复 ⇒ 复现 `arch-hart-003` timing slot26=`0xBAD00002`；`cp`+md5 还原 ⇒ 回绿（禁 git 还原）。
2. `make check-arch-smoke-gem5` rc=0（含 `arch-hart-003` timing 32 槽 PASS，真实 verdict/槽数/墙钟）。
3. `arch-hart-003` atomic 11/11、`arch-hart-004` 仍 PASS；`make check-arch-smoke`（QEMU 11 例）、`make check-arch-smoke-chipyard` rc=0 不回归。
4. `make check-patch-tree` rc=0（当前 486/0，改动后按新补丁数核对）；`python3 tools/infra/check_issues.py` rc=0。
5. 不改 spec/契约/版本号；`spec/`、`contracts/`、QEMU/RTL 零改动；完成区 ≤30 行、无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`；禁 `pkill -f`。

## 约束

独立 worktree（分支 `m20-gem5-020`）；只改 `components/gem5/patches/**`（+ 第 4 步 `tests/arch.yaml` / `tests/arch/PLAN.md` / 本任务书）；私有 gem5 树 apply/导出/构建，共享树只读；`cp`+md5 还原，禁 git 还原；任务树 `.work`/`.dadao` 必须主工作树软链；主工作树执行证据脚本须拒绝（rc=2）；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
