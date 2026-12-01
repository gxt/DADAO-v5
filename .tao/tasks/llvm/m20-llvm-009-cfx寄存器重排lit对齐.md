# m20-llvm-009: LLVM lit 对齐 cfx 寄存器重排（rc2/rc3）

**模块**：llvm
**项目里程碑**：M20
**依赖**：`m20-spec-008`（新布局已合入；`contracts/cfx-aliases.txt` 已生成 rc3）
**可并行分片**：否（单文件 + case-ledger）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

- `make check-cfx-vectors` rc=0（38 条）；
- `make check-lit`（或仓库对应的 lit 目标）rc=0；
- `check-case-ledger` rc=0；`git diff --check` 干净；
- 贴真实 rc 与 1–2 条新编码输出（`llvm-mc` 现场）。

## 约束

- 独立 worktree（分支 `m20-llvm-009`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：证据脚本 18/18 PASS（rc=0）。`check-cfx-vectors` 38 条、错误 0（基线 36，新增 2 条）；`check-lit` 190/190；`check-case-ledger` 5899 条（asm 5333 / lit 566）PASS；`git diff --check` rc=0。
**修改文件**：`tests/unit/llvm/lit/MC/DADAO/cfx2-trap-escape.s`、`tests/unit/llvm/lit/MC/DADAO/cfx-alias-runtime.s`（越界披露，见下）、`tests/case-ledger.tsv`（`--write` 重生成）。
**验收结果**：先 `make install-cfx-aliases`（rc=0）刷新运行期表，`check-cfx-alias-install` 6/6 通过；`llvm-mc` 现场输出 `7a 00 40 c2 cfx2rd cfx_umon_excp_cause_ip, rd2`，`7a 3c 80 02 cfx2rd cfx_hart_current_run_mode, rd2`，`7a 3c f0 c2 cfx2rd cfx_hart_async_cause_ip, rd2`；旧元组 `cfx_umon,cg4,rc2` 现打印 `cfx_umon_excp_prev_intr_mask`（证明读的是新表，非手改反推）。
**新发现/坑**：① spec-008 漏改 `cfx-alias-runtime.s` 的自定义改名表（`hart_cycle` 已迁到 `15 8 4`，文件仍写 `15 8 2`），若只改 lit 期望则 `make check-lit` 必红——已同步该一行并披露；② 共享安装根的运行期别名表在 spec-008 后未刷新，需 `make install-cfx-aliases`（仅拷贝、不重编 LLVM），否则 lit 用旧名；③ 向量数由 36→38 是新增 2 条别名用例所致，计数现场派生未写死。④ reviewer 非阻断：证据脚本 `run.sh` 硬编码宿主绝对路径（`llvm-mc`/`llvm-objdump`），换环境/改安装根即失效——脚本在运行期证据目录、不入库，不修。⑤ reviewer 非阻断：`run.sh` 内部 oracle 注入只打临时副本，产品本身已被注入时其自检报 `identical (empty injection)`，须靠对真实产物的注入兜底——脚本不入库，不修。
**遗留问题**：无。越界文件 `cfx-alias-runtime.s` 的改动为 spec-008 重排的直接后果，请复核确认；未改 LLVM 源码/补丁、`contracts/cfx-aliases.txt`。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `cfx-alias-runtime.s` 仍用旧 `hart_cycle` 元组，check-lit 红（spec-008 遗留） | ✅已修 | 自定义表 `15 8 2`→`15 8 4` | `make check-lit` 190/190，rc=0 |
| 安装根别名表滞后导致 llvm-mc 读旧名 | ✅已修 | `make install-cfx-aliases`（数据拷贝，无重编） | `check-cfx-alias-install` 6/6 PASS；旧元组反汇编为 `prev_intr_mask` |
| 向量期望需以现场为准而非手改反推 | ✅已修 | 用刷新后的 `llvm-mc` 现场派生 rc3 与 2 条新别名编码 | evidence 中 `llvm_objdump` 7 条 hex 断言 |
| 新增 2 条向量使 `check-cfx-vectors` 由 36→38 | ❌不修 | 计数现场派生，不写死 | oracle 输出「向量 38 条，错误 0 条」 |

### 第 1 轮 reviewer 验收

**重跑（全部本人执行）**：`make check-cfx-vectors` →「向量 38 条，错误 0 条」rc=0；`make check-lit` → 190/190、Failed 0，rc=0；`make check-case-ledger` → 5899 条（asm 5333 / lit 566）rc=0；`make check-cfx-alias-install` → PASS (6 checks) rc=0；仓库根执行运行期证据目录内的 `run.sh` → 18/18 PASS rc=0；`git diff --check` rc=0。

**编码来源（非手改反推）**：我用安装根 `llvm-mc`/`llvm-objdump` 现场汇编反汇编：`cfx_umon_excp_cause_ip`→`7a 00 40 c2`、`cfx_hart_current_run_mode`→`7a 3c 80 02`、`cfx_hart_async_cause_ip`→`7a 3c f0 c2`，与 lit 期望一致；旧元组 `cg4,rc2` 现反汇编为 `cfx_umon_excp_prev_intr_mask`；`contracts/cfx-aliases.txt` 内 `reg cfx_umon_excp_cause_ip 0 4 3`、`reg cfx_hart_async_cause_ip 15 15 3` 与之吻合 ⇒ 期望派生自新表。

**越界一行（必要且最小）**：cp+md5 备份后把 `cfx-alias-runtime.s` 回退为 `15 8 2`，`make check-lit` 变 **189/190、rc=2**（RENAMED 断言失配）；不改确实会红。cp 还原后 md5 复等（`07c09684…`）。

**独立注入（改真实产物）**：`cfx2-trap-escape.s` 的 `@enc 7a0040c2`→`7a004082` 后重跑同一 `run.sh` → **FAIL (4/17) rc=1**（`check_cfx_vectors` rc=2）；cp 还原 md5 复等（`05e1eaf5…`）→ 重跑 18/18 rc=0。另在主工作树执行 `run.sh` → 拒绝运行 **rc=2**（ISS-left-019 判据成立）。

**范围对账**：开工/收尾 `git status --porcelain -uall` 均为同一 4 文件（任务书 + `cfx2-trap-escape.s` + `cfx-alias-runtime.s` + `case-ledger.tsv`），无临时残留；`check_case_ledger.py --write` 重生成后 md5 前后相等（`e736b832…`）；未动 LLVM 源码/补丁、`contracts/cfx-aliases.txt`、spec/契约/引擎。

**finding（非阻断）**：① 任务书验收行仍写「36 条」，现场为 38（新增 2 条别名用例），请 architect 收尾改成 38；② `run.sh` 硬编码宿主绝对路径（`llvm-mc`/`llvm-objdump`），换环境即失效；③ `run.sh` 内部 oracle 注入只打临时副本，产品已被注入时报 `identical (empty injection)`（我实测），其自检不独立，须靠本轮这种对真实产物的注入兜底。

**判决：Accepted**
