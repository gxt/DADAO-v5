# m21-chipyard-036: wuqing ID 译码/操作数选择第二拍（`idSecondCycle`）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`/`035`（同组件串行；本件会改拍数，须在 034/035 的时序数据之后）
**可并行分片**：否（`WuqingId`/`WuqingCore`/`WuqingBuses` 单写者）
**预估**：16–24 h（含 2 次 100 MHz P&R 余量 + S12–S18 重标定）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

100 MHz 边界实测（同 032 dcp）：

- **ID 译码→`srcA` 选择**（`ibuf/head_inst → id2ex_srcA`）：**14.398 ns**（−4.606，23 级，route 89.6%）；
- ID 读口本身（`rf → id2ex_srcA`）只有 **7.034 ns**（+3.044）⇒ 超预算的是**译码结果 → 操作数选择 mux**这一段，不是寄存器堆。
- `WuqingParams.idSecondCycle` 目前是 `require(!idSecondCycle && !wbSecondCycle)` 守卫的**占位、未实现**（032 未置位）。

**wuming 有同类切法**（`m21-chipyard-008`）：把 `sExec` 的单周期「取指+译码+操作数读」拆成两拍，切点在**寄存器堆读**，让读地址/高扇出网变成寄存输出；实测 100 MHz −13.991 → −10.590，**全族 +1 拍**。wuming 是单发射状态机，wuqing 是 7 级流水，实现方式不同但“切点选在译码/读口之间”可直接借。

## 目标（本件只做这一件事）

实现 `idSecondCycle`：在 ID 内插一个寄存级，把**译码**与**操作数选择/读口**分开，让 `ibuf → 译码` 与 `译码 → srcA/srcB/srcC` 各占一拍；**全族 +1 拍**，并重标 S12–S18。

## 范围

1. `WuqingParams`：`idSecondCycle` 从占位改成真实开关（`true` 时启用 ID 第二拍）。
2. `WuqingId`/`WuqingCore`：新增 ID 子级寄存器（译码控制包、立即数、读口索引），第二拍做读口/前推/冒险判定；保持异常优先级与 scoreboard 语义。
3. 重标 S12–S18：按 032 的 275 镜像 trace 方法重测，写清各族 +1（或按实现的实际增量），更新 `docs/core-wuqing-microarch.md` §6.3/§1.3（若参数不变则不升版本号）。
4. **不改**其他级（EX/MEM/WB/前端）的时序与语义。

## 验收

1. 功能：275/275（签名槽+退出码，golden=wuming RTL）、031 trace 40/40；`cs.*`/`sc.*`/control-flow 代表例不回归。
2. **周期表**：S12–S18 全部重测；给出「+1 前后」逐项对照；275 的 cycle 报告与 `contracts/wuming-cycles.yaml`（若涉及）一致；文档回填与实测逐项一致。
3. 100 MHz 重新 P&R（同 flow），边界 probe 五组；记录 WNS/delay。
4. **族换源统计**：ID 译码族是否消失/换源；top-100 起始/终点。
5. 注入：关掉第二拍（`idSecondCycle=false`）⇒ 时序断言/探针 FAIL；`cp`+md5 还原回绿。
6. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + `docs/core-wuqing-microarch.md` + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-008-译码操作数读切段.md`（wuming 的切法与周期表）；
- `docs/core-wuqing-microarch.md` §6.2/§6.3、§1.3（`idSecondCycle` 占位说明）。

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
