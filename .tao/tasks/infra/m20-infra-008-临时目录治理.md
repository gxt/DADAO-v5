# m20-infra-008: 临时目录治理（arch check_*.py mkdtemp 异常残留 + check_temp_dirs 任务号正则旧约）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（同口径参考 `m20-infra-005`（check_private_dirs 现行正则）已合入，非阻塞）
**可并行分片**：否（两个改动面 `tests/arch/**` 与 `tools/infra/check_temp_dirs.py` 同任务；与任何动这些文件的任务串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-11-29 发现 /tmp 残余，两处）

### ① arch check_*.py 的 `mkdtemp` 临时目录异常路径不清理

`tests/arch/**/check_*.py` 里 `tempfile.mkdtemp(prefix=...)` 造的临时工作目录，正常路径未清、异常路径更不清理 ⇒ `/tmp` 根下堆积 42 个 `hart-selfcheck-*`/`pmem-dma-selfcheck-*`（约 4 MB）。它们**不在** `/tmp/opencode` 下，违反「临时目录一律 `/tmp/opencode/<任务ID>/`」规则，且 `check-temp-dirs` 只扫 `/tmp/opencode` 直接子目录 ⇒ **漏检**。

grep 全量 `mkdtemp` 命中的 `tests/arch/**/check_*.py`（每个文件两处：selfcheck + run）：

| 文件 | selfcheck 行 | run 行 |
|---|---|---|
| `tests/arch/hart/check_hart.py` | 214 | 277 |
| `tests/arch/hart/check_hart_rtl.py` | 159 | 212 |
| `tests/arch/hart/check_escape_rtl.py` | 89 | 117 |
| `tests/arch/pmem/check_pmem_dma.py` | 204 | 265 |
| `tests/arch/pmem/check_pmem_rtl.py` | 155 | 208 |

`tests/arch/common/runlimit.py:149` 用 `tempfile.TemporaryFile()`（`with` 上下文，自动清，不在范围）。`tests/` 与 `tools/` 下其余 `mkdtemp`（`tools/llvm|spec|qemu|testcases|unit/linux` 等）**不在本任务范围**。

关键事实：`tests/arch/README.md:54-55` 已文档化「`mkdtemp` 造的临时目录清理（异常路径也清）+ `KEEP_TMP=1` 保留失败现场」，但 grep `KEEP_TMP` 在 `tests/arch/` **无任何代码读取** ⇒ 该文档是「应然」而非「实然」，当前代码两者皆未实现。

### ② `check_temp_dirs.py` 任务号正则仍是旧约

`tools/infra/check_temp_dirs.py:63` `_TASK_ID = re.compile(r"^([A-Z][A-Z0-9]*-\d{3,4}[a-z]?)(?:-.*)?$")` 是旧约定 `INFRA-910t`，不匹配现行 `mNN-<module>-<NNN>`。故 `/tmp/opencode` 下新式任务目录（如 `m20-testcases-006`）被 `task_book_status` 判为「非任务号名」⇒ **在用任务目录被误报为陈旧**，同时真正残留要人肉清。`check_private_dirs.py:53` 已是现行正则 `^(m\d+-\w+-\d{3,4})(?:-.+)?$`，两门控口径不一致。

## 目标

1. ① 五个 `check_*.py` 的 `mkdtemp` 临时目录改为「正常/异常路径都清理」；确认 `--selfcheck` 跑完 `/tmp` 无 `hart-*`/`pmem-dma-*`/`escape-rtl-*` selfcheck/run 残留。
2. ② `check_temp_dirs.py` 任务号正则改为现行 `^(m\d+-[a-z0-9]+-\d{3,4})(?:-.+)?$`，与 `check_private_dirs.py` 同口径；在用任务豁免正确生效；**保留「只报告不删除」**（R2.4 不 `rmtree`/`unlink`）。
3. ③ 现场验证：`/tmp/opencode` 下在用任务目录不被误报；构造「已验证任务 + >2 h」假目录 ⇒ 门控 rc=1；删除 ⇒ rc=0。
4. ④ 不改 `spec/`、`.tao/contracts/`、引擎（qemu/gem5/RTL/linux/llvm 语义）、`Makefile`；证据 `run.sh` 含注入/还原。

## 范围（真源与落点）

- `tests/arch/hart/check_hart.py`、`tests/arch/hart/check_hart_rtl.py`、`tests/arch/hart/check_escape_rtl.py`、`tests/arch/pmem/check_pmem_dma.py`、`tests/arch/pmem/check_pmem_rtl.py`（各两处 mkdtemp）。
- `tools/infra/check_temp_dirs.py`：`_TASK_ID`（L63）、docstring（L14 旧正则表述）、`--self-test` 夹具（L361–435，旧式 `INFRA-*`/`QEMU-*`/`TASK-*` 号须一并换成现行 `mNN-<module>-<NNN>`，否则自测断红）。
- `tests/arch/README.md:54-55`：若 `KEEP_TMP` 语义变化或 `mkdtemp` 措辞不再准确则同步修订（最小改动）。
- 本任务书。

