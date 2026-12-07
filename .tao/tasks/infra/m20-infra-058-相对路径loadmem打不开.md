# m20-infra-058: 逐 case 相对路径传给模拟器导致 `+loadmem` 打不开（chipyard picolibc 140 blocked）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-052`（逐 item work-dir）
**可并行分片**：否
**预估**：1–2 h
**档位**：中改
**状态**：待开始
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
