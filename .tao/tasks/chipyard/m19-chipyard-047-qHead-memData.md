# m19-chipyard-047: 100M `qHead→memData` 族收敛（qBeat 影子 / descLive 读口寄存）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-045`（合并实测）、`m19-chipyard-046`（同文件串行）
**可并行分片**：否（与 046 同改 `WumingCore`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：`m19-chipyard-046` 合入（同文件单写者）

## 背景（045 合并实测）

合并 RTL（038+039+041）100M **−0.960**，top-100 中：

- `qHead → memData/D` **22 条，worst −0.960**（10.648 ns，logic 2.415 / route 8.233 = 77.3%，25 级/CARRY4=2）
- 源全部 `qHead`；链路 `qHead → qBeat(qHead) → curOff → instIdx → qDesc → descLive → rIdx → RF → readA/readC/memData`

本任务只负责这一族；总 100M 不承诺。

## 目标

1. 解析 `qHead` 到 `memData/readA/readC` 的锥，确定 `qBeat(qHead)` 影子寄存、`descLive` 读口地址在 `sDec` 入口寄存、或 per-entry 预计算的可行性。
2. 单变量实现（0 拍优先；必要时 +1 隐藏拍）：把 `qHead` 从 `memData/readA/readC` 的 D/CE 前拿掉；不改 ISA/ABI。
3. 100/50 标准 AltSpread；记录本族条数/最差、整体 WNS（仅记录）。
4. 功能 58/58、周期 21/21 delta、semihost 5/8、arch 4、hmon 306、idl 275；可达 FAIL。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst、族条数 vs 045 基线；`EXIT=0/FLOW_OK`。
2. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/index-blobs/changelog/wuming-cycles。
3. **可达 FAIL**：去掉寄存/预计算 ⇒ 100M 或功能红；还原回绿。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试；一节点一变体。

## 约束

独立 worktree + 私有源树；与 046 合并串行；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
