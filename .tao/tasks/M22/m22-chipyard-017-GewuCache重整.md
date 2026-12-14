# m22-chipyard-017: GewuCache 重整（Rocket s1/s2 与独立引擎边界）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-016`（已验证：PTW 边界定稿）
**可并行分片**：否（`dadao-gewu` 补丁集单写者）
**预估**：24–32 h
**档位**：大改（HDL，复核 ≤90 min）
**状态**：待开始
**派发条件**：`m22-chipyard-016` 已验证

## 背景

- 当前 `GewuCache` 命中固定 3 拍，但请求/阵列/响应与 PTW 页表读、A-D 更新、refill/writeback/maint 之间的输出未全寄存，是 015 断点表里 21.6 ns 路径的后半段。
- Rocket `NBDcache.scala`：`s1_valid = RegNext(req.fire)`、`s1_req = Reg(...)`；s2 做 tag/响应；refill/probe/release 独立；对外 `HellaCache` req/resp。

## 目标

1. 按 015 规格重整 `GewuCache`：`req` 进 `s1_req` 寄存 → 阵列/tag 读 → `s2` 比较/响应；`resp` 寄存后回核；refill/writeback/maint 各自请求/响应的寄存与仲裁；与 PTW 的页表读口有寄存/Queue；`memData` 不再从 cache/PTW 组合直连。
2. 语义不变：`sdd/contracts/contract-cache.md` CACHE-01…29（VPO 索引/PA tag、clean/invalidate/flush、同步完成、cache-model）；命中拍数按新结构实测并记录（允许变化）。
3. 回归：`run_arch --cfx 5`（3 PASS + 1 GAP）、`--cfx 4` 不回退、arch-cache 全量 RTL、Tiny/TinyFPGA 等价；板上 cfx5 留 019 或按可用 bit 冒烟。
4. 可达 FAIL ≥2 路：① tag 比较改用 VA ⇒ 错误命中；② `invalidate` 改成 `flush` ⇒ 维护用例红；③（可选）去掉 s1_req 寄存 ⇒ 结构断言红；`cp`+md5 还原后绿。
5. 记录资源、综合时序（不设 WNS 门限）。
6. 文档同步 `docs/core-gewu-machine-state.md` 的 Cache 部分；不改 sdd/spec/contracts。

## 验收（逐条贴真实 rc/输出）

1. 结构：s1/s2 寄存器、引擎队列/仲裁位置；`grep` 证明无 PTW/cache→core 组合直连。
2. 回归：arch-cache 全量、cfx5/cfx4、Tiny 等价；`run.sh`/`--inject` rc=0。
3. 可达 FAIL 两路，注入/还原 `cp`+md5。
4. 综合/资源记录；9 门控 + manifests rc=0。
5. 不提交 git；完成区 ≤30 行；不写运行期路径；无任务号进入代码。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-017`；补丁只 `make_patch`。
- 不改 ISA/ABI/sdd 语义；只改 Gewu Cache 结构。
- 与 `m22-testcases-007` 并行：不要改 `GewuFile.scala.patch`（007 有修复）；如需改需在完成区报告。
- 完成区不写运行期路径。

## 待裁定

- 命中拍数在 s1/s2 下的固定值（015 给建议）；由实现实测回填。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
