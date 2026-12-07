# m20-infra-058: 逐 case 相对路径传给模拟器导致 `+loadmem` 打不开（chipyard picolibc 140 blocked）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-052`（逐 item work-dir）
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：待验收
**执行环境**：本地 + 节点

## 背景（2026-12-07 19:35 实测）

第六轮 `tiny:chipyard:picolibc` **140 例 blocked**，驱动判词是 `simulator exited without a guest SYS_EXIT (rc=1)`。逐 case 的模拟器日志（节点侧 work 目录）给出真因：

```
[WumingLoadMem] ERROR: +loadmem file cannot be opened:
.longrace/logs/sched/work-tiny-chipyard-picolibc-test-cplusplus-no-flash/test-cplusplus-no-flash.elf
```

即模拟器收到的是**相对路径** `.longrace/logs/sched/work-…`，而模拟器的 cwd 不是节点仓库根 ⇒ 打不开 ELF ⇒ 立即退出 rc=1 ⇒ 无 `SYS_EXIT` ⇒ `blocked`。

来源：`m20-infra-052` 给每个 item 生成 `--work-dir .longrace/logs/sched/work-<item>`（相对路径），`run_picolibc_tests_tiny.py` 把 ELF 路径原样传给 sim（`+loadmem=<相对路径>`）。

注：同目录 `sim.log` 里 `tohost/fromhost symbols not in ELF` 只是提示（harness 用固定 mailbox），**不是** blocked 的原因；实测 guest 已在跑（`SYS_GET_CMDLINE → 0x0`、`loop 0 of 8`）。

## 范围

1. 让传给模拟器/驱动的路径**一律绝对**：
   - `_case_command` 生成的 `--work-dir` / `--json-out` 用绝对路径（或驱动内部对 `work_dir` 做 `os.path.abspath`）；
   - 模拟器 `+loadmem=` 用 ELF 的绝对路径。
2. 逐个排查其它把路径交给外部进程的驱动（`run_picolibc_tests_tiny` 之外还有 chipyard 引擎调用点），确保没有同类相对路径。
3. 不改测试语义。

## 验收

1. 在节点用**相对** `--work-dir .longrace/logs/sched/work-x` 实跑 3 个 chipyard picolibc 用例 ⇒ 不再出现 `+loadmem file cannot be opened`，进入执行（能到 verdict 或按预算 timeout，但不再是 blocked-by-open）；
2. 绝对 work-dir 路径回归：3 例照常通过；
3. 注入：把 `+loadmem` 改回相对路径 ⇒ 复现 blocked（可达 FAIL）；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS；`longrace_sched`/`longrace` self-test 全绿。

## 约束

日志 `<任务ID>-<purpose>.log`；不提交 git。

## 完成区

**测试结果**：证据脚本「运行期证据目录内的 `run.sh`」（`NODE=server207`）全绿 rc=0：相对 `--work-dir` 3 例 pass；绝对 work-dir 3 例 pass；注入相对 `+loadmem` 3 例 blocked（"cannot be opened"）后 cp+md5 还原、回绿段 pass；节点同样的相对/绝对/注入三段 pass（`node.log`）；`longrace_sched --self-test`、`longrace --self-test` rc=0。另跑 qemu 引擎 3 例回归 pass。

**修改文件**：
- `tests/ee-tiny/run_picolibc_tests_tiny.py`：`--work-dir`/`--json`/`--chipyard` 入口 `os.path.abspath`
- `tools/testcases/lib/chipyard_engine.py`：新增 `_abs()`，`run()`/`evaluate()` 先把 elf/sim/outdir/cwd 绝对值化

**验收结果**：
1. 节点 server207 相对 `--work-dir .longrace/work-rel` 3 例（basename/test-hello/dirname）全 pass，`+loadmem` 为绝对路径（`node-rel.log` / `node.log`）——修复前本机同参数复现 `[WumingLoadMem] ERROR: +loadmem file cannot be opened: .longrace/...`；
2. 绝对 work-dir 3 例 pass（`node-abs.log`）；
3. 注入 `+loadmem=%s % os.path.relpath(elf)` ⇒ 3 例 blocked + open error，还原 md5 `5c113b21…` 一致后回绿（`run.sh` 输出；节点注入见 `node.log`）；
4. 证据脚本正例 PASS；两套 self-test 全绿。

**新发现/坑**：驱动改 `--work-dir` 后用 `_elf_running` 的 argv needle 也须用同一绝对路径；`chipyard_engine` 是唯一把子进程 cwd 切到 case 目录的引擎调用点，日后新调用方无需自行绝对化。

**遗留问题**：无。


## 审阅记录

### 第 1 轮 engineer 自审

