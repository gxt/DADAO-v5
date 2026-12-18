# m24-llvm-002: 修复聚合传参与栈对齐及 va_arg 复合类型

**模块**：llvm
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

（待填写）

## 审阅记录

（待填写）
