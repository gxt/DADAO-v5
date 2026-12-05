# m19-idl-003: IDL 补 `SYS_GET_CMDLINE(0x15)`

**模块**：idl
**项目里程碑**：M19
**依赖**：`m20-testcases-061`（发现）
**可并行分片**：是（只动 idl/）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**派发条件**：无

## 背景

`m20-testcases-061` 四方差分发现：7 例 picolibc 测试在 **IDL 上启动即阻塞**——`SYS_GET_CMDLINE(0x15)` 未实现，一条 FP 指令都没执行。QEMU/gem5/chipyard 支持该服务。

## 目标

1. `idl/tools/idl_exec.py` 的 semihosting 服务表补 `SYS_GET_CMDLINE(0x15)`：按 `contract-semihosting §3` 写入 `argc/argv` 到调用方参数块并返回 0（或按合同定义）。
2. `idle_exec_trace.py` 的无返回/有返回分类同步。
3. 自检：picolibc 7 例在 IDL 上能越过启动点（跑到 FP 代码；结果由 061 定性）。
4. 既有服务不回归：`check-idl 275/275`。

## 验收（贴真实 rc/输出）

1. 7 例 IDL 不再卡在 0x15（给 trace 首个 served service 与后续 PC）。
2. **可达 FAIL**：去掉 0x15 实现 ⇒ 7 例重新阻塞；还原回绿。
3. `check-idl` 275/275；`idl_exec.py --self-test` 通过。
4. 不改 spec/契约；不升版本号；不提交 git；完成区 ≤15 行。

## 约束

独立 `git worktree`；**不提交 git**。
