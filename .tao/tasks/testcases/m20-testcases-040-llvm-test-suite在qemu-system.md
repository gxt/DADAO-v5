# m20-testcases-040: llvm-test-suite 在 qemu-system + DADAO Linux 上跑通（子集 + night-run）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-039`（qemu-system 批跑框架与镜像）、`m20-infra-011`（完整 initramfs）
**可并行分片**：否（同一镜像 + 同一批跑框架）
**预估**：2–4 天（含重件时间预算标定）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-11-30 裁定）

qemu-user 上现在跑三套语料；`039` 已接管 libc-test、ansibench、embench-iot。**llvm-test-suite 规模最大**（现场枚举 **214 例**：`SingleSource/Benchmarks` 一 TU 一例 + `MultiSource/Benchmarks`/`Applications` 一程序一例），单例 user-mode 28–183 s（`XSBench` 182.6 s、`nbench` 104.5 s），因此**单独成件**并按「全量枚举、分层执行」做：

- `SingleSource/Benchmarks` **全量**在 qemu-system 上跑；
- `MultiSource` 中 user-mode 单例 **< 60 s** 的进默认批，其余标 `night-run`（判据同档，只是不进每次收尾）；
- 逐例与 qemu-user 基线对齐（用户选定口径）。

## 目标

1. **枚举与编译同源**：复用 `tests/ee-user/run_llvm_ts_user.py` 的枚举规则与编译/链接命令行（`--target=dadao-unknown-elf` + musl 头/库 + `ld.lld`），**禁复制一份改口径**；`Scope A` 的边界（`SingleSource/Benchmarks/**/*.c` 带 `main`、`MultiSource` 一程序一例、上游 curated 源列表）原样继承。
2. **执行后端替换**：复用 039 的 guest 批跑框架（独立进程 + 独立 timeout + watchdog 组杀），不新造第二套。
3. **分层与预算**：按 user-mode 实测耗时把例分为 `default`（< 60 s）与 `night-run`（≥ 60 s）；分档表由运行期实测**现场派生**并落报告，不手写清单；两档都必须可一条命令跑完。
4. **逐例对齐**：与 qemu-user static 基线逐例比较（PASS/FAIL/超时），差异逐条查因并分类（内核语义差异 / 镜像环境差异 / 用例本身不适用），附证据（console 行、exit code、必要时 `-d int` 且 `-D` 限窗）。
5. **dynamic 档**：至少跑 `SingleSource/Benchmarks` 的 dynamic 档并与 qemu-user 对齐；`MultiSource` dynamic 若不跑，写明理由与影响面（不得静默省略）。

## 验收（逐条贴真实 rc）

1. `run.sh` 默认档一条命令完成：构建 → 跑 `SingleSource` 全量 + `MultiSource` 轻量件 → 出对齐报告；**连跑两次结果一致**。
2. `run.sh --night` 跑 `night-run` 档，报总耗时与逐例结果；两次结果一致（或差异有解释）。
3. **枚举现场派生**：214 例的构成（`SingleSource` 多少、`MultiSource` 多少、排除多少及理由）全部现场统计，且与 qemu-user 基线枚举**逐项对账**。
4. **对齐报告**：差异条数 + 每条查因结论；`MultiSource/Applications` 若因缺依赖（如 IPC/多线程/网络）在 guest 内不可跑，必须给出**在 guest 内实际失败的第一现场**（不是宿主静态推测），并登记为结构排除。
5. **注入**：任选一例（建议 `SingleSource/Benchmarks/Misc/mandel-2`），改坏一个期望输出 ⇒ 该例失败并标为差异；`cp`+md5 还原后回绿。另注入一次「单例 hang」⇒ 只该例超时、整批继续。
6. **不新增 make 门控**（门控纳入与否由用户后续裁定）；`check-tests-index`、`check-knowledge-refs` rc=0；`make check` 若红逐条判断。
7. **文档**：报告落 `docs/TestReports/`（跑法、分档依据、差异清单、排除清单、总耗时）；`tests/` 入口脚本登记到 `tests/INDEX`/README。
8. **隔离**：镜像/产物落运行期目录；不改 spec/契约/RTL/引擎、不改 llvm-test-suite 源码（`patchless`，只读）。

## 约束

独立 worktree（分支 = `m20-testcases-040`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-110`–`119`；`JOBS=16`；重件跑批前查 `make check-disk` 与负载，>10 min 的批要落日志与 PID。
