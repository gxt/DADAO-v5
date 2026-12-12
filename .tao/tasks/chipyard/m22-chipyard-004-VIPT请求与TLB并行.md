# m22-chipyard-004: VIPT 请求与 TLB 并行（cfx5 时延）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-003`（已验证：L1 16 KiB/VPO 索引、LLC 256 KiB、单写口 lineStore、板上 cfx5 基本探针）
**可并行分片**：否（核 cache 请求/响应协议，单写者）
**预估**：8–16 h
**档位**：大改（协议 + 综合/板上，复核 ≤60 min）
**状态**：待开始
**派发条件**：无

## 背景

`m22-chipyard-003` 已把 L1 改为 16 KiB/侧、索引取 VPO（`vaddr[10:6]`）、tag 用 PA、LLC 256 KiB，并通过 50 MHz 综合与板上 cfx5 基本探针。但 reviewer F1 指出：**请求仍在 `sMreq`（TLB 翻译完成后）才发**（`dc.io.core.req.valid = directValid && memCacheRoute`、`directValid = state === sMreq`；I 侧同样），相对 PA 索引**零周期收益**；store hit 还多 1 拍（`sHitWr` 寄存阶段）。

用户裁定：**返工，真正并行**——把 cache 请求提前到 `sXlate`，用 VPO 索引与 TLB 并行，PA 到齐后比 tag；这是独立增量，单立本任务。

## 目标

1. **请求提前到 `sXlate`**：
   - 翻译完成前用 VA 的 VPO 发起 cache 读（index=`gaddr[10:6]`）；
   - TLB 出 PA 后用 PA tag 比较；命中直接返回数据，不再等完整 `sMreq` 往返；缺失走现有 fill（PA 访存）；
   - I 侧取指同样：VPO 索引提前发起，PA 到齐比 tag。
2. **改 `WumingCache` 请求/响应协议**：request 带 `vaddr`/PA 两段，ready/valid 时序支持「先按 VPO 读、PA 到齐比 tag」；不得只改索引字段。
3. **store hit 的额外 1 拍**：尽量去掉（`sHitWr` 与并行读合并）；若不可去，给出拍数/结构理由。
4. **时延收益证据**：给出 hit 路径拍数或 trace 前后对比（相对 003 的基线），不能只说结构改了。
5. **重综合/重烧/回归**：50 MHz 综合（目标 LUT < 203,800、WNS ≥ 0）、`fire` 板上 cfx5 探针、`run_arch --cfx 5`、Tiny/TinyFPGA 不变。
6. **可达 FAIL ≥2 路**：① 请求提前但索引仍用 PA（或 index 不随 VA）⇒ 结构/时延断言红；② tag 比较用 VA 而非 PA ⇒ 错误命中；`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 协议/结构：贴 `sXlate` 提前请求的 RTL 片段（`req.valid`、`vaddr`/PA 两段、tag 比较）；store hit 拍数。
2. 时延：hit 路径拍数/trace 前后对比（相对 003），证明有收益（或如实说明无收益的原因）。
3. 综合：50 MHz `EXIT=0`/`FLOW_OK`；LUT/FF/BRAM/DSP、WNS/TNS、DRC、bit md5；无 `Synth 8-2913/8-2914/8-5743`。
4. 板上：`fire` 新 attempt，cfx5 探针 PASS；`cache_exist=0x3`、I/D 使能、维护命令；`EXITBLOCK`/签名。
5. 回归：`run_arch --cfx 5 --platforms qemu,chipyard` rc=0；Tiny/TinyFPGA 生成物 strip 后等价；Vast 差异说明。
6. 可达 FAIL ≥2 路（见目标 6）；注入/还原 `cp`+md5。
7. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
8. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-004`；补丁只 `make_patch`。
- 不改 spec/契约（`CACHE-02` PA 键语义不变：索引 VPO、tag PA）；不改 cfx0/2/32。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-chipyard-004-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 完成区不写具体运行期路径。

## 待裁定

- 并行粒度：D-cache 命中是否可以在 TLB 出 PA 的同一拍返回；I-cache 取指与 ITLB 的并行深度。
- store hit 的 `sHitWr` 是否必须保留（单写口可综合化代价）；默认尝试去掉，不可去则写明。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
