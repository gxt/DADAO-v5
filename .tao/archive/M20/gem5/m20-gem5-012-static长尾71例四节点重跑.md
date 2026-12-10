# m20-gem5-012: gem5 SE static 长尾 71 例四节点重跑 + raise-race 单列

**模块**：gem5
**项目里程碑**：M20
**依赖**：`tests/data/GEM5-021t-baseline-summary.json`（72 例名单）、`tests/data/m13-001-static-3600s-full.json`（长尾全量结果）、四台 ics 节点就绪
**可并行分片**：是（4 台 ics 节点均分，18/18/18/17；raise-race 单独一例）
**预估**：8–24 h（墙钟由 `JM/lencod` 历史 18132 s 决定约 5–6 h；raise-race 上限 48 h，单列、不阻塞 71 例结论）
**档位**：中改（复核 ≤40 min；本件不改引擎/用例，只跑与收集）
**状态**：已验证
**执行环境**：四台 ics 节点（ics150/160/170/180）

## 用户裁定（2026-12-01）

1. **四台 ics 节点平均分配**重跑；
2. **`regression/raise-race` 单列诊断**，不并入 71 例的 pass/fail 结论；
3. 本件按「每例给出 pass / fail / blocked 三态结论」收口，**不要求 72 例全 pass**。

## 背景

- `ISS-m20-003` 的「72/72」是 **static 长尾子集**（`GEM5-021t` 1200 s 复测仍 blocked：libc 2 + llvm 70），不是整个 gem5 SE 套件；qemu 侧 72/72 pass（M13-001 中位 40.59 s、最大 1081 s）。
- 该子集自 `m20-gem5-003` 修复吞吐后**未整体重跑**；已有抽样：`clocale_mbfuncs` 1933 s pass、`ffbench 1667 s`、`backprop 2174 s`、`sieve 3363 s` pass；`JM/lencod` 历史 18132 s；`raise-race` 48 h 仍 blocked。
- 名单与派生命令（现场可复现）：
  - 全量：`python3 tests/ee-user/gem5se_blocked_lists_user.py --mode static --out-dir <rt> --shards 4`
  - 去掉 raise-race：从 `tests/data/m13-001-static-3600s-full.json` 过滤 `rows[].case != regression/raise-race` 得临时 ref，再 `--static-ref <临时 ref> --shards 4` ⇒ **18/18/18/17**。

## 执行方案（固定口径）

1. **节点准备**：`DADAO_NODES=ics150,ics160,ics170,ics180 make sync-node-repo`（rc=0、各节点 HEAD=主控、dirty=0）；`tools/infra/sync_node_artifacts.sh` 对齐并记录 `gem5.opt`/`qemu-system-dadao` md5（**md5 相同不等于能跑**；至少各机 1 例冒烟）。
2. **生成四份分片**（`raise-race` 已排除），scp 到各节点运行期目录；每份 `timeout_recheck.<suite>.still_blocked` 计数必须现场核对（18/18/18/17，合计 71）。
3. **并发/预算**：每节点 `--jobs 30`（40 核 × 3/4）；`--gem5-timeout 28800`（8 h，覆盖 lencod 18132 s）；`--qemu-timeout 3600`；`--link-mode static`；`--selection recheck`；`--engines qemu,gem5-se`；`--task-id m20-gem5-012`。
4. **启动方式**：各节点 `setsid nohup … < /dev/null &`，落 `pid` + `run.log`；控制器记录每台 PID/日志路径。**不得前台等 5 小时**。
5. **raise-race 单列**：单独一份 1 例清单，在 **ics180** 单独跑（`--jobs 1 --gem5-timeout 172800`），结果单独落 `raise-race-result.json`；若仍 blocked，记录并作为「病理例诊断」遗留（本件不改代码）。
6. **收集**：四份 `result.json` + `result.md` 回主控运行期证据目录；生成一张 71 例三态表（pass/fail/blocked + 每例 秒数）+ raise-race 单列结论 + 节点指纹（host/nproc/loadavg/二进制 md5）。
7. **验收数**：71 例每例都有三态之一、`missing=[]`；计数现场派生（不写死）；raise-race 单独一行。

