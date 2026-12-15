# m21-chipyard-058: wuqing MEM 辅助读口 → resBuf 长锥寄存/MCP

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-055`（重标）、`056`（综合记录提出）；同组件串行
**可并行分片**：否（`WuqingMemory`/`WuqingCore`/`WuqingId`/`WuqingRas` 接口）
**预估**：12–20 h（含一次两频综合记录）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点综合记录）

## 背景与口径

`m21-chipyard-056` 综合记录（只记录、非频率目标）：

- **50 MHz top-100 100/100** 同一族：`ex2mem_inst_reg → MEM 辅助读口（经 ID/RF/RAS）→ WumingClassify/打包 → mem/resBuf_*_data_reg`，worst `ex2mem_inst_reg[11] → mem/resBuf_13_data_reg[8]` **18.079 ns / 30 级 / route 84.3%**（周期 20 ns，WNS +1.832，但路径逼近 50 MHz 周期）；
- **100 MHz top-100 5/100** 同族 `ex2mem_cfx → mem/resBuf_*_data` **12.593 ns**（另 94 条为 ID 单拍锥，属 059/待裁定，不在本件）；
- 按用户 2026-12-14 口径：50 MHz 不是可接受退化目标；出现接近 50 MHz 的长路径/应寄存或 MCP 的跨模块组合锥，必须按结构问题修复（不是降频理由）。100 MHz 不作目标，但结构清晰化（寄存/MCP 边界）是本里程碑目标。

## 目标

1. 先做锥分解：用 `m21-chipyard-056` 的网表/报告或 fresh routed 报告逐段分解 `ex2mem_inst/cfx → aux 读口（ID/RF/RAS）→ classify/打包 → resBuf write`，区分「跨模块（MEM→ID/RF/RAS→MEM）组合读」与「级内打包」；对照 Rocket 结构选最小改法。
2. 结构修复方向（按分解选，优先最小、尽量 0 拍；允许改拍数但必须显式重标受影响项）：
   - 在 MEM 辅助读口加寄存/MCP 边界（地址/请求寄存→响应用寄存值→打包/resBuf 写分拍；或把辅助读提前到前一拍捕获寄存值，参考 046 旧 `auxCaptured` 思路但按新结构不恢复其旧实现）；
   - 不得把 Gewu 端口/内存端口拉进新组合锥；保持 052 的 MEM 三子块（Single/Iter/Except）边界、`resBuf` 流式取用/部分生效语义、`curValid/curDstInfo` 覆盖与 `in.ready` WB 空才接受。
3. 语义零差：275/275 签名 + 40/40 trace 零差；块复制/分类/窄元素打包/跨 beat/部分生效 fault 位置/`ldm/stm`/`lr`/`sc`/MemRAS/spill 等全部不回退。
4. 结构判据：修复后该族在 fresh 50 MHz top-100 消失或显著下降；100 MHz 同族消失；无新跨模块组合长锥；路径族归类记录（不宣称 100 MHz 达标；50/100 只记录）。
5. 若改拍数：重测受影响 S 项/275 周期并回写 `docs/core-wuqing-microarch.md`（`WuqingParams` 若需改同步，`sdd/` 零改不升版本），否则保持 055 重标值并注明 0 拍。

## 验收

1. 275/275 签名 + 40/40 trace 零差；定向 MEM/块复制/分类/窄元素打包/部分生效/Malformed fault info/跨 beat 目标专项三态（post/源回退/`cp`+md5 还原）；注入（去掉新寄存/MCP 边界或恢复旧组合路径）⇒ 锥回来/断言红，`cp`+md5 还原回绿。
2. 结构证据：锥分解表、修复前后 top-100 族计数、50 MHz 与 100 MHz WNS/TNS/资源/top 族记录（fresh gen-collateral、payload id、`check-patch-tree` 0 problem、`--source-state` base+1 clean/content=OK，输入绑定不得用旧网表）；50 MHz 路径显著改善且不再贴近周期；若仍有应寄存/MCP 长路径，登记说明。
3. 输入绑定：改后从交付源重建 verilog+SoC sim，证据 SV 与私有树新构建逐 md5 对账（禁同源自比）、`trace-id` 一致=0、新建 sim 实跑全部证据；两频综合用 fresh 网表、用完清理节点。
4. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` clean/content=OK、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；不改 Gewu/wuming；不提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
5. 约束：只改 wuqing 补丁（+必要 Core/Bench/config）+ `docs/core-wuqing-microarch.md` + `hdl/chipyard/changelog.md` + 任务书；保护 051/052/053/054 列出的接口约束；异步剖面不重建不污染生产参数；节点选空闲（避开其它会话占用），后台+日志+`*_EXIT`；`sims/verilator` 仿真 `default` 目标；JOBS=32；证据脚本运行期证据目录 `run.sh`。

## 待裁定

- 无（如锥分解显示必须牺牲更多周期/改设计口径，写本段交主会话/用户，不擅自选）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
