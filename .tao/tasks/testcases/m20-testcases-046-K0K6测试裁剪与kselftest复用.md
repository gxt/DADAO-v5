# m20-testcases-046: K0–K6 测试裁剪与 kselftest 复用

**模块**：testcases
**项目里程碑**：M20
**依赖**：`linux-013`（已合入）；与 `linux-014` 串行（同一批内核测试镜像/`k4_switch_probe`）
**可并行分片**：否
**预估**：2–3 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（内核私有树 + qemu Vast）

## 用户裁定（2026-12-02）

> 对“测试镜像局部打开 supv mask”的例外：**建议删除**（2026-12-02 22:20，逐项讨论第一项时确认）。

因此本件必须：
- **删除 K4 S6** 及其 `smon_open = mask & ~(1<<15)`、恢复断言、`s6-ticks`/`s6-jiffies` 全部 test-only 代码；
- **删除 `irqflags.h` 的 `CONFIG_DADAO_K2_IRQ_TEST || K2_TIME_STOP || K5_CLOCK_SELFTEST` 物理 mask 分支**，生产 `#else` 保持不变（smon 全 1）；
- 依赖这些分支的 K2/K5 时钟/tick 用例按“删或迁 kselftest timers”处理，不得保留“只为让测试过”的语义例外。


> K0–K6 的测试，不合适的就删；类似的测试，如果能用 kselftest 的就用起来。

落点：先审计、后删/迁；**不许为了保留一个测试而给生产语义开 test-only 例外**（例如 supv 收 tick）；通用行为优先走 `tests/unit/linux/suite/`（kselftest 白名单），DADAO 专有语义（cfx/PTW/umon/smon/`switch_to last`/ra0）才保留最小自定义探针。

## 范围

### A0. 入口 staged 对改 rd4/rd5（2026-12-02 用户确认）

- 把入口/出口的 staged 对从 `rd20/rd21` 改为 `rd4/rd5`：`rd4` 兼作块索引，RD 块用一次 `{rd6:rd63}`（不再拆 `{rd4:rd19}`+`{rd22:rd63}`）；`rd5` 单存；恢复时 `rd1/rd2/rd3/rd5/rd4` 最后、`rb3` 最终。
- 最早入口仍用 `cg7 rc63/rc62` 暂存被打断的 `rd4/rd5`；`DADAO_SAVE_STATUS` 的 `rd4/rd5` 在 capture 后使用，安全。
- 同步注释；`rd20/rd21` 只保留普通 caller-saved 临时用途（`DADAO_CLOSE_SUPV_ASYNC`/exit intent），不再承担 staged/索引。
- 验证：K0/K2/K5/K6、S2、ra0（`RACNT=62` 用例）、config-pins；删除暂存或让块含索引的注入 ⇒ 红，还原 ⇒ 绿。


### A. 审计（先出清单再动手）

对 `check_k0/k1/k2/k5/k6`、`k4_switch_probe`、`k5_signal_probe`、`check_suite` 的每个自定义相位/断言分类：

1. **通用行为**（应迁 kselftest）：`wait4`/`clone`/信号/定时器/`mmap`/futex 等已有 kselftest 覆盖的；
2. **DADAO 专有**（保留最小自定义）：cfx 寄存器布局、PTW/CFXREG、umon/smon/hart 出口、`switch_to last`、ra0/MemRAS、boot/ABI；
3. **不合适**（删除）：依赖已被 ADR-0066 禁止的行为（如 supv 收 tick 的 S6）、恒 0/死探针、与 kselftest 重复且无专有断言的。

产出：文件/相位/断言 → 分类 → 处置（删/迁/留）表；给“删除不损失覆盖”的依据（kselftest 用例名或专有语义说明）。

### B. 删除“不合适”

- **K4 switch S6（supv tick）**：ADR-0066 D5 规定 supv 不接收异步；当前用 test-only 局部开 smon mask 才过。按本裁定**删除 S6 及其 test-only mask 代码**（不要再为它开例外）；tick/时钟覆盖若需要，迁到 kselftest timers（用户态）。
- 其它恒 0/死探针、与 kselftest 重复且无专有断言的，按审计清单删除。
- 删除后 `k4_switch_probe` 的 S2（`last` 契约）保留；`check-linux-switch-last` 继续绿。

### C. 迁移到 kselftest

- 在 `tests/unit/linux/suite/suite.yaml` 增/确认对应用例（`timers`/`signal`/`clone3`/`mm` 等已有白名单），`expect` 按真实结果记录；`triage.yaml` 写非 PASS 原因。
- `check_suite`/`make check-suite` 作为该部分覆盖；K0–K6 不再重复。
- 不为了“多跑几个”放宽 kernel 行为；用例失败按真实结果记，不静默 skip。

### D. 保留的专有测试

- K0 boot/ABI、K1、K2 cfx/PTW、K5 umon/smon 帧、K6 标准、K4 S2、ra0（014）——逐项在审计表注明“kselftest 无等价”的依据。
- 保留项只做“最小必要断言”；不再新增 test-only 语义例外。

## 验收

- 审计表落任务书/完成区，逐条有“删/迁/留”与依据；
- 删除项：对应 gate 仍绿，且不再依赖 test-only mask；
- 迁移项：`make check-suite`（或对应目标）绿，`suite.yaml`/`triage.yaml` 更新；
- `make check`（L1）、`check-linux-k0/k1/k2/k5/k6`、`check-linux-switch-last` 全绿；
- 至少一个“删/迁”有注入或反证（例如恢复 S6 期望 ⇒ 不再有门控覆盖，说明已迁走；删掉的断言不再被引用）；
- 证据 `run.sh`；不改生产语义、不改 spec/契约/引擎/RTL。

## 约束

- 独立 worktree（分支 `m20-testcases-046`）；不提交 git；私有 linux 源树（如需改 selftest）；`cp`+md5 还原；完成区 ≤30 行、无运行期路径。
- 与 `linux-014` 串行（同一 `k4_switch_probe`/K4 镜像）；号段 `ISS-m20-530`–`539`。
