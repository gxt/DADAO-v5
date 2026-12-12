# m22-gem5-001: DadaoNodeTlb 替换策略改 PLRU（与 Rocket 同构）

**模块**：gem5
**项目里程碑**：M22
**依赖**：无（`sim/gem5`；参考 `m22-chipyard-007` 的 TLB/PTE 缓存几何）
**可并行分片**：否（`sim/gem5` 单写者）
**预估**：4–8 h
**档位**：中改（模型 + 探针，复核 ≤40 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内 `run.sh --inject` rc=0（顶层 31 项 PASS；注入段 2 项为预期 FAIL）。替换探针 30/30：普通页（2 组 × 8 路，同组 9 页）淘汰页 = 4、超页（4 项全相联，5 项）淘汰页 = 2，均与同文件内 Rocket `PseudoLRU` 转写预测一致；改前 LRU 产物注入 ⇒ 普通页/超页淘汰页变 0/0（探针 rc=1），`cp`+md5 还原（`4039e889…`）后回绿 30/30。功能回归：`run_arch --cfx 4 --platforms gem5` 22/22；Tiny hmon 304 checks/64 records PASS；与改前 `gem5.opt` 逐 case 签名/rc 差 0。门控：`check-patch-tree`（私有源根）120 patches、0 problem；`--source-state` gem5 OK；`check-component-changelog`/`check-index-blobs`/`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` rc=0。
**修改文件**：`sim/gem5/patches/src/arch/dadao/{node_tlb.cc,node_cfx.hh,node_cfx.cc,DadaoNodeTlb.py}.patch`（私有树 `make_patch.py` 重导出，4 written / 116 unchanged，`series` 120 行不变）、`sim/gem5/README.md`、`sim/gem5/changelog.md`、`sim/tools/gem5/check_node_tlb_plru.py`（新）、本任务书。
**验收结果**：逐项输出见运行期证据目录内 `run.sh`（source 5 项、probe 4 项、arch 2 项、tiny 2 项、baseline 2 项、gate 10 项）。PLRU 实现位置：`node_tlb.cc` 的 `plruSubtreeWay`/`plruSubtreeTouch`/`plruWay`/`plruTouch`/`plruVictim`（无效项优先循环在 `plruVictim` 首段，全有效才取树 way）；状态 `NodeState::{itlbPlru,itlbSpPlru,dtlbPlru,dtlbSpPlru}`（`node_cfx.hh`）复位清零（`node_cfx.cc`）。`grep` 证明 age 列（`itlbLru`/`dtlbLru`）与 `replacement=LRU` 已删（source 段 0 命中），启动横幅为 `replacement=PLRU`。
**新发现/坑**：① 8 路顺序填充 0..7 后 PLRU 与 LRU 受害者同为 way0（状态全零），访问序列必须重触中间页（1..ways/2−1）才能区分；探针在两者重合时显式 rc=2，不静默通过。② 同组页面要求 VA[16] 恒定，stride = `1<<(set_shift+log2(sets))` 而非页大小。③ 淘汰页用 `*.dtb.misses` 逐候选差分观测（base 段 = 相同前缀），不依赖 A/D 回写副作用；每候选需独立 outdir，stats 才可归属。④ 超页段须先把 L1[4..8] 写成 5 个不同区（同一物理页）再整表失效，否则 body 自己的页表 store 会先占掉 4 项超页数组。
**遗留问题**：无（超页按任务「待裁定」默认取 PseudoLRU；gem5 仍无 PTE 缓存，不在本任务）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| PLRU 移植可能偏离 Rocket 的位布局/递归 | ✅已核 | 全状态枚举（8 路 128 态 × 8 way、4 路 8 态 × 4 way）对 Rocket `PseudoLRU` 转写逐项相等（一次性交叉检查，未入库） | 两文件输出 diff 为空；行为层探针再验（普通 4、超页 2） |
| `plruSubtree*` 只对 2 的幂成立 | ✅已核 | `node_cfx.hh` 加 `NodeTlbWays`/`NodeTlbSuperEntries` 的 2 的幂 static_assert | 私有树 build rc=0，断言编译期生效 |
| 探针可能恒真（PLRU/LRU 同结论） | ✅已核 | 序列重触中间页；预测与 LRU 受害者重合时脚本 rc=2 | 默认段 PLRU=4/2、LRU 产物=0/0，双向不同 |
| 淘汰页观测可能受 harness 干扰 | ✅已核 | 每候选独立 outdir 读 `*.dtb.misses`；base 前缀相同做差分；页表/数据页落区间外 | 注入 LRU 差分恰翻转 0/0，还原回 4/2 |
| 注释/文档是否含任务号或辩解型措辞 | ✅已核 | 只写 Rocket 契约名、不变量（无效优先、2 的幂）与树布局事实 | `grep` 无任务号；`check-knowledge-refs` rc=0 |
| 完成区/自审是否写运行期路径 | ✅已核 | 统一写「运行期证据目录内」 | `check-knowledge-refs` rc=0 |

