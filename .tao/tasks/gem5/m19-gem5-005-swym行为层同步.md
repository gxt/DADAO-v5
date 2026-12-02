# m19-gem5-005: gem5 行为层 `swymCycles` 同步 2+N

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-spec-006`（周期契约已按 2+N 定稿）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始
**派发条件**：`m19-spec-006` 合入后（同一 gem5 补丁集，写者互斥）

## 背景

`m19-spec-006` 把周期真源与生成表更新为 M19 终值：`swym` = **2+N**（017 全族 +1 叠加在 016 的 1+N）。但 gem5 的**行为层** `components/gem5/patches/src/arch/dadao/wuming_latency.hh.patch` 里 `swymCycles` 仍是：

```
return 1u + static_cast<unsigned>(immu18 & 0xFFFu);
```

即 **1+N**。`m19-gem5-004` 当时明确「只重派生表、不改行为代码」，所以这是已知遗留；现在契约已定稿，行为层必须跟上，否则 gem5 的周期与契约/RTL 相差 1 拍。

## 目标

1. 把 `wuming_latency.hh` 的 `swymCycles` 改为 **2 + N**（`2u + (immu18 & 0xFFF)`），并同步该文件里与 `swym` 相关的注释/文档串（若提到 `1 + N`）。
2. 确认没有其它行为层硬编码与契约不一致（至少核 `wuming_latency.hh` 与 `isa.cc` 里对 `swymCycles` 的调用点、`execLatency` 的取值来源）。
3. 不改生成表（`wuming_cycles.{hh,cc}` 由 `m19-spec-006` 生成，本任务不动）；不改 RTL；不升版本号。

## 验收（逐条贴真实 rc/输出）

1. `git diff` 只涉及 `wuming_latency.hh.patch`（必要时 `series`/`changelog` 不加行）；`wuming_cycles.*` 与 `contracts/` 无改动。
2. `check-wuming-cycles` rc=0（真源/契约/生成表三方一致）；`check-patch-tree`（gem5 私有树）rc=0；`check-component-changelog` rc=0。
3. **可达 FAIL**：把 `swymCycles` 改回 `1u +` ⇒ 一条针对「行为层与契约一致」的断言红（新增静态断言：用 `grep` 判 `2u +` 且无 `1u +` 形式，并在证据脚本里给出注入前后输出）；`cp`+md5 还原后回绿。
4. 若 gem5 可构建，跑一个含 `swym` 的小用例，给执行周期（可选，构建成本高则只做静态断言并说明）。
5. 不改 RTL/spec/契约；不接板；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-005`），共享树只读。
