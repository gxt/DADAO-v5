# m19-chipyard-044: 100M 总收敛与最终测量（038+039+041 合并后）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-038`、`m19-chipyard-039`、`m19-chipyard-041`（均已合入）
**可并行分片**：否（合并后的总测量）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：038、039 合入 master

## 背景（用户 2026-12-06 纠正）

100 MHz 是 **M19 的总目标**，不应由 038/039/041 各自背：
- 041 已清入口族（合入）
- 038 负责队列 CE 族（per-entry CE/valid）
- 039 负责 nextBeat/memData 族（low12/high33、memElem 窄化/拆拍）
- **总 WNS ≥0 的最终判定与合入后测量，统一由本任务负责**

## 目标

1. 在 **038+039+041 合并后的 master RTL** 上跑 50/100 两档（标准 AltSpread），给出最终 WNS/TNS、worst path、资源。
2. 若 100M ≥0 ⇒ 关闭 100M 目标；若仍 <0 ⇒ 用 top-100 族表定位剩余族，给「下一族」建议并交接（不在本任务里重开新族）。
3. 功能/周期：58/58、21 类 delta、semihost 5/8、arch 4、`check_tiny_hmon` 306、`check-idl` 275。
4. 更新 `docs/core-wuming-cycle-model.md`/契约（若周期变化）；门控全套。
5. 结论写任务书；100M 目标状态与遗留写清。

## 验收（逐条贴真实 rc/输出）

1. 100/50 WNS/TNS、worst path（源/目的/级数/CARRY4/route）、资源；`EXIT=0`/`FLOW_OK`。
2. 功能/门控全套；可达 FAIL（去掉 038/039 任一修复 ⇒ 100M 或功能红）。
3. 若未闭合：top-100 族表 + 下一族建议；不擅自开新 RTL 大改。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端。

## 约束

独立 worktree + 私有源树；三节点可并行（一节点一变体）；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
