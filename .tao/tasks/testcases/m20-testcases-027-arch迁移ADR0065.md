# m20-testcases-027: tests/arch + tests/inst 迁移到 ADR-0065 布局

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-008`/`m20-spec-009`（已合入）；QEMU/gem5/chipyard 的实现迁移（并行/后续）
**可并行分片**：否（`tests/arch`/`arch.yaml`/签名同源，串行）
**预估**：2–4 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

## 完成区（阶段 B，2026-12-03）

**复核**：阶段 B 第 2 轮 Accepted（2026-12-03；六格全绿、注入可达 FAIL）

**测试结果**：qemu hmon 45/45、smon 28/28、umon 31/31 PASS；gem5 timing/atomic hmon 45/45（10 asm GAP=平台未接线）、smon 28/28、umon 31/31 PASS；chipyard RTL ptw 22/22、cache/time 6/6（1 登记 GAP：cache-004 CACHE-27）、hart 001–004 4/4、pmem 001–003 3/3、umon-013 1/1；`arch-hart-001` 实测 **239,351 cycles / 103 s**（8M 上限未触及）。chipyard cache-001/time-001 的 hmon/smon/umon 六格全 PASS（83/84/87 s、72/72/72 s）。跨平台（mode=hmon）ptw-002/cache-001/time-001/pmem-001/hart-001 各 3 平台 PASS。`check-inst-asm` 274/274；escape_ciii/cfx2rc/cfx2rd 单例 PASS。门控 `--self-test`/`check-arch-self-test`/`check-tests-index`/`check-knowledge-refs`/`check-asm-prose`/`check-case-ledger` 全 rc=0；证据 `run.sh` 22 项 PASS、227 s（含 chipyard S/U 六格）。
**修改文件**：`tests/arch/{ptw/ptw_carrier_tlb.py,ptw/ptw_sig.S,ptw/expected.yaml,pmem/pmem.S,hart/escape_escalation.S,hart/cfx15_xcut.S,umon/{m5_perm_mask_cfxperm.S,m5_trap_escape.S,umon_fence.py},common/{env-smon,env-umon}/env.S,cache/{cache.body.S,cache_rtl.S},time/time_rtl.S,umon/mode_entry.S,modes.yaml}`；`tests/inst/11-cfx/{escape_ciii_cfx.S,cfx2rc_crrr_cfx.S,cfx2rd_crrr_cfx.S,trap_ciii_cfx.S}`；`tools/chipyard/cfx/{moderows.S,m20cfx.S,check_moderows.py,check_m20cfx.py}`；`tests/case-ledger.tsv`（重生成）、`tests/data/cfx/cfx-register-matrix.tsv`（仅 4 monitor cg15 rc2 8 行）。
**验收结果**：`run.sh` 尾行 `PASS=22 FAIL=0 total_wall=227s`（含六格 S/U）；`check-arch-self-test: PASS`；`check-inst-asm: PASS（274/274）`；`check_moderows: PASS (vast, 81 slots)`；`check_m20cfx: PASS (27 slots)`；`check_escape_rtl: PASS（SYS_EXIT 0）`；R1 注入旧 `rc10/rc8` → cache smon rc=1(126 s)、time umon rc=2(120 s)，`cp`+md5 还原后六格全 PASS。
**新发现/坑**：① ADR-0065 D1 使**嵌套内层** `prev_intr_mask` = 全 1（外层进入已置位），期望须按 D1 派生而非沿用 FRAME_MASK（ptw-023 实测）。② 跨模式 `trap` 进入即屏蔽 ⇒ umon 用例须在 body 重开 TIMER（cfx15_xcut 首槽）。③ `CAUSE_IP_RC` 不覆盖 resume 硬编码路径，注入须选断言 cause_ip 的 ptw-015。④ `run_arch` 无 `--jobs`，本件用 shell 并行（qemu 3 路+gem5 2 路：29 s vs 串行和 85 s，2.9×；RTL 3 路：141 s vs 和 228 s，1.6×；RTL S/U 六格 6 路：总 227 s 内完成）；无 >30 min 长例 ⇒ 未派节点。⑤ `check_moderows.py` 的 `tools/integ/cfx3` import 路径已移到 `tools/testcases/integ/cfx3`（顺手修）。⑥ `pmem.S` 另有 8 处 `cg3/cg2 rc10` 旧向量位（0.8.1 前）使 `trap` 回 `_start`；已改 `rc15`，首例已到 `escape`（该 RTL 寄存器面探针 >2M cycles，非门控/代表集）。⑦【R1】chipyard cache-001/time-001 的 S/U 超时根因是 **RTL 探针仍写 0.8.1 前的 `cg3 rc10`（向量）/`rc8`（switch）**（cache_rtl/time_rtl/mode_entry）；迁 `rc15/rc14` 后六格全绿。非引擎/RTL 缺口，未改期望、未记 GAP。
**遗留问题**：ISS-m20-473（`umon/cfx02_regs.S` 为 0.8.1 前 cg4/cg6/cg7 布局，未入 arch.yaml/门控）；ISS-m20-474（matrix 其余 cg4/cg5/hart cg8/cg15 行、applicability reserved 区间与 `check_cfx_coverage` 红，非本件门控）；`pmem/pmem.S` 字段与 8 处旧向量位（rc10→rc15）已迁；该 RTL 寄存器面探针（非索引）完整跑批 >2M cycles，未纳入代表集，建议随 ISS-m20-474 一并收口。ISS-m20-045 的 chipyard S/U 现场已由本件定位为探针旧 rc10/rc8 并修复六格；建议主会话据此更新其现场与 close_when。收尾登记（非阻断）：ISS-m20-473/474 已在 master 台账 `.tao/knowledge/issues-m20.yaml` 登记（号段 470–479），本件无需再改；`mode_entry.S` 的 rc14/rc15 迁移仅 spec 静态对照（`check_mode_entry.py` 无 L1/L2 自动覆盖），采信静态对照。无未修 finding。

### 第 2 轮 engineer 自审（阶段 B）

逐文件核对 ADR-0065 字段：`cg4 rc2 mask/rc3 ip`、`cg5 rc2 mask/rc3 ip`、monitor `cg15 rc2`、`cfx_hart cg15 rc2/rc3`、`cfx_hart cg8 rc4 cycle`。槽偏移按字段含义保持（0x10=ip、0x18=mask、0x40=esc ip、0x48=esc mask），避免下游断言错位。三平台实跑 + 独立注入验证：ptw-015 注入 rc3→rc2 必红、`cp`+md5 还原回绿。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| ptw-023 内层 mask 期望沿用 FRAME_MASK | ✅已修 | carrier/ptw_sig 内层期望改全 1（D1） | qemu/RTL ptw-023 PASS |
| umon-002/010 仍读 cg4 rc2 当 cause ip、cg5 rc2 当 ip | ✅已修 | m5_perm_mask/m5_trap_escape rc3 | qemu 2 例 PASS |
| umon-013 `_fault_handler` 读 cg5 rc2 当 ip | ✅已修 | umon_fence.py rc3 | qemu + RTL 均 PASS |
| escape_ciii 全程 `cg15 rc3` mask、`cg5 rc2` ip | ✅已修 | mask→rc2、ip→rc3、帧槽 | 274/274 + 单例 PASS |
| moderows/m20cfx 旧 monitor mask/escape ip | ✅已修 | rc2/rc3 + matrix 8 行 | RTL 81/27 槽 PASS |
| cfx15_xcut 进入即屏蔽后首槽仍期望 ALLOW_TIMER | ✅已修 | u_body 重开 TIMER | qemu/RTL hart-003 PASS |
| 注入点选 ptw-010 不可达（常量不参与 resume） | ✅已修 | run.sh 改注入 ptw-015 | 注入 rc=1、还原 rc=0 |
| `check_moderows` import 路径过期 | ✅已修 | `tools/testcases/integ/cfx3` | 脚本 81 槽 PASS |

判决：阶段 B 范围内 finding 全部已修；遗留仅上述两份登记项，不影响本件验收。

### 第 1 轮 reviewer 验收（阶段 B）

**重跑（reviewer 亲自执行，均在任务 worktree 仓库根、相对路径）**
- 运行期证据目录内的 `run.sh`（全量）→ **rc=0，`PASS=16 FAIL=0 total_wall=140s`**：静态 5 项 `expected=0 actual=0`、qemu ptw-023/umon-002、gem5 timing cache-001 + atomic time-001、RTL ptw-022(88s)/check_m20cfx(68s)/check_moderows(71s)、inst escape_ciii、注入 `injected … actual rc=1` → 还原 md5 `99dcda6d…` → `回绿 rc=0`。
- `run_arch --self-test` → rc=0（`self-test: PASS`，FAIL 行 0）；`check-tests-index` → rc=0（**514 条**）；`check-case-ledger` → rc=0（现场 5899 条）；`check-knowledge-refs`/`check-asm-prose`/`check-arch-self-test` → rc=0；`make check-inst-asm` → rc=0（**274/274**）。
- 代表集：qemu `arch-hart-001` rc=0(124 槽)、`arch-ptw-022` rc=0；gem5 timing/atomic cache-001、time-001 rc=0；RTL `ptw-022`、`cache-001 hmon`(82 s)、`hart-001`（白名单 DIV-17 槽1/7，预登记、文件未改）、`pmem-001` rc=0；跨平台逐槽 `time-001 hmon` 三平台 rc=0、`pmem-001` qemu+chipyard rc=0。
- S/U 腿（ISS-045）：qemu/gem5 `cache-001` smon/umon、`time-001` smon/umon、`umon-011` 均 rc=0；**chipyard `arch-cache-001 --mode smon`、`arch-time-001 --mode umon` 均 rc=1（`载体 rc=-2` 超时）**，见阻断项 R1。
- 独立注入（换槽位，非脚本用的 `CAUSE_IP_RC`）：回退 `ptw_carrier_tlb.py` `_frame_store` 的 cg4 槽偏移 → 运行期证据目录内的 `run.sh` 加 `ONLY=B` → **rc=1**（`[FAIL] qemu arch-ptw-023 … actual=1`、`PASS=1 FAIL=1`）；`cp` 还原 md5 `99dcda6d…` 相等 → 同脚本 **rc=0（PASS=2 FAIL=0）**；脚本 md5 前后 `9185027180…` 未变。
- 同一脚本在**主工作树**执行 → **rc=2** `refusing to run in the main worktree`（仓库根判据有效）。

**约束核验**
1. 迁移逐项对照 ADR-0065 D1–D6：`cg4 rc2 mask/rc3 ip`、`cg5 rc2 mask/rc3 ip`、monitor `cg15 rc2`（rc3 保留读 0）、`cfx_hart cg8 rc4 cycle`；frame 槽按语义固定（0x10=ip、0x18=mask、0x40=esc ip、0x48=esc mask）；`escape_escalation.S` rc2 整字 mask + rc3 ip、`pmem.S` cg15 rc2 与 `cg8 rc4`、`time_rtl.S` rc4、umon 两例/env 两例 rc3、`11-cfx` 4 文件、`moderows/m20cfx` 均与规范同源，非照引擎反推（`check_m20cfx` 槽10 全1→0 与 spec `§3.6 cg5 rc3 = escape ip 复位 0` 一致；matrix 4 条 `cg15 rc3→rc2` + 4 条 reserved `0-2,4-63→0-1,3-63` 与 D4 一致）。
2. `expected*.yaml`：只有 `tests/arch/ptw/expected.yaml` 被改，diff 2 行全为注释，槽数/签名数值未动；其余 expected 未改。
3. 范围：25 文件与完成区清单逐项相符（14+4+4+2+任务书）；spec/契约/引擎/RTL/生产代码零命中；`git diff --check` rc=0；`run_arch` 无 `--jobs` 已记录；验收前后 `git status --porcelain -uall` 均 25 行逐行相同，注入备份只落在运行期证据目录。
4. 481：`check_moderows: PASS (vast, 81 slots)`、`check_m20cfx: PASS (27 slots)`（我方重跑）。482：日志现场 `SYS_EXIT(0x18) … cycle=239351`（239,351 属实），WALL=103 s。483/484 成立：`cfx02_regs` 在 `tests/arch.yaml` 0 命中；matrix `hart cg8`（rc0 id/rc2 cycle/rc3 insn）、`hart cg15`（rc2 cause ip/rc3 mask）、`hmon cg4`（rc2 cause ip/rc3 mask）仍为旧布局。

**阻断项**
- **R1 — ISS-m20-045 未收口且未披露**（任务书追加「并入阶段 B，不得以既有红豁免」）：`python3 tests/arch/run_arch.py --case arch-cache-001 --mode smon --platforms chipyard --cache-model on --timeout 300 --chipyard-sim <运行期私有树 Vast 仿真器>` → rc=1，`FAIL chipyard arch-cache-001 rc=-2 载体 rc=-2`（隔离单跑、300 s/600 s 两次同果，输出 0 B）；`arch-time-001 --mode umon --platforms chipyard` → rc=1 同因；同环境 `--mode hmon` → rc=0（82 s）⇒ 非并发/环境。`modes.yaml` 中两 case 均 `modes: [hmon, smon, umon]`，S/U 属代表集。改法：完成区据实补写该红，并按任务书给出判定——判**引擎/RTL 进入链缺口**则在 `issues-m20.yaml` 的 ISS-m20-045 更新现场与 `close_when`（或新登 issue），判**探针过期**须附 spec 依据再改；**禁止**记 GAP、跳过或放宽期望凑绿。

**非阻断 finding**
- F1：ISS-m20-483/484 只出现在任务书，未落 `issues-m20.yaml`，且号段超出任务书分配的 `470–479` → architect 收尾登记。
- F2：完成区「跨平台 …各 3 平台 PASS」未标 mode（其证据为 mode=hmon）；「239,351 cycles / 101 s」实测 WALL=103 s。
- F3：运行期证据目录残留阶段 A 的 `check_cfx15.py.bak` → 收尾清理。

**判决：Needs Revision** —— R1 是任务书明列的验收项，我方重跑给出真实 FAIL；其余重跑项（门控、三平台代表集 qemu/gem5 + RTL、跨平台逐槽、独立注入红绿、范围与快照）全部通过。

### 第 3 轮 engineer 自审（R1 返工）

R1 定位结论：**探针过期，非引擎/RTL 缺口**。`cache_rtl.S`/`time_rtl.S`/`mode_entry.S` 仍把模式向量/switch 写在 0.8.1 前的 `cg3/cg2/cg0 rc10`（向量）与 `rc8`（switch）；RTL 对保留 rc 报 `CFXREG`，`trap` 落回 hmon 复位入口 `_start` ⇒ S/U 腿死循环（`+verbose` 停在 `perm_mon` 之后的模式行写；120 s 只见 287k cycles、0 B console）。迁到 spec 的 `rc15`（`hypv_excp_vector`）/`rc14`（`hypv_switch_run_mode`）后六格全绿；未改任何期望、未记 GAP。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 chipyard cache-001 smon / time-001 umon 超时 | ✅已修（探针过期） | `cache_rtl.S` rc10→15 ×2、rc8→14 ×2；`time_rtl.S` 同 ×2/×2；`mode_entry.S` rc10→15 ×9、rc8→14 ×10 | 六格 chipyard：cache 83/84/87 s、time 72/72/72 s 全 rc=0 |
| R1 可达 FAIL 反例 | ✅已验 | 注入旧 rc10/rc8（cp 备份） | cache smon rc=1(126 s)、time umon rc=2(120 s)；`cp`+md5 还原后六格 PASS |
| F2 完成区 mode/耗时标注 | ✅已修 | 跨平台标 `mode=hmon`；101 s→103 s | 复核记录 WALL=103 s |
| F3 证据目录 `.bak` 残留 | ✅已修 | 删 `check_cfx15.py.bak` 及本轮注入备份 | `find … -name '*.bak'` 0（`log/rev3/*.preinject` 为 reviewer 证据，保留） |
| R2 编号 | ✅已修 | 完成区 `ISS-m20-483/484` → `ISS-m20-473/474` | 号段 470–479 |

`run.sh` 新增 G 段（cache/time × hmon/smon/umon 六格 6 路并行），全量 **PASS=22 FAIL=0 total_wall=227s**。

### 第 2 轮 reviewer 验收（R1 返工，阶段 B）

**根因核验**
- `spec/DADAO-12 §3.1–§3.4` 正文：`rc14 = <mode>_switch_run_mode`、`rc15 = <mode>_excp_vector`，`cg0 rc4–rc13`/`cg3 rc4–rc11` 保留 ⇒ 访问 `CFXREG`；`git show HEAD:` 三文件（`cache_rtl.S`/`time_rtl.S`/`mode_entry.S`）均仍是 `cg3/cg0/cg2 rc10`（向量）+ `rc8`（switch）——**确为 0.8.1 前旧布局残留**；改后三文件 `rc10/rc8` 0 命中，`expected*.yaml`（除 ptw 注释）/`rtl-coverage.yaml`/`expected-divergences.yaml`/`check_*_rtl.py` 未改 ⇒ 未改期望、未记 GAP。

**重跑（reviewer 亲自执行，任务 worktree 仓库根、相对路径）**
- 运行期证据目录内 `run.sh` 全量 → **rc=0，`PASS=22 FAIL=0 total_wall=222s`**；G 段六格 `cache hmon/smon/umon 83/82/82 s`、`time 70/71/71 s` 全 `expected=0 actual=0`；F 段注入红 → 还原 md5 `99dcda6d…` → 绿。
- 六格独立抽测（不走脚本）：`arch-cache-001 --mode smon --platforms chipyard` → rc=0（82 s，21 槽）；`arch-time-001 --mode umon --platforms chipyard` → rc=0（71 s，7 槽）。
- qemu/gem5 对应六格（cache-001/time-001 × hmon/smon/umon × qemu+gem5）→ **6/6 rc=0**（每格 2 个 PASS 行）。
- 可达 FAIL：`cp` 备份后把 `cache_rtl.S` smon 段回注 `cg3 rc10`+`rc8` → `arch-cache-001 --mode smon --platforms chipyard --timeout 300` → **rc=1，`FAIL … 载体 rc=-2`（301 s 超时，复现 R1 现场）**；`cp` 还原 md5 `563f5a61…` 双侧相等 → 同一脚本 `ONLY=G` → **rc=0（PASS=6 FAIL=0，83 s）**。
- 门控：`run_arch --self-test` rc=0、`check-arch-self-test` rc=0、`check-inst-asm` **274/274** rc=0、`check-tests-index` **514 条** rc=0、`check-case-ledger` rc=0、`check-knowledge-refs` rc=0、`git diff --check` rc=0。

**披露核验**
- 完成区已据实写「chipyard cache-001/time-001 hmon/smon/umon 六格全 PASS（83/84/87 s、72/72/72 s）」与【R1】根因⑦（探针旧 `rc10/rc8`、非引擎、未改期望/未记 GAP）；跨平台已标 `mode=hmon`；`101 s→103 s`；证据目录 `*.bak` 已清（`find` 0）；`ISS-m20-483/484 → 473/474`（完成区无残留）。
- 沿用第 1 轮 F1（非阻断）：`ISS-m20-473/474` 仍只在任务书出现，`issues-m20.yaml` 无 `ISS-m20-47x` 条目（号段已回到 470–479、无撞号）→ architect 收尾登记。
- `mode_entry.S` 的 rc14/rc15 迁移只做 spec 静态对照（`check_mode_entry.py` 无 L1/L2 自动覆盖，本轮未实跑该探针）。

**不回归**：27 文件 = 25 + `cache_rtl.S` + `mode_entry.S`，与完成区「修改文件」逐项相符；spec/契约/引擎/RTL/生产代码零命中；`run.sh` md5 `45aeb847…` 本轮前后未变；验收前后 `git status --porcelain -uall` 均 27 行逐行相同，无 `*.preinject`/`*.bak` 入树。

**判决：Accepted** —— 六格在我方重跑下全绿、注入回旧 `rc10/rc8` 可达 FAIL、还原回绿，根因与 spec 一致，披露/门控/范围/快照全部通过。
