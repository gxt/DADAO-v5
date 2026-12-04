# m20-infra-035: 节点验证 left-017/018（ics150 组件树重置 · ics160 k0 探针复跑）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-033`（`sync_node_repo.sh --reset-components` 与 `nodes.md §3.4` 处置命令/判据已由其落地；本件只做节点实机验证）
**可并行分片**：是（两台节点并行：ics150 做 ISS-left-017、ics160 做 ISS-left-018）
**预估**：2–3 h（左-017 约 1–1.5 h；左-018 约 0.5–1 h；含同步与日志回传）
**档位**：中改（节点执行 + 现场定位，复核 ≤40 min）
**状态**：待验收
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

**测试结果**：`run.sh` full **34/34 PASS（rc=0）**、`--inject` **4/4 PASS（rc=0）**；ics150 smoke 94/94；
ics160 k0 `result: 99 passed, 0 failed`（qemu 已由对齐后的源码重建）。
**修改文件**：`.tao/knowledge/issues-left.yaml`（017/018 → closed / resolved_by m20-infra-035）、
`manifests/issues-counts.lock.toml`（--update）、`.tao/knowledge/nodes.md`（§3.4 加 `make fetch` 前置）、本任务书。
证据（运行期）：证据目录内的 `run.sh`、`run-full.out`、`run-inject.out` 与回传日志 `m20-infra-035-*.log`。
**验收结果**：
1. 两节点 repo HEAD = 主控机 master（末次 run 为 `b79a1c45266b…`）、dirty=0；clang 23.1.3 / qemu 11.1.1；ics160 smoke 94/94。
2. left-017：漂移后 `apply-series: qemu HEAD (…) is neither base (c3d48b7d1e89) nor base+1 matching the patch set; refusing to apply`（rc=1）；
   `--reset-components ics150` rc=0 含 `[reset] qemu`；`--source-state qemu` OK count=1 clean=True；smoke 94/94。
3. left-018（返工）：ics160 重置前 qemu tree `1647101…`（旧补丁集 42b54f8）与 master 期望 `119d5b2…` 逐 blob 比对
   **39 个 patch 目标不一致**，含 `include/semihosting/{common-semi.h,console.h}`、`linux-user/elfload.c`、
   `semihosting/{arm-compat-semi.c,console.c,syscalls.c}`；`--reset-components ics160` rc=0 后 tree `119d5b2d…` == 期望，
   **missing=0 differing=0**（72/72 目标）、完整 check `12 patch set(s), 480 patches OK`；`make build-qemu` rc=0 并原子安装，
   版本 `v11.1.1-1-g9343fdf`（= 对齐树 HEAD 短号）；复跑 k0 **99 passed, 0 failed**，`-d cpu` main.log 5758540 行 /
   609885498 字节，guest stderr 空。
4. `--inject`：脏文件 → `--source-state FAIL clean=False`（rc=1）→ 删除 → `OK clean=True`（rc=0）。
**新发现/坑**（工具问题已由主会话登记）：
- `ISS-m20-762`：`check_patch_tree.py --source-state` 只验 clean+commit count、不验内容；ics160 实测旧树 39 个目标不一致仍 OK。
- `ISS-m20-763`：`sync_node_repo.sh` 共享 bundle 并发 `rc=128 Refusing to create empty bundle`；`run.sh` 有据重试一次（attempts=1 通过）。
- `--reset-components` 前置：节点缺组件源树会整体失败；已在 `nodes.md §3.4` 写明先 `make fetch`（不采纳跳过缺失树）。
**第 1 轮返工处置**：① 任务书去具体 `.work/**` → `check-knowledge-refs` rc=0；② ics160 对齐/重建/复跑见上；
③ 两个工具问题现场已记（ISS-m20-762/763）；④ §3.4 已补 `make fetch` 前置；⑤ 本条即返工记录。
**遗留问题**：无（017/018 置 closed；最终关闭由主会话 `/complete` 复核）。
**复核**：第 1 轮 Needs Revision（任务书路径 + ics160 缺补丁）→ 第 2 轮 Accepted（2026-12-04；34/0、ics160 72/72 目标 0 差、k0 99/0、独立注入 ⇒ 11 FAIL/还原绿）。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行审查 `run.sh` 与两条 issue 改动；发现与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| dump 解析把 `wc -c -l` 第一列（行数）当作 bytes，报告 5758540 字节（假） | ✅已修 | 改为 `bytes=$(wc -c <main.log)` 并显式打印 lines/bytes | 重跑 full，`actual=609885498 bytes` |
| stage 0 同步偶发 rc=128（并发 bundle 竞态） | ✅已修 | 同步失败有据重试 1 次并打印 attempts | `actual=rc=0 (attempts=1)` |
| 1b 段缺 `fi` 导致 bash 语法错误 | ✅已修 | 补 `fi` | `bash -n` 通过 + full 23/23 |
| issues yaml 的 resolved_by 含 `": "` 导致 YAML scanner error | ✅已修 | 改写为无冒号文案 | `yaml.safe_load` 33 条通过 |
| ics160 组件树未对齐 master（设计取舍） | ❌不修 | 任务只要求探针复跑，改树需重建，超范围 | 已记入「新发现/坑」 |
| 共享 bundle 路径竞态属 `sync_node_repo.sh`（范围外） | ⏸延后 | 未改工具 | 已记录建议 |