**判决**：全部 finding 已核；探针、回归、门控、注入回绿均全绿，状态改「待验收」。

#### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内 `run.sh --inject`，rc=0、`RESULT: PASS`、顶层 `[PASS]` 31 项 / `[FAIL]` 0 项）：
- source 5 项 PASS：`replacement=PLRU` 1 处、age 列与 `replacement=LRU` 0 命中、`plruVictim` 首段无效优先 1 处、树 touch 4 处。
- probe：`SUMMARY checks=30 failures=0`、`normal evicted page: 4`、`super evicted page: 2`，14 次 gem5 运行 exit 全 0。
- arch `arch/exit=0`、`arch/pass-count 22/22`（json 22 case 全 PASS）；tiny `check_tiny_hmon: PASS (304 checks, 64 records)`；baseline `arch-exit=0`、`signature-diff=0`（基线段实跑，非 SKIP）。
- gate 10 项 rc=0：`check-patch-tree`（`gem5: 120 patch(es)`、`13 patch set(s), 538 patches OK`、problem 0）、`--source-state`（`gem5: OK … clean=True`）、changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks。
- inject 段：`inject/exit=1`、`normal/victim expected=4 actual=0`、`super/victim expected=2 actual=0`、`restore/md5 4039e889…`、`restore/probe-exit=0`、`restore/probe-summary 1`。

**独立注入（reviewer 自做，不经 run.sh 注入段）**：备份 md5 `4039e889…` → 用改前 LRU 产物（`81a46a36…`）替换被测 `gem5.opt` → 直跑探针 rc=1、`SUMMARY checks=30 failures=2`（normal 4→0、super 2→0）→ `cp` 还原 md5 回 `4039e889…` → 直跑探针 rc=0、30/30、淘汰页 4/2。

**算法核对**（从交付补丁抽出 `treeLevels/plruSubtreeWay/plruSubtreeTouch/plruWay/plruTouch` 编译全枚举：8 路 128 态、4 路 8 态，replace+touch 共 1192 项）：
- 三方逐项相等（`mismatches=0`）：① 抽出的 C++ 实现、② 探针内 Rocket `PseudoLRU` 转写、③ reviewer 按 `Replacement.scala` 位布局注独立重建的节点树模型（非递归位切片写法）。
- 位级对照：顶层位取 `state>>(n-2)`、子树位段 `[n-3:half-1]` 与 `[half-2:0]`、way 索引 MSB 置 `treeLevels(n)-1`，与 Chisel `Cat(state(tree_nways-2), …)` 一致；touch 的 `!way(msb)`、`way & subMask` 与 `get_next_state` 一致；叶子 `state&1` / `!way&1` 与 `get_replace_way(state(0))`、`!touch_way(0)` 一致。
- `plruVictim` 先扫 `!entries[i].valid`、全有效才 `plruWay<N>`；几何 `NodeTlbSets=2 / NodeTlbWays=8 / NodeTlbSuperEntries=4 / NodeTlbSetShift=16` 未动；补丁应用结果与私有源逐字节相同；旧→新全量 diff 的删除行仅 LRU/age/替换相关，未碰匹配键、权限、A-D、异常、`setPaddr`；age 列与 `replacement=LRU` 在 4 个补丁与源里 grep 0 命中。
- 探针判据独立性：预测只来自文件内 Rocket 转写 + 现场读源码几何，观测只来自 `*.dtb.misses` 逐候选差分，不从 gem5 结果反推，且与 reviewer 独立模型一致 ⇒ 非同源自比。

**约束核验**：未提交（HEAD 仍为派单 commit、`BASE..HEAD` 空、无新 commit）；变更集 = 未提交 8 项 = 4 个补丁 + README + changelog + 新探针 + 本任务书，`spec/` 与 `contracts/` 无改动；`check_task_number_refs` 对本任务变更集 0 命中；`series` 120 行未动；构建 `build-gem5.EXIT=0`。

**合并风险（architect 注意）**：master 已前进 4 commit（`3dd1bd910`），`git merge-base --is-ancestor master HEAD` rc=1 ⇒ **合并前必须先 rebase**；`sim/gem5/`（含 `patches/`、`series`、`changelog.md`）与 `sim/tools/gem5/` 相对 master 无他人改动（`git diff HEAD master -- sim/gem5` 为空）；但 master `3ef8fa751` 改过本任务书「待裁定」PTE 缓存一行、工作树仍是旧措辞，而本任务 diff 的 hunk 只落在状态行与完成区（未触该行）⇒ 预期无冲突，rebase 后须复核该行保留 master 措辞，禁止整文件覆盖。

**非阻断 finding**：① 探针运行在 `sim/tools/gem5/` 下留下 gitignore 内的 `__pycache__` 字节码文件，收尾可清；② 完成区数字与重跑一致（顶层 31 PASS、探针 30/30、arch 22/22、tiny 304 checks、gem5 120 patches），未见笔误。

**判决**：**Accepted** —— 验收命令块在 reviewer 重跑下全绿、算法与探针三方核对一致、约束无违反；rebase 为 architect 收尾动作。
