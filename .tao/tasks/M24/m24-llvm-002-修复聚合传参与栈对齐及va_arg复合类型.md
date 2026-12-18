# m24-llvm-002: 修复聚合传参与栈对齐及 va_arg 复合类型

**模块**：llvm
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单 #1、#2、#28（均实测，高/中高），位于 `toolchain/llvm-project/patches/`：

1. **#1 高：大于 64 字节的聚合按值传参时没有副本**。位置 `llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch:1674-1697`；Clang 侧 `clang/lib/CodeGen/Targets/DADAO.cpp.patch:260-264`。依据 `sdd/spec/DADAO-21-ABI-应用程序二进制接口.md` 规定由 caller 在栈上分配临时空间。复现程序 `byval`/`byval2`（O0、O2）：被调函数修改参数后，调用者的局部变量和全局变量都被改成 99（应为 1）。修复：`LowerCall` 对 byval 参数在 `CALLSEQ_START` 之前建栈对象并复制，传副本地址；测试须让 callee 写入参数（现有 `m6_aggregate_arg.ll` 只读不写）。
2. **#2 高：局部变量对齐大于 16 时没有真正对齐栈**。位置 `llvm/lib/Target/DADAO/DADAOFrameLowering.cpp.patch:100,401-441`。复现程序 `align`（O0、O2，递归 depth 0..4）：`_Alignas(64)` 局部数组地址对 64 取余出现 16/32/48（应全部为 0）。修复：序言里对齐 SP，局部对象从 SP（有 VLA 时用基址寄存器）寻址，入参仍从 FP 寻址；短期若无法完整实现至少显式报错，禁止静默错对齐。
3. **#28 中高：`va_arg` 读 `_Complex` 整型出错**。位置 `clang/lib/CodeGen/Targets/DADAO.cpp.patch:146-156`，对照调用方 `:254-284`。复现程序 `vacx`（O0、O2）：`_Complex int` 之后的 `long` 参数错位；`_Complex long` 自身读错（`3+4i` 读成 `2+3i`）。修复：整型 complex 走通用聚合分支，`Slots=(Size+63)/64`，两槽时按偶槽配对；`_Complex long double` 也应单独核对（未实测）。

复现程序由主会话在派单说明给出位置（审查清单第 1 节：`run_user.sh` 里 `byval byval2 align vacx`，编译使用任务私有 clang 与现有 musl/crt/compiler-rt；QEMU user 判定 OK/BUG）。

## 目标 / 范围

1. 用 `sdd/flow/private_source.sh llvm-project m24-llvm-002` 建任务私有源码树，在私有源树中实现 #1、#2、#28 的源码修复；用 `sdd/flow/make_patch.py` 重导出对应补丁（禁手改 `.patch`；`series` 条目按字典序一致）。更新 `toolchain/llvm-project/changelog.md`（只写事实）。
2. 清理/扩展测试：在 `toolchain/tests/unit/llvm/` 现有 lit/CodeGen 测试族中新增或补充回归用例，至少覆盖：byval 聚合被 callee 写入后 caller 原对象不变、>16 对齐局部地址对齐、整型 complex `va_arg` 配对与后续参数不错位；按现有目录/命名与 RUN 行风格。
3. 私有构建与验证：在任务私有构建树/私有安装根构建所需工具（`clang`、`llc`、`ld.lld`、`llvm-mc` 等；用现有 `make install-host-private COMPONENT=llvm TASK_ID=m24-llvm-002` 与 `LLVM_SRC`/`LLVM_BUILD` 等私有路径机制，不写共享源/构建/安装根），用私有 clang 编译并 QEMU 运行上述复现程序的 O0/O2 版本，全部输出 OK；同时跑受影响 lit/CodeGen 测试与组件门控（至少 `check-patch-tree` 私有源根、`check-component-changelog`、`check-index-blobs`、`check-lit` 或 `make check-module COMPONENT=llvm TASK_ID=m24-llvm-002` 中可执行部分）。
4. 可达 FAIL 注入：对三类修复各至少 1 路（共 ≥3 路）撤掉/改坏私有源码修复，重建私有 clang 后对应复现程序或新增 lit 用例必须红；`cp`+md5 还原私有源码并重建后回绿（独立 phase 目录，禁 `git checkout/restore/stash`）。
5. 兼容性回归：至少跑现有 CodeGen/lit 代表集确认无既有行为回归；记录真实命令与退出码；`check-module`/`make check` 的既有基线红按逐行差异归因。

## 验收标准

