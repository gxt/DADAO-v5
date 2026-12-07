# m20-infra-063: 平台 case 超时再放大（qemu 3 h / gem5 6 h / RTL 9 h）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-059`
**可并行分片**：否
**预估**：30 min
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-07 20:50 裁定：在 059 的 2 h / 4 h / 8 h 基础上再放大为
**QEMU 3 h（10800 s）/ gem5 6 h（21600 s）/ chipyard 9 h（32400 s）**。

依据：`m20-testcases-067` 之前的估算显示 gem5 的 qemu→gem5 倍率中位 221×、最坏 635×，4 h 只覆盖 68/81，6 h 覆盖 79/81（按中位）；RTL embench 实测最长 6827 s、外推 ≤3.5 h，9 h 有充足余量。

## 范围

1. `PLATFORM_CASE_TIMEOUT_S` 改为 `{"qemu":10800,"gem5":21600,"rtl":32400}`；
2. picolibc `--timeout-scale` 同步：10800/60=**180**、32400/60=**540**；
3. 同步自检断言与文档（沿用 059 的 14 处断言口径）。

## 验收

- `case_timeout_s()` 三平台新值；生成命令解析 `--timeout 10800/21600/32400`、picolibc scale 180/540；
- 注入旧值（7200/14400/28800）⇒ 断言红，还原回绿；
- `longrace_sched --self-test`、`longrace --self-test` 全绿；证据 `run.sh` 正例 PASS。

## 约束

不改 `spec/`、契约、版本号；不提交 git。
