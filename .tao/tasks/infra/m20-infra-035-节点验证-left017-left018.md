# m20-infra-035: 节点验证 left-017/018（ics150 组件树重置 · ics160 k0 探针复跑）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-033`（`sync_node_repo.sh --reset-components` 与 `nodes.md §3.4` 处置命令/判据已由其落地；本件只做节点实机验证）
**可并行分片**：是（两台节点并行：ics150 做 ISS-left-017、ics160 做 ISS-left-018）
**预估**：2–3 h（左-017 约 1–1.5 h；左-018 约 0.5–1 h；含同步与日志回传）
**档位**：中改（节点执行 + 现场定位，复核 ≤40 min）
**状态**：待开始
**执行环境**：节点（ics150 / ics160；纯执行，仓库修改只在主控机）

## 背景

`ISS-left-017`（节点组件树 patch series 提交随主控机补丁集演进而无法重放）与 `ISS-left-018`（server207 上 `k0_boot_probe` 失败）一直保留 open，根因是「无节点窗口」。用户 2026-12-04 授权使用 **ics150–ics180** 节点（本件用 ics150 / ics160 两台并行）。`m20-infra-033` 阶段 2 已把处置命令与判据固化在 `nodes.md §3.4`：

- **组件树重置（left-017）**：`tools/infra/sync_node_repo.sh --reset-components <host>` —— 仓库同步后对每个 enabled 且非 patchless 组件跑 `replay_source.sh <c>`（按 `components.lock.toml` base 重置 + 重放 master 补丁集 + 自检）。判据：远端打印 `[reset] <c>` 且整体 rc=0，随后 `apply_series --component <c>` 不再报 `HEAD is neither base nor base+1`。
- **k0 探针复跑（left-018）**：`ssh <node> 'cd ~/DADAO-v5 && python3 tools/qemu/k0_boot_probe.py'`，判据 = `result: <N> passed, 0 failed`，非绿时打印 `*.stderr.log`。主控机同探针当前 **99 passed / 0 failed**（2026-12-04 实跑 49 s）。节点若仍失败，抓 `*.stderr.log` 与 `-d cpu` dump 首末行，对比 `bootrom-image`/`-kernel` 路径与 semihosting 退出。

本件把这两条从「本地固化、无远端证据」推进到「节点实机验证、逐条关闭或留现场保留 open」。

## 范围

1. **同步到 master（两节点，先做）**：ics150 与 ics160 各执行一次 `tools/infra/sync_node_repo.sh <host>`（或 `make sync-node-repo`）到主控机当前 master，记录节点 `git rev-parse HEAD` 与主控机一致、工作树干净（`dirty=0`）。**一致性判据 = commit + 补丁集 + 工具链版本 + 单例冒烟**，**不按 md5 比较独立构建**（qemu/llvm/gem5 独立构建不保证逐字节相同）。
2. **ics150 / ISS-left-017（组件树重置）**：模拟组件树漂移（把 `.work/source/<c>` 置于旧 base 或改本地提交，使其 HEAD 既非 base 也非当前补丁集的 base+1）→ `apply_series --component <c>` 应明确拒绝（报 `HEAD is neither base nor base+1`）→ 按 `tools/infra/sync_node_repo.sh --reset-components ics150`（内部走 `replay_source.sh <c>`）重置+重放 → `check_patch_tree.py --source-state <c>` 0 problem；再跑一个单例冒烟（如对应组件的最小自检）。
3. **ics160 / ISS-left-018（k0 探针复跑）**：按 `nodes.md §3.4` 复跑 `tools/qemu/k0_boot_probe.py`，抓 `-d cpu` 与 guest stderr。主控机基线 99/0 已绿；节点若复现失败则留现场定位（qemu 二进制 / 仓库同步 / 权限），不掩盖。
4. 每条给「修前红 → 处置 → 绿」的真实输出与判据；两节点均用 `ssh -o BatchMode=yes`。

## 接口规范

- 输入：节点 ics150（left-017）、ics160（left-018），ssh 别名 + 账号 `ubuntu`；主控机当前 master HEAD（同步基准）；`nodes.md §3.4` 固化命令与判据。
- 输出：两条 issue 的「关闭（`resolved_by: m20-infra-035`）」或「保留 open（附根因方向 + 节点现场）」；主控机汇总证据 `run.sh` + 节点日志回传。
- 约束：
  - 只在节点执行、不改主控机仓库语义；节点侧重启/重建组件树属任务范围（用户 2026-12-04 已授权）。
  - 两节点均 `ssh -o BatchMode=yes`（缺 key 就地失败，不静默降级）。
  - 不提交 git（engineer/reviewer 不提交，提交由 architect 收尾显式 staging）。
  - 证据脚本 = 运行期证据目录内固定名 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行；无具体运行期路径（`.work/**` 一律 FAIL）。
  - 日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-infra-035-sync-ics150.log`、`m20-infra-035-k0probe-ics160.log`），落在主控机运行期日志目录。
  - 内容一致性判据不按 md5 比较独立构建；md5 只作诊断。

## 验收标准

1. 两节点仓库 HEAD 与主控机 master 一致、工作树 `dirty=0`（贴 `git rev-parse HEAD` 与 `git status --porcelain -uall`）。
2. **left-017（ics150）**：漂移后 `apply_series --component <c>` 报 `HEAD is neither base nor base+1`（贴 rc 与错误行）；`sync_node_repo.sh --reset-components ics150` 整体 rc=0 且打印 `[reset] <c>`；重置后 `check_patch_tree.py --source-state <c>` 0 problem；单例冒烟 rc=0。
3. **left-018（ics160）**：`k0_boot_probe.py` 输出 `result: <N> passed, 0 failed`（贴计数与 rc）；非绿时贴 `*.stderr.log` 与 `-d cpu` dump 首末行并给出定位方向。
4. 每条给出「修前红 → 处置 → 绿」真实输出；两节点日志回传主控机并按 `<TASK-ID>-<purpose>.log` 命名。
5. 收尾判定：017/018 在节点上按判据通过 ⇒ 在 `issues-left.yaml` 逐条置 `resolved_by: m20-infra-035`（关闭动作由主会话在 `/complete` 收尾执行）；若复现失败，写清根因方向并保留 open（附节点现场路径/日志名）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
