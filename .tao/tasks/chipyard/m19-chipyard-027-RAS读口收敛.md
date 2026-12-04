# m19-chipyard-027: RAS 读口收敛——`ra` 回到 1 读 1 写（ISS-m19-003）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-023`（已验证）、`ISS-m19-003`
**可并行分片**：否（chipyard 组件单写者）
**预估**：6–10 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**派发条件**：`m19-chipyard-024` 合入（同组件单写者），且先于 `m19-chipyard-026`

## 背景（用户 2026-12-04 裁定：实现缺陷，必须做）

规范（`spec/SimRISC-00` §2.4）：`ra0` = `RACNT`/`MRPTR` 指针对；`ra1–ra63` = RegRAS（63 槽），`ra63` 恒为栈顶 ⇒ 架构上 `ra` **1 个操作数读口 + 1 个写口**。

现 RTL 额外做了 **2 个专用 tap**：`rf.io.raTopData := ra(io.raTopIdx)`、`rf.io.raOldestData := ra(io.raOldestIdx)`，使 `ra` 变成 **3 读口 = 3 棵 64 位 64:1 mux**。100 MHz routed 实测代价：

- `core/rf/_ras_io_topIdx[0]`、`core/rf/_ras_io_oldestIdx[1]`：**各 1025 负载**（单网 0.797 ns）
- 约 **2×1024 LUT**（约 3% 全设计），并加剧布线拥塞
- 模 63 折叠（`sum >= 63 ? sum-63 : sum`）与 `64 - racnt` 减法直接挂在读 mux 选择端

## 目标

1. **去掉两个 tap**，`ra` 只保留操作数读口；`top`/`oldest` 用寄存器维护：
   - `topReg`：PUSH/FOLD/DEC/REFILL/SPILL 的写入值已知；软件写逻辑 `ra63` 时按物理索引比较做写透传
   - `prevTop`（一格影子）：POP 时恢复新栈顶，避免同拍组合读
   - `oldestReg`：只在填满回绕/POP 时变化；仅 spill 路径（`memData := ras.oldest`）使用
2. 索引折算（模 63）不再位于读数据路径；`raTopIdx`/`raOldestIdx` 端口从 `WumingRegFile` 移除。
3. **语义不变**：`call`/`ret`/`FOLD`/`DEC`/`SPILL`/`REFILL`/`CONSUME` 行为与周期不变；`RASOF`/`RASUF` 精确异常（失败时 RA 与内存保持原状）。

## 验收（逐条贴真实 rc/输出）

1. `ra` 读口数 = 1（RTL 与综合后端口核对）；`raTopData`/`raOldestData` 不再存在；两根 1025 网消失（routed 后 `fo` 复查）。
2. 功能：45 图 + 零号 + `11-cfx` + 窄 `lr` 全 PASS；`arith/fma/mul/fpcvt/div` 计数不变；`check_tiny_hmon` 全绿。
3. **例外语义**：RASOF/RASUF 精确异常用例（压栈/弹栈失败 ⇒ RA 与内存不变，IP 指向 call/ret）逐条 PASS；软件写 `ra_i`（含 `ra63`/`ra0`）后读回正确。
4. **周期**：21 类周期与 023 终值一致（本刀不允许 +1）；`cs.eq` 不变。
5. **可达 FAIL ≥2**：① 去掉 `prevTop` ⇒ POP 后栈顶错（功能红）；② `oldestReg` 不更新 ⇒ spill 路径读错（红）；均 `cp`+md5 还原回绿。
6. 面积：LUT 减少量记录（预期 −2000 左右）；50 MHz WNS 不退化。
7. 补丁以**当前 master** 为 base 导出；`check-patch-tree`/`--source-state`/`check-component-changelog`/`check-index-blobs` rc=0。
8. 不改 spec；不升版本号；不接板；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用私有源树；同组件单写者（与 024/026 串行）。
