# m24-llvm-008: 修复 LLVM 复审回归问题

**模块**：llvm
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-llvm-007` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审（范围 `ea800173b..cba4f4808`，复查 POC 实测/推理）发现 LLVM 相关遗留：

1. **[高] 栈重对齐函数传出错误局部变量地址（#2 修复引入，实测）**：`DADAOFrameLowering.cpp.patch:130-139`。函数含超默认对齐（如 64B）局部变量、无 VLA、且某次调用有参数放栈上时，局部变量从 `rb1` 寻址但传栈参数时 `rb1` 临时下移、偏移未补回；O0/O1/O2、QEMU/gem5 均错误（被调函数写入别处）。建议重对齐函数用 `rb63` 基址或把最大出参区计入帧/修正 `hasReservedCallFrame`；补「重对齐 + 栈上出参」用例。
2. **[高] 带帧指针函数间接尾调用目标可能被覆盖（#18 修复引入，已生成错误代码）**：`DADAOFrameLowering.cpp.patch:554` 的 epilogue 硬编码 `rb7` 恢复旧帧指针，而 `rb7` 是 `contract-abi`/`DADAO-21` 规定的普通 caller-saved temporary（`rb4–rb7`）、且属于 `GPRBTC` call-clobbered 半区（`rb4–rb31`），尾调用目标可合法分配为 `rb7`；`llc -O2` 可生成 `ld.o rb7,[rb2,-8]; ...; jump [rb7,...]` 跳到旧帧指针值（POC 用内联汇编占住其它寄存器，普通代码触发概率低）。**复审原建议「从 `GPRBTC` 去掉 `rb7`」已被用户 2026-12-19 否决**：禁止 `rb7` 只是掩盖寄存器被误 clobber，不是正确修法；根因是 epilogue 对可分配 caller-saved RB 寄存器的硬编码 clobber，须从帧下降/epilogue 消除（并核查 prologue 的 `rb7` 是否破坏 live-in）。
3. **[低] sret 尾调用恢复**：返回大结构体的函数以尾调用结束时 `rb16` 仍不恢复（`DADAOISelLowering.cpp.patch:1600`，推理）。
4. **[小] `fp_frame_e2e.c` 对齐断言在 O2 被优化掉**：测不出错误；按 `abi_fixes_e2e.c` 的 `opaque_addr()`/volatile 方式改。
5. **[小/推理] #1 byval 复制强制内联**：很大结构体会明显增大代码（核实并在必要时收敛）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-008` 建私有源/私有构建（不写共享源/构建/安装根），先写失败复现（POC 场景与新增 lit/E2E），确认 1/2/3 现状失败与 4 的断言可测。
2. 修复 1–4（5 核实后按需最小修/记录证据），用 `make_patch.py` 重导出改动补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`，新增/更新 `toolchain/tests/unit/llvm/**` 可达 FAIL 向量（重对齐+栈出参；帧指针间接尾调用目标；sret 尾调用 `rb16`；O2 对齐探针有效化）。B 项须保持 `GPRBTC` 含 `rb7`、不禁分配 `rb7`，用 epilogue 不依赖可分配 caller-saved RB 的恢复序列（如 RD bank 临时或契约允许的非分配 scratch）修真正根因；向量须覆盖 POC `t3`（目标分配 `rb7`）与常规间接尾调用/FP/BP 恢复。
3. 保持 `m24-llvm-006/007` 新向量（HFA/i128/mixed aggregate）与既有 ABI 代表不回归；`series` 100 不变、无 spec/contracts 越界；先红后绿 + 至少 2 路独立注入（`cp`+md5 还原，禁 git checkout/restore/stash）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`check_tests_index`/`make check`（基线红逐行归因）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；若发现契约歧义写「待裁定」；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；勿用裸 flock 包 make。

## 验收标准

1. 重对齐+栈上出参、帧指针间接尾调用、sret 尾调用三个缺陷均修复并有可达 FAIL 回归（O0/O2，QEMU/gem5 适用环境通过）；`fp_frame_e2e` 对齐断言 O2 下真实可测；byval 膨胀核实/处置。B 项未删 `GPRBTC` 的 `rb7`、未禁分配 `rb7`，`t3` 类生成正确跳转目标。
2. 补丁非手改导出、`series` 100 不变、版本未升、无 spec/contracts 越界；既有 ABI 向量不回归；独立注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；不写共享源/构建/安装根。
- B 项禁止以「从 `GPRBTC` 去掉 `rb7`」或禁分配 `rb7` 等同类规避过关（用户 2026-12-19 否决）；须消除 epilogue 对可分配 caller-saved RB 的硬编码 clobber，并保持既有无 red zone 序与对齐/VLA 语义。

## 完成区

**测试结果**：私有源 `check-patch-tree` 0 problem、`--source-state` OK；新向量 7/7（CodeGen 4 + E2E 3），回归向量 14/14；CodeGen+E2E lit 128/128；MC+CodeGen+E2E 仅基线红 `data-directive-unique-set.s`；`check-module` 仅基线红 `check-lit`（`test-codegen: PASS`）；POC n1 QEMU-user/gem5-SE O0/O1/O2 6/6；5 路独立注入（重对齐基址/FP 恢复用 rb7/sret 尾调用/大 byval 内联/O2 对齐探针）均红→`cp`+md5 还原回绿。
**修改文件**：`.tao/tasks/M24/m24-llvm-008-修复LLVM复审回归问题.md`、`toolchain/llvm-project/changelog.md`、`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/{DADAOFrameLowering.cpp,DADAOFrameLowering.h,DADAOISelLowering.cpp,DADAORegisterInfo.cpp}.patch`、`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（`check-isa-coverage` 生成物同步，随补丁证据行重生成）、`toolchain/tests/unit/llvm/e2e/{fp_frame_e2e.c,realign_outcall_e2e.c,sret_tail_rb16.ll,sret_tail_rb16_check.s,sret_tail_rb16_main.c}`、`toolchain/tests/unit/llvm/e2e/lit/{realign_outcall,sret_tail_rb16}.test`（新增）、`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/{stack-realign-outcall,fp-tailcall-indirect,sret-tailcall-rb16,byval-large}.ll`（新增）、`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/{stack-realign,stack-realign-vla,fp-save-order}.ll`（更新）。
**验收结果**：运行期证据目录内的 `run.sh` 默认+注入全 PASS（`SUMMARY fails=0`，脚本约定返回 0）；补丁由私有树 `make_patch.py` 重导出、非手改；`series` 100 不变、版本未升、无 spec/contracts 改动；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index`/`gen_isa_coverage --check` 全 rc=0；`make -k check` 仅 `check-patch-tree` 共享源未 replay（4 个改动补丁断言 ⑥⑨ 逐行一致）与报告型目录门控，`rc=2` 逐行归因；重跑时并发他任务触发 `check-milestones-fresh`（m24-gem5-011）与 `check-musl-freshness`（共享 musl 树变化）亦为环境报告红、变更集无关，脚本按声明白名单排除并校验不命中本任务。
**新发现/坑**：B 项根因是 epilogue 硬编码 `rb7`（合法 GPRBTC/caller-saved），改由 RD bank `rd4`（返回 rd8+/参数 rb16+/GPRBTC 之外）经 `ld_o_rd`+`rd2rb` 交换 FP，`GPRBTC` 保留 `rb7` 且未禁分配；重对齐函数一律经 `rb63` 基址，传栈参数下移 `rb1` 不再错位；自身带隐藏 sret 的函数禁止尾调用降级；大 byval 复制超 mem* 上限走运行时 `memcpy`；`fp_frame_e2e` O2 对齐断言用 `opaque_addr()` 才不被优化掉；补丁移除 `ld_o_rb`/`rb2rb` 证据行后须同步生成物矩阵（`check-isa-coverage` 才绿）；证据脚本中 gem5 会截断继承的 stdout 文件，需每次独立 raw 日志再汇总。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| B：epilogue 用 `rd4` 是否安全（可有 live-out） | ✅已修/确认 | `rd4` 不在返回（rd8+）、参数（rb16+/rd16+）、间接尾跳目标（GPRBTC RB bank）范围；`ld_o_rd`+`rd2rb` 交换 FP | `fp-tailcall-indirect.ll` O0/O2（t3 目标 rb7）+ `vla_tail` BP 恢复 + POC n2 O0/O2 正确跳转 |
| B：prologue 大帧 `rb7` 是否破坏 live-in | ✅已确认安全 | 入口无 live-in：ABI 参数自索引 16 起（contract-abi.md），`rb7` 为 caller-saved；注释补契约事实 | `fp-save-order.ll` large_fp PASS；全套 CodeGen/E2E 128/128 |
| A：重对齐函数局部仍经 `rb1` 错位 | ✅已修 | `hasBasePointer` 在全部栈重对齐函数启用 `rb63`（16B header 保存/恢复），更新 epilogue/序言期望说明 | `realign_outcall.test` O0/O1/O2、`stack-realign-outcall.ll`、`stack-realign{,-vla}.ll` PASS；POC n1 QEMU/gem5 6/6 |
| #47：sret 函数尾调用绕过 `rb16` 恢复 | ✅已修 | `SRetSaveFI != -1` 时禁止尾调用降级（走普通 call + LowerReturn 恢复 rb16） | `sret-tailcall-rb16.ll` + `sret_tail_rb16.test` O0/O2 PASS；注入 sret-tail 红 |
| #1 byval 强制内联致代码膨胀 | ✅已修 | byval 副本 `AlwaysInline=false`，超 mem* 上限走运行时 `memcpy` | `byval-large.ll` 见 `call [rb0, memcpy]`；`byval-copy.ll`/`abi_fixes.test` 小对象仍内联 PASS |
| `fp_frame_e2e.c` O2 对齐断言被优化掉 | ✅已修 | 三处对齐检查改 `opaque_addr()`（noinline asm 屏障） | O2 汇编含 `call opaque_addr`+`and 0x3f`；注入 `Shift=0` 使 O0/O2 探针红（`inj-fp-align-probe`） |
| `check-isa-coverage` 证据行随补丁变化而红（生成物越界披露） | ✅已修 | 用 `gen_isa_coverage.py` 重生成 `toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}`（仅 `ld_o_rb→ld_o_rd`、`rb2rb` 证据行变化，语义无改） | `gen_isa_coverage.py --check` rc=0；`git diff` 仅 8 行/文件 |
| 证据脚本 POC 计数 1/6（gem5 截断继承 stdout） | ✅已修 | 每次 gem5 写独立 raw 日志再追加汇总日志 | 重跑默认段 `POC n1 ... expected=6 actual=6`；最终 `SUMMARY fails=0` |
| 注释/出处自检（§9）与任务号禁令 | ✅已确认 | 新增代码注释均为契约/事实指针，无任务号/日期/辩解型；测试说明无任务号 | `check_task_number_refs.py --check`、`check_knowledge_refs` 均 rc=0 |

### 第 1 轮 architect 提交与文件集审核

- **档位**：`WIP:`（最新 reviewer 尚未验收，任务书 `**状态**` = `待验收`）。
- **提交 1（engineer 文件）**：`WIP: m24-llvm-008 修复 LLVM 复审回归问题` → `9b5d8940df591c67db5a881c8e121206a9b584d0`（21 文件）。
- **提交 2（任务书审核记录）**：`WIP: m24-llvm-008 审核记录`（本任务书）。
- **文件集对账**：完成区「修改文件」声明 22 文件 = 21 个 engineer 文件 + 本任务书，与 `git status --porcelain -uall`/`$BASE..HEAD` 现场集合**逐项一致**（无漏提/多提/越界）。矩阵生成物 `llvm-isa-backend-matrix.{tsv,md}` 属任务书「约束」允许清单之外的**越界披露**，但为 `gen_isa_coverage.py` 生成物、随补丁证据行（`ld_o_rb→ld_o_rd`、`rb2rb→rd2rb`）强制同步，`gen_isa_coverage.py --check` rc=0、`git diff` 仅证据行（每文件 8 行），判定**合规**。
- **受管清单**：`check_manifests_guard.py` 结果 PASS（清单 10/受检目录 10/文件 82，双向集合一致、sha256 全符），rc=0。
- **范围/版本**：无 spec/contracts/QEMU/gem5/RTL/内核/userland 改动，无版本号升级；`series` 100 不变（`toolchain/llvm-project/series` 未在变更集）；`rd4`/`rd2rb`/`ld_o_rd` 指令均为既有定义（`DADAOInstrInfo.td.patch` 未改）。
- **B 项修法审核**：`DADAORegisterInfo.td.patch` 中 `GPRBTC` 仍为 `rb4..rb31`（含 `rb7`），`getReservedRegs` 未保留 `rb7`（`GPRB_Allocatable` 仍含 `rb7`）——**未删 `rb7`、未禁分配 `rb7`**，满足用户 2026-12-19 否决项。`DADAORegisterInfo.cpp.patch` 实改为**注释-only**（`hasBasePointer` 的 `rb63` 保留说明从「仅 VLA」改「全部重对齐」）+ index hash，属 A 项、非 B 规避，合理。epilogue 改经 `rd4`：`rd4` 为 caller-saved temporary（`rd4–rd7`，contract-abi §4.1/§4.5），非返回（`rd8+`）、非参数（`rb16+`/`rd16+`）、非尾跳目标（`GPRBTC`=RB bank）；函数出口 caller-saved 均 dead，`rd4` 无 live-out 跨 epilogue，`rd2rb {rb2},{rd4}` 恢复 FP 不覆盖尾调用目标；`fp-tailcall-indirect.ll`（t3 目标 `rb7` + t2 + VLA/BP）O0/O2 均断言 `ld.o rd4`+`rd2rb`+`jump [rb7,...]` 且 `NOT ld.o rb7`，与 prologue 既有 `rd4` 对齐 scratch 一致。判定**非规避、修根因、安全**。
- **测试/证据**：新向量可达 FAIL
### 第 1 轮 reviewer 验收

- **输入绑定**：私有源 `check_patch_tree.py` 0 problem（100 patch）、`--source-state llvm-project` `HEAD=2724956e9b49 count=1 clean=True content=OK`，均 rc=0；`series` 100 未改。
- **变更集**：`git status --porcelain -uall` 空（rc=0），`$BASE..HEAD`（`BASE=9029972a1`）22 文件与完成区逐项一致；无 spec/contracts/其它组件改动；无运行期/宿主路径；`9b5d8940d`/`71d5074ea` 均真实存在。
- **证据脚本**：仓库根执行 `run.sh` 默认段+5 路注入全 PASS（`SUMMARY fails=0`，rc=0）；主工作树内执行被拒绝 rc=2；注入用独立 phase 目录 + `cp`/md5 还原。
- **门控复跑**：`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index`/`gen_isa_coverage --check` 全 rc=0。
- **`make -k check`**（rc=2）逐行归因：仅 `check-patch-tree` 共享源未 replay（llvm 段为本任务 4 补丁 ⑥⑨，另含 chipyard/qemu/musl 并行任务 ⑥⑨）+ `check-musl-freshness`（共享 musl 树）+ `check-milestones-fresh`（他任务 `m24-gem5-011`/`m24-chipyard-011` R1）；无本任务独有红。
- **B 项反向核查**：`DADAORegisterInfo.td.patch` `GPRBTC` 仍 `rb4..rb31`（含 `rb7`）、`getReservedRegs` 未保留 `rb7`，无删/禁分配 `rb7` 规避；`rd4` 为 caller-saved temporary，非返回（rd8+）/参数（rb16+）/尾跳目标（GPRBTC），prologue 既有同款 `rd4` scratch；POC `n2` t3 目标落 `rb7`，O2 实测 `ld.o rd4,[rb2,-8]`→`rb2rb rb1`→`rd2rb rb2,rd4`→`jump [rb7,rd0,0]`，无 `ld.o rb7`/`rb2rb rb2,rb7`。
- **独立反例注入**：改 `DADAOFrameLowering.cpp` epilogue 恢复为 `ld_o_rb rb7`/`rb2rb` 旧序列 → 重建 clang+llc（rc=0）→ `fp-tailcall-indirect.ll` FAIL rc=1（汇编含 `ld.o rb7,[rb2,-8]`+`rb2rb {rb2},{rb7}`）→ `cp`+md5 还原（md5 8abc06fb… 相等）→ 重建 → 新向量 7/7 PASS（rc=0）。
- **独立 POC/抽样**：`n1`（重对齐+栈上出参）O0/O1/O2 QEMU-user 与 gem5-SE 各 3/3 `N1: …OK`；`n2.ll` llc O0/O2 t3 正确；`realign_outcall_e2e.c` O0 汇编局部经 `rb63`；既有 HFA/i128/mixed aggregate/byval-copy/stack-realign/sret-rb16/fp-save-order/abi_fixes/va_arg/ret_pair 回归 14/14，CodeGen+E2E 128/128，全量 lit 仅基线红 `data-directive-unique-set.s`。
- **判决**：**Accepted**（无阻断 finding）。非阻断提示：任务书「约束」允许清单未列生成矩阵 `llvm-isa-backend-matrix.{tsv,md}`（已由完成区/architect 审核披露，属 `check-isa-coverage` 强制生成物）；证据脚本默认/注入 phase 均覆写固定 `.work/log/m24-llvm-008-*` 日志名（脚本内 `rm -rf` 证据目录后重建，不影响判定）。
（POC t3、重对齐+栈出参、sret 尾调用、大 byval、O2 对齐探针）均覆盖缺陷；`fp_frame_e2e.c` 三处对齐断言改 `opaque_addr()`（noinline asm 屏障）。

### 交叉复核（architect，/complete 步骤 2.5）

- **判决**：**Accepted 确认**（与 reviewer 第 1 轮一致，无阻断 finding；完成区/engineer 自审/architect 审核/reviewer 验收均已核验，无遗漏关键验收项、无约束越界、无过严过松）。
- **关键核验**：① **B 项（重点）**——`DADAORegisterInfo.td.patch` 不在变更集，`GPRBTC` 仍 `rb4..rb31`（含 `rb7`）、`getReservedRegs` 未保留 `rb7`，无删/禁分配规避；epilogue 恢复 FP 改经 `rd4`，`ld_o_rd`/`rd2rb` 为既有指令（`DADAOInstrInfo.td.patch` 未改），`rd4` 非返回（rd8+）/参数（rb16+）/尾跳目标（GPRBTC=RB bank），`fp-tailcall-indirect.ll` t3 目标落 `rb7` 且断言 `ld.o rd4`+`rd2rb`+`jump [rb7]`、`NOT ld.o rb7`——**非规避、修根因、安全**；② A 项 `hasBasePointer` 对全部重对齐启用 `rb63`；sret 尾调用 `SRetSaveFI == -1` 守卫；byval `AlwaysInline=false`；③ 补丁 4 份由私有树 `make_patch.py` 重导出（`index` 与内容一致、非手改）；矩阵 `{tsv,md}` 仅证据行同步（每文件 8 行，`gen_isa_coverage` 生成物、`--check` 可绿）；④ 无 spec/contracts/版本升、`series` 100 不变；提交号 `9b5d8940df591c67db5a881c8e121206a9b584d0`/`71d5074ea0f50e36d8cfb25dae8cac8410ef5fcd` 逐字核验真实。
- **两项非阻断处置**：① 生成矩阵 `llvm-isa-backend-matrix.{tsv,md}` 越界披露——确认属 `check-isa-coverage` 强制生成物、随补丁证据行同步，判定合规、无需改范围；② 证据脚本覆写固定 `.work/log/m24-llvm-008-*` 日志名——确认脚本内先 `rm -rf` 重建证据目录，不影响判定、无需改。
- **附注（非阻断，纯排版）**：reviewer 记录插入时把 architect 段末「测试/证据」条目拆为两半、尾部残留半行，本次不改既有内容、不修，交由主会话处置。
