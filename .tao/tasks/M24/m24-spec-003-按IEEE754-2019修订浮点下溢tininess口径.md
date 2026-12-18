# m24-spec-003: 按 IEEE 754-2019 修订浮点下溢 tininess 口径

**模块**：spec
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（改 spec/contract 文本与核对四实现一致性）
**预估**：30–60 min
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #21（中，待裁）：`sdd/spec/SimRISC-07-浮点运算.md` 的「异常标志口径（IEEE 754-2019 §7.5）」段写明 `UF` 仅在结果 tiny 且 inexact 时置位、tininess 检测点 = 舍入后（after rounding），同时引用 IEEE 754-2019 §7.5；清单认为此处口径与 IEEE 引用自相矛盾，并称 IDL、gem5、RTL 按「舍入后」而 QEMU 按「IEEE」。用户 2026-12-18 裁定：**#21 按 IEEE 标准**；并明确上述两条须同时修订 spec。

核对事实（任务开始后须独立复核，不凭本段省略）：IEEE 754-2019 §7.5 对 binary 格式允许 tininess 在舍入前（before rounding）或舍入后（after rounding）二者择一，但同一实现须保持一致；现有 `idl/tools/idl_fp.py`、`idl/lib/fp.idl`、`sim/gem5/patches/src/arch/dadao/exec/fp_soft.cc.patch`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch` 均以舍入后的结果判定 tiny；`sim/qemu/patches/target/dadao/helper.c.patch` 的 `fp_status_init` 也设置 `float_tininess_after_rounding`（须以实跑/代码与原版 IEEE 正文确认，如发现 QEMU 或任一实现实际行为不同，记录精确证据并另行处置，不得掩盖）。

## 目标 / 范围

1. 核对 IEEE 754-2019 §7.5 原文规定与四个实现（IDL、gem5、Wuming RTL、QEMU）实际 tininess 检测点；核对 `sdd/contracts/contract-fp.md`、`idl/lib/fp.idl`、`idl/tools/idl_fp.py`、`idl/docs/diff-vs-udb.md` 等所有相关口径表述。
2. 修订 `sdd/spec/SimRISC-07-浮点运算.md`（及相关段落，如 §1.3 各处 `UF` 描述、§2 运算/转换描述）：准确引用 IEEE 754-2019 §7.5（允许 before/after 二选一、实现须一致），显式写出本 ISA 选定的 tininess 检测点及其与四实现一致的口径（若四实现一致为 after rounding，则明确「本 ISA 选择舍入后」；若发现不一致，先在完成区列明事实与影响，不静默改 spec 迁就实现，必要时在任务书「待裁定」段提出）。
3. 同步归一化投影 `sdd/contracts/contract-fp.md` 中 `UF`/tininess 断言（保持与 spec 一致；不改语义范围）；如需同步 `uidl/lib/fp.idl` 等注释，仅做不改变实现的文字对齐（不改代码逻辑、不改变测试判据）。
4. 版本号：用户未授权升版本号，**不得升 `sdd/spec`/`sdd/contracts` 版本号**；按 `sdd/spec/README.md` 与 `sdd/process/Process-02` 的变更记录惯例记录内容改动，只写事实。
5. 验证：核对修订前后文本、`check-spec-drift`/`check-contract-spec-facts`/`check-spec-refs`/`check-contract-relocs`/`check-spec-numbering`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）；若 spec 改动触发相关文档/生成物同步，按门控要求同步并记录。若现有测试对 tininess 边界没有锁定，记录建议另立测试任务。

## 验收标准

1. spec 中 `UF` 与 IEEE 754-2019 §7.5 的关系不再自相矛盾：明确 IEEE 允许两种检测点且实现须一致、明确本 ISA 选定值（以四实现核对证据为准），contract-fp 投影同步；无版本号升级。
2. 四实现核对结果有真实代码/命令证据（含 QEMU `float_tininess_*` 设置与 IDL/gem5/RTL 判 tiny 位置），若发现任一不一致如实列出并在任务书「待裁定」段说明，不掩盖；无越界改实现/契约语义。
3. 所有相关门控 rc=0（`make check` 既有基线红逐行 diff 归因）；证据脚本落运行期证据目录内的 `run.sh`：默认 rc=0、至少 1 路文档断言/一致性检查注入红→`cp`+md5 还原→回绿、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
4. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`sdd/spec/SimRISC-07-浮点运算.md`、`sdd/contracts/contract-fp.md`、必要的同义注释/文档/任务书；不改实现代码/RTL/组件补丁/测试判据；不改版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 注释/文档遵循 `AGENTS.md` §9；不写运行期/宿主路径。

## 完成区

**测试结果**：证据脚本（运行期证据目录内的 `run.sh`）默认段 rc=0（PASS 59 / FAIL 0）；注入段独立 phase 改选择点 ⇒ 文档断言红、`cp`+md5 还原 ⇒ 回绿；主工作树运行 rc=2。`python3 idl/tools/idl_fp.py selfcheck` rc=0（80560 输入/模式对，0 mismatches）。`run_inst_tiny.py --vectors tdd/inst/07-floating-point --id ftfma_rrrr_rf --platforms qemu,gem5` rc=0（1/1 PASS，qemu/gem5 各 256 B）；`--platforms chipyard` 另跑 rc=0（1/1 PASS 256 B）。定向门控（check-spec-drift / check-contract-spec-facts / check-spec-refs / check-contract-relocs / check-spec-numbering / check-spec-changelog / check-spec-purity / check-spec-cite-targets / check-knowledge-refs / check-dirs / check-manifests-guard / check-idl-sync / check-idl-parse / check_task_number_refs --check / check_milestone_residue --check）全 rc=0。
**修改文件**：`sdd/spec/SimRISC-07-浮点运算.md`、`sdd/spec/SimRISC-00-指令系统设计.md`、`sdd/spec/IDL-ISA语义描述语言与语义库.md`、`sdd/spec/.manifests.toml`（三份 spec sha256 同批更新）、`sdd/contracts/contract-fp.md`、本任务书；无新增/删除/改名，无版本号升级，无实现/RTL/测试判据改动。
**四实现核对**：IDL oracle `idl/tools/idl_fp.py` 头注 after rounding 且 `_round_mag` 以 `tiny = not normal` 判；`idl/lib/fp.idl` f32/f64 判打包结果指数域 0 置 UF、`fo_to_ft` 判 `z[30:23]==0`；gem5 `fp_soft.cc.patch` 舍入后 `e < emin` 且 inexact 置 `UF|NX`；Wuming `WumingFP.scala.patch` `common_underflow = common_inexact && midR.sRoundedExp < outMinNormExp`、harness 设 `hardfloat.consts.tininess_afterRounding`；QEMU `helper.c.patch` `fp_status_init` 设 `set_float_detect_tininess(float_tininess_after_rounding, st)`（QEMU 源 `include/fpu/softfloat-types.h`: `float_tininess_after_rounding false`；`fpu/softfloat-parts.c.inc` 判 tiny）。四者一致为 after rounding，无待裁定项。
**验收结果**：`sdd/spec/SimRISC-07` 显式写 IEEE 754-2019 §7.5 允许 binary 舍入前/后二选一、同一实现须一致，本 ISA 选择舍入后且非有意偏离；contract-fp 同步；`make check` rc=2，既有环境红 2 项逐行归因（见遗留问题），其余 L1 全 PASS。
**新发现/坑**：① IEEE 754-2019 §7.5 对 binary 是二选一（decimal 固定 before rounding）；QEMU 并非“IEEE 默认 before”，其 `fp_status_init` 显式设 after_rounding，清单 #21 的“QEMU 按 IEEE”前提不成立。② `tdd/inst/07-floating-point/ftfma_rrrr_rf.S` 点 29/30 已锁 tininess-after-rounding 边界（三平台实跑 PASS），无边界测试缺口，无需另立测试任务。③ 共享源树/其他任务临时目录导致 `make check` 的 2 项非本任务环境红：`check-patch-tree` 20 problems（chipyard 10 文件 assertion ⑨/⑥，共享源树漂移）、`check-temp-dirs` 5 项（其他任务陈旧临时目录）；`check-milestones-fresh` 现 rc=0（曾见并行 worktree 瞬时 R2）。
**遗留问题**：仅上述 2 项既有环境红（未修，不属本任务文件集；运行期日志目录留逐项输出）；无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

改动逐行核对：spec 口径段（IEEE 二选一/一致性/本 ISA after rounding/非偏离）、§1.3 两处 UF 与 §2.5 下溢引用、SimRISC-00 FCSR 段+集中变更记录、IDL-ISA 同口径段+变更记录、contract-fp §1/§2/§4/§20、三份 spec sha256 锁；无任务号/ADR/ISS/运行期路径；无版本号变更；实现与测试判据 0 改动。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 证据脚本初版 `rtl-harness` 断言指错文件、`comm` 未按 C locale 排序致变更集假红、断言 rc 打印语义错位 | ✅已修 | 运行期证据目录 `run.sh`：改查 `WumingFPUnitHarness.scala.patch`、`LC_ALL=C sort/comm`、`check_bool`/`not_contains` rc 归位 | `run.sh` 默认 rc=0、PASS 59/FAIL 0；注入段红→`cp`+md5 还原→回绿；主工作树 rc=2 |
| F2 三份额外文件改动是否越界（SimRISC-00/IDL-ISA/.manifests.toml） | ❌不修（必要范围） | 仅在既有同口径说明与集中变更记录追加事实；spec 锁同批更新 sha256 | `check-manifests-guard` rc=0、`check-spec-changelog`/`check-spec-purity` rc=0；任务书披露 |
| F3 spec 新措辞“即舍入结果为零或次正规数”是否收窄 IEEE after rounding | ❌不修（已核与四实现一致） | 无（措辞与实现判 tiny 位置一一对应） | `idl/lib/fp.idl` `z[30:23]==0`/`z[62:52]==0`、gem5 `e<emin`、RTL `sRoundedExp < outMinNormExp`、QEMU parts 判 tiny；ftfma 点 29/30 三平台 PASS |
| F4 `make check` rc=2 的环境红是否本改动引入 | ⏸延后（环境基线红） | 无（不属本任务文件集） | `make -k check` 日志：`check-patch-tree` 20 problems、`check-temp-dirs` 5 项；`check-milestones-fresh` rc=0；其余 L1 全 PASS |

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（reviewer 未验收）。

**H1**：`6ed3dcc5f1dda862558095031a499e90ce888a9f`（6 文件，35 insertions / 17 deletions）。

**文件集对账**：`git status --short -uall` 与 `git diff --stat 0439641c3` 均为 6 文件，与完成区「修改文件」逐项一致，无漏提/多提/越界：主文件 `sdd/spec/SimRISC-07-浮点运算.md`（tininess 口径 + §1.3 两处 UF + §2.5 下溢 + FMA 段引用改指 §异常与标志）；投影 `sdd/contracts/contract-fp.md`（§1 FCSR/§2 fo2ft/§3 不精确转换/§20 FMA 四处 tininess 措辞同步）；同义文档 `sdd/spec/SimRISC-00-指令系统设计.md`（FCSR 段措辞 + 0.5.8-rc 未发布集中变更记录）；同义文档 `sdd/spec/IDL-ISA语义描述语言与语义库.md`（③ tininess 口径 + 0.1.1-rc 未发布变更记录）；受管清单 `sdd/spec/.manifests.toml`（三份 spec sha256 同批更新）；本任务书（状态改待验收 + 完成区 + 第 1 轮 engineer 自审）。

三份额外 spec 文件（SimRISC-00 / IDL-ISA / `.manifests.toml`）必要性：SimRISC-00 与 IDL-ISA 均在既有同口径段落（FCSR 段 / 语义库实现口径差异③）与「未发布」集中变更记录追加事实，属任务目标 2/3 的「同义文档/投影」同步，无越界；`.manifests.toml` 为受管目录清单，三份 spec 内容改动须同批更新 sha256。均无版本号升级（改动落「未发布」变更记录，README 版本表不变）。

**抽核与门控**：`python3 sdd/flow/check_knowledge_refs.py` rc=0（0 具体 `.work/**` 引用、0 悬空小节级互指）；`make check-spec-drift` rc=0（contract-fp.md spec-sourced 0.5.7 PASS）；`make check-contract-spec-facts` rc=0（A 类 9 组 60 项失败 0）；`make check-manifests-guard` rc=0（清单 10、sha256 36 全符）；三份 spec sha256 实测与 `.manifests.toml` 逐字一致；任务书无运行期/宿主路径。

### 第 1 轮 reviewer 验收

**重跑记录**（workdir = 任务 worktree，分支 `m24-spec-003`，HEAD `79b0c6992a4a71d2dc9fb72fc737cf8d6ecd1dc9`）：

- 仓库根执行运行期证据目录内的 `run.sh`（默认段 + 注入段）：`RC=0`，`PASS=59 FAIL=0`；注入段独立 phase 改选择点 ⇒ `inj-doc-assertion-red` rc=1、`inj-restored-md5` rc=1、`inj-token-gone` rc=0、`doc-isa-chooses-after` rc=1；变更集仅 6 声明文件（`changeset-only-declared-files` rc=0）。
- 主工作树执行运行期证据目录内的 `run.sh`：`RC=2`（`refusing to run in the main worktree`）。
- `python3 idl/tools/idl_fp.py selfcheck`：`RC=0`，`80560 (input, mode) pairs, 0 mismatches`。
- `python3 tdd/ee-tiny/run_inst_tiny.py --vectors tdd/inst/07-floating-point --id ftfma_rrrr_rf --platforms qemu,gem5`：`RC=0`，`1/1 PASS`，`qemu/gem5 各 256 B`。
- 门控独立重跑（workdir=任务 worktree）：`make check-spec-drift` rc=0、`make check-contract-spec-facts` rc=0、`make check-spec-refs` rc=0、`make check-contract-relocs` rc=0、`make check-spec-numbering` rc=0、`make check-spec-changelog` rc=0、`make check-spec-purity` rc=0、`make check-spec-cite-targets` rc=0、`make check-knowledge-refs` rc=0、`make check-dirs` rc=0、`make check-manifests-guard` rc=0、`make check-idl-sync` rc=0、`make check-idl-parse` rc=0、`python3 sdd/flow/check_task_number_refs.py --check` rc=0、`python3 sdd/flow/check_milestone_residue.py --check` rc=0。
- `make check-patch-tree` rc=2（22 problems：chipyard 10 文件 assertion ⑨/⑥ + linux `futex.h` assertion ⑨/⑥，共享源树漂移，非本任务文件集）；`make check-temp-dirs` rc=2（5 项 VIOLATION：其他任务陈旧临时目录，非本任务文件集）。

**独立注入（reviewer 自选，未用工程师指定项）**：

- 注入 1（spec 侧）：将 `sdd/spec/SimRISC-07-浮点运算.md` 中 `**本 ISA 选择舍入后检测**` 改为 `**本 ISA 选择舍入前检测**`。md5 `4b5347042b570f33f3464c86efc50a3c` → `111e7d5d1704d476c5d23c5af010a100`；`grep -Fq '**本 ISA 选择舍入后检测'` rc=1（文档断言红）。`cp`+md5 还原后 md5 回到 `4b5347042b570f33f3464c86efc50a3c`，`grep` rc=0（回绿）。
- 注入 2（contract 侧）：将 `sdd/contracts/contract-fp.md` 中 `IEEE 754-2019 §7.5 对 binary 格式允许 tininess 在舍入前或舍入后二者择一、同一实现须一致；**本 ISA 选择舍入后检测**，属 IEEE 允许的实现选择` 替换为 `tininess 检测点 = 舍入后`。md5 `59f7400b7215126995ed3c4cbf274c8f` → `730737ec5eb42dcc21791d0dbc7d56ac`；`grep -Fq` rc=1、`grep -Fc 'tininess 检测点 = 舍入后'` 由 3 变 4（计数断言红）。`cp`+md5 还原后 md5 回到 `59f7400b7215126995ed3c4cbf274c8f`，`grep` rc=0、计数回到 3（回绿）。
- 还原后 `git status --porcelain -uall` 空、`git diff --stat` 空（工作树干净，无残留）。

**快照对账**：注入前/后 `md5sum` 一致（spec `4b5347042b570f33f3464c86efc50a3c`、contract `59f7400b7215126995ed3c4cbf274c8f`）；`git status --porcelain -uall` 注入前后均为空。

**约束核验**：

- 6 文件变更集与任务范围一致：`git diff --stat 0439641c3` = 6 文件（35 insertions / 17 deletions），与完成区「修改文件」逐项对账无漏提/多提/越界；额外三份（SimRISC-00 / IDL-ISA / `.manifests.toml`）为同口径段落同步 + 受管清单 sha256 同批更新，属任务目标 2/3，无越界。
- IEEE 754-2019 §7.5 引用准确：标准原文「The implementer shall choose how tininess is detected, but shall detect tininess in the same way for all operations in radix two, including conversion operations under a binary rounding attribute」与 spec/contract表述一致；本 ISA 选定 after rounding 且非有意偏离，表述准确。
- 四实现核对证据真实：IDL `idl_fp.py` 头注 after rounding + `tiny = not normal`、`fp.idl` `z[30:23]==0`/`z[62:52]==0`、gem5 `e < emin` + `UF|NX`、Wuming `sRoundedExp < outMinNormExp` + harness `tininess_afterRounding`、QEMU `float_tininess_after_rounding`，四者一致为 after rounding。
- 版本号未升：SimRISC-07 `0.5.8-rc`、SimRISC-00 `0.5.8-rc`、IDL-ISA `0.1.1-rc`、contract-fp `0.5.7` 均不变。
- `.manifests.toml` sha256 一致：三份 spec sha256 实测与清单逐字一致，`check-manifests-guard` rc=0。
- 无任务号/日期/运行期路径/辩解型注释：新增行无 `mNN-*`、无日期、无 `.work/`/`/tmp/`/`/home/`/`/mnt/`、无 `ISS-`/`ADR-`；`check_task_number_refs --check` rc=0、`check_milestone_residue --check` rc=0。
- 未改实现/测试判据：diff 仅 spec/contract/manifests/任务书，无 RTL/实现/测试改动。
- 证据脚本断言可达 FAIL：`contains`/`count_of`/`doc_choice_after`/`run_cmd`/`changeset_check` 均有可达 FAIL 路径（独立注入已验证）；注入阶段独立 phase 目录（`PHASE_INJ` ≠ `PHASE_DEFAULT`）；变更集口径 `git merge-base HEAD master` 的「未提交 ∪ `$BASE..HEAD`」正确。
- 主工作树拒绝 rc=2：实测确认。

**判决**：**Accepted**。所有验收命令按 §2 快检查路线重跑全过（证据脚本默认 rc=0、注入→红→还原→回绿、主工作树 rc=2、门控全 rc=0、独立注入两轮均红→绿闭环）；约束无违反；`make check` 2 项环境红（`check-patch-tree` 22 problems、`check-temp-dirs` 5 项）逐行归因为共享源树/其他任务临时目录，不属本任务文件集。
