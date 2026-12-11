# m21-chipyard-037: wuqing WB 入队先做扇出/放置 A/B（再决定是否动结构）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`/`035`/`036`（同组件串行；本件以它们的时序数据决定是否还必要）
**可并行分片**：否（chipyard 单写者）
**预估**：4–8 h（A/B 两臂 P&R；若只做 A/B 不加 RTL）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

100 MHz 边界实测（同 032 dcp）：

- **WB 入队**（`mem/res_redirectAtWb_reg → mem/pushEntry_data_reg`）：**13.477 ns**（−3.537，27 级，route 81.7%）。
- `m21-chipyard-010` 的**负结论**（wuming）：写回 mux 压平无时序收益（50M −0.058、100M −0.372、LUT +374）——瓶颈在**扇出/放置**，不在逻辑深度。因此本件**先 A/B，不先改 RTL**。

## 目标

先回答“这 13.477 ns 是逻辑还是放置造成的”：

1. 统计该锥的高扇出网（`redirectAtWb`、`pushEntry` 相关，`FLAT_PIN_COUNT`，不是 `FANOUT`）与 LUT 级数；
2. 同载荷 A/B 两臂（同 RTL，仅 place/route directive 或 floorplan 不同）：
   - A：`place=AltSpreadLogic_high / route=Default`（032 基线）；
   - B：`place=Explore` 或指定区域约束（把 wb/mem 与 ras/scoreboard 分区），其余同 A。
3. 只在 A/B 证明“放置不是主因”时，才进入 RTL 方案（`redirectAtWb` 提前寄存 / pushEntry 数据 mux 拆分 / `wbSecondCycle`），并作为**同一件的第二阶段**单独复测。

## 验收

1. A/B 两臂各一份 routed 报告：WNS/TNS、同族 delay/级数/route 占比、post-place 值；两臂同一 payload（manifest md5 相同）。
2. 高扇出网清单（`FLAT_PIN_COUNT`）与逻辑级数；给出“逻辑 vs 放置”结论。
3. 若做 RTL：功能 275/275 + trace 40/40；周期不变（除非显式加 `wbSecondCycle`，那要按 036 的口径重标）；100 MHz 复测 + 边界 probe 五组 + 族换源统计。
4. 注入（若 RTL）：回退改动 ⇒ FAIL，`cp`+md5 还原回绿。
5. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
6. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-010-写回mux重组.md`（负结论与实测）；
- `.tao/archive/M19/m19-retrospective.md`（directive 不可互加、单次放置随机 ±0.2–0.9 ns）；
- `m21-chipyard-032` 的 100 MHz 报告与 `report_timing` probe 脚本。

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
