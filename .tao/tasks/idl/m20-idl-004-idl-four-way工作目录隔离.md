# m20-idl-004: idl_four_way 工作目录隔离（ISS-m20-005 真因在 runner）

**模块**：idl
**项目里程碑**：M20
**依赖**：无（`m20-idl-003` 重试兜底、`m20-integ-006` 空/短流守卫均已合入；本件独立修根因）
**可并行分片**：否（同一取流链单写者：`idl/tools/idl_four_way.py` + `tests/shared/signature.py`（含 `tests/arch/common/signature.py` 薄壳）+ 可能的 `tests/ee-tiny/run_inst_tiny.py`/`tests/arch/common/platform.py`；与 `m20-chipyard-014` 的现场定位结论强耦合，须先定其归属）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min）
**状态**：待验收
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

**测试结果**：运行期证据目录内 `run.sh` **54/54 rc=0**。B 62 路（`idl_four_way` + `run_inst_tiny` 两套件各 4 线程 + 4 线程×15 共用同一 `out`）：probe 60/60 全 216 B、0 空/0 短/`bad_rc=[]`；两套件 rc=0、`retry_count` 全 0、无 SIGBUS/暂存残留。C 注入（默认固定共享 dir + 预 `unlink` 直写）：58/60 空/短（37 零 + 21 短）、失败流 rc 全 0。D `cp`+md5 还原后同组合回绿（60/60）。
**修改文件**：`idl/tools/idl_four_way.py`、`tests/shared/signature.py`、`.tao/knowledge/issues-m20.yaml`、`manifests/issues-counts.lock.toml`（+ 运行期证据目录内 `run.sh`/`probe_chipyard.py`/`inject_legacy.py`/`README.md`）。
**验收结果**：
- 目录隔离：同 `DADAO_TASK_ID` 两进程默认目录仍不同（`…/idl-four-way/<task>-pid<pid>`）；显式 `--work-dir` 仍优先。
- 取流：`signature.run` 起跑前 `unlink` 已去掉；四个 `capture` 一律同目录唯一暂存 + `os.replace`（无 `.tmp.*` 残留）。
- 门控：`check-tests-index`、`check-patch-tree`（480 patches OK）、`check_issues`、`check-idl-sync/parse/exec-anchor`、`run_inst_tiny` qemu 冒烟均 rc=0；gem5 单例 `ld.o_rrii_rd`（idl+gem5）1/1 PASS，capture 改动不回归。
- `ISS-m20-005` 已置 closed，`resolved_by: m20-idl-004`；**`m20-idl-003` 的 3 次重试保留为并发假红兜底、不再是唯一防线**（根因 = work-dir 隔离 + 取流原子化已修）。
**复核**：第 1 轮 Accepted（2026-12-04；54/0、独立注入 ⇒ 16 FAIL/还原绿、60/60 全 216 B、retry 全 0）。
**新发现/坑**：① 只回退「固定共享 dir」或只回退「预 unlink 直写」都复现不了历史 0/短流（另一处仍防截断），注入须按整条修复回退。② 暂存必须在**同目录**（跨 FS rename 非原子），且起跑前建空占位（不产流时以空流覆盖旧 out）。③ 同类排查：`run_inst_tiny.default_work_dir` 已 task/pid 隔离（无改动，被 idl 显式覆盖的问题已由本件消除）；`platform.py` 只用 `ctx.work`，但 `run_arch.py` 默认 `test_artifacts/arch/run_arch` 仍固定共享（门控均显式 `--work-dir`，不在本件范围）。④ 证据脚本初版用子 shell `$!` 推默认目录（是 subshell pid）导致假红，改 stamp+JSON 内容现场定位。
**遗留问题**：① `run_arch.py` 默认 work-dir 固定共享（同类，建议另立任务）。② `m20-chipyard-014` 的 RTL 面归属由主会话裁定，本件不越界。③（reviewer 非阻断）注入 57–58/60 属竞态波动，判据 `bad>0` 现场判定（非写死）。④（reviewer 非阻断）`run.sh` 的 SIGBUS/`Killed` grep 只扫段目录顶层 `*.log`，套件内层 `log/` 不在扫描面（套件 rc/records/retry 已间接覆盖）。

## 审阅记录

#### 第 1 轮 engineer 自审

