# m21-gem5-008: gem5 Minor SE 完整度测试（≤4 h）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（已验证；Minor SE 可用）
**可并行分片**：是（与 `m21-gem5-009` FS 测试并行；共享 gem5 二进制只读，suite 不同）
**预估**：4 h（用户 2026-12-09 给定上限；超时按已完成部分收口）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（共享 gem5 构建产物 + 运行期证据目录）

## 背景

`m21-gem5-002` 已验证 Minor SE 能跑单 ELF；`m21-gem5-003` 只做了 FS 逐指令对拍。用户 2026-12-09 要求：**gem5 Minor 的 SE/FS 分别做比较完整的测试，规模控制在 4 小时内**。本件做 SE 侧；FS 侧见 `m21-gem5-009`。

## 范围

1. 使用主会话提供的**共享 gem5 二进制**（master 113 patch，已 build；不重建、不改 `components/**`）。
2. 在运行期证据目录创建 **SE 配置 wrapper**：向 `configs/dadao/se.py` 的 argv 注入 `--cpu-type minor`（不改仓库 config）；确认 `--two-phase` 等 timing 选项不被误传。
3. 按优先级跑以下 suite（全部 `--engine gem5-se`，`--jobs 24`，记录精确命令/rc/墙钟）：
   - **libc-test static**：`tests/ee-user/run_libc_test_user.py --engine gem5-se --link-mode static --gem5 <GEM5> --gem5-config <WRAPPER> --jobs 24 --json-out <EV>/libc-static.json`；目标全量（当前 337 case）。若 2 h 内未完，按 case 名字典序取前 N（N 现场记录）完成并明确标注「未跑全量」。
   - **llvm-ts static**：`tests/ee-user/run_llvm_ts_user.py --engine gem5-se --link-mode static --limit 30 --jobs 24 --gem5 <GEM5> --gem5-config <WRAPPER> --json-out <EV>/llvm-ts-30.json`；优先挑有代表性的 30 例（若脚本 `--only` 支持分组，按组取）。
   - **Embench/ansibench user**：先查 `tests/ee-user/run_embench_user.py`/`run_ansibench_user.py` 是否支持 `gem5-se`；支持则各跑全量或代表集，不支持则记录「不适用 + 证据」。
4. 分类统计：pass / fail / blocked（工具链/环境/超时）/ timeout；失败必须保留 case 名、rc、日志路径、首条差异；不得把 blocked/timeout 计入 pass。
5. 4 h 墙钟上限：在证据目录记录 START/END；到点停止并按已完成 suite 收口，剩余 suite 标「未跑」。

## 接口规范

- 输入：共享 gem5 二进制、`tests/ee-user/*`、`tests/ee-user/gem5_se_engine.py`、运行期证据目录。
- 输出：SE 测试报告（JSON + 摘要）、失败/阻塞清单、精确命令与墙钟；本任务书完成区。
- 约束：**不改** `components/**`、`tests/**`、`spec/`、`contracts/`、`.tao/contracts/`；不重建 gem5；不跑 `make check-modules`（gate lock）；只写运行期证据目录 + 本任务书。

## 验收标准

1. 至少 **libc-test static 全量**（337）或「按字典序前 N + 明确未跑全量」完成，给出 pass/fail/blocked/timeout 计数。
2. llvm-ts static 至少 30 例（或说明因 4 h 预算未跑及原因）。
3. 所有失败/阻塞/超时**逐条**有 case 名、rc、日志、原因分类；不得静默丢弃。
4. 报告含精确命令、`$GEM5`/wrapper 的 md5 或 commit、START/END 墙钟；一个已知失败/超时被如实分类（负控，不得全绿掩盖）。
5. 若发现真实 Minor SE 缺陷，登记为 issue/后续任务（本件不修代码）。

## 约束

不改仓库代码/配置；共享 gem5 只读；运行期证据目录内的 `run.sh` 必须可在任务 worktree 根执行且拒绝在主工作树执行；完成区 ≤30 行、无具体运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- T1：libc-test 是否同时跑 dynamic（默认只 static；若 4 h 有余再补，预算不足则记录）。
- T2：llvm-ts 30 例的选例口径（按 suite 目录均匀取 vs 固定清单）；本件按脚本 `--limit` 的枚举顺序取前 30，并在报告写明。

## 完成区

