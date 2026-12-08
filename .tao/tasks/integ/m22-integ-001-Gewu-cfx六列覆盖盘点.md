# m22-integ-001: Gewu cfx 六列覆盖盘点（只读）

**模块**：integ
**项目里程碑**：M22
**依赖**：无（当前 master；M22 重定见 `milestones-m22.md`）
**可并行分片**：是（按 cfx 分组，但产物单文件，建议单写者）
**预估**：4–8 h
**档位**：中改（只读盘点，复核 ≤40 min）
**状态**：已验证
**派发条件**：无

## 背景

M22 于 2026-12-09 重定为「Gewu cfx 完善 → RTL 验证 → FPGA 验证 → DDR（独立）→ Linux 启动」。在拆逐 cfx 任务之前，必须先有一份**当前 master 的覆盖盘点**：每个 cfx 在六个面上到底有没有实现、有没有验证载体、证据在哪里。

已知漂移（现场复核，不由本任务修）：
- `tests/arch/time/` 仍把 `cfx_time` 记为 cfxha **34**，而 `spec/DADAO-12` 与 `WumingCfxHa` 是 **62**；
- `tests/arch` 的 RTL 承载目前只覆盖 cfx4/5/15/32/34/63，**cfx61 uart 无 RTL 用例**；
- 板级只有 Tiny 的 hmon/power/semihosting/inst runner，**Vast 无 FPGA 配置与 cfx 探针 runner**。

## 目标

产出 `tests/arch/cfx-coverage.md`（+ 机器可读 `cfx-coverage.tsv`），对 **Vast 的 cfx 0/2/3/4/5/15/32/61/62/63 与 Tiny 的 cfx3/63** 逐行记六列状态：

1. **spec**：`spec/DADAO-12` 对应节、`contract-see` 行、`tests/data/cfx/cfx-register-matrix.tsv` 的行数（现场统计）。
2. **RTL**：`WumingCfxHa`/`WumingGewuParams`/`GewuFile` 是否实现；`tests/arch/<cfx>/check_*_rtl.py` 是否存在。
3. **QEMU**：`components/qemu/patches/target/dadao/**` 的实现与探针。
4. **gem5**：`components/gem5/patches/src/arch/dadao/node_cfx.*` 的实现与探针。
5. **tests/arch**：用例 id（`tests/arch.yaml`）、`kind`（asm/driver）、覆盖矩阵文件（如 `rtl-coverage.yaml` 的 gap 条目）。
6. **板级**：M19 runner 是否已有该 cfx 探针；Vast 是否可达（无 TSI/无外壳时记 `missing` 与原因）。

状态只允许 `implemented` / `missing` / `n-a`（不适用）三种；每条状态后给**文件:行号**证据（现场 grep/sed 取值）。

## 验收（逐条贴真实 rc/输出）

