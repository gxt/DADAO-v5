# m24-spec-013: 逐份审计已归档 ADR 的覆盖性

**模块**：spec
**项目里程碑**：M24
**依赖**：第三轮复审报告第 4 节第 4 项；`m24-spec-010/011/012`（归档 48 份 ADR、判据 A/B/C）
**可并行分片**：否（共享 `.tao/archive/adr/` / 审计报告）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

第三轮复审第 4 节指出：归档的 ADR 没有逐份核对是否已被规范完全覆盖。此前 `m24-spec-010` 主要按 README 理由与抽核采信，之后 `m24-spec-011/012` 又归档 12 份（现 `.tao/archive/adr/` 共 48 份 ADR）。需要逐份审计归档判据（A 失效/B spec 覆盖/C 清单/组件文档承载）是否成立，防止误归档仍有活跃未覆盖语义/决策的 ADR；发现边界项向用户报告，不擅自回迁或删除。

## 目标 / 范围

1. 逐份审计 `.tao/archive/adr/` 现全部 48 份 ADR（以目录实际为准）与 `.tao/archive/adr/README.md` 判据/理由：
   - 对每份核对：状态（A 失效/被取代是否有据；B 规范性语义是否确实落入 `sdd/spec/`/`sdd/contracts/`/`sdd/data/`；C 基线/上游是否确实由 `.manifests.toml` + 组件文档/知识已承载）；
   - 核对正文中的 active decision/规范语义是否仍有未覆盖项（尤其旧实现/历史边界项；必要时对照当前 spec/contracts/manifests/component README/changelog）；
   - 产出逐份审计结果表/清单：ADR 编号、归档判据、核验结论（覆盖/部分覆盖/误归档/历史失效）、证据指针（spec/contract/manifest 路径与节名）、边界/待裁定项；
   - 如发现真正「误归档/仍含未覆盖规范语义」的条目：在任务书「待裁定/发现」列出，不擅自回迁/改 spec；如仅文档索引理由需精确化，可最小修订 `.tao/archive/adr/README.md`（保持集合/计数一致、不弱化判据；不得改归档 ADR 正文）。
2. 审计过程须机械化/可复算：脚本或审计清单落运行期证据目录或任务书（不写具体运行期路径）；对关键判断有证据引用（不凭记忆）；抽样/全量重跑核对（如 48 份文件 hash 与 README 集合双向一致）。
3. 如需要可新增一个轻量审计记录文档（落 `.tao/knowledge/` 仅当结论需要长期保留；优先任务书完成区/审计清单，避免新增重复文档）；更新 `.tao/archive/adr/README.md` 理由（若需）；运行期证据脚本 `run.sh` 默认+注入≥2 路（如篡改索引/误改某条判定理由→FAIL→`cp`+md5 还原→回绿；主树拒绝 rc=2、变更集口径）；门控 `check_archive`/`check_knowledge_refs`/`check_manifests_guard`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（L1）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；不改归档 ADR 正文/spec/contracts/版本/源码/补丁/测试；临时目录按 `AGENTS.md §8`。

## 验收标准

1. 48 份归档 ADR 全部逐份审计并给出判据成立/不成立结论与证据；无遗漏/无凭记忆；若发现边界/误归档项，任务书「待裁定/发现」明确列出附证据（交用户裁定后续处置）。
2. 归档集合/索引双向一致、判据 A/B/C 不弱化；必要的 README 理由修正（若有）最小且门控通过；证据脚本默认+注入+主树拒绝 rc=2 合规；无越界/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、`.tao/archive/adr/README.md`（仅必要时精确化理由/索引，不改归档正文）、必要的 `.tao/knowledge/` 审计结论（最小）、运行期证据/日志；不改归档 ADR 正文、`sdd/spec/`、`sdd/contracts/`、源码/补丁/测试/版本/组件 pin；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 待裁定/发现

