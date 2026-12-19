# m24-llvm-006: 核对 HFA/i128 与 sret 返回 ABI 契约一致性

**模块**：llvm
**项目里程碑**：M24
**依赖**：无（基于已合入 `m24-llvm-003/004/005` 的共享补丁集；同组件串行）
**可并行分片**：否（同一 `llvm-project` 补丁集单写者）
**预估**：2–3 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
