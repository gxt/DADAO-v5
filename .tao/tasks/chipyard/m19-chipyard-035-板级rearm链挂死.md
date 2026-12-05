# m19-chipyard-035: 板级 rearm 链挂死定位与修复（19 例链 → strtol 必挂）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-fpga-033`（双 bitstream 复现与证据）
**可并行分片**：否（板级/单写者）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无（先做 host/日志分析；板上动作前确认 033 复核无板级进程）

## 背景（用户 2026-12-05 裁定 A）

`m19-fpga-033` 在 025/034 两版 bitstream 上复现：连续 `--rearm` 链跑到约 **19 例**后，`strtol` 例必挂 30 s：

- console 0 B、`VERSION=1`、`tohost/fromhost=0`、`EXIT_BLOCK=0`
- 034 trace：1779 次 tohost 轮询、**0 次 guest 请求**
- 挂后新 release 也 rc=124（核不在 power_wait）⇒ 卡在首个 semihost 之前
- 单例/短链（alone/tail8/hello19/first11）全 PASS；025 2/2、034 1/1
- **030/026 未修复**；014 的 13 例 TIMEOUT 多半是这条链造成的假超时

用户裁定：**A** —— 先修 rearm 链，再跑 `m19-fpga-015` 全量 274；不采用「周期性重烧」绕过。

## 目标

1. **最小复现**：固化「19 例 rearm 链 → strtol 挂 30 s」脚本；尝试缩短链长/改变用例顺序，定位触发条件（rearm 次数、上一例退出状态、时序窗口、特定用例）。
2. **定位**：区分 host `--rearm` 与 guest/hmon 的握手竞态：
   - host 清 MAILBOX/VERSION/EXIT_BLOCK/tohost/fromhost 的时机，与 guest 从 power_wait 启动/首个 semihost 的先后；
   - hmon 固件 rearm 路径（是否漏清/漏等某状态、是否在首个 trap 前死等）；
   - 若与 029 相关，给出 A/B（029 分支 vs master）证据。
3. **修复**：host 工具、RTL 或 hmon 固件的最小修复；若改 BootROM/固件，按既有流程重建 canonical hex、重建共享 sim，并在 025/034 板上验证。
4. **回归**：>2 倍阈值的长链（建议 **40 例**）在仿真与板上连续 PASS；单例语义与现有套件不退化。
5. **工具修复**：`board_app_run` 超时丢弃 partial console/stderr —— 改为落盘，便于以后 TIMEOUT 取证（与本任务同批修）。
6. 结论写回任务书，状态置「待验收」；`ISS-m19-006` 不关（链修好后更新其 resolved 说明）。

## 验收（逐条贴真实 rc/输出）

1. 最小复现脚本：旧代码 19 例链必挂（≥2/2）；修复后 40 例链 **PASS**（墙上时间、每例 frames/tohost 计数）。
2. 根因说明到「哪个状态/时序窗口」；修复 diff 最小，不改变 ABI/契约语义。
3. 若改固件/RTL：bitstream/共享 sim 重建，`check-patch-tree`（私有源根）、`--source-state`、`check-tiny-hmon`、`check-idl` 全绿。
4. **可达 FAIL**：注入旧行为（或去掉修复）⇒ 19 例链红；还原回绿。
5. 单例回归：13 例 TIMEOUT 相关例在修复后按正常预算复跑（raise 300 s、慢例 600 s）。
6. 不改 spec 正文/不升版本号/不提交 git；板上不上下电、`--max-reburn 3`；完成区 ≤30 行。

## 约束

独立 `git worktree`；私有源树；板上单通道，与 033 复核串行；证据脚本固定为「运行期证据目录内的 `run.sh`」；禁 `git checkout/restore/stash` 还原、`git add -A`、`pkill -f`；临时件放任务目录。
