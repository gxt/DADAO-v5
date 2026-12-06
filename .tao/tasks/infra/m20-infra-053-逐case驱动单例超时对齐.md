# m20-infra-053: 逐 case 命令的驱动内部单例超时对齐平台超时

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-052`
**可并行分片**：否
**预估**：1–2 h
**档位**：中改（单函数 + 证据）
**状态**：已验证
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

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-07）

判决：可交付，无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 只补 `--timeout` 对 gem5 成员无效（4 个 user 驱动读 `--gem5-timeout`，ansibench_tiny 读 `--timeout-gem5`） | ✅已修（范围披露） | 平台为 gem5 时额外补对应 gem5 预算参数（同名已存在则不追加） | parse：`tiny-gem5-fs:ansibench` ⇒ `--timeout-gem5 3600`；`user-gem5-se-atomic:embench` ⇒ `--gem5-timeout 3600` |
| 052 F1 证据注入恒假（同值列表必不互异） | ✅已修 | 052 证据改 patch `_work_dir_for` 后重建逐 case 命令再断言 | 注入两命令同 work-dir、唯一性断言真红（rc=0 检出） |
| 052 F3 缺 `--id` stem 跨册唯一性断言 | ✅已修 | `_static_catalog` 跨册同名抛 `CatalogError`；052 加正例、053 加临时树注入 | 临时树 `01/02` 同名 `same.S` ⇒ `CatalogError` 指名；真实 275 stems/275 unique |

### 第 1 轮 reviewer 验收（2026-12-07）

判决：**Accepted**（1 条非阻断 finding N1）。以下均为本人重跑输出。

**重跑记录**
- 范围：`git diff --name-only master` ⇒ 仅 `tools/testcases/longrace_sched.py` + 本任务书；无 `spec/`、`.tao/contracts/`、版本号；`git status --porcelain -uall` 仅 2 M、无 `??`；`longrace_sched.py` md5 注入前后同为 `8e93ee34e4c6d677cc62a309f77d8e27`。
- 映射（本人独立生成命令）：qemu embench/ansibench/libc/llvm ⇒ `--timeout 1800`；gem5 ⇒ `--timeout 3600` + `--gem5-timeout 3600`（4 个 user 驱动）/`--timeout-gem5 3600`（ansibench_tiny）；rtl embench `--timeout 7200`；picolibc qemu `--timeout-scale 30`、rtl `120`；`inst/arch/suite/idl` 均无超时参数；基命令已带 `--timeout-gem5 300` 时 `_has_flag("--timeout")=False` 且 `--timeout-gem5` 只出现 1 次（不重复）。
- gem5 专属参数（读源码行号）：`run_embench_user.py:474`（gem5 分支用 `cfg["gem5_timeout"]`，`--timeout` 仅 `:418` qemu 路径）、`run_ansibench_user.py:277` vs `:297`、`run_libc_test_user.py:1282` vs `:1203`、`run_llvm_ts_user.py:2536` 覆盖 `:2525`、`run_ansibench_tiny.py:691` ⇒ 「只传 `--timeout` 对 gem5 无效」披露成立。
- chipyard 不再 60 s 死：本人起 `crc32 --timeout 7200`（PID/PGID 186726），驱动 289 s、仿真 274 s 仍存活，随后 `kill -TERM -186726` 按进程组终止；同参数加 `--max-cycles 1000` 快速收尾 ⇒ JSON `budget_seconds=7200`、`engine=chipyard`（非 60）。
- 证据脚本：本人重跑「运行期证据目录内 `run.sh`」⇒ `RUNSH_EXIT=0`（parse PASS、3 项注入均检出、file 注入 rc=1 且 md5 还原一致、real PASS、两 self-test 绿）；在主工作树执行 ⇒ `refusing to run in the main worktree`，`MAIN_RC=2`。
- qemu 回归（本人 real 段）：depthconv `rc=0 wall=30.178 status=PASS budget=1800`；slre `rc=0 wall=28.821 status=PASS budget=1800`。
- F3：注入跨册同名 `same.S` ⇒ `CatalogError: tiny-qemu-system:inst: tests/inst 跨册同名 stem（--id 会双跑同一 case）：same`，随后 parse regreen rc=0。
- 自测（本人单独重跑）：`longrace_sched --self-test` rc=0（111/111）；`longrace --self-test` rc=0（41/41）。

**约束核验**：不改 `spec/`、`.tao/contracts/`、版本号 ✅；不改测试语义 ✅；不提交 git ✅（2 M 与完成区「修改文件」一致）；任务书（含完成区、审阅记录）grep `.work/|/tmp/|/home/|/mnt/` 0 命中 ✅；日志名 `<任务ID>-<purpose>.log` ✅。

**非阻断 finding**：N1 证据 `check.py:87-88` 的期望值取自被测同文件 `sched.case_timeout_s()`（同源自比）——若 `PLATFORM_CASE_TIMEOUT_S` 常量写错仍会绿。该常量为既有值（`longrace_sched.py:87`：qemu 1800 / gem5 3600 / rtl 7200，本任务未改），且本轮已由本人独立核对为 1800/3600/7200 与 scale 30/120，故不阻断；建议后续把任务书给的期望值在证据里写死比对。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（parse/file 注入→`cp` 还原/real/两 self-test 全绿）；`longrace_sched --self-test` 111/111；`longrace --self-test` 41/41；失败 0。
**修改文件**：`tools/testcases/longrace_sched.py`（入库）；运行期证据 `run.sh` 与 052 证据脚本 F1/F3 修正（不入库）。
**验收结果**：
- 7 驱动×各 2 例命令解析：qemu `--timeout 1800`、gem5 3600（含 gem5 专属参数）、rtl 7200；picolibc qemu `--timeout-scale 30`、rtl 120；显式同名参数不重复追加。
- qemu embench `depthconv`/`slre` 各 1 例：rc=0 PASS，墙钟 29.2 s / 29.1 s，驱动 JSON `budget_seconds=1800`。
- chipyard embench `crc32`（`--timeout 7200`）：持续运行 **531 s**（>60 s）未 TIMEOUT；证据 real 段另观察 90 s 仍存活后终止（未等 ~100 min 完整收尾）。
- 注入可达 FAIL：file 级改 `_timeout_args` ⇒ parse rc=1、`cp` 还原 md5 一致 ⇒ rc=0；work-dir/dup-stem/no-timeout 三注入均检出。
**新发现/坑**：gem5 各驱动的单例预算用专属参数（`--gem5-timeout`/`--timeout-gem5`），只传 `--timeout` 对 gem5 无效；chipyard embench crc32-O2 约 100 min（m19 记录），实时只观察到 531 s。
**遗留问题**：chipyard embench 未跑完整 ~100 min 收尾（按「确认不再 60 s 超时」验收，记录真实墙钟 531 s + 90 s 观察）；qemu PASS 与全部命令预算对齐已完成。