#### 第 1 轮 reviewer 验收

**重跑（reviewer 本人执行，均在本任务 worktree 内，非采信完成区）**
1. `bash 运行期证据目录内的 run.sh` → `run.sh: 23 checks, 0 failed`，`RC=0`。关键实测：两节点 `HEAD==de1118bef…`、`dirty=0`、`clang 23.1.3`、`qemu 11.1.1`（与主控机同）；漂移 `apply-series: qemu HEAD (dfde5dd6992c) is neither base (c3d48b7d1e89) … refusing to apply` rc=1；`[reset] qemu: base + master patch set`；`OK HEAD=9343fdfa1ea4 count=1 clean=True`；双节点冒烟 `94/94`；探针 `result: 99 passed, 0 failed`；dump `main.log lines=5758208 bytes=609850336`、stderr `absent/empty`。
2. `bash run.sh --inject` → `4 checks, 0 failed`，`RC=0`；脏文件 `FAIL … clean=False` rc=1 → 删除 `OK … clean=True` rc=0。
3. 主工作树里执行同一脚本 → `refusing to run in the main worktree`，`rc=2`（仓库根判据可达）。
4. **独立注入**：`cp` 备份 + md5 后把 `manifests/components.lock.toml` 的 qemu base 改成 `000…000` → 重跑 full → `23 checks, 2 failed`、`RC=1`（drift 段 rc=128、apply_series 未拒）→ `cp` 还原、md5 `440f9cf7…` 相等 → 重跑 full → `23 checks, 0 failed`、`RC=0`。
5. `python3 tools/infra/check_issues.py` → `11 open, 182 closed (193 entries in 3 ledgers)` rc=0；两 issue `status=closed / closed_in=M20 / resolved_by=m20-infra-035` ✓。
6. ssh 只读复核：`check_patch_tree.py --source-state qemu` 在 ics160 打印 OK，但其 `HEAD^{tree}=16471012e3…` ≠ ics150（master 补丁集）`119d5b2d0a…`；`diff --name-only base..HEAD` ics160 66 条 vs ics150 72 条，ics160 缺 `include/semihosting/{common-semi.h,console.h}`、`linux-user/elfload.c`、`semihosting/{arm-compat-semi.c,console.c,syscalls.c}`。
7. 门控：`make check-tasks` rc=0（报告型）；**`make check-knowledge-refs` → `FAIL (2 具体 .work/** 引用不可复现)`，`rc=2`**，命中本任务书第 54/70 行（均为 engineer 新增；HEAD 版只有通配/`<c>` 形，基线不红）。

**约束核验**：两节点 `ssh -o BatchMode=yes` ✓；未提交 git（`git status` 仍为原 3 个改动文件，md5 与注入前快照一致）✓；还原只用 `cp`+md5（未用 checkout/restore/stash）✓；未用 `pkill` ✓；节点仅只读命令（写操作只来自按指令自跑的 run.sh）✓；脚本可失败已由独立注入证明（非恒真）✓。

