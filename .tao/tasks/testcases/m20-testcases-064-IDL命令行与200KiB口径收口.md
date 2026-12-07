# m20-testcases-064: IDL 补 semihosting 0x15 + 200 KiB 装载窗口口径收口

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-061`
**可并行分片**：否
**预估**：3–4 h
**档位**：大改（跨 idl 执行器 + 多平台口径核对）
**状态**：待开始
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
