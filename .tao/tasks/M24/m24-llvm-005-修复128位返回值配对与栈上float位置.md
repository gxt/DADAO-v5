# m24-llvm-005: 修复 128 位返回值配对与栈上 float 位置

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-spec-007`、`m24-llvm-004`（栈上 float 口径与同组件串行前序；返回配对部分按既有 ABI 直接修）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #48（低，拆为两条独立缺陷；用户 2026-12-18 裁定：128 位返回值配对按 ABI 修复；栈上 float 位置选 A）：

1. **128 位返回值偶/奇配对**（`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`）：`retDADAOEvenPair()`（patch 行 201–213）对 f128/i128 每个半字分别 `State.AllocateReg(Regs)`，没有偶号起点/整组配对语义；`CanLowerReturn()`（约 895–925）只按半字计数，未计入偶号配对/跳槽。规范 `DADAO-21` §3.2.2 / §3.4.1 已明确 16 字节返回值必须从偶号槽起配对（奇号槽跳过，无完整偶/奇对则整值转 `sret` 不拆半）。现状如返回 `{i64, __int128}` 时首个 i64 占 `rd8`，随后 i128 会错误用 `rd9`+`rd10`（应为 `rd10`+`rd11`）；`{double, __float128}` 同理应在 `rf10`+`rf11` 而非 `rf9`+`rf10`。须按 ABI 修复（无需改 spec）并覆盖多返回值、奇偶边界及 sret 降级。
2. **栈上 float 位置（用户裁定选 A）**：`DADAO-21` 经 `m24-spec-007` 明确栈上 `float` 右对齐到 8 字节 slot 的 bytes 4..7（bytes 0..3 填充未规定），与 RF 保存区（大端 `stm.o` 低 32 位落 bytes 4..7）一致。现状：`LowerCall`（patch 行 1674 起栈参数 store，约 1696–1710）把展开的 stack `f32` 写 `SP+offset`（bytes 0..3）；`LowerFormalArguments`（约 1232–1240）从 `SP+offset` 读；clang `DADAO.cpp.patch` `scalarFromSlot`（约 380–393）寄存器保存区用 +4 而栈路径用 slot start；`emitHFATemp`（约 521–535）同样栈路径 +0、寄存器路径 +4。须统一按 A（栈路径也 +4）修复，覆盖命名栈溢出 f32、HFA float 叶子栈槽、`va_arg` 栈路径，不改 C 默认提升 `float→double`。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-005` 建私有源树（基于含 `m24-llvm-002/003/004` 的同组件分支/源码；先读 `m24-spec-007` 合入后的 `DADAO-21`/`contract-abi` 口径）。
2. 先写/跑能失败测试确认两项缺陷：返回配对用 llc/lit 构造 `{i64,i128}`、`{double,fp128}` 等奇数前置多返回与边界；栈上 float 用 llc/lit 与 E2E 运行期（RF 16 槽耗尽后 f32 落栈、HFA float 栈叶、va_arg/HFA 栈路径）检查 bytes 4..7 位置及与手写汇编/独立 oracle 一致。
3. 修改 `DADAOISelLowering.cpp`（`retDADAOEvenPair`/`CanLowerReturn`/`LowerCall`/`LowerFormalArguments` 等）与 `clang/lib/CodeGen/Targets/DADAO.cpp`（`scalarFromSlot`/`emitHFATemp` 栈路径），用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md`、必要 lit/E2E 测试（受管清单如需要同批登记）。
4. 私有构建/安装根验证：返回配对按 ABI 输出偶号起高/低半并正确 sret 降级；栈 f32 全路径 bytes 4..7；跑受影响 CodeGen/E2E lit、既有 f128/i128/varargs/HFA 回归与 `check-module` 可执行项。
5. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：两项各至少 1 路（共 ≥2 路）撤修复后对应测试红，还原重建回绿。
6. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集=未提交∪`$BASE..HEAD` 仅声明文件。
7. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源树/构建树/安装根；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：修复前 4 个新增向量均红（`ret-pair.ll`、`stack-f32-layout.ll`、`ret_pair_abi.test` rc=12、`stack_f32_abi.test` rc=11）；修复后新增 4/4 通过，CodeGen+E2E 兼容 lit 全过，完整 check-lit 214/215（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`）；`check-module COMPONENT=llvm` 仅同一条 check-lit 基线红，test-codegen PASS、check-instrinfo 0 errors。
**修改文件**：`toolchain/llvm-project/patches/{clang/lib/CodeGen/Targets/DADAO.cpp,llvm/lib/Target/DADAO/DADAOISelLowering.cpp}.patch`（私有源 `make_patch` 导出，series 100 未变）；`toolchain/llvm-project/changelog.md`；`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/{ret-pair.ll,stack-f32-layout.ll}`；`toolchain/tests/unit/llvm/e2e/{ret_pair_abi.c,ret_pair_abi_probe.s,ret_pair_sret.ll,stack_f32_abi.c,stack_f32_abi_probe.s}`；`toolchain/tests/unit/llvm/e2e/lit/{ret_pair_abi.test,stack_f32_abi.test}`；本任务书。
**验收结果**：
- 修复：① `DADAOISelLowering` 返回配对自偶号起整组、奇号跳槽且不回填，无完整偶/奇对经 `CanLowerReturn` 整值降级 `sret`；CodeGen lit 验证 `{i64,i128}`→rd8+rd10/rd11、`{double,fp128}`→rf8+rf10/11、`{i64,i128,i64}`→rd8+rd10/11+rd12、5/6/7 标量边界与 sret 降级；E2E 手写汇编探针 + IR sret 降级 O0/O2 运行通过。② 栈上 float 后端 store/load 与 Clang `scalarFromSlot`/`emitHFATemp` 均取槽 bytes 4..7；CodeGen lit 与手写汇编探针覆盖命名栈溢出 f32、HFA float 栈叶、HFA `va_arg` 栈路径（bytes0..3 放垃圾），O0/O2 运行通过。
- 证据脚本：运行期证据目录内的 `run.sh` 默认段 + 三路独立注入段全部 PASS（`SUMMARY fails=0`，rc=0）；三路均突变生效→重建→对应向量红→`cp`+md5 还原→重建→回绿；主工作树执行 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明文件。
- 门控：私有源根 `check-patch-tree` 0 problem（14 patch set / 553 patches）、`--source-state llvm-project` content=OK clean=True count=1；`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index` 全部 rc=0。
- `make check` rc=2 停在 `check-patch-tree` 6 problems（llvm-project 4 = 本任务 2 补丁共享源未 replay；linux 2 = 并发任务）；`make -k check` 其余红项：`check-isa-coverage` 2 项（既有 `DADAORegisterInfo`/`DADAOFrameLowering` 证据行号滞后于 m24-llvm-002/003 补丁）、`check-cfx-aliases` 1 项（`DADAO-12:465` vs `464`）、`check-milestones-fresh` R1（`m24-linux-005` 并发 worktree 未入进行中）、`check-run-artifacts` 3 个非法名（`m24-llvm-004-review-*` 遗留）、`check-temp-dirs` 5 项（其他任务陈旧临时目录）；其余 L1 门控 PASS。
**新发现/坑**：① `CCAssignToReg` 分配首个空闲返回槽，配对跳槽后必须把被跳过的奇号槽标记已分配，否则后续标量返回会回填奇号槽；② Clang `va_arg(ap,float)` 被前端 `-Werror,-Wvarargs` 直接拒（C 提升 UB），故 `scalarFromSlot` 栈路径以 HFA `va_arg`/代码一致性覆盖，运行期以 HFA 探针验证；③ `install-host-private` 会把私有安装根的 `tests` 重建为指向共享根的 symlink，私有 lit 前须替换为私有目录并重建 bootrom，避免写共享根。
**遗留问题**：合并时主会话需 `replay_source.sh llvm-project` 并刷新共享安装根，消解共享源 `check-patch-tree` llvm 4 problems；既有基线红（isa-coverage 行号、cfx-aliases 行号、milestones-fresh m24-linux-005、run-artifacts m24-llvm-004 遗留、temp-dirs）不在本任务范围；私有源/构建/安装根留供复核重跑运行期证据目录内的 `run.sh`。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：2 份私有源导出补丁、`changelog.md`、`ret-pair.ll`/`stack-f32-layout.ll`、2 个 E2E C/汇编/IR 向量与 lit、运行期证据脚本；逐项按 `AGENTS.md` §9 复查注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 配对返回跳过奇号槽后，标量返回的 `CCAssignToReg` 可能回填该槽（`{i64,i128,i64}` 会错用 rd9） | ✅已修 | `retDADAOEvenPair` 在选定偶号对后把更早未分配槽标记已分配；`CanLowerReturn` 同步按跳槽计数 | `ret-pair.ll` 断言 `rd8,rd10,rd11,rd12`；三路注入红→还原绿 |
| `CanLowerReturn` 仅按半字计数，未体现偶/奇配对与整值 sret 降级 | ✅已修 | 按 bank 模拟偶号起点、奇号跳槽与 8 槽上限，无完整对返回 false | `boundary_odd_skip`/`boundary_even`/`boundary_no_pair_sret` 与 E2E IR sret 用例通过 |
| 栈上 float 后端 store/load 偏移与 Clang 两处 va_arg 栈路径未统一 | ✅已修 | `LowerCall`/`LowerFormalArguments` 按槽+4；Clang `scalarFromSlot`/`emitHFATemp` 统一 bytes 4..7 并移除路径分支 | CodeGen lit + E2E 手写汇编探针 O0/O2 通过；stack_backend/stack_clang 两路注入红→绿 |
| E2E 返回探针跨调用复用 rd4..rd6 作期望常量，被 C 被调方覆盖导致假失败 | ✅已修 | `check_ret_f64_f128` 在 call 后重载期望常量再比较 | `ret_pair_abi.test` O0/O2 通过；ret_even 注入必红 |
| 新增注释/测试出现 `§` 数字，违反 `AGENTS.md` §9 规范指针口径 | ✅已修 | 新增处统一写契约名 `DADAO-21`，去掉 `§` 数字 | 私有源重新导出；注入/门控与证据脚本复核通过 |
| 私有安装根 `tests` 为共享软链，lit 输出/bootrom 会落入共享根 | ✅已修 | 证据脚本 `ensure_private_tests` 在安装后替换软链并重建私有 bootrom | 运行期日志路径均在私有安装根；证据脚本 rc=0；共享安装根前后 md5 不变 |

