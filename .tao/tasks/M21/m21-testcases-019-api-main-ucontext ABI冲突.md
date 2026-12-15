# m21-testcases-019: `api/main` ucontext ABI 冲突（mcontext_t*/sigcontext*，ISS-m21-007）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-testcases-018`（同模块 testcases 串行；018 合入后再派）
**可并行分片**：否（`tdd/` 与必要工具链补丁单写者）
**预估**：8–12 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（testcases + 工具链/sysroot 现状）

## 背景（ISS-m21-007）

libc-test 的 `api/main` 编译失败：`signal.c:97` `incompatible pointer types initializing 'mcontext_t *'` / `struct sigcontext *`（`tdd/ee-user/run_libc_test_user.py:341-352` 记 musl 头 `uc_mcontext` 是 `struct sigcontext`（2080B）而 libc-test 期待 `mcontext_t`（2048B））。目前驱动把它当 blocked/ABI 诊断，非引擎缺陷但测试未解。

## 目标

1. 复现 `api/main` 编译诊断；查明三方口径：`sdd/spec/DADAO-21-ABI`（及反汇编/寄存器上下文布局）、musl/sysroot 头定义、libc-test `api/main` 的 `mcontext_t` 期待；确认是 sysroot 头过旧/补丁缺、libc-test 期待与 DADAO ABI 不符、还是驱动分类策略问题。
2. 按 spec 真源做最小正确处置：
   - 若 DADAO ABI 规定 `mcontext_t`/`ucontext` 布局，修复对应层（sysroot/musl 头补丁或测试适配器 / 驱动编译选项）；不得擅自改 `sdd/spec`/`sdd/contracts`；
   - 若 libc-test 用例本身与 DADAO ABI 不兼容，需从 spec/ABI 给出证据并做合规处置（如适配补丁/明确 known-fail 但不得再用无证据 blocked 兜底），由 reviewer 判定是否接受。
3. 回归：`run_libc_test_user.py` 代表集 / 331 pass 不回归；`api/main` 状态（pass 或明确的 ABI 合规处置）有可达 FAIL 注入；不改 ISA 语义；改动层如涉及工具链头文件/补丁，须给补丁来源/门控（私有树/重建）。

## 验收

1. 根因表（ABI/spec 条文、musl 头、libc-test 代码/行号）与处置说明；`api/main` 编译/运行结果或合规处置证据。
2. 回归：libc 337 代表结果不回归（列出基线 vs 修复），`m21-testcases-003/004/006` 等既有判据不回归。
3. 注入：改回错误头/驱动/判据 ⇒ 断言红；`cp`+md5 还原绿（真实输出/退出码）。
4. 门控：`check-knowledge-refs`、`check-index-blobs`、`check-manifests-guard`、`check-task-number-refs`、相关 `tdd/`/工具链门控 rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 证据落运行期证据目录 `run.sh` + 日志/`*_EXIT`。

## 约束

- 主要改 `tdd/**`；若确需工具链/sysroot 头补丁，限定到对应组件补丁集并走组件补丁门控，在完成区披露；不改 `sdd/`；不提交/不 push。
- 不从实现反推 spec；ABI 期望以 `sdd/spec/`/`sdd/contracts/` 为准。

## 待裁定

- 如 `api/main` 被判为 libc-test 与 DADAO ABI 固有不兼容且无合规适配，写本段列证据与选项交主会话/用户裁定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
