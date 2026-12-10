# m23-llvm-005: DADAO 后端补 f128 `LOG10`/`LOG2` libcall

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-004`（f32/f64 已补）、`m23-userland-004`（stress-ng 需 `log10l`/`log2l` 的证据）
**可并行分片**：否（单点注册）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

事实：`DADAOSubtarget.cpp` 已注册 `LOG_F128 -> impl_logl_f128`，但 **没有** `LOG10_F128` / `LOG2_F128`。`log10l()`/`log2l()`（`long double` = f128）直接报 `unsupported library call operation`，导致 `userland/buildroot` 的 stress-ng 补丁只能保留 `-fno-builtin-log10l/log2l`。

## 目标

1. 在 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch` 注册：
   - `RTLIB::LOG10_F128 -> RTLIB::impl_log10l_f128`
   - `RTLIB::LOG2_F128 -> RTLIB::impl_log2l_f128`
   （以 `RuntimeLibcalls.def` 实际符号名为准；若某符号不存在，记录并只补存在的那个，禁止猜名。）注释写来源与边界。
2. 回归：最小 C 调用 `log10l(1000.0L)`、`log2l(8.0L)`，`--target=dadao-unknown-linux-musl`、`-O2 -fno-math-errno`，编译 rc=0，汇编含对应 `call [rb0, log10l]`/`log2l`；静态链接（musl + compiler-rt builtins）后 QEMU user 输出 `3`。
3. 反证：删任一条注册 ⇒ 对应探针回 `unsupported library call operation`；`cp`+md5 还原后回绿。
4. 新增/复用 CodeGen lit 用例，断言 f128 → 对应 libcall。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前两条探针均 rc≠0（`unsupported library call operation`）；修复后 rc=0、汇编正确。
2. QEMU user 输出 `3`/`3`、rc=0。
3. 反证红绿（删条目 / `cp`+md5 还原）。
4. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
5. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试与本任务书；不改 `userland/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-005/`。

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
