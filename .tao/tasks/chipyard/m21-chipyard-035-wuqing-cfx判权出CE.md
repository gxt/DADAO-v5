# m21-chipyard-035: wuqing cfx/例外判权移出 ID 的 CE（借 wuming 020/021）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-034`（RAS 读口收敛；同组件串行）
**可并行分片**：否（`WuqingCore`/`WuqingId`/`WuqingExecute` 单写者）
**预估**：6–8 h（含一次 100 MHz P&R ≈ 83 min）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点 P&R）

## 背景

100 MHz 边界实测（`m21-chipyard-032` 的 dcp）：

- `ras/entries_1_reg[3] → id2ex_ip_reg/CE`：**13.613 ns**（−4.246，30 级，route 86%）；
- 路径后段：MEM 例外脉冲 → `id/_mem_io_cfxAddr` → `id/ctrlReg_cfxHa` → **`gewu/id2ex_cfxPerm`** → `ntag` CE。

根因：`WuqingCore` 里 **`id.io.cfxPermDenied := gewu.io.permDenied`** 是组合回灌，Gewu 判权结果直接进 ID 的发射/CE 逻辑；再加上 `gewu.io.addr` 的选择依赖 `id.io.cfxHa`，形成 ID→Gewu→ID 的组合环。

**wuming 有同类结论**（`m21-chipyard-020/021`）：`curCfx→pfBeatV/CE` 78→0、semihost 第三操作数 `sDec`→`sExec`，做法都是**把 cfx 比较/判权从 CE 或组合路径上移走**（改成寄存/后移一级），而不是压平逻辑。

## 目标（本件只做这一件事）

把 **cfx 权限判定从 ID 的 CE 路径移到 EX**（或寄存一拍后再用），使 `id2ex` 的使能/CE 不再依赖 Gewu 判权；**不改拍数**（判权移到 EX 后仍同拍发 redirect；trap 帧仍 MEM 写）。

## 范围

1. `WuqingCore`：`id.io.cfxPermDenied` 不再组合驱动 ID 发射；ID 只做**静态可判**的译码检查。
2. `WuqingExecute`：在 EX 用 `gewu.io.permDenied`（或寄存后的结果）判权；拒绝时走已有 `exRedirect`（精确异常，IP 指向该指令）。
3. 保持 `cfx2rd`/`cfx2rc`/`trap`/`escape` 的异常语义与优先级（`CFXPERM` 与 `CFXESC`/`CFXREG` 不得混同，§5.5）。
4. 若必须寄存一拍，写清对异常现场（`excp_cause_ip`）的影响并证明仍指向正确指令。

## 验收

1. 功能：275/275（签名槽+退出码）、031 trace 40/40；cfx 专项（`trap_ciii_cfx`、`cfxtrap_deny`、`cfx2rd`/`cfx2rc`、`escape_ciii_cfx`、未实现 cfx 的 trap/escape）逐条 PASS。
2. **周期不变**：S12–S18 与 032 逐项一致（`cfx2rd` gap 3 等），275 cycle 不整体 +1。
3. 100 MHz 重新 P&R（同 flow），用 032 同款边界 probe 五组；记录 WNS/delay，**不要求本件 ≥0**。
4. **族换源统计**：`ras→id2ex CE` 是否消失/换源，top-100 起始/终点统计。
5. 注入：把判权改回 ID 组合（或去掉 EX 拒绝分支）⇒ 功能/时序断言 FAIL；`cp`+md5 还原回绿。
6. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` base+1 clean、changelog/index-blobs/knowledge rc=0；只改 chipyard patches + 任务书；不改 `spec/`/`contracts/`；不提交/不 push。
7. 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 参考（只读）

- `.tao/tasks/chipyard/m21-chipyard-020-*.md`、`m21-chipyard-021-*.md`（wuming 的 CE 族处置）；
- `docs/core-wuqing-microarch.md` §5.5（精确异常三段切）、§8（Gewu 边界，`ADR-0053`）。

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
