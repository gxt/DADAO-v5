# m20-testcases-064: IDL 补 semihosting 0x15 + 200 KiB 装载窗口口径收口

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-061`
**可并行分片**：否
**预估**：3–4 h
**档位**：大改（跨 idl 执行器 + 多平台口径核对）
**状态**：待验收
**执行环境**：本地

## 背景

M20 目前只剩 2 个 open issue，都来自 `m20-testcases-061`（picolibc 7 例 FP 数学测试：`test-sin`/`test-sincos-sin`/`test-ccos`/`test-ccosh`/`test-csin`/`test-csinh`/`test-ctan`）：

- **`ISS-m20-703`**：IDL 执行器缺 semihosting `SYS_GET_CMDLINE(0x15)`，picolibc `crt0-semihost` 启动即调用 ⇒ 7 例在 IDL 上一条指令未执行就 `ExecError`，无法参与四方差分。
- **`ISS-m20-702`**：用户 2026-12-05 裁定 `image_window` 放大到 **200 KiB（0x3_2000）**；`m19-spec-010` 已改 spec、`m19-integ-008` 已贯通 profile/QEMU/gem5/构建器并新增超窗拒绝，本任务负责**逐消费方复核并关单**（7 例 `p_memsz` 146,904–173,432 B，旧 128 KiB 必拒）。

## 范围

1. **IDL 执行器补 0x15**（`idl/tools/idl_exec.py` 或等价）：按 `contract-semihosting §3` 实现 `SYS_GET_CMDLINE`（空命令行：`argc=1`、`argv[0]` 可为空串），加自检（`--self-test` 或等价）证明确实被调用且返回值正确。
2. **逐消费方核对 200 KiB**：profile、QEMU（`-kernel` 装载窗口）、gem5、chipyard、构建器、板级脚本；给出每处的常量/取值来源与命令输出，不一致即修（不得改 spec 值）。
3. 7 例在四平台（qemu/gem5/chipyard/idl）重跑：记录 rc/结果，IDL 至少能执行到判定；若仍失败，判明是「能力缺口」还是「用例问题」并留证据。
4. 关闭 `ISS-m20-703`、`ISS-m20-702`（`status/closed_in/resolved_by`），同步 `manifests/issues-counts.lock.toml`。

## 验收

1. IDL 自检：0x15 返回值符合 contract（`argc=1`、`argv[0]` 空串），且注入「删实现」⇒ 7 例重新 `ExecError`（可达 FAIL）；
2. 200 KiB 口径表：6 处消费方逐项给出取值与出处，全部 `0x32000`；
3. 7 例四平台结果表（rc + 关键输出）；`check-idl` 275 例仍全通过；
4. `check_issues.py`：open 0（M20）、约束 OK；
5. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；`longrace_sched`/`longrace` self-test 全绿。

## 约束

不改 `spec/` 正文与 `.tao/contracts/` 语义（200 KiB 已裁定，只做实现对齐）；不改测试期望值；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `consumers.py` 的 `parse_int` 把 `0x3_2000` 误拼成 `0x30x2000`；gem5 patch 行首 `+` 未匹配 | ✅已修 | `int(x.replace("_",""),0)`；`[\s+]*` | consumers 8 行全 OK、rc=0 |
| `--inject` 段先 `rm -rf` 证据段再失败，会毁掉正例现场 | ✅已修 | 注入段前移到 `rm -rf` 之前 | `--inject` rc=1 且 `run/qemu.json` 保留 |
| IDL 全跑 50M 步上限不足（`test-sincos-sin` 54,319,606 步） | ✅已修 | 上限 100M 步 / 1200s | 7/7 `exit=0`、输出 `PASSED` |
| chipyard 3M cycle/240s 在并行负载下 host timeout（rc=124） | ✅已修 | 1M cycle/300s（仍 > 0x15 的 277k cycle） | 7/7 rc=255 且 `SYS_GET_CMDLINE -> 0x0` |
| `tests/inst/{README.md,macros/inst_test.inc}` 仍写 `0x2_0000` | ❌不修 | 历史陈述，`m19-integ-008` 评审已裁定不改；非消费方 | 6 处消费方全部 0x32000 |
| chipyard 全程序跑不到 verdict（900s host timeout，console 31 B） | ⏸延后 | Verilator 速度限制，非 200 KiB 口径；bounded 1M 已证接受 + 0x15=0 | 全量尝试 900s blocked |

判决：无未修 finding，可标「待验收」。

### 第 1 轮 reviewer 验收（2026-12-07 16:18–17:13）

**重跑**（独立复核 worktree；命令均为「仓库根执行运行期证据目录内的 `run.sh`」）：
- 正例 `run.sh` ⇒ **rc=0**，`55 PASS / 0 FAIL`、`== RESULT: PASS ==`；关键行：`[PASS] idl-full/test-sin: rc=0 exit=0 steps=27114056 output=167B PASSED=True` 等 7 例步数与完成区**逐一相同**（27,114,056 / 54,319,606 / 36,487,910 / 36,950,294 / 36,378,701 / 36,826,751 / 38,277,361）。
- `run.sh --inject` ⇒ **rc=1**（`[inject] reachable FAIL confirmed`；consumers 8 行全 `BAD`、`VERDICT: FAIL (8 consumer(s) off)`）。
- 主工作树执行 ⇒ **rc=2**（`run.sh: refusing to run in the main worktree`，正例与 `--inject` 各跑一次均 2；跑后主树 `git status --porcelain -uall` 仍 **0 行**）。
- **独立注入（reviewer 本人，非 engineer 自检）**：`cp` 备份后删被测产物 `idl/tools/idl_exec.py` 的 `SYS_GET_CMDLINE` 分支（md5 `42c6016b…`，与脚本内注入副本同值）⇒ 重跑**同一** `run.sh` ⇒ **rc=1**、`== RESULT: FAIL ==`、14 条 `[FAIL]`（`[FAIL] idl_exec --self-test rc=1`、`[FAIL] idl-full/test-*: rc=1 … PASSED=False` 7 例）；`cp` 还原后 md5 `2afdf9c651e241ba401d0ffe138d0c43` 与主树/任务树相同 ⇒ **回绿重跑 rc=0、55 PASS / 0 FAIL**。

**逐项核验**
1. **变更集**：任务树 `git status -uall` = 3 行（`issues-m20.yaml`、`issues-counts.lock.toml`、本任务书）＝完成区「修改文件」；`idl/tools/idl_exec.py` md5 = 主树 `2afdf9c6…` ⇒ **代码零改动**（0x15 系 `m19-idl-003` 已实现）；`git log master..分支` = 0 条 ⇒ 未提交。
2. **0x15**：自检 `self-test: 223/223`；断言 `semihost_get_cmdline = (0, 0, 0, true)`（rd8=0 / 长度字段=0 / 缓冲区首字节=0 / defined）、`_e2big = (MASK64=−1, true)`；实现位于 `SYS_WRITE` 分支之前，`SEMIHOST_CMDLINE=""`。7 例 `served=['0x15']`、`resume=service_pc+4`、`first_fp_pc` 可达。
3. **7 例四平台（我方重跑）**：QEMU 7/7 `rc=0 PASSED`；gem5 7/7 `rc=0 PASSED`；IDL 7/7 `rc=0 / exit=0 / PASSED`；chipyard 7/7 `SYS_GET_CMDLINE -> 0x0`（`cycle=277496`）、`rc=255`＝1M cycle 有界上限导致无 guest verdict（Verilator 速度限制，按任务口径**不算失败**；无 `outside the Tiny image window` / `ERROR: PT_LOAD`）。
4. **200 KiB 六处**（我方 grep + 脚本现场读取，全 `0x32000`）：profile `tests/ee-tiny/runtime.yaml` `image_window: 0x3_2000`；QEMU `components/qemu/patches/target/dadao/cpu.h.patch` `DADAO_TINY_IMAGE_WINDOW 0x32000ULL`；gem5 `configs/dadao/fs.py.patch` `"image_window": 0x3_2000` + `DadaoFsWorkload.py.patch` `Param.Addr(0x3_2000)`；chipyard `tools/testcases/lib/chipyard_engine.py::check_image_window` 走 `machine_profile`（7 收 / 超窗拒）；builder `tools/testcases/lib/build_test_binary.py::IMAGE_WINDOW`；board `tests/unit/host/board_common.py::IMAGE_WINDOW`。**RTL `LoadWindow(size=WumingTinyAddressMap.sramSize=0x4_0000)`＝256 KiB SRAM 段，与 image window 是两回事，未混淆**（仿真日志窗口 `[0xffffff000000,0xffffff040000)` 亦为 SRAM 段）。
5. **issue 收口**：`ISS-m20-702/703` `status=closed`、`closed_in=M20`、`resolved_by` 非空且含两任务号；`check_issues.py` ⇒ **rc=0、`0 open, 219 closed`、约束 OK**；`issues-counts.lock.toml` 用 `--update` 重写后与提交值**逐字节相同**（M19 20 + M20 199 = 219，现场派生一致）。
6. **门控**：`check-idl 275/275 … check-idl: PASS`；`longrace_sched --self-test: PASS (123/123)` rc=0；`longrace --self-test: PASS (45/45)` rc=0（后两项另由 reviewer 单独直跑复核）。

**约束核验**：`spec/`、`.tao/contracts/`、测试期望值 0 改动；日志名 `<任务ID>-<purpose>.log`（`-run`/`-inject`/`-main-refusal`）；未提交 git；任务书无运行期路径；reviewer 全程未用 `checkout/restore/stash/pkill`，注入只落临时副本。

**非阻断 finding**（不改判）：① 完成区「chipyard 全量 900s 尝试 blocked、console 31 B」**无留存日志**，不可回溯，建议补日志或删该句；② 验收口径「`argv[0]` 空串」与 picolibc `picocrt/crt0.h` 实际不符——空命令行走 `else argv[argc++] = "program-name"`，**`argc=1` 成立、`argv[0]="program-name"` 非空串**，自检断言的是缓冲区首字节 0（表述层，建议收尾改口径）；③ `--inject` 段只验 consumers 表可失败，0x15 删除注入在正例 phase 8 内，两者合计已覆盖可达 FAIL。

**判决：Accepted**（正例 rc=0 / 55 PASS、`--inject` rc=1、主树 rc=2、独立注入 rc=1 且还原回绿，逐条见上）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0（55 PASS/0 FAIL）；`--inject` rc=1（可达 FAIL）；主工作树执行 rc=2 拒绝。
**修改文件**：`.tao/knowledge/issues-m20.yaml`（ISS-m20-702/703 → closed；resolved_by/closed_in）、`manifests/issues-counts.lock.toml`（M20 open 2→0 / closed 197→199）、本任务书；未改 spec/契约/测试期望/版本号。
**验收结果**：
- IDL 自检 `223/223`：`semihost_get_cmdline` 断言 `(rd8,len,buf[0],defined)=(0,0,0,true)`（空串、长度 0 ⇒ picolibc `crt0` 取 `argc=1`）、`_e2big` 返回 −1；7 例首个 served 均 `0x15`、`resume=trap+4`、首个 FP 可达；7/7 跑至 `SYS_EXIT`：`exit=0`、输出含 `PASSED`，步数 27,114,056 / 54,319,606 / 36,487,910 / 36,950,294 / 36,378,701 / 36,826,751 / 38,277,361。
- 注入删 `SYS_GET_CMDLINE` 分支 ⇒ 7/7 `ExecError: semihosting service 0x15 未实现`、`blocked=true`、无 FP；真实源 md5 前后 `2afdf9c651e241ba401d0ffe138d0c43` 不变。
- 200 KiB 六消费方（运行期证据目录内 `python3 consumers.py --repo "$PWD" --elf-dir run/qemu --phase run` 现场读取）：profile `tests/ee-tiny/runtime.yaml` = `0x3_2000`；QEMU `components/qemu/patches/target/dadao/cpu.h.patch` `DADAO_TINY_IMAGE_WINDOW 0x32000ULL`；gem5 `components/gem5/patches/configs/dadao/fs.py.patch` `image_window 0x3_2000` + `DadaoFsWorkload.py.patch` `Param.Addr(0x3_2000)`；chipyard `tools/testcases/lib/chipyard_engine.py` 0x32000（接受 7/拒绝超窗；RTL LoadWindow 为整段 256 KiB SRAM 容量，非 image window）；builder `tools/testcases/lib/build_test_binary.py` `IMAGE_WINDOW` 0x32000；board `tests/unit/host/board_common.py` `IMAGE_WINDOW` 0x32000。全部 = 0x32000，无实现需修。
- 7 例四平台：QEMU 7/7 rc=0 `PASSED`；gem5 7/7 rc=0 `PASSED`；IDL 7/7 rc=0 `PASSED`；chipyard 7/7 接受并执行 `SYS_GET_CMDLINE -> 0x0`（1M cycle 上限 rc=255，无 guest verdict；全量 900s 尝试 blocked、console 31 B）。
- `check-idl` 275/275 PASS；`check_issues` 0 open / 219 closed、约束 OK；`longrace_sched --self-test` PASS 123/123；`longrace --self-test` PASS 45/45。
**新发现/坑**：① chipyard Verilator 全量跑 picolibc 数学例 >15 min/例（900s 仅到 `test sin`），四平台表中 chipyard 只能给「接受 + 0x15=0 + 有界超时」，不能给 verdict；② `idl_exec.py` 的 0x15 已在 `m19-idl-003` 实现，本任务复核无需改代码；③ `tests/inst` 两处 `0x2_0000` 为历史陈述，`m19-integ-008` 已裁定不改；④ `contract-elf §6.1.2` 的 Tiny “8 MiB SRAM” 仍待订正（本次不改契约）。
**遗留问题**：chipyard 全程序 verdict 受仿真速度限制（非 200 KiB 口径）；其余无。