1. 生成 `tests/arch/cfx-coverage.md` 与 `.tsv`；行数 = cfx 数 × 列数（现场派生，不写死）；每状态都有证据位置。
2. 证据抽样复核：随机抽 ≥10 条（或脚本全量）用 `grep -n`/`sed -n` 现场验证「文件:行号」确实存在且内容匹配；贴命中行。
3. **可达 FAIL ≥1 路**：注入一条错误证据（指向不存在的行号或错误符号）⇒ 校验脚本/复核清单报红；`cp`+md5 还原后回绿。
4. 列出「已知漂移」与「缺口清单」：按 cfx 分组，每条给建议归属（阶段 1 完善 / 阶段 2 RTL 载体 / 阶段 3 板级 / 另立修编号）。
5. 只读：不改 RTL/QEMU/gem5/spec/测试用例/契约；不改 `cfx-register-matrix.tsv` 的生成脚本。
6. `check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0；不提交 git；完成区 ≤30 行，不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；**不提交 git**。
- 产物入库（`tests/arch/`），**不得只放运行期目录**。
- 证据行号必须现场核对，禁止凭记忆或复制旧盘点（`vast-arch-inventory.md` 是 m16 快照，可参考但必须重新核对）。
- 不改任何实现；发现的问题写进任务书「新发现/坑」或缺口清单，不在本任务修。

## 待裁定

- 盘点落点若与既有 `tests/arch/vast-arch-inventory.md` 冲突（是否合并），按「新建、旧文件保留为历史快照」处理，不改写旧文件；若用户另有指定，以用户为准。

## 完成区

**测试结果**：主检 `run.sh` rc=0（72 行=12×6；240 条证据引用全命中；57 implemented / 13 missing / 2 n-a）；注入 `run.sh --inject` rc=0（错误行号→校验 rc=1→`cp`+md5 还原→rc=0，before=restored）；`make check-dirs/check-no-residue/check-knowledge-refs/check-tasks/check-tests-index` 均 rc=0。
**修改文件**：`tests/arch/cfx-coverage.md`（新增）、`tests/arch/cfx-coverage.tsv`（新增）；任务书状态/完成区/自审。
**验收结果**：矩阵现场统计 0/2/3=64、4=72、5=67、15=85、32=77、61=71、62=65、63=63（合计 756=759−3）；抽样命中 `DADAO-12:457 cfx_umon`、`DADAO-12:810 cfx_uart`、`cfx-register-matrix:604 cfx_power_`。已知漂移复核：cfx_time 34 仅存于文档/自检（功能路径 `run_arch.py:46`=62、`time_oracle.py:76` 现场派生 62）；cfx61 实现有、`tests/arch` 载体无；Vast 无 `WumingVastFPGAConfig`/板级 runner。
**新发现/坑**：① QEMU `cfx_impl_mask` 不含 cfx5，但由 `cache_cfx` 单独放行（有意设计，勿据此判缺失）；② `tests/arch` 无 `arch-smon-*`/`arch-hmon-*`/`arch-uart-*`，cfx2/3 只有间接覆盖；③ `check_time_rtl.py` 自检用合成 `ha=34`，不会抓 34→62 漂移；④ cfx2 的 `check_cfx02_regs.py`、cfx5/32 的专项探针未登记 `arch.yaml`。
**遗留问题**：无本任务未完成项；缺口 G1–G9 已按阶段 1/2/3/4/另立登记在盘点文档，不在本任务修。

## 审阅记录

### 第 1 轮 engineer 自审

**范围**：`cfx-coverage.tsv`/`cfx-coverage.md` 全量逐行、`run.sh`/`validate.py`、240 条锚点。
**判决**：可交付（无未修 finding）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初稿 15 条锚点错（`val *:` 尾冒号、gem5 `monitorCfx:222`、`check_tiny_hmon:1`） | ✅已修 | 词元去尾冒号、行号 222→225、1→2，重生成 | run.sh rc=0，240 refs |
| F2 初稿未核对 md 与 tsv 行数一致 | ✅已修 | `validate.py` 增 `md-rows` 检查 | `PASS md-rows: 72 == tsv 72` |
| F3 初稿未约束 missing/n-a 的证据形态 | ✅已修 | missing 须 ≥1 条 `absent:`；n-a 须有 note | 主检 rc=0 |
| F4 注入只判 rc≠0，可能把 rc=2 当红 | ✅已修 | 要求注入后 rc=1，并复核最终 md5 | inject rc=0（red=1/restored=0） |
| F5 初稿把 `time_oracle` 派生行写成 72 | ✅已修 | 改为 76 并复跑 | 240 refs 全命中 |

### 第 1 轮 reviewer 验收

**重跑（均在仓库根执行，真实 rc/输出）**
- 仓库根执行运行期证据目录内的 `run.sh` → **rc=0**：`PASS row-count: 72 == 12 x 6`、`REF checks: 240 refs all hit`、`RESULT: PASS rows=72 refs=240`。
- 同上 `run.sh --inject` → **rc=0**：`inject red rc=1 (expect 1)`、`restore md5: before=eea82bdc136afe5bf94ae51dcc7e92fe restored=eea82bdc136afe5bf94ae51dcc7e92fe`、`restored green rc=0`、`RESULT: PASS`。
- **主工作树执行 → rc=2**：`run.sh: refusing to run in the main worktree`（仓库根判据生效）。
- **reviewer 独立注入**（改一条 RTL 证据行号 140→46100）：`INJ_RC=1`、`FAIL …WumingParams.scala.patch:46100: line out of range (1..674)`、`RESULT: FAIL (1 problems)`；`cp` 还原后 md5 仍 `eea82bdc…` 相等、`BACK_RC=0`、`RESULT: PASS rows=72 refs=240`。
- `make check-dirs` / `check-no-residue` / `check-knowledge-refs` / `check-tasks` / `check-tests-index` → 均 **rc=0**。

**矩阵独立核（awk 现场，不读 validate.py）**：`data_rows=72`、`entries=12`（vast 10 + tiny 2）、六列各 12、`implemented=57 / missing=13 / n-a=2`；矩阵 `0/2/3=64、4=72、5=67、15=85、32=77、61=71、62=65、63=63`（+ cfx1=64）合计 756 = 759−3。
**抽样 16 条 `sed -n` + `grep -F` 全 HIT**：qemu `cpu.h:143`、`cpu.c:123 cache_cfx`、WumingParams `:145/:371`、gem5 `node_cfx.cc:49`、`node_cfx.hh:52`、`arch.yaml:449/:360`、`check_hart_rtl.py:2`、`DADAO-12:788`、`contract-see:58`、`matrix:544`、`fpga/README.md:3`、`board_inst_run.py:2`、`gen_probe.py:46`、`GewuFile:1539`（命中行已贴于 reviewer 会话）。
**三条漂移复核成立**：功能路径 62（`run_arch.py` DIR_CFX、`time_oracle.py:76` 现场派生=62、`check_time.py:35`、`cfx-aliases.txt:20`）vs 文档/自检 34（12 处）；cfx61 RTL 有（`:159/:371`）而 `tests/arch` 无 uart 载体（find/grep=0）；全仓无 `WumingVastFPGAConfig`（grep=0），`DadaoConfigs.scala.patch:261` 只有 Tiny。
**纪律**：worktree `git status -uall` 仅 3 个未跟踪文件（任务书 + 产物 2）；`git rev-list master..HEAD` = 0；产物 md 72 行与 tsv 72 行状态逐格一致（独立比对 mismatch=NONE）。

**非阻断 finding**
- **F1**：`tests/arch/cfx-coverage.md`「漂移 1」与完成区 引 `run_arch.py:46` 应为 **`:47`**（46 行是 umon/smon/… 行；`grep -n '"time": 62'` = 47）。结论 62 正确，属行号笔误 ⇒ architect 收尾改。
- **F2**：主工作树任务书副本被更新为完成区版本（md5 与 worktree 副本相同，mtime 07:28:12，晚 21 s），为该树唯一脏文件；对照 `m23-spec-001`（worktree 已待验收、主树仍待开始）属非常规同步，归因请 architect 确认；无任何产物/实现文件写入主工作树。

**判决：Accepted** —— 验收 1–6 在 reviewer 自己的重跑下全部通过，无阻断项；F1/F2 由 architect 收尾处置。

### 收尾处置（主会话 / architect，2026-12-09 07:41）

- **F1 已修**：`tests/arch/cfx-coverage.md` 两处行号笔误已改（`run_arch.py:46`→`:47`、`tests/unit.yaml:1360`→`:1359`），现场 `grep -n` 复核；**未改写完成区**。
- **F2 归因**：主工作树任务书副本是**主会话在派审前从 worktree `cp` 同步**（本会话有 `cp` + md5 命令记录），非 engineer 越界；无产物/实现文件写入主树。
