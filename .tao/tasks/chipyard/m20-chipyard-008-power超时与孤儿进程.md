# m20-chipyard-008: chipyard Vast arch-power-001/002 超时与孤儿进程

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-chipyard-007`（Vast 固件 80B 漂移先回灌，power 载体启动/判定才有可信前提）
**可并行分片**：否（chipyard 组件单写者）
**预估**：4–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
