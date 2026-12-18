# m24-spec-001: Vast semihost 内部邮箱登记入 Kaiwu 规范

**模块**：spec
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（改 `sdd/spec/Kaiwu-测试机运行环境.md`）
**预估**：30–60 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

Vast FPGA semihosting 实现层（宿主 `hdl/host` 与 FPGA `hdl/board-genesys2/dpi_stubs.sv`）使用 hmon mode SRAM `+0x1800` 起 5 个 64 位字（REQ/OP/ARG/RESULT/ACK，占 `0x1800–0x1827`）作内部邮箱；guest ABI 仍走 `trap cfx_hmon`，guest 不可见。`sdd/spec/Kaiwu-测试机运行环境.md` 的 Vast mode SRAM 布局表仍把 `0x1800–0x1FFF` 写成保留（全零），属实现层偏离（原 `ISS-m22-002`）。用户 2026-12-18 裁定：**接受现状并补规范，版本号不升**。

## 目标 / 范围

1. 核对实现层邮箱的真实布局与语义：`hdl/host/dadao_semi.h`、`hdl/host/dadao_tsi_host.cc`、`hdl/board-genesys2/dpi_stubs.sv`、相关固件/文档中的偏移、字数、写序与使用范围（仅 Vast FPGA semihost，还是 QEMU/gem5/chipyard 仿真也使用；hmon/smon/umon 是否各一份）。
2. 更新 `sdd/spec/Kaiwu-测试机运行环境.md` 的 Vast 64 KiB mode SRAM / umon 保留区布局表与说明：将 `0x1800–0x1827` 登记为 Vast FPGA semihost 内部邮箱（5×64 位内部握手字：REQ/OP/ARG/RESULT/ACK；host↔FPGA 引擎经 TSI；实现层专用、guest 不可见、guest ABI 不变），剩余 `0x1828–0x1FFF` 保留全零；若实现仅 hmon 使用，明确仅 hmon 侧，其他 mode 保持保留。同步该节涉及 `SIGNATURE + 0x800 = +0x1800` 后面「保留区」的措辞，避免自相矛盾。
3. 在该册变更记录补一条 2026-12-18 的事实记录（内容改、版本号不升，按用户裁定）；不升级版本号。
4. 扫描/清理本文件内可能残留的 `M<nn>` 历史提及（与依赖任务口径一致；若依赖任务已清则无残留）。
5. 验证：`sdd/spec/` 相关门控（`check-spec-*`、`check-spec-cite-targets`、`check-spec-purity` 等 Makefile 目标）与 `check-knowledge-refs`、`check-dirs` rc=0；差异只涉及本册与任务书。

## 验收标准

1. 规范布局表/正文准确反映实现层邮箱偏移、字数与作用范围，且与实现源码一致（给出源码/行级引用作为自审证据）；其余保留范围与 `ENTRY` 起点不变。
2. 版本号未升、无合约文件改动、无 RTL/BootROM/固件改动；变更记录已加一条。
3. 门控全 rc=0；无运行期/宿主路径；完成区 ≤30 行；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。
4. 如核对发现测试侧 `ENV_PERM_SAVE` 与邮箱同偏移存在实际冲突，在任务书「新发现/坑」如实披露并给出证据，不擅自改测试或实现。

## 约束

- 只改 `sdd/spec/Kaiwu-测试机运行环境.md` + 本任务书；不改合约、不改版本号、不改实现；不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 完成区

