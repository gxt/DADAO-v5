# m20-chipyard-008: chipyard Vast arch-power-001/002 超时与孤儿进程

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-007`（Vast 固件 80B 漂移先回灌，power 载体启动/判定才有可信前提）
**可并行分片**：否（chipyard 组件单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（载体窗口 + runner；重跑在节点）

## 背景

chipyard Vast `arch-power-001/002` 180 s 超时（rc=-2），`sim.log` 仅 `[WumingSemi] init` 一行，且超时后 verilator 子进程未被杀净（孤儿 99.9% CPU 常驻）。需缩小 power 载体窗口/提高超时，并确认 runner 超时能杀净子进程。

## 范围（逐个失败例）

1. `ISS-m20-157`：chipyard Vast `arch-power-001/002` 180 s 超时（rc=-2），`sim.log` 仅 `[WumingSemi] init`；全量 arch 2396 s 中 360 s 是这两例；超时后 2 个 verilator 孤儿 sim 99.9% CPU 常驻 >1 h（主会话已清理）。现码证据：`tests/arch/power/**` 载体窗口 + `tests/arch/common/platform.py`/`runlimit.py` 超时与杀子进程路径。

## 验收

1. `ISS-m20-157`：缩小 power 载体窗口或修正装载路径，使 `arch-power-001/002` 在 chipyard Vast 上 180 s 内完成并产出签名（PASS）；若确需提高超时，须说明该例实际耗时的现场实测依据（不是拍脑袋）。
2. 超时后 runner 能**杀净** verilator 子进程（组杀/`setsid`+`killpg`），收尾校验无孤儿 sim 残留（贴 `ps` 证据，无 99.9% CPU 常驻）。注意与 `ISS-m20-050`（driver 超时不杀子进程，不在本批清单）同形，若其已修则复用其组杀，否则本册自实现并登记。
3. 注入：回退旧窗口/装载 ⇒ 180 s 超时复现 + 孤儿进程复现；`cp`+md5 还原 ⇒ 回绿且无孤儿（贴真实 rc）。
4. 范围对账：改动仅限 `tests/arch/power/**`、`tests/arch/common/platform.py`/`runlimit.py`（如需）与本任务书；若触及 `components/chipyard/patches/**`（载体窗口属固件侧），合入时按 Process-01 重放重建。

## 约束

独立 worktree（分支 `m20-chipyard-008`）；不提交 git；不改 `spec/`/契约；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`；节点重跑前查 `make check-disk` 与负载。

## 完成区

**测试结果**：`run.sh` 默认段 **29/29 PASS**；`--inject` 段 **50/50 PASS**（均 rc=0；真实输出见运行期证据目录 `log/` 下的分段日志（A/B/C/D 段））。
**修改文件**：`tests/arch/power/gen_power_rtl.py`（RTL 固定地址覆盖）、`tests/arch/power/check_power_rtl.py`（selfcheck 覆盖断言 + 进程组 guard）、`tests/arch/power/power_vast.py`（cg4/cg5 改 rc3）、本任务书。未触及 `components/chipyard/patches/**`。
**验收结果**：
- **超时根因**：RTL 探针经 `inst_test.inc`→`machine-tiny.inc` 取 `TEST_BUF/TEST_EXITB = 0xffffff_…`（Tiny RAM 别名），在 Vast 实际落在 cfx 内部空间 ⇒ 每次 `__REC` 都 CFXMEM、固件 hmon 弹回同一 IP，死循环（实测 60 s / 140k cycle 仍在 `excp` 循环，`sim.log` 无签名）。改为 `HMON_BASE+0x1000` / `+0x30`（同 `cache_rtl.S`/`cfx5_regs.S`），selfcheck 增布局断言。
- **回绿**：私有 Vast sim（含 009/010，md5 `5d0f8d59…`）上 `run_arch --platforms chipyard --timeout 180`：`arch-power-001` **76 s / 39 槽 PASS**、`arch-power-002` **72 s / 3 槽 PASS**（均 rc=0；180 s 无需提高）。
- **槽 3 根因**：`power_vast.py` 仍按旧 §3.5 读 `cg4 rc2`（现值 = prev intr mask，全 1）；新布局 cause_ip 在 `rc3`、故障出口在 `cg5 rc3`。改后 QEMU/gem5/RTL 两例均 PASS（B2 段 6/6）。
- **孤儿**：`platform._collect` 的 `start_new_session`+`killpg`（ISS-050 已修）在 `--timeout 10` 下 rc=-2 且 `ps` 无残留（C 段）；驱动被外层 SIGTERM 时原会孤儿（注入复现：PPID=1、99.9% CPU），新增 `_guard_process_group`（`setpgrp`+`killpg`，SIGTERM/INT/HUP；非组长则不装，避免误伤调用者组）后同一终止无残留（D16/D17）。
- **注入**：回退布局 3 处 + guard ⇒ selfcheck 红（4 条缺覆盖）、外部 180 s timeout rc=124、无签名、CFXMEM 循环、verilator 孤儿（PPID=1、99.9% CPU）；`cp`+md5 还原 ⇒ selfcheck 绿、15 s SIGTERM 无孤儿、180 s 全跑 PASS 312 B。
**新发现/坑**：① RTL 探针必须覆盖 `TEST_BUF/TEST_EXITB`（Tiny/Vast 别名不同，其它 RTL carrier 已覆盖）；② 发现**本任务之外**的 2 个 verilator 孤儿（`m20-testcases-042` 目录，PID 2206257/2262523，PPID=1、99.9% CPU、已 30.7 h），不属本任务进程组、未杀，请主会话处置（建议记 `ISS-m20-113`）；③ 私有 Vast 构建约 9 min（JOBS=32）；④ 本例真实耗时 ~72–76 s，180 s 预算充足。
**遗留问题**：无。可关闭 `ISS-m20-157`（本册）与 `ISS-m20-303`（chipyard 腿）。
**复核**：第 1 轮 Accepted（2026-12-02；1 条非阻断已改）。私有 Vast sim 的 009/010 组合只作补充证据，不替代 010 独立复核。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 RTL 探针沿用 Tiny 的 `TEST_BUF/TEST_EXITB`，Vast 上 CFXMEM 死循环 | ✅已修 | `gen_power_rtl._rtl_vast_layout()` 覆盖为 `HMON_BASE+0x1000/+0x30`（4 个 render 出口） | 修复前 60 s/140k cycle 仍在 `excp`；修复后 76 s 出 39 槽 |
| F2 `power_vast` 仍读旧 §3.5 的 `cg4 rc2`/`cg5 rc2` | ✅已修 | cause_ip 读 `cg4 rc3`、故障出口写 `cg5 rc3` | QEMU/gem5 两例 PASS（B2），RTL 槽 3=1 |
| F3 驱动被外层 SIGTERM 时 verilator 成孤儿 | ✅已修 | `check_power_rtl._guard_process_group()`：`setpgrp` + `killpg`（SIGTERM/INT/HUP）；非组长不装 | 注入态孤儿 PPID=1/99.9%，还原后 15 s SIGTERM 无残留（D9–D17） |
| F4 `ps` 默认截断 + `.work` 符号链接导致残留检查假绿 | ✅已修 | `leftover_lines` 用 `ps -ww`；`EV` 用 `realpath -m` 归一 | 注入态 1 个孤儿被检出并回收（D9/D12） |
| F5 `timeout` + guard 的退出码是 137（组 SIGKILL）而非 124 | ✅已修（测试口径） | D16 接受 124/137 | 还原后 D16 actual=137、D17 无残留 |
| F6 注入段未开 `+verbose`，看不到 CFXMEM 循环 | ✅已修 | 注入运行加 `DADAO_CHIPYARD_VERBOSE=1` | D7 actual=1（`excp cause=…2`） |

#### 第 1 轮 reviewer 验收

**重跑（均本人执行，判据取本人输出 + 退出码）**：
- 仓库根执行运行期证据目录内的 `run.sh`（主工作树）⇒ `refusing to run in the main worktree`，rc=2（ISS-left-019 仓库根判据生效）；同脚本在任务 worktree ⇒ 可执行。
- `bash <运行期证据目录>/run.sh --inject` ⇒ `run.sh: PASS (50 passed, 0 failed)`，rc=0，real 7m53s：默认段 A6+B14+B2 6+C3 = **29/29**、D 段 **21/21**；`arch-power-001` **76 s / 39 槽 / 312 B**、`arch-power-002` **72 s / 3 槽 / 24 B**（180 s 未提高）；B2 `qemu=PASS,gem5=PASS` 两例；C `--timeout 10` ⇒ `FAIL rc=-2` 且无残留；D4 外层 180 s rc=124、D7 CFXMEM 循环、D9–D11 孤儿 `PPID=1 / 99.9%`、D13/D14 还原 md5 相等、D16 rc=137、D17/D21 无残留、D18–D20 rc=0/312 B。
- `ONLY=A` ⇒ `PASS (6 passed, 0 failed)` rc=0（两次注入还原后复跑均绿）。
**reviewer 独立反例（非脚本 D 段）**：`cp` 备份后把 `gen_power_rtl.py` 3 处 `] + _rtl_vast_layout() + [` 退回 `[]` ⇒ `ONLY=A` ⇒ `FAIL (3 passed, 3 failed)` rc=1（selfcheck 4 条「缺 RTL 固定地址覆盖」、A3/A4 actual=0）；`cp` 还原、md5 `8fda4e19…` 相等 ⇒ 回绿 rc=0。另关 guard 后外层 `timeout 12` ⇒ 驱动 rc=124、`ps` 见孤儿 `PPID=1、100% CPU`，按其 pgid `kill -9 -<pgid>`（未用 `pkill -f`）⇒ `NONE`；装 guard 后同一外层 SIGTERM ⇒ rc=137、`ps` 无残留，全机该 sim 二进制 0 进程。
**根因核验**：`HMON_BASE=0x0fff00000000` ⇒ `+0x1000/+0x30 = 0x0fff00001000/0x0fff00000030`，与 `cache_rtl.S`、`cfx5_regs.S` 的固定地址逐字一致；`inst_test.inc` 确取 `machine-tiny.inc` 的 `RAM_BASE=0xffffff000000`。`power_vast.py` 的 `cg4 rc3 = cause_ip`、`cg5 rc3 = escape ip` 与 `spec/DADAO-12` §3.5/§3.6 及 changelog「rc2/rc3 互换」、§5.2 步骤 4（rc2=前模式 mask、rc3=触发指令地址）逐条相符。
**约束核验**：`git status --porcelain -uall` 仅 4 文件（3 py + 任务书），`components/ spec/ .tao/contracts/` 空、未动 `WumingFP`、未综合；分支无新提交、未提交 git；`m21-chipyard-009` 在其自身 worktree 改 `WumingFP.scala.patch`，与本册零交集；证据脚本无 `pkill`、按进程组收尾；私有 Vast sim md5 `5d0f8d5994840db04aa39e86ff7f0969`，私有源树 `dc6f577`（base+1、clean）含 009 `space1` 接线与 010 §5.2 step4 快照 ⇒ power 通过只作 009/010 组合态补充证据，不替代 010 独立复核。
**判决：Accepted**。非阻断 finding：完成区称「真实输出见运行期证据目录的 `run-final.log`」，该文件不存在（实际是运行期证据目录内 `log/` 下的分段日志），请 architect 收尾时改措辞。
