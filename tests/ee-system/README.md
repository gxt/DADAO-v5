# `tests/ee-system/` — qemu-system + DADAO Linux 执行环境资产（`m20-testcases-039`）

本目录是 **system 执行环境**（Kaiwu-Vast `-M kaiwu-vast` + 私有 Linux 镜像）的驱动与
guest 侧监督器；它**不重新定义任何语料口径**：

| 套件 | 枚举 / 编译 / 期望值真源 | 本目录新增的只是 |
| --- | --- | --- |
| libc-test | `tests/ee-user/run_libc_test_user.py`（直接调用，读它产出的 `run.json` 与 ELF） | system 镜像、批跑、逐例对齐 |
| Embench-IoT | `tests/ee-user/run_embench_user.py`（同上） | 同上 |
| ansibench | Tiny 驱动的 4 件 `CASES`（`tests/ee-tiny/run_ansibench_tiny.py`）+ 语料现场枚举 | Linux/musl 构建路径（Tiny 排除的 4 件重试） |

## 文件

| 文件 | 作用 |
| --- | --- |
| `system_lib.py` | 公共层：静态 musl guest 监督器编译、`newc` 镜像组装（复用 `tools/linux/make_initramfs.py` 的 writer）、**私有** `O=` 内核树（`DADAO_LINUX_BUILD` 指向运行期目录，绝不写共享 `.work/build/linux`）、QEMU 启动（`run_group` 独立 session / group kill / 存活检查）、控制台 marker 解析、逐例判定 |
| `system_init.c` | guest PID 1：挂 `/proc` `/sys` `/tmp`，读 `/plan`，**每例独立进程 + 独立 alarm + 独立进程组**；超时 `kill(-pid, SIGKILL)`；打印 `SYS CASE BEGIN/END` 与 `SYS DONE`；一例卡死/崩溃不中断整批 |
| `run_libc_test_system.py` | libc-test `static`/`dynamic` 两档：调 user 驱动 → 组镜像 → 启动 → 逐例与 qemu-user 基线比较 |
| `run_embench_system.py` | Embench 19 × `-O0/-O2`：同上；PASS = guest exit 0 **且** 三个 board marker；计时只记录不断言（ADR-0058 D5） |
| `run_ansibench_linux.py` | ansibench 全部候选目录现场派生的 Linux/musl 构建；`stream/hint/nbench` 重试，`tripforce` 以 live 编译探针（OpenSSL 头）判结构排除 |
| `run_system_probe.py` | 静态/动态 busybox 探针（`sh -c 'echo ok'` / `ls` / `ps`）+ 一条静态 libc-test canary；`--rename-loader` 做「动态失败、静态不受影响」注入 |
| `run_hang_injection.py` | 单例死循环 + canary：证明 guest alarm 只终结该例、整批继续 |
| `run_llvm_ts_system.py` | **`m20-testcases-040`**：llvm-test-suite 后端。import `tests/ee-user/run_llvm_ts_user.py` 的 `discover`/`prepare_cases`（枚举、RUN_OPTIONS、oracle 同源）；按 user-mode `run_seconds` 现场分 `default`/`night`；guest 捕获每例 stdout/stderr 的 SHA-256 与非空通道 `md5(通道+exit N)`（fpcmp/raw 全量回传），宿主用与 user 驱动相同的 oracle 判定；`--refs-root` 供注入 |
| `render_llvm_ts_report.py` | 从 040 的运行期 JSON 现场生成 `docs/TestReports/M20-testcases-040-llvm-ts-qemu-system.md`（枚举/分层/差异/耗时/注入） |

## 判据与协议

- **system 判定**沿用各语料自己的 oracle：libc-test 的 `main` 返回 `t_status`（exit 0 = 自身检查通过）；
  Embench 的 `verify_benchmark` + 三个 `[board:*]` marker；ansibench 的语料完成字符串。
- **对齐**：与同一次（或给定的）qemu-user `run.json` 逐例比较 PASS/非 PASS；差异逐条带 console
  证据与分类（内核语义差异 / 镜像环境差异 / 用例本身不适用）。
- **卡死继续**：guest 侧 alarm 无法打断内核自旋时，宿主 no-progress watchdog 杀掉 QEMU 组，
  该例记 `host-timeout`，驱动用**剩余 plan** 重启镜像继续跑（`execute_plan`）。
- **每例独立**：`/plan` 一行一例，`timeout` 秒；超时/信号逐例记录 `rc`。

## 跑法

```sh
python3 tests/ee-system/run_libc_test_system.py --mode static \
    --json-out <runtime>/libc-static.json --report-out <runtime>/libc-static.log
python3 tests/ee-system/run_embench_system.py --mode static \
    --json-out <runtime>/embench.json
python3 tests/ee-system/run_ansibench_linux.py --json-out <runtime>/ansibench.json
```

运行期产物（镜像、内核、console、JSON）全部落 `M20_039_RUN`（默认
`/tmp/opencode/m20-testcases-039/system`），不入库。共享运行期根也可用
`M20_SYSTEM_RUN` 指定（`m20-testcases-040` 用后者）。

llvm-test-suite（`m20-testcases-040`）分两步：先用 user 驱动生成基线与
「run 前输入树」快照，再用 system 驱动跑同一条目的 ELF：

```sh
python3 tests/ee-user/run_llvm_ts_user.py --link-mode static --jobs 48 \
    --work-dir <runtime>/work --snapshot-runs <runtime>/snapshot \
    --json-out <runtime>/user-static.json
python3 tests/ee-system/run_llvm_ts_system.py --link-mode static --tier default \
    --baseline-json <runtime>/user-static.json \
    --snapshot-root <runtime>/snapshot --json-out <runtime>/static-default-A.json
```

`--tier night` 跑 MultiSource 中 user-mode ≥ 60 s 的例；
`--link-mode dynamic --only-tree SingleSource/Benchmarks` 跑 dynamic 档。
完整跑法见运行期证据目录的 `run.sh`。本目录**不新增 make 门控**；
交付报告见 `docs/TestReports/`。
