# m22-chipyard-008: GewuCache 拆分（阵列 / refill / 写回 / 维护）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-007`（已验证：`GewuPtw`/`GewuTlb`/`GewuWalker` 接口定稿）
**可并行分片**：否（`dadao-gewu`/`dadao-wuming` 同补丁集，单写者）
**预估**：24–32 h
**档位**：大改（组件 + 协议 + 板上，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-chipyard-007` 已验证

## 背景

- `WumingCache` 是一个 17 态 FSM，混了查表（`sIdle`/`sLook`/`sHitWr`）、淘汰（`sEvict*`）、填充（`sFill*`）、write-through（`sWt*`）、维护命令（`sCmd*`/`sScan*`），外加 `m22-chipyard-004` 为压时延加的 `sPreWaitPa` 与 `pre/pa/preAbort/preCancel`。
- 用户裁定（2026-12-12）：Gewu 拥有 cache 内容与维护；`rd`/`rf` 取 2R1W、取指 0 项、`MemUnit` stall、PTE 缓存归 `GewuPtw`（2×8 只叶子）；**不再乱拆拍**，功能清晰优先；40 MHz 不足可 20 MHz；已有切段由 wuqing 接手。因此本任务**允许命中拍数回到 2–3 拍**，不以 004 的 −2 拍为验收目标。
- 契约约束：`contract-cache` CACHE-01（维护属 cfx5）、CACHE-09/19/20（clean/invalidate/flush × I/D 侧）、CACHE-24（同步完成、无 busy/done）、CACHE-27（`cache-model` 维度）；索引 VPO、tag PA（VIPT 结构保留）。

## 目标

1. 在 `dadao-gewu` 新建 `GewuCache`（I/D 两实例）+ 子引擎：
   - tag/data 阵列（参数 sets/ways/line/端口数）；
   - refill 引擎（按行填充，MCP）；
   - writeback 引擎（脏行回写，含失败处理）；
   - 维护引擎（clean/invalidate/flush × all/单行/区间 × I/D 选择，同步完成）；
   - 顶层仲裁：核 `req`/`resp` 与维护命令互斥。
2. 从 `WumingCache` 搬迁，语义不变（CACHE-01…29）；`WumingCore` 的 LSU/IFU 只发 `req`/`resp`，不再驱动 cache 内部 `pre/pa`。
3. 删除时序补丁：`sHitWr`、`pre/pa/preAbort/preCancel`、`sPreWaitPa`；VPO 索引与 PA tag 比较放回 cache 内部（VIPT 结构保留），命中固定 2–3 拍，由参数/常量决定并写入文档。
4. 维护命令与 `cfx5` 寄存器面（`GewuFile` 的 `cache_exist`/`enable`/`ctrl`/`addr_*`）按 CACHE-27 连接；`cache-model=off` 语义不变。
5. 回归：`run_arch --cfx 5`（含 arch-cache-002 时延记录，报告新固定拍数）、`--cfx 4` 不回归、Tiny/TinyFPGA 等价；板上 `fire` cfx5 探针 PASS。
6. **可达 FAIL ≥2 路**：① tag 比较改用 VA ⇒ 错误命中；② `invalid` 改成 `flush`（写回）⇒ 维护用例红。`cp`+md5 还原后绿。
7. **文档同步**：更新 `docs/core-gewu-machine-state.md` 的 `GewuCache` 模块/状态/端口；同时修正 `m22-chipyard-007` 留下的文档与实现不一致（A/D 回写归 `GewuTlbAd`、维护状态 `sScan/sWbWait/sDone`、`GewuPtw` 有 4 态、去掉不存在的 `withD` 参数）。

## 验收（逐条贴真实 rc/输出）

1. 结构：新模块文件、端口清单、状态表；`grep` 证明 `WumingCache` 已搬空（或只剩壳）、`pre/pa` 端口已删。
2. 语义：`arch-cache` 全量 PASS；`run_arch --cfx 5` rc=0；CACHE-24 同步完成有证据；`cache-model=off` 路径不变。
3. 拍数：hit 路径固定拍数与 004 的 190→188 对比如实记录；说明低频下以清晰为先、允许回退。
4. 可达 FAIL ≥2 路（见目标 6），注入/还原 `cp`+md5。
5. 综合：记录 LUT/FF/BRAM/DSP 与 WNS（不设下限；40 MHz 基线在 `m22-fpga-003` 收口）。
6. 板上：`fire` 新 attempt，cfx5 探针 PASS（`cache_exist=0x3`、I/D 使能、维护命令、寄存器往返）。
7. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
8. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-008`；补丁只 `make_patch`。
- 不改 `spec/`/`contracts/` 语义与版本号；不改 PTW（007 负责）。
- 不追 50 MHz/100 MHz 时序；不引入非阻塞/MSHR（wuxing 参数只留位）。
- 板级按 `docs/Process-07`：烧录/JTAG 可远程自动；上下电/拔插/复位须用户确认。
- 完成区不写运行期路径。

## 待裁定

- 命中拍数取 2 还是 3（取决于 tag 比较是否与数据选择同拍）；默认 3 拍，结构最直观。
- 维护引擎是否复用 refill/writeback 的端口，还是独立读口；默认复用 + 仲裁。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
