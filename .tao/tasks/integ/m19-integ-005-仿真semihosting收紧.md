# m19-integ-005: 仿真侧 semihosting 判定收紧为 `cfxha==3`（与 024 RTL 一致）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-007`（语义）、`m19-chipyard-024`（RTL 已收紧）
**可并行分片**：否（qemu/gem5/chipyard 三组件逐个落地，同组件单向）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**派发条件**：`m19-chipyard-024` 合入后；三组件写者空闲

## 背景（`m19-testcases-015` 实测）

`trap_semihosting` 用例发现：**仿真三方仍只按 `immu18[17:8]==0x3FF` 判定**，不看 `cfxha`：

- QEMU：`immu18 >= 0x3FF00`
- gem5：`(immu18 & 0x3FF00) == 0x3FF00`
- chipyard 仿真：`imm18(17,8) === 0x3FF`

而 `contract-semihosting §1` / `Kaiwu §5.1` 要求 **`cfxha == 3` 且** `immu18[17:8] == 0x3FF`，`m19-chipyard-024` 的 RTL 已按此收紧。若不改仿真，非 `cfx_hmon` 落窗口的 `trap` 在仿真走 semihosting、在 FPGA 走一般 trap（ILLI）⇒ **仿真与硬件不等价**，`trap_semihosting` 的反向断言（非 `cfx_hmon` ⇒ 一般 trap）无法四方通过。

## 目标

1. 三处实现按合同收紧：`cfxha == 3` **且** `immu18[17:8] == 0x3FF` 才是 semihosting；其它 `cfxha` 落窗口 ⇒ 走一般 trap（Tiny 未实现 ⇒ `ILLI`；Vast 进对应 cfx 向量）。
2. 导出补丁（qemu → gem5 → chipyard，逐组件单向）、各自构建冒烟。
3. `tests/inst/00-isa-design/trap_semihosting.S` 增反向槽：`trap cfx_umon, 0x3FF00` ⇒ 一般 trap 路径（与 `trap_ciii_cfx` 同口径），四方一致。
4. 回归：`trap_ciii_cfx`、arch 4 例、inst 代表集不变。

## 验收（逐条贴真实 rc/输出）

1. 反向槽四方逐字节一致（IDL/QEMU/gem5/chipyard），并证明**不**进 semihosting。
2. 正向槽（`cfx_hmon`）仍 PASS；`check-idl` 275+/275。
3. **可达 FAIL**：把某平台收紧条件删掉 ⇒ 反向槽红；还原回绿。
4. 门控：`check-patch-tree` 三组件段、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-case-ledger`、`--data-only` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；同一组件同一时刻一个写者（qemu → gem5 → chipyard 串行）。
