# m21-chipyard-060: wuqing 收尾验证断言/定向覆盖与文档清理

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-058`（合入后执行；同组件单写者，不并行）
**可并行分片**：否（`WuqingCore`/`WuqingId`/`WuqingWriteback`/docs）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景（M21 收尾遗留，均来自已验收任务的非阻断 finding）

1. **ISS-m21-023**（051/050）：前端 `s0Valid` 的 `drain === 0.U` 门无定向断言覆盖；去掉该门后 125+188 前端套件与 275/40 仍绿（仅时序差）。需补 HOLD+OOO 响应+重定向的在飞响应污染断言（恢复该门应 FAIL）。
2. **ISS-m21-024**（051）：第三源读拍结构断言缺口——把 `io.outSrcC` 的 thirdPhase mux 改恒 0 后行为 bench 红（third srcC 期望 0x55 实际 0）但 `struct_check` 仍绿；补结构断言钉输出 mux。
3. **ISS-m21-025**（053/054）：恒真/冗余 RTL 断言共 5+6 条（`WuqingWriteback`/`WuqingWbQueue`/`WuqingCore` 的 `when(mduResFire&&inYoung) assert(isYounger)`、`when(fire) assert(!rasConflict)`、`when(fire){when(isRasOp) assert(!rasWEn)}`、`assert(!(rfWe&&popIsRa))`、`when(rfWe) assert(PopCount(rfIdxOh)===1)` 及 054 的 6 条 kill 断言）：逐条改为可达条件或删除（保真正不变量断言可达 FAIL），更新 struct_check/注入。
4. **ISS-m21-022**（044/053）：`pushKilled` 入队门无测试覆盖；053 重构 MDU 写回后复核该门是否仍存在/仍有必要；若已由 WB 提交边界/seq 队列替代，补证据后关闭 issue；若仍存在，补定向例。
5. **048 遗留**：FCSR `pushYoung` 修复缺定向例（年轻 FP 入 wbq 后被重定向丢弃、ffs 不写 FCSR）；补定向例（053/054 新结构后语义位置按当前 `WuqingWriteback` 实现）。
6. **PipeHarness**（051 遗留）：`WuqingPipeHarness` 仅保编译，未接新 `ex2mem`/前推链；显式退役并从配置/注释清理，或接回 SoC 级等价断言（二选一，说明理由）。
7. **文档/证据脚本订正**（055/056 非阻断）：
   - 056：附录 B 第 7 条 `ex.io.rf0InFlight ← wb.io.rf0Push/rf0Pending` 与实际 RTL 不符（实际由 `ex2mem/mem2wb/mem.cur/nbusy` 串行化）、§2.3「ID 寄存后驱动 Gewu addr」与 IBuf 头译码实现表述差异；§6.5 3 条 44 级 `head_inst→head_inst` 归类叙述订正；`timing_audit` 的 `no_failing_50_rule` 100 MHz 支恒真项按频拆分或删除（50 MHz 支保留真实绑定）。
   - 055：运行期 `relabel.py` F1（块传送样本未滤 `exc=1`）/F2（空转循环）在后续证据脚本清理（不改交付数值；若任务运行期脚本不随仓库，记录已修版本）。
   - 054：异步证据 `acks==13`/checkpoint 20 为设计常量，改为从 `async_cases.S` 现场派生（若有可执行入口）。

## 目标

逐项闭环上述 7 项；不改变任何架构语义/功能；每一项有可核证据（断言注入红/还原绿或复现闭合），全部完成后关闭对应 open issue（ISS-022/023/024/025）并在任务书列出。

## 验收

1. 275/275 签名 + 40/40 trace 零差；既有前端/ID/冒险/WB/异步专项不回退（`run.sh` 默认全绿）。
2. 各项均可达 FAIL：
   - 023：恢复删 `drain` 门的注入至少一条断言红；
   - 024：把 `outSrcC` mux 改恒 0 ⇒ struct_check 红（或新断言红）；
   - 025：清理/改可达后的不变量断言仍有可达 FAIL 路径（对每条保留断言给注入或说明为什么删除）；不保留恒真断言；
   - 022：给出 `pushKilled`/替代机制的实际覆盖证据或关闭依据；
   - 048 FCSR：年轻 FP 被丢弃后 FCSR flags 不变的定向例（注入去掉抑制 ⇒ 红）；
   - PipeHarness：退役/接回后构建与证据验证；
   - 文档/脚本订正可由 diff/grep/检查脚本核验，`timing_audit` 不再有恒真支。
3. 输入绑定：改 RTL/证据脚本后从交付源重建 verilog+SoC sim，证据 SV 与私有树新构建逐 md5 对账（禁同源自比）、`trace-id` 一致=0、新建 sim 实跑全部证据。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` chipyard base+1 clean `content=OK`、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；不改 Gewu/wuming；不提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 更新 `issues-m21.yaml` 中已闭环的 022/023/024/025（status/resolved 证据按现行格式，需 reviewer 复核）由主会话/architect 收尾处理，本件在完成区列出每项证据。

## 约束

- 只改 chipyard wuqing 补丁/证据/文档/changelog/任务书；不改语义；不改 `sdd/`；不改 Gewu/wuming。
- 组件补丁私有树 `make_patch`；证据脚本运行期证据目录 `run.sh`；后台/日志/`*_EXIT`；工具坑：sims/verilator 仿真 `default` 目标，JOBS=32，测试并发核数×3/4。

## 待裁定

- 无（各项均来自已验收 finding；PipeHarness 退役/接回由工程师给出最小方案并在完成区说明）。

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
