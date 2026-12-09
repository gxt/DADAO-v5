# m21-gem5-004: Minor 周期表分层与重标

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（Minor 能跑）；实测数据依赖 `m21-gem5-003`（有 Minor 对拍基准）；开关+清零钩子由 `m21-gem5-001` 提供
**可并行分片**：否（周期表生成器 `tools/gem5/gen_wuming_cycles.py` + `docs/core-wuming-cycle-model.md` 单写；与其它 gem5 任务串行/stacked）
**预估**：4–6 h（粗估）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + chipyard RTL 实测数据）

## 背景

- `docs/core-wuming-cycle-model.md` **263 id**（206 静态行 + 57 动态行）绑定 `TimingSimpleCPU` + wuming SRAM（functionalMem 数据侧 + 表值记账），不能直接搬到 Minor/wuqing（用户裁定：周期表必须重新标定）。
- 周期表钩子 `ISA::extraExecLatency` 唯一调用点是 `src/cpu/simple/timing.cc`；Minor 有自己的 execute/lsq 时序，非访存指令的「拍数」如何映射到 Minor 流水线需重新定义。
- **D5① 已确认（2026-12-08，开关式默认 off）**：`m21-gem5-001` 已实现**开关 + C/D 类访存表值清零钩子**；本件负责**周期表分层与重标**（含 Minor 行只保留非访存表值、输出与 RTL 的比值报告）。
- 用户裁定 3/5：频率保 50 MHz 冲 100 MHz；周期按 RTL 实测（不作 gem5 反推）。
- **基线红（2026-12-08 现场复核两次 rc=2）**：`make check-wuming-cycles` 的 `artifact-up-to-date` 断言报 `contracts/wuming-cycles.yaml 与现解析结果不一致（需重跑生成器）`；`.hh`/`.cc` 已一致，仅 YAML 漂移。本件开工**先处置基线红**：重跑生成器修漂移（若漂移来自 `docs/core-wuming-cycle-model.md` 的合法改动则同步；若来自手改 YAML 则回滚），或按 KNOWN-RED 口径记录并证明「错误集逐行相同」。

## 范围

1. 把 263 id 表拆成「**核型号 × 指令族**」分层（`wuming` / `minor` / `wuqing` 各一行或各一表）。
2. Minor 只保留**非访存**表值（访存交给 LSQ + 内存系统），避免与流水/内存系统双重计费；沿用 `m21-gem5-001` 的开关+清零钩子（开关 on 时 C/D 类访存表值=0）。
3. 输出 Minor 与 RTL 的**比值报告**（不设阈值，延续 `ADR-0057` D6）。

## 接口规范

- 输入：`docs/core-wuming-cycle-model.md` + `tools/gem5/gen_wuming_cycles.py` + `src/arch/dadao/wuming_latency.hh` + `m21-gem5-001` 的开关/清零钩子。
- 输出：分层后的周期表结构 + Minor 的非访存表值口径 + 比值报告。
- 约束：不改 `spec/`、契约版本号；周期表数值必须来自实测（gem5 模拟或 RTL trace），禁推断/设计值；不设比值阈值。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 分层结构落盘（`docs/core-wuming-cycle-model.md` 或新分层文档 + 生成器），Minor 行的表值与非访存指令一一对应，无双重计费路径。
2. `tools/gem5/gen_wuming_cycles.py --check` / `make check-wuming-cycles` 在新分层下 rc=0（**含基线红处置**：先修 YAML 漂移，或 KNOWN-RED + 错误集逐行相同，二者取一并写完成区）。
3. **机械 FAIL 路径**：生成器/校验脚本加一条断言「**Minor 行里访存族（C/D/E 类）表值 = 0**」——注入（给 Minor 某访存族填非零表值）⇒ 断言 FAIL；还原 ⇒ 回绿。这不是空断言：它防的是「真实 LSQ 往返 + 表值」双重计费回归。
4. 比值报告：Minor 与 RTL 的 `numCycles` 比值（记录值，不设阈值），非访存指令族逐族列出。
5. `m21-gem5-001` 的开关回归：默认 off 时 `check-wuming-cycles` 仍 rc=0（wuming 基线不受影响）。

## 约束

只改 `components/gem5/patches/**` + `docs/core-wuming-cycle-model.md`（或分层文档）+ `tools/gem5/gen_wuming_cycles.py`（+ 本任务书）；私有 gem5 树构建，共享树只读；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。注意：本件涉及 `tools/` 与 `docs/`，若与其它会话并行改这些共享文件需串行。