判决：全部 finding 已修并复验；默认段+三路注入全绿，状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

档位：`WIP`（状态 `待验收`，reviewer 尚未验收，按 `.opencode/agents/architect.md` 用 WIP 前缀）。

文件集对账（显式 staging，禁 `git add -A`）：
- 变更集 = `git status --porcelain -uall` 的 13 项，与完成区「修改文件」逐项一致：2 份补丁、`changelog.md`、2 个 CodeGen lit、5 个 e2e 源/探针（`.c`/`.s`/`.ll`）、2 个 e2e lit、本任务书；无漏提/多提/越界。
- 范围：全部落在 `toolchain/` 与本任务书；无 `sdd/spec`/`contracts`/QEMU/gem5/RTL/kernel/userland 越界。
- `series`：`toolchain/llvm-project/series` 100 行、`git diff $BASE` 为空（未变）。
- 补丁非手改：两 `.patch` 均为 make_patch.py 全文件新增（`new file mode 100644`）格式，index/行数（3273→3312、600→594）随重导出同步更新，无手写 hunk 头；`check-task-number-refs --check` PASS。
- 受管清单：`python3 sdd/flow/check_manifests_guard.py` PASS（rc=0）；`toolchain/.manifests.toml` recursive=False 只登记 component，新测试文件无需逐文件登记。

