# m19-chipyard-040: 同步异常/异步中断入口的 10 ns 压力分析（只读）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-029`（v9 冻结；100M −0.702 与 top-100 族表）
**可并行分片**：是（只读分析，不改 RTL）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景（用户 2026-12-06）

用户指出：**同步异常和异步中断要处理的事都很多，10 ns 内完成有压力**。029 的 top-100 族表也显示：做了 per-entry CE 后，主族从 `d_cfxHa` 转到 **`asyncIntrMask/S`（51）** 与 **`trapNum/CE`（22）**。需要在 100 MHz 目标下，把「异常/中断入口到底要在一拍里做完哪些事」拆清楚，判断哪些必须同拍、哪些可以寄存/提前/拆拍。

## 目标

1. **列清单（RTL 逐项）**：同步异常入口（CFXTRAP、ILLI、CFXMEM、escape、trap、cfx 权限异常）与异步中断入口（mask、pending、ack、vector、jumpFlush、flush 队列/预取）各自在**入口拍**要完成的操作。
2. **路径族统计**：从 v9/A/rmg 的 routed `top_paths.rpt` 提取 `asyncIntrMask`、`trapNum`、`enterTrapTo`、`entryVector`、flush 相关路径：源/目的、logic/route、级数、CARRY4；给出每族最差 slack 与条数。
3. **同拍必要性判定**：逐项标注「必须同拍 / 可寄存 1 拍 / 可提前到上一拍 / 可改成投机+修正」；给出对指令周期/异常精确性的影响（以 spec 的异常入口语义为准）。
4. **候选切法**（按收益/风险排序）：例如
   - 入口向量/目标/帧地址提前寄存（decode 边界）
   - pending/mask 用 one-hot/预计算，减少宽 mux
   - CFXTRAP 与 trap 共用入口寄存器，延后非关键字段
   - flush/队列更新与入口向量分离拍
   每项写：预计省多少逻辑/route、加几拍、影响哪些用例/契约。
5. **结论**：给 038/039/后续 100M 任务一份优先级清单；**不改 RTL、不接板**。

## 验收（逐条贴真实 rc/输出）

1. 清单表 + 路径族表（条数、最差 slack、CARRY4、route 占比），数据来自真实 routed 报告。
2. 每项「同拍必要性」有 spec/RTL 依据（引用 `spec/DADAO-12`、`spec/Kaiwu`、`SimRISC-*` 对应节）。
3. 候选切法按收益/风险排序，注明拍数代价与语义影响。
4. 证据脚本固定「运行期证据目录内的 `run.sh`」（解析 top_paths 的脚本 + 输出），主树执行 rc=2。
5. 不改 RTL/spec/契约/版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`（只读 RTL/证据）；不接板；临时件放任务目录；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