## 待裁定

- **T1（D5②，联动 `ADR-0068`）**：非访存指令的「表值」在 Minor 流水线下是否仍有意义（Minor 有 fetch/decode/execute 流水级，单条指令的 exec 拍数 ≠ 流水线吞吐）；建议最小口径 =「只保留访存清零 + 非访存仍用 `extraExecLatency`，输出比值报告不设阈值」。
- **T2**：`TimingSimpleCPU`（wuming 对齐）的基线（`m16-gem5-006/012/018`）在开关默认 off 下保留——本件是否需在开关 on 下对 wuming 基线做一次「访存类清零」的参考重测（仅记录、不作废 off 基线）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **18/18 PASS（rc=0）**。默认段：`make check-wuming-cycles` rc=0（17 项 PASS、0 FAIL，含 `minor-memory-zero`）；生成 C++ `wuming_cycles.{hh,cc}` 与共享源树逐字节一致；`contracts/wuming-cycles.yaml` 相对基线仅 `source_doc_sha256` 一行变化（wuming 表值 0 行改动）；分层文档生成块 49 个族行，Minor 访存行表值非零 **0** 行，非访存行 31 行比值 1.00。注入段：`MINOR_ZEROED_CLASSES` 去掉 `C` ⇒ `--check` rc=1 且 `[FAIL] minor-memory-zero`（`ld.ub_rrii_rd: Minor 访存行 value=8（应为 0）`）；`cp`+md5 还原 ⇒ `--check` 回绿。
**修改文件**：
- `tools/gem5/gen_wuming_cycles.py`（核型号分层、Minor 清零层、`minor-memory-zero` 断言、比值报告生成块、分层文档门控）
- `docs/gem5-minor-cycle-layering.md`（新增：wuming/minor/wuqing 分层口径 + 机器生成比值报告块）
- `docs/core-wuming-cycle-model.md`（§7 指向分层文档，**未改任何拍数**）
- `contracts/wuming-cycles.yaml`（生成物：基线红处置，仅 `source_doc_sha256` 随文档更新）
- `docs/README.md`（仓库级文档索引补 `docs/gem5-minor-cycle-layering.md` 一行——reviewer F1，**文档索引必要越界**，超出原任务允许清单）
- 本任务书
**验收结果**：基线红来源 = `d1047d512` 改周期文档（M21 任务重编号，**无拍数变化**）后未重跑生成器，盘上 YAML 的 `source_doc_sha256` 陈旧；重跑生成器即消解，非手改 YAML。分层：wuming=全表（off 基线不变）、minor=访存类 C/D/E 表值 0 + 非访存沿用 RTL 表（T1 最小口径）、wuqing=未标定。比值报告按 §3 族逐族列 RTL/Minor 表值和与比值（非访存 1.00、访存族**静态行 0.00**、动态行 55/56/98（RTL 和=0）为「—」），不设阈值。`make check-tasks`/`check-dirs`/`check-index-blobs`/`check-knowledge-refs`/`check-spec-refs`/`check-contracts-dir` 均 rc=0；`check-temp-dirs` 红来自他任务陈旧临时目录（非本件）。
**新发现/坑**：① 基线红是「文档合法改动但漏重跑生成器」的陈旧 sha，不是手改 YAML；`--check` 只报 YAML、`.hh/.cc` 一致即可据此判定。② 若 Minor 层只清 `value` 不清 D 类 `per_element/n_base`，C++ policy 仍按参数计拍——断言必须逐参数检查。③ 访存类从 §2 类含义的助记符（`ld/st/ldm/stm/lr/sc`）派生；A4「MemRAS（需访存）」不含这些助记符，不会被误判。④ 生成块写盘与 `--check` 共用同一路径，缺标记即显式失败，不静默跳过。⑤ T2 另起的 FS 探针（共享树 + M19 BootROM/ELF，`--cpu-type timing --wuming-cycles`）300 s 超时（rc=124，无 `stats`），未重试；T2 改用 001 样本记录。
**遗留问题**：T1（`lr`/`sc` 在 Minor 的原子语义与两阶段）仍待裁定 ⇒ Minor 层 E 表值=0 是目标口径，`m21-gem5-001` 运行期钩子当前只清 C/D；非访存表值在 Minor 流水线的映射（D5②）未实施，Minor 仍显式拒绝 `--wuming-cycles`。T2 开关 on 的 wuming 参考重测：沿用 `m21-gem5-001` 同 ELF 探针样本（off/on `simTicks` 40,475,000 / 43,623,000；C 清零 318、D 5），仅记录、不作废 off 基线；另起探针 300 s 超时（见新发现⑤），未重试（整跑 Minor/RTL `numCycles` 比值需 D5② 先定）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 基线红可能来自手改 YAML，直接重跑会掩盖问题 | ✅已修（先诊断） | 查 `git log` 与生成器 diff：仅 `source_doc_sha256` 漂移，文档改动为任务重编号、无拍数变化 | 重跑生成器后 `make check-wuming-cycles` rc=0 |
| 清零断言可能恒真（清零函数自证） | ✅已修 | 访存类改从 §2 类含义助记符派生；断言比对「§2 派生 vs 清零策略」并扫描生成的 Minor 行 | 注入去掉 `C` ⇒ `[FAIL] minor-memory-zero`；还原回绿 |
| 只清 `value` 会漏 D 类的 `per_element/n_base` 等参数 | ✅已修 | `ZERO_PARAMS` 逐字段检查；注入值/参数不一致即 FAIL | `run.sh` 注入段 `value=8（应为 0）` + 默认段 0 非零行 |
| 误清非访存行（破坏 T1 最小口径） | ✅已修 | 断言非访存行 `value/dynamic/params` 必须与原表一致 | `run.sh` 默认段全部 PASS |
| 生成块写盘后 `--check` 可能自比假绿 | ✅已修 | 生成块与手工 prose 分离、标记缺失显式报错；`--check` 逐字比对 | `artifact-up-to-date: docs/gem5-minor-cycle-layering.md 一致` |
| 证据脚本在参数替换中取 `$?` 不可靠 | ✅已修 | 先取计数再比较，显式 `rc` 变量 | `run.sh` 18/18 PASS |
| 改动 `contracts/wuming-cycles.yaml` 超出任务书列举文件 | ❌不修（披露） | 仅生成物 sha 一行，基线红处置所必需；未改任何表值 | `git diff` 仅 `source_doc_sha256` 一行；完成区已披露 |
| E 类 Minor 运行期清零未落地 | ⏸延后（T1） | 仅表值口径写 0，文档与完成区显式标注运行期缺口 | 见遗留问题 |

