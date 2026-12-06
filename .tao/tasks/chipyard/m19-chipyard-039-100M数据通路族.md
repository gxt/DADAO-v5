# m19-chipyard-039: 100M 数据通路族收敛（nextBeat low12/high33 + memData 窄化/拆拍）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-029`（控制转移重排 v9，合入后作为 base）
**可并行分片**：否（与 `m19-chipyard-038` 同改 `WumingCore.scala.patch`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：`m19-chipyard-029` 合入

## 背景（用户 2026-12-06 裁定）

029 v9 的 100 MHz 为 **−0.702**；CE 锥之外，top-100 里还有一族**数据通路**几乎同长（0.05 ns 内）：

- `nextBeat = {…}` 的 45 位 `+1`（`pushBeat+1`，12 个 CARRY4；`nextBeat` slack 约 −0.626）
- `qBeat_0_reg[0] → memData_reg[59]`（rmg 版 −0.614）
- `memElem_reg[2] → memData_reg[30]`（−0.661；64 位地址加 + 61 位比较 + 字节 lane mux）
- 本配置 `addrBits=48`、`beatBits=45`、8 字节省略 3 位


> **数据口径（2026-12-06）**：029 v9 的 100M −0.702 / 50M +2.913 是 **pre-030** 参考值；本任务在**合并后的 RTL**（含 030）上重新测量，最终 timing 以本任务/后续测量为准。

## 目标

1. **nextBeat low12/high33 拆分**：每拍只对低 12 位 `+1`（3 个 CARRY4）；high33 仅在低 12 位回绕（4096 beat = 32 KiB）时进位；`high+1` 的预计算可后置，先做拆分。
   - 所有读点重组：`pfBeat=nextBeat+pfLive`、`pfOldBeat===nextBeat`、`sFreq` 重定基、打印/比较；漏一处会错位一个 beat。
2. **memData/访存地址窄化**：把 `memElemAddr` 的 64 位加 + 61 位比较拆成 **12 位低段 + 预计算高段相等**（carry12 修正）；`extractElem/laneOrder` 的 64 位 mux 若仍差，拆到独立拍（访存类 +1 拍）。
3. **本族收敛**：本任务只负责本族；**总 100 MHz WNS ≥0 由 `m19-chipyard-044` 在合并后统一判定**；50 MHz 不退化（≥ +2.280）。
4. top-100 族统计与 038 共用一份；若 CE 族仍更差，先等 038 合入后再 rebase。

## 验收（逐条贴真实 rc/输出）

1. 100 MHz routed WNS/TNS、worst path、资源；50 MHz 不退化。
2. 功能：58/58、21 类 delta 表、`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、arch 4、`check_tiny_hmon` 306。
3. **可达 FAIL**：去掉拆分/窄化 ⇒ 100M 或功能红；还原回绿。
4. 周期表若访存 +1 拍，按实测回填并注明；`check_cycles` rc=0。
5. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs rc=0。
6. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端；三节点并行但一节点一变体。

## 约束

独立 worktree + 私有源树；与 038 同文件，合并串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
