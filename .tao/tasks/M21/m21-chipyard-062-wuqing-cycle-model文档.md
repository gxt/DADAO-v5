# m21-chipyard-062: wuqing 周期模型独立成册（`docs/core-wuqing-cycle-model.md`）与微架构规格修订

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-055`（新结构周期重标）、`m21-chipyard-060`（最终验证/文档清理）、`m21-chipyard-058`/`061`（最终结构）；纯文档
**可并行分片**：否（文档单写者）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

- **FP 加减乘等待使用 `fpDivLatency`（新册 §2.5 观察）**：`WuqingMdu.scala.patch` 的 `fpWait` 对非浅层、非 FMA 的 FP 操作取 `fpLat = Mux(ib.isFo, fpDivFo, fpDivFt)`，`fpAddMulLatency = 9` 仅声明未使用；最终 275 镜像实测 `ftadd`/`ftsub`/`ftmul` `first_write` 最小 34（中位 36，n=25/18/15）、`foadd`/`fosub`/`fomul` 最小 63（中位 65，n=26/18/15），与 `ftdiv`/`fodiv` 相同，而 wuming 模型 B4 FP 加减乘为 7。本任务只记录观察，不改 RTL/口径；请主会话转用户裁定是否后续修正。
- **`gem5-minor-cycle-layering.md` 机器生成块文案**：块内 `wuqing` 状态行仍由 `sim/tools/gem5/gen_wuming_cycles.py` 输出「未标定」；本任务按文件范围约束未改 `sim/` 生成器，已在 §1 wuqing 行改指针并在生成块后加注；请裁定后续任务同步生成器文案（不改 Minor 口径）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` pass=23 fail=0。默认段：`doc_checks` 94/94 PASS（263 id 覆盖且逐 id `latency`/`gap` 与最终 275 镜像校准逐值一致；S5–S18 与 `WuqingParams` 源码默认值/elaboration 打印/微架构 §7 一致；聚合 3507716/537679/6.524 一致；无运行期路径/任务号；索引与引用存在），变更集仅 docs+任务书（`sdd/` 0 改），L1 门控 5 项 rc=0（`check-knowledge-refs`/`check-index-blobs`/`check-manifests-guard`/`check-task-number-refs`/`check-comment-refs`）。注入 3 臂（改 S13 数值/删 1 个附录 id 行/改 README 引用）均 FAIL（fail=1/2/2），`cp`+md5 还原后回绿且 md5 相等；各臂用独立 phase 目录，默认段产物不复用。
**修改文件**：`docs/core-wuqing-cycle-model.md`（新增）；`docs/core-wuqing-microarch.md`；`docs/README.md`；`docs/core-wuming-cycle-model.md`；`docs/gem5-minor-cycle-layering.md`；本任务书。
**验收结果**：新册 482 行（§1 测量/口径、§2 分类/S5–S18/偏置/与 wuming 差异/已知观察、§3 汇总、§4 聚合 CPI 与逐镜像分布、§5 维护与同步、§6 Minor 分层，附录 A 按 12 个 spec 册分组覆盖全部 263 id）；微架构 §6.3 改摘要并指向新册、§1.3/§5/§7/§9/§6.4 引用同步、§7 保留为同源参数面；wuming §7 与 gem5-minor wuqing 行、README 索引更新；`sdd/` 0 改、RTL/Gewu/wuming 代码 0 改；`**状态**`=待验收。
**新发现/坑**：① 最终 060 校准与 055 有 44 id 数据差（块复制/分类等 +1 拍，解码 537623→537679、span 3501073→3507716），本册按最终 060 证据；`ret` 重定向 gap 中位 15（n=20）而非旧摘要 14.5，已同步。② `WuqingMdu` FP 加减乘等待走 `fpDivLatency`（`fpAddMulLatency=9` 未使用）⇒ 实测 34/63，记入新册 §2.5 与待裁定，不改 RTL。③ `ldLatency`/`cfxLatency`/`redirectPenalty`/`wbToIdBypass`/`blockModel` 为参数面/参数 dump 标定值，非 RTL 等待计数输入。④ gem5-minor 生成块 wuqing 行由 `sim/` 生成器产出，未改生成器，块后已加指针说明。
**遗留问题**：① 待用户裁定：FP 加减乘等待是否改用独立参数/修 RTL（本任务不改 RTL/口径）；② 待后续任务同步 `sim/tools/gem5/gen_wuming_cycles.py` 的 wuqing 状态文案（本任务不改 `sim/`）。

## 审阅记录