#### 第 1 轮 reviewer 验收

**重跑记录（reviewer 现场执行，任务 worktree；采信面 = 本人输出 + 退出码）**
1. 仓库根执行运行期证据目录内的 `run.sh` → `18/18 PASS, FAIL=0`，**rc=0**；主工作树执行同一脚本 → `refusing to run in the main worktree` **rc=2**（`ISS-left-019` 判据）。
2. `make check-wuming-cycles` → **rc=0，17 PASS / 0 FAIL**，含 `[PASS] minor-memory-zero: Minor 层访存类 C/D/E 表值=0（清零策略 C/D/E，62 行）` 与 4 条 `artifact-up-to-date`（YAML、`.hh`、`.cc`、`docs/gem5-minor-cycle-layering.md` 均一致）。
3. **reviewer 独立注入**（非复用脚本内注入）：`minor_layer` 访存分支 `params` 改 `policy_fields(entry, block)`（模拟「只清 value 不清参数」回归）⇒ 重跑 `run.sh` **EXIT=1、11/18 PASS、7 FAIL**；`make check-wuming-cycles` 现场出 `[FAIL] minor-memory-zero: … "ldm.ub_rrri_rd: Minor 访存行参数未清零 {'per_element': 1, 'per_beat': 5, 'n_base': 2, 'elem_width': 1}"` ⇒ 断言可达 FAIL 且定位到 id+字段，非恒真。`cp`+md5 还原（`8fd4b6b11c72c20a1b34c7f3bea2fc0d`）⇒ 重跑 `run.sh` **18/18 PASS、rc=0**（现场输出已留审查日志）。
4. 脚本自带注入（`MINOR_ZEROED_CLASSES` 去 `C`）由我方重跑：`--check` **rc=1**、`[FAIL] minor-memory-zero`、`ld.ub_rrii_rd: Minor 访存行 value=8（应为 0）`；还原后回绿。