## 验收

1. 四台节点各分片 `missing=[]`，71 例三态齐全；`pass + fail + blocked = 71` 现场派生。
2. 每例有 `gem5_seconds`（blocked 记超时值并标 `timeout=true`）；qemu 侧有 `qemu_seconds`。
3. 结果 JSON/Markdown 落运行期证据目录；节点指纹与二进制 md5 记录完整。
4. raise-race 单列结果（pass/blocked + 耗时）；若 blocked，写清「48 h 安全上限下的结论，不推断永远跑不完」。

## 约束

- 独立 worktree（分支 `m20-gem5-012`）；不提交 git；**不改引擎/用例/期望/门控**（只跑与收集）；不改 `spec/`/契约。
- 节点操作只读/启动本任务进程；不 `pkill -f` 清理；只按本任务 PID/进程组。
- 还原/清理：节点仓库跑后 `make sync-node-repo`；运行期目录按任务收尾清理。
- 完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`（记录实际命令与分片哈希）。
- 新 issue 用 `ISS-m20-380`–`389`。

## 完成区

**测试结果**：四节点 71 例分片 `missing=[]`、每例都有三态与 `gem5_seconds`：gem5 **67 pass / 4 blocked(8h 预算)**；qemu **70 pass / 1 blocked(mafft)**。48 h 复测：`nbench` pass（gem5 38142.35 s / qemu 173.1 s，**220.3×**）、`XSBench` pass（72564.72 s / 330.72 s，**219.4×**）；`lua`/`mafft` 按用户 2026-12-03 12:47 裁定终止（各约 24.5 h，记 `aborted`）。`raise-race` 单列 **blocked**：5 次迭代探针 c1 卡 3/5、忙等 spins 递增 ⇒ livelock（gem5 SE fork-in-handler 丢信号），非"慢"。
**修改文件**：无代码/用例改动；仅本任务书与运行期证据（`run.sh`、`collect.py`、`table.md`、四节点 `result.json/md`、`long/`、`raise-probe/`）。
**验收结果**：最终三态表 **72 行**（71 分片 + raise-race）= **pass 69 / blocked 1 / aborted 2**；71 例 `missing=[]`；比值中位 **199.5×**（n=70，max 755.9×）。证据 `run.sh` 现场重生成 `table.md` 并断言 71 行/missing=0。
**新发现/坑**：① gem5 SE 的 8 h 预算对 nbench/XSBench 不够（需 10.6 h / 20.2 h），48 h 档才拿到完整比值；② `raise-race` 是 livelock（信号丢失）而非慢，48 h 预算也拿不到比值；③ `mafft` 的 qemu 侧本身 blocked（934 s），无比值。
**遗留问题**：`raise-race` 若需根因 issue，应把 5 次迭代探针（`raise-probe/`）登记并定位 gem5 SE 的 fork/RT-signal 路径；本件按用户裁定只出三态结论。

## 审阅记录

（待填）

## 运行中变更（2026-12-03 12:47，用户裁定）

- **lua（ics160）/ mafft（ics170）不再等待**：按用户 2026-12-03 12:47 指示终止；两者各已跑约 24.5 h（48 h 预算内未完成），无 verdict，结果记 `aborted`（非 blocked/fail）。终止按进程组 `kill -TERM -<pgid>`（ics160 pgid 2229854、ics170 pgid 2310846），未用 `pkill -f`。
- **raise-race（ics180）**：继续观察/分析，暂不终止；预算 48 h 于 2026-12-03 22:06 到期。
- 已完成两例（nbench 220.3×、XSBench 219.4×）不受影响。
