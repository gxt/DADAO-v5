# m19-fpga-014: picolibc 自测套件上板

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-011`（通用板级 app runner）、`m19-testcases-016`（tohost 客户端）、`m19-fpga-013`（宿主/输出块修复）、**M19 其它任务全部结束（框架冻结）**
**可并行分片**：否（板子独占）
**预估**：4–8 h
**档位**：中改
**状态**：待开始
**派发条件**：`m19-fpga-011` 与 `m19-testcases-016` 合入后

## 背景

用户 2026-12-04：M19 除 `tests/inst` 指令向量外，**`tests/ee-tiny` 上能跑的程序都要上板**。本任务负责其中一套。

- 套件：picolibc 上游自测（meson intro-tests）已在 chipyard 上跑通，板上未跑；用例数由 inventory 决定，逐例需重烧（~38 s/例）。
- 现有仿真驱动：`tests/ee-tiny/run_picolibc_tests_tiny.py`（chipyard/QEMU 上已跑通）
- 板级 runner：`m19-fpga-011` 提供的通用 app runner

## 恢复要求（用户 2026-12-04 裁定）

上一轮板级跑到 **104/215**（95 PASS / 9 FAIL）后暂停。本轮恢复时**必须**：

1. **重新编译 picolibc 及其测试**（`tests/shared/asm` 客户端、宿主 `tools/host` 已有多次变更：016 的 4 B 入口、013 的输出块指针/HEAPINFO/CLOSE 修复）——不得复用旧镜像。
2. 7 例 FP 数学（`test-sin` 等）的期望**不得用 QEMU 失败运行（0B/exit=1）**，改用 chipyard/gem5 重取；`test-posix-time` 按合同归一后再比。
3. 从第 105 例续跑（runner 断点清单），五类计数（PASS/FAIL/ORACLE-UNAVAILABLE/DESYNC/TIMEOUT）加总 = inventory。

**上一轮（已作废，仅作参考，不算证据）**：板级 104/215（95 PASS / 9 FAIL）。9 例 FAIL 构成：

- 7 例 FP 数学（`test-sin`/`test-sincos-sin`/`test-ccos`/`test-ccosh`/`test-csin`/`test-csinh`/`test-ctan`）：期望来自 **QEMU 的失败运行**（console 0B、exit=1），板上为 164–188B/exit=0 ⇒ oracle 无效，下一轮换 chipyard/gem5。
- 1 例 `test-posix-time`：40B vs 40B，差在第 22 字节（时间字段），下一轮按合同归一后再比。
- 计数口径：五类相加 = inventory（235），excluded 7 需逐条写原因。


## 目标

1. 用通用 runner 把本套件**全部**程序跑上板：逐例记录退出码、控制台、签名（如该套件有）、耗时、重烧次数。
2. **期望值来自仿真**：同一镜像/同一构建参数在 chipyard（或 QEMU）上的输出作为期望；逐字节比对（不是只看退出码）。
3. 分类加总：通过 / 真差异 / 已知红（有则登记 issue）/ 环境（DESYNC 等）；**不得静默跳过**任何一例。
4. 汇总：通过率、总耗时、平均、重烧次数；对失败例给最小复现。

## 验收（逐条贴真实 rc/输出）

1. 该套件全部程序均有记录（逐例目录或清单），计数加总 = 套件总数。
2. 通过例：控制台/签名与 chipyard 逐字节一致（抽 ≥3 例贴 md5）。
3. 失败例：给「期望 vs 实测」与最小复现；真差异登记 issue。
4. **可达 FAIL ≥1**：改某一例期望一字节 ⇒ 判 FAIL；还原回绿。
5. 板级按 §5d（最小载荷、`md5sum -c`、用完即清）；每例前重烧；自动重烧 ≤3。
6. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行；门控在**写完完成区之后**重跑。

## 约束

独立 `git worktree`；**不提交 git**；板子独占（与其它板上任务串行）。
