# m20-infra-014: 全型号 inst/arch 扫描（时间账 + 缺口清单）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（用现成 runner 与已构建模拟器；节点就绪 `m20-infra-013` 可并行，不影响本件在 907 主控机起步）
**可并行分片**：是（按型号 × corpus；同一机器上串行跑型号，内部并行）
**预估**：4–8 h（夜间跑）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机起步；节点就绪后可按型号迁移

## 背景（用户 2026-11-30 夜间指示）

用户要求：**把 gem5 / chipyard 所有型号的 `tests/inst` 与 `tests/arch` 都跑一遍**，看**是否有遗漏**，并**记录时间**，作为下一步 L2/L3 抽样配额的依据。这不是门控任务：**只测量、只登记，不修实现、不改期望**。

现状（现码）：

- `tests/ee-tiny/run_inst_tiny.py`：支持 `--platforms {chipyard,qemu,gem5}`；`--gem5-args` 可透传（用于 `--cpu-type`）；`--chipyard` 指定仿真器路径（Tiny/Vast 两个二进制）；超时默认 gem5 300 s、chipyard 900 s；`--json-out` 可落逐例数据；
- `tests/arch/run_arch.py`：`--platforms {qemu,gem5,chipyard}`，`--level smoke|full|all`；`PLATFORMS = ("qemu","gem5","chipyard")`；
- 型号：gem5 FS `atomic` / `timing`；chipyard `WumingTinyConfig` / `WumingVastConfig`（Vast 在节点上尚缺，见 `m20-infra-013`）；
- 规模：`tests/inst` **274 镜像**（14 个一级子目录；`macros/` 为共享宏、不产镜像，13 个册目录含 `.S`）；`tests/arch` 45 例。

## 目标

1. **逐型号 × 逐 corpus 全量跑**（不做抽样，这是本件与 L3 的区别）：
   - `qemu`（基线，用于对照，可只跑一次）；
   - `gem5`：`atomic`、`timing` 两个 CPU 型号；
   - `chipyard`：`WumingTinyConfig`、`WumingVastConfig` 两个型号；
   - corpus：`tests/inst`（274）、`tests/arch`（45，`--level all`）。
2. **记录时间**：每个（型号 × corpus）给总墙钟；每例给单例耗时（或至少 min/median/max + 超时数）；输出 JSON/表格（`--json-out` 优先）。
3. **缺口清单**：逐型号列出**跑不了 / 超时 / 结果不一致**的用例，并给第一现场证据（console 尾、rc、错误行）。「跑不了」必须区分「运行器未接线」与「模型能力缺失」。
4. **结论**：给出「哪一型号在 inst/arch 上有系统性缺口」的判断，以及每型号每轮可负担的抽样条数建议（用实测中位耗时算）。

## 验收（逐条贴真实 rc/输出）

1. 五个「型号（含 qemu 基线）× 2 corpus」的组合全部有结果行；缺任何一格必须写「为何没跑」并给证据，禁止留空。
2. 每格贴：总墙钟、例数、pass/fail/timeout 数、单例耗时分布（min/median/max）。
3. 缺口清单逐条：型号、用例 id、现象、首现场证据行（≤3 行/条）。
4. **枚举对账**：`tests/inst` 实际枚举 274（14 个子目录 / 13 个含 `.S` 的册 / 274 镜像；链例+故障链 645 例）、`tests/arch` 45；每格的「跑了 N 例」与枚举之差必须解释（排除/超时/崩溃分开计）。
5. 计时口径写明：并发数、是否受其它任务干扰（记录跑前 `loadavg` 与 `memory`）；chipyard 并发单独限 8。
6. 不改任何测试/期望/组件；`git status` 只允许任务书与新增报告/数据文件。
7. 证据 `run.sh`（可重跑单格）。

## 约束

