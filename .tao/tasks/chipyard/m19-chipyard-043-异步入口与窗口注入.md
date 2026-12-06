# m19-chipyard-043: 异步入口 +1 拍与「+1 拍窗口注入」testbench

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-041`（入口 +1 拍/先 mask，已合入）
**可并行分片**：是（只改 GewuFile/测试基础设施；与 038/039 的 WumingCore 文件不相交）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景（041 复核遗留）

041 已把同步入口改为 +1 拍、先 mask，并用 `entryWindow` 在入口后一拍封锁 `io.intr.valid`。但：

- **异步入口仍同拍提交** + `entryWindow` 锁一拍（Tiny `asyncModel=false`，当前无时序影响；Vast 有异步源）
- **「+1 拍窗口内注入新中断源」没有功能级 testbench**：Tiny 无异步源、Vast 无窗口注入 hook；目前只有 static 断言（`entryWindow`/`no-lock`）+ `arch-hart-001` 覆盖「窗口封锁存在、不丢 pending」，**未被直接观测**

## 目标

1. 建**定向 testbench/注入 hook**：在入口 +1 拍窗口内注入新同步/异步源，断言：不重入、不丢 pending（ADR-0064 D3 粘滞）、入口向量/掩码顺序正确。
2. 评估并把**异步入口也统一为 +1 拍**（041 未做）；若确实无时序收益，给出 A/B 与理由，不改。
3. 回归：`arch-hart-001`（timer 异步 + pending）、`trap_ciii_cfx`/`escape`/semihost、58/58、`check_tiny_hmon` 306、`check-idl` 275。
4. 若改 RTL/固件：100/50 两档综合（三节点，单变量）；50M 不退化。

## 验收（逐条贴真实 rc/输出）

1. 新 testbench：旧行为（无窗口锁/同拍异步）⇒ 红；041 行为 ⇒ 绿；注入可见（rc/波形/日志）。
2. 异步 +1 拍 A/B（若实施）：WNS/功能对比；不改则给「无收益/无必要」证据。
3. 功能/门控全套；补丁 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs/wuming-cycles。
4. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端。

## 约束

独立 worktree + 私有源树；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
