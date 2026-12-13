# m22-chipyard-011: wuming 重整 B（去 M21 时序切段，简单指令执行 1 拍）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-010`（已验证：取指/端口/访存 MCP 稳定）、`m22-chipyard-006`（切段分类与简单指令定义）
**可并行分片**：否（`WumingCore` 主 FSM 单写者）
**预估**：32–48 h
**档位**：大改（微架构 + 全量回归，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-chipyard-010` 已验证

## 背景

- M21 为压时延给 wuming 加了多刀切段：写回级寄存（`016`）、译码/操作数读切段（`017`）、fpSlow 舍入切段（`018`）、入口加一拍（`041`）、控制转移拍重排（`029`）等；`add.si` 因此从 1 拍变成 3 拍。
- 用户 2026-12-12 裁定：这些时序切段由 wuqing 接手；wuming 现在要**功能清晰**——简单指令执行 1 拍，复杂操作走 MCP。
- 结果口径：简单指令 = 取指（`m22-chipyard-010` 定的方案）+ 执行/写回 1 拍；乘/除/FP/慢路径 = 多周期单元（`start`/`done`）；访存 = `MemUnit` MCP。

## 目标

1. 按 `m22-chipyard-006` 的分类，**回退纯时序切段**：写回级寄存、译码/操作数读切段、入口加拍、控制转移重排；保留功能必需的多周期（除法迭代、FP 多级/慢路径）并统一为 MCP 握手。
2. 简单指令目标：执行 + 写回同拍（不做额外寄存级）；`cs.*`/`rrrr` 靠 `m22-chipyard-010` 的端口面保持 1 拍。
3. 多周期单元统一 `start`/`done`：`mul`/`div`/`fpArith`/`fpSlow`/`fpMisc`；核在等待时不拆额外的写回级。
4. 更新周期口径：`docs/core-wuming-cycle-model.md` 的逐族拍数按新实现重标；`sdd/data/wuming-cycles.yaml` 由既有生成器重生成（若仍被测试消费）；注明与 gem5 timing 退役无关。
5. 回归：`run_arch --cfx 4/5`、`tests/inst` 代表集、Tiny/TinyFPGA 等价；Vast 差异说明。
6. **可达 FAIL ≥2 路**：① 把写回级寄存加回 ⇒ 简单指令拍数断言红；② 去掉除法的 `done` 等待 ⇒ 结果错/断言红。`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 分类表：每个 M21 切段标「已回退/保留为 MCP」，逐条给 RTL 依据。
2. 拍数：`add.si`、`cs.*`、`rrrr`、`ld/st`、`mul`、`div`、FP 代表指令的实测拍数（Tiny/Vast），与旧值对比。
3. 回归全绿（见目标 5）；周期文档与生成表的更新证据。
4. 可达 FAIL ≥2 路（见目标 6），注入/还原 `cp`+md5。
5. 资源/综合记录（不设 WNS 门限）。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-011`；补丁只 `make_patch`。
- 不改 ISA/ABI/`sdd/spec/`/`sdd/contracts/` 语义与版本号；不改 Gewu 语义。
- 不追频率；不恢复 8-beat 队列；不新增流水级。
- 完成区不写运行期路径。

## 待裁定

- FP 多级（`fpArith`/`fpSlow`）保留内部流水还是改成纯 MCP 串行；默认保留内部结构、用 `start`/`done` 包住。
- 周期文档重标是否需要用户逐条确认（涉及知识口径）；默认改完在完成区列出差异，等 reviewer 核对。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
