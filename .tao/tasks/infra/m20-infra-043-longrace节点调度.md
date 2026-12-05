# m20-infra-043: longrace 节点调度（Vivado 感知 slot + 全局工作队列 work-stealing）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-042`（longrace 重建：成员级 timeout 倍数 3、预构建表、marathon 集合；本任务在其产物 `tools/testcases/longrace.py` 之上**只加调度层**，不重复其逻辑）
**可并行分片**：否（原因：调度器模块 + `longrace.py` 接入 + 报告 schema 同属一条编排链，共享同一全局队列与报告状态，无法切不相交文件集）
**预估**：6–8 h（节点探测/动态 slot 与全局队列 ~2.5 h、`longrace.py` 接入 `--scheduler` ~1.5 h、报告字段 ~1 h、注入与门控/证据 `run.sh` 收口 ~1.5 h，加余量；同类 longrace/跑批任务近 5 件实测中位数）
**档位**：大改（跨新调度模块 + `longrace.py` 接入 + 报告 schema，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（调度器开发 + 单机 fake 节点注入模拟；真实多节点分发经 `tools/infra/remote.py` 或现有远端机制）

## 背景

`longrace.py`（`m20-infra-042` 产物，`make longrace` 的实现，尚未合入 master）当前是「全量回归成员集」的顺序/单机编排器：按成员设超时、无全局预算之外的**跨节点并发**调度。本任务在其上新增**节点调度层**：把 longrace 成员（或其内可并行的 case/单元格）分发到多台评测节点，按节点动态 slot 做负载均衡，并感知 Vivado 占用自动缩/扩容。

用户要求（2026-12-05，逐条落）：

1. **节点间负载均衡**：用**全局工作队列 + 完成即取（work-stealing）**，不用静态分片；节点权重 = 当前 slot 数。
2. **避免「一个节点只跑一个长用例」**：长片先发但每片 ≤10 例；某节点只剩 1 个在跑且队列非空时，优先补短任务（长+短并存）。
3. **Vivado 优先**：三个有 Vivado 的节点（`server207`、`server208`、`zzx202`）——
   - 检测到 `vivado` 进程 ⇒ slot = `floor(cores × 1/4)`（64→16、40→10、16→4）；
   - 无 `vivado` ⇒ slot = `floor(cores × 3/4)`（64→48、40→30、16→12）；
   - 每 60 s 重查：出现 ⇒ 缩容（不派新任务，等在跑的自然结束）；退出 ⇒ 扩容。
   - 检测必须精确（进程名/cmdline，不用宽泛 `pkill -f`）。
4. 报告记录：每节点 slot 数（含 Vivado 状态）、峰值并发、队列深度、最长单任务剩余时间。

已核实事实（现码证据，勿重复查证）：

- **节点清单**（`tools/testcases/l3_run.py` `DEFAULT_HOSTS`，核数来自节点台账）：`tao-clab` 64（主控，local，不参与评测）、`server207` 64、`server208` 64、`ics150/160/170/180` 各 40、`zzx202` 16；传输 `local`/`ssh`。`parse_hosts` 解析 `name[:local|ssh][@cores]`，`weight = cores * 3 // 4`（现静态权重 = 无 Vivado 的 slot）。
- **Vivado 安装**：`zzx202`、`server207`、`server208`（`/tools/Xilinx/2025.1/`）；其余节点无 Vivado。
- **现有并发规则**：`--jobs` = cores×3/4（64→48、40→30、16→12），与「无 Vivado」slot 一致（l3_run.py 头注释与 `parse_hosts` 均如此）。
- **远端机制**：`tools/infra/remote.py` 提供 `status`/`preflight`/`run`/`collect` 四个子命令（`ssh -o BatchMode=yes`，`--local` 免 ssh 自测），`run` = 对每个节点跑同一条命令、落 `.work/log/infra/<task-id>/remote/<host>.log`；节点清单无内置，取 `--hosts` 或 `DADAO_NODES`。`l3_run.py` 的 `dispatch()` 用 `ThreadPoolExecutor` 按 host 并发跑 slice（`--jobs` = weight），是现成的多节点分发路径。
- **调度粒度注意**：longrace 成员本身是顺序单机单元（`DEFAULT_MEMBERS` 按成员 `make check-*`/复用驱动）；跨节点调度需在其上把「可并行单元」（成员或成员内 case/单元格）抽象成工作队列的**任务项**——具体粒度（成员 vs 单元格/case）由工程师在实现中定并写入说明，不改变 longrace 成员级 timeout 与 marathon 筛选语义。

## 范围

1. **新增调度器模块**（如 `tools/testcases/longrace_sched.py`）：
   - **节点探测**：核数（复用节点台账/l3_run 的 `DEFAULT_HOSTS` 或独立清单，单一真源）、Vivado 精确检测（进程名/cmdline 匹配 `/tools/Xilinx/2025.1/` 下 `vivado` 可执行，不用宽泛 `pkill -f`）。
   - **动态 slot**：有 Vivado 且检测到 ⇒ `floor(cores × 1/4)`；否则 `floor(cores × 3/4)`；每 60 s 重查，出现缩容（停派新任务、等在跑自然结束）、退出扩容。
   - **全局工作队列**：任务项（长片先发、每片 ≤10 例）入全局队列；节点完成当前项即「领取」下一项（work-stealing）；权重 = 当前 slot；某节点只剩 1 个在跑且队列非空 ⇒ 优先补短任务（长+短并存）。
   - **任务领取/归还**：领取=占用 slot、归还=释放 slot 并触发重新调度；尾部分散（长尾不拖整轮）。
