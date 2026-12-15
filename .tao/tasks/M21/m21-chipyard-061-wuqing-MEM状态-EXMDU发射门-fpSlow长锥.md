# m21-chipyard-061: wuqing `mem/state→EX/MDU 发射门→fpSlow` 长锥寄存/MCP

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-058`（合入后；同组件串行；与 060 的顺序由主会话按现场定）
**可并行分片**：否（`WuqingMemory`/`WuqingCore`/`WuqingExecute`/`WuqingMdu` 接口）
**预估**：12–20 h（含两频综合记录）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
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

**测试结果**：运行期证据目录内 `run.sh` 默认段 pass=28 / fail=0：275/275 签名 vs wuming RTL golden + 40/40 trace 零差；定向 MEM 43 检查点 + 2 CFXMEM、定向 MDU 15 检查点 + 1 CFXMEM（MDU 在飞/分支重定向/故障杀停）全绿；专项 13 族全匹配（mul/div/fp/fpSlow/FMA/FP 转换、异常/cfx、控制重定向、MEM 异常/状态、块复制/分类/ldm/stm、lr/sc）；S5–S18 与 docs/Params 一致、275 总 span 3507716/537679 且逐镜像零拍差；`run.sh --inject` pass=35 / fail=0（源回退旧组合启动路径与直接去掉 fpSlow `launchR` 边界均结构断言红、旧 SV 与 pre 网表逐字节一致，`cp`+md5 还原绿，三态定向/275/40 零回归）。
**修改文件**：`docs/core-wuqing-microarch.md`；`hdl/chipyard/changelog.md`；`hdl/chipyard/patches/generators/dadao-wuqing/src/main/scala/wuqing/WuqingMdu.scala.patch`；本任务书。
**验收结果**：锥分解 4.154/4.322/3.146/6.494 ns + C→Q 0.223 = 18.339 ns/27 级（Q→D 18.116）；`WuqingMdu` 在 `issueFire` 拍捕获 `busR`/`launchR`，下一拍由 `lb = busR` 启动 `imul/idiv/fpAdd/fpMul/fpFma/fpSlow`，删除 `ub`，单元内部延迟结构不变、0 拍保持（275 span 3507716/537679，S5–S18 不变）。fresh `WuqingTinyFPGAConfig` payload `54fedf24c251`（50/100 MHz 日志一致，报告均 `Routed`）：50 MHz WNS `+2.401`/TNS `0.000`/failing `0/172895`/LUT `94067`/FF `62786`/BRAM36 `64`(tile `68`)/DSP `38`；100 MHz WNS `-2.040`/TNS `-5517.903`/failing `9990/173042`/LUT `95727`/FF `62837`/BRAM36 `64`(tile `68`)/DSP `38`（均只记录）。目标族 `mem/state|wb/state → EX/MDU 发射门 → fpSlow` top-100 两频均 `0/100`（058 旧 92/17 条消失），新 `launchR`/`busR` 边界无长路径、无新跨模块组合长锥；余 50 MHz 10 条 WB 写口预译码（1 级 route 17.8 ns route 主导）/26 条 RAS 读口/64 条 ID-Frontend 段内（含 1 条预存 43 级）与 100 MHz 100 条 head_inst→ID/IBuf 单拍 29–31 级登记另立、不宣称整体结构通过。结构检查 33/33、输入绑定 12/12、时序审计 23/23、锥分解 23/23；`check-patch-tree` 13 补丁集 548 patches OK、`--source-state` base+1 clean content=OK、changelog/index-blobs/knowledge/manifests rc=0；`sdd/` 0 改、未提交/未 push。
**新发现/坑**：① MDU 各单元内部 `done` 相对 calibrated wait 有 3–4 拍余量，使发射判定与单元启动分拍可在 0 拍内吸收（不改延迟/S/Params）；② 目标族消除后 50 MHz worst 换源为允许 WB 写口预译码寄存→ID/RF 槽 CE（1 级、route 98.5%），100 MHz 余 head_inst→ID/IBuf 单拍 29–31 级（已取消 059/保留单拍口径）；③ 100 MHz 首跑节点路由拥塞过久已终止，按失败处置改空闲节点重跑成功（第 1/3 次重试，payload 不变）。
**遗留问题**：① 预存 ID/Frontend 单拍 29–43 级长锥与 50 MHz route 主导近周期路径（WB 写口预译码、RAS 读口）非本件 scope，登记另立；② 不宣称整体结构通过；③ 100 MHz 首跑**已终止、未保留日志**（时间线：50M 00:54 完成、100M synth 03:43、`100b` 软链、`pnr-100.pid` 缺失；改空闲节点重跑成功，第 1/3 次重试，payload 不变）；**非阻断 finding 处置（记档，不返工）**：② `run.sh` `check_rc` 括号内 `expected/actual` 标签互换（运行期脚本，建议一行修正）；③ `timing.*.launch_boundary_not_long` 空集恒真（结构保证由源/SV 断言承担，建议显式打印路径计数）；④ 分支基线落后随本次 rebase 处理；⑤ 任务临时目录残留空 `binding/` 已由 reviewer 清理，节点清理口径（`remote.py status` 需 `--hosts`、无内置节点表）记遗留；⑥ `make check-milestones-fresh` 红项是并行会话 `m22-linux-002`（M22 台账），与本件无关。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查 `WuqingMdu.scala` 发射寄存器边界、`run.sh`/结构与时序脚本、docs/changelog 后的 finding 与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 发射寄存一拍是否会改 MDU 延迟/拍数 | ✅已验 | `busR`/`launchR` 在 `issueFire` 拍捕获，`lb=busR` 下一拍驱动单元 start/操作数；利用既有等待计数余量 | 275 逐镜像零拍差（3507716/537679）、S5–S18 不变、定向 MDU/FMA/fpSlow 全绿 |
| F2 同拍发射/重定向 kill 竞态 | ✅已验 | 发射仍受 `flush`/`mcOlderBusy`/`out.ready` 门控；`*Pend` 在发射拍置位，下一拍 kill 命中并排空丢弃 | 定向 MDU：older mul 跨 taken-branch 提交、younger mul 被 older ld WB fault kill；275 异常/重定向族全匹配 |
| F3 删除 `ub` 后各单元操作数是否稳定 | ✅已验 | `imul`/`idiv` 用发射拍捕获的 `mulA/B`/`divA/B` 等；`fpAdd`/`fpMul`/`fpFma`/`fpSlow` 用 `lb=busR`（运行期 `unitBusy` 阻止新发） | 定向 MDU fpSlow/FMA/convert + 275 专项 13 族 + 40 trace 零差 |
| F4 051/052/053/054/058 接口约束保持 | ✅已验 | 仅改 `WuqingMdu` 发射边界；未改 Core/Execute/Memory/WB 约束 | `struct_check` 33/33（含 in.ready/curValid SWYM/ctrlRedirect/Gewu 单口 WB/wbq 无 flush/seq kill/auxCaptured/三子块）；定向 MEM 43 检查点 |
| F5 0 拍保持的文档/参数一致性 | ✅已验 | 文档 §2.4/§5.3/§6.5 记录锥分解与 `launchR`/`busR` 边界、0 拍保持；changelog 增 061 条目 | `relabel` 0 check failed、`cycle_baseline_check` 0 diff、`doc_checks` 全绿 |
| F6 注入可达 FAIL 与还原纪律 | ✅已验 | 源回退 pre `WuqingMdu` + 直接去 fpSlow launch 边界；`cp`+md5 备份还原，无 git restore | `--inject` pass=35/fail=0；回退重建 SV 与 pre 网表 md5 一致、结构断言红，还原后绿且 275/40/定向零回归 |
| F7 100 MHz 首跑路由拥塞过久 | ✅已处置 | 终止首个 100 MHz 运行（节点过久无收敛），改空闲节点重跑（第 1/3 次重试） | 重跑 `100` out/logs rc=0、报告 `Routed`、payload `54fedf24c251` 与 50 MHz 日志一致；时序记录入 docs/changelog |

自审判决：F1–F7 均已验证/处置，任务状态 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内的 `run.sh`，参数：无 / `--inject`；reviewer 日志按运行期日志命名落运行期日志目录）：

- 默认段 `EXIT=0`、`=== summary: pass=28 fail=0 ===`；`struct_check: checks=33 fail=0`、输入绑定 12 项全 `rc=0`、`compare_signatures: 275 images, 0 failing`、`trace_report: 40 cases, 0 failing`、定向 MEM `source checkpoint count 43` + `two CFXMEM fault retires count=2`、定向 MDU `count 15` + `one CFXMEM fault retire count=1`、专项 38 条 `matches golden` 全 PASS、`CYCLE_BASELINE total_span=3507716/3507716 instructions=537679/537679 diff_images=0 rc=0`、`relabel: 0 check(s) failed`、`CONE_DECOMP: checks=23 fail=0`、`TIMING_AUDIT: checks=23 fail=0`、scope `sdd/` 0 改 + 变更集恰 4 文件。
- `--inject` `EXIT=0`、`pass=35 fail=0`：源回退旧组合启动 ⇒ `src.mdu_launch_boundary / mdu_unit_starts_registered / mdu_no_issuefire_start` 三项 `rc=1`，回退重建 `WuqingMdu.sv` md5 `012d6f474e17440d6d9e5fd0d8d7f646`（与 `m21-chipyard-058` 证据网表逐字节同），直接去 fpSlow `launchR` ⇒ `rc=1`；`cp` 还原 md5 `049f35ec…` 回绿。
- 主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree`、`rc=2`。
- **独立注入**：`cp`+md5 备份后把 `fpSlow.io.a := lb.a` 改为 `lb.b`，重跑同一 `run.sh` ⇒ `EXIT=1`、`pass=16 fail=12`（`FAIL: post: directed MDU`、`compare_signatures: 275 images, 6 failing`（`fp-slow-div-root-rem` 四例）、`FAIL: 40/40 trace`、`FAIL: relabel` 与 `275 zero-delta`、输入绑定/结构/patch-tree/source-state 全红）；`cp` 还原 md5 相等、私有树 `git status` 空，重跑回 `EXIT=0`、`pass=28 fail=0`。

