# m21-testcases-001: 随机指令流差分方案调研（只调研，不实现）

**模块**：testcases
**项目里程碑**：M21
**依赖**：无（可独立并行；是 Minor/wuqing 接入**之前**要具备「随机生成合法指令流 + 多模型逐指令比对」的前置调研）
**可并行分片**：否（单一结论 + 单一任务书；内部按 TestRIG/DII/RVFI 三方向阅读可并行）
**预估**：3–4 h（无同类实测中位数、粗估；纯只读调研，不涉及构建/跑批）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（只读调研 + 读盘上契约）

## 背景

- 用户 2026-11-19 追加：接入 Minor/wuqing **之前**先具备「随机生成合法指令流 + 多模型逐指令比对」，否则流水线核差异会被定向向量掩盖。
- **TestRIG**（RISC-V International 官方）：QuickCheck 随机指令流，经 **DII 接口**喂两个实现，比对 **RVFI 式逐指令 trace**，不一致时自动收缩出最小反例。可借两点：① RVFI 式逐指令 trace 作比对载体（定位到哪条指令、哪个字段）；② 属性测试 + 自动收缩。
- 用户 2026-12-08 裁定 3：随机指令流差分**先调研分析，再决定**规模/形态/语言。
- 合法性约束来源必须从 `contracts/opcodes.yaml` + `contracts/legality_rules.yaml` 派生，**不照抄 RISC-V 约束**（DADAO 大端、四组寄存器、16 位立即数分片、cfx/cg 模型与 RISC-V 全不同）。

## 范围（只调研，不实现）

1. 评估 **TestRIG / DII / RVFI** 的可借鉴点与本项目落地成本。
2. 合法性约束来源从 `contracts/opcodes.yaml` + `contracts/legality_rules.yaml` 派生（不照抄 RISC-V 约束）。
3. 产出「调研结论 + 推荐方案 + 后续任务拆分（含预估）」。

## 接口规范

- 输入：`contracts/opcodes.yaml` + `contracts/legality_rules.yaml` + `idl/docs/trace-format.md` + TestRIG/DII/RVFI 公开资料（须有盘上/可溯源引用，不凭记忆）。
- 输出：调研结论文档**写死落点 `.tao/knowledge/m21-random-diff-research.md`** + 推荐方案 + 后续任务拆分（含逐件预估）。
- 约束：**不写生成器/执行器代码**；语言选择（Python vs Rust）只给结论不落地。

## 验收标准

1. 结论有盘上证据（TestRIG/DII/RVFI 的具体文件/接口引用）。
2. 合法性约束清单逐条溯源到 `contracts/opcodes.yaml` + `contracts/legality_rules.yaml`（不出现 RISC-V 约束原文照抄）。
3. 推荐方案含：**规模**（步数/例数）、**形态**（QuickCheck 属性 vs 直接随机 vs 覆盖驱动）、**语言**（Python vs Rust，含 >10⁷ 步/例或需并行 fuzz 的边界条件）、**比对模型组合**（谁做 golden）。
4. 后续任务拆分含逐件预估 + 依赖 + 可并行分片。
5. **注入 → FAIL → 还原 → 回绿（文档级，禁恒真）**：给结论文档的「合法性约束清单」**故意删/错一条**（如漏掉 `dst_rd0` 或把某 SBZ 规则改错）⇒ 逐条溯源校验 FAIL（清单与 `contracts/opcodes.yaml` + `legality_rules.yaml` 的 rule_refs 对不上）；`cp`+md5 还原 ⇒ 回绿。该断言证明「清单确实派生自契约」而非抄 RISC-V/凭记忆。

## 约束

只读调研，不写生成器/执行器代码；不改 `spec/`、`.tao/contracts/`、`contracts/`、`Makefile`；结论落盘到非运行期位置；不提交 git（或按主会话授权）。

## 待裁定

- **T1**：是否先立 infra 任务定义「DII 等价接口 + 逐指令 trace 格式」（`discussing.md` 原待定项）——本调研应给出结论（是/否 + 理由），最终由用户裁定。
- **T2**：`contracts/opcodes.yaml` + `legality_rules.yaml` 的「合法性约束」在随机生成器里如何落到可执行生成规则（static/dynamic 检查、SBZ、保留槽、`dst_rd0` 等），本调研只给方案不实现。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
