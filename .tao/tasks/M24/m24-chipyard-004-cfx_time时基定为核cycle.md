# m24-chipyard-004: cfx_time 时基定为核 cycle

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（同 `hdl/chipyard` 组件，须与 `m24-chipyard-003` 串行）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

M22 `m22-chipyard-009`/`014` 将 `GewuTime` 参数化为 `GewuTimeCoreCycle`（默认）与 `GewuTimeDivider(n)`，但「最终时间源」一直标「未定」并挂在 `discussing.md`。用户 2026-12-18 裁定：**时间源定为核 cycle（`GewuTimeCoreCycle`）**。当前实现默认已走核 cycle，但文档仍写「未定/待裁」，且配置是否全部显式落到该源需核对。本任务只固化口径与必要同步，不改 spec 语义、不升版本号（多核场景后续再议）。

## 目标 / 范围

1. 核对 `GewuTime` 及所有使用配置（Wuming/Wuqing、Tiny/Vast、RTL/FPGA 配置）的 `tickSource` 实例化：确认均使用/落到 `GewuTimeCoreCycle`；若存在未显式指定或误用 `Divider` 的配置，改为显式核 cycle。保留 `Divider` 参数化备选但不得成为默认/配置选中项；如需写注释说明裁定事实（不写任务号）。
2. 更新文档口径：`docs/core-gewu-machine-state.md`、`hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`（以及 `docs` 中仍标时间源未定的相关段落）将「未定（核 cycle vs 专用计数器）」改为已定「核 cycle = `GewuTimeCoreCycle`；专用计数器仅备选未启用；单 hart 下 `cfx_time_value` 与 `cfx_hart cycle` 同源同基准，多核共享时间基准后续处理」；同步 `discussing.md` 删除已裁项（如仍列出该条）。
3. 验证：`arch-time-001/002` 在可用平台（至少 qemu + 私有 chipyard 重建或现有新构建）PASS；`arch-hart-*` 受 `cycle` 影响的代表用例不回归；`grep` 相关文档无「未定」时间源残留；`check-patch-tree`（若补丁改动则 0 problem/`--source-state`）、`check-component-changelog`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0。
4. 证据脚本落运行期证据目录 `run.sh`：默认段 rc=0、注入（把配置改回 `GewuTimeDivider` 或改动同源断言 ⇒ 检查红）`cp`+md5 还原回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 最终时间源明确为核 cycle，配置/默认/注释无分叉；`Divider` 仅备选且无配置启用；文档与 `discussing.md` 同步（已裁项从 discussing 移除）。
2. 时间/周期相关测试与门控全绿；无 spec/contracts 语义或版本号改动；证据脚本与完成区合规。
3. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：`hdl/chipyard/patches/**`（必要）、`hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`、`docs/core-gewu-machine-state.md` 及相关文档、`.tao/knowledge/discussing.md`、本任务书；不改 `sdd/spec`/`sdd/contracts` 语义或版本号；同组件与 `m24-chipyard-003` 串行；不 commit/push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：默认段 `run.sh` rc=0（pass=56 fail=0）；注入段 `run.sh --inject` rc=0（A/B 两路均红→`cp`+md5 还原回绿，独立 phase 目录）；私有源树 `WumingVastConfig`/`WuqingVastConfig` `make verilog` rc=0；`arch-time-001/002` qemu+chipyard PASS；`arch-hart-001`（cycle 代表）qemu+chipyard PASS（2 槽既有 `DIV-17` 白名单）；静态检查全配置均落 `GewuTimeCoreCycle` 且无 `GewuTimeDivider` 启用；文档无未定时间源残留；`discussing.md` 无该已裁项。
**修改文件**：`hdl/chipyard/patches/generators/chipyard/src/main/scala/config/WumingConfigs.scala.patch`、`WuqingConfigs.scala.patch`；`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuTime.scala.patch`、`GewuFile.scala.patch`；`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch`、`WumingTile.scala.patch`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingParams.scala.patch`；`hdl/chipyard/README.md`；`hdl/chipyard/changelog.md`；`docs/core-gewu-machine-state.md`；`docs/core-gewu-structure-rocket.md`；本任务书。
**验收结果**：门控 `check-patch-tree`（私有树口径，550 patches）/`--source-state`（E1 content=OK）/`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`docs/check_gewu_rocket_structure.py` 均 rc=0；主工作树直接运行 `run.sh` rc=2（拒绝）；变更集 = 未提交 ∪ `$BASE..HEAD`（19 文件，含 stacked 继承的 003 文件，无越界、无 spec/contracts 改动）；`make check`（私有源口径）KNOWN-RED 逐行：`check-milestones-fresh` A1/R1（本任务台账仍「待开始」/任务书「待验收」/worktree 存在——stacked 分支未含 master 派单 004 的台账提交）与非活动临时目录陈旧 1 项（`m24-infra-014-review`，非本任务）；无其它红项。
**新发现/坑**：① 私有源树 `.conda-env` 须加入私有 `.git/info/exclude`，否则 E1 `check-patch-tree`/`--source-state` 判 dirty；② 私有构建须用绝对路径的 `.conda-env/bin` 作 `PATH`，相对路径会在 `cd sims/verilator` 后失效而落到系统 Java 21（sbt Scala 2.12 失败）；③ `make_patch` 要求私有树 clean+base+1，改源后须显式 `git add` 并 amend patch-series commit 再导出；④ stacked 分支 `make check` 的 `check-milestones-fresh` A1/R1 是分支未含 master 台账派单提交所致；`check-temp-dirs` 的遗留项来自他人临时目录。
**遗留问题**：无（`GewuTimeDivider` 保留为参数化备选且无配置启用；多核共享时间基准按任务口径后续处理）；`make check` 的 KNOWN-RED 待主会话 rebase/合入 master 后消失。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