逐行审查两份改动 + 全部 chipyard_engine 调用点（run_embench_tiny / check_power_rtl / check_ptw_rtl / check_fence_rtl / compare_chipyard / run_probe）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `evaluate()` 在 `run()` 之前就调 `bootrom_guard.verify(sim)`，只改 `run()` 时相对 sim 仍按调用者 cwd 解析 | ✅已修 | `evaluate()` 入口同样 `_abs(elf/sim/outdir/cwd)` | 节点相对/绝对两段 pass |
| 只改 `run()` 的 outdir 不够：picolibc 的 `_elf_running()` 用 `str(elf)` 作 argv needle，相对 out_dir 与绝对 cmdline 永不匹配（可能让并发池漏判在跑） | ✅已修 | 驱动入口 `out_dir = Path(os.path.abspath(args.work_dir))`，ELF/dirs/needle 同一绝对路径 | sim.log `+loadmem` 实为绝对；3 例 pass |
| `--json` 相对路径由驱动写、由 longrace 按 repo 读，两边只在「驱动 cwd=repo」时一致 | ✅已修 | `--json` 也 abspath（并 mkdir 父目录） | 证据脚本按绝对路径读回 JSON |
| 改驱动路径会不会影响 qemu 引擎 | ✅验证 | 未改 run_qemu，仅入参变绝对 | qemu 3 例 pass（basename/test-hello/dirname） |
| 注入是否真能失败、能否还原 | ✅验证 | 证据脚本 sed 注入 + cp 备份 + md5 对账 + 独立 regreen 段 | run.sh：inject 3 例 blocked-open，还原 md5 5c113b21… 一致后回绿 |
| 节点复验未写入节点仓库 | ✅验证 | 子树 rsync 到节点临时工作副本，任务树软链 `.work`/`.dadao` 到节点仓库产物 | `node.log` 三段全绿 |

### 第 1 轮 reviewer 验收（2026-12-07，中改 ≤35 min；全部本人在独立复核树重跑，rc=被检命令自身）

**判决：Needs Revision**（唯一阻断在任务书完成区/自审表措辞；两处代码改动本身全部核验通过）

- 改前复现：相对 `--work-dir` 跑 1 例 ⇒ rc=1、`basename blocked …(rc=1)`、sim.log 首行 `[WumingLoadMem] ERROR: +loadmem file cannot be opened: …/basename.elf`（复现路径真实）。
- 改后相对 `--work-dir` 3 例（basename/test-hello/dirname）：rc=0、3 pass、`+loadmem=` 全为绝对路径、`cannot be opened` 0 次；改后绝对 `--work-dir` 3 例：rc=0、3 pass、无 open error。
- 其它调用点：`check_ptw_rtl --only arch-ptw-001` rc=0 PASS（`+loadmem` 绝对、无 open error）；embench chipyard `crc32` 改前/改后同命令同结果——均 `timeout(5m)`、sim.log 均无 open error、guest 均在跑（`SYS_WRITE0`）、无 `guard:` FAIL ⇒ 非本件回归。
- 注入（本人 `sed` 改回相对，md5 `5c113b21`→`eb35c763`）：`check.py --mode inject` rc=0（3 例 blocked + `cannot be opened`）；`cp` 还原 md5 回 `5c113b21` 后 `--mode ok` rc=0 回绿。
- 证据：仓库根执行**运行期证据目录内 `run.sh`**（不带 NODE）⇒ rc=0（default/abs/inject/regreen 四段全 PASS + 两套 self-test）；主工作树执行同一脚本 ⇒ rc=2 拒跑。
- self-test：`longrace_sched --self-test` rc=0（128/128）、`longrace --self-test` rc=0（45/45）。
- 范围：仅 2 个代码文件 + 本任务书；无 `spec/`、`.tao/contracts/`、`manifests/`、`Makefile`、版本号升级；主工作树 `git status --porcelain -uall` 0 行、两代码文件 md5 与 HEAD 一致。
- 脚本审核：四段断言均有可达 FAIL 路径、注入段用独立 phase 目录、还原用 cp+md5；`git diff --name-only` 非空那条在「本就有未提交改动」的树上恒真（真门是其后的 blocked+open error 断言）。

**阻断（唯一，需返工）**：`make check-knowledge-refs` 在含本任务书完成区的树上 **rc=2**、`结果: FAIL (2 具体运行期路径不可复现)`（完成区证据脚本具体路径 1 条 + 自审表软链具体路径 1 条，另自审表还有家目录路径）；主树当前 rc=0 只因完成区尚未合入。`docs/Process-07` 登记该门控属 L1「具体运行期路径引用一律 FAIL」，并要求「完成区写完之后必须重跑扫描类门控」。

**改法**：完成区与自审表把具体运行期路径、家目录路径改为「运行期证据目录内的 `run.sh`」「任务树软链 `.work`/`.dadao`」等措辞 ⇒ 重跑 `make check-knowledge-refs` rc=0；代码 0 行变动（以两代码文件 md5 不变佐证），验收命令无需重跑。

**非阻断**：① embench chipyard 单例本机基线即超时（改前改后一致），本机无正例，供架构师知悉；② 注入段 `git diff` 非空判定恒真，建议改为核 md5 变化。

### 第 2 轮 reviewer 复验（2026-12-07，只验第 1 轮阻断项；全部本人重跑，rc=被检命令自身）

**判决：Accepted**

- `make check-knowledge-refs`（分支 worktree）⇒ **rc=0**，`结果: PASS (0 具体运行期路径引用; 0 悬空小节级互指)`。
- 完成区/自审表段与全任务书 grep（`运行期路径`、`/tmp`、`~/`、`/home/`、`/mnt/`）⇒ 0 命中（rc=1）；L48 已改「运行期证据目录内的 `run.sh`」、L78 已改「任务树软链 `.work`/`.dadao`」。
- 代码零改动：`chipyard_engine.py` md5 `5c113b21…`、`run_picolibc_tests_tiny.py` md5 `10d55544…`（与第 1 轮一致）；`git status --porcelain -uall` 仅任务书 + 2 代码文件。
- 主树 `git status --porcelain -uall` 0 行、两代码文件 md5 与 HEAD 一致。
- 第 1 轮其余结论（改前复现、改后相对/绝对 3 例、arch 与 embench 不误伤、注入可达 FAIL 与还原回绿、两套 self-test）沿用，本轮未复跑。
