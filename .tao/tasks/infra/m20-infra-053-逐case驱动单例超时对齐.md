# m20-infra-053: 逐 case 命令的驱动内部单例超时对齐平台超时

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-052`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改（单函数 + 证据）
**状态**：待开始
**执行环境**：本地

## 背景

第三轮长跑（`2026-12-06-22`）里 `embench` 出现 38 个 `TIMEOUT`：chipyard 全部正好卡在 **60.0 s**，而调度器给该 case 的超时是 7200 s。原因：逐 case 命令没传驱动的 `--timeout`，驱动用自己的默认值：

| 驱动 | 默认单例超时 | 可用参数 |
| --- | --- | --- |
| `run_embench_tiny.py` | 60 s | `--timeout` |
| `run_embench_user.py` | 60 s | `--timeout` |
| `run_ansibench_tiny.py` | 300 s | `--timeout` |
| `run_ansibench_user.py` | 600 s | `--timeout` |
| `run_libc_test_user.py` | 60 s | `--timeout` |
| `run_llvm_ts_user.py` | 300 s | `--timeout` |
| `run_picolibc_tests_tiny.py` | 60 s（qemu）/ ×scale（chipyard） | `--timeout-scale` |

实测：qemu `embench aha-mont64` 单例（`--timeout 1800`）**30 s PASS**；本轮同批却因 60 s 上限被判 TIMEOUT（并发下更慢）。chipyard 侧 60 s 必死。

## 范围

1. `_case_command()`：按 `member.engine_class` 取平台 case 超时（qemu 1800 / gem5 3600 / rtl 7200），给各驱动补对应参数：
   - `--timeout <平台值>`：embench(tiny/user)、ansibench(tiny/user)、libc-test、llvm-ts；
   - `--timeout-scale <平台值/60>`：picolibc（其基线是每例 60 s）。
2. 若命令里已显式带同名参数（诊断/覆盖场景），不重复追加。
3. 顺带修 `m20-infra-052` 复审的非阻断项：
   - **F1**：证据里的 `shared-work-dir` 注入是恒假断言（同值列表必不互异），改成 patch `_work_dir_for`（或等价的真实变异）后再断言；
   - **F3**：加「`--id` stem 全局唯一」断言（跨册同名直接 fail-closed，当前数据 0 重复）。

## 验收

1. 生成命令解析：上述 7 个驱动 × 各 2 例，命令里都带正确的 `--timeout`/`--timeout-scale`，且数值 = 该平台 case 超时；
2. 实跑验证：chipyard `embench` 抽 1 例（`--timeout 7200`）确认不再 60 s 超时（记录真实墙钟）；qemu `embench` 抽本轮超时的 `depthconv`/`slre` 各 1 例确认 PASS；
3. F1 注入可失败：变异 work-dir 后断言红；F3 注入：构造跨册同名 stem ⇒ 断言红并指名；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；`longrace --self-test`、`longrace_sched --self-test` 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。
