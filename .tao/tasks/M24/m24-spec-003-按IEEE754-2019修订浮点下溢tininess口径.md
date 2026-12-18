# m24-spec-003: 按 IEEE 754-2019 修订浮点下溢 tininess 口径

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本与核对四实现一致性）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #21（中，待裁）：`sdd/spec/SimRISC-07-浮点运算.md` 的「异常标志口径（IEEE 754-2019 §7.5）」段写明 `UF` 仅在结果 tiny 且 inexact 时置位、tininess 检测点 = 舍入后（after rounding），同时引用 IEEE 754-2019 §7.5；清单认为此处口径与 IEEE 引用自相矛盾，并称 IDL、gem5、RTL 按「舍入后」而 QEMU 按「IEEE」。用户 2026-12-18 裁定：**#21 按 IEEE 标准**；并明确上述两条须同时修订 spec。

核对事实（任务开始后须独立复核，不凭本段省略）：IEEE 754-2019 §7.5 对 binary 格式允许 tininess 在舍入前（before rounding）或舍入后（after rounding）二者择一，但同一实现须保持一致；现有 `idl/tools/idl_fp.py`、`idl/lib/fp.idl`、`sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch` 均以舍入后的结果判定 tiny；`sim/qemu/patches/target/dadao/helper.c.patch` 的 `fp_status_init` 也设置 `float_tininess_after_rounding`（须以实跑/代码与原版 IEEE 正文确认，如发现 QEMU 或任一实现实际行为不同，记录精确证据并另行处置，不得掩盖）。

## 目标 / 范围

1. 核对 IEEE 754-2019 §7.5 原文规定与四个实现（IDL、gem5、Wuming RTL、QEMU）实际 tininess 检测点；核对 `sdd/contracts/contract-fp.md`、`idl/lib/fp.idl`、`idl/tools/idl_fp.py`、`idl/docs/diff-vs-udb.md` 等所有相关口径表述。
2. 修订 `sdd/spec/SimRISC-07-浮点运算.md`（及相关段落，如 §1.3 各处 `UF` 描述、§2 运算/转换描述）：准确引用 IEEE 754-2019 §7.5（允许 before/after 二选一、实现须一致），显式写出本 ISA 选定的 tininess 检测点及其与四实现一致的口径（若四实现一致为 after rounding，则明确「本 ISA 选择舍入后」；若发现不一致，先在完成区列明事实与影响，不静默改 spec 迁就实现，必要时在任务书「待裁定」段提出）。
3. 同步归一化投影 `sdd/contracts/contract-fp.md` 中 `UF`/tininess 断言（保持与 spec 一致；不改语义范围）；如需同步 `uidl/lib/fp.idl` 等注释，仅做不改变实现的文字对齐（不改代码逻辑、不改变测试判据）。
4. 版本号：用户未授权升版本号，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按 `sdd/spec/README.md` 与 `sdd/process/Process-02` 的变更记录惯例记录内容改动，只写事实。
5. 验证：核对修订前后文本、`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；若 spec 改动触发相关文档/生成物同步，按门控要求同步并记录。若现有测试对 tininess 边界没有锁定，记录建议另立测试任务。

## 验收标准

1. spec 中 `UF` 与 IEEE 754-2019 §7.5 的关系不再自相矛盾：明确 IEEE 允许两种检测点且实现须一致、明确本 ISA 选定值（以四实现核对证据为准），contract-fp 投影同步；无版本号升级。
2. 四实现核对结果有真实代码/命令证据（含 QEMU `float_tininess_*` 设置与 IDL/gem5/RTL 判 tiny 位置），若发现任一不一致如实列出并在任务书「待裁定」段说明，不掩盖；无越界改实现/契约语义。
3. 所有相关门控 rc=0（`make check` 既有基线红逐行 diff 归因）；证据脚本落运行期证据目录内的 `run.sh`：默认 rc=0、至少 1 路文档断言/一致性检查注入红→`cp`+md5 还原→回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
4. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/SimRISC-07-浮点运算.md`、`sdd/contracts/contract-fp.md`、必要的同义注释/文档/任务书；不改实现代码/RTL/组件补丁/测试判据；不改版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释/文档遵循 `AGENTS.md` §9；不写运行期/宿主路径。

## 完成区

（待填写）

## 审阅记录

（待填写）
