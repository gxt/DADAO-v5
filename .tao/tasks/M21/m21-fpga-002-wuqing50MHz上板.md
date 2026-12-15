# m21-fpga-002: wuqing 50 MHz bit 重建 + 板上 275/fuzz

**模块**：fpga
**项目里程碑**：M21
**依赖**：`m21-chipyard-050`–`058`（Rocket 结构重整链 + MEM 长锥修复）、`m21-chipyard-061`（058 新暴露 `mem/state→EX/MDU→fpSlow` 长锥修复）、`m21-chipyard-060`（收尾断言/文档清理；合入后用最终 master）、`m21-chipyard-055`/`056`（新结构周期与 50 MHz 综合记录）、`m21-fpga-001`（板锁/装载链）、`m21-testcases-016`（fuzz board 腿）
**可并行分片**：否（单板 + 同一 bit）
**预估**：4–8 h（含一次 50 MHz P&R/bit + 板测批跑）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地 + Genesys2 板

## 背景（2026-12-15 用户裁定改为 50 MHz）

原任务为“wuqing 100 MHz bit 重建 + 板上 275/fuzz”，门槛 canonical ≥ +0.5 ns；用户 2026-12-14 重定 M21 目标后，**2026-12-15 裁定 `m21-fpga-002` 改为 50 MHz 进行上板测试**：100 MHz 不作目标，不再要求 100 MHz WNS ≥ +0.5 ns；用当前 master（Rocket 结构重整 + 058 修复后的最终 RTL）重建 **50 MHz** bit 并完成板上 275/fuzz。`m21-fpga-001` 上板用的是旧 032 网表，本件覆盖新结构全量链路。

## 目标

1. 用**当前 master**（含 `m21-chipyard-050`–`061`；`check-patch-tree` 0 problem、`--source-state` OK）重建 `WuqingTinyFPGAConfig` **50 MHz** bit（flow：`runtimeoptimized / AltSpreadLogic_high / Explore`；用新构建 gen-collateral，不用旧 bit/旧网表）；记录 WNS/TNS/资源与 50 MHz 结果（仅记录，不作 100 MHz 门槛）。
2. 按板锁（`.dadao/board.lock`）与既有装载/烧录链把新 50 MHz bit 烧到 Genesys2（编程前 `ps` 检查；失败重烧 ≤3 次；硬件上下电/复位遵守用户在场规则，烧录/JTAG 重配置按既有流程）。
3. 板上跑 `tdd/inst` 全量 **275**（`01-load-store` 38 是其中子集，可先作冒烟再跑全量，不重复计数）；签名/`EXIT_BLOCK` 与 wuming golden 对照。
4. 板上跑 fuzz 主线 **30 例**（复用 `tdd/fuzz` 的 board 腿），签名/QEMU 对照。
5. trap-mode 不在本件（hmon 语义另批）。

## 验收

- bit 来自当前 master 补丁集（含 058 + 061；`check-patch-tree` 0 problem、`--source-state` OK；输入绑定：fresh gen-collateral/payload id/网表清单可与交付源对账，不假设跨独立构建 md5 相同；不用旧 bit/旧网表）；记录 50 MHz WNS/TNS/资源与 bit md5。
- 板上 275/275（含 `01-load-store` 38/38；不把子集重复计入总数）；fuzz 30/30；每例 `EXIT_BLOCK=0x20026/<exit>`，签名逐字节；板锁使用记录；不与其它板任务并发烧录；串口日志与 `*_EXIT` 完整。
- 可达 FAIL：翻一个签名/期望 ⇒ FAIL；`cp`+md5 还原回绿；如 bit 与当前 master 输入不一致（旧 bit/旧网表）⇒ 断言红。
- 只改必要的 FPGA/装载脚本（登记 `hdl/chipyard/series`/changelog）+ 运行期证据 + 任务书；不改 RTL 语义；不改 `sdd/`；不提交/不 push。
- 完成区 ≤30、无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- P&R/bit 用空闲节点；板测前确认板锁空闲；后台 + 日志 + `*_EXIT`。
- 频率只记录：50 MHz 是本件目标档；不引入 100 MHz 门槛，不把 50 MHz 执行结果表述为“100 MHz 达标”。
- 若 058 尚未合入或被取消，不擅自用旧 RTL 重建；按主会话派单时基线执行。

## 待裁定

- 无（2026-12-15 用户已裁定改为 50 MHz 上板测试）。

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
