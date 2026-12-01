# m20-testcases-040: llvm-test-suite 在 qemu-system + DADAO Linux 上跑通（子集 + night-run）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-039`（qemu-system 批跑框架与镜像）、`m20-infra-011`（完整 initramfs）
**可并行分片**：否（同一镜像 + 同一批跑框架）
**预估**：2–4 天（含重件时间预算标定）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

## 完成区

**测试结果**：
- 枚举现场派生 **222 = 执行 214 + 结构排除 8**（SingleSource 101；MultiSource/Benchmarks 104、Applications 17）；与 user 基线逐项相等、census 自检 True。分层 **default 209 / night 5**（night：lua 424.5、SimpleMOC 98.3、XSBench 187.4、mafft 518.5、nbench 104.4 s，规则按 user `run_seconds` ≥ 60）。
- static default A：209 例 compared、0 missing，pass 201 / fail 0 / blocked 8，差异 3，墙钟 1587.7 s；B：201 / 0 / 8，差异 3，墙钟 1424.7 s；A/B 硬差异 0，两侧均非 PASS 仅状态不同 1（`ClamAV` blocked-host↔blocked-exit）。差异全部为内核语义（页故障风暴 / die），逐条附 console 证据。
- static night A/B：均 0 pass / 0 fail / 5 blocked，差异各 4，墙钟 352.2 / 2720.9 s；A/B 逐例判定完全一致；签名均为 `dadao: die mode=2 code=0x82` 或 K4 页故障。
- dynamic SingleSource：100/100 PASS、差异 0、墙钟 689.3 s。注入：改坏 `Misc/pi` 期望 ⇒ 1 差异（分类「注入」）、`cp`+md5 还原后 0 差异；2 s 预算 n-body 只该例 timeout、同批 canary pi 仍 pass。
- 门控：`check-tests-index` rc0、`check-knowledge-refs` rc0、`check-test-reports` rc0、`check-disk` rc0；`make check` rc2 仅 `check-milestones-fresh` R1（040 台账未移入「进行中」+ 4 个其它任务 worktree，台账由主会话维护，非本件引入）。干净 `run.sh --all` 跑完（JSON 起止跨度 6775.8 s；仅 stage 1 dynamic 基线被另一会话的 llvm/qemu `install-host` writer-guard 拒 rc=75），随后单独重跑该基线 rc0 并 `--reuse` 复验，尾部 `m20-testcases-040 evidence: PASS`、rc0。

**修改文件**：`tests/ee-system/{run_llvm_ts_system.py,merge_llvm_ts_shards.py,render_llvm_ts_report.py,system_init.c,system_lib.py,README.md}`、`tests/ee-user/run_llvm_ts_user.py`（新增 opt-in `--snapshot-runs`）、`tests/README.md`、`docs/TestReports/M20-testcases-040-llvm-ts-qemu-system.md`、`issues-m20.yaml`（ISS-m20-110/111/112）+ `issues-counts.lock.toml`、本任务书。证据 `run.sh` 在运行期证据目录。

**验收结果**：干净 `run.sh --all`（JSON 跨度 6775.8 s）实跑产出 default A/B、night A/B、dynamic、两注入；dynamic 基线因并发 writer 拒跑后单独补跑（rc0），再 `--reuse` 复验/重渲染（报告连渲两次 md5 相同）。语料两树 `git status` 干净；仓库改动仅上述文件。

**新发现/坑**：① 内核在计算负载下偶发 `die mode=2 code=0x82`、用户页故障风暴与 `cause 0x100` wedge（ISS-m20-110/111/112），night 档 5/5 被其阻断；② K0 loader 只接受 [1 MiB,64 MiB) 的 kernel ELF ⇒ 镜像必须按 shard 拆分（本件按输入体积 + vmlinux 超限自动二分）；③ plan 行曾超 `MAX_ARGS/1024`（ClamAV 26 tokens）⇒ 提到 64/4096；④ RUN_OPTIONS 的 `%S` 是宿主路径 ⇒ 逐 token 重映射到 guest work dir；⑤ guest `CLOCK_MONOTONIC` 慢于宿主墙钟 ⇒ `SYS ALIVE` 心跳改 5 s、watchdog 90 s；⑥ 内核每 tick 打印 `K2 async user`（100 行/s），只影响日志体积；⑦ 运行中编辑 `run.sh` 会让 bash 按旧偏移读新文件（本次触发一次语法错误，重跑复用修复）。