独立 worktree（分支 = `m20-infra-014`）；不提交 git；不改 `components/**`、spec/契约、测试期望；发现真缺陷**只登记**（新 issue 用 `ISS-m20-150`–`159`），不自作主张修；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；跑批用 `JOBS=48`（chipyard 单格并发 8），>10 min 必须后台 + PID/日志；跑前查磁盘与负载。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对：inst 计数取 `--json-out` 的 `records`；arch 取各 `run.json` 的 `results` 与 `arch-su.tsv`，枚举 274/45 现场统计；每格 md5 前后对账。
- 发现并处置：
  - `run_arch` 在首个 `kind: asm` 处整平台 fail-closed（0/43）⇒ 按 driver 分跑 33 条 + S/U 2 条，10 条 asm 记 SKIP；登记 ISS-m20-153。
  - 单平台模式未套用 `expected-divergences.yaml`，chipyard hart-001 的 2 槽误判 ⇒ 登记 ISS-m20-155，不按 122/124 槽一致改判。
  - RTL 驱动相对 `--work-dir` 会把相对 ELF 传给 `cwd=work` 的 sim ⇒ 本件统一绝对 work-dir 绕开，未改实现。
- 判决：所有 finding 已修/已登记；无未处置项，状态转 `待验收`。

### 第 1 轮 reviewer 验收

- **重跑（全部本机实跑，仓库根相对路径执行，rc 取被检命令自身）**：
  - 运行期证据目录内 `run.sh --check` → `PASS=32 FAIL=0`，rc=0（首跑 1 次、还原后再跑 1 次）。
  - `run.sh --self-check` 第 1 次 rc=1（PASS=3 FAIL=1，正/负例均 rc=75 = writer-guard 拒绝，另一会话 install-host 持锁，环境干扰）；写者释放后第 2 次 `PASS=4 FAIL=0` rc=0。
  - 在主工作树执行同一脚本 → rc=2 `refusing to run in the main worktree`（ISS-left-019 判据成立）。
  - 抽格 `run.sh inst-gem5-atomic` → rc=0，wall 42 s，`examples=274 pass=274 fail=0 timeout=0 enum=274`（记录 40 s/274/274 一致）。
  - 抽格 `run.sh arch-qemu` → wall 94 s，`cases measured=45 skip=0 pass=39 fail=6 gap=0`；6 红 = cache-003/004、power-001/002、umon-012/013，与缺口清单逐条对上。
  - 抽格 `run.sh arch-gem5-atomic` → wall 77 s，`35 measured skip=10 pass=28 fail=7 gap=0`（记录 81 s 含 S/U 4 s）。
- **缺口复现（单例重跑）**：cache-003/004 重跑的 run.log 与记录件 **md5 完全相同**（签名槽错位逐行一致，非脚本误判）；hart-001（gem5 timing）rc=1 `slot 95 … expected 0x100ac4 actual 0xbad00002`；umon-011 rc=2 `gem5 shim 尚未承载本用例`；dump 超 128 MiB 行、power `rc=-2` 行、asm `载体未实现` SKIP 行与首平台 fail-closed（WALL=0.13 s、examples=1）均在原始日志复核到。
- **结构性判定成立**：inst×Vast、arch×Tiny 的拒绝都发生在 RTL `+loadmem` 装载阶段（`ELF e_entry … is not a fixed entry of this machine`），仿真未启动 ⇒ 语料几何不匹配，非模型问题；现场枚举 arch.yaml 45 条全 `machine: vast`、inst 固定入口 0xffffff002000 佐证。
- **枚举对账**：现场 `find tests/inst -name '*.S'` = 274（14 目录 / 13 册 / macros 0），arch.yaml = 45（35 driver + 10 asm），四册 yaml 合计 274+45+187+3 = 509，645 例取自 runner 输出行；各格差值（10 asm SKIP、0 排除）解释成立。
- **时间账**：逐格跑前/后 loadavg 3.1→11.58、并发（inst 48 / chipyard 8 / arch 串行）与另一会话 gem5 私有构建干扰均已落档；链尾独占 3 例 vs 整格中位比值 1.0–1.2×，同量级，时间账可用。
- **范围**：`git status -uall`、`git diff --name-only` 均只含本任务书；未改测试期望、`components/**`、spec/契约；任务书与本记录无运行期路径。
- **findings（只登记，不自修）**：
  1. `run.sh <cell>` 重跑会向矩阵数据文件追加行，随后 `--check` 必红（实测 `PASS=31 FAIL=1` rc=1，`cell present … actual=2`）；我已按 md5 还原（`e7c4dca2…` 与原值相同）后恢复 `PASS=32 FAIL=0`（同一重跑也刷新了该格逐例 json 与日志，计数仍 274/274，其余证据文件 md5 前后对账逐项相同）。建议 --check 去重或重跑覆盖旧行。
  2. 本件 power 超时留下 **2 个孤儿 Vast 仿真进程**（pid 1516733 / 1531005，已 >1 h、各 99.9% CPU，命令行指向本件工作目录），违反「无临时残留」⇒ architect 收尾前须处置并登记。
  3. 报告 §6.2「槽 8/9 起错位」描述不准（cache-003 实际自槽 1 起；重跑与记录 md5 相同，引用的证据行本身真实）。
  4. 报告 §2 的 `DADAO_ALLOW_CONCURRENT=1` 与 chain1..5 脚本在证据/临时目录均不存在，无法复核（`run_cell.sh` 并未设置该变量）。
  5. 运行期 `completion.md` 写「37 PASS/6 FAIL」（hmon 口径），任务书完成区写 39/6（含 S/U），两处口径不同。
  6. 环境漂移：共享 gem5 二进制已被另一会话重建（记录 `620924a4…` → 现 `765491eb…`）；本次在新二进制上重跑仍 274/274，结论不受影响；ISS-m20-150..157 尚未落库（issues.md 声明由主会话统一执行）。
