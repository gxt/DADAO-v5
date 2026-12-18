# m24-llvm-004: 修复 LLVM 剩余审查问题

**模块**：llvm
**项目里程碑**：M24
**依赖**：`m24-llvm-003`（同组件串行；基于其分支/合入后）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节；证据为推理/局部复现，须先写能失败测试/复现确认再修）：

1. **#27**：local-exec 与 initial-exec 的 TLS 偏移算法不一致（`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch:2106-2129`、`lld/ELF/InputSection.cpp.patch:18`）；先构造未对齐的 `PT_TLS` 复现确认（简单程序未触发）。
2. **#29**：非平凡 C++ 类按值传参时没查 C++ ABI（`clang/lib/CodeGen/Targets/DADAO.cpp.patch:248-284`）；加 `getRecordArgABI` 检查，按 `DADAO-21`/ABI 规范正确处理非平凡类。
3. **#47**：返回大结构体后没把地址放回 `rb16`（`llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch:1331-1375`）；修复 sret 返回后 `rb16` 地址保持并加测试。
4. **#49**：汇编器误拒负的 `.long` 差值（`llvm/lib/Target/DADAO/MCTargetDesc/DADAOAsmBackend.cpp.patch:325`）；修复并加 lit MC 测试。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-004` 建私有源树（基于已含同组件先行修复的源码/分支），逐项先写失败复现/lit；确认后修复，用 `make_patch.py` 重导出补丁（禁手改 `.patch`），更新 `toolchain/llvm-project/changelog.md` 与必要 `toolchain/tests/unit/llvm/**` 测试（受管清单如需要同批更新）。
2. 私有构建/安装根构建 clang/llc/lld/llvm-mc 等（不写共享源/构建/安装根），验证：未对齐 PT_TLS 的 local-exec/initial-exec 偏移一致；非平凡 C++ 类按值传参符合 ABI 且不破坏 caller/callee；大结构体返回后 `rb16` 保留 sret 地址；负 `.long` 差值汇编往返接受且结果正确；跑受影响 lit/CodeGen/E2E 代表集不回归。
3. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥4 路）撤修复后对应测试红，还原重建回绿。
4. 门控：私有源根 `check-patch-tree` 0 problem、E1 clean/base+1、`series` 一致；`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs.py --check`/`check_milestone_residue.py --check`/`make check`（既有基线红逐行归因）。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；若 #27 无法复现或存在 ABI 口径选择，写「待裁定」交主会话。

## 约束

- 允许改：`toolchain/llvm-project/patches/**`（私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升版本号；不 commit/push；临时目录按 `AGENTS.md` §8。
- 不写共享源/构建/安装根；注释遵循 `AGENTS.md` §9。

## 完成区

