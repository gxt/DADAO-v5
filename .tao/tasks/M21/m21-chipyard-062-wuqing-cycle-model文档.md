# m21-chipyard-062: wuqing 周期模型独立成册（`docs/core-wuqing-cycle-model.md`）与微架构规格修订

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-055`（新结构周期重标）、`m21-chipyard-060`（最终验证/文档清理）、`m21-chipyard-058`/`061`（最终结构）；纯文档
**可并行分片**：否（文档单写者）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（只读源码/证据；独立 worktree 写文档）

## 背景

当前 wuqing 的周期口径分散在 `docs/core-wuqing-microarch.md` 的 §1.3 周期参数、§6.3 新结构周期重标、§6.4 历史记录、§6.5 频率记录与 §7 同源表中；没有类似 `docs/core-wuming-cycle-model.md` 的独立周期模型册。用户要求：新增 `docs/core-wuqing-cycle-model.md`（文件名与 wuming 册对应，合适），并相应修订 `docs/core-wuqing-microarch.md`，使架构规格与周期模型分离、引用一致、无重复矛盾。

## 目标

1. **新增 `docs/core-wuqing-cycle-model.md`**（参照 `docs/core-wuming-cycle-model.md` 的组织方式，但按 wuqing 流水线/实测口径写；不要照抄 wuming 数值）：
   - 头部：定位、真源关系（语义 `sdd/spec/SimRISC-0x`；结构 `docs/core-wuqing-microarch.md`；周期仅本册）、口径、状态、数值来源（唯一权威 = chipyard wuqing RTL trace 实测；gem5/QEMU 不得反填；`WuqingTinyAsyncConfig` 异步剖面测试专用、不入生产）。
   - 测量/口径定义：`WuqingTinyTraceConfig` + trace producer（`trace-ex` EX 入口、`trace-wr` 写口排空、`trace-retire` WB 提交）；`latency`（EX→最后一次写口排空）、`first_write`、`gap`（顺序后继 EX 拍差、非控制转移过滤）、多目的/块模型；275 镜像（537679 解码指令）、样本统计口径（中位/min/max/n；逐 id 的上下文方差）；旧结构数值仅历史引用 microarch §6.4。
   - 分类与结构模型：按流水执行/结构特性分类（简单整数/逻辑/比较/0 号旁路/条件写、控制转移与重定向惩罚、多周期整数 mul/div/rem、FPU 各单元、单次访存 ld/st、多元素 ldm/stm/块复制/分类、原子 lr/sc、cfx/Gewu/trap/escape/同步异常/异步中断边界）；给 S5–S18 新结构实测表（参数/实测/偏置/口径：S5 12、S6 1、S7 1、S12 10、S13 13、S14 71（窄 8/16/32=15/23/39）、S15 (34,63)、S16 15、S17 12、S18 (1,6,3)）；结构偏置（WB 单一提交+wbq：整数 +4/FP +2；blockModel `1×N+6×beats+3`；同步异常/escape `sCheck+sEvent+holding≥2+wbq 排空+redirect`；异步边界）。
   - 逐族/逐指令实测表：按 `sdd/data/opcodes.yaml` 的 `spec 册/助记符` 分组或附录逐 id 列出 263 条最终结构实测数据（`latency`/`gap` 中位与 min–max/n；无写目的/无 gap 样本用 `—` 并注明）；须覆盖全部 263 id、不遗漏；至少正文给类/族汇总表 + 附录给完整逐 id 表（或紧凑族表+完整附录）。数据取自当前交付的最终结构测量（final master 060 校验的 275 镜像 trace 校准数据；以现场证据为准，不写死未经核对的数）。
   - 聚合/CPI：275 镜像总 span **3507716** / 解码指令 **537679** / 平均 CPI ≈6.524（记录值非阈值）；逐镜像 CPI 分布记录；强调应用窗口 CPI 与单指令 latency/gap 不同口径。
   - 维护规则：谁改/怎么改/复测批次/与 `docs/core-wuqing-microarch.md》§6.3/§7、`WuqingParams` 的同步关系；禁止改语义（归 `sdd/spec/`）；不得从 gem5/QEMU 反填；若发现实现与参数口径不一致（如某单元等待用错参数）如实记入「已知偏差/观察」并在任务书待裁定，不改 RTL。
   - 核型号分层：与 gem5 Minor / `docs/gem5-minor-cycle-layering.md` 关系（Minor 为功能/时序参考、无逐拍回填；共享参数表在 microarch §7）。
2. **修订 `docs/core-wuqing-microarch.md`**：
   - §6.3 由当前大表/口径改为简短摘要 + 指向 `docs/core-wuqing-cycle-model.md`（保留既有 S5–S18 数值或摘要以不破坏 §7/ADR 引用；避免与新册重复两份易漂移；至少明确权威在 cycle-model 册，§7 表为同源参数面并引用新册）；§1.3 周期参数、§5/§7/§9 中 `§6.3` 引用同步改为指向新册/保留 §7 同源表口径；
   - 保持架构/结构判据/频率记录/历史记录内容完整，不丢事实；§6.4 历史保留历史定性并说明周期模型新册为准；不让 microarch 变成两份重复的实测表。
   - `docs/README.md` 索引新增 cycle-model 行并更新 microarch 描述；同步 `docs/core-wuming-cycle-model.md` §7 的「wuqing 待 RTL 标定」为指向新册；`docs/gem5-minor-cycle-layering.md` 的 wuqing 待标定行按新册更新为指针（不改 Minor 口径）。
3. 文档自检脚本（运行期证据目录 `run.sh`）：核对新册覆盖全部 263 id、S 表与 `WuqingParams` 源码/elaboration/微架构 §7 一致、聚合数字 3507716/537679/6.524 一致、无 `.work` 路径/任务号、docs/README 指针存在；注入（改一个数/删一节/改引用）⇒ FAIL、`cp`+md5 还原绿。
4. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、`check-comment-refs` 等 rc=0；`sdd/` 0 改；不改 RTL/Gewu/wuming 代码；不提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `docs/core-wuqing-cycle-model.md`（新增）、`docs/core-wuqing-microarch.md`、`docs/README.md`、`docs/core-wuming-cycle-model.md`/`docs/gem5-minor-cycle-layering.md`（仅指针/状态最小改）、任务书；不改 `sdd/`、`hdl/`、RTL 语义。
- `docs/` 正文不写 `mNN-*` 任务号、不写具体 `.work/**` 路径、不写宿主路径；数值来自最终结构实测（如有口径不确定写「已知偏差」/任务书待裁定）。
- 逐条以真实证据/文件内容核对；不编造/估算数字；长流程脚本落运行期证据目录 `run.sh`。

## 待裁定

- 如新册梳理中发现实现口径与 S 参数/预期不一致（例如 FP 单元等待参数未按预期选择），写本段列证据由主会话转用户，不擅自改 RTL/口径。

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