#### 第 1 轮 engineer 自审
**方式**：自主逐行审查（新册正文/263 行附录、微架构修订、三处指针与证据脚本/注入还原）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 附录 `—` 图例原写「无写目的」不准确（`ld.o ra`/`ldm.o ra`/`rd2ra` 写 RA 组但无 `trace-wr` 记录） | ✅已修 | 新册 §1.2 与附录图例按 `trace-wr` 仅 `old≠new` 且覆盖 rd/rb/rf/FCSR/RAS 事件的口径说明 | `doc_checks` 94/94 PASS |
| S5 分族 `ret` 沿用旧摘要 14.5，与最终 275 镜像校准 15.0 不一致 | ✅已修 | 新册与微架构 §1.3/§5.4/§6.3/§7 统一 `ret 15（n=20，min 11/max 31）`，新册 §2.5 记口径变化 | `run.sh` S5/§7 锚点 PASS |
| 微架构 §7.1 旧/新 run.sh 口径叠加成矛盾句 | ✅已修 | 合并为「从 275 镜像校准记录核对…；全量 trace 复算由复测任务承担」 | `micro_s71_wording_clean` PASS |
| 新册未记录 FP 加减乘等待走 `fpDivLatency` 的实现观察 | ✅已修 | 新册 §2.5 记录证据与实测 34/63；任务书待裁定列明，不改 RTL | 默认段 PASS；待裁定已列 |
| gem5-minor 生成块 wuqing「未标定」行与允许文件范围冲突 | ⏸延后 | 不改 sim 生成器；§1 行改指针、块后加说明；任务书待裁定/遗留登记 | 范围检查 `sdd` 0 改；`layering` 锚点 PASS |

#### 第 1 轮 reviewer 验收
**重跑记录**（worktree 内执行，主树拒绝 rc=2 已实测）：
- 仓库根执行运行期证据目录内的 `run.sh` → `RESULT: pass=23 fail=0`，`RUN_RC=0`；默认段 `doc_checks` 94/94 PASS；L1 门控 5 项 rc=0（knowledge-refs/index-blobs/manifests-guard/task-number-refs/comment-refs）；注入 3 臂（改 S13/删附录 id/改 README 引用）均 FAIL（fail=1/2/2）→ `cp`+md5 还原回绿，md5 相等；各臂独立 phase 目录。
- 独立注入（reviewer 自选）：改新册 S13 实测 13→14 → `doc_checks` rc=1（`S13.measured_matches_live expected=13 actual=14`）→ `cp`+md5 还原 → rc=0，md5=71c6094607279ed9393d4686554d4f0f 一致。
- 独立核对：附录 263 id 全覆盖、逐 id latency/gap 与 060 `calib.json` 全等（0 差异）；§3.1 12 册 id 数/范围与附录全等；聚合 3507716/537679/6.524 与 `cycle-record.json` 全等；per-image CPI min 6.327/中位 6.459/max 12.756/均值 6.523 现场重算一致；S5–S18 与 `WuqingParams` 源码默认值/elab 打印/`relabel.json` 全等；275=263+12 补充镜像核实。
- 变更集 6 文件（5 改+1 新增）与完成区声明一致；`sdd/` 0 改；HEAD=3c24962ac 未动；未提交未 push；状态=待验收；完成区 ≤30 行无运行期路径。

**约束核验**：只改 docs+任务书 ✅；无 `.work`/任务号/宿主路径 ✅；数值来自 060 最终实测 ✅；不改 RTL/sdd ✅；`WuqingTinyAsyncConfig` 排除说明清楚 ✅；已知偏差①②如实记录 ✅。

**findings**（文档级小错，不阻断，由 architect 收尾提交直接改）：
1. 新册 §2.2 S7 注「gap=1 有 16,037 对」与 060 `relabel.log` 的 `n(gap==1)=16031` 差 6，应改 16,031。
2. 新册 §2.4「wuqing 单条 latency 中位 4–6、gap 中位 1–3」与附录/§2.1/§3.2 的 4–11、1–8 不一致（`add.si_riii_rb` latency 11、`add.o_orrr_bbd` gap 6），应改 4–11、1–6。

**判决**：**Accepted**。门控/注入/独立核对全过，约束无违反；上述 2 处为描述性注记数字笔误，不影响 S 表/聚合/门控，按文档级小错处置。可据此继续 M21 归档。已知偏差①（fpAddMulLatency 未用）与②（gem5-minor 生成块文案）已如实记入新册 §2.5 与待裁定，需用户裁定/另立任务，不阻断本任务。