**遗留问题**：① **night 档在 ISS-m20-110/111/112 修复前不能作绿色基线**（5/5 被内核 die/页故障风暴阻断）；② MultiSource dynamic 未跑（报告已写理由与影响面：loader/PIC 路径由 SingleSource dynamic 100 例 + 039 libc-test dynamic 全量覆盖）；③ 计时随宿主负载漂移，分档是本次实测口径；④ `check-milestones-fresh` 红待主会话更新台账；⑤ 复核项 F1/F2（reviewer 非阻断）：`judge()` 的 `evidence` 用 `[-600:]` 截尾会吃掉 `kernel_evidence` 前缀、host-timeout 的 `kernel_evidence` 取整轮首条非 K2 行（可能属更早用例，**不影响本报告结论**，但该 JSON 字段不可作归属依据）；`VersaBench/dbms` 报告证据行是 `K2 async user` 心跳（同窗内实有 9795 条 K3 / 9735 条 K4，分类对、强度弱）——建议后续把 kern 证据改为「在途窗口内」派生并 tail 优先；F3（证据脚本运行中被改导致一次 bash 语法错，交付 PASS 为 `--reuse` 复验）已记「坑」⑦。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-01）

审查范围：`tests/ee-system/run_llvm_ts_system.py`、`merge_llvm_ts_shards.py`、`render_llvm_ts_report.py`、`system_init.c`、`system_lib.py`、`tests/ee-user/run_llvm_ts_user.py` 的 snapshot 分支、`run.sh`、报告。结论：finding 全部处置，判「待验收」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 1 GiB 内核镜像一次装全量 ⇒ K0 ELF-RANGE | ✅已修 | 按输入体积 shard + vmlinux 超 58 MiB 自动二分；每 shard 独立 boot | default 209 例分 3 shard，全部 boot 成功；`image.shards=3` |
| plan 行超 16 tokens/1024 B（ClamAV） | ✅已修 | `MAX_ARGS=64`、`LINE_MAX_LEN=4096` | 该例 `SYS CASE END` 正常上报，无 `bad /plan line` |
| RUN_OPTIONS `%S` 宿主路径进 guest | ✅已修 | `guestify()` 把 unit_dir 前缀换成 `/work/<id>` | ClamAV `-d…/dbdir` 在 guest 内解析 |
| 输出 oracle 需逐例逐字节 | ✅已修 | guest 侧捕获两通道 + SHA-256 + md5(通道+exit) + 1 KiB head；fpcmp/raw 全量回传 | 201/209 static、100/100 dynamic PASS；md5/fpcmp 与 user 驱动同判 |
| 宿主 watchdog 在长例上误杀 | ✅已修 | 5 s `SYS ALIVE` 心跳；90 s no-progress；die 行立即杀 | night mafft/lua 运行期无假超时（被 die 记录） |
| 并行 shard 的 `rows` 变量遮蔽 baseline | ✅已修 | 循环变量改名 `packed`；`baseline_total` 回 214 | 报告「基线 214 / 现场 214」 |
| retry 递归无界（host-timeout 嵌套） | ✅已修 | `retry_enabled` 只递归一层 | 单例/多例 wedge 均只重试一次后收口 |
| 注入分类被正常 K3 页故障误判为内核 | ✅已修 | 完成态 oracle mismatch 不再用 K3/K4 判内核；`--refs-root` 注入标「注入」 | inject-pi 分类=「注入（期望输出被改坏）」 |
| 编辑运行中的 `run.sh` 导致语法错 | ❌不修（流程） | 记录教训：运行期不改脚本；本次以 `--reuse` 重跑 | 重跑 rc0、9 阶段全 PASS |
| `make check` 的 `check-milestones-fresh` 红 | ⏸延后 | 台账归主会话；本件只改任务书状态 | 其余 L1 目标 290 项 PASS；`check-test-reports`/两项门控 rc0 |

### 第 1 轮 reviewer 验收（2026-12-01，大改 ≤60 min）

