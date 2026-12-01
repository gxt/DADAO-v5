# m20-linux-009: mode-switch 首因（用户 IP 以 supv 运行）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-008`（wedge 定位会先厘清 supv 通道；086 是 110 `die mode=2` 的候选首因，二者共享异常入口路径）
**可并行分片**：否（linux 组件单写者；与 008 同源树，串行）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 linux 源树）

## 背景

`m20-linux-007` 已把「用户 IP 以 supv 运行」从静默自陷改成具名停机（`die mode=2 code=0xef`），但 mode-switch 本身未修。这是退出意图类 mode-switch 缺陷的首因，也是 `ISS-m20-110`（die mode=2 code=0x82）的候选根源。

## 范围（逐个失败例）

1. `ISS-m20-086`：用户 IP 以 supv 运行（`PREVM=2` + 用户 SP，退出意图类 mode-switch 缺陷）；`m20-linux-007` 只把「静默入口自陷」改成「具名停机」（trap.S `.Lsupv_emergency_frame` 应急帧 + traps.c `dadao_dump_and_exit("supv entry frame off the kernel stack")`），mode-switch 本身未修。证据：`k4_stack_probe S7` 命中「SP 在内核栈之外」分支（`die mode=2 code=0xef`）。现码证据：`components/linux/patches/arch/dadao/kernel/{trap.S,traps.c}.patch` 应急帧路径。

## 验收

1. 定位恢复寄存器文件后 `escape cfx_umon` / `dadao_umon_enter` 的退出意图路径，修复用户态返回时的模式切换（用户 IP 不再以 supv 运行）。
2. 修后该场景不再具名停机、不再复现原静默死锁；`k4_stack_probe S7` 及新增的 mode-switch 探针 PASS。
3. 若与 `ISS-m20-110`（die mode=2 code=0x82）同根，说明并验证 110 的 die 随之消解；若不同根，明确二者边界（禁互相掩盖）。
4. 注入：还原 mode-switch 修复 ⇒ 具名停机/静默死锁复现；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
5. 范围对账：改动仅限 `components/linux/patches/arch/dadao/kernel/**` 与本任务书；合入时 `replay_source.sh linux` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-linux-009`）；不提交 git；不改 `spec/`/契约/其它引擎；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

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
