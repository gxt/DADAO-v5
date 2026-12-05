# m19-fpga-033: 板级 TIMEOUT 13 例定位（gem5 已过 5 例优先）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-testcases-031`（gem5 结果）、`m19-gem5-032`（gem5 慢/挂结论）、`m19-chipyard-029`（RTL 冻结/新 bitstream）
**可并行分片**：否（板级单通道）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：5 例 gem5 已过者可先用 025 bitstream 诊断；其余等 031/032 结论 + 029 冻结

## 背景（用户 2026-12-05 裁定）

`m19-fpga-014` 板级 197 例中 **13 例 120 s 未退**。同 ELF 在 QEMU 上 **13/13 rc=0 且 console 逐字节一致**，但耗时并非都极短：6 例 0.020–0.156 s、`memcpy-1` 0.371 s、`long-long` 四例约 8.2–8.6 s、`memset` 14.97 s、`fread-fwrite` **53.48 s**。gem5 覆盖 10/13：

- gem5 通过（**板级专属**，优先）：`test-raise`、`test-iswctype`、`test-sincos-cos`、`test-round`、`test-fgets-eof`
- gem5 未完成（等 032 定性，5 例）：`test-memset`、`test-fread-fwrite`、`test-long-long`、`test-long-long-float`、`test-long-long-long`（terminated 无退出码）
- gem5 未测（等 031，3 例）：`test-long-long-int`、`atexit`、`memcpy-1`

已登记 **ISS-m19-006** 跟踪这 13 例板级超时。

## 目标

1. **优先 5 例**：在板上做最小复现（`dadao_tsi_host --rearm --load=<name>.bin@0x2000`，单例 120 s），判定挂点：guest 未启动 / 卡在 hmon/TSI / UART 丢帧 / 等待宿主服务。
   - 手段：`strace`/`dmesg`、UART 原始字节、host 端 `frames=` 统计、必要时用 JTAG 读 PC（授权内）。
2. 对 031/032 归为「gem5 也慢/挂」的例，判断板级是否同因；若同因，指出应由哪个任务修，不在本任务重复修。
3. 若根因是 025 bitstream 的时序/TSI 问题，给最小复现与修复方向；若 029 已合入，用新 bitstream 复测全部 13 例。
4. 结论落任务书：每例「板级挂点 + 证据 + 归属」；需要登记 issue 的给编号建议。

## 预算裁定（用户 2026-12-05）

7 例预算不足（memset / fread-fwrite / long-long / long-long-float / long-long-long / long-long-int / memcpy-1）在 FPGA 测试时**按指令数标定扩展预算**（≥600 s），不得再用 120 s 判超时；扩展预算内完成记 PASS 并备注预算值，仍不完成才记 TIMEOUT。

## 验收（逐条贴真实 rc/输出）

1. 5 例优先 + 后续例：每例板上最小复现命令、最后 console/帧统计、判定；不得把「120 s 未退」当唯一证据。
2. 若改 RTL/board 脚本：按组件补丁流程导出并跑 `check-patch-tree`（私有源根）、`--source-state chipyard`、`check-chipyard-decode`；新 bitstream 需记录 md5/资源/时序。
3. **可达 FAIL**：注入错误判据（如把某个 PASS 例判成挂起）⇒ 断言红；还原回绿。
4. 不接电/拔插；烧录/复位走 `--max-reburn 3`；不改 spec 正文、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；板上操作串行、每例记录 `attempts`；临时件与证据放任务目录；禁 `pkill -f`、禁 `git add -A`、禁 `git checkout/restore/stash` 还原；`fire` 隧道断开时留现场并记录，不无限重试。
