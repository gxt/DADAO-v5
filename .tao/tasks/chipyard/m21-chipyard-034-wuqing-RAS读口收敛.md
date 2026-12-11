# m21-chipyard-034: wuqing RAS 读口收敛（借 wuming 的方案）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-032`（时序基线/边界 probe 方法）、wuming `m19-chipyard-027`（方案来源，已归档）
**可并行分片**：否（`WuqingRas`/`WuqingCore`/`WuqingExecute` 单写者）
**预估**：6–10 h（含一次 100 MHz P&R ≈ 83 min）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景（100 MHz 边界实测，`m21-chipyard-032` 的 dcp 上复测）

wuqing 100 MHz 最差路径是 **RAS 读 → scoreboard/CE**：

- `ras/entries_1_reg[3] → ntag_3_41_reg[11]/CE`：**14.756 ns**（−5.303，30 级，route 87%）；
- `ras/entries_1_reg[3] → id2ex_ip_reg/CE`：**13.613 ns**（−4.246）；
- 形状：`entries(topPtr)`（63:1 mux）→ `WuqingExecute.callFold`（`callRetAddr === topAddr`，48 位 CARRY4）→ RAS 例外 → MEM 例外脉冲 → 回灌 ID 的 `cfxHa/cfxAddr` → Gewu 判权 → `ntag` CE。

**wuming 已解决过同一类问题**（`m19-chipyard-027`，已归档）：把 `ra` 收敛为 **1 读 1 写**，去掉 `raTopData`/`raOldestData` 两个专用 tap（原 1025 负载/网、约 2×1024 LUT、386 条 tap 网），改用**影子寄存器**：

- `topReg` = 逻辑 `ra63`；`prevTop` = 逻辑 `ra62`（POP 时恢复栈顶，避免同拍组合读）；`oldestReg` 仅 spill 用；
- 指数折算（模 63）移出读数据路径；
- 效果：tap 网 386→0、LUT −1606；周期 **+0**；但 100 MHz 当时仍 −4.526（属放置主导，见 `m19-retrospective` 教训）。

## 目标（本件只做这一件事）

把上述 **RAS 读口收敛**移植到 wuqing：`WuqingRas` 的 `io.top := entries(topPtr)` 改成**寄存的 `topReg`/`prevTop`/`oldestReg`**，`ra` 保持 1 读 1 写；**不改拍数、不改功能语义**。

## 范围

1. `WuqingRas`：新增 `topReg`/`prevTop`/`oldestReg` 影子；PUSH/FOLD/DEC/REFILL/SPILL/POP 的写入值已知时更新影子；软件写 `ra63`/`ra62` 走写透传（同 wuming）；`io.top` 由 `topReg` 驱动，`oldest` 由 `oldestReg`（`racnt==0` 时为 0）。
2. `WuqingExecute.callFold` 用寄存后的 top（不再吃 63:1 mux 输出）；`racnt` 语义不变。
3. 移除任何 `entries(topPtr)` 之类的组合读 tap；确认综合后 `_ras_io_top` 不再是 63:1 mux 源（或扇出显著下降）。
4. 不改 `WuqingRas` 的架构语义（RASOF/RASUF 精确异常、`ra0` 指针、spill/fill 行为）。

## 验收（每条要真实输出）

1. **功能不回归**：`tests/inst` 275/275（签名槽 + 退出码，golden=wuming RTL）、031 的 trace 40/40；RAS 专项（`call/ret`、FOLD、spill/fill、RASOF/RASUF、软写 `ra63/ra62/ra0`）逐条 PASS。
2. **周期不变**：S12–S18 复测与 032 逐项一致（尤其 `cfx2rd` gap 3、`ld` 8、`mul` 11、`div` 69）；275 的 cycle 报告不整体 +1。
3. **时序**：100 MHz 重新 P&R（同 flow：`synth=default / place=AltSpreadLogic_high / route=Default`），用与 032 相同的边界 probe 出 `ras→id2ex CE` / `ras→ntag` / `id2ex→mem/cur` / `mem/cur→mem/res` / `mem/res→pushEntry` 五组；**记录** WNS 与五组 delay，不要求本件达到 ≥0。
4. **族是否换源**：按 `m19-retrospective` 教训，必须报「原族是否消失、是否换源继续出现」（附 top-100 起始/终点统计），不能只报 WNS。
5. **可达 FAIL**：注入（去掉 `prevTop` 的 POP 恢复 / 不更新 `topReg`）⇒ 功能或时序断言红；`cp`+md5 还原 ⇒ 回绿。
6. 门控：`check-patch-tree`（私有树）0 problem、`--source-state` base+1 clean content=OK、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` rc=0。
7. 只改 `components/chipyard/{patches/**,series,changelog.md}` + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
8. 完成区 ≤30 行、无运行期路径；`**状态**` 改 `待验收`。

## 参考（wuming，只读）

- `.tao/archive/M19/chipyard/m19-chipyard-027-RAS读口收敛.md`（方案与实测）；
- `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingRegFile.scala.patch` 的 `topReg`/`prevTop`/`oldestReg` 实现（**结构参考，不复制代码**）。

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
