# m24-spec-009: 修复浮点下溢 tininess 口径与契约/IDL 同步

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（规范/契约/IDL 语义单写者）
**预估**：2–4 h
**档位**：大改/契约（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 #21 未修（实测）：`fo2ft(0x380fffffef800000)` 结果均为 `00800000`，QEMU 置 `UF|NX`（0x18），gem5 只置 `NX`（0x10）。复审指出 `sdd/spec/SimRISC-07-浮点运算.md` 第 84 行把 after-rounding tininess 写成「按目标格式舍入后结果为零或次正规数」；IEEE 754-2019 要求在**指数范围无界**舍入后判断 tiny，两者在最小正规数附近不同；QEMU 符合 IEEE。复审建议：既然用户已裁定按 IEEE 754-2019（2026-11-12/2026-12-18），应改规范定义、IDL、gem5 和 RTL 公共舍入函数并去掉 `hdl/tools/chipyard/fp_unit/unit_run.py:185` 的 `is_uf_boundary` 豁免（gem5/RTL 实现另立耦合任务，本任务先修规范/契约/IDL）。

## 目标 / 范围

1. 独立核对 IEEE 754-2019 §7.5 原文与当前 spec/contract-fp/IDL（`idl/lib/fp.idl`、`idl/tools/idl_fp.py`、IDL 文档/夹具）的 tininess 口径；用最小算例验证 `0x380fffffef800000` → f32 在 after-rounding(IEEE unbounded exponent) 下应置 UF|NX（以 IEEE 文本/独立推导为准，不盲从复审/实现）。
2. 修订 `sdd/spec/SimRISC-07-浮点运算.md`（及引用处）、`sdd/contracts/contract-fp.md`、`sdd/spec/SimRISC-00`/IDL-ISA 相关口径段（如需要）与 `sdd/spec/.manifests.toml` sha256 锁；同步 `idl/lib/fp.idl`、`idl/tools/idl_fp.py` 及必要 IDL fixture/文档，使 IDL oracle 的 tiny/UF 判定与 IEEE after-rounding 定义一致（不改指令编码/语法/其它语义）。不升版本号；记录「内容改（版本不变）」。
3. 补可达 FAIL 测试/自检：构造复审算例及最小正规数边界（`0x380fffffef800000`/`fo2ft` 等），旧口径下红、新口径绿；至少 1 路 `cp`+md5 还原注入验证门控/测试可真失败；不改 gem5/RTL/QEMU 实现文件（分别由依赖任务处理），但要在完成区写出对下游任务的精确口径要求（含 `hdl/tools/chipyard/fp_unit/unit_run.py` 豁免移除）。
4. 门控：`check-spec-drift`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-spec-refs`/`check-spec-cite-targets`/`check-contract-spec-facts`/`check-idl-parse`/`check-idl-sync`/`check-idl-exec-anchor`/`check-idl`（可跑范围）/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不改版本号；若发现 IEEE 解释/口径仍有歧义写「待裁定」。

## 验收标准

1. spec/contract-fp/IDL 对 after-rounding tininess 的定义与 IEEE 754-2019 精确一致（指数无界舍入后判断），删改错误措辞并与四实现实际行为核对结论写清；IDL 同步且测试夹具一致；不升版本号。
2. 新边界算例在旧口径红、新口径绿；受影响 spec/IDL/证据门控全绿或既有基线红逐行归因；变更集仅 spec/contracts/IDL/manifests/任务书，不触 gem5/RTL/QEMU 实现。

## 约束

- 允许改：`sdd/spec/SimRISC-07*`、`sdd/spec/SimRISC-00*`、IDL-ISA 规范文档、`sdd/contracts/contract-fp.md`、`sdd/spec/.manifests.toml`、`idl/**`、必要测试/fixture、本任务书；不改 gem5/QEMU/RTL/LLVM/内核实现与版本号；不 commit/push；临时目录 `AGENTS.md §8`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