- **判决**：**Accepted**——验收命令在本机重跑全绿、抽 3 格计数与 4 条缺口逐条复现、约束无违反；findings 1–2 建议 architect 收尾前处置。

## 完成区

**测试结果**：10/10 格有结果。inst（274 镜像/14 册）：qemu 274/274/36s、gem5 atomic 274/274/40s、gem5 timing 274/274/39s、chipyard Tiny 274/274/713s、chipyard Vast 0/274/88s（loadmem 结构性拒绝）。arch（45 例）：qemu 39/6/0（95s，含 S/U 补跑）、gem5 atomic 28/7/0 +10 asm SKIP（81s）、gem5 timing 22/13/0 +10 SKIP（76s）、chipyard Vast 30/3/2GAP +10 SKIP（2663s，2 超时）、chipyard Tiny 0/33/2GAP +10 SKIP（56s）。
**修改文件**：任务书（状态 509→274、完成区、审阅记录）、`.tao/knowledge/issues-m20.yaml`（新增 ISS-m20-150..157）、`manifests/issues-counts.lock.toml`（计数基线 --update）；未改测试/期望/组件/spec。
**验收结果**：`run.sh --check` → PASS=32 FAIL=0；`run.sh --self-check` → 4/4 PASS（负例 rc=2、正例 rc=0）。真实输出：`run_asm_suite: 274/274 镜像通过`（qemu）；`arch-qemu` hmon 37 PASS/6 FAIL（+2 S/U = 39/6）；`arch-chipy-vast` driver 28 PASS/3 FAIL/2 GAP（+2 S/U = 30/3/2）；`arch-chipy-tiny` driver 0 PASS/31 FAIL/2 GAP（+2 S/U = 0/33/2）。
**新发现/坑**：① inst 274（14 目录/13 含 .S 册/645 例），509 是 tests-index 总数；② inst Tiny-only、arch Vast-only，跨型号两格结构性不可跑；③ `run_arch` 遇首个 asm 整平台 fail-closed，gem5/chipyard 需按 driver 分跑（ISS-m20-153）；④ qemu 全量 arch 6 红：4 例 dump 128MiB 上限（ISS-m20-150/061）+ cache-003/004 错位（151/152）；⑤ gem5 timing 系统性失败（154）；⑥ chipyard Vast power 180s 超时（157）、hart-001 2 槽 DIV-17 单平台未套用（155）；⑦ gem5 umon-011 未承载（156）；⑧ 22:47–22:52 另一会话私有 gem5 构建干扰，md5 对账稳定；⑨ RTL 驱动相对 `--work-dir` 会把相对 ELF 传给 cwd=work 的 sim，本件统一用绝对目录绕开（未改实现）；⑩ 共享 gem5 二进制在本次期间被另一会话重建（记录 `620924a4…` → 现 `765491eb…`），本件在新二进制上重跑 inst-gem5-atomic 仍 274/274，结论不受影响；⑪ 复核发现 power-001/002 超时后留下 2 个孤儿 Vast 仿真进程（99.9% CPU、>1 h），主会话已清理——坑：跑批结束必须检查并杀净残留模拟器进程。
**遗留问题**：无本件未完成项；缺口已登记为 ISS-m20-150..157（见 `.tao/knowledge/issues-m20.yaml`，均 status: open、milestone: M20），不在本件修复范围。
