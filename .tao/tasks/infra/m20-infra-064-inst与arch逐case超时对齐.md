# m20-infra-064: `inst`/`arch` 逐 case 命令也要带平台超时

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-063`
**可并行分片**：否
**预估**：1 h
**档位**：小改
**状态**：待开始
**执行环境**：本地

## 背景（`m20-infra-063` 复核发现）

`_timeout_args()` 只给 `embench/ansibench/libc/llvm/picolibc` 补了平台超时，**`inst`/`arch` 没有**。于是这两个族的逐 case item：

- 调度器侧 `Item.timeout_s` 是平台值（qemu 10800 / gem5 21600 / rtl 32400）；
- 但驱动**内部**单例预算仍是自带默认值（`run_inst_tiny.py --timeout-chipyard` 默认 **7200**、`run_arch.py` 的 `platform_timeout` 已由 062 提到 60 s）。

后果：RTL `inst` 若某例超过 7200 s，会被驱动先杀掉（判 TIMEOUT），与「RTL 9 h」口径不一致；第六轮 chipyard inst 都是 12 s 级，暂未暴露，但口径必须统一。

## 范围

1. `_timeout_args()` 覆盖 `inst`：按平台映射到 `--timeout-qemu/--timeout-gem5/--timeout-chipyard`（值 = 平台 case 超时）；
2. `_timeout_args()` 覆盖 `arch`：`--timeout`（值 = 平台 case 超时；注意 062 已把 gem5 缺省改为 60 s，显式传值优先）；
3. `idl`（four-way）沿用其自身预算（`--only` + 平台超时）——若已有则核，缺失则补；
4. 命令里已有同名参数时不重复追加。

## 验收

- 生成命令解析：inst 三平台分别 `--timeout-qemu 10800 / --timeout-gem5 21600 / --timeout-chipyard 32400`；arch 分别 `--timeout 10800/21600/32400`；
- 注入旧值 ⇒ 断言红，还原回绿；
- 抽 1 个 inst + 1 个 arch 单例实跑（qemu）rc=0；
- `longrace_sched --self-test`、`longrace --self-test` 全绿；证据 `run.sh` 正例 PASS。

## 约束

不改 `spec/`、契约、版本号；不提交 git。