**测试结果**：Minor SE 四 suite（`--engine gem5-se` + 注入 `--cpu-type minor` 的 wrapper，jobs 24，static）：① libc-test 全量 **337** → pass 307 / fail 9 / known-fail 1 / blocked 20（timeout 11、MALIGN panic 4、syscall 未实现 3、OOM 1、api 编译 1）；② llvm-ts **30 例**（类别均衡选例，qemu 基线 0.01–0.46 s，见 `llvm-selection.tsv`）→ pass 20 / blocked 10（全 timeout）；③ embench **38** → pass 24 / blocked 14（14 个全为 O0 timeout，19 个 O0 中 5 个通过）；④ ansibench **6** → blocked 6（全 timeout）。timeout 由 driver 归入 blocked，报告按 reason 分列，**未计 pass**。
**修改文件**：仅 `.tao/tasks/gem5/m21-gem5-008-Minor-SE完整度测试.md`（状态 + 完成区 + 自审）；其余均为运行期证据目录产物。
**验收结果**：运行期证据目录内 `run.sh --all` rc=0：**48/48 PASS**（四 suite 重跑 + JSON 现场校验 + wrapper mutation + oracle 反例）；D1 修复后重跑 `09:09:18Z→09:24:02Z` 仍 48/48 rc=0；坏 JSON 注入 `run.sh` rc=1（`json_parse` 等 FAIL），`cp` 还原回绿。默认段 28/28 rc=0、`--inject` 44/44 rc=0。`$GEM5` md5 `6d869867dcdce56a54d26fdf5f874810`、gem5 源 HEAD `ed8ff42`；wrapper md5 `6c5db3eb…`。精确命令/计数/逐条失败/归因见证据目录 `REPORT.md`、`llvm-selection.tsv`、`throughput/` 与四份 JSON；首轮 START `07:22:26Z`、END `08:18:52Z`（≤4 h）。
**新发现/坑**：① `regression/statvfs` 仅 Minor 失败、atomic 通过（Minor 特有）；② `functional/string_memcpy` atomic 通过而 Minor 超时（吞吐）；③ gem5 SE 对未对齐访问在 `faults.hh:81` panic 而非投递 guest MALIGN（host abort；atomic 下 `pthread_cancel` 复现，reviewer 另补 `flockfile-list` 同样）；④ `ppoll`(73)/`linkat`(37) 未实现；⑤ vfork 触 256 MiB 默认内存；⑥ `api/main` 在当前工具链编译失败（与引擎无关）；⑦ driver 把 SIGPIPE 141 标成 CFX13（128+signo 与故障编码冲突）；⑧ Minor 吞吐实测（IntMM）：n1 2.13e5 instr/s（6.48 cyc/instr，37.23 s），64 上下文 6.85e4 instr/s（115.44 s，3.10×），是大量 timeout 根因（`throughput/throughput.tsv`）；⑨ ansibench JSON 缺 per-case `sim_log/run_cmd`（tests 驱动字段，未改 `tests/**`，已知限制）。
**遗留问题**：未修任何代码（按约束）；①–⑨ 建议由主会话登记后续 issue/任务（本件只登记）。T1（dynamic 轮）属待裁定项，验收未要求 dynamic，本件未跑。D9：`embench/md5sum-O0` 是 120 s 边界用例，embench 计数在 24/14 与 25/13 间抖动；报告取首轮 24/14，reviewer 复跑 25/13。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查方式**：逐行审查 wrapper / `run.sh` / 归因脚本，重跑默认段、`--inject`、`--all`；将计数与真实 JSON/日志逐项对账。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `run.sh` 把 suite driver rc=1 当失败（有 fail/blocked 时 rc=1 属正常） | ✅已修 | 新增 `ck_driver`：0/1 通过，2（setup）/75（writer）失败 | `--all` 48/48 PASS rc=0 |
| F2 llvm-ts 无 `--allow-concurrent`，并发构建 writer 时 rc=75 | ✅已修 | llvm suite 加有界 rc=75 重试并打印次数（≤6×30s） | `--all` 实际触发 2 次 rc=75 重试后完成；48/48 PASS |
| F3 oracle 反例原依赖 llvm driver，被 writer-guard 挡（首版 --all 因此红） | ✅已修 | 改为不依赖 driver：hello 输出 vs 上游 reference，匹配→改坏→检出→`cp`+md5 还原→回绿 | `--inject` 6 条 oracle 断言全 PASS |
| F4 未证 wrapper 真的选中 Minor | ✅已修 | inject 段读 `m5out/config.ini`（`type=BaseMinorCPU`+`executeCommitLimit`）；mutant 去掉注入后两项均无 | mutation 检出 PASS、还原回绿 |
| F5 计数是否可能把 blocked/timeout 混入 pass | ✅已修 | 校验断言 `pass` 行 exit==0、四类计数和==total、closure/census | 四份 JSON 校验 PASS |
| F6 选例偏离 T2 的 `--limit 前 30` | ⏸延后（已披露） | 前 30 实为 16 Applications + 14 Benchmarks，Applications 组 qemu 基线至高 840.01 s（lua）；改 30 例类别均衡（基线 0.01–0.46 s，`llvm-selection.tsv`） | llvm pass 20/30；`REPORT.md` 写明口径 |
| F7 `functional/popen` reason 显示 CFX13，实为 128+SIGPIPE | ❌不修（driver 侧、范围外） | 无 | sim.log `signal 13`、exit=141；已登记 |

