# m19-gem5-007: `swym` 2+N 收口（compare_chipyard 代码 + b6 注释）

**模块**：gem5
**项目里程碑**：M19
**依赖**：`m19-gem5-006`
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待开始

## 背景

`m19-gem5-005/006` 把行为层与工具链对齐到契约 `swym` = **2+N**。复核又发现两处仍写 1+N：

1. `tools/gem5/compare_chipyard.py` 的 `model_total_cycles` 对 `swym` 仍 `return 1 + …` —— 这是**代码行为**（不是注释），会让「chipyard 实测 vs 模型」的对比对 swym 例恒差 1 拍，可能把真实差异判成模型错。
2. `components/gem5/patches/src/arch/dadao/exec/b6.{hh,cc}.patch` 的 swym 注释仍写 `total 1 + N cycles`（注释，非行为）。

## 目标

1. `tools/gem5/compare_chipyard.py::model_total_cycles` 的 swym 分支改为 `2 + N`（与 `wuming_latency.hh` 的 `extra = 1 + N`、gem5 `execute()` 已花 1 拍的口径一致）。
2. `b6.{hh,cc}.patch` 的注释改 `2 + N`；若这两份是生成/导出物，按仓库既有方式重导出（`make_patch.py`），index 一致。
3. 检查是否还有其它 `1 + N`/`1+N` 的 swym 口径（全仓 grep，列出命中并逐条判定：行为/注释/历史记录；历史记录不改）。

## 验收（逐条贴真实 rc/输出）

1. `grep -rn "swym" tools/gem5/*.py components/gem5/patches/src/arch/dadao/ | grep -n "1 *+ *N\|1+N"` 只剩历史/changelog 类命中，其余为 0；给最终 grep 输出。
2. `compare_chipyard.py` 对 swym 例的模型周期 = 2+N（给 N=0/1/3 三点的函数输出，或对一条真实 swym 例跑一次对比并贴差值）。
3. 可达 FAIL：把 `model_total_cycles` 改回 `1 +` ⇒ 断言红；`cp`+md5 还原回绿。
4. 门控：`check-wuming-cycles`、`check-patch-tree`（gem5 段）、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` 真实 rc=0。
5. 证据脚本按 `docs/Process-07 §5a'` 用 cwd 推根（主工作树 cwd ⇒ rc=2）。
6. 不改 RTL/spec/契约、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 gem5 树（`tools/infra/private_source.sh gem5 m19-gem5-007`），共享树只读。
