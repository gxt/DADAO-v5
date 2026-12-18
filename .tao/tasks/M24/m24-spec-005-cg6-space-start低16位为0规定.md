# m24-spec-005: cg6 space_start 低 16 位为 0 规定

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本与平台几何核对）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