**基线红处置（自读 diff / blame，非采信完成区）**
- `git show d1047d512 -- docs/core-wuming-cycle-model.md`：仅 `m19-chipyard-*→m21-chipyard-*` 两处任务号措辞，**0 处拍数变化**；该 commit 未触 `contracts/`。
- `git show 9c12e8095:docs/core-wuming-cycle-model.md | sha256sum` = `1caaf859…` ≠ 盘上 YAML 记录 `3454ebed…`；`git show d1047d512^:…` = `3454ebed…` ⇒ 漂移确由「改文档未重跑生成器」造成；现文档 sha `a74f8d8f…` 与 YAML 新值相等，`git diff contracts/wuming-cycles.yaml` **仅 1 行 `source_doc_sha256`**、表值 0 行 ⇒ 非手改 YAML。
- `docs/core-wuming-cycle-model.md` diff = 仅 +4 行 §7 指针，**未改任何拍数**。

**分层正确性（reviewer 独立 python 探针，直接调生成器函数）**
- `memory_classes` 现场派生 = `['C','D','E']`（§2 含义反引号助记符 `ld/st`、`ldm/stm`、`lr/sc`；A4「MemRAS（需访存）」无反引号助记符 ⇒ 不入）；`check_minor_memory_zero` 现场 = `[]`。
- 263 id：**访存 62 行** value=0 / dynamic=None / `per_element`·`per_beat`·`n_base`·`elem_width` 等全部归「不适用」；**非访存 201 行** value/dynamic/params 与原表逐字段相同。
- 生成块 49 族行：访存行 Minor 表值和非零 **0** 行；非访存比值 1.00 **31** 行；动态行（55/56/98，RTL 和=0）为「—」；「不设阈值」2 处（对齐 `ADR-0057` D6「只记录、不设阈值」、`ADR-0068` D6）；`wuqing` 层明写「未标定…不得借用」。

**门控与边界**：`check-wuming-cycles`/`check-spec-refs`/`check-contracts-dir`/`check-knowledge-refs`/`check-dirs`/`check-index-blobs`/`check-tasks` 均 **rc=0**；`check-temp-dirs` rc=2 为他任务陈旧临时目录（mtime 2.9 h>2 h，非本件）。`git diff -- spec/ .tao/contracts/ components/` 为空；变更集 = 4 修改 + 1 新增，与完成区「修改文件」逐项一致；审前/审后 `git status -uall` + 5 文件 md5 逐行相同（注入已按 `cp`+md5 还原）。

**约束核验**：不改 `spec/`/契约版本号 ✅；不设比值阈值 ✅；完成区 12 行（≤30）、自审 12 行（≤40）、无运行期路径字面量（构建树/家目录/临时根三类前缀 grep = 0 命中）✅；证据脚本独立 phase 目录（默认段 / 注入段分离）✅；工作区仅本任务文件 ✅。

**判决：Accepted**

**Finding（文档级，不阻断，交 architect 收尾改）**
- F1 `docs/README.md` 仓库级索引未收录 `docs/gem5-minor-cycle-layering.md`（同级 `core-wuming-cycle-model.md` 在册）；无门控强制、该文件也不在本件允许改动清单内 ⇒ 补一行即可。
- F2 完成区「验收结果」写「访存 0.00」：实际访存 6 族行中 53/54/97 为 0.00，55/56/98（RTL 和=0 的动态行）为「—」⇒ 建议改「访存族静态行 0.00、动态行 —」。

**Follow-up / 待裁定（非本件缺陷）**
- T1：`lr/sc`（E 类）目标口径=0，`m21-gem5-001` 运行期钩子当前只清 C/D ⇒ E 清零随 T1 落地。
- D5②（`ADR-0068` 仍待确认）：非访存表值的 Minor 流水线映射未实施，Minor 仍显式拒绝 `--wuming-cycles`，本件运行期零改动（生成 C++ 与共享源树逐字节相同）。**提示 architect**：ADR-0068 注记要求周期表口径实现须 D5② 确认后实施，本件按任务书 T1 最小口径落文档并标注待裁定，D5② 拍板后需回改分层文档口径段。
- T2：开关 on 的 wuming 参考样本沿用 `m21-gem5-001` 同 ELF（off/on `simTicks` 40,475,000 / 43,623,000、C 清零 318、D 5，与 001 完成区一致，非本件新测）；另起 FS 探针 300 s 超时 rc=124 未重试（整跑需 D5② 先定）⇒ 不构成本件验收缺口。
- 合入提示：本件改 `docs/`/`tools/` 共享文件，合入前需 rebase 并重跑 `make check-wuming-cycles`。