1. 三项复现程序的 O0/O2 全绿：`byval` 与 `byval2` 输出 `期望1,1 OK`（局部=1、全局=1）；`align` depth 0..4 全部 `mod64=0 OK`；`vacx` 的 `_Complex int` 与 `_Complex long` 均 `3+4i tail=77 OK`；并核对 `_Complex long double` 行为（若存在同类错误则输出后修复或记明确 `[OPEN]`/待裁定，不静默）。
2. 新增/更新测试在私有工具链下可失败可回绿；私有 `check-patch-tree` 0 problem、`series` 与补丁一致、E1 私有源树干净且 base+1；补丁非手改。
3. 至少 3 路独立注入红→还原→重建回绿，md5 对账；无共享源树/构建树/安装根写入。
4. 门控 rc=0：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`make check`（既有基线红逐行归因）；若新增测试文件落在受管目录须同批登记清单。证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅含声明文件。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 只改 `toolchain/llvm-project/patches/**`（由私有树导出）、`toolchain/llvm-project/changelog.md`、`toolchain/tests/unit/llvm/**`（必要回归与清单登记）、本任务书；不改 spec/contracts/QEMU/gem5/RTL/内核/userland；不升组件版本号。
- 不写共享源树/构建树/安装根；不 commit、不 push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9（无任务号/日期/辩解句）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 全绿（默认段 + 三路注入段，失败数 0，rc=0；主工作树执行 rc=2）；私有复现程序 `byval`/`byval2`/`align`（depth 0..4）/`vacx`/`vacx_ld` 的 O0/O2 全部 OK。
**修改文件**：`toolchain/llvm-project/patches/clang/lib/CodeGen/Targets/DADAO.cpp.patch`、`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/{DADAOISelLowering,DADAOFrameLowering,DADAORegisterInfo}.cpp.patch`、`toolchain/llvm-project/patches/llvm/lib/Target/DADAO/DADAOFrameLowering.h.patch`（5 份经私有树 `make_patch` 导出）；`toolchain/llvm-project/changelog.md`；`toolchain/tests/unit/llvm/lit/CodeGen/DADAO/{byval-copy,stack-realign,stack-realign-vla}.ll`、`toolchain/tests/unit/llvm/e2e/{abi_fixes_e2e,va_arg_classify}.c`、`toolchain/tests/unit/llvm/e2e/lit/{abi_fixes,va_arg_complex_ir}.test`；本任务书。
**验收结果**：
- 复现：三修复 O0/O2 全绿；`_Complex long double` 原同类错误已修复（`vacx_ld` O0/O2 OK），无需 `[OPEN]`。
- 补丁：私有源根 `check-patch-tree` 0 problem（100 patch / 550 patches OK）、`--source-state llvm-project` `content=OK clean=True count=1`、`make_patch` 复导出 `0 written`、`check-index-blobs` rc=0；`series` 仍 100。
- 测试：新增 5 个 lit 向量与全部 CodeGen+E2E lit rc=0；完整 `check-lit` 204 项仅既有基线红 `DADAO-MC :: data-directive-unique-set.s`（期望 `sdd/spec/Toolchain-01` 实际 `spec/Toolchain-01`，共享工具同复发，非本任务引入）。
- 组件门控：`check-module` 的 test-codegen 19/19、check-instrinfo、check-cfx-alias-table rc=0，共享可执行根 md5 前后一致；check-lit 仅上述基线红；私有源根门控（patch-tree/source-state/index-blobs/changelog/knowledge-refs/dirs/manifests-guard/task-number/milestone）全部 rc=0。
- 注入：三路（撤 byval 副本、撤 SP realign、恢复旧 complex `va_arg` 分类）均突变生效→重建→复现+新增 lit 变红（O0/O2 BUG / lit rc=1）→`cp`+md5 还原→重建→回绿；全程独立 phase 目录，禁 git checkout/restore/stash。
- 兼容：test-codegen 19/19，CodeGen+E2E lit 全绿；`make check` rc=2 仅 `check-patch-tree` 共享源根（本任务 5 补丁 + chipyard 既有），私有源根 0 problem；共享源/构建/私有安装有产物 md5 未变（check-module 快照 PASS）。
**新发现/坑**：① `_Complex long double` 也被旧 `isFloatingType()` 误判 HFA，已一并按通用聚合 4 槽修复并实测；② `getReservedRegs` 需条件预留 rb63 作为“重对齐+VLA”基址寄存器，并手动保存/恢复（PEI 在其后决定 CSR）；③ 私有安装根 `tests` 为共享 test-artifacts 符号链接，`check-module` 的 `build-bootrom` 前理会刷新共享 bootrom（内容/镜像一致，共享可执行产物 md5 不变）；④ 共享 `check-patch-tree` 的 llvm 段红属补丁已改、共享源未 replay（合并期处理）。
**遗留问题**：① 合并时主会话需 `replay_source.sh llvm-project` 并刷新共享安装根；② 私有源/构建/安装根暂留供复核重跑证据脚本，验收后由主会话清理。

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：5 份私有源补丁改动（DADAOISelLowering/DADAOFrameLowering.{cpp,h}/DADAORegisterInfo/clang DADAO.cpp）、证据脚本、5 个新增 lit 向量与 changelog 各行；逐项按 `AGENTS.md` §9 复查注释。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| `_Complex long double` 旧代码按 `isFloatingType()` 进 HFA，`emitHFATemp` 仅按 8B 双槽读导致读错（未实测项） | ✅已修 | 仅 `_Complex float/double` 保留 HFA，其余走通用聚合 `Slots=(Size+63)/64`；长双精度取 4 槽 | `vacx_ld` O0/O2 输出 `tail=77 OK`；IR 调用参数 `[4 x i64]`；注入红→还原绿 |
| 原实现在 `getReservedRegs` 注释称 rb63 永不保留；新增 base pointer 需求后若不预留会与 RA 分配冲突 | ✅已修 | 仅“重对齐+VLA”时条件预留 rb63，序言/尾声手动保存/恢复，`hasBasePointer` 单源判据 | `stack-realign-vla.ll` 通过；VLA+align64+调用运行期自测 OK |
| byval 副本若走默认 `MaxStoresPerMemcpy` 会回退 libc `memcpy`，freestanding 向量不可用 | ✅已修 | `DAG.getMemcpy(... AlwaysInline=true)` 常量内联展开，不新增 libc 依赖 | `abi_fixes.test`（`-nostdlib`）O0/O2 rc=0；byval CodeGen 断言内联 `ld.o/st.o` |
| 序言在减 SP 前保存 FP/BP（写入 `[entry SP-8/-16]`）沿用既有 FP 模式，与审查 #18 同类，不在本任务范围 | ⏸延后 | 未改既有 prologue 顺序以避开范围外回归；新 BP 槽沿用同一模式 | 现有 FP prologue lit 全绿；#18 另单跟踪 |
| 注释判据复查（任务号/日期/辩解型/复述语义/契约 §号） | ✅已核 | 新注释只留契约指针与事实；changelog 任务号按规则豁免；测试文件无任务号/里程碑名 | `check_task_number_refs --check` rc=0；`check_milestone_residue --check` rc=0 |
| 证据脚本变更集/还原纪律/独立 phase 目录 | ✅已核 | 变更集=`git status -uall ∪ git diff $BASE..HEAD`；三路注入各用独立 phase 与日志；还原 `cp`+md5，禁用 git restore/checkout/stash | `run.sh` rc=0；主工作树 rc=2；变更集 14 文件均在声明范围 |
| 共享树/安装根写入边界 | ✅已核（说明） | 未改共享源/构建/共享安装根可执行产物；check-module 快照前后 md5 全 PASS；`build-bootrom` 经私有根链接刷新共享 test-artifacts（内容一致） | check-module shared md5 PASS；私有源树 clean content=OK |