**复跑**：`run.sh`（默认）28/28 rc=0；`run.sh --inject` 44/44 rc=0；`run.sh --all` 48/48 rc=0。计数现场取自 JSON（307/9/1/20、20/10、24/14、0/6），与日志逐 case 行一致。

#### 第 2 轮 engineer 自审（回应 reviewer D1–D8）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| D1 JSON 解析异常时 stdout 空 → 校验循环 0 次被静默跳过 | ✅已修 | `validate_json` 捕获 `ValueError/OSError`，输出 `json_parse|0|1` + 全部键的 FAIL 行（禁止空输出）；解析器崩溃再兜底 | 注入坏 JSON（`{"total": 337, TRUNCATED`）：`run.sh` rc=1、`json_parse`/`total`/`engine`/`closure_ok`/`census_ok`/`pass_rows` 均 FAIL；`cp` 备份还原后当次 md5 相等（RESTORE_OK） |
| D2 REPORT「all O0 variants」不准 | ✅已修 | 改为「blocked 14 全为 O0 timeout；19 个 O0 中 5 个通过」 | `REPORT.md` 结果段 |
| D3 MALIGN 的 atomic 泛化过宽 | ✅已修 | 收窄为「atomic 下 `pthread_cancel` 复现（reviewer 另补 `flockfile-list`）」；其余 atomic 退出码仅列 `atomic-diff.tsv`，不归入 MALIGN 类 | `REPORT.md` Attribution 段 |
| D4 `qemu 基线 <0.5 s` / `前 30 为 Applications` 无落盘且枚举不准 | ✅已修 | 新增 `llvm-selection.tsv`（前 30 + 选中 30 的基线）；改为 16 Applications + 14 Benchmarks，Applications 至高 840.01 s；选中基线 0.01–0.46 s | `llvm-selection.tsv` 64 行；`REPORT.md` 选例说明 |
| D5 T1「预算按 static 收口」与 56 min/240 min 不符 | ✅已修 | 改为「T1 属待裁定项，验收未要求 dynamic，本件未跑」 | 完成区「遗留问题」 |
| D6 `37 s` / `3.4×` 无落盘测量 | ✅已修 | 新增 `throughput.sh` + `throughput/throughput.tsv`：IntMM 51.26e6 cyc；37.23 s（n1）vs 115.44 s（64 ctx）= 3.10× | `throughput/throughput.tsv`（含 stats.txt） |
| D7 失败表缺 known-fail `functional/strptime` | ✅已修 | 失败表补一行（class=known-fail，musl `%s` parse-only 活证据） | `REPORT.md` 失败表 10 行 |
| D8 ansibench JSON 缺 `sim_log/run_cmd/evidence` | ⏸已知限制（不修） | 不改 `tests/**`、不手改 JSON；在 REPORT/自审登记为驱动字段缺口 | `REPORT.md`「Known limitations」；JSON 仅由 driver 重跑生成 |

**第 2 轮复跑**：`run.sh --all` 见完成区（D1 修改后重跑）；`make check-knowledge-refs` rc=0。

#### 第 1 轮 reviewer 验收

**方式**：只读独立重跑 + 独立反例注入，判决不采信完成区转述；`<EV>`=运行期证据目录、`<WT>`=任务 worktree 根。

