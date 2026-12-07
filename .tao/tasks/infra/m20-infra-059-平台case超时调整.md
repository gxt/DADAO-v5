# m20-infra-059: longrace 平台 case 超时扩大（qemu 2 h / gem5 4 h / RTL 8 h）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：30 min
**档位**：小改
**状态**：待验收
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

## 完成区

**测试结果**：通过 3/3：证据 `run.sh` PASS（正例 14/14 断言；日志 `m20-infra-059-<purpose>.log`）；`longrace_sched --self-test` 128/128；`longrace --self-test` 45/45。
**修改文件**：`tools/testcases/longrace_sched.py`（常量 + docstring/注释 + 自检断言）；运行期证据目录内的 `run.sh` / `check.py`（不入库）。
**验收结果**：
- `PLATFORM_CASE_TIMEOUT_S = {"qemu": 7200, "gem5": 14400, "rtl": 28800}`；`case_timeout_s()` 按任务书字面值独立断言（非同源自比）。
- 生成命令：qemu `--timeout 7200`、gem5 `--timeout 14400` + `--gem5-timeout/--timeout-gem5 14400`、rtl `--timeout 28800`、picolibc scale qemu 120 / rtl 480。
- 注入旧值（in-process 与文件级 cp 备份两路）均检出 FAIL（14 failed）；cp 还原 md5 `79a5edc1…` 一致后回绿；`RUN_SH_EXIT=0`。
**新发现/坑**：picolibc `--timeout-scale` = 预算/60，随预算同步变 120/480；文件级注入还原用 `cp`+md5，未用 git 还原。
**遗留问题**：无。preflight 单组 1800 s（自预算）、L3 `l3_run` 默认超时与 `longrace_matrix.py` hint 移除的历史注释均不属平台 case 超时，未改。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查：常量与 3 处注释/docstring、14 处自检断言逐一对照任务书；`longrace.py` 的 1800/3600 是成员级阈值/预算参数，非平台 case 超时，未误改；preflight 1800 保留。
- finding 1：`longrace_sched.py:87` 段注释「与单例阈值一致」在扩大后失真 → ✅已修（改为 2/4/8 h 日期注记）。
- finding 2：旧证据期望值同源自比风险（053 reviewer N1）→ ✅已修（`check.py` 用任务书字面值独立比对，注入旧值必红）。
- 判决：无未修 finding，状态置 `待验收`。

### 第 1 轮 reviewer 验收

- **重跑（本人执行）**：仓库根执行运行期证据目录内 `run.sh` → `RUNSH_RC=0`（正例 14/14 PASS；注入 A FAIL-detected；文件级注入 `assert rc=1`、14 failed；还原 md5 `79a5edc1…` 一致后回绿）；主工作树执行同一脚本 → `rc=2` 拒跑；`longrace_sched --self-test` `128/128` rc=0、`longrace --self-test` `45/45` rc=0（本人直跑，非采信日志）。
- **独立生成命令核验（不采信自检/check.py）**：自写脚本遍历全矩阵成员 `_timeout_args` + 6 个代表成员 `_case_command`/`items_from_members`：qemu `--timeout 7200`、gem5 `--timeout 14400` + `--gem5-timeout`/`--timeout-gem5 14400`、rtl `--timeout 28800`、picolibc `--timeout-scale` qemu 120 / rtl 480；`item.timeout_s` = 7200/14400/28800；`FAIL=0` rc=0。
- **未误改**：变更集 = 2 文件（`longrace_sched.py` + 本任务书），与完成区声明一致；`longrace.py`、`l3_run.py` diff 0 行；`PREFLIGHT_TIMEOUT_S = 1800` 与各 preflight 组 `timeout: 1800`、`NODE_LOST_WAIT_S=1800` 均保留（grep 证据）。
- **注入（本人 cp+md5）**：常量改回 1800/3600/7200 → 断言 `rc=1`、14 FAIL；`cp` 还原 md5 `79a5edc1…` 相等 → `rc=0`；主工作树 `git status --porcelain -uall` 前后各 1 次均 0 行；任务 worktree 快照 2 行（本任务书 + `longrace_sched.py`）未变。
- **阻断 1（门控/退出码）**：本任务书完成区第 42 行写具体 `.work/**` 引用 ⇒ 任务 worktree `make check-knowledge-refs` **rc=1**（`[ISS-352] …:42`、`具体路径 (不可复现): 1`）；主树因该行未提交仍 rc=0，**合入即红**（先例 m20-qemu-004 同判阻断）。**改法**：该行改为「运行期证据目录内的 `run.sh`/`check.py`（不入库）」，同门控复跑 rc=0。
- **非阻断 finding**：证据日志名 `run-<purpose>.log`（在 `<任务ID>/` 子目录内）未按约束 `<任务ID>-<purpose>.log`；无门控命中，建议改名或在完成区注明口径。
- **判决：Needs Revision** —— 仅阻断 1（`check-knowledge-refs` rc=1）；常量/命令生成/自检/注入/主树拒跑在本人重跑下全部达标。

### 第 2 轮 engineer 返工（响应 reviewer）

- 阻断 1（完成区具体 `.work/**` 引用）：✅已修，第 42 行改为「运行期证据目录内的 `run.sh` / `check.py`（不入库）」；`check_knowledge_refs.py` 复跑 rc=0（具体路径 0）。
- 非阻断 1（日志名）：✅已修，证据日志改为 `m20-infra-059-<purpose>.log`（run.sh 及重跑输出均已验证）。
- 代码零改动：`tools/testcases/longrace_sched.py` md5 `79a5edc1…` 不变；证据 `RUN_SH_EXIT=0`。

### 第 2 轮 reviewer 复验

- **门控**：任务 worktree `python3 tools/infra/check_knowledge_refs.py` → **rc=0**（`具体路径 (不可复现): 0`、`悬空: 0`、`结果: PASS`）；主树 `make check-knowledge-refs` 同 rc=0。
- **完成区违禁 grep**（具体运行期目录引用、宿主/家目录绝对路径各形）→ **无命中**（grep rc=1），全文同 grep 亦无命中；第 41 行日志名口径已补。
- **零改动/快照**：`longrace_sched.py` md5 `79a5edc1…` 与第 1 轮一致；任务 worktree `git status --porcelain -uall` = 2 行（本任务书 + 该代码文件）；主树 = **0 行**。
- **附验**：证据日志 6 个已改名 `<任务ID>-<purpose>.log`；仓库根执行运行期证据目录内 `run.sh` 复跑 → **rc=0**、`evidence: PASS`。
- **判决：Accepted** —— 第 1 轮阻断 1（门控 rc=1）与非阻断 finding（日志名）均闭环；其余结论沿用第 1 轮。
