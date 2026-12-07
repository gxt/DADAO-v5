# m20-infra-059: longrace 平台 case 超时扩大（qemu 2 h / gem5 4 h / RTL 8 h）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：30 min
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-07 裁定：longrace 的 case 超时扩大为
**QEMU 2 h（7200 s）/ gem5 4 h（14400 s）/ chipyard 8 h（28800 s）**，替换现有 1800/3600/7200。

依据（第六轮实测）：

- gem5 `llvm-ts` 91 例在 3600 s 超时，而同 case 在 qemu 上中位仅 30–33 s；gem5/qemu 倍率中位 **176–221×**、最大 635×；
- chipyard embench 通过的 11 例墙钟 48–114 min，8 例超时例外推 1.5–3.5 h；
- qemu 侧目前最长通过 1054 s（llvm `mafft`）。

## 范围

1. `tools/testcases/longrace_sched.py` 的 `PLATFORM_CASE_TIMEOUT_S` 改为 `{"qemu": 7200, "gem5": 14400, "rtl": 28800}`；
2. 同步所有断言/文档/自检里写死的旧值（`run.sh`、自检、任务书、`docs/DDLN` 若提及）；
3. 前置 smoke 的单组 timeout 不受影响（它们有自己的预算）。

## 验收

- 自检与证据脚本对 `case_timeout_s()` 的断言改为新值且可失败（注入旧值 ⇒ 红）；
- `longrace_sched --self-test`、`longrace --self-test` 全绿；
- 生成命令解析：qemu 7200 / gem5 14400 / rtl 28800。

## 约束

不改 `spec/`、契约、版本号；日志 `<任务ID>-<purpose>.log`；不提交 git。