判决：全部可修项已修或明确延后；证据脚本默认+注入 rc=0，状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

- 档位：`WIP:`（reviewer 未验收，`**状态**` 仍 `待验收`）。
- 文件集对账：`git status --short -uall` 共 14 文件，与完成区「修改文件」及任务范围逐项一致——5 份补丁（clang `DADAO.cpp.patch`；llvm `DADAOISelLowering`/`DADAOFrameLowering.{cpp,h}`/`DADAORegisterInfo`）+ `changelog.md` + 7 个测试文件（`lit/CodeGen/DADAO/{byval-copy,stack-realign,stack-realign-vla}.ll`、`e2e/{abi_fixes_e2e,va_arg_classify}.c`、`e2e/lit/{abi_fixes,va_arg_complex_ir}.test`）+ 本任务书；无越界/漏提/多提。
- 受管目录：`toolchain/.manifests.toml` 为组件注册表（`recursive=False`、逐文件登记 0），新增测试文件无需逐文件登记，无清单变更；`make check-manifests-guard` rc=0。
- 门控/抽核：`check_knowledge_refs.py` rc=0（0 具体 `.work/` 引用）；`check_task_number_refs.py --check` rc=0；`check_milestone_residue.py --check` rc=0；`series` 仍 100 行（5 补丁内容改、条目数不变，未新增/删补丁）。
- 提交 H1：`21db99a4496bcaacf7cc0df107654cc01473c6d8`（`WIP: m24-llvm-002 修复聚合传参与栈对齐及 va_arg 复合类型`），提交后 status 空。

