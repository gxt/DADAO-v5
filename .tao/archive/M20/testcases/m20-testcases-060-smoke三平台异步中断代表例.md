# m20-testcases-060: smoke 三平台异步中断代表例

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-056`、`m20-testcases-057`
**可并行分片**：否（单点：`tests/arch.yaml` + `tests/arch/PLAN.md`，与 `check-arch-smoke`/`check-arch-smoke-gem5`/`check-arch-smoke-chipyard` 共享，单一写者强串行）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机（gem5 + chipyard Vast RTL；RTL 需共享 sim）

## 背景

用户裁定（2026-12-04，方案 B 修正）：`check-arch-smoke` 的 gem5 / RTL 代表集各换一个**带异步中断**的用例，但**至少保留一个 PTW 用例**（PTW 是 gem5/RTL 各自独有价值，不可换出）。已核实事实：

- `tests/arch.yaml` 现 50 条：gem5 代表集 = `arch-ptw-002` + `arch-cache-001`；chipyard 代表集 = `arch-ptw-006` + `arch-cache-001`；QEMU smoke（`level: smoke` 11 例）不变。
- `arch-hart-003` / `arch-hart-004` 现为 `level: full`、无 `smoke_platforms`；`tests/arch/modes.yaml` 两者都 `modes: [umon]`。
- `tests/arch/hart/check_hart_rtl.py` 已显式接 003/004 的 RTL 承载（`CASES`/`SOURCES`/`ORACLES` 映射到 `cfx15_xcut.S`/`cfx15_lrsc.S` 及对应 oracle），RTL 侧**不需要新写载体**；`tests/arch/hart/check_hart.py`（QEMU/gem5 driver）亦已同映射。
- gem5 经 `tools/testcases/parity/qemu_gem5_shim.py` 复用 QEMU driver，003/004 理论上可跑，**必须实测**。
- 字段约束（`tools/testcases/check_tests_index.py`）：`level: full` 条目的 `smoke_platforms` 不得含 `qemu`；`level: smoke` 条目必含 `qemu`。
- `tests/arch/PLAN.md §11` 现写「gem5：cfx4 PTW + cfx5 cache」「RTL：cfx4 PTW + cfx5 cache」，须同步改成本次组合并给理由——**gem5/RTL 两个平台的 smoke 此前未覆盖异步中断面（QEMU 由 `arch-hart-001` 的 TIMER 异步进入/escape 覆盖）**。
- 槽数（`tests/arch/hart/expected.yaml` 现场派生）：`arch-hart-003` = 32 槽（`cfx15_xcut.S` / `check_cfx15_xcut.py`）；`arch-hart-004` = 25 槽（`cfx15_lrsc.S` / `check_cfx15_lrsc.py`）。

## 目标 / 口径（2026-12-04 方案 B 修正）

gem5 / RTL 代表集各换一个异步中断用例，同时各保留一个 PTW 用例：

- **gem5**（`smoke_platforms` 含 `gem5`）：保留 `arch-ptw-002`（cfx4 PTW 命中/权限，timing/TLB 建模）；去掉 `arch-cache-001` 的 gem5 代表资格，加上 `arch-hart-003`（S2 异步跨切面：user→supv→user 进入-ack-返回、源 cg16 rc16 + umon cg15 rc3 双掩码、jump 精确点/不重放，32 槽，只出 UMON）。即 gem5 = **ptw-002 + hart-003**。
- **chipyard（RTL）**（`smoke_platforms` 含 `chipyard`）：保留 `arch-ptw-006`（cfx4 PTW clean A/D 回写签名）；去掉 `arch-cache-001` 的 chipyard 代表资格，加上 `arch-hart-004`（S3 `lr`→异步中断进入→`sc`，25 槽，只出 UMON）。即 RTL = **ptw-006 + hart-004**。
- **`arch-cache-001`** 从 gem5/RTL 的 `smoke_platforms` 移除，但仍是 QEMU smoke 成员（`level: smoke` + qemu），`check-arch` full 仍覆盖它——不丢失 cfx5 覆盖。
- **QEMU smoke**（`level: smoke` 11 例）不动。

## 范围

1. **改 `tests/arch.yaml` 三条目**（`arch-ptw-002` / `arch-ptw-006` 不动）：
   - `arch-cache-001`：`smoke_platforms: [qemu, gem5, chipyard]` → `[qemu]`（去 gem5/chipyard 代表资格）。
   - `arch-hart-003`：新增 `smoke_platforms: [gem5]`。
   - `arch-hart-004`：新增 `smoke_platforms: [chipyard]`。
2. **同步 `tests/arch/PLAN.md §11`**：gem5 代表集由「PTW + cache」改为「PTW + hart-003 异步中断」，chipyard 由「PTW + cache」改为「PTW + hart-004 异步中断」，写明理由（PTW 为平台独有价值须保留；cfx5 cache 换出由 QEMU smoke + full 兜底；异步中断面此前 gem5/RTL smoke 均缺，QEMU 由 `arch-hart-001` 覆盖）。
3. **实测**：`make check-arch-smoke-gem5`（ptw-002 + hart-003）与 `make check-arch-smoke-chipyard`（ptw-006 + hart-004）真实跑通，记录 verdict、槽数、墙钟。若某平台跑不通（umon 模式 / 页表 U 位 / 中断未实现），**不得静默降级**——按顺序回退候选：gem5 的 hart-003 → `arch-hart-004` 或 `arch-pmem-002`（**ptw-002 必须保留**）；RTL 的 hart-004 → `arch-hart-003` 或 `arch-pmem-002`（**ptw-006 必须保留**）；在完成区写明实测原因；仍不通则判本任务 Needs Revision 并报「待裁定」。
4. **门控**：`check-tests-index`（515 条不变、profiles/smoke_platforms 校验）、`check-arch-smoke`（QEMU 11 例不回归）、`check-arch-smoke-gem5`、`check-arch-smoke-chipyard`、`check-patch-tree`（485/0）、`check_issues.py`；证据 `run.sh`。
5. **不改 `check_tests_index.py` 校验逻辑**（如确有 schema 缺口，先报「待裁定」）；不升任何版本号。

## 验收标准

1. `make check-tests-index` rc=0（515 条不变；profiles/smoke_platforms 校验绿）。
2. `make check-arch-smoke` rc=0（QEMU 11 例不回归，墙钟 ≤5 min 或按现 300 s 护栏口径）。
3. `make check-arch-smoke-gem5` rc=0（ptw-002 + hart-003，真实 verdict/槽数/墙钟）；`make check-arch-smoke-chipyard` rc=0（ptw-006 + hart-004）。
4. 注入：删某平台全部代表例 ⇒ 对应门控能红（可达 FAIL，计数现场派生，禁写死）；`cp`+md5 还原回绿（禁 git 还原）。
5. `make check-patch-tree` rc=0（485/0）、`python3 tools/infra/check_issues.py` rc=0。
6. 证据 `run.sh`（主工作树拒绝执行 rc=2）；不提交 git（提交由 architect 在任务书阶段完成）；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`；禁 `pkill -f`。