2. **`longrace.py` 接入**：新增 `--scheduler {static,workqueue}`，默认 `workqueue`；`static` = 现有静态分片路径（兼容/回退）。不改其成员级 timeout 倍数 3、预构建表、marathon 集合逻辑。
3. **节点执行**：经 `tools/infra/remote.py`（或现有远端机制，如 `l3_run.py` 的 `dispatch` 路径）；任务分发走同一路径，**不新增并行通道**。
4. **报告**：每节点 `slots`、`vivado: true/false`、`peak_inflight`（峰值并发）、`queue_depth`（队列深度）、`longest_remaining_s`（最长单任务剩余时间）。

## 接口规范

- 输入：
  - `tools/testcases/longrace.py`（m20-infra-042 产物，成员编排/报告 schema/`--dry-run`/`--member`；**只加调度入口，不改其成员语义**）。
  - 节点台账/清单：`tools/testcases/l3_run.py` 的 `DEFAULT_HOSTS` + `parse_hosts`（核数/传输单一真源，如新模块自行维护清单须与之一致并写清引用）。
  - `tools/infra/remote.py`（`status`/`run`/`collect`）或 `l3_run.py` 的 `dispatch`（现多节点分发路径）。
  - Vivado 安装路径 `/tools/Xilinx/2025.1/`（精确进程检测依据）。
- 输出：
  - 新调度模块 `tools/testcases/longrace_sched.py`（节点探测 + 动态 slot + 全局队列 + work-stealing + 尾部分散）。
  - `longrace.py` 的 `--scheduler {static,workqueue}` 接入（默认 workqueue）。
  - 报告新增 per-node 字段（`slots`/`vivado`/`peak_inflight`/`queue_depth`/`longest_remaining_s`）。
  - 证据 `run.sh`（运行期证据目录内，固定名）。
- 约束：
  - **独立 worktree（分支 `m20-infra-043`）**；实现阶段不提交 git（由 architect 收尾显式 staging 提交）。
  - **不改 `spec/`、`contracts/`/`.tao/contracts/`、版本号**；不改 longrace 成员级 timeout/marathon 语义；`static` 路径行为与现有一致（不回归）。
  - Vivado 检测**精确**（进程名/cmdline），禁宽泛 `pkill -f`/`pgrep -f <通用名>`；进程清理只限自己的进程组。
  - 还原一律 `cp`+md5（还原后重建，禁假绿）；禁 `git checkout/restore/stash`；禁 `git add -A`。
  - 完成区 ≤30 行、审阅记录每轮 ≤40 行；任务书无具体运行期路径；证据脚本固定「运行期证据目录内的 `run.sh`」；日志 `<TASK-ID>-<purpose>.log`。
  - 长跑（>10 min）必须后台 + 落 PID/日志；跑前查磁盘与负载；测试并发 = 本机核数 × 3/4。

## 验收标准

1. **work-stealing 注入**：构造 3 个 1 s 任务 + 1 个 20 s 任务（单机 fake 节点模拟即可），验证长任务先发、其余节点不被闲置（长 20 s 与短 1 s 并行、短任务在别的 slot 完成即取下一个）；贴调度时间线真实输出。
2. **Vivado 注入**：临时脚本模拟假 `vivado` 进程存在 ⇒ 该节点 slot 降到 `floor(cores × 1/4)`；进程退出 ⇒ 恢复 `floor(cores × 3/4)`（用 fake 节点 + 精确进程名匹配验证；贴 slot 变化证据）。
3. **报告字段齐全**：每节点 `slots`、`vivado`、`peak_inflight`、`queue_depth`、`longest_remaining_s` 均有真实值（贴报告片段）。
4. **不回归**：`longrace --self-test` rc=0；`--scheduler static` 与 `workqueue` 均 rc=0；`make check` 受影响项 rc=0；`make check-knowledge-refs`（或 `check_knowledge_refs.py`）rc=0（无具体 `.work/**` 路径）；五门控（arch-smoke/linux-k6/writer-guards/patch-tree/check_issues 按仓库实际）受影响项 rc=0。
5. **注入可达 FAIL（每条有反例）**：Vivado 检测、slot 计算、work-stealing 均有「红 → `cp`+md5 还原 → 绿」，禁恒真、禁两支同结果。
6. **证据**：一条 `run.sh` 跑完全部验收项；`run.sh` 在主工作树执行须拒跑（rc≠0）。

## 待裁定 / 说明

1. **调度粒度**：工作队列的任务项粒度（longrace 成员 vs 成员内 case/单元格）由工程师按「长片每片 ≤10 例 + 短任务可插补」原则选定并写进实现说明；不得改变成员级 timeout 与 marathon 筛选语义。
2. **节点清单单一真源**：新模块若自行维护节点清单，须与 `l3_run.py` `DEFAULT_HOSTS` 一致并写清引用；若复用 `l3_run.py` 常量，避免循环 import（可抽公共常量或复制并在注释标注真源）。
3. **`--scheduler static` 语义**：`static` 保持现有静态分片行为（兼容/回退），默认 `workqueue` 切换为全局队列；两者差异点写进说明。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