**重跑记录（本人执行，仓库根 + 相对路径；真实 rc）**
1. 运行期证据目录内 `run.sh --all --reuse` → **rc=0**，19 PASS / 0 FAIL（尾部 `m20-testcases-040 evidence: PASS`）；同一脚本在主工作树执行 → `refusing to run in the main worktree`、**rc=2**。
2. 枚举独立复算（本人 import `discover`/`prepare_cases`）：执行 214 + 排除 8 = 222，SingleSource 101、MultiSource/Benchmarks 104、Applications 17；与 user 基线 **id 集合相等、排除集相等、census ok**；8 条排除抽 3 条有据（`archie-client` 上游 `check_function_exists(re_comp)` 守卫、`aarch64-init-cpu-features` 仅 `ARCH=AArch64`、`siod` 的 `slibu.c:733 d_namlen` 现场存在），且本件 diff 未改 `STRUCTURAL_EXCLUSIONS`。
3. 分层：按规则独立重算 default **209** / night **5**，与 JSON `tiers` 逐项相等；边界 `max(default MultiSource)=53.13 s < 60 ≤ min(night)=98.28 s`；**本人单独重跑 nbench user 轮** → `pass, run_seconds=104.15`（≥60，night 成立）。
4. static default：A `209 compared / 0 missing / pass 201 / fail 0 / blocked 8 / diff 3`、B 同；A/B 硬差异 0（MODE 1：ClamAV 两侧均 blocked）。抽 2 条差异核证据：`consumer-typeset` 的 `K4 … cause=0x8000 ip=0xdc47c`、`Shootout/lists` 的 `K4 … ip=0x24e34`，均**在该例 BEGIN/END 窗口内**（逐行核），分类「内核语义差异」成立。
5. dynamic：`100 compared / pass 100 / diff 0 / missing 0`；MultiSource dynamic 未跑的理由与影响面在报告「限制与说明」写明（不影响判据）。
6. 注入（**本人重跑**）：运行期 refs 副本改坏 `Misc/pi` 首字节 → 驱动 **rc=1**、`diff=1`、分类「注入（期望输出被改坏）」；还原等价轮 → **rc=0**、`diff=0`；仓库 refs md5 前后 `cf444794…` 不变。单例 hang（2 s 预算）→ `n-body status=timeout secs=2.16`、canary `pi pass`、**rc=1**（差异被记录）。
7. 报告：本人连渲 3 次（含交付件）md5 均 `3096cdaa…`；头段「数据来源/运行指纹/复现」齐；除监督器输出文件名模式（临时目录下 `<id>.out/.err`）外无运行期绝对路径；`make check-test-reports` **rc=0**。
8. 门控：`check-tests-index` **rc=0**、`check-knowledge-refs` **rc=0**；`make check` **rc=2**，本人逐个补跑后红项为 **4 个**——`check-patch-tree`（chipyard 补丁/源树不一致；共享源树 reflog 显示 12:05 被他会话 reset+commit，本件未碰 components）、`check-milestones-fresh`（台账：040 行仍在「待开始」而任务书=待验收 + 他会话 4 个 worktree + m19-integ-002；**台账归主会话**）、`check-temp-dirs`（3 个他会话旧临时目录）、`check-private-dirs`（m20-spec-005 陈旧私有树）——**均非 040 引入**。
9. 范围：`git status -uall` 审前/审后逐行相同（12 项，与完成区声明逐项一致）；`git diff` 无 `Makefile`/`components`/`spec`/`contracts`；llvm-test-suite 语料树干净；审后报告/驱动/证据脚本 md5 未变；本人注入轮无残留 qemu。

**非阻断 finding（记档，建议 architect 收尾处置）**
- **F1** `judge()` 的 `evidence` 用 `[-600:]` 截尾会吃掉 `kernel_evidence` 前缀；且 host-timeout 的 `kernel_evidence` 取**整轮首条**非 K2 行（可能属更早用例）。本报告 7 条差异的展示证据均来自在途 console 尾部、逐条核过**在窗内**，结论不受影响，但该 JSON 字段不可作归属依据。
- **F2** `VersaBench/dbms` 报告证据行是 `K2 async user` 心跳，而同窗内实有 9795 条 `K3 pf` / 9735 条 `K4`；分类正确、证据强度偏弱。
- **F3** 干净 `--all` 跑完后曾在运行中改证据脚本致一次 bash 语法错；交付 PASS 日志为 `--reuse` 复验（完成区已记），建议约定「运行期脚本运行中不改」。

**判决：Accepted**（验收 1–8 全部在本人重跑下成立；F1–F3 为报告层/流程层非阻断项，不改判据、计数与门控）