**测试结果**：通过 35/35；失败原因：无（运行期证据目录内的 `run.sh` 默认段 + 注入段全绿）
**修改文件**：`sdd/spec/Kaiwu-测试机运行环境.md`（Vast 布局表/邮箱说明/`§6.2.1` 保留区措辞/0.4.11 变更记录）、`sdd/spec/.manifests.toml`（Kaiwu 册 sha256 同步）、本任务书、运行期证据目录内的 `run.sh`
**验收结果**：`run.sh` 默认段全 PASS（spec 锚点 + 实现对齐 + 主工作树拒绝 rc=2 + 变更集精确 = spec/manifest/任务书）；注入段（删邮箱行 / 版本号改 0.4.12 / 加越界文件 ⇒ 检查红，`cp`+md5 / `rm` 还原回绿）全 PASS；`make check` rc=0（日志落运行期日志目录）；`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check-spec-drift`/`check-spec-purity`/`check-spec-cite-targets`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-refs` 全 rc=0。版本号保持 0.4.11，无合约/RTL/BootROM/固件改动。
**新发现/坑**：字节 `0x1800`–`0x1827`（40 B）恰为 hmon 测试环境权限保存区首个槽位：`tdd/arch/hmon/check_hmon.py:139` 传 `ENV_PERM_SAVE = sram_base + 0x1800`（hmon base `0x0fff_0000_0000`），`tdd/arch/common/env/cfx_perm.inc:45-49` 显示 `ENV_PERM_SAVE` 起 9 cfx × 40 B、`ENV_PERM_NARROW_SAVE = +0x200`，故与邮箱区间同偏移重叠；`smon`（`tdd/arch/smon/check_smon.py:122`）与 `umon`（`U_SIG_BUF+0x1000`）同用 +0x1800 偏移但无邮箱、不冲突。当前板级 cfx runner `tdd/unit/host/board_cfx_run.py:22` 明示「no semihosting」，靠 signature/EXIT_BLOCK 判分，未见实际红；若后续 hmon 例经 Vast FPGA semihost 路径运行则可能互踩，建议另立任务迁移测试侧 `ENV_PERM_SAVE`（本任务不擅改测试/实现）。另：`make check` 实跑 rc=0，无基线红需归因。
**遗留问题**：无（测试侧 ENV_PERM_SAVE 同偏移重叠已如实披露，不在本任务修改范围）。

## 审阅记录

### 第 1 轮 engineer 自审

- **核对实现（源码依据）**：`hdl/host/dadao_semi.h:29-37` 定义 5 字邮箱于 `hmon base + 0x1800`（REQ/OP/ARG/RESULT/ACK，最后写 REQ；实现层专用、guest 仍用 `trap cfx_hmon`）；`hdl/board-genesys2/dpi_stubs.sv:24-33,125-131` 仅 `HOST_MODE == 0`（Kaiwu-Vast）分支启用，基址 `0x0fff_0000_1800`、偏移 `+0x00/+0x08/+0x10/+0x18/+0x20`，Tiny `HOST_MODE != 0` 保持 inert；`hdl/host/dadao_tsi_host.cc:104-105,1416-1418` `--semihost-vast` 要求 `--profile=vast` 且 mailbox = `with_window(profile,"hmon").base() + kVastSemiMailboxOff`；`hdl/host/README.md:134-150` 记写序/24 B 轮询/16 B 写回 RESULT+ACK。结论：仅 Vast FPGA、仅 hmon、5×64 位、`0x1800–0x1827`，smon/umon 与 QEMU/gem5 不使用；已按此写入规范。
- **Finding 1（已修）**：初稿把 smon/umon 保留范围与「其余 `0x1828–0x1FFF`」措辞混写，易误读为仅 `0x1828` 起保留。**处置：✅已修**，改为 smon/umon 全段 `0x1800–0x1FFF` 保留、仅 hmon 其余 `0x1828–0x1FFF` 保留；正文与变更记录同步。复验：spec 锚点检查 + `check-spec-changelog` PASS。
- **Finding 2（已修）**：`§6.2.1` 的 `SIGNATURE + 0x800 = +0x1800` 保留区句未指明仅 Tiny，易与 Vast hmon 邮箱矛盾。**处置：✅已修**，补「仅 Kaiwu-Tiny 主 SRAM」并指回 `§1.1` 布局表。复验：spec 锚点检查含该句。
- **Finding 3（已修）**：布局说明需明确「经 TSI」与「QEMU/gem5 不经此邮箱」。**处置：✅已修**（正文补「经 TSI」与模拟器排除）。复验：spec 锚点检查 PASS。
- **Finding 4（已核）**：`sdd/spec/.manifests.toml` 受管需同步 Kaiwu sha256。**处置：✅已修**，`2fe5a6c8…` → `f1fcf590…`，`check-manifests-guard` PASS。
- **注释/出处检查**：规范正文未写 `.work/**`、宿主绝对路径、任务号或里程碑号；变更记录未用 `§`/表格/任务号；`check-spec-purity`/`check-knowledge-refs`/`check-spec-changelog` 均 PASS。
- **自审判决**：所有 finding 已修，无未决项；变更集仅 spec、spec 清单、任务书（证据脚本在运行期证据目录）⇒ 可标「待验收」。

### 第 1 轮 architect 提交（WIP）

- **档位**：WIP（任务状态 `待验收`，reviewer 尚未验收）。
- **提交**：`482fece1879e18aa59a1bf62e7743049dbdf5c54`。
- **文件集对账**：显式 staging 3 文件 = `sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/.manifests.toml`、本任务书；与完成区「修改文件」逐项一致（`run.sh` 属运行期证据目录、不入库）；无漏提 / 多提 / 越界。
- **受管目录 `sdd/spec/`**：`check-manifests-guard` PASS（rc=0）；manifest 仅 Kaiwu sha256 更新（`2fe5a6c8…` → `f1fcf590…`），与实测 sha256 一致。
- **边界核验**：版本号仍 0.4.11；无合约 / 代码 / RTL / BootROM / 固件改动；任务书无 `.work/**` / 宿主绝对路径。

### 第 1 轮 reviewer 验收

- **重跑记录（worktree 内，独立执行）**：`git status --short -uall` 空（rc=0）；`git diff --name-only 647fd4ff2..HEAD` 仅 3 文件（`sdd/spec/Kaiwu-测试机运行环境.md`、`sdd/spec/.manifests.toml`、本任务书），无合约/RTL/BootROM/固件/代码改动。`make check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）；`make check-dirs` rc=0；`make check-manifests-guard` rc=0（sha256 全符）；`python3 sdd/flow/check_task_number_refs.py --check` rc=0（0 hits）；`make check-milestone-residue` rc=0；`make check-spec-drift` rc=0（12 合约 0 错误）；`make check-spec-purity` rc=0（23 册 0 hits）；`make check-spec-cite-targets` rc=0（368 spec_cite 0 unresolved）；`make check-spec-numbering` rc=0；`make check-spec-changelog` rc=0；`make check-spec-refs` rc=0。证据脚本 `run.sh` 默认+注入段独立重跑：RESULT: PASS (35 checks)，含主工作树拒绝 rc=2、变更集精确、3 次注入（删邮箱行/版本号改 0.4.12/加越界文件）均红后 `cp`+md5 还原回绿。
- **事实核对（源码 vs 规范）**：`hdl/host/dadao_semi.h:29-37` 定义 5 字邮箱于 `hmon base + 0x1800`（REQ/OP/ARG/RESULT/ACK，最后写 REQ）；`hdl/board-genesys2/dpi_stubs.sv:125-131` 仅 `HOST_MODE == 0`（Kaiwu-Vast）分支启用，基址 `0x0fff_0000_1800`、偏移 `+0x00/+0x08/+0x10/+0x18/+0x20`；`hdl/host/dadao_tsi_host.cc:1416-1418` `--semihost-vast` 要求 `--profile=vast` 且 mailbox = `with_window(profile,"hmon").base() + kVastSemiMailboxOff`；`hdl/host/dadao_semi.cc:631-680` 用 `be64_load`/`be64_store` 确认大端、RESULT+ACK 16 B 写回。规范新增文字（偏移/字数/大端/仅 hmon/仅 Vast FPGA/guest 不可见/经 TSI/QEMU/gem5 不经）与源码逐项一致。`0x1800–0x1827`（40 B = 5×8）与 `0x1828–0x1FFF`（2008 B）划分正确，合计 2 KiB。`§6.2.1` SIGNATURE 保留区句补「仅 Kaiwu-Tiny 主 SRAM」并指回 `§1.1`，无矛盾。版本号仍 0.4.11，变更记录已加 2026-12-18 且注明「版本号不升」。`sdd/spec/.manifests.toml` sha256 `f1fcf590…` 与现场 `sha256sum` 一致。
- **披露核对**：`tdd/arch/hmon/check_hmon.py:139` 传 `ENV_PERM_SAVE = sram_base + 0x1800`（hmon base `0x0fff_0000_0000`），`tdd/arch/common/env/cfx_perm.inc:45-49` 显示 `ENV_PERM_SAVE` 起 9 cfx × 40 B、`ENV_PERM_NARROW_SAVE = +0x200`，与邮箱区间同偏移重叠属实；`tdd/unit/host/board_cfx_run.py:22` 明示「no semihosting, the Vast FPGA path has none」，当前板级 cfx runner 不经 semihost 路径，未见实际红。任务书「新发现/坑」如实披露并建议另立任务迁移测试侧 `ENV_PERM_SAVE`，未越界改实现/测试。该冲突为潜在（当前无实际红），不阻断本任务；建议主会话另立任务跟进。
- **约束核验**：① 只改 spec+manifest+任务书 ✅；② 版本号未升 ✅；③ 无合约/RTL/BootROM/固件改动 ✅；④ 变更记录已加 ✅；⑤ 门控全 rc=0 ✅；⑥ 无运行期/宿主路径 ✅；⑦ 完成区 ≤30 行 ✅；⑧ 状态改「待验收」✅；⑨ 第 1 轮自审已写 ✅；⑩ 测试侧冲突如实披露 ✅。
- **判决**：**Accepted**。所有验收命令独立重跑通过，事实核对与源码一致，约束无违反。测试侧 `ENV_PERM_SAVE` 同偏移重叠为潜在冲突（当前无实际红），建议另立任务跟进，不阻断本任务。