提交：
- 首个提交（engineer 文件，12 项）`WIP: m24-llvm-005 修复 128 位返回值配对与栈上 float 位置`，hash `588cd8af57ff0e547492e6ca01f13823394cee96`。
- 本任务书单独提交：`e44b25c5aafd91d8702611b90676428607bfc04f`（见下）。

### 第 1 轮 reviewer 验收

**重跑记录**（在仓库根执行运行期证据目录内的 `run.sh`）：
- 主工作树执行 `run.sh`：rc=2（`refusing to run in the main worktree`）。
- 默认+三路注入 clean 重跑：`run.sh` rc=0、`SUMMARY fails=0`；新增 4 向量全绿，compat CodeGen+E2E lit rc=0，完整 check-lit 214/215（仅基线红 `DADAO-MC :: data-directive-unique-set.s`），`make check-module COMPONENT=llvm` rc=2（仅同一基线红；test-codegen PASS、check-instrinfo 0 errors）；三路注入红→还原绿全 PASS。
- 独立注入（reviewer）：私有源 `CanLowerReturn` 的 sret 降级判据 `Start + 2 > 8` 改 `>10`，重建私有 llc/clang 后默认段新增 lit rc=1、完整 check-lit 失败集新增 `ret-pair.ll`+`ret_pair_abi.test`；`cp`+md5 还原（md5 `52e6e7bd…` 相等）→重建→`run.sh` 回绿 rc=0。
- 私有源根 `check_patch_tree.py` 0 problem（14 patch set / 553 patches）；`--source-state llvm-project` OK（clean=True count=1 content=OK）；`make_patch.py --source <私有源> llvm-project` 0 written / 100 unchanged（幂等；两补丁 body 与私有源逐字节一致，index blob 与 `git hash-object` 一致）。
- 门控现场 rc：check_index_blobs 0 / check_component_changelog 0 / check_knowledge_refs 0 / check_dirs 0 / check_manifests_guard 0 / check_task_number_refs --check 0 / check_milestone_residue --check 0 / check_tests_index 0。
- `make check` rc=2 停 `check-patch-tree` 16 problems；`make -k check` rc=2 共 6 个红门控（详归因）。
**约束核验**：变更集=未提交∪BASE..HEAD 13 项与完成区逐项一致（无越界、无漏/多提）；series 100 行未变、`git diff BASE -- series` 空；2 补丁 make_patch 全文件新增导出非手改；未升版本、未改 spec/contracts/QEMU/gem5/RTL/内核/userland；新增注释无任务号/日期/辩解句/`§数字`（patch 内 `§3.3` 为基线既有未触行）；任务书/测试无运行期/宿主路径；提交号 `588cd8af5…`/`e44b25c5…` 真实存在。
**基线/并发红逐行归因**：`check-patch-tree` 16 = llvm-project 4（本任务 2 补丁未 replay 共享源，合并时消解）+ linux 2（并发 m24-linux-005）+ chipyard 10（并发 m24-chipyard-008 于 BASE 后合入）；`check-isa-coverage` 2（DADAORegisterInfo/DADAOFrameLowering 证据行号滞后，基线）；`check-cfx-aliases` 1（DADAO-12:465 vs 464，基线）；`check-milestones-fresh` 2（m24-chipyard-009/m24-linux-005 并发 worktree 未入进行中）；`check-run-artifacts` 3（m24-llvm-004-review-* 遗留非法名）；`check-temp-dirs` 5（他任务陈旧临时目录）；均非本任务变更集所致。
**finding（文档级，非阻断）**：① `ret_pair_abi.c` 注释「80-byte」与 `struct BigSret` 实际 72 字节不符；② architect 记录末行「本任务书单独提交（见下）」缺 `e44b25c5…` 提交号。
**判决**：Accepted —— 工程师达标；上述两条文档级 finding 由 architect 收尾修正。