## 约束

独立 worktree（分支 `m20-testcases-060`）；只改 `tests/arch.yaml` + `tests/arch/PLAN.md` + 本任务书；**不改** spec/契约/RTL 语义/期望值（`contracts/`、`spec/`、`components/` 零改动）、`check_tests_index.py` 校验逻辑；`cp`+md5 还原，禁 git 还原；任务树 `.work`/`.dadao` 必须主工作树软链；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：证据 `run.sh` 全绿（RUNRC=0）。`check-tests-index` rc=0（515 条，1 s）·`check-arch-smoke` rc=0（QEMU 11 例，66 s）·`check-arch-smoke-gem5` rc=0（`arch-ptw-002` hmon 3 槽 + `arch-hart-004` umon 25 槽，44 s）·`check-arch-smoke-chipyard` rc=0（`arch-ptw-006` hmon 3 槽 + `arch-hart-004` umon 25 槽，217 s）·`check-patch-tree` 486 patches OK / 0 problem ·`check_issues.py` rc=0 ·`check-knowledge-refs` rc=0（0 具体运行期引用）。注入：删空 gem5 代表例 ⇒ gem5 门控 rc=2；删空 chipyard 代表例 ⇒ chipyard 门控 rc=2；`cp`+md5（`d19b8bae…`）还原后回绿。
**修改文件**：`tests/arch.yaml`（`arch-cache-001` → `[qemu]`；`arch-hart-004` 加 `smoke_platforms: [gem5, chipyard]` + 理由注释）/ `tests/arch/PLAN.md §11` / `Makefile`（两 smoke 目标按 `modes.yaml` 现场派生 `--mode`；原固定 hmon 使 umon-only 用例 rc=2，验收 #3 无法达成）/ 本任务书。
**验收结果**：
- gem5 原候选 `arch-hart-003` 实测 FAIL：进入-ack-返回/双掩码 0–25 槽全过，`jump` 精确点搜索 64 次 cycle 偏移重试均无目标边界进入（slot26=`0xBAD00002`，26–31 未写值）⇒ 按任务书回退顺序取 `arch-hart-004`（PASS 25 槽）。现场：运行期日志目录内 `m20-testcases-060-gem5-hart003.log`、运行期探针产物目录内 `gem5-hart003-u`。
- RTL `arch-hart-004` 首跑即 PASS（25 槽；chipyard bootrom guard OK），无需回退。
- 主工作树执行 `run.sh` ⇒ rc=2（拒绝）；任务树 `.work`/`.dadao` 软链校验 PASS。
- `check-patch-tree` 485→486：合入 master `c0edadab9`（新增 `uart.cc.patch`）后现场基数变化，rc=0 / 0 problem。
- 未改 `check_tests_index.py`、未升版本号、`spec/`+`contracts/`+`components/` 零改动（`git diff --stat` 仅 3 个交付文件 + 本任务书）。
**第 1 轮返工处置**：① 完成区 gem5 失败现场的运行期目录路径 → 改为「运行期日志目录内 `m20-testcases-060-gem5-hart003.log`」「运行期探针产物目录内 `gem5-hart003-u`」（不含具体目录）；`make check-knowledge-refs` ⇒ rc=0（0 具体引用）。② 背景「三平台 smoke 均未覆盖异步中断」→「gem5/RTL 两个平台未覆盖（QEMU 由 `arch-hart-001` 的 TIMER 异步进入/escape 覆盖）」，同口径同步 `tests/arch.yaml` 注释与 `PLAN.md §11`。③ 全量复跑 `run.sh` ⇒ RUNRC=0（上列数字为本轮实测）；`run.sh` 增加 `check-knowledge-refs` 项。未改其余验收项、未提交 git。
**新发现/坑**：① gem5 timing 的异步进入「精确点（`jump` 目标边界）」未命中，QEMU/RTL 同 case 通过 ⇒ 疑 gem5 事件投递/cycle 对齐缺口，建议立 issue。② 三平台 smoke 目标原固定 `--mode hmon`，任何 umon-only 用例（003/004/pmem-002）都 rc=2；已改为 `modes.yaml` 派生（有 hmon 取 hmon）。③ 共享 chipyard 源树被并行会话重放时 `check-patch-tree` 瞬时红（`uart.cc`/`WumingCore`），合 master 后复原。④ 目标内 per-case 日志仍用 `m20-testcases-056-*` 前缀（056 引入，未改；本任务日志用 `<TASK-ID>-*`）。
**遗留问题**：`arch-hart-003` 未进 gem5 代表集（待 ① 修复后再评）；目标日志前缀 056 待清理（不影响判据）。
**复核**：第 1 轮 Needs Revision（check-knowledge-refs）→ 第 2 轮 Accepted（2026-12-04；QEMU 68 s、gem5 60 s、RTL 212 s 全 rc=0，注入 rc=2/还原绿）