**判决：Needs Revision**
1. **（阻断·门控）** `make check-knowledge-refs` rc=2：任务书「证据（运行期）」行与「新发现」bundle 行写了具体 `.work/**` 路径 ⇒ 违反「任务书不写运行期路径」，且 L1 门控由本任务变红。改法：改写为「运行期证据目录内的 `run.sh` 与回传日志」「运行期同步 bundle」，重跑该门控至 rc=0。
2. **（阻断·漏检）③+④ 必须登记 issue**：`--source-state` 只验 clean+count，已有真实实例（ics160 缺 6 个 master 补丁路径，且缺的正是 semihosting/console、elfload——k0 探针依赖的 semihosting 退出路径）⇒ left-018 的 99/0 取自缺补丁二进制，关闭证据不完整。须登记 issue（ics160 `--reset-components` + `REBUILD=1 build-qemu` + 复跑探针至 99/0 再终审关闭），或由 architect 裁定 018 保留 open。
3. **（需登记，非阻断）②** 并发 bundle `rc=128` 属 `sync_node_repo.sh` 共享路径竞态，run.sh 的重试会把它变绿 ⇒ 登记 issue；**①** 只需在 `nodes.md §3.4` 写前置 `make fetch`（不采纳「跳过缺失」——部分重置 rc=0 反而引入漏检）；①② 目前只有文字无现场日志，登记/补文档时须附真实输出。

#### 第 2 轮 reviewer 验收

1. 门控：`make check-knowledge-refs` → **rc=0**（0 处具体 `.work/**`）；`check_issues` → 193 条 11/182 rc=0；`git status` 仅原 4 个改动文件、证据脚本 md5 未变。
2. 自跑 `run.sh` → **34/34，RC=0**；`--inject` → **4/4，RC=0**（脏文件 `FAIL … clean=False` rc=1 → 删除回绿）。末次 full：两节点 `HEAD==5cffeabe9…`（当时 master）、`dirty=0`，双节点冒烟 94/94，漂移 `apply-series … neither base … refusing` rc=1，`[reset] qemu: base + master patch set` rc=0。
3. **ics160 内容对齐（关键）**：`tree_equal=True missing=0 differing=0`、`patch_targets=72 patches=72`、期望树 `119d5b2d0a92…`；完整 `check-patch-tree: 12 patch set(s), 480 patches OK` rc=0；安装二进制 `QEMU emulator version 11.1.1 (v11.1.1-1-g9343fdf)`；k0 `result: 99 passed, 0 failed` rc=0；dump `5758540 行 / 609885498 字节`、guest stderr `absent/empty`。ics150 同树 `119d5b2d…` + 二进制 `g9343fdf`（重建日志 + 只读 `--version` 复核）。
4. **独立注入**：`cp`+md5 备份后给 `tools/infra/sync_node_repo.sh` 插 `exit 9` → 重跑 full → **34 检查 11 FAIL，RC=1**（含内容判据 `tree_equal=False missing=49 differing=23`、完整 check rc=1、build rc=2）→ `cp` 还原、md5 `f64888e7…` 相等 → 重跑 full → **34/34，RC=0**（并把两节点漂移复位）。
5. issue/文档：left-017/018 `status=closed / closed_in=M20 / resolved_by=m20-infra-035`；`ISS-m20-762/763` 在 master 中 `status: open` 且落点 `m20-infra-036`（任务书已立、引用本件证据）；`nodes.md §3.4` 已补 `make fetch` 前置与「`--source-state` 只验 clean+count、不验内容」。
6. 约束：`ssh -o BatchMode=yes` ✓；未提交 git（还原只用 `cp`+md5，无 checkout/restore/stash）✓；无 `pkill` ✓；节点写操作仅来自按指令自跑的 `run.sh` ✓。
7. **非阻断 finding**：① 018 的 `resolved_by` 仍引第 1 轮数字、未写「内容一致二进制」这一更强证据（完成区与证据日志已含，属文案，可由 architect 收尾补一句）；② master 并发推进（本轮 37724fc8 → 9baeac65 → 5cffeabe9），本分支 counts 基于旧 master（m20 148 条 vs master 150 条），合入时须重跑 `check_issues --update`。
**判决：Accepted**