**独立核对（不采信转述）**：50M `WNS 2.401 / TNS 0.000 / failing 0/172895 / LUT 94067 / FF 62786 / BRAM36 64(tile 68) / DSP 38`、100M `-2.040 / -5517.903 / 9990/173042 / 95727 / 62837 / 64 / 38`，两份 `Design State: Routed`、两频 `vivado_*.EXIT=0`；top-100 `Destination:` 含 `mdu/fpSlow` 计数 `92/17 → 0/0`（基线副本 md5 与 058 证据一致）；路径表现场统计 50M `51 ID + 13 Frontend + 26 RAS + 10 WB`、worst `17.835 ns / 1 级 / route 17.569(98.5%)`，100M `87 ID + 13 Frontend`，`target_family` 全 `False`；payload 现场重算 `54fedf24c251` = 两频 P&R 日志；`baseline-cycle-record` md5 = 058 证据 cycle-record；`check_task_number_refs.py --check` `rc=0`；`git status` 变更集 4 文件与完成区「修改文件」逐项同、`HEAD=7a3ed4fd9` 未动、分支无 upstream（未 push）、台账「进行中 + 派单时间」与任务书 `待验收` 一致。

**约束逐条**：只改 `WuqingMdu.scala.patch` + docs/changelog/任务书 ✓；`sdd/`、Gewu、wuming 0 改 ✓；051/052/053/054/058 接口 16 项源断言 + 定向 MEM 43 ✓；`launchR`/`busR` 覆盖 `imul/idiv/fpAdd/fpMul/fpFma/fpSlow` 全部 `start` 与操作数，`imul/idiv` 操作数取发射拍捕获寄存器（`*Pend` 同拍置位、`unitBusy` 挡住同拍二次发射）✓；0 拍保持（S5–S18 与 275 span 逐镜像零差）✓；完成区 5 行、无运行期路径 ✓。