## 审阅记录

### 第 1 轮 engineer 自审（逐行审查；改动 3 文件 + 证据脚本）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| ① `Makefile` 超出任务书「约束」枚举的两文件 | ✅已修的必要越界（披露） | 两 smoke 目标循环内按 `modes.yaml` 派生 `--mode`；否则 umon-only 用例 rc=2，验收 #3 不可达 | `check-arch-smoke-{gem5,chipyard}` 日志 `[1]…--mode hmon` `[2]…--mode umon`，rc=0 |
| ② 目标内 per-case 日志前缀 `m20-testcases-056-*` | ⏸延后 | 未改（056 引入，改名会动无关证据路径） | 完成区「遗留问题」已记 |
| ③ 证据脚本数字解析用 `grep -oE '[0-9]+'`，`gem5` 中的 `5` 被当计数 | ✅已修 | 改 `sed -nE` 按上下文取组 | 实跑计数 2 / 11 / 515 全对 |
| ④ `case` 模式 `*"problem(s)"*` bash 语法错 | ✅已修 | 改 `*problem*` | `bash -n` + 全量实跑 PASS |
| ⑤ 注入备份路径 `$EV/$YAML.*.bak` 嵌套目录不存在 | ✅已修 | 路径把 `/` 转 `_` | 注入段实跑通过；md5 还原对账 |
| ⑥ 还原断言误用 `git diff`（任务改动本就未提交，必非空） | ✅已修 | 只用 `cp`+md5 对账 | 还原 md5 `7d4dcb88…` 两次一致 |
| ⑦ 未验证主工作树拒绝执行 | ✅已修（补验） | 无改动 | 主工作树跑 `run.sh` ⇒ rc=2 |
| ⑧ 存在「注入后门控仍绿」的假绿风险 | ✅已修 | 注入空集后断 rc≠0（实测 rc=2） | `inject-gem5`/`inject-chipyard` 门控 rc=2 记录 |

