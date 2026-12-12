# m22-gem5-001: DadaoNodeTlb 替换策略改 PLRU（与 Rocket 同构）

**模块**：gem5
**项目里程碑**：M22
**依赖**：无（`sim/gem5`；参考 `m22-chipyard-007` 的 TLB/PTE 缓存几何）
**可并行分片**：否（`sim/gem5` 单写者）
**预估**：4–8 h
**档位**：中改（模型 + 探针，复核 ≤40 min）
**状态**：待开始
**派发条件**：无

## 背景

- **RTL 侧**（`WumingTlb`/`GewuTlb`，`m22-chipyard-007`）按用户 2026-12-12 裁定改用 **Rocket 同构替换**：普通页 `SetAssocLRU(..., "plru")`、超页 `PseudoLRU`，替换时**无效项优先**（Rocket `replacementEntry`）。
- **gem5 侧**（`sim/gem5/patches/src/arch/dadao/node_tlb.cc`）目前是 **age 列真 LRU**，日志也打印 `replacement=LRU`；`DadaoNodeTlb` 的注释写「形状与 RTL 镜像」。
- 用户裁定：gem5 也改为 PLRU，保持仓库「形状镜像」自洽。替换策略不属于架构状态、不影响功能结果；本任务只改替换算法与描述，不改地址转换/权限/异常语义。

## 目标

1. `DadaoNodeTlb` 普通页（2 组 × 8 路）改用 **PLRU**（树形伪 LRU，与 Rocket `SetAssocLRU("plru")` 同构）；超页（4 项全相联）用 **PseudoLRU**。
2. 替换选择保持 **无效项优先**（有无效项时不用 PLRU way）。
3. 去掉 age 列及其更新逻辑；更新 `node_tlb.cc`/`node_tlb.hh`/`DadaoNodeTlb.py` 的注释与日志（不再写 `replacement=LRU`）。
4. 不改 TLB 几何（2 组 × 8 路 + 4 超页）、不改匹配键/权限/A-D/异常。
5. **可达 FAIL ≥1 路**：构造同组 9 个页的访问序列，按 PLRU 预测被淘汰的页；把实现改回 LRU ⇒ 淘汰页不同/走查次数不符 ⇒ 探针红；恢复后绿（`cp`+md5）。
6. 回归：现有 gem5 DADAO 功能用例代表集（Vast/Tiny 的 TLB/arch 探针）结果不变；`sim/gem5` 补丁集门控 rc=0。

## 验收（逐条贴真实 rc/输出）

1. 代码：PLRU/PseudoLRU 实现位置、无效优先证据；`grep` 证明 age 列与 `replacement=LRU` 已删。
2. 探针：9 页同组序列的淘汰顺序与 PLRU 预测一致；LRU 注入时红、还原后绿（`cp`+md5）。
3. 功能回归：gem5 Vast/Tiny TLB/arch 代表集 rc=0，签名/退出与改前一致。
4. 门控：`check-patch-tree`（gem5 段 0 problem）、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；gem5 用 `private_source.sh gem5 m22-gem5-001`；补丁只 `make_patch`。
- 不改 ISA/ABI/spec/contracts；不改功能语义；只改替换算法与描述。
- 代码/注释不新增任务号；注释只写事实。
- 完成区不写运行期路径。

## 待裁定

- 超页 4 项是否也用 PseudoLRU（Rocket 是），还是保持顺序替换；默认 PseudoLRU。
- 是否需要同时补 gem5 的 PTE 缓存——**不在本任务**；本项目没有 Rocket L2TLB，gem5 仍无 PTE 缓存，功能不受影响。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
