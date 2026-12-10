# m23-llvm-004: DADAO 后端补 `LOG10_F32` libcall

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-002`（LOG2 已补，模式可复用）、`m23-userland-004`（stress-ng 需 `log10f` 的证据）
**可并行分片**：否（单点注册）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

事实（`DADAOSubtarget.cpp` 现状）：已注册 `LOG_F32`、`LOG_F64`、`LOG10_F64`、`LOG2_F32`、`LOG2_F64`、`LOG_F128`，**没有 `LOG10_F32`**。`m23-userland-004` 构建 stress-ng 时因缺少数学 libcall 只能加 `-fno-builtin-log*`；`m23-llvm-002` 只补了 LOG2。

## 目标

1. 在 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch` 注册 `RTLIB::LOG10_F32 -> RTLIB::impl_log10f`，注释写清来源与边界（只补 f32 log10，不扩其它数学 libcall）；私有树 + `make_patch` 导出。
2. 回归：最小 C 文件调用 `log10f(1000.0f)`，带 `-fno-math-errno -O2` 编译，断言不再报 `no libcall available for flog10f`；QEMU user 运行输出 `3`（静态链接带 compiler-rt builtins）。
3. 反证：删该注册条目 ⇒ 同一文件回到 `no libcall available`；`cp`+md5 还原后回绿。
4. 评估 `userland/buildroot` stress-ng 补丁的 `-fno-builtin-log*` 是否可撤（只写结论，不改 `userland/`）。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前编译 rc≠0 且 `no libcall available for flog10f`；修复后 rc=0，汇编含 `call [rb0, log10f]`。
2. QEMU user 运行输出 `3`、rc=0。
3. 反证红绿（删条目 / `cp`+md5 还原）。
4. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
5. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试与本任务书；不改 `userland/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-004/`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
