# m19-gem5-006: 同步 `swym` 1+N → 2+N 的域外引用（isa.cc 注释 + 三个工具）

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-gem5-005`（行为层已改 2+N）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始
**派发条件**：`m19-gem5-005` 合入后（同一 gem5 补丁集，写者互斥）

## 背景

`m19-gem5-005` 把行为层 `swymCycles` 改成 `2u + N`（契约 `swym` = 2+N）。但同一语义在别处还留 `1 + N`：

- `components/gem5/patches/src/arch/dadao/isa.cc.patch`：swym 分支注释仍写 `total = 1 + N`
- `tools/gem5/check_swym.py`、`tools/gem5/swym_policy_test.cc`、`tools/gem5/check_swym_atomic.py`：仍断言 1+N（不是 make 目标，但运行时**会显式红**）

`m19-gem5-005` 的验收限定「只改该 patch」，因此这三处未动；现在必须收口，否则任何人跑这些工具都会得到与契约矛盾的结论。

## 目标

1. 把 `isa.cc.patch` 里 swym 分支的注释改为 `total = 2 + N`（只改注释，不改行为代码——行为由 `wuming_latency.hh` 提供）。
2. 三个工具的 `1 + N` 断言/期望改成 `2 + N`，并保证它们的输入（生成表）取自**当前**契约定稿。
3. 三个工具若可脱离 gem5 全量构建运行，就跑一遍贴真实输出；若必须构建，说明并按静态/探针层验证。

## 验收（逐条贴真实 rc/输出）

1. `git diff` 只涉及上述 4 个文件（+ changelog/任务书）；`wuming_cycles.{hh,cc}`、`contracts/`、`docs/` 未动。
2. 三个工具运行结果与 2+N 一致（N=0/1/3 至少三点），给输出。
3. **可达 FAIL**：把某一处改回 `1 + N` ⇒ 该工具/断言红；`cp`+md5 还原后回绿。
4. 门控：`check-wuming-cycles`、`check-patch-tree`（gem5 段）、`check-component-changelog`、`check-knowledge-refs` 真实 rc=0。
5. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-006`），共享树只读。