**不碰**：`Makefile`（其 `check-temp-dirs`/`check-private-dirs` 注释不硬编码正则，无需改）、`spec/`、`.tao/contracts/`、引擎、chipyard 补丁、`tools/infra/check_private_dirs.py`（除非确需口径对齐，默认不动）。

## 约束

独立 `git worktree`（分支 = `m20-infra-008`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`（无参数、含注入→FAIL→还原→回绿真实输出）；完成区 ≤30 行、无运行期路径；还原一律 `cp`+md5；`check_temp_dirs.py` 保持「只报告不删除」。

## 接口规范（② 的精确口径）

- 正则目标值（用户逐字指定）：`re.compile(r"^(m\d+-[a-z0-9]+-\d{3,4})(?:-.+)?$")`，`group(1)` = 主任务号（去 `-review`/`-evidence`/`-work` 等后缀），供 `task_book_status` 做 `tasks.glob(f"*/{tid}-*.md")` / `f"*/{tid}.md"` 查状态。现行模块名均为小写字母/数字，故 `[a-z0-9]+` 与 `check_private_dirs.py` 的 `\w+` 在现行模块名上等价（此处按用户口径取更严的 `[a-z0-9]+`）。
- `IN_USE_STATUS`（待开始/待验收/待返工）豁免语义不变；非在用（已验证/无任务书/非任务号）且 mtime > 2 h ⇒ FAIL，按体积降序前 5 大。

## 验收（逐条贴真实 rc 与输出）

1. ① 改后 `grep -rn "mkdtemp" tests/arch/ --include='*.py'` 的 5 文件命中项均已被清理逻辑包裹（或改为 `TemporaryDirectory`）；每文件 `--selfcheck` 跑通 rc=0，且 `--selfcheck` 前后 `/tmp` 直接子目录里 `hart-*`/`pmem-dma-*`/`escape-rtl-*` 无新增残留（before/after `ls` 对账）。
2. ① 可达 FAIL：把某文件清理逻辑去掉（注入）⇒ 跑 `--selfcheck` 后 `/tmp` 出现对应 selfcheck 残留 ⇒ 红；`cp`+md5 还原 ⇒ 再跑无残留 ⇒ 回绿。
3. ② `python3 tools/infra/check_temp_dirs.py --self-test` 全部 PASS（旧式夹具已换现行号）；`python3 tools/infra/check_private_dirs.py --self-test` 仍 PASS（不受影响）。
4. ③ 现场：`python3 tools/infra/check_temp_dirs.py` 对真实 `/tmp/opencode` 跑，所有「现行号 + 任务书状态 ∈ 在用」目录以 `E ... 视为在用` 列出、**不进** `L` 陈旧清单；构造临时树 `--root`+`--repo`（假任务书 `已验证`）下「`m20-infra-9xx` 目录 + mtime >2 h」⇒ rc=1 且指名；删除该目录 ⇒ rc=0。
5. ② 可达 FAIL：注入把正则改回旧 `^[A-Z][A-Z0-9]*-\d{3,4}[a-z]?$` ⇒ 现场在用现行号目录被误报进 `L` ⇒ rc 变化；`cp`+md5 还原 ⇒ 回绿。
6. 基线红判据：若某门控在 master 基线即红，证据按「与基线逐行相同」判 KNOWN-RED 并登记，不假绿。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待派单；engineer 自审与 reviewer 验收按轮次追加）

## 说明（待主会话转达 / 决策点）

- **`KEEP_TMP` 口径**：README 已文档化但代码从未实现。建议实现清理时保留 `KEEP_TMP=1`（`try/finally` + `shutil.rmtree(ignore_errors=True)`，`KEEP_TMP=1` 时打印保留路径并跳过删除），使文档落为实然、且不改 README 语义；若改用 `tempfile.TemporaryDirectory()`（更简、自动清），则须同步删/改 README L55 的 `KEEP_TMP` 表述。二选一，engineer 在完成区写明选择。run 路径含 `--work-dir`：**只清理 mkdtemp 自建目录，`--work-dir` 传入目录为调用方管理、不得清**。
- **正则 `\w` vs `[a-z0-9]`**：用户逐字口径用 `[a-z0-9]+`，与 `check_private_dirs.py` 的 `\w+` 在现行模块名上等价；默认不改 `check_private_dirs.py`。
