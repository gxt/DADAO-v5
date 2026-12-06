# m19-chipyard-041: 同步异常/异步中断入口加一拍收敛（先 mask 新中断源）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-029`（v9 base）、`m19-chipyard-040`（入口 10 ns 分析）
**可并行分片**：否（与 038/039 同改 `WumingCore.scala.patch`，合并串行）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：`m19-chipyard-029` 合入（v9 base）

## 背景（用户 2026-12-06 裁定）

`m19-chipyard-040` 已证明：入口族的 `asyncIntrMask/S` 51 条 + `trapNum/CE` 22 + frame/D 10 + ip/CE 4 **共享同一个 21 级锥**，但 **logic 仅 1.284 ns、route 9.110 ns（87.6%）、CARRY4=0**，扇出网 fo=511/173/113/100/86——是**宽选择/使能网 + 布线**，不是逻辑深度。

用户裁定：
- **同步异常和异步中断都不需要卡在一拍内完成**；
- **优先考虑加一拍的方案**；
- **进入时先把新的中断源 mask 住**，再放开/更新状态，避免 +1 拍窗口内重入或丢中断。


> **数据口径（2026-12-06）**：029 v9 的 100M −0.702 / 50M +2.913 是 **pre-030** 参考值；本任务在**合并后的 RTL**（含 030）上重新测量，最终 timing 以本任务/后续测量为准。

## 目标

1. **mask 先行**：在入口（或 +1 拍的第一步）先置位 `asyncIntrMask`/pending 屏蔽，再更新向量/模式/curCfx；给出「新中断在 +1 拍窗口到达」的定向验证（不得重入、不得丢 pending）。
2. **入口 +1 拍**：把 `entryVector`、`trapTargetIdx/postEntryMode/permDenied/trapDenied`、帧写（cg4/cg5）按 040 的 C1/C2/C4/C5 拆到「sDec 预算 + 入口拍提交」两段；只对入口类 +1 拍，不增加普通指令周期。
3. **同步/异步统一**：同步异常（CFXTRAP/ILLI/CFXMEM/escape/trap）与异步中断（Vast `cfx_hart`）用同一套「mask→向量→状态」的 +1 拍顺序；Vast 需锁 `asyncKick` 1 拍。
4. **100 MHz 目标**：WNS ≥0；50 MHz 不退化（≥ +2.280）；若入口延迟变化影响周期/契约，按实测回填。
5. top-100 族表复测：入口族条数与最差 slack 必须显著下降；若主族转到别的，记录并交接。

## 验收（逐条贴真实 rc/输出）

1. 100 MHz routed WNS/TNS、worst path；50 MHz 不退化；入口族（asyncIntrMask/trapNum/frame/ip）条数与 slack 对比 040 基线。
2. 功能：58/58、21 类 delta 表、`trap_semihosting` 5 槽、`trap_ciii_cfx` 8 槽、`escape` 相关、arch 4、`check_tiny_hmon` 306。
3. **mask 先行注入**：在 +1 拍窗口注入新中断/异常 ⇒ 不得重入、不得丢 pending；去掉 mask-first ⇒ 红；还原回绿。
4. **可达 FAIL ≥1**：去掉 +1 拍/寄存器 ⇒ 100M 红或功能红。
5. 周期表/契约按实测回填；`check-wuming-cycles` rc=0。
6. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/changelog/index-blobs rc=0。
7. 不接板、不提交 git、完成区 ≤30 行；禁止长时盲试后端；三节点并行但一节点一变体。

## 约束

独立 worktree + 私有源树；与 038/039 同文件，合并串行（顺序 038 → 041 或按收益定）；证据脚本「运行期证据目录内 `run.sh`」；禁 `git checkout/restore/stash`、`git add -A`、`pkill -f`。
