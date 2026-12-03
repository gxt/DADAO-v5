# m20-idl-004: idl_four_way 工作目录隔离（ISS-m20-005 真因在 runner）

**模块**：idl
**项目里程碑**：M20
**依赖**：无（`m20-idl-003` 重试兜底、`m20-integ-006` 空/短流守卫均已合入；本件独立修根因）
**可并行分片**：否（同一取流链单写者：`idl/tools/idl_four_way.py` + `tests/shared/signature.py`（含 `tests/arch/common/signature.py` 薄壳）+ 可能的 `tests/ee-tiny/run_inst_tiny.py`/`tests/arch/common/platform.py`；与 `m20-chipyard-014` 的现场定位结论强耦合，须先定其归属）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；并发压测在本机按 AGENTS §3 并发上限铺开）

## 背景（m20-chipyard-014 现场定位，2026-12-04，证据在其任务书）

`ISS-m20-005`（62 并发下 chipyard 偶发 0 字节/短签名流、rc=0）的真因**不在 RTL**，
而在 runner，两点：

1. `idl/tools/idl_four_way.py` 的 `--work-dir` **默认固定**为各 worktree 共享的
   `test_artifacts/harness/inst-asm/idl-four-way`（`paths.test_artifacts_dir()` =
   `.dadao/tests`，`.dadao` 是主工作树软链 ⇒ 全 worktree 共享同一目录）；
   `run_platforms`（:326）再显式 `--work-dir str(cfg["work"])` 传给
   `run_inst_tiny.py`，把后者已按任务/pid 隔离的 `default_work_dir()`（:166-178，
   `DADAO_TASK_ID`/pid 派生）**覆盖掉**。
2. `signature.run`（`tests/shared/signature.py:133-134`）起跑前
   `Path(out).unlink(missing_ok=True)`，chipyard `+semiout` 以 `"wb"` 截断 ⇒
   并发下读到 0/短流。

实测：4 线程共用同一 `+semiout` ⇒ **57/60 空/短（45 零 + 12 短）且 rc=0**；各用
独立 out ⇒ 0/60；两套件同 work-dir 并发还出现 `ld.lld` SIGBUS（共享中间产物互踩）。

## 要做

1. **工作目录隔离**：`idl_four_way.py` 默认 work-dir 按 `DADAO_TASK_ID`/pid（或
   显式 `--work-dir` 优先级链）派生，**不得**默认共享（与 `run_inst_tiny.py`
   `default_work_dir()` 同口径）。
2. **取流不互踩**：`signature.run` 不再对共享路径预 `unlink`（或输出用唯一临时名
   + 原子 `rename`），使并发写同一 out 也不会 0/短截断。
3. **并发压测**：两套件 + 4 线程共 62 路 ⇒ 0 空/短/SIGBUS；注入（改回固定共享
   dir）⇒ 复现 57/60 空/短红；`cp`+md5 还原 ⇒ 绿。
4. **同类覆盖排查**：若发现 `run_inst_tiny.py`/`platform.py` 也被同一共享路径
   覆盖，一并修（在完成区列清单）。

## 接口规范

- 输入：
  - `idl/tools/idl_four_way.py`（work-dir 默认值 + `run_platforms` 传参）；
  - `tests/shared/signature.py`（`run` 的预 `unlink`；`tests/arch/common/signature.py`
    为薄壳重导出，不复制实现）；
  - 视排查结果可能追加：`tests/ee-tiny/run_inst_tiny.py`、`tests/arch/common/platform.py`。
- 输出：
  1. `idl_four_way.py` 默认 work-dir 按 `DADAO_TASK_ID`/pid（或显式 `--work-dir`
     优先级链）派生，显式 `--work-dir` 仍可覆盖（诊断/单套件用）；
  2. `signature.run` 对共享路径不再预 `unlink`（或唯一临时名 + 原子 `rename`）；
  3. 运行期证据目录内 `run.sh`（含并发压测 + 注入/还原断言）。
- 约束：
  - 不改 RTL、`spec/`、契约、`Makefile` 门控、IDL 语义、qemu/gem5 生产代码；
  - 独立 worktree（分支 = `m20-idl-004`）；不提交 git（状态 `待验收`）；
  - 证据脚本写「运行期证据目录内 `run.sh`」；任务书不写运行期绝对路径 / `.work/**`
    具体路径；完成区 ≤30 行。

## 验收标准

1. `make check-tests-index`、`make check-patch-tree`、`check_issues.py`（
   `python tools/infra/check_issues.py`）均 rc=0。
2. 并发压测（两套件 + 4 线程共 62 路）：0 空流/短流/SIGBUS；给真实次数（0）。
   注入（改回固定共享 dir）⇒ 复现 57/60 空/短红；`cp`+md5 还原 ⇒ 回绿（真实输出，
   非转述）。
3. `ISS-m20-005` 关闭（`resolved_by: m20-idl-004`）；口径见下「关闭口径」。
4. `m20-idl-003` 的 3 次重试保留为并发假红兜底，但**不得**作为唯一防线——本件修
   根因，完成区须写明「重试是兜底、根因（work-dir 隔离 + 取流不互踩）已修」。
5. 回归：`make check-idl`（或等价 `check-idl-sync`/`check-idl-parse`/
   `check-idl-exec-anchor` + 代表集）真 rc=0；`run_inst_tiny.py`（qemu 单平台冒烟）
   不回归。若基线红按 AGENTS §4 基线红判据（本树 vs 基线逐行 `diff` 相同）记
   KNOWN-RED，不伪造成 rc=0。
6. 证据落运行期证据目录内 `run.sh`；完成区 ≤30 行；不提交 git。

## 关闭 ISS-m20-005 的口径

- 本件是 `ISS-m20-005` 的**根因修复**，收尾时由本件置 `closed`、`resolved_by:
  m20-idl-004`（取代 `m20-idl-003` 与 `m20-chipyard-014` 原「RTL 面」口径）。
- `m20-idl-003` 的 3 次重试作为并发假红兜底继续保留，不作为 issue 解决依据。
- `m20-chipyard-014` 的 RTL 前提已被本次定位证伪（真因在 runner 不在 RTL）；其
  归属（重定范围 / 关闭 / 转为其它）由主会话裁定，**不在本件越界处理**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