审查方式：逐行审 `signature.run`/四个 `_capture_*`/`default_work_dir` 与证据脚本；多轮重跑（末两次均 54/54）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 证据脚本用子 shell `$!` 推 A 的默认目录（实为 subshell pid），B/D 假红 | ✅已修 | 改 stamp + `run_inst_tiny.json` 内容（4 记录且含 4 cid）现场定位 | 末次 B/D「A 内部 JSON 存在=yes、records=4」PASS |
| F2 retry_count 断言在 JSON 缺失时恒 0（恒真） | ✅已修 | 先断言 JSON 存在且 records 数=4，再统计 retry | 同上；注入/还原不掩盖 |
| F3 注入 `bad_rc` 期望误写 `[]`（实际 `[0]`） | ✅已修 | 期望改 `[0]`（历史形态=rc 全 0） | 末次 C 注入 58/60、`bad_rc=[0]` PASS |
| F4 暂存跨目录会退化为非原子 | ✅已修 | `staging_path` 用 `with_name` 同目录；起跑前建空占位 | 无 `.tmp.*` 残留；B/D 60/60 全 216 B |
| F5 只改 idl 默认目录是否足够 | ✅已修 | 同时原子化取流（两处都是必需条件） | C 注入两处一起回退 ⇒ 58/60 红；只回退其一不红 |
| F6 `run_inst_tiny`/`platform.py` 同类覆盖 | ✅不修 | 前者已 task/pid 隔离；后者用 `ctx.work`；`run_arch` 默认固定已记遗留 | 完成区「新发现/坑 ③」 |

判决：finding 全部已修/登记；证据 54/54 rc=0。任务状态 → 待验收。

#### 第 1 轮 reviewer 验收（2026-12-04 04:54–05:26，全部本人重跑）

**重跑记录**（证据脚本 = 仓库根执行运行期证据目录内的 `run.sh`；主工作树实跑 `rc=2 refusing to run in the main worktree`，仓库根判据生效）：
- run1：`PASS=54 FAIL=0 / EXIT=0`；B 段 `probe={"bad":0,"bad_rc":[],"runs":60,"sizes":[216]}`、A/B rc=0、`retry_count` 全 0、无 SIGBUS、无 `.tmp.*` 残留；C 注入 `bad/zero/short/bad_rc = 57 39 18 [0]`（= 任务书 57/60 形态）；D 还原 md5 `134ef596…/6ad63caf…` 与注入前一致，post 段 60/60 全 216 B。
- **独立注入**（reviewer 自己 `cp` 备份 + 预注入，非 engineer 自检）：run2 `PASS=38 FAIL=16 / EXIT=1`——A「默认目录两进程不同」FAIL、B 段 `bad=52（37 零+15 短） bad_rc=[0]`、C 注入锚点 rc=1、D post `bad=52`；`cp`+md5 还原（哈希回原值）后 run3 `PASS=54 FAIL=0 / EXIT=0` 回绿（B 60/60 全 216 B、C 注入 57/60）。
- 门控（run1/run3 两轮 E 段均 rc=0）：`check-tests-index`、`check-patch-tree`（`480 patches OK` 各 1 次）、`check_issues`、`check-idl-sync/parse/exec-anchor`、`run_inst_tiny` qemu 冒烟 1/1、代表集 `check_four_way: 4/4`；本人另跑 gem5 单例 `--platforms gem5 --only ld.o_rrii_rd` → rc=0、`1/1 例四方一致`。

**约束核验**：隔离 `default_work_dir()`=`…/inst-asm/idl-four-way/<DADAO_TASK_ID>-pid<pid>`（A 段 PASS）、显式 `--work-dir` 优先；`signature.run` 起跑前 `unlink` 已删、同目录 `pid+uuid` 暂存 + 空占位 + `os.replace`、四个 `_capture_*` 均走 `staging_path`（代码核）、`power_vast` 自清旧文件无回归；`run_inst_tiny` 已 task/pid 隔离（无改动）、`platform.py` 仅 `ctx.work`、`run_arch.py` 默认仍固定共享且门控显式 `--work-dir`（遗留已记）；`ISS-m20-005` `closed / closed_in: M20 / resolved_by: m20-idl-004`、完成区写明 `m20-idl-003` 3 次重试仅兜底；变更集恰 5 文件、无 `spec/contracts/Makefile/RTL` 改动、脚本无 `pkill -f`/`git checkout`、完成区 13 行、任务书无运行期绝对路径；写入本记录前 `git status -uall` 与验收前快照逐行相同、4 个数据文件 md5 与注入前快照一致（未提交、未动 git；本记录仅改任务书自身）。

**finding（非阻断）**：① 完成区「注入 58/60」与本人三轮 57/60、58/60、57/60 属竞态波动（脚本判据 `bad>0` 现场判定，非写死）；② `run.sh` 的 SIGBUS/`Killed` grep 只扫段目录顶层 `*.log`，套件内层 `log/` 不在扫描面（套件 rc/records/retry 已间接覆盖）。

**判决：Accepted**——验收命令块本人重跑全绿（54/54 ×2、独立注入 16 FAIL 可失败、门控 rc=0、gem5 1/1、快照对账一致），硬约束无违反。
