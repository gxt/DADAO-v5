# m23-llvm-002: DADAO 后端补 `log2` libcall

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-userland-005`（证据：python3 `mathmodule.c` 报 `no libcall available for flog2`）
**可并行分片**：否（单点 libcall 注册）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-userland-005` 交叉构建 python3 时，`mathmodule.c` 的 `log2()` 被 clang 变成 `llvm.log2.f64`，DADAO 后端报 `no libcall available for flog2`。当前用 `-fno-builtin-log2` 绕过（`userland/buildroot/patches/package/python3/python3.mk.patch`）。

事实：`DADAOSubtarget.cpp` 已注册 `LOG_F32`/`LOG_F64`/`LOG10_F64`（`m20` / `LLVM-080t` / `LLVM-103t` 历史条目），**没有 `LOG2_F32`/`LOG2_F64`**。这是覆盖缺口，不是设计限制。

## 目标

1. 在 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOSubtarget.cpp.patch` 注册：
   - `RTLIB::LOG2_F32 -> RTLIB::impl_log2f`
   - `RTLIB::LOG2_F64 -> RTLIB::impl_log2`
   注释写清来源（`m23-userland-005` 的 python3 证据）与「只在此处注册、不扩到其它数学 libcall」的边界；补丁用私有树 + `make_patch` 导出，禁手改 `.patch`。
2. 回归证据：一个最小 C 文件调用 `log2()` 与 `log2f()`，编译 + QEMU user 运行，输出 `3.0`/`3.0f`。
3. 评估移除 workaround：在私有源树把 python3 补丁里的 `-fno-builtin-log2` 去掉，重建一次 python3；若仍有其它 `log2` 调用点失败，记录并保留 flag（不静默删）。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前：最小 C 文件编译 rc≠0 且输出 `no libcall available for flog2`；修复后编译 rc=0，QEMU user 运行输出 `3`/`3`、rc=0。
2. 反证：删除 `LOG2_F64` 注册条目 ⇒ 同一文件回到 `no libcall available`（可达 FAIL）；`cp`+md5 还原后回绿。
3. `check-patch-tree`（私有源根）0 problem；`check-index-blobs`/`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
4. 若新增 lit/CodeGen 向量：`check-lit`（或对应门控）rc=0，且删条目后该用例红。
5. 不改 spec/契约/QEMU/gem5；组件 manifest 版本号不擅自升级；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/llvm-project/**`、必要测试文件与本任务书；不改 `userland/`（移除 `-fno-builtin-log2` 若需落地，另立小任务或在完成区写明建议）。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-002/`。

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
