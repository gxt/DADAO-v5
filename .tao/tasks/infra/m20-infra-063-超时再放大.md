# m20-infra-063: 平台 case 超时再放大（qemu 3 h / gem5 6 h / RTL 9 h）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-059`
**可并行分片**：否
**预估**：30 min
**档位**：小改
**状态**：待验收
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

## 完成区

**测试结果**：通过 3/3：证据 `run.sh` PASS（正例 15/15 断言）；`longrace_sched --self-test` 130/130；`longrace --self-test` 46/46。
**修改文件**：`tools/testcases/longrace_sched.py`（常量 + 3 处注释/docstring + 14 处自检断言）；运行期证据目录内的 `run.sh` / `check.py`（不入库）。
**验收结果**：
- `PLATFORM_CASE_TIMEOUT_S = {"qemu": 10800, "gem5": 21600, "rtl": 32400}`；`case_timeout_s()` 按任务书字面值独立断言。
- 生成命令：qemu `--timeout 10800`、gem5 `--timeout 21600` + `--gem5-timeout/--timeout-gem5 21600`、rtl `--timeout 32400`、picolibc scale qemu 180 / rtl 540。
- 注入旧值 7200/14400/28800（in-process + 文件级 cp 备份）均检出 FAIL（15 failed）；cp 还原 md5 `b9e3fa8c…` 一致后回绿；`RUN_SH_EXIT=0`。
**新发现/坑**：picolibc `--timeout-scale` = 预算/60，随预算同步 180/540；master 自检条数已增至 130/46。
**遗留问题**：无。preflight 1800 s、L3 默认超时等非平台 case 超时未改。

## 审阅记录

### 第 1 轮 engineer 自审

- 审查：常量、3 处注释/docstring、14 处自检断言逐一对照任务书；旧值 7200/14400/28800 在源文件已清零（grep none），preflight/节点兜底 1800 保留。
- finding：证据需独立覆盖 picolibc qemu scale 180（059 证据只有 rtl）→ ✅已补 `tiny-qemu-system/picolibc` 用例，正例 15/15。
- 判决：无未修 finding，状态置 `待验收`。

### 第 1 轮 reviewer 验收

- 重跑（仓库根执行运行期证据目录内的 `run.sh`）：`m20-infra-063 evidence: PASS`、rc=0；正例 15 PASS / 0 FAIL，注入两支各 15 failed、`[INJECT] FAIL detected`、还原 md5 `b9e3fa8c…`→`b9e3fa8c…`。同一脚本在主工作树执行：`refusing to run in the main worktree`、rc=2。
- 独立生成（不采信自检）：经 `items_from_members` 全路径产出 1101 item / 8 成员，逐条解析命令 —— qemu `--timeout 10800`、gem5 `--timeout 21600` + `--timeout-gem5 21600`（ansibench）/ `--gem5-timeout 21600`（user embench）、rtl `--timeout 32400`、picolibc `--timeout-scale 180`(qemu)/`540`(rtl)；`Item.timeout_s` 与 `commands[0].timeout` 同值；命令内无 7200/14400/28800。0 failed。
- 源文件 grep：`7200`/`14400`/`28800` 各 rc=1（清零）；`PREFLIGHT_TIMEOUT_S=1800`、`NODE_LOST_WAIT_S=1800`、`MEMBER_EST_FALLBACK_S=1800.0` 保留。
- 独立注入（reviewer 自写脚本、`cp`+md5，非工程师脚本）：改回旧值 → `longrace_sched --self-test: FAIL (117/130)`、13 条 FAIL、检查脚本 rc=1；`cp` 还原 md5 相等 → `PASS (130/130)`、rc=0。
- 自检计数（日志 `grep -c` 现场统计）：sched 130 PASS / 0 FAIL；longrace 46 PASS / 0 FAIL，两脚本 rc=0。
- 门控：`make check-knowledge-refs` rc=0；主工作树审前/审后 `git status --porcelain -uall` 均 0 行；分支仅 `tools/testcases/longrace_sched.py` + 本任务书两文件，未动 `spec/`、契约、版本号。
- finding（文档级，不阻断）：常量上方注释仍写「2026-12-07 扩为 qemu 2 h / gem5 4 h / RTL 8 h」，与 3/6/9 h 不符；证据 `check.py` 首行仍标 `m20-infra-059 evidence`。建议收尾提交一并改。
- 判决：**Accepted**。
