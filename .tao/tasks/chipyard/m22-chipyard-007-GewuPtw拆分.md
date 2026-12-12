# m22-chipyard-007: GewuPtw 拆分（TLB / walker / 维护引擎）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-006`（规格 Accepted，模块/接口/参数面定稿）
**可并行分片**：否（`dadao-gewu` 与 `dadao-wuming` 同补丁集，单写者）
**预估**：16–24 h
**档位**：大改（组件 + 契约语义回归，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-chipyard-006` Accepted

## 背景

- `WumingPtw` 是一个 18 态 FSM，混了四件事：TLB 查表（`sIdle`/`sHit`）、两级走查（`sL1*`/`sL2*`）、淘汰写回（`sEv*`）、`cfx_ptw` 维护命令（`sCmd*`）。
- 用户裁定（2026-12-12）：Gewu 拥有机器状态（含 TLB 内容与维护）；核只保留程序可见状态与执行时序。功能划分清晰优先，复杂操作走 MCP；频率初定 40 MHz（不足可 20 MHz）。
- **用户裁定（2026-12-12）**：`ADR-0069` D3 就地修订为「Gewu 拥有机器控制状态与 cfx 实现，数组实例化在 tile 内、数据通路直连核」；`rd`/`rf` 端口取 **2R1W**（`rrrr` 仅两个目的都非 `rd0` 时多一拍）；`MemUnit` 等访存采用 **stall 到 resp**；`GewuUart`/`GewuBlk`/`GewuLlc` 本期**只定义端口**；取指方案与时间源仍待定，不影响本任务（TLB/walker/维护）。
- 契约约束：`contract-tlb` TLB-01（TLB 属 cfx_ptw）、TLB-17（clean 保留 / invalid 不写回删除 / flush 回写后删除）、TLB-19/21/23（编码、判序、三档范围）、TLB-37（同步完成、遇错即停、回写失败不删除）。

## 目标

1. 在 `dadao-gewu` 新建参数化模块：
   - `GewuTlb`：匹配键、命中检查、条目内容、四种 flush 语义、A/D 挂起位；参数 `nSets`/`nWays`/`nSuperEntries`/访问端口数。
   - `GewuWalker`：两级页表走查，MCP（`start`/`done`），单次一个 walk；不做淘汰写回。
   - `GewuTlbCmd`：`probe`/`clear`/`kill` 执行体（范围三档、`ASID_ANY`/`G`），同步完成语义。
   - 顶层 `GewuPtw`：连接上述三块 + `GewuFile` 的寄存器面；参数含 `maxOutstandingWalks`（wuming=1）、PTE 缓存（Vast 默认 2 组 × 8 路、PLRU、只缓存叶子 PTE；Tiny 无 PTW）。
2. 从 `WumingPtw` 搬迁实现，**语义不变**（TLB-01…37）；`WumingCore` 只保留：查表请求/响应、walk 请求、维护写译码；不得出现核名分支。
3. 端口形态按 `m22-chipyard-006` 规格：I/D 两请求者仲裁（参数可配为单请求者）、`req`/`resp`、`walk` 到访存、`cmd`/`done`。
4. 回归：`run_arch --cfx 4 --platforms chipyard` 22/22、`--cfx 5` 不回归、Tiny/TinyFPGA 生成物 strip 后等价；资源/时序记录（频率门限不在本任务）。
5. **可达 FAIL ≥2 路**：① `flush` 改成 `invalid`（不回写）⇒ A/D 回写用例红；② 回写失败仍删除条目 ⇒ TLB-37 用例红。`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 结构：贴新模块文件、端口清单、状态表；`grep` 证明 `WumingPtw` 中走查/维护已搬空（或只剩壳）。
2. 语义：`arch-ptw` 22/22；`cfx4` 两平台（qemu,chipyard）PASS；TLB-37 同步完成/遇错即停有专门用例或注入证据。
3. 可达 FAIL ≥2 路（见目标 5），注入/还原 `cp`+md5。
4. 参数面：wuming profile 参数落 `GewuParams`；无核名分支（`grep` 证据）。
5. 时序/资源：综合记录（LUT/FF/BRAM/DSP、WNS），按实测报告，不设下限。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-007`；补丁只 `make_patch`。
- 不改 `spec/`/`contracts/` 语义与版本号；不改 cache（008 负责）。
- **本项目没有 Rocket L2TLB**：PTE 缓存是独立小缓存（Vast 2 组 × 8 路、只叶子 PTE、PLRU），不含 non-leaf `pte_cache`/多级结构；Tiny 无 PTW。不做两阶段翻译。
- 板级操作遵循 `docs/Process-07`：烧录/JTAG 可远程自动；上下电/拔插/复位须用户确认。
- 完成区不写运行期路径。

## 待裁定

- I/D 是否共用一条 walk 端口（顺序核默认共用）；wuqing 的 I/D 双请求者只留参数，不实现。
- `GewuWalker` 的 MCP 拍数预算初值（如 2 级 × 若干拍），由规格定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