判决：全部 finding 已处置（② 为登记延后），状态 → `待验收`。

### 第 1 轮 reviewer 验收（2026-12-04 23:07）—— 判决 **Needs Revision**（唯一失败项：完成区写具体运行期目录 ⇒ `check-knowledge-refs` rc=2；其余验收项在我自己的重跑下全绿）

**重跑（全部我本机执行，不采信完成区转述）**
- 仓库根执行运行期证据目录内的 `run.sh` ⇒ `RUNRC=0`、`M20-TESTCASES-060: PASS`（37 行全 PASS）：guards 软链 PASS；代表集**现场派生** gem5=`arch-hart-004 arch-ptw-002`、chipyard=`arch-hart-004 arch-ptw-006`、`arch-cache-001=[qemu]`、两条 PTW 均保留；注入 gem5 ⇒ rc=2、注入 chipyard ⇒ rc=2、还原 md5 `7d4dcb88…` 两次相等；`check-tests-index` rc=0（`结果: PASS（515 条…）`）、`check-arch-smoke` rc=0（QEMU 11 例、133 s）、`check-arch-smoke-gem5` rc=0（`arch-ptw-002 --mode hmon` 3 槽 + `arch-hart-004 --mode umon` 25 槽、46 s）、`check-arch-smoke-chipyard` rc=0（`arch-ptw-006 hmon` 3 槽 + `arch-hart-004 umon` 25 槽、214 s）、`check-patch-tree` rc=0（`12 patch set(s), 486 patches OK`、无 problem）、`check_issues.py` rc=0（2 open / 209 closed）。
- 同一脚本在主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2。
- **独立注入（我自己 `cp`+md5，非脚本内置）**：删 `  - gem5` 行 ⇒ md5 `7d4dcb88…`→`c2b26103…`、gem5 行 0 条 ⇒ `make check-arch-smoke-gem5` **rc=2**「无 smoke_platforms 含 gem5 的代表例」；`cp` 还原 ⇒ `md5sum -c` OK ⇒ 复跑 **rc=0** `PASS (2 case(s))`。
- **失败项**：`make check-knowledge-refs` ⇒ **rc=2**、末行 `结果: FAIL`（2 条具体运行期目录引用不可复现；原行含运行期目录前缀，为免本记录再触发同一门控，此处不复制该前缀），**2 条全部来自本任务完成区第 62 行**（运行期日志 + 探针产物目录各一）。分支 HEAD 版与 master 版该文件均无此类引用 ⇒ 基线绿、红由本件引入；违反任务书硬约束「完成区 … 无运行期路径」与 AGENTS「任务书写具体运行期目录路径一律 FAIL」，并使 L1 `make check` 变红。

