# m19-idl-002: `idl_qemu_trace.py` BootROM 表偏移 0xE000 → 0x1F00（ISS-543）

**模块**：idl
**项目里程碑**：M19
**依赖**：`m19-testcases-003`（8 KiB BootROM 迁移）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始

## 背景

`ISS-543`：`idl/tools/idl_qemu_trace.py` 的 BootROM 表偏移仍是旧值 `0xE000`（约 L201），未随 8 KiB BootROM 迁到 `0x1F00`（power `0x0000–0x07FF`、hmon `0x0800–0x13FF`、table `0x1F00`）。用该工具加载新 BootROM 会读错偏移。`idl_exec.py` 已在 `m19-idl-001` 改为 `0x1F00`，本任务同口径修 trace 工具。

## 目标

1. 把常量改为 `0x1F00`，并确认没有其它硬编码旧偏移（grep `0xE000`/`57344`）。
2. 用新 BootROM 镜像跑一次 `idl_exec_trace`（或等价路径）与 `idl_four_way`，确认表项解析正确（power/hmon 段大小与 offset 对得上）。

## 验收（逐条贴真实 rc/输出）

1. grep 结果：仓库内该工具不再有旧偏移。
2. 用新镜像跑通 trace 与 four-way，给关键输出（表项 offset/size）。
3. **可达 FAIL**：把偏移改回 `0xE000` ⇒ trace 读错（给出错误现象）；还原回绿。
4. 门控：`check-idl-sync`、`check-idl-parse`、`check-dead-refs`、`check-knowledge-refs` rc=0。
5. 关闭 `ISS-543`；不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。
