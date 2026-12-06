# m19-chipyard-046: 100M `curCfx→pfBeatV/CE` 族收敛（合并实测后的下一族）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-045`（合并实测）、`m19-chipyard-038/039/041`
**可并行分片**：否（与其它 RTL 任务同文件串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无（base = master 含 038/039/041/043）

## 背景（045 合并实测，2026-12-07）

038+039+041 合并后（AltSpread）：

- 100M **−0.960 / TNS −494.8**（worst `qHead→memData` 10.648 ns）
- top-100 主族：**`gewu/curCfx→pfBeatV/CE` 52 条（−0.905）**、`curCfx→nextBeatHigh/CE` 17（−0.836）、`qHead→memData/D` 22（−0.960）
- 50M +2.498 已 MET

本任务只负责 **`curCfx→pfBeatV/CE`（及同源的 nextBeatHigh/CE）族**；总 100M 仍不承诺。

## 目标

1. 解析 `curCfx`（Gewu 当前 cfx）到 preFetch 有效/CE 的锥：找出为何 `curCfx` 进入 `pfBeatV`/`pfBeat` 的写使能，区分「必须同拍」与「可寄存/提前」。
2. 最小结构切法（单变量）：把 `curCfx` 派生的 prefetch 使能/beat 选择在 `sDec` 边界寄存（或 per-slot 预计算），把 `curCfx` 从 CE 前拿掉；必要时 +1 隐藏拍（预取填充，不影响指令周期）。
3. 100/50 标准 AltSpread；记录本族条数/最差 slack、整体 WNS（仅记录，不承诺总账）。
4. 功能 58/58、周期 21/21、semihost 5/8、arch 4、hmon 306、check-idl 275；可达 FAIL。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst path、族条数对比 045 基线；`EXIT=0/FLOW_OK`。
2. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/index-blobs/changelog/wuming-cycles。
3. **可达 FAIL**：去掉寄存/预计算 ⇒ 100M 或功能红；还原回绿。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端；一节点一变体。

## 约束

独立 worktree + 私有源树；与 044（只读）/045（测量）无写冲突；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
