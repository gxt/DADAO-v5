# m19-chipyard-048: 100M `d_cfxHa→entryPrevCfxR/R` 帧写族收敛（041 入口帧）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-045/046`、`m19-chipyard-041`
**可并行分片**：否（与 046/047 同文件，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：`m19-chipyard-046` 合入

## 背景（046 100M 实测）

046 后 top-100 新主族：**`d_cfxHa→gewu/entryPrevCfxR/R` 54 条 @ −0.891**（logic 1.126 / route 9.376，21 级，route **89%**），来自 041 的入口帧写（`entryPrevCfxR/entryPrevModeR/...`）。本任务只负责该帧写族。

## 目标

1. 解析 `d_cfxHa` 到 `entryPrevCfxR` 等入口帧寄存器的写路径；区分必须同拍与可寄存/预计算（041 已有 `entryPulse` + 锁存字段）。
2. 单变量切法：把 `d_cfxHa`/入口选择在 `sDec` 边界预计算并寄存，帧写用寄存值；0 拍优先，必要时 +1 隐藏拍；不改 041 的 mask-first/入口语义。
3. 100/50 标准 AltSpread；记录本族条数/最差、整体 WNS（仅记录，不承诺总账）。
4. 功能 58/58、周期 21/21、semihost 5/8、arch 4、hmon 306、idl 275；可达 FAIL。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst、族条数 vs 046 基线；`EXIT=0/FLOW_OK`。
2. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/index-blobs/changelog/wuming-cycles。
3. **可达 FAIL**：去掉寄存/预计算 ⇒ 100M 或功能红；还原回绿。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试；一节点一变体。

## 约束

独立 worktree + 私有源树；与 046/047 合并串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