范围：私有源树配置/参数/模块注释与 7 份重导出补丁、文档、证据脚本。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 所有机器配置须显式落核 cycle，Divider 不得被配置选中 | ✅已修 | `WumingVastBaseConfig`/`WuqingVastBaseConfig` 显式 `timeTickSource = gewu.GewuTimeCoreCycle`；Tiny 无 `GewuTime` | `static/wuming-vast-explicit`/`wuqing-vast-explicit`/`no-divider-*` PASS；两 Vast 配置 `make verilog` rc=0 |
| F2 文档仍写时间源未定/待裁 | ✅已修 | `docs/core-gewu-machine-state.md`、`docs/core-gewu-structure-rocket.md`、`hdl/chipyard/README.md` 改已定核 cycle 并说明 Divider 仅备选未启用 | `docs/*-no-undecided`/`*-final` PASS；`check_gewu_rocket_structure.py` PASS |
| F3 注释仍称「默认/可切换」、`GewuFile` 称时间值由核驱动 | ✅已修 | `GewuTime`/`GewuFile`/`WumingParams`/`WumingTile`/`WuqingParams` 注释改为核 cycle 最终口径、时间值经 `GewuTime` 注入 | 私有源树重导出 diff 与静态检查 PASS；无任务号/日期 |
| F4 `discussing.md` 已裁项是否残留 | ✅已修 | 按当前分支实际内容检查，该条已不在，未改 | `docs/discussing-item-gone` PASS |
| F5 证据脚本须有可达 FAIL：配置改 Divider、同源接线改 0 | ✅已修 | `run.sh --inject` 两路注入（独立 phase 目录） | `--inject` A/B 均红→`cp`+md5 还原回绿；`--source-state` clean |
| F6 相对 PATH 导致构建落到系统 Java 21、私有树 `.conda-env` 判 dirty | ✅已修 | 绝对路径 PATH 构建；私有 `.git/info/exclude` 加 `.conda-env` | 两个 Vast `make verilog` rc=0；`--source-state` OK |

**判决**：F1–F6 已修并有复验证据；状态置 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 内执行，rc 为命令自身退出码）：
- `git status --short -uall` → 空，rc=0
- `git diff --name-only 20df60913..HEAD` → 12 文件（任务书、docs/core-gewu-machine-state、core-gewu-structure-rocket、hdl/chipyard README/changelog、7 补丁），rc=0
- `git diff --name-only 647fd4ff2..HEAD` → 19 文件（含 003 继承），无 spec/contracts 改动，rc=0
- `make -s check-knowledge-refs` → PASS，rc=0
- `make -s check-dirs` → PASS，rc=0
- `make -s check-manifests-guard` → PASS，rc=0
- `python3 sdd/flow/check_task_number_refs.py --check` → PASS，rc=0
- `python3 sdd/flow/check_milestone_residue.py --check` → PASS，rc=0
- `make -s check-component-changelog` → PASS，rc=0
- `python3 docs/check_gewu_rocket_structure.py` → PASS，rc=0
- `python3 sim/tools/gem5/gen_wuming_cycles.py --check` → PASS，rc=0
- `check_patch_tree.py --source-state chipyard`（私有源树）→ OK content=OK，rc=0
- `make -s check-patch-tree`（私有源树）→ 550 patches OK，rc=0
- QEMU 独立抽跑：`arch-time-001` PASS rc=0、`arch-time-002` PASS rc=0、`arch-hart-001` PASS rc=0（单平台 qemu，仅对照 expected）

**约束核验**：
- 文件集：12 文件与任务书「修改文件」一致；无 spec/contracts 改动；任务书无 `.work/**`/宿主路径。
- 7 补丁：WumingVastBaseConfig/WuqingVastBaseConfig 显式 `timeTickSource = gewu.GewuTimeCoreCycle`；Tiny 无 GewuTime；GewuTimeParams 默认 CoreCycle；Divider 仅参数化无配置启用；仅注释同步的补丁无 RTL 语义变更。
- 文档：docs/core-gewu-machine-state.md、core-gewu-structure-rocket.md、hdl/chipyard/README.md、changelog 中「时间源未定/待裁」已改为已定核 cycle，无残留「未定」矛盾；discussing.md 无该条。
- 证据脚本：run.sh 默认段 pass=56 fail=0；注入段 pass=69 fail=0（A/B 两路均红→cp+md5 还原回绿）；主工作树拒绝 rc=2；变更集 = 未提交 ∪ $BASE..HEAD（19 文件）。
- make check 红项归因：check-milestones-fresh A1/R1（stacked 分支未含 master 台账派单提交）与 check-temp-dirs（m24-infra-014-review 非本任务）属环境基线，非本任务。

**判决**：Accepted。