- **重跑**：`<WT>` 执行 `<EV>/run.sh` → `SUMMARY checks=28 failed=0 / RESULT: PASS`、rc=0；主工作树执行 → `refusing to run in the main worktree` rc=2；非 git 目录 → `not inside a git worktree` rc=2。
- **`run.sh --all` 独立重跑** → `SUMMARY checks=48 failed=0 / RESULT: PASS`、rc=0，墙钟 13 min 26 s（≤4 h）。
- **计数现场复算**（重跑后新 JSON）：337→307/9/1/20、30→20/10、38→24/14、6→0/6；四份 JSON 逐 case `(case,klass,reason)` 与重跑前备份完全一致；`pass` 行 exit 全 0、`blocked` 行 exit 全 `None`（timeout 未计 pass）。
- **制品身份**：`$GEM5` `6d869867…`、wrapper `6c5db3eb…`、仓库 oracle ref `d300fa70…` 全程未变。
- **独立反例注入 ×2**：① `counts.pass` 307→308 → `counts_sum expected=337 actual=338`、rc=1，`cp` 还原 md5 相等 → 回绿 28/28 rc=0；② wrapper 去掉 minor 注入 → `--inject` 3 条 FAIL、rc=1，还原 md5 `6c5db3eb…` → 44/44 rc=0。
- **抽样复现**：`statvfs` atomic rc=0 / Minor rc=1（`type=BaseMinorCPU`+`executeCommitLimit=2`，打出 `f_bsize: 0`），双侧各 2 次；`string_memcpy` atomic rc=0 wall=72 s vs Minor `timeout after 180s`；4 例 Minor `sim.log` 均 `faults.hh:81 panic: DADAO MALIGN` 且无 `GEM5_EXIT_CAUSE`，另补 `flockfile-list` atomic 同样 panic rc=134；`ppoll`=73、`linkat`=37、`mem_pool.cc:100 OOM`、`api/main` clang `signal.c:97` 均核到原文；`FAULT_NAMES` 覆盖 128–255 ⇒ `elif rc>128` 死分支 → 141 标 `CFX13`（driver 缺陷，`tests/**` 禁改）。
- **门控**：`make check-knowledge-refs` rc=0。
- **判决：Accepted**；缺陷 D1–D8 + 收尾条件 C1（issue 落账）交第 2 轮闭环。

#### 第 2 轮 reviewer 验收（D1–D8 / C1 闭环）

**方式**：同一 worktree 独立重跑 + 独立注入；`<EV>`=运行期证据目录、`<WT>`=任务 worktree 根。