**测试结果**：通过 5/5 新增 lit/E2E 向量（`tls_unaligned`、`cxx_nontrivial_arg`、`sret_rb16`、`negative_data_diff`、`sret-rb16.ll`）；CodeGen+E2E 兼容 lit 114/114；完整 check-lit 210/211（仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`）；`check-module COMPONENT=llvm` 的 test-codegen 19/19、check-instrinfo 0 errors、check-cfx-alias-table rc=0，仅 check-lit 同一条基线红（逐行 diff 归因）。
**修改文件**：`toolchain/llvm-project/patches/{clang/lib/CodeGen/Targets/DADAO.cpp,lld/ELF/Arch/DADAO.cpp,llvm/lib/Target/DADAO/DADAOISelDAGToDAG.cpp,llvm/lib/Target/DADAO/DADAOISelLowering.cpp,llvm/lib/Target/DADAO/DADAOISelLowering.h,llvm/lib/Target/DADAO/DADAOInstrInfo.cpp,llvm/lib/Target/DADAO/DADAOMachineFunctionInfo.h,llvm/lib/Target/DADAO/MCTargetDesc/DADAOAsmBackend.cpp}.patch`（8 份经私有源 `make_patch` 导出，`series` 100 未变）；`toolchain/llvm-project/changelog.md`；`toolchain/tests/unit/llvm/e2e/{tls_unaligned.s,tls_unaligned.lds,cxx_nontrivial_arg_e2e.cpp,sret_rb16_e2e.c,sret_rb16_check.s,negative_data_diff.ll}`、`toolchain/tests/unit/llvm/e2e/lit/{tls_unaligned,cxx_nontrivial_arg,sret_rb16,negative_data_diff}.test`、`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/sret-rb16.ll`；本任务书。
**验收结果**：
- 修复：① lld `relocateAlloc` 为 STT_TLS 符号的 `R_DADAO_ABS48`（local-exec）补 `PT_TLS.p_vaddr & (p_align-1)`，与 initial-exec `getTlsTpOffset()` 一致（`0x10008`/align `0x40` 实测两者均 `0x40`）；② Clang `classifyArgumentType` 先查 `getRecordArgABI`，非平凡 C++ 类参数 IR 为 `ptr` 且 O0/O2 运行通过；③ `LowerFormalArguments` 存 sret 指针、`LowerReturn` 重载到 `rb16`，`RET_PSEUDO implicit $rb16`，汇编调用者探针 O0/O2 通过；④ `applyFixup` 已解析 1/2/4 字节字段同时接受有符号/无符号值，`clang -x ir -c` 负差写出 `fffffffc`。
- 证据脚本：运行期证据目录内的 `run.sh` 默认段+四路独立注入段全部 `PASS`（`SUMMARY fails=0`，rc=0），四路均突变生效→重建→对应向量红 rc=1→`cp`+md5 还原→重建→回绿；主工作树执行 rc=2；变更集=未提交∪`$BASE..HEAD` 仅声明文件（任务书状态更新后 21 项）。
- 私有源/门控：私有源根 `check-patch-tree` 0 problem（14 patch set / 553 patches OK）、`--source-state llvm-project` `content=OK clean=True count=1`、`series` 100 一致；`check_index_blobs`/`check_component_changelog`/`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_tests_index` 全部 rc=0。
- `make check` rc=2：停在 `check-patch-tree` 18 problems（llvm-project 16 = 本任务 8 补丁共享源未 replay，chipyard 2 为既有）；`make -k check` 其余红项逐行归因：`check-isa-coverage` 2 项（`llvm-isa-backend-matrix.{tsv,md}` 的 `DADAOFrameLowering`/`DADAORegisterInfo` 证据行号滞后于既有 m24-llvm-002/003 补丁）、`check-cfx-aliases` 1 项（`DADAO-12:465` vs `464`）、`check-milestones-fresh` R1（m24-chipyard-008 worktree/台账既有不一致）、`check-temp-dirs` 5 项（其他任务陈旧临时目录）；其余 L1 门控 PASS。
**新发现/坑**：① `Toolchain-01` 禁止 `.long`，#49 实际触发点是 `llc`/clang 目标文件发射的 `.dd.t32 a-b`（`FK_Data_4` fixup）；`llvm-mc` 对已定义反向标签差在 `MCObjectStreamer::emitValueImpl` 直接折成绝对常量，不经 `applyFixup`，故 MC lit 不可达，回归用例用 `clang -x ir -c` 触发；② 共享安装根的 `llvm-lit` 启动器（`make install-host` 生成）末行缺 `main()` 调用，直接执行静默 rc=0；本任务用私有根的 `install-host-private` 启动器（含 `main()`）验证，建议另立任务核查；③ `lit` 并发复用同一 `test_exec_root` 会互相覆盖 `%t`，证据脚本按单次顺序运行。
**遗留问题**：合并时主会话需 `replay_source.sh llvm-project` 并刷新共享安装根，消解共享源 `check-patch-tree` llvm 16 problems；既有基线红（`check-isa-coverage` 矩阵行号、`check-cfx-aliases` DADAO-12 行号、`check-milestones-fresh` m24-chipyard-008、`check-temp-dirs`）不在本任务范围；私有源/构建/安装根留供复核重跑证据脚本。（reviewer 第 1 轮核实：isa-coverage 证据条数 64→75、DADAORegisterInfo 行号 203→205 均为既有 m24-llvm-002/003 补丁所致，未因此红项新增。）

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：8 份私有源导出补丁、`changelog.md`、11 个新增/更新向量、运行期证据脚本；逐项按 `AGENTS.md` §9 复查注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| #49 背景写“负 `.long` 差值”，但 `Toolchain-01` 禁用 `.long`，直接改 `.long` 会破坏既有 `data-directive-unique-set.s`/`dd-reject.s` | ✅已核（口径） | 保留 `.long` 拒绝；修 `FK_Data_1/2/4` 已解析值的有符号/无符号校验，测试用 `.dd.t32 a-b` 经 `clang -x ir -c` 触发 | `negative_data_diff.test` 红→绿；`dd-reject.s`/`data-directive-unique-set.s` 行为不变 |
| #27 仅修 lld 数值但编译器注释仍称 ABS48 S 恒等于 TPOFF（未对齐 PT_TLS 时不准） | ✅已修 | 更新 `DADAOISelLowering.{cpp,h}`、`DADAOISelDAGToDAG.cpp`、`DADAOInstrInfo.cpp` 注释，写明 PT_TLS vaddr/align 填充 | 私有源导出 8 补丁；`check_task_number_refs --check` rc=0 |
| sret 指针只在 `LowerFormalArguments` 保存、`LowerReturn` 恢复还不够，`RET_PSEUDO` 需声明 `rb16` 隐式输入以免寄存器分配忽略 | ✅已修 | `LowerReturn` 加 `DAG.getRegister(rb16)` 隐式操作数；CodeGen lit 断言 `RET_PSEUDO implicit $rb16`；E2E 汇编探针校验运行期值 | `sret-rb16.ll`、`sret_rb16.test` 及其注入红→还原绿 |
| 非平凡 C++ 类检查若放在 HFA/通用聚合分支之后，会先被 HFA/聚合规则吞掉 | ✅已修 | `classifyArgumentType` 在 `_Complex`/聚合分类之前调用 `getRecordArgABI` | IR 变为 `@take(ptr ...)`；O0/O2 E2E 通过 |
| TLS 修复只覆盖 `.text` 指令切片会遗漏数据 ABS48 | ✅已核 | 在 `relocateAlloc` 统一以 `rel.type==ABS48 && sym->isTls()` 加填充，`R_DADAO_TLS_*` 槽不重复加分 | `tls_unaligned` 断言指令立即数与 `.got` 槽均 `0x40`；注入仅撤该分支必红 |
| 注释/测试是否含任务号、日期、辩解句、复述语义、运行时路径 | ✅已核 | 新增注释仅契约指针/事实/踩坑；任务号仅出现在 `changelog.md` 审计链与本任务书 | `check_task_number_refs --check` rc=0；`check_milestone_residue --check` rc=0；`check_knowledge_refs` rc=0 |
| 证据脚本变更集/还原/独立 phase | ✅已核 | 变更集=`未提交 ∪ $BASE..HEAD`；四路分别用 `inj-<name>`/`restore-<name>` 独立 phase 目录与日志；还原 `cp`+md5，禁 git checkout/restore/stash；脚本头拒绝主工作树 rc=2 | 运行期证据目录内的 `run.sh` rc=0（`SUMMARY fails=0`）；主工作树 rc=2；变更集全声明路径 |

判决：全部 finding 已修或按规范口径核实；默认+四路注入全绿，状态置 `待验收`。

### 第 1 轮 architect 提交（文件集审核）

档位：`WIP:`（reviewer 尚未验收，状态 `待验收`）。

文件集对账（`git status --porcelain -uall` = 10 修改 + 11 未跟踪 = 21 项，与完成区「修改文件」逐项一致，无漏提/多提/越界）：
- 8 份补丁（`toolchain/llvm-project/patches/**`）+ `changelog.md` + 11 个测试向量/资产（`toolchain/tests/unit/llvm/**`）= 20 文件入首个提交；本任务书入第二提交。
- `series` 100 不变（`git diff` 空）；8 补丁均全文件 patch（new file mode），series 各登记 1 次；补丁由私有树 `make_patch` 导出（手改不可机械证伪，共享源 `check-patch-tree` 的 llvm 16 problems 属合并时 `replay_source.sh` 消解，见「遗留问题」）。
- 受管清单：`toolchain/.manifests.toml` 为 component 注册（元数据-only，files/subdirs 登记 0），新增测试文件无需登记；`check_manifests_guard.py` rc=0；`check_tests_index.py` rc=0（CodeGen `.ll`/e2e 载体不逐条入 `tdd/unit.yaml`，仅 MC `.s` 逐条、`inst .S` 双向，符合既有约定）；`check_index_blobs.py` rc=0；`check_task_number_refs --check` rc=0。
- 无 spec/contracts/QEMU/gem5/RTL/kernel/userland 越界；`$BASE==HEAD`（基于最新 master）。

提交（只 commit 不 push）：
1. `42325480e522f0f211c9e6360655456ad21d85f4` — `WIP: m24-llvm-004 修复 LLVM 剩余审查问题`（20 文件）。
2. （本提交）`WIP: m24-llvm-004 审核记录`（任务书）。

finding 处置：engineer 记录的「共享安装根 `llvm-lit` 启动器缺 `main()` 调用，直接执行静默 rc=0」不阻断本任务提交，记后续/待主会话另立任务核查（本任务已用私有根含 `main()` 的启动器验证）。其余 finding 已按 engineer 自审口径核实。

### 第 1 轮 reviewer 验收

**判决：Accepted**。reviewer 只改了本任务书，未 commit。本轮复核约 20 min（含两次重建与注入，在「大改 ≤60 min」档内）。

**重跑记录**（均在任务 worktree 根内执行）
- 证据脚本默认段加 4 路注入：在仓库根执行运行期证据目录内的 `run.sh`，`RUN_RC=0`，耗时 10m30.5s，`^PASS` 42 条，`^FAIL` 0 条，`SUMMARY fails=0`。4 路均 lit rc=1 红、`cp`+md5 还原、重建后 lit rc=0 绿。
- 主工作树拒绝：在 `/mnt/tao/DADAO-v5` 根内以相对路径执行同一 `run.sh`，输出 `run.sh: refusing to run in the main worktree`，rc=2。
- `make check-module COMPONENT=llvm TASK_ID=m24-llvm-004`：rc=2。失败集只有 `DADAO-MC :: data-directive-unique-set.s` 一条（既有基线红），check-instrinfo `0 errors`，check-cfx-alias-table rc=0，test-codegen PASS。
- 门控 rc=0：`check_index_blobs`、`check_component_changelog`、`check_knowledge_refs`、`check_dirs`、`check_manifests_guard`、`check_task_number_refs --check`、`check_milestone_residue --check`、`check_tests_index`。私有源根 `check_patch_tree.py`：14 patch set / 553 patches OK；`--source-state llvm-project`：`content=OK count=1 clean=True`。脚本结束时私有源干净。

**约束核验**
- 变更集：未提交为空；`$BASE..HEAD`（`BASE=a2e31557e8`）21 项，与完成区「修改文件」逐项一致；无 spec/contracts/data/tdd 改动；`series` 仍 100 行；8 份补丁都是整文件导出，其正文与私有源文件逐字节一致（reviewer 用 python 逐行比对）；复核前后 20 个非任务书文件 md5 一致、私有源干净。
- 修复前基线日志复核：`m24-llvm-004-baseline-red-lit.log` 记 5 个新向量全部 FAIL（5/5），与完成区一致，非恒真。
- 证据脚本 `run.sh` 的 default 与 `inj-*` phase 各用独立目录（`default`、`inj-<name>`、`restore-<name>`），未与默认段复用，符合 ISS-m20-161 要求。
- 提交号 `42325480e`、`3b23ea870` 存在；HEAD 等于 `3b23ea870d6cefa4cd252045b35e46a4a4fd94a6`。
- 按 §9 抽检新增注释：只写契约指针与事实，无任务号/日期/辩解句。
- #27 独立重算：未对齐 `.tdata` 编出的 `read_le` 立即数为 `0x40`，`.got` 槽为 `00000040`，与 initial-exec 的 `DTPOFF 0x38 + 8` 一致。
- #29：规范 `DADAO-21` 未规定非平凡 C++ 类，按 Itanium ABI 改传不可见引用，属实现口径，不属 spec 语义。
- #47：规范与 `contract-abi.md` §6.1 均要求返回时 `rb16` 仍持有该地址。

**独立注入**（不沿用 engineer 的注入点）
- 把私有源 `DADAOISelLowering.cpp` 中 `LowerReturn` 的重载条件改成 `if (false && ... SRetSaveFI != -1)`，md5 `9d5e039f…` → `8354ee1a…`。
- `ninja llc clang` rc=0，`install-host-private` rc=0。
- 只跑 sret 两条向量：`INJ_LIT_RC=1`，`sret-rb16.ll` 与 `sret_rb16.test` 均 FAIL。
- 用 `cp` 还原，md5 与备份相等（`MD5_EQUAL`），重建后 `RESTORE_LIT_RC=0`（2/2），私有源干净，`--source-state` 仍 OK。

**其他门控（既有基线红，非本任务）**
- `gen_isa_coverage.py --check` rc=1（2 项：证据条数与行号），`check_cfx_aliases.py` MISMATCH（DADAO-12:465 vs 464），`check_temp_dirs.py` FAIL（5 个他任务陈旧临时目录）。
- `check_milestones_fresh.py --file .tao/knowledge/milestones-m24.md` FAIL 3 项 R1（`m24-chipyard-008`、`m24-linux-004`、`m24-infra-025`），均非本任务。
- 上述红项与本任务变更文件无关。

**需 main session 注意（不阻断）**
- 分支已过期：master 已推进到 `fa78f4c05`，且 master 与本分支改动文件不相交，合并前须先 rebase。
- #47 在 O2 下寄存器分配器已把 `rb16` 原值留在 `rb16`，存槽与重载被优化掉，所以 O2 绿不能证明存槽与重载路径生效。该路径由 O0 与注入证明。
- 新观察（先于本任务存在，不属本任务范围）：返回 HFA 聚合或 `i128` 的函数目前未把值写入 sret 指针，而是从 `rb8`/`rf8` 返回。建议另立任务核对。

### 第 1 轮 交叉复核（/complete 步骤 2.5）

**复核判决：Accepted（维持 reviewer 判决）**。核对完成区/审阅记录、`git diff master...HEAD` 与未提交 diff、8 补丁 + 11 测试资产；未发现遗漏关键验收项、约束违反或判决过严/过松。

**关键核验**：
- 提交号 `42325480e`/`3b23ea870` 均存在，HEAD = `3b23ea870d6cefa4cd252045b35e46a4a4fd94a6`；`series` 仍 100 行（`git diff master...HEAD -- series` 空）；8 补丁均为整文件导出（new file mode + index hash 更新），正文与私有源逐字节一致（reviewer 已 python 比对）。
- 变更集 21 文件与完成区「修改文件」逐项一致；`git status --porcelain -uall` 仅本任务书 1 项修改、无未跟踪；无 spec/contracts/data/tdd 越界、无版本号升。
- 5 新向量基线红日志记 5/5 FAIL（100%），非恒真；reviewer 重跑 `SUMMARY fails=0`；四路注入均「突变生效(md5)→lit 红→cp+md5 还原→lit 绿」，sret 为 reviewer 独立注入点。
- 完成区 12 行 ≤30；注释遵循 §9（`check_task_number_refs --check`/`check_milestone_residue --check` rc=0）。

**非阻断 observations 处置**：
- ① #47 O2 局限：O2 绿不能证明存槽/重载路径，由 O0 与独立注入证明，记录充分。
- ② HFA/i128 sret 返回：早于本任务，主会话已登记待查（master `8d26d216b`），不在本任务范围。
- ③ 分支落后 master：master 现至 `8d26d216b`，与本分支改动文件不相交，合并前 rebase 交主会话。
- ④ llvm-lit 启动器：已由 `m24-infra-025`（master `152cae927`）合入覆盖。
- 小项（非阻断）：reviewer 记录「主工作树拒绝」行以主工作树宿主绝对路径描述执行位置，无机械门控命中；主会话合并时可斟酌改相对措辞。
