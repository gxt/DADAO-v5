# m20-llvm-009: LLVM lit 对齐 cfx 寄存器重排（rc2/rc3）

**模块**：llvm
**项目里程碑**：M20
**依赖**：`m20-spec-008`（新布局已合入；`contracts/cfx-aliases.txt` 已生成 rc3）
**可并行分片**：否（单文件 + case-ledger）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m20-spec-008` 把 `cg4`/`cg5` 的 rc2/rc3 互换、monitor mask 迁到 `cg15 rc2`、`cfx_hart cg8` 重排；LLVM 的别名表是**运行期数据**（`contracts/cfx-aliases.txt`），已由 spec-008 重生成，所以汇编器/反汇编器**不需要重编**。但 lit 里手写的编码期望仍是旧值：

- `tests/unit/llvm/lit/MC/DADAO/cfx2-trap-escape.s:70/72/74`：`cfx2rd cfx_umon_excp_cause_ip, rd2` 的 `(cfxha=0,cg=4,rc=2)` 与 `@enc 7a004082` 应为 **rc=3 / `7a0040c2`**。
- 同文件若有 `cfx_umon_excp_escape_*`、`cfx_<monitor>_async_intr_mask`、`cfx_hart_*` 的旧 rc 期望，一并改。

## 范围

1. `tests/unit/llvm/lit/MC/DADAO/cfx2-trap-escape.s`：
   - 更新 `@@` 注释里的 `(cfxha=..., cg=..., rc=...)` 与 `OBJ`/`@enc` 期望（以 `llvm-mc` 现场输出为准，但**先确认**它来自新别名表，不是手改反推）；
   - 补 1–2 行新别名（如 `cfx_hart_current_run_mode`、`cfx_hart_current_cfx_code`、`cfx_hart_async_cause_ip`）证明表已更新。
2. 重新生成 `tests/case-ledger.tsv`（`python3 tools/infra/check_case_ledger.py --write`）。
3. **不改** LLVM 源码/补丁、不改 `contracts/cfx-aliases.txt`（那是 spec-008 的产物）、不改其它 lit 用例（除非同文件）。
4. 不改 spec/契约/引擎/内核。

## 验收

- `make check-cfx-vectors` rc=0（36 条）；
- `make check-lit`（或仓库对应的 lit 目标）rc=0；
- `check-case-ledger` rc=0；`git diff --check` 干净；
- 贴真实 rc 与 1–2 条新编码输出（`llvm-mc` 现场）。

## 约束

- 独立 worktree（分支 `m20-llvm-009`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
