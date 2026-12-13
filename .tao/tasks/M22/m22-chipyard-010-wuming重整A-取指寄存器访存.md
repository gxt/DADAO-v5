# m22-chipyard-010: wuming 重整 A（取指 / 寄存器端口 / 访存 MCP）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-006`（规格定稿：取指方案、端口面、MemUnit 接口）、`m22-chipyard-005`（写口 probe 结果）、`m22-chipyard-009`（已验证：Gewu 外设与 cache 接口稳定）
**可并行分片**：否（`WumingCore`/`WumingRegFile` 单写者）
**预估**：24–32 h
**档位**：大改（组件 + 协议 + 回归，复核 ≤60 min）
**状态**：待开始
**派发条件**：`m22-chipyard-009` 已验证；取指 0 项、`rd`/`rf` 2R1W、`MemUnit` stall 已由用户裁定

## 背景

- 用户 2026-12-12 裁定：先重整 wuming 并测简单指令实际延迟，再定频率；Tiny/Vast 存储相关单独划拍；**8-beat 取指单元删除，取指方案取 0 项（无缓冲、每指令直接取指，Tiny 2 拍/条、Vast 3 拍/条）**；`rd`/`rf` 端口按用户 2026-12-12 裁定：**`rd` 2R1W、`rf` 2R1W**（`rrrr` 仅当两个目的都非 `rd0` 时多一拍；通常一个为 `rd0` ⇒ 1 拍；`ftfma` 三源读 ⇒ 多一拍）。
- 现状：`WumingParams.fetchDepth = 8`（8 B/项，64 B）；`WumingRegFile` 为 `rd`/`rb`/`rf` 2R1W、`ra` 1R1W；`cs.*` 需 3 个 `rd` 读、`rrrr` 需 2 个 `rd` 写，现各多花 1 拍；`ld/st` 与执行/总线等待混在同一 FSM。
- 目标形态：取指、执行、访存三段职责分明；访存走显式 MCP；寄存器端口按「一指令一拍」定，端口不够才是例外。

## 目标

1. **取指**：删除 8-beat 队列；按 `m22-chipyard-006` 的裁定实现「直接取指」或「1 项 fetch-word 寄存器」；Tiny 与 Vast 分别给出简单指令取指拍数；分支/redirect 后首条取指路径明确。
2. **寄存器端口**：按用户裁定实现 **`rd` 2R1W、`rf` 2R1W、`rb` 2R1W、`ra` 1R1W**；`cs.n/z/p` 先读条件、再读被选源（两次单读，2 拍）；`cs.eq/ne` 先同拍读两个条件、再读源（2 拍；源与条件重合时 1 拍）；`rrrr` 仅当两个目的都非 `rd0` 时 +1 拍（一个为 `rd0` 仍 1 拍）；`ftfma`/`fofma` 三源读 +1 拍；`rd0`/`rb0`/`rf0`/`ra0` 特例在端口层正确处理。
3. **访存 MCP**：新增/收敛 `MemUnit` 接口（`req`/`gnt`/`resp` + 异常/越界）；Tiny 接 SRAM、Vast 接 `GewuCache`；`ld/st`/`ldm`/`stm` 按完成握手，不再用固定拍数模拟。
4. **不回归**：`run_arch`（cfx 4/5 代表集）、`tdd/inst` 代表集、Tiny/TinyFPGA 生成物 strip 后等价；Vast 行为差异说明。
5. **资源/时序记录**：LUT/FF/BRAM/DSP；综合（频率不设门限，定频在 `m22-chipyard-012`）。
6. **可达 FAIL ≥2 路**：① 取指仍走 8-beat 队列（或预取）⇒ 结构/拍数断言红；② `rd` 少一个写口仍按单拍双写 ⇒ `rrrr` 结果错/断言红。`cp`+md5 还原后绿。

## 验收（逐条贴真实 rc/输出）

1. 结构：新取指路径、端口面、`MemUnit` 接口的 RTL 片段；`grep` 证明 8-beat 队列已删。
2. 拍数：简单指令（取指 + 执行）在 Tiny/Vast 的实测拍数；`cs.*`/`rrrr` 是否仍多拍；访存 hit 的 MCP 拍数。
3. 回归：`run_arch --cfx 4/5 --platforms qemu,chipyard`；`tdd/inst` 代表集；Tiny/TinyFPGA 等价。
4. 可达 FAIL ≥2 路（见目标 6），注入/还原 `cp`+md5。
5. 资源/综合记录（不设 WNS 门限）；**第二 `rd` 写口的资源/时序必须实测**（005 的 <200 LUT 是结构推算），并给前后对比。
6. 门控：`check-patch-tree` chipyard 段 0 problem、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0。
7. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-chipyard-010`；补丁只 `make_patch`。
- 不改 `sdd/spec/`/`sdd/contracts/` 语义与版本号；不改 Gewu 语义。
- 不追 50/100 MHz；频率由 `m22-chipyard-012` 实测决定。
- 完成区不写运行期路径。

## 待裁定

- 取指是否保留 1 项 fetch-word（规格推荐项）；默认按规格结论执行。
- `ra` 是否也升到 2R1W（`ret`/RAS 是否同拍多读）；默认按规格的逐族统计定。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