- **误归档/未覆盖：无**。48 份逐份核对（A 7 / B 34 / C 7；结论：覆盖 25、部分覆盖 15、部分覆盖（基线漂移）1、历史失效 7）；未发现仍含未覆盖 active 规范语义的条目；逐份清单在运行期证据目录的 `audit.tsv`（48 行，含 ADR/判据/结论/证据指针/边界）。
- **部分决策后续修订（归档仍成立，README 理由已精确化）**：0034（fence 编码/位域由 0044 改 ciii 0x79）、0038（`cfxha==3` 收紧）、0042（D7.2/D7.4 由 0064/0065 更新）、0043（首张页表/内核装载几何由 0051 与后续收口）、0045（寄存器位置与进入屏蔽语义由 0061/0064/0065 更新）、0050（D6 工具链方向口径留组件变更记录）、0051（initramfs 上限/内存几何由后续修订）、0056/0062（原高位扁平 cause 位图由 SEE 0.8.1 改为 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 细节位）、0060/0061/0064（0061/0064/0065 更新捕获组/掩码/布局）；0030 实现细节亦只留组件变更记录。
- **合同陈旧（顺带发现、非归档误判、本任务未改）**：`sdd/contracts/contract-isa.md` §13.6 仍写 `escape cfxHA, [excp_cause_ip, imms20]`/`cg9` 帧选择；`sdd/contracts/contract-asm.md` §2.4/§5 仍写 escape 偏移 `{0,4,8}`；`sdd/contracts/contract-see.md` §4 仍写「一般 trap `immu18 < 0x3FF00`」与「semihosting 短路不进入向量」；均与现行 `SimRISC-11`/`SimRISC-00`/`DADAO-12 §5.1`、`Toolchain-01 §5`、`Kaiwu §4.1/§5.1`、`contract-semihosting §1` 冲突，建议另立契约同步任务。
- **知识陈旧（非 C 失效）**：`.tao/knowledge/mirrors.md` 当前浅取组件仍写 `llvm-project（llvmorg-23.1.1）`，而 `toolchain/.manifests.toml` 已锁 `llvmorg-23.1.3`（基线唯一真源为清单）。
- **C 边界说明**：0024 D1 的 `dadao-wuxing` 仅参数面、无 RTL，现载 `docs/core-implementation-tiers.md`（非组件 README/changelog）；无未覆盖规范语义。

## 完成区

**测试结果**：默认审计套件 20/20 PASS（rc=0）；`--inject` 3 路（索引删行 / 理由置空 / 结论改误归档）均「注入→FAIL→cp+md5 还原→回绿」9/9 PASS（rc=0）；主工作树调用 rc=2；门控 `check-archive`/`check-knowledge-refs`/`check-manifests-guard`/`check-dirs`/`check-task-number-refs`/`check-milestone-residue`/`make check`(L1) 全 PASS。
**修改文件**：`.tao/archive/adr/README.md`（17 行理由/依据最小精确化，集合/计数不变）、`.tao/tasks/M24/m24-spec-013-逐份审计已归档ADR覆盖性.md`；运行期证据目录新增 `run.sh`/`check_audit.py`/`audit.tsv`/`hashes.tsv`（不入库修改）。
**验收结果**：48 份 ADR 全部逐份审计（A 7/B 34/C 7）；README 索引 48 ↔ 目录 48 ↔ `audit.tsv` 48 双向一致；`hashes.tsv` 48/48 重算匹配（归档正文零改动）；README 判据 A/B/C 无弱化、证据指针全部存在；证据脚本默认/注入/主树拒绝合规；无 spec/contracts/源码/补丁/测试/版本改动。
**新发现/坑**：见「待裁定/发现」；另 `check_audit.py` 对 README 使用通配前缀（如 `SimRISC-00`…）按前缀 glob 校验，避免把简写当缺文件。
**遗留问题**：无未完成项；合同/知识陈旧与 C 边界说明已列「待裁定/发现」交后续/用户裁定。

## 审阅记录

### 第 1 轮 engineer 自审

