# m24-llvm-006: 核对 HFA/i128 与 sret 返回 ABI 契约一致性

**模块**：llvm
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-llvm-003/004/005` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：2–3 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m24-llvm-004` reviewer 验收时记录了一条非阻断观察（先于该任务存在）：「返回 HFA 聚合（如 2-double）或 `i128` 的函数目前未把值写入 sret 指针，而是从 `rb8`/`rf8` 返回。建议另立任务核对。」用户裁定立本任务对照 `contract-abi` 核对返回 ABI 并闭环。

当前契约口径（`sdd/contracts/contract-abi.md` §4.4/§6.1/§6.3/§6.4、`sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` §3.4.1/§3.4.3）：
- 标量返回：整数 `rd8`、指针 `rb8`、浮点 `rf8`；`i128`/`u128` 经 `rd8`/`rd9`（高半 `rd8`、低半 `rd9`）；binary128 经 `rf8`/`rf9`。
- 聚合返回：按声明顺序各 bank 自 8 递增，每 bank 上限 K=8；超容量或无法承载才用 hidden sret 指针经 `rb16`（返回时 `rb16` 仍保存该地址）。
- HFA 传参经 RF bank 每叶子 1 槽（≤8 槽位/64B）；>64B 聚合走间接指针。

当前实现线索（须以实测为准，不得凭代码推断下结论）：
- Clang `toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch` 的 `classifyReturnType`：聚合 `≤MaxAggregateBits(512)` 返回 direct，>64B 才 `getNaturalAlignIndirect`（sret）；`i128` 落到 `DefaultABIInfo::classifyReturnType`。
- LLVM `DADAOISelLowering.cpp.patch` 的 `CanLowerReturn` 按每 bank 8 槽位统计并降级 sret；`RetCC_DADAO` 将 f64/f32→`rf8..rf15`、指针→`rb8..rb15`、i64→`rd8..rd15`、f128→`rf8/rf9`、i128→`rd8/rd9`。

## 目标 / 范围

1. 最小复现与取证：在 `sdd/flow/private_source.sh llvm-project m24-llvm-006` 私有源/私有构建（不写共享源/构建/安装根）用 Clang/llc/QEMU 覆盖：
   - C 函数返回 HFA：2×double、4×float、8 叶子（如 8×double=64B）、超 8 叶子/超 64B（9×double 或 9×float 等）；
   - `__int128` / `unsigned __int128` 返回（单独与和普通返回值混合边界按需）；
   - 显式 `sret` IR 函数与调用者（ptr sret 隐藏参数）。
   导出前端 IR（`-emit-llvm`）与 `llc` 汇编，并做 O0/O2 调用者/被调者端到端运行（用已有 QEMU/链接路径或最小探针），核对 sret 指针是否按契约使用、返回值寄存器是否与契约及 caller 一致。逐条对照 `contract-abi` 与 `DADAO-21` 条款，区分「真 ABI 缺陷（IR 有 sret/应 sret 但后端不写 sret 或 caller/callee 不一致）」与「按契约本应寄存器返回（观察描述不成立/需补测试锁定口径）」。