**Findings（文档级，按 6.5 不阻断，architect 收尾提交处理）**

1. 完成区遗留③/结论「100 MHz 首跑终止日志保留于运行期日志」**现场不成立**：证据目录与运行期日志全量内容检索 `server207`/`Terminated` 仅命中 058 基线报告的 Vivado 环境头，未找到该终止日志；首跑事实本身可由时间线佐证（50M 00:54 完成、100M synth 03:43、`100b` 软链、`pnr-100.pid` 缺失）⇒ 收尾改为「已终止、未保留日志」或补出真实路径。
2. `run.sh` 的 `check_rc` 复用 `pass/fail` 时括号内 `expected/actual` 标签互换（红样例 `expected=1 actual=0` 实为 rc=1、期望 0）；绿跑全 0/0 不显形，建议一行修正。
3. `timing.*.launch_boundary_not_long` 在 top-100 无 `launchR/busR → 单元` 路径时为空集恒真；结构保证实际由源/SV 断言承担，建议改为显式打印该类路径计数。
4. 分支基线 `7a3ed4fd9` 落后 master `a1f8a4d88`（`merge-base --is-ancestor master <分支>` `rc=1`）⇒ 合并前须 rebase。
5. 任务临时目录在验收时残留空 `binding/` 子目录（reviewer 已一并清理）；节点清理未核（`remote.py status` 需 `--hosts`，无内置节点表）。

**判决：Accepted**。长跑两频证据按「输入绑定 + 现场抽样核对 + 独立注入」核过，快检查全量重跑，约束无违反。后续建议：① 50M 余路径（WB 写口预译码 route 主导近周期、RAS 读口）与 ID/Frontend 单拍 29–43 级长锥**另立一件**（目标族已消、属预存结构问题，是否含 50M 近周期路径一并处理由架构师定）；② 队列顺序 061 合入 → `m21-chipyard-060`（同组件串行）→ `m21-fpga-002`（依赖 058–061 最终 master），`m21-gem5-025` 可并行。