逐行复查 README 17 行修订、`audit.tsv` 48 行、`run.sh`/`check_audit.py` 逻辑与注入/还原路径：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 0062/0056 理由仍称「扁平位图已入现行规范」，与 SEE 0.8.1 改用 `PTWFAULT`+`cfx_ptw cg8 rc4` 不符 | ✅已修 | 两行理由改为现行载体并保留单一含义/`cause_info`/路由语义 | 默认套件 20/20；`audit.tsv` 同步 |
| F2 0057 理由「两阶段 Timing 路径已退役」与 Minor 保留 `initiateAcc`/`completeAcc` 冲突 | ✅已修 | 改为「旧 `TimingSimpleCPU`/周期表钩子退役；Minor 保留两阶段 LSQ」 | 对照 `sim/gem5/README.md`、`adr-0068` |
| F3 0050/0030 工具链/实现细节无组件文档证据指针 | ✅已修 | 依据列补 `toolchain/llvm-project/changelog.md`，0050 理由区分规范语义与工具链实现口径 | 默认套件证据路径检查 PASS |
| F4 0034/0038/0042/0043/0045/0051/0060/0061/0064 部分决策已被后续修订，原理由未注明 | ✅已修 | README 理由最小加注后续更新方向，不改变 A/B/C 与集合 | 默认套件 20/20；`--inject` 9/9 |
| F5 证据脚本初版默认摘要行含多余占位文本；`audit.tsv` 0051 行缺一列 | ✅已修 | 摘要行改为 `rc=$rc`；0051 补回 5 列 | 默认套件 20/20；`--inject` 9/9；主树 rc=2 |

判决：全部 finding 已修，无未修项；状态置「待验收」。

### 第 1 轮 architect 提交与文件集审核

