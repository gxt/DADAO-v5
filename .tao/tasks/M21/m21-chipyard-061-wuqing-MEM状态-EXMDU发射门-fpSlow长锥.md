# m21-chipyard-061: wuqing `mem/state→EX/MDU 发射门→fpSlow` 长锥寄存/MCP

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-058`（合入后；同组件串行；与 060 的顺序由主会话按现场定）
**可并行分片**：否（`WuqingMemory`/`WuqingCore`/`WuqingExecute`/`WuqingMdu` 接口）
**预估**：12–20 h（含两频综合记录）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 节点综合记录）

## 背景与口径

`m21-chipyard-058` 验收后 reviewer/完成区登记的新 worst（结构预存、非 058 diff 新增）：

- **50 MHz top**：`mem/state_reg → EX/MDU 发射门（mc.valid/ex.in.ready 等）→ fpSlow` 跨模块组合路径 **18.339 ns / 27 级 / route 87%**（周期 20 ns，50M WNS +1.578；056 时该族不在 50M top-100 末位，属本次 P&R 延迟上浮，但结构上跨 MEM→EX/MDU）；
- **100 MHz top-100 17 条**同族；
- 按用户 2026-12-14 口径：50 MHz 不是可接受退化目标；应寄存/MCP 的跨模块组合锥必须结构修复，不得以降频/忽略通过。100 MHz 不作目标（100 MHz 剩余 83 条 ID 单拍 40–44 级属已取消 059/保留单拍口径，不在本件）。

## 目标

1. 锥分解：用 058 的 fresh routed 报告/证据或新 fresh routed 报告逐段分解 `mem/state_reg → EX/MDU 发射门`（`ex.io.mc`/`mdu`/`fpSlow` 启动）→ `fpSlow` 内部（含舍入/启动寄存器），标出跨模块/级内段与 delay/级数。
2. 选最小结构修复（寄存/MCP 边界）：让 MEM 状态对 MDU 发射的门控/启动路径离开同拍长组合锥（例如在 EX/MDU 发射门或 MEM→EX 控制边界寄存；或按 Rocket 形态把 MDU 发射判定与 fpSlow 启动分拍/握手），保 `fpSlow` 单元内部延迟结构不变；优先 0 拍或最小加拍，若改拍数必须显式重测受影响 S 项/275 周期并回写 docs/Params（`sdd/` 零改不升版本）。
3. 保 051/052/053/054/058 接口约束（`in.ready` WB 空才接受、`curValid/curDstInfo` 含 SWYM、`ctrlRedirectValid` 屏蔽、Gewu 单口/架构写 WB/holding、wbq 写口缓冲无 flush、seq kill、resBuf 流式/部分生效、MEM 三子块边界、`WuqingMemory` 的 `auxCaptured` 寄存边界）；不改 Gewu/wuming/`sdd/`；不重建 async profile（生产默认关）。
4. 两频综合只记录（50/100 MHz WNS/TNS/资源/top 族；fresh 交付源网表/payload/source-state 绑定；空闲节点、后台日志/`*_EXIT`、用完清理）；结构判据：目标族在 50M top-100 消失/显著下降、100M 同族消失，无新跨模块组合长锥；若暴露新的预存应寄存路径，登记另立。

## 验收

1. 275/275 签名 + 40/40 trace 零差；专项：mul/div/fp/fpSlow/FMA/FP 转换、异常/MDU 在飞/重定向 kill、MEM 异常/合法性与 `mem/state` 控制相关、块复制/分类/ldm/stm；三态（post/源回退/`cp`+md5 还原）。
2. 锥分解表；两频 top-100 族计数/WNS/TNS/资源；目标族消除/显著下降证据；若改拍数，S/275 重标与 docs/Params 一致（否则注明 0 拍保持）。
3. 注入（去掉新寄存/MCP 边界或恢复旧组合路径）⇒ 锥回来/断言红、`cp`+md5 还原绿。
4. 输入绑定：交付源重建 verilog+SoC sim，证据 SV 与私有树新构建逐 md5 对账（禁自比）、`trace-id` 一致=0、新 sim 实跑全部证据；两频 fresh 网表。
5. 门控：私有树 `check-patch-tree` 0 problem、`--source-state` chipyard base+1 clean/content=OK、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改；未提交/不 push；完成区 ≤30 无运行期路径；`**状态**` 改 `待验收`；第 1 轮自审。
6. 工具坑：sims/verilator 仿真 `default` 目标；JOBS=32；测试并发核数×3/4；证据脚本运行期证据目录 `run.sh`。

## 约束

- 只改 wuqing 补丁（+必要 Core/Bench/config）+ `docs/core-wuqing-microarch.md` + `hdl/chipyard/changelog.md` + 任务书；不改 `sdd/`；不复制 Rocket 代码。
- 若分解显示改拍数/口径需更大设计变动，写「待裁定」交主会话/用户，不擅自扩 scope。

## 待裁定

- 无（若评估需改 `WuqingExecute`/`WuqingMdu` 架构边界超出最小修复，写本段）。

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