**偏离证据核（gem5 原候选 hart-003 FAIL，证据真实且可复现）**：按冒烟口径 `PARITY_GEM5_ARGS=--cpu-type timing` 复跑 `arch-hart-003` ⇒ **5/5 rc=1**，签名槽与 problems 与工程师探针**逐字相等**（slot26=`0xBAD00002`＝载体 `jump_fail` 的 64 次上限标记、27–31=`0xDEADBEEF` 未写、0–25 全过；首条 problem 为 `模拟器退出码 1`，10 s 超时未触发）；同一 case 默认 atomic 腿 **11/11 rc=0**、QEMU 腿 **rc=0（32 槽）** ⇒ 属 gem5 **timing** 侧行为差异，非驱动/超时误判，按任务书回退顺序取 `arch-hart-004` 成立。

**约束逐条**：改动 4 文件（`tests/arch.yaml` / `tests/arch/PLAN.md` / `Makefile` / 本任务书）✓；`arch-ptw-002`、`arch-ptw-006` 未动，`arch-hart-003` 无 `smoke_platforms`，`arch-hart-004` = `[gem5, chipyard]`，`arch-cache-001` = `[qemu]` ✓；`spec/`+`contracts/`+`components/` 零改动、`check_tests_index.py` 未改、无版本号升级、无 staged、无 `pkill -f`、全程 `cp`+md5（禁 git 还原）✓；任务树 `.work`/`.dadao` 均为主工作树软链 ✓；完成区 14 行 ≤30 ✓（唯「无运行期路径」不满足）；`Makefile` 越界改动**最小**：3 个 hunk（两 smoke 目标各 1 + 注释 2 行），`check-arch-smoke` 主目标与 L3 `check-arch` 未动，`DEFAULT_MODE=hmon` ⇒ 原 hmon 腿口径不变，且实测 `--mode hmon` 跑 umon-only 用例确 rc=2（改前不可达验收 #3）。

**PLAN §11 事实核**：PTW 保留理由（gem5 timing/TLB、RTL clean A/D 回写签名的平台独有价值）✓；cfx5 cache 由 QEMU smoke + `check-arch` 全量兜底（`arch-cache-001` 仍 `level: smoke`/`[qemu]`）✓；「此前 gem5/RTL smoke 均缺异步中断」成立——任务书背景写「三平台均未覆盖」**不准确**（QEMU smoke 的 `arch-hart-001` 已含 TIMER 异步进入/escape），PLAN 取窄口径是对的，建议顺手改背景措辞。

**finder（第 8 项）建议立 issue**：等级 **P2**、scope `gem5`（+`testcases`）、milestone M20，归属 **gem5 timing 模型侧**（非用例问题：同一载体在 QEMU / gem5 atomic 下 64 次搜索可命中）。标题建议「gem5 `--cpu-type timing` 下异步进入未在 `jump` 目标边界命中（64 次 cycle 偏移全落空、`0xBAD00002`），atomic/QEMU 均过」；证据＝timing 5/5 同签名 FAIL、atomic 11/11 PASS、QEMU 32 槽 PASS。

**返工要求（唯一，改完即报第 2 轮）**：改完成区第 62 行——两处具体运行期目录路径改为「运行期日志目录内 `m20-testcases-060-gem5-hart003.log`」「运行期探针产物目录 `gem5-hart003-u`」（去掉运行期目录前缀，或删「现场：」引用），随后 `make check-knowledge-refs` ⇒ **rc=0**；其余不需改动。

### 第 1 轮返工（engineer，2026-12-04）

| reviewer finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| ① 完成区写具体运行期目录 ⇒ `check-knowledge-refs` rc=2（阻断） | ✅已修 | 去掉两处目录前缀，改「运行期日志目录内 …」「运行期探针产物目录内 …」 | `make check-knowledge-refs` rc=0，末行 `0 具体 .work/** 引用`；`run.sh` 内该项亦 PASS |
| ② 背景「三平台 smoke 均未覆盖」不准确（QEMU `arch-hart-001` 已含 TIMER 进入/escape） | ✅已修 | 背景改为「gem5/RTL 未覆盖；QEMU 由 `arch-hart-001` 覆盖」；同步 `tests/arch.yaml` 注释与 `PLAN.md §11` | `grep` 任务书/PLAN/yaml 无「三平台…未覆盖」措辞；QEMU 11 例仍 PASS |
| ③ 完成区「`git diff --stat` 仅 3 文件」与实际 4 文件不符（自查补正） | ✅已修 | 改为「3 个交付文件 + 本任务书」 | `git status --short` 恰 4 项 |