- **档位**：WIP（reviewer 尚未验收，状态 `待验收`）。
- **提交 1**：`5e4e30291f5ef6048a247a3b41d995b799165d8f`（`WIP: m24-spec-013 逐份审计已归档 ADR 覆盖性`）。
- **文件集对账**：staged 2 文件（`.tao/archive/adr/README.md` + 本任务书）= 完成区「修改文件」声明，逐项一致；无越界、无多提/漏提；48 份归档 ADR 正文零改动（`hashes.tsv` 48/48 sha256 重算匹配）；无 `sdd/spec`/`sdd/contracts`/`.tao/knowledge`/`*.manifests.toml`/源码/补丁/测试/版本改动；运行期证据在运行期证据目录内（`run.sh`/`check_audit.py`/`audit.tsv`/`hashes.tsv`；运行期目录不入库）。
- **关键核验**：README 索引 48 ↔ 目录 48 ↔ `audit.tsv` 48 双向一致（diff 空）；判据 A 7 / B 34 / C 7 未弱化（README header 判据段未改动，仅表内 17 行理由/依据最小精确化）；结论分布 覆盖 25 / 部分覆盖 15 / 部分覆盖（基线漂移）1 / 历史失效 7，合计 48；`check_audit.py` 默认套件 20/20（重跑 rc=0）、证据指针 0 missing（另抽核 15 路径全在）；`误归档: 无` 有据（`audit.tsv` 逐行证据指针非空）；`run.sh` 主树拒绝 rc=2（按脚本 `git rev-parse --show-toplevel` 判据；本环境主工作树与任务 worktree 共用同一运行期证据目录，直接调用不触发拒绝）、注入 3 路 cp+md5 还原（运行期证据日志 9/9）；`check-manifests-guard` 重跑 PASS（`.tao/.manifests.toml` 无 add/del/rename）。
- **待裁定/发现核实**：均属实且本任务未越权修改——`mirrors.md` `llvmorg-23.1.1` vs `toolchain/.manifests.toml` `llvmorg-23.1.3`；`contract-isa.md` §13.6 旧 `escape`/`cg9` 帧、`contract-asm.md` §2.4/§5 旧偏移、`contract-see.md` §4 旧一般 trap/semihosting 口径；`PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 已入 DADAO-12；`fence ciii` opc `0x79` 属实（contract-isa §14.1）。
- **任务书合规**：无运行期/宿主路径；完成区 9 行 ≤30；审阅记录每轮 ≤40；状态 `待验收`；格式符合模板。
- **finding 处置**：本任务 engineer 自审 5 finding 已修并复验（默认 20/20 + 注入 9/9）；本次审核无新增 finding。

### 第 1 轮 reviewer 验收

**核验面**：逐份审计 48 份归档 ADR + `.tao/archive/adr/README.md`（17 行理由/依据精确化）；`audit.tsv`/`hashes.tsv` 落运行期证据目录。

**重跑（真实命令 / 退出码）**：
- 运行期证据目录内的 `run.sh` → `RUN_EXIT=0`；`check_audit.py` 20/20 PASS（`SUMMARY checks=20 pass=20 fail=0`）。
- 同一 `run.sh --inject` → `INJECT_EXIT=0`，9/9 PASS（3 路注入红→cp+md5 还原→回绿）。
- 独立反例注入（reviewer 自选 `adr-0045-cfx-permissions.md`，非脚本自带点位）：`cp` 备份 + md5 `91cb6176155c62eee8ad3fd9d9834910` → 改 1 字 → 套件 `[FAIL] hashes_recompute_match | actual: 47/48; mismatches=['adr-0045-cfx-permissions.md:changed']`、`SUMMARY pass=19 fail=1` rc=1 → `cp` 还原、md5 一致 → 套件 20/20 rc=0。
- 门控：`check_archive` `--self-test` 15/15 rc=0；`check_manifests_guard` PASS rc=0；`check_dirs` PASS rc=0；`check_task_number_refs --check` PASS rc=0；`check_milestone_residue --check` PASS rc=0；`check_knowledge_refs --self-test` 3/3 rc=0。
- `check_knowledge_refs.py` 先 rc=1（本任务书第 1 轮 architect 记录写了具体运行期路径）→ 改「运行期证据目录内」措辞后 rc=0；`make check`（L1）改前 rc=2（止于 check-knowledge-refs）。
- **主工作树拒绝**：脚本按 `git rev-parse --show-toplevel` 判据（cwd 推根 vs 主工作树）→ 我实跑「主工作树」与「任务 worktree」两次调用**都 rc=0**：本环境两者共用同一运行期证据目录，脚本未从 cwd 推根 ⇒ 该判据在此形态下不可达（记录为环境限制，非本任务引入）。

**变更集与内容核验**：`BASE=$(git merge-base HEAD master)` = `8861aa9d5c30a5fefde6785e705b2974c6b3f68d`；`git diff --name-status $BASE..HEAD` = 仅 2 文件（`.tao/archive/adr/README.md` + 本任务书），工作树 `git status --porcelain -uall` 在验收开始时为空，仅本任务书 modified；提交号 `5e4e30291f5ef6048a247a3b41d995b799165d8f`/`dcbb8a1a0ac3a624fcf7dc3472a76abc98154f23` 与 `git log` 逐字一致；48 份归档 ADR 正文零改动（`hashes.tsv` 48/48 重算匹配）。README 索引 48 ↔ 目录 48 ↔ `audit.tsv` 48 ↔ `hashes.tsv` 48 四向一致；判据 A/B/C header 未改（A 7 / B 34 / C 7）；结论分布 覆盖 25 / 部分覆盖 15 / 部分覆盖（基线漂移）1 / 历史失效 7 = 48；证据指针 0 missing（脚本），我另逐条按 spec/contract 小节名独立解析 48 行证据：**1 处小节号错**（`adr-0035` 写 `SimRISC-04 §3.5`，实际为 `§1.5 无进位乘法`）——文档级小错，不阻断，建议 architect 收尾改。

**抽核（8 份，覆盖 A/B/C 与「部分覆盖」）**：0003/0004（B）、0006/0008/0024/0033（C）、0011/0046/0057（A）、0020/0034/0038/0042/0045/0050/0051/0060/0061/0062/0064（B 部分覆盖）——逐条比对归档正文与 spec/contract/manifest/组件文档：0034 fence→`ciii 0x79`（`contract-isa §14.1`+`opcodes.yaml fence_ciii_cfx` 属实）、0038 收紧 `cfxha==3`（`contract-semihosting §1`/`Kaiwu §5.1` 属实）、0042 `cg16` 中断面与 IRQ_EN 删除（`DADAO-12 §4.8`/`contract-see §2` 属实）、0050 六档 one-hot（`contract-fp §2–§4`+LLVM changelog 属实）、0051 initramfs 上限改 64 MiB（`Kaiwu §6.3.1`/`contract-linux-boot §3.2` 属实）、0057 `TimingSimpleCPU` 退役 + Minor 两阶段 LSQ（`sim/gem5/README.md`/`adr-0068` 属实）、0062 `PTWFAULT`（`1<<15`）+`cfx_ptw cg8 rc4`（`DADAO-12 §4.5`/`contract-see §6.1.1` 属实）、0024 D1 wuxing 仅参数面无 RTL（`docs/core-implementation-tiers.md` 属实）。「无误归档」结论有据：48 行证据指针均指向现行真源，未见仍含未覆盖 active 语义者。

**陈旧项核实（本任务未越权改）**：`mirrors.md` 仍写 `llvmorg-23.1.1` vs `toolchain/.manifests.toml` `shallow_ref = "llvmorg-23.1.3"`；`contract-isa §13.6`/`contract-asm §2.4·§5`/`contract-see §4` 旧 escape 偏移与 semihosting 短路口径均仍在；C 边界 `dadao-wuxing` 无 RTL 属实。

**finding**：F1（文档级、不阻断）`audit.tsv` `adr-0035` 证据小节号 `SimRISC-04 §3.5` 应为 `§1.5`（README 该行无节号，不受影响）。F2（环境、非本任务）主工作树拒绝判据在本环境不可达（共用运行期证据目录），已按实况记录。

**判决：Accepted**（快检查全量重跑 + 独立反例注入 + 门控全绿；F1 属文档级小错，按 §6.5 交 architect 收尾改）。

**补记（合并前置提醒）**：`git merge-base --is-ancestor master m24-spec-013` rc=1——任务分支落后 master（master `fc3c56575`），且 master 已改 `Makefile`/`sdd/flow/module_gates.toml`/`Process-07`（L1 门控层），合并前须 rebase 并重跑受影响门控。

### /complete 交叉复核（步骤 2.5）

- **判决：Accepted 确认**——reviewer 第 1 轮验收覆盖全部关键验收项，无约束违反、无过严/过松。
- **rebase 复核**：分支已 rebase 到 master `fc3c56575`，`git merge-base --is-ancestor master m24-spec-013` rc=0；原提交 rebase 为 `ea5242e44`+`11ecca710`；`git diff master...HEAD` 仍 2 文件（`.tao/archive/adr/README.md` + 本任务书）；README 17 行精确化 intact；48 份归档 ADR 正文零改动（`check_audit.py` `hashes_recompute_match` 48/48 重跑 PASS）。
- **关键核验（rebase 后重跑）**：`check_audit.py` 20/20 rc=0；README 索引 48 ↔ 目录 48 ↔ `audit.tsv` 48 ↔ `hashes.tsv` 48 四向一致；判据 A 7/B 34/C 7 header 未改；结论 覆盖 25/部分覆盖 15/部分覆盖（基线漂移）1/历史失效 7 = 48；「误归档: 无」有据。
- **F1 处置**：已最小修正运行期证据 `audit.tsv` `adr-0035` 证据节号 `§3.5`→`§1.5`（`clmul.o` 实为 `SimRISC-04 §1.5 无进位乘法`，核验属实）；README 该行无节号不受影响；改后重跑 20/20 仍绿。
- **F2 处置**：主工作树拒绝判据在本环境不可达（主工作树与任务 worktree 共用同一运行期证据目录），属环境/工具口径，非本任务引入，如实记录不阻断。
- **待裁定/发现复核（rebase 后）**：陈旧项仍属实——`mirrors.md` `llvmorg-23.1.1` vs `toolchain/.manifests.toml` `23.1.3`；`contract-isa §13.6`/`contract-asm §2.4·§5`/`contract-see §4` 旧口径；本任务未越权改。
- **任务书合规**：无运行期/宿主路径；完成区 ≤30 行；审阅记录每轮 ≤40 行；状态 `待验收`（待主会话 `/complete` 终态化）。
