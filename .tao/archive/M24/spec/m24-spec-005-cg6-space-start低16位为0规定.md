# m24-spec-005: cg6 space_start 低 16 位为 0 规定

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本与平台几何核对）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #22（中，证据：推理）：`sim/qemu/patches/target/dadao/helper.c.patch:1354` 对 8 KiB SRAM/ROM 的同页越界访问可能不报 CFXMEM；初步归因为地址缓存/映射粒度，但用户 2026-12-18 裁定：**#22 实际考察的是地址分配问题，在 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md` §3.7 cg6 中增加明确规定：`space_start` 的低 16 位必须是 0**，该问题应随之消解。本任务只做规范/契约口径补齐，不为此单独修改 QEMU/模拟器地址缓存逻辑。

现状：`DADAO-12 §3.7 cg6` 的空间块寄存器定义中 `space start` 只要求 42 位内部起始偏移与 `start + size ≤ 2^42`，未明确低位对齐；若平台分配的 `space_start` 低 16 位非 0，可能使同一 64 KiB 页内出现不同空间块/映射边界，造成 8 KiB 小页越界判定问题。需要把“低 16 位必须为 0”（64 KiB 对齐）写成明确规范约束，并同步归一化投影。

## 目标 / 范围

1. 修改 `sdd/spec/DADAO-12-SEE-主管系统运行环境.md` §3.7 cg6 字段/约束说明：明确规定所有 `exists=1` 空间块的 **`space_start` 低 16 位必须为 0**（即 16 位对齐/低 16 位全零），并与 `start + size ≤ 2^42`、`exists=0` 时读 0 等既有约束一致；说明该约束是对软件可见空间块描述的要求（平台分配必须满足）。
2. 同步归一化合约 `sdd/contracts/contract-see.md` 的 cg6 内部空间描述投影（保持与 spec 一致），并核对 `sdd/data/machine.yaml`、`sdd/spec/Kaiwu-测试机运行环境.md` 等现有平台 cg6 `space_start` 取值（如 `0x3ff_0000_0000`、`0x3ff_ffff_0000` 等）均满足低 16 位为 0；如有文档/数据描述需补齐，做最小同步，不改语义/版本号。
3. 版本号：用户未授权升版本号，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按 spec/contract 变更记录惯例记事实。
4. 验证：`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+至少 1 路文档断言/一致性注入红→`cp`+md5 还原→回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。

## 验收标准

1. `DADAO-12 §3.7 cg6` 明确规定 `space_start` 低 16 位必须为 0，且与 `contract-see` 投影一致；现有平台几何/数据值核对全部满足（记录核对结果）；版本号未升。
2. 不修改 QEMU/模拟器/RTL/内核/musl 实现代码（本任务仅规范口径）；不改其它语义；不改测试判据。
3. 相关 spec/contract/知识库门控 rc=0（`make check` 既有基线红逐行 diff 归因）；证据脚本可失败可回绿；主工作树拒绝 rc=2；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/DADAO-12-SEE-主管系统运行环境.md`、`sdd/contracts/contract-see.md`、`sdd/spec/.manifests.toml`（如清单登记 DADAO-12）、必要同义文档/任务书；不改实现/RTL/组件补丁/测试判据；不改版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 文档遵循 `AGENTS.md` §9；不写运行期/宿主路径。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认+注入全过（34/34）；相关门控 rc=0（`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-knowledge-refs`/`check-manifests-guard`/`check-dirs`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`）；`make check` 止于既有基线红 `check-patch-tree`（20 problem，错误集与基线逐行 diff 相同，与本任务无关）。
**修改文件**：`sdd/spec/DADAO-12-SEE-主管系统运行环境.md`、`sdd/contracts/contract-see.md`、`sdd/spec/.manifests.toml`（DADAO-12 sha256 重算）、`.tao/tasks/M24/m24-spec-005-cg6-space-start低16位为0规定.md`。
**验收结果**：`DADAO-12 §3.7 cg6` 明确 `exists=1` 的 `space_start` 低 16 位必须为 0（64 KiB 对齐），属软件可见空间块描述的静态要求、平台分配须满足，§2.1 与本表同步；`contract-see` 的 cg6 投影及变更记录同步；版本号未升（DADAO-12 0.8.5-rc / contract-see 0.8.4）。平台值核对：`machine.yaml` 两 profile `cfx_sram.offset=0x3FF_0000_0000`、BootROM 起始折算 `0x3ff_ffff_0000`，`Kaiwu §3` 全部 cg6 `start`（`0x3ff_0000_0000`、`0x3ff_ffff_0000`）低 16 位均为 0，无需改平台文档/数据。未改 QEMU/模拟器/RTL/内核/musl 代码与测试判据。
**新发现/坑**：`space_start` 低 16 位为 0（64 KiB 对齐）是软件可见 cg6 空间块描述的静态约束，旧口径只约束 `start + size ≤ 2^42`；证据脚本临时目录须取任务目录子目录，避免清理误删 worktree。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑正确性：逐条核对 §3.7 cg6 新约束与 `exists=0` 读 0、`start + size ≤ 2^42`、平台描述要求一致，§2.1 摘要与寄存器表同步；`contract-see` 投影及变更记录与 spec 一致；核对平台全部 cg6 `space_start` 低 16 位为 0。
- 设计与惯例：版本号未升（0.8.5-rc / 0.8.4）；DADAO-12 变更记录记入 0.8.5-rc 段无 `§` 与任务号；`contract-see` 变更记录加 2026-12-18 条目；`sdd/spec/.manifests.toml` 同步 DADAO-12 sha256；未改实现/RTL/组件补丁/测试判据。
- 注释与出处：spec/contract 新增措辞只写契约与静态要求，无辩解型/任务号/运行期路径；完成区与审阅记录无运行期或宿主绝对路径。
- 防造假：门控与证据脚本真实执行；注入后文档断言与 `check-manifests-guard` 均红，`cp`+md5 还原后回绿；变更集按 `BASE..HEAD`∪未提交核对。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 对齐约束需同时见于 cg6 正文、寄存器表与 §2.1 摘要 | ✅已修 | 三处同步写明 `exists=1` 低 16 位为 0（64 KiB 对齐） | `run.sh` 文档断言与 `check-spec-refs` rc=0 |
| F2 `contract-see` 投影与变更记录需同步且不升版本号 | ✅已修 | cg6 条补对齐约束与平台要求，§7 增 2026-12-18 事实条目（版本仍 0.8.4） | `run.sh` 断言 + `check-spec-drift`/`check-spec-changelog` rc=0 |
| F3 DADAO-12 改动后 manifest sha256 需重算 | ✅已修 | `sdd/spec/.manifests.toml` 更新 DADAO-12 sha256 为实测值 | `check-manifests-guard` rc=0 + `run.sh` manifest 断言 |
| F4 spec 变更记录禁含 `` `§` ``/任务号/辩解型措辞 | ✅已修 | 新条目无 `§`、无任务号、只述事实 | `check-spec-changelog`/`check-spec-purity` rc=0 |

**判决**：通过；所有 finding 已修，状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收，任务状态「待验收」）。
- H1：`e419f0e668af1922ccc12711fb373b963858ba5e`（`WIP: m24-spec-005 cg6 space_start 低 16 位为 0 规定`，4 文件，28 增 7 删）。
- 文件集对账：`git status --short -uall` 与 `git diff --stat d37807a9f` 均 4 文件 = `sdd/spec/DADAO-12-SEE-主管系统运行环境.md`、`sdd/contracts/contract-see.md`、`sdd/spec/.manifests.toml`、本任务书，与完成区「修改文件」逐项一致；无越界/漏提/多提。受管目录 `sdd/spec/`（`.manifests.toml`）已同批更新 DADAO-12 sha256。
- 抽核：DADAO-12 §3.7 cg6 明确 `exists=1` 的 `space_start` 低 16 位为 0（64 KiB 对齐）；`contract-see` cg6 投影与 §7 变更记录同步；版本号未升（DADAO-12 0.8.5-rc / contract-see 0.8.4）；平台块值（`0x3ff_0000_0000`、`0x3ff_ffff_0000`）低 16 位均为 0；`sdd/spec/.manifests.toml` 的 DADAO-12 sha256 与 `sha256sum` 实测一致。
- 门控 rc：`check-knowledge-refs`=0、`check-spec-drift`=0、`check-contract-spec-facts`=0、`check-manifests-guard`=0。

### 第 1 轮 reviewer 验收

- **重跑记录**（仓库根执行，逐项真实退出码）：
  - 运行期证据目录内 `run.sh` 默认段+注入段：`PASS=34 FAIL=0`，`RUN_RC=0`。
  - 主工作树执行同一 `run.sh`：`run.sh: refusing to run in the main worktree`，`MAIN_RC=2`（拒绝运行判据成立）。
  - 独立注入（reviewer 自选）：将 `contract-see.md` 的 `exists=1` 低 16 位 0 改 1 → 重跑 `run.sh` 得 `FAIL default:contract-low16-rule expected=present actual=MISSING`、`PASS=33 FAIL=1`、`INJ_RUN_RC=1`；`cp`+md5 还原（md5 相等）→ 重跑 `PASS=34 FAIL=0`、`RESTORE_RUN_RC=0`。
  - 12 项门控逐项 rc：`check-spec-drift`=0、`check-contract-spec-facts`=0、`check-spec-refs`=0、`check-contract-relocs`=0、`check-spec-numbering`=0、`check-spec-changelog`=0、`check-spec-purity`=0、`check-knowledge-refs`=0、`check-manifests-guard`=0、`check-dirs`=0、`check_task_number_refs.py --check`=0、`check_milestone_residue.py --check`=0。
  - `make check`：`MAKE_CHECK_RC=2`，止于 `check-patch-tree`（`20 problem(s)`）；与 master 基线同一命令输出 `diff` 为空（`DIFF_RC=0`），错误集逐行相同，与本任务无关。
- **文件集/快照对账**：`BASE=$(git merge-base HEAD master)`；`git diff --name-only $BASE..HEAD` = 4 文件（DADAO-12、contract-see、sdd/spec/.manifests.toml、本任务书），与完成区「修改文件」逐项一致；`git status --porcelain -uall` 为空；注入前后 4 文件 md5 相等（`cp`+md5 还原）。
- **约束核验**：DADAO-12 §3.7 cg6 明确 `exists=1` 的 `space_start` 低 16 位为 0（64 KiB 对齐）且与 `exists=0` 读 0、`start + size ≤ 2^42` 一致；contract-see 投影与 §7 变更记录同步；版本号未升（0.8.5-rc / 0.8.4）；manifest sha256 实测 `20ec9c3f…` 与清单一致；平台 `machine.yaml` 两 profile `offset=0x3FF_0000_0000`、BootROM 折算 `0x3ff_ffff_0000`、`Kaiwu §3` 全部 cg6 `start` 低 16 位均为 0；未改实现/RTL/组件补丁/测试判据；新增文本无任务号/运行期路径/辩解型措辞；`check_task_number_refs.py --check` 与 `check_milestone_residue.py --check` 均 0 hit。
- **证据脚本审核**：`run.sh` 以 cwd 的 `git rev-parse --show-toplevel` 推根并与 `git worktree list` 首项比较，主工作树拒绝 rc=2 实跑成立；变更集 = `BASE..HEAD` ∪ 未提交；断言均有可达 FAIL（注入实证）；注入段使用独立 `phase-inj` 目录/`inj` tag，未复用默认段目录；临时目录在任务目录内，退出即清理。
- **findings**：无阻断项；文档级小错无。注：master 已前进（分支落后 2 个提交，未触及本任务 4 文件），合并前需按流程 rebase，非本任务缺陷。
- **判决**：**Accepted**（待 architect 终审）。