### 第 1 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`，参数如下）：

1. 默认段 + 三路注入段：仓库根执行运行期证据目录内的 `run.sh`（默认段 + 三路注入段）→ **EXIT=0**，`SUMMARY fails=0`。默认段 10 个 POC（byval/byval2/align/vacx/vacx_ld × O0/O2）全部 `OK`；新增 5 个 lit 向量 `LIT [new] expected=pass actual_rc=0`；CodeGen+E2E 兼容 lit `expected=0 actual=0`；完整 check-lit `expected=1 actual=1 rc=1`（失败集 diff 空，仅 `DADAO-MC :: data-directive-unique-set.s` 基线红）；9 个门控全部 `expected=0 actual=0`；变更集 `count=14 bad=0`。
2. 三路注入（`inj-byval`/`inj-align`/`inj-vaarg`）：均 `mutation effective`（md5 变化）→ `rebuild expected=0` → POC `expected=FAIL actual=FAIL`（byval2-O0/O2 `局部=99 全局=99 BUG`；align-O2 `mod64=48 BUG`；vacx-O0/O2 `tail=0/2+3i BUG`）→ `lit red expected=FAIL actual=FAIL`（rc=1）→ `restore md5 expected=0` → `restore rebuild expected=0` → POC `expected=OK actual=OK` → `lit green expected=OK actual=OK`（rc=0）。
3. 主工作树拒绝：在主工作树执行仓库根运行期证据目录内的 `run.sh` → **EXIT=2**，输出 `run.sh: refusing to run in the main worktree`。
4. 门控独立重跑：`DADAO_SOURCE_ROOT=<私有源根> python3 sdd/flow/check_patch_tree.py` → **rc=0**（550 patches OK）；`--source-state llvm-project` → **rc=0**（`content=OK clean=True count=1`）；`python3 sdd/flow/check_index_blobs.py` → **rc=0**（403 new-file OK）；`python3 sdd/flow/check_component_changelog.py` → **rc=0**；`python3 sdd/flow/check_knowledge_refs.py` → **rc=0**（0 具体 `.work/**` 引用）；`python3 sdd/flow/check_dirs.py` → **rc=0**；`python3 sdd/flow/check_manifests_guard.py` → **rc=0**；`python3 sdd/flow/check_task_number_refs.py --check` → **rc=0**；`python3 sdd/flow/check_milestone_residue.py --check` → **rc=0**。
5. `make check` → **EXIT=2**，仅 `check-patch-tree` 共享源根红（本任务 5 补丁已改、共享源未 replay，合并期处理）；其余门控全绿。
6. 快照对账：`git status --porcelain -uall` 空（工作树干净），HEAD=`1bac2118a549b6efeeb1f8275b25c7af46162408`；目标文件 md5 与验收前一致；私有源树 `git status` 空，3 个源文件 md5 与注入前记录一致（`3b54b94c…`/`60a43189…`/`00199afd…`）。

**约束核验**：
- 变更集 14 文件（5 补丁 + changelog + 7 测试 + 任务书），全在声明范围，`series` 100 不变：✅
- 不写共享源/构建/安装根（`private_install.py` 拒写共享根 rc=2，私有树 `git status` 空）：✅
- 不 commit/push（HEAD 未变，工作树干净）：✅
- 注释无任务号/日期/辩解句（改动行仅含契约指针与事实）：✅
- 证据脚本断言可达 FAIL（`check` 比较 expected/actual，注入后 `SUMMARY fails=0` 且各 `inj-*` 段有 `expected=FAIL actual=FAIL`）：✅
- 独立 phase 目录（`inj-<name>`/`restore-<name>` 与 `default` 分离）：✅
- 变更集口径 `未提交 ∪ $BASE..HEAD`（`git merge-base HEAD master` = `fefafdf8c`，`count=14 bad=0`）：✅
- 主工作树拒绝 rc=2：✅
- 新增测试无需逐文件登记清单（`toolchain/.manifests.toml` `recursive=False`，`check-manifests-guard` rc=0）：✅

**判决**：**Accepted**。全部验收命令块按 §2 两条路核过（快检查全量重跑 + 长跑证据输入绑定/抽样/注入全过），约束无违反；工程师达标，交架构师终审。