2. 若判定为真缺陷：在私有源修复 Clang/后端，用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`，新增/更新 `toolchain/tests/unit/llvm/**` 可达 FAIL 向量（lit/CodeGen/E2E，覆盖 sret 写回与 `rb16` 保持、HFA/i128 返回寄存器及边界），先红后绿并做注入（`cp`+md5 还原，禁 git checkout/restore/stash）。不改 spec/contracts；若发现契约本身语义空缺/冲突，按 `AGENTS.md` 记录「待裁定」停在该项，不自改 spec 或升版本号。
3. 若判定非缺陷（与契约一致）：补充契约对照测试/记录锁定该口径（在 `toolchain/tests/unit/llvm/**` 增加必要向量或现有测试覆盖），并在完成区写明逐项取证结论与条款映射（不得只写推断）。
4. 门控与证据：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致（未改补丁时确认不变）；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 验收标准

1. 对 HFA/i128/sret 返回给出可复现的 IR/汇编/O0/O2 运行证据，逐条对照 `contract-abi` 与 `DADAO-21` 条款判定是否缺陷，无未证推断。
2. 若为缺陷：修复实现+补丁非手改导出+新增可达 FAIL 向量+注入还原证明；若为非缺陷：补充契约对照回归/记录并说明观察不成立或已锁定口径。
3. 门控通过或既有基线红逐行归因；证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、变更集仅声明文件；不升版本号、不 commit/push。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要测试与清单）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。
- 不写共享源/构建/安装根；若确需共享重装，由主会话后续处理。

## 完成区

**测试结果**：新增 lit 2/2 通过（`abi-return-hfa-i128.ll`、`abi_return_hfa_i128.test`）；CodeGen+E2E 兼容集 120/120；完整 check-lit 216/217（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`）；`check-module COMPONENT=llvm` 仅同一条基线红（test-codegen PASS、check-instrinfo 0 errors、cfx-alias-table rc=0）；运行期证据目录内的 `run.sh` 默认段+3 路独立注入全 PASS（`SUMMARY fails=0`，rc=0），3 路均突变生效→重建→对应向量红 rc=1→`cp`+md5 还原→重建→回绿；主工作树执行 rc=2。`make -k check` 其余全 PASS，仅 2 项既有基线红：`check-milestones-fresh` R1（并行任务 `m24-infra-028` 有 worktree 未入台账）、`check-temp-dirs`（他任务陈旧临时目录 1 项），均与本任务变更无关。
**修改文件**：`toolchain/llvm-project/changelog.md`（追加核对记录；补丁/`series` 100 未改）；`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/abi-return-hfa-i128.ll`、`toolchain/tests/unit/llvm/e2e/{abi_return_hfa_i128.c,abi_return_hfa_i128_probe.s,abi_return_sret_explicit.ll}`、`toolchain/tests/unit/llvm/e2e/lit/abi_return_hfa_i128.test`；本任务书（7 项）。
**验收结果**：判定**非缺陷（与契约一致）**，逐项映射：① HFA 2×double/4×float/8×double/8×float 返回（≤8 叶子/≤64B）→ 前端 IR direct、`llc` `RET_PSEUDO implicit $rf8..$rf15`、O0/O2 调用者/被调者与汇编探针校验 `rf8..` → 吻合 `contract-abi.md` §6.1（聚合按声明顺序每 bank 自 8 递增、K=8）与 `DADAO-21` §3.4.1/§3.4.3；本不应写 sret，原观察不成立。② 9×float（36B，9 叶子 > K=8）与 9×double（72B > 64B）→ `CanLowerReturn`/Clang 落隐藏 sret `rb16`，`RET_PSEUDO implicit $rb16`、写回结果内存、返回后 `rb16` 仍保存地址、后续地址参数 `rb17`/`rb18`，O0/O2 探针与自检通过。③ `__int128`/`unsigned __int128` → IR direct、返回 `rd8`（高）/`rd9`（低），含 64 位半字进位用例 O0/O2 通过 → 吻合 §4.4/§6.3/`DADAO-21` §3.4.1，未用 sret 与契约一致（观察中 `rb8` 表述不成立）。④ 显式 `sret` IR（`sret_h2`/`sret_i128`/`sret_clobber`，体内调用覆盖 `rb16`）→ 写回 sret 内存且返回 `rb16` 保持，O0/O2 通过。⑤ HFA/i128/sret 范围契约无冲突/空缺，无待裁定。注入：HFA 强制 indirect→IR 检查红；i128 偶/奇槽互换→寄存器序列与运行探针红；禁用 sret `rb16` 重载→sret 检查红；还原回绿；私有源根 `check-patch-tree` 0 problem（14 patch set / 553 patches OK）、`--source-state` `content=OK clean=True count=1`；门控 `check_component_changelog`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_index_blobs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index` 全 rc=0；变更集=未提交∪`$BASE..HEAD` 仅声明文件（任务书更新前 6 项、更新后 7 项）。
**新发现/坑**：① 9×float（36B ≤64B）非 HFA 但前端 IR 为 direct，后端 `CanLowerReturn` 按每 bank K=8 降级 sret（机器 ABI 为 sret），测试已锁定该口径；② 返回 HFA ≤8 叶子与 i128/u128 均属寄存器返回，评审观察把它当成应走 sret 是误读，i128 实际返 `rd8`/`rd9` 而非 `rb8`；③ 私有构建需同时 `build-mc` 与 `build-lld` 才能 `install-host-private`。
**遗留问题**：无实现缺陷、无需补丁改动；`make -k check` 的 2 项既有基线红（并行任务台账与别任务临时目录）不属本任务范围。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：新增 5 个测试文件、`changelog.md` 追加、运行期证据目录内的 `run.sh` 与私有源导出状态（补丁/`series` 未改）；逐条按 `AGENTS.md` §9 复查注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 原观察称 HFA(2-double)/i128 未写 sret 而是 `rb8`/`rf8` 返回 | ✅已核（非缺陷，口径） | 不改实现；按契约补 IR/汇编/O0/O2 契约对照向量锁定寄存器返回口径 | `contract-abi.md` §6.1/§6.3 与 `DADAO-21` §3.4.1/§3.4.3；`llc` `RET_PSEUDO implicit $rf8..$rf15`/`$rd8,$rd9`；O0/O2 lit 通过；`i128` 实为 `rd8/rd9` |
| 9×float 36B ≤64B 非 HFA，前端 IR direct 但机器 ABI 需 sret | ✅已核 | 新增 `F9` C 用例、IR/汇编/Runtime 探针与 `abi-return-hfa-i128.ll` sret 断言 | `llc` `RET_PSEUDO implicit $rb16`；`probe_check_f9` O0/O2 校验 sret 内存与 `rb16` 保持 |
| 显式 sret 写回/`rb16` 保持/后续地址参数 `rb17+` 覆盖不足 | ✅已修 | 新增 `abi_return_sret_explicit.ll`（含体内调用覆盖 `rb16` 的 `sret_clobber`）、汇编探针与 CodeGen ASM 检查 | O0/O2 lit 通过；注入禁用 `rb16` 重载后 sret 向量变红，还原回绿 |
| 注入可达 FAIL 仅覆盖单轴 | ✅已修 | 证据脚本设 3 路独立注入（HFA direct 返回、i128 偶/奇配对、sret `rb16` 重载），各自独立 phase 目录与 `cp`+md5 还原 | 运行期证据目录内的 `run.sh` `SUMMARY fails=0`；3 路 lit rc=1 红→还原重建 rc=0 绿 |
| 注释/测试含任务号、日期、辩解句或运行时路径 | ✅已核 | 新增注释仅契约指针/事实；任务号仅入 `changelog.md` 审计条与任务书 | `check_task_number_refs --check`/`check_milestone_residue --check`/`check_knowledge_refs` rc=0；`make -k check` 无本任务相关红项 |

判决：非缺陷结论有 IR/汇编/O0/O2 运行与注入证据；测试与门控全绿（除 2 项既有基线红），状态置 `待验收`；无待裁定项。

### 第 1 轮 architect 提交 + 文件集审核

**档位**：`WIP`（状态 `待验收`，reviewer 尚未验收）。

**文件集对账**：`git status --porcelain -uall` 变更集 = 7 文件，与完成区「修改文件」7 项逐一对账一致，无漏提/多提/越界；补丁/`series` 未改（`git diff $BASE..HEAD -- toolchain/llvm-project/patches toolchain/llvm-project/series` 为空）；无 spec/contracts 改动、无版本号升级；受管清单 `toolchain/.manifests.toml` 为 metadata-only（component 注册，files 登记 0），`check_manifests_guard.py` PASS rc=0，无需改清单。

**非缺陷证据完整性**：完成区「验收结果」5 项逐条给出 IR/汇编/O0/O2 运行证据 + 契约条款映射（contract-abi.md §6.1/§4.4/§6.3、DADAO-21 §3.4.1/§3.4.3），非推断；3 路注入（HFA 强制 indirect / i128 偶奇槽互换 / 禁用 sret `rb16` 重载）均红后回绿，主工作树执行 rc=2。

**注释纪律**：新增测试文件注释仅契约指针/事实，无任务号/日期/辩解句；任务号仅出现在 `changelog.md` 审计条与任务书（§9 允许）；`check_task_number_refs --check` rc=0。

**提交**：① `3824a80a4836aa4bacce0e553433c3af5c509be0`（engineer 文件 6 项：changelog + 5 测试）；② 本审阅记录（任务书）。

**finding 处置**：engineer 自审 6 条 finding 均已核/已修并复验，无未处置项。

### 第 1 轮 reviewer 验收

**重跑记录（真实命令/退出码）**：
- 私有源输入绑定：`DADAO_SOURCE_ROOT=<私有源> python3 sdd/flow/check_patch_tree.py --source-state llvm-project` → rc=0，`OK HEAD=e1f52e3358ac count=1 clean=True expected=1 content=OK`；`.../check_patch_tree.py` → rc=0，`14 patch set(s), 553 patches OK`。
- 新向量：`DADAO_INSTALL_ROOT=<私有安装根> llvm-lit <新 2 向量> -v` → rc=0，`Passed: 2 (100.00%)`。
- 独立编译/反汇编/QEMU：`clang -target dadao-unknown-elf -nostdlib -O0 -S -emit-llvm my_abi.c` rc=0；IR 见 hfa2/f4/hfa8/f9 直接、hfa9 sret、i128/u128 直接；`llc` 汇编见 `RET_PSEUDO implicit $rf8..$rf15`/`$rd8,$rd9`/`$rb16`；`ld.lld` rc=0；`qemu ... my_abi.O0/O2.elf` rc=0/0。显式 sret IR 调用者 O0/O2 rc=0/0，汇编见 `rd2rb {rb16},{rd4}` 恢复。
- 运行期证据目录内 `run.sh` 默认段+3 路注入 → rc=0，`SUMMARY fails=0`；主工作树执行 rc=2（`run.sh: refusing to run in the main worktree`）。
- 独立反例注入（K=8 容量轴：`CanLowerReturn` `>8`→`>7`）→ 重建→新 2 向量 lit rc=1（2 failed）→ `cp`+md5 还原（md5 回到 52e6e7…）→ 重建→ rc=0；私有源 `status` clean、`--source-state` OK。
- 门控：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_component_changelog`/`check_index_blobs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index` 全 rc=0；`make -k check` rc=2 仅 2 项既有基线红（`check-milestones-fresh` R1：m24-infra-029 有 worktree 未入台账；`check-temp-dirs`：他任务陈旧临时目录 1 项），与本任务变更无关。
**契约对照**：HFA 2d/4f/8d/8f（≤8 叶子/≤64B）→ IR direct、`rf8..rf15`、O0/O2 通过，吻合 contract-abi §6.1 与 DADAO-21 §3.4.1/§3.4.3，原观察不成立；9×float（36B，9 叶子 >K=8）→ 前端 IR direct、后端 `CanLowerReturn` 降 sret `rb16`、`RET_PSEUDO implicit $rb16`、写回且 `rb16` 保持、后续地址参数 `rb17`/`rb18`，吻合 §6.1/§6.4；9×double（72B >64B）→ Clang sret `rb16`，吻合；`__int128`/`u128` → IR direct、`rd8` 高/`rd9` 低、64 位进位用例 O0/O2 通过，吻合 §4.4/§6.3/§3.4.1；显式 sret IR（含体内调用覆盖 `rb16`）→ 写回且 `rb16` 保持，吻合 §6.1。
**finding（非阻断）**：独立用共享安装根 clang 编译 `struct { double a[4]; long b[4]; void *c[4]; }`（96B，每 bank 4 槽 ≤K=8）→ 前端 IR sret、汇编走 `rb16` sret（前端 `MaxAggregateBits=64B` 总阈值）。按 §6.1「每 bank 至多 8」口径该聚合应可用寄存器返回，存在契约/实现口径差；caller/callee 一致、非 ABI 错配，且超出本任务 HFA/i128/sret 范围。建议架构师裁定是否另立任务；完成区「契约无冲突/空缺」表述偏宽，建议收窄为「HFA/i128/sret 范围无冲突」。
**约束核验**：变更集 = 未提交 ∪ `$BASE..HEAD` = 7 文件，与完成区「修改文件」逐一对账一致；补丁/`series` 100 未改；无 spec/contracts/版本号改动；无 commit/push；任务书无运行期/宿主路径；新测试文件无任务号/日期/宿主路径；私有源干净。
**判决**：Accepted（本任务 HFA/i128/sret 非缺陷结论成立；上述混合聚合口径差为非阻断 finding，供架构师终审）。

### 第 1 轮交叉复核（architect）

**复核判决**：确认 reviewer **Accepted** 成立。关键核验重查一致：① 私有源输入绑定——`check_patch_tree.py` 14 patch set / 553 patches OK、`--source-state` `content=OK clean=True count=1`；② HFA（2d/4f/8d/8f，≤8 叶子/≤64B）direct 落 `rf8..rf15`、9×float（9 叶子 >K=8）与 9×double（72B>64B）落 `rb16` sret 写回且 `rb16` 保持、后续地址参数 `rb17`/`rb18`，逐条吻合 `contract-abi.md` §6.1/§6.4 与 `DADAO-21` §3.4.1/§3.4.3；i128/u128 返 `rd8`/`rd9` 吻合 §4.4/§6.3；显式 sret（含体内调用覆盖 `rb16` 的 `sret_clobber`）写回且 `rb16` 保持。新增向量非恒真（`RET_PSEUDO implicit`/IR sret 形状 FileCheck 均有可达 FAIL，K=8 独立注入 `>8`→`>7` 红后 `cp`+md5 还原回绿）；补丁/`series` 100 未变；无 spec/contracts/版本升；受管清单 metadata-only（files 登记 0）无需改；提交号 `3824a80a…` 逐字核对存在。

**非阻断 finding 处置（混合聚合 96B 口径差）**：reviewer 观察成立——`struct { double a[4]; long b[4]; void *c[4]; }`（96B，每 bank 4 槽 ≤K=8）被前端 `MaxAggregateBits=64B` 总阈值降 sret，而 §6.1/§3.4.3「每 bank 至多 8」口径本应可寄存器返回；属「通用聚合返回总大小阈值 vs 每 bank K=8」口径差，caller/callee 一致、非 ABI 错配、超本任务 HFA/i128/sret 范围。完成区「契约无冲突/空缺」已最小收窄为「HFA/i128/sret 范围契约无冲突/空缺」，不改实现/测试/既有事实。后续建议：由主会话裁定是否另立任务核对「通用聚合返回容量口径」或登记 discussing，不在本任务内扩范围。
