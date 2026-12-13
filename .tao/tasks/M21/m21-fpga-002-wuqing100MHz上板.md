# m21-fpga-002: wuqing 100 MHz bit 重建 + 板上 275/fuzz

**模块**：fpga
**项目里程碑**：M21
**依赖**：`m21-chipyard-047`（当前 canonical）、`m21-chipyard-040/041/042`（结构整改）、`m21-fpga-001`（板锁/装载链）、`m21-testcases-016`（fuzz board 腿）
**可并行分片**：否（单板 + 同一 bit）
**预估**：8–12 h（含一次 100 MHz P&R + 板测批跑）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地 + Genesys2 板

## 背景

`m21-fpga-001` 上板用的是 `m21-chipyard-032` 的 50 MHz 旧网表；**036–047 的流水线/时序改动都没有进 bit**。当前 047 的 canonical candidate 是 **+0.011 ns**（余量 11 ps），按 M19 口径上板要求 **100 MHz WNS ≥ +0.5 ns**，所以本件要等 040/041/042 的结构整改把余量做厚后再做。

## 目标

1. 用**当前 master** 重建 `WuqingTinyFPGAConfig` 100 MHz bit（canonical flow：`runtimeoptimized / AltSpreadLogic_high / Explore`），确认 **WNS ≥ +0.5 ns**（不足则记录并停，不烧板）。
2. 烧到 Genesys2（`.dadao/board.lock`；编程前 `ps` 检查；失败重烧 ≤3 次）。
3. 板上跑 `tdd/inst` 全量 **275**（`01-load-store` 38 是其中子集，可先作冒烟再跑全量，不重复计数）；签名/`EXIT_BLOCK` 与 wuming golden 对照。
4. 板上跑 fuzz 主线 **30 例**（复用 `tdd/fuzz` 的 board 腿），签名/QEMU 对照。
5. trap-mode 不在本件（hmon 语义另批）。

## 验收

- bit 来自当前 master 补丁集（`check-patch-tree` 0 problem、`--source-state` OK）；WNS ≥ +0.5 ns，报告与 bit md5 落证据。
- 板上 275/275（含 `01-load-store` 38/38；不把子集重复计入总数）；fuzz 30/30；每例 `EXIT_BLOCK=0x20026/<exit>`，签名逐字节。
- 注入：翻一个签名/期望 ⇒ FAIL；`cp`+md5 还原回绿。
- 板锁使用记录；不与其它板任务并发烧录；串口日志与 `*_EXIT` 完整。
- 只改必要的 FPGA/装载脚本（登记 `hdl/chipyard/series`/changelog）+ 运行期证据 + 任务书；不改 RTL 语义；不改 `sdd/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