- **D1 ✅**：注入坏 JSON → `[FAIL] json_parse/total/engine/pass_rows_exit0/json_parse_error`、`SUMMARY checks=30 failed=5`、rc=1（fail-closed，不再 0 次循环假绿）；`cp` 还原 md5 相等 → `checks=28 failed=0` rc=0。
- **D2 ✅** `REPORT.md`：改为「blocked 14 全为 O0 timeout；19 个 O0 中 5 个通过」，与实测 `O2 pass 19 / O0 pass 5 / O0 blocked 14` 一致。
- **D3 ✅**：MALIGN 收窄为「atomic 下 `pthread_cancel` 复现 + reviewer 补 `flockfile-list`，不外推到另两例」。
- **D4 ✅**：新增 `llvm-selection.tsv`（64 行）；`selected_30` 与 `llvm-ts-30.json` 的 30 例集合完全相等；`enum_first_30` = 16 Applications + 14 Benchmarks；≥124 s 恰 6 条（lemon/lua/CoMD/Pathfinder/SimpleMOC/XSBench）；选中基线 0.01–0.46 s；抽样 6 条与既有权威 qemu 全量记录逐值相同（溯源可追）。
- **D5 ✅**：完成区改为「T1 属待裁定项，验收未要求 dynamic，本件未跑」。
- **D6 ✅**：新增 `throughput.sh` + `throughput/throughput.tsv`；三行与各自 `stats.txt` 的 `hostSeconds/simTicks/numCycles/simInsts` 逐字段相同；推算 6.48 cyc/instr、2.13e5 / 6.85e4 instr/s、3.10× 与 REPORT 一致。
- **D7 ✅**：失败表 10 行（9 fail + known-fail `functional/strptime`）。
- **D8 ✅**：`REPORT.md`「Known limitations」登记驱动字段缺口；`git diff 8f32ee8c1 -- tests/` 为空；ansibench JSON case 键仍为 `evidence/exit/klass/name/reason/run_seconds`（无 `sim_log`/`run_cmd`），由 driver 重跑生成、未手改。
- **C1 ✅**（在 master 侧复验）：`python3 tools/infra/check_issues.py` rc=0、`11 open, 204 closed (215 entries in 2 ledgers)`；ISS-m21-003..009 共 7 条在册；`m21-gem5-012`/`m21-gem5-013`/`m21-testcases-003` 三件任务书已建；`discussing.md` 逐条登记。注：`<WT>` 基线 `8f32ee8c1` 尚无 `issues-m21.yaml`，在 `<WT>` 跑只扫 1 个 ledger，故 C1 以 master 侧结果为准。
- **独立重跑 `run.sh --all`（第 1 次）**：48 checks → **39 PASS / 9 FAIL、rc=1**；32 条非 inject 断言（preflight 6 + 4 driver + 22 JSON）全 PASS、四 suite 重跑计数复现；9 条 FAIL 全在 inject 段，`sim.log` 均为 `gem5.opt: Permission denied`（rc=126）。**根因＝环境/并发**：共享 gem5 于 `17:45:27` 被并发重建（md5 `6d869867…`→`e6ea151d…`、源 HEAD `5bb42e8`→`3d25526`，同时段有 `_locked-build-gem5` writer 在跑），inject 段正落在替换窗口；**非交付物缺陷**（脚本 fail-closed 而非假绿）。
- **有据重试（第 1/3 次）**：`run.sh --inject` → `SUMMARY checks=44 failed=0 / RESULT: PASS`、rc=0；四份 JSON md5 重试前后完全不变（未重新生成，保持与 REPORT 记录的 `6d869867…` 对应，避免重跑把证据切到另一构建）。
- **⚠ 计数差异（环境性）**：本轮四 suite 重跑得 embench **25/13**、报告为 **24/14**；唯一翻类的是 `embench/md5sum-O0`（报告 120.01 s 超时 → 本轮 119.24 s PASS），其余 37 例类别全同、`run_seconds` 普遍低 1–3 s（主机负载差异）。该例是 120 s 硬边界用例；报告数字在第 1 轮已被我与 engineer 各复现一次，故判为**测量稳定性披露缺口（D9）而非虚报**。其余三组计数 307/9/1/20、20/10、0/6 本轮完全一致。
- **D9（披露，收尾补）**：`REPORT.md`/完成区补一句「`embench/md5sum-O0` 为 120 s 边界用例，embench 计数在 24/14 与 25/13 间抖动」。
- **D10（门控覆盖，收尾补）**：`run.sh` 只断言 total / 四类和 / `pass` 行 exit==0，不断言四类分布 ⇒ 上述漂移对门控不可见；建议补一条分布一致性断言或显式标注边界用例。
- **边界**：`git status -uall` 仅任务书 1 文件；`components/tests/spec/contracts` diff 为空；`make check-knowledge-refs` rc=0（写入本记录后重跑）。
- **判决：维持 Accepted**（D1–D8、C1 全部闭环；D9/D10 为收尾披露与门控补强项，不改变本件结论）。

#### 收尾（D9/D10 + 环境注记）

- **D9（披露，已在完成区落账）**：`embench/md5sum-O0` 是 120 s 硬边界用例，embench 计数在 24/14 与 25/13 间抖动；报告取首轮 24/14、reviewer 复跑 25/13（其余 37 例类别全同，仅该例翻类）。
- **D10（显式标注处置）**：`run.sh` 不断言四类分布（只断言 total / 四类和 / `pass` 行 exit==0）；**不引入会随负载抖动的硬断言**。`run.sh`/REPORT 显式标注「边界用例 `md5sum-O0` 不参与分布断言」，以显式标注处置、不引入 flaky 断言。
- **环境注记**：008 证据对应**首轮二进制**（`$GEM5` `6d869867…`、源 HEAD `ed8ff42`）；共享 gem5 已被 `m21-gem5-011` 重建为 `e6ea151d…`/`3d25526`，后续复跑会看到不同 md5，制品身份以记录 md5 + 时间窗为准（不改历史数字）。
