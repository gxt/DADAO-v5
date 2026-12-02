# m20-testcases-027: tests/arch + tests/inst 迁移到 ADR-0065 布局

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-008`/`m20-spec-009`（已合入）；QEMU/gem5/chipyard 的实现迁移（并行/后续）
**可并行分片**：否（`tests/arch`/`arch.yaml`/签名同源，串行）
**预估**：2–4 天
**档位**：大改（复核 ≤60 min）
**状态**：待验收
**执行环境**：本地

## 背景

`ADR-0065` 把 cfx 现场寄存器重排（cg4 rc2 mask / rc3 cause ip；cg5 rc2 mask / rc3 ip；monitor `cg15 rc2` mask；`cfx_hart cg15` rc2/rc3；`cfx_hart cg8` rc0/1/3/4/5），并规定进入即屏蔽。`m20-spec-008`/`009` 已改规范与契约；**测试侧仍是旧布局**：

- `run_arch --self-test` 现有 4 项红：`check_mode_env.py`、`check_hart.py`、`check_pmem_dma.py`、`check_time.py`（驱动/oracle 仍按旧 rc/cg 读字段）；
- `tests/arch` 的签名/expected/carriers 大量按旧布局；
- `tests/inst/11-cfx` 的 register alias 用例、`case-ledger` 需随契约/别名更新复核。

## 阶段 A（本件先做，不依赖引擎）

1. 修 4 个驱动的 `--selfcheck`：`arch/common/check_mode_env.py`、`arch/hart/check_hart.py`、`arch/pmem/check_pmem_dma.py`、`arch/time/check_time.py`；按 **ADR-0065** 的字段位置/名称读 `cg4 rc2/rc3`、`cg5 rc2/rc3`、monitor `cg15 rc2`、`cfx_hart cg15 rc2/rc3`、`cfx_hart cg8 rc0/1/3/4/5`。
2. 同步 `expected.yaml`/oracle 中的字段名/位置（只按规范派生，不按平台输出反推）。
3. 让 `python3 tests/arch/run_arch.py --self-test` **rc=0**；`check-tests-index`、`check-knowledge-refs` rc=0。
4. 不要求三平台实跑通过（引擎迁移未合入）；不修改 `tests/arch` 之外的代码。

## 阶段 B（引擎迁移合入后）

5. 按新布局重跑 `arch-umon/smon/hmon/ptw/hart/pmem/power/time/cache` 的代表集，重生成 `expected.yaml` 签名（用 `--selfcheck`/驱动派生，不手改）。
6. `tests/inst/11-cfx` 的 alias 用例与 `tests/case-ledger.tsv` 复核；`tests/inst` 全量 smoke。
7. 三平台（qemu/gem5/chipyard）逐槽一致；RTL 需 `m20-chipyard-010` 完成。

## 验收

- 阶段 A：`run_arch --self-test` rc=0（4 项由 FAIL 转 PASS），`check-tests-index`/`check-knowledge-refs` rc=0；
- 阶段 B：代表集三平台全绿；`run.sh` 证据；`check-tests-index`/`--selfcheck` rc=0；无按平台反推的期望。
- 不改 spec/契约/引擎/RTL；不弱化断言（禁止把失败写成 GAP 除非有 spec 依据并登记）。

## 约束

- 独立 worktree（分支 `m20-testcases-027`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、无运行期路径。
- 阶段 A 完成即回报；阶段 B 等引擎合入后续派。
- 号段 `ISS-m20-470`–`479`。

## 完成区

**测试结果**：**本件仅完成阶段 A**（阶段 B 全量签名/三平台代表集/`tests/inst` 待引擎合入后续派，见「遗留问题」）。阶段 A 全绿：`check_mode_env/check_hart/check_pmem_dma/check_time --selfcheck` 各 rc=0；`run_arch --self-test` rc=0（4 项 FAIL→PASS，0 FAIL 行）；`check-tests-index`/`check-knowledge-refs` rc=0。证据脚本 `run.sh` rc=0（含注入→FAIL→还原→回绿）。未跑引擎（引擎迁移未合入）。
**修改文件**：驱动/oracle：`common/check_mode_env.py`、`hart/check_cfx15{,_xcut,_lrsc}.py`、`pmem/check_pmem_dma.py`、`pmem/pmem{,_xcut}_oracle.py`、`time/check_time_rtl.py`、`time/time_oracle.py`；探针：`hart/cfx15{,_xcut,_lrsc}.S`、`pmem/pmem{_dma,_xcut}.S`、`time/time.body.S`、`umon/umon_mode_regs.body.S`；登记注释：`hart|pmem|time/expected.yaml`（只改字段名/位置，数值未动）。
**验收结果**：`run_arch --self-test` → `self-test: PASS`；四个 selfcheck → `selfcheck: PASS`；`make check-tests-index` → `结果: PASS（514 条）`；`make check-knowledge-refs` → `结果: PASS (0 具体 .work/** 引用…)`；证据脚本逐项打印 expected/actual rc，注入后 check_hart rc=1、还原 md5 一致后 rc=0。
**新发现/坑**：① [ISS-m20-470] 本会话的 edit 工具按**会话 cwd（主工作树）**解析相对路径，首轮改动误落 `master`；已用 `cp` 从任务 worktree 逐文件还原（主工作树现干净），后续一律用绝对路径——子代理必须确认写入落在任务 worktree。② [ISS-m20-471] 注入/还原若同尺寸且 mtime 同秒，Python 会命中旧 `.pyc` 导致还原后仍红；证据脚本须 `PYTHONDONTWRITEBYTECODE=1` 并清 `*.pyc`。
**遗留问题**：阶段 B（`tests/arch.yaml`/carriers、`modes.yaml`、`ptw/*`、`escape_escalation.S` 等旧布局、三平台代表集、`tests/inst`）未动，按任务书等引擎合入后续派；`expected.yaml` 签名数值未重生成（阶段 B）。无未修 finding。

**追加（2026-12-02，M20 收口 P1/P2）**：`ISS-m20-045`（arch smon/umon 三平台红：cache-001/time-001/umon-011；qemu/gem5/chipyard）、`ISS-m20-043`（arch-hart-001 读 `cfx_hart cg7` 后跳 0 向量）、`ISS-m20-044`（arch-pmem-001 异步计数/多源捕获）、`ISS-m20-482`（arch-hart-001 600 s 超时）并入阶段 B：先按 spec 重派生 expected，再判引擎缺口/探针过期；不得以既有红豁免。
**追加（2026-12-02，spec-010 B 复核转入）**：`tests/arch/ptw/ptw_carrier_tlb.py` 仍按 ADR-0065 前槽位读写 monitor `cg15 rc3` 与 cg4/cg5 现场位，导致 `arch-ptw-022/023` 在 QEMU 上**既有 TIMEOUT**（把 spec-010 B 的两处行为回退重编后同样 TIMEOUT，非本件引入）；阶段 B 必须把这些 carrier 迁到新布局并重跑，不能以“既有红”豁免。

## 审阅记录

### 第 1 轮 engineer 自审

逐行核对 ADR-0065 的字段位置：`cg4 rc2 mask/rc3 cause ip`、`cg5 rc2 mask/rc3 escape ip`、monitor `cg15 rc2` mask（rc3 保留读 0）、`cfx_hart cg15 rc2 mask/rc3 cause ip`、`cg8 rc0 mode/rc1 cfx/rc2 reserved/rc3 id/rc4 cycle/rc5 insn`。探针读序与 oracle 槽序逐块对照（trap 入口、异步三帧、jump 精确点、CFXESC、DMA 三阶段、xcut/lrsc、time cycle）均一致；`expected.yaml` 只改注释，槽数与数值未动；未改 spec/契约/引擎/arch.yaml。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 首轮 edit 相对路径误写主工作树 | ✅已修 | 用 `cp` 从任务 worktree 还原 4 文件，主工作树 `git status` 干净；重做改动均用绝对路径 | 主工作树 `git status --short` 空；任务 worktree 19 文件 M |
| oracle 只改槽名会导致探针读序错位 | ✅已修 | 按 rc0..rc5 自然读序重排 oracle（mask 在 ip 前）并同步 jump/esc 特例；探针仅换寄存器位置 | `check_hart --selfcheck` 5 个实例槽数/自测全 PASS |
| 同尺寸注入后 `.pyc` 缓存使还原假红 | ✅已修 | `run.sh` 设 `PYTHONDONTWRITEBYTECODE=1` 并在注入/还原后清 `*.pyc` | `run.sh` 注入 rc=1、还原 rc=0，总 rc=0 |
| 文档注释仍写 `rc8–rc11`/`rc11`/`cg15 rc3` | ✅已修 | 更新驱动/oracle/探针/expected.yaml 注释为 `cg5 rc0–rc3`、`cg5 rc2`、`cg15 rc2` | `git diff --check` rc=0；门控全绿 |

### 第 1 轮 reviewer 验收（阶段 A）

**重跑（均在任务 worktree 仓库根，reviewer 亲自执行）**
- 4 项 selfcheck：`python3 tests/arch/common/check_mode_env.py|hart/check_hart.py|pmem/check_pmem_dma.py|time/check_time.py --selfcheck` → **4×rc=0**，尾行 `selfcheck: PASS`。
- `python3 tests/arch/run_arch.py --self-test` → **rc=0**，`grep -c FAIL` 现场计数 **0**，8 个驱动行全 `PASS`（含 4 项目标驱动）。
- `make check-tests-index` → **rc=0**（`结果: PASS（514 条…）`）；`make check-knowledge-refs` → **rc=0**（`结果: PASS (0 悬空小节级互指…)`）。
- **基线对照（FAIL→PASS 属实）**：用 `git archive HEAD tests` + 只读软链搭的临时基线树跑同 4 项 → **均 rc=1**，真因分别为 `contract-see §3 缺 cg15 rc3 异步来源掩码初值句`、`spec §4.7: cfx_hart_async_cause_ip must be rc2`、`spec §5.4(七): 'return point, no replay' missing`、`contract-see §3: cfx_hart 'rc2 = cycle' row missing`（临时树已删）。
- **证据脚本**：仓库根执行运行期证据目录内的 `run.sh` → **rc=0**（逐项打印 expected/actual rc，`injected … actual rc=1`、`restore md5 (cee1ed69…) restored`、`check_hart after restore rc=0`）；在**主工作树**执行 → **rc=2** `refusing to run in the main worktree`。
- **reviewer 独立注入（非 engineer 自检）**：给 `tests/arch/pmem/expected.yaml` 的 arch-pmem-001 签名删 1 槽 → 同一脚本 **rc=1**（`check_pmem_dma … actual rc=1`、`[FAIL] arch-pmem-001/hmon: 现场派生 48 槽 ≠ expected.yaml 47 / SLOTS 48`、`run_arch … actual=1`、`m20-testcases-027: FAIL`）→ `cp` 还原 md5 `1f59db0e…` 相等 → 重跑 **rc=0**。

**约束核验**
1. **签名数值未动**：三份 `expected.yaml` 的 `signature:` 行 HEAD/工作树 md5 逐份相同（`66dde89b…`/`971216b2…`/`48f856a8…`），diff 全部落在 `note:`/注释；剥掉注释后的结构行 md5 也相同 ⇒ 只改字段名/位置。
2. **探针字段**：7 个 `.S` 中 monitor `cg15` 只访问 **rc2**（rc3 写 0 处）、`cfx_hart cg8` 读只 **rc3/4/5**（rc0 仅作 RO→CFXREG 写反例）、`cg4` ⊆ rc0–rc5、`cg5` ⊆ rc0–rc3、`cfx_hart cg15` rc0–rc5+rc14/15；`SIGUPD|REC` 计数逐文件与 HEAD 相同（106/35/26/63/28/7/8）⇒ 槽数不变。
3. **ISS-m20-470**：主工作树 `git status --porcelain -uall` **空**；master HEAD = 派单提交 `49813736b`，任务 worktree 同基线，两边无交叉污染、无 `*.bak`/`*.preinject` 残留。
4. **ISS-m20-471**：`run.sh` 已 `export PYTHONDONTWRITEBYTECODE=1` 并在注入/还原后 `find tests/arch -name '*.pyc' -delete`；注入→红→还原→绿在我方重跑与独立注入下均复现。
5. **范围**：改动 20 文件 = `tests/arch/**` 19 个 + 任务书；`arch.yaml`/`modes.yaml`/`ptw/*`/`escape_escalation.S`/`pmem.S`/`check_pmem.py`/`check_hart.py`/`check_time.py`/`tests/inst`/契约/spec/引擎逐个 `git diff --quiet` 确认**未动**，阶段 B 未动不判缺失；`git diff --check` rc=0。
6. **快照对账**：验收前后 `git status --porcelain -uall` 均 20 行逐行相同，19 个改动文件 md5 前后全等。

**非阻断 finding（交 architect 收尾处置）**
- **F1**：完成区「修改文件」多列 `hart/check_hart.py`、`time/check_time.py`——二者 `git diff` 为空，实际由 `check_cfx15.py`/`time_oracle.py` 承载（已核其无字段位置逻辑），请在收尾提交里改清单。
- **F2**：旧显示名残留（仅注释/标签，不影响判据）：`cfx15.S` 现场注释仍写 `rc2 prev ip / rc3 prev intr mask`（与 ADR-0065 D6 相反）、`esc_criteria` 注释仍写 `rc8/rc9`、`check_cfx15.py` 三处标签 `prev ip`、常量名 `ESC_RC11_PATTERN`。

**判决：Accepted（阶段 A）** —— 验收命令在我方重跑下全绿、基线确红、签名与槽数未动、独立注入可红可绿、范围与快照无越界；阶段 B 未做不构成本轮缺失。

### 收尾处置（architect，提交前）

- **F1**：完成区「修改文件」已删 `hart/check_hart.py`、`time/check_time.py`（`time/check_time{,_rtl}.py` → `time/check_time_rtl.py`），按 `git status` 实际清单订正。
- **F2**：`cfx15.S` 现场注释改 `rc2 prev intr mask / rc3 cause ip`；`esc_criteria` 注释改 `escape run mode（cg5 rc0）`/`escape cfx code（cg5 rc1）`；`check_cfx15.py` 三处标签 `prev ip` → `cause ip`；常量 `ESC_RC11_PATTERN` → `ESC_RC2_PATTERN`（`cfx15.S` 3 处 + `check_cfx15.py` 1 处）。仅注释/标签/常量名，断言值未动。
- 完成区补注「本件仅完成阶段 A；阶段 B 待引擎合入后续派」。