复跑：`run.sh` RUNRC=0（含 tests-index / QEMU smoke / gem5 / chipyard / inject×2 / patch-tree / issues / knowledge-refs 全 PASS）；状态保持 `待验收`，未提交 git。

### 第 2 轮 reviewer 验收（2026-12-04 23:35）—— 判决 **Accepted**（第 1 轮唯一阻断在我自跑下消除；不回归项全绿；`check-patch-tree` 本轮红经对照证明为并发会话落地所致，非交付物缺陷）

**阻断项（自跑）**：`make check-knowledge-refs` ⇒ **rc=0**、末行 `0 具体 .work/** 引用`；该门控已进 `run.sh`（`gate check-knowledge-refs` + `0 具体` 断言）。**独立注入**（`cp` 备份 + md5 `2aa22e47…`，非脚本内置）：完成区加一行具体运行期目录引用 ⇒ 门控 `结果: FAIL (1 具体…)`、**rc=2**；`cp` 还原 ⇒ md5 相等 ⇒ 复跑 **rc=0**、注入残留 grep 0 条。
**措辞订正（三处一致）**：任务书背景 / `tests/arch.yaml` 注释 / `PLAN.md §11` 均为「gem5/RTL 未覆盖、QEMU 由 `arch-hart-001` 覆盖」，正文无「三平台…未覆盖」残留（仅审阅记录历史引述）；`PLAN.md §11` 的 `arch-hart-003` 精确点说明（64 次 cycle 偏移、`0xBAD00002`）完整保留。
**不回归·代表集（现场派生，非读完成区）**：gem5=`arch-hart-004 arch-ptw-002`、chipyard=`arch-hart-004 arch-ptw-006`、`arch-cache-001=[qemu]`、`arch-hart-003` 无 `smoke_platforms`、`arch-ptw-002/006` 未动（`git diff` 仅 cache-001 / hart-004 两 hunk）。
**不回归·门控（我本机重跑）**：`make check-arch-smoke` ⇒ rc=0（`run_arch: PASS（11 case × 1 平台）`，68 s）；`make check-arch-smoke-gem5` ⇒ rc=0（`PASS (2 case(s))`，`[1] arch-ptw-002 --mode hmon` 3 槽 + `[2] arch-hart-004 --mode umon` 25 槽，60 s）；`make check-arch-smoke-chipyard` ⇒ rc=0（`PASS (2 case(s); Vast RTL)`，ptw-006 hmon 3 槽 + hart-004 umon 25 槽，212 s）；`make check-tests-index` ⇒ rc=0（`PASS（515 条…）`）；`python3 tools/infra/check_issues.py` ⇒ rc=0（2 open / 209 closed）。
**`check-patch-tree`（红，环境性，已记重试 3 次）**：任务树 23:26 / 23:28 / 23:34 三次 rc=2（10 / 10 / 14 problem）；**主工作树同门控 rc=0**（`12 patch set(s), 486 patches OK`，23:35）；任务树 `git diff --name-only HEAD master -- components/` 恰 7 个补丁文件 = 14 problem ÷ (⑨+⑥) 断言。根因＝并会话 `m20-integ-016` 于 23:18 合入 qemu/gem5/linux 补丁集并重放共享源树，本任务分支基线 `c0edadab9` 落后 master `cd3af0143`（工程师 23:15 自跑日志 `486 patches OK` 为证，红出现于其后）。**阻断提示（architect 定夺）**：合入前让分支跟进 master、合入后复跑该门控，不得当作已绿。
**约束核验**：改动仍恰 4 文件（`git status` 前后逐行对账）、无 staged、未提交 git、无 `pkill -f`、还原全程 `cp`+md5（未用 git 还原）；本记录写入前 4 文件 md5 与预审基线逐一相等。
**覆盖声明**：`run.sh` 本轮未整体重跑（脚本无 `--skip-heavy` 选项），其内门控已由我逐项自跑；脚本另自跑核过「主工作树执行 ⇒ `refusing to run in the main worktree`、rc=2」，脚本内容逐行审（代表集现场派生、注入→FAIL→还原→回绿、`check-knowledge-refs` 项与 `0 具体` 断言齐备）。