### 交叉复核（/complete 步骤 2.5，architect）

**结论**：reviewer 第 1 轮 Accepted 复核确认——实现与验收证据链完整，判决不过严也不过松；不判 Needs Revision。

**关键核验**（逐项核对 reviewer 验收无遗漏）：#48 返回配对（`ret-pair.ll` 覆盖偶号起配对 rd8/rd9、rf8/rf9，奇号跳槽不回填 `i64_pair_i64`→rd12，5/6/7 标量边界奇跳槽/偶起/无完整对→sret rb16；`ret_pair_sret.ll`+`ret_pair_abi.test` O0/O2 运行验证）；栈上 float（`stack-f32-layout.ll` 命名栈溢出 f32/HFA float 栈叶 store/load 均在槽 bytes 4..7；`stack_f32_abi.c/.test` 覆盖命名溢出、HFA 栈叶、HFA va_arg 栈路径，bytes0..3 垃圾，O0/O2 运行通过）；C 默认提升 `float→double` 未改；4 新向量修复前红/修复后绿、三路可达 FAIL 注入红→绿（reviewer 独立注入 `CanLowerReturn` 判据放宽复现红并还原）；版本未升、无运行期/宿主路径、完成区 10 行 ≤30、注释无任务号/日期/§数字/辩解句；`series` 100 行未变、2 补丁 make_patch 全文件新增导出非手改；提交号 `588cd8af5…`/`e44b25c5…` 真实存在。

**doc findings 处置**：
- finding ①（「80-byte」应改「72 bytes」）**不成立，不改**：`struct BigSret { long v[7]; __int128 b; }` 实测 `sizeof=80, align=16`（`__int128` 按 datalayout `i128:128` 16 字节对齐，7×8=56 补到 64 后 +16=80）。已用私有 cross-clang `-Xclang -fdump-record-layouts` 与 `_Static_assert(sizeof==80)` 双重实测通过；`ret_pair_sret.ll` 的 `%Big={i64×7,i128}` 同为 80 字节。故「80-byte」注释正确，保留原样。
- finding ②（architect 记录末行缺提交号）**已修**：补 `e44b25c5aafd91d8702611b90676428607bfc04f`。
