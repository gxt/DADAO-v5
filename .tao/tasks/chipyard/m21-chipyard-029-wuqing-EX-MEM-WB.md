# m21-chipyard-029: wuqing EX/MEM/WB + 访存 + 写回队列 + RAS + 精确异常

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-028`（前端 F1/F2/IBuf + ID）
**可并行分片**：否（`WuqingCore` 单写者；是 030 的前置）。派单时可拆 `029a` EX/控制/异常、`029b` MEM/原子/帧、`029c` WB/wbq/RAS/提交（编号另行），本件不现在重编号
**预估**：32–56 h（粗估；写回队列 + 多元素访存 + 精确异常是大件）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树）

## 背景

`docs/core-wuqing-microarch.md` §2.5–2.7 定义 EX/MEM/WB 三级；§3 差异 W2（`rd0`/`rb0`/`rf0`/`ra0` 特殊）、W3（`rrrr` 双目的）、W4（`ldm`/`stm` 多元素 + 写回队列）、W9（Tiny 无 cache/MMU 直连 SRAM）、W13（`lr`/`sc` 原子）；§5.2（写回队列）、§5.4（控制转移冲刷）、§5.5（精确异常三段切）。本件让「单周期整数 + 访存 + 控制转移 + 精确异常」的**基础核**能跑指令。

## 范围

1. **EX（execute）**：整数 ALU（加/减/逻辑/比较/移位/轮转/位操作/扩展）、地址生成（`rb[47:0]+imms12`）、控制转移目标（`ip+(imms18<<2)` / `rbHA+rdHB+(imms12<<2)`，整 64 位写 `rb0`）、8 种条件判定、RAS 压/弹判定、发射到多周期单元（030 的占位接口）。
2. **MEM（memory）**：单元素 `ld.*`/`st.*`（大端车道 + MALIGN）、`ldm`/`stm` 多元素迭代（部分生效不造回滚）、`lr`/`sc` 原子（1 项保留 `resv{addr,width}`）、`fence` 排空屏障、`trap` 帧写 + `cfx2rc` 写 + `escape` 出口意图读（Gewu 端口）、**MemRAS**（`ra0.MRPTR≠0` 条目读、`ret` 目标在 MEM 得出）。
3. **WB（writeback）**：写口仲裁（每 bank 1 写/拍）、特殊 0 号（`rd0` 丢弃/`rb0` 由 ip 另路/`rf0` 掩码写/`set.w` 等 16 位 lane 写）、**写回队列 `wbq`**（`rrrr` 2 目的、`ldm`/块复制 N 目的摊拍）、RAS 更新（`ra63`/`RACNT`）、提交（`ip` 顺序 +4 / 控制转移、Gewu 提交事件、中断边界、`redirect`）、**接收 Gewu `redirectReq`/`redirectTarget` 并在 WB 转 `redirect`/flush**（`ADR-0053` D4）。
4. **精确异常**：ILLI/MALIGN/RASOF/RASUF/CFXMEM/CFXPERM，三段切（EX 判定 → MEM 写帧 → WB 提交 + flush）。

## 接口规范

- 输入：`docs/core-wuqing-microarch.md` §2.5–2.7/§3 W2–W4/W9/W13/§5.2/§5.4/§5.5、`spec/SimRISC-01/04/06/12`、`ADR-0053`（Gewu）、`ADR-0054`（`lr`/`sc`）。
- 输出：`generators/dadao-wuqing/src/main/scala/wuqing/{Execute.scala,Memory.scala,Writeback.scala,WbQueue.scala}.patch`（或等价拆分）。
- 约束：只结构参考 Rocket/wuming，不复制代码；不改 `spec/`、`contracts/`、`.tao/contracts/`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 单周期整数指令（`add`/`sub`/逻辑/比较/移位）流水执行、结果正确。
2. `ld.*`/`st.*` 访存正确（大端 + 各宽度 + MALIGN 投递）。
3. `ldm`/`stm` 多元素迭代 + 部分生效（越界先写已处理元素）。
4. `lr`/`sc` 原子（1 项保留、命中/未命中）。
5. 控制转移 `br`/`jump`/`call`/`ret` 目标正确 + 冲刷（惩罚 4 拍）；MemRAS 条目读、`ret` 目标 MEM 得出。
6. 写回队列：`rrrr` 双目的 / `ldm` N 目的正确摊拍写回。
7. 精确异常：ILLI/MALIGN/RASOF/RASUF 三段切、commit 前指令完成、之后全 flush。
8. **用例集限单周期整数/访存/控制/异常**，排除 `mul/div/rem/fp*/fpSlow/FMA`（030 范围）；撞上按 **KNOWN-GAP** 登记不判红。
9. 验收引用 `m21-chipyard-027` 的 `WuqingTinyConfig` Verilator harness；§7 参数（`redirectPenalty`/`wbToIdBypass`/`memToExBypass`/`block_model`）按 027 参数面取值、不硬编码；断言固化在运行期证据目录 `run.sh`（现场计数、主工作树拒绝 rc=2、注入段）。
10. **注入**：回退某修复（如 MALIGN 改回 panic / `rrrr` 单写回）⇒ 断言 FAIL；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/chipyard/{patches/**,series,changelog.md}`（+ 本任务书）；新增/修改补丁必须登记 `components/chipyard/series`、追加 `components/chipyard/changelog.md`；私有 chipyard 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：`ldm`/`stm` 的写回队列深度 `wbqDepth=4` 是否够最坏 63 元素——单发射 + 每拍 1 元素，队列只缓冲「已进 MEM 未出 WB 的条目」，深度 4 应够；若实测不够再调（§5.2 已注明 `wbqDepth=4` 是初值）。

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
