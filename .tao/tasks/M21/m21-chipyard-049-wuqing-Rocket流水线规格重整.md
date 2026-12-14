# m21-chipyard-049: wuqing 流水线按 Rocket 结构重整规格（T1）

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-chipyard-024`（微架构规格）、`036`/`040`/`041`/`042`/`044`/`048`（现状 RTL 结论）、`m22-chipyard-015`（Gewu 结构重整规格，本件参照其核侧接口口径，不阻塞）
**可并行分片**：否（规格文档单写者；可与 M22 Gewu 规格并行）
**预估**：6–10 h（只改文档，不跑 RTL/仿真/P&R）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（只读源码/规格；文档写入独立 worktree）

## 背景

用户 2026-12-14 重定 M21 目标：**不再以 100 MHz 为目标，以清晰的流水线划分为目标**；借鉴 RocketChip 的流水线划分与结构设计重整 wuqing，**拍数/周期按新结构实测重新判定**。此前按关键路径切段的路线暂停（046/036 等旧时序切段将在后续 RTL 任务中按本规格退出；045 已归档）。

已由用户裁定的口径（写入规格时必须逐条落实）：

1. **第三源（`cs.*` 3 个 rd 源、FMA 3 个 rf 源）**：采用 **ID 显式第三源读拍**（stall 1 拍），删除 `second` 重放机制；不扩寄存器堆读口。
2. **多目的写回**：保留 wbq（`rrrr`/`ldm`/块复制多目的必然），wbq **只作 WB 写口缓冲**；指令唯一提交点仍是 WB；wbq 不作为提交点；前推三档覆盖单结果指令，多目的/MDU 结果经 WB 写口排空/WB→ID 前推，其余由 scoreboard 挡。
3. **Gewu 端口与 trap/escape/cfx2rc**：照 Rocket 将**所有 Gewu 架构写（`trap`/`escape` 帧、`cfx2rc`）与异常提交统一到 WB**；MEM 只检测与传递；`cfx2rd` 读保留在 ID/EX（须走寄存/MCP 边界）；端口仲裁规则重写。
4. **多周期单元写回（mul/div/fp/fpSlow/FMA）**：保留**统一写回队列**（MDU 完成 → wbq/WB 仲裁），WB 写口只从队列取；MDU 指令的架构退休/副作用统一在 WB 提交点（不得在单元完成时直接成架构写）；单元延迟结构不变。
5. **RAS**：保持 DADAO 架构状态 RAS（RegRAS 63 槽 + 隐藏基准，`ra` 1R1W）：ID 读 `ra`、EX 判 call/ret 合法性、WB 提交更新；不做 Rocket 的取指侧预测 RAS。
6. **旧时序切段处置**：聚合保留 040/041/042（写口拆分）、044/048（杀停改 WB/wbq tag）、047；036（ID 第二拍）与 046（auxCaptured）按新结构退出（由后续 RTL 任务落实，不在本件改 RTL）；045 已归档。
7. **`sdd/spec`**：经核对，`sdd/spec/`、`sdd/contracts/` 不含 wuqing 微架构/周期参数，语义不变 ⇒ **`sdd/` 零改动、不升版本号**；改动只落在 `docs/core-wuqing-microarch.md` 与 ADR。
8. **异步中断边界（用户追加）**：异步中断只在指令边界进入；**不打断/不 flush/不 abort wbq**（老 wbq 条目不丢不乱的 FIFO 排空）；进入前须使边界前所有老指令完成提交（含多目的写排空、MDU 退休、store 完成）；只按 `seq` 杀年轻在飞状态；`swym` 期间不取中断；源 pending 只在软件 ack 清除（`DADAO-12 §5.3/§5.4`）。
9. **频率与 MCP（用户追加）**：100 MHz 不作本里程碑目标；**50 MHz 也不是可接受的退化目标**（不得靠降频掩盖长路径）。结构判据 = **跨模块/长组合锥一律寄存边界或 MCP**；Gewu 侧按 `m22-chipyard-015`/`016`/`017`/`018`（Rocket 对齐、长路径改寄存/MCP）对齐核侧接口，wuqing 不重复改 Gewu；核侧所有 Gewu 交互以 request/response（Decoupled/Valid 或 MCP）握手，不假设单拍组合返回。频率实测只作记录、不作降档目标。

以下按 Rocket 直接落实（无冲突）：五功能段 Frontend → ID → EX → MEM → WB；ID 单拍（取消 `idSecondCycle`）；前端 `s0/s1/s2 + fq + IBuf`；立即数生成在 EX（DADAO 的 ILLI 合法性仍由 ID 用指令位判定）；三档前推 EX/MEM/WB→ID + ID 显式 `id_ex`/`id_mem`/`id_wb` 冒险 + scoreboard 置位在 WB；控制转移在 EX 算、**MEM 重定向**；异常只检测在 ID/EX/MEM/WB、提交在 WB；EX 单级组合，所有指令经 EX→MEM→WB 寄存边界。

## 目标（本件只改规格/ADR，不改 RTL）

重写 `docs/core-wuqing-microarch.md` 并同步 ADR，使其成为后续 Rocket 化 RTL 重构（T2–T6）的唯一设计依据，且与上述裁定逐条可追溯。

## 范围

1. **`docs/core-wuqing-microarch.md` 全册重整**：
   - §1.1 目标口径：清晰流水线划分为目标；100 MHz 不作目标、50 MHz 非退化目标；频率实测只作记录。
   - §1.2 骨架：Rocket 式五功能段 `Frontend(s0/s1/s2 + fq) → IBuf → ID → EX → MEM → WB`；列清全部寄存器边界（含前端内部 s1/s2、fq/IBuf、`id2ex`/`ex2mem`/`mem2wb`）；明确所有指令经 EX→MEM→WB；删除 ID1/ID2 与 `idSecondCycle` 现行机制。
   - §1.3 参数表：保留结构参数（`issueWidth`/`bpEnable`/`fetchBeats`/`beatBytes`/`sramLatency`/`xbarLatency`/`wbqDepth`/`rasDepth` 等）；`idSecondCycle`/`wbSecondCycle` 标废弃（历史说明即可）；周期类参数（`mulLatency`/`divLatency`/`fpDivLatency`/`fmaLatency`/`cfxLatency`/`ldLatency`/`blockModel`/`redirectPenalty` 等）标“待新结构实测重标”，不得写旧值为目标。
   - §2 逐级划分（每级写清：职责、入口/出口寄存器、控制与 stall/flush/redirect、与 Rocket 对应）：
     * Frontend：`s0/s1/s2` 取指流水 + `fq` 切字/大端重排 + `IBuf`；Tiny 无 ICache/TLB，SRAM 4 拍响应如何经寄存/队列吸收；明确 F2 不再兼做切字职责；
     * ID：译码 + 寄存器读 + 三档前推源收集 + 冒险判定 + ILLI 合法性（用指令位/译码字段；立即数生成在 EX）；**显式第三源读拍**（`cs.*`/FMA 时 ID stall 1 拍，无 `second` 重放）；
     * EX：单级组合（`ImmGen`、ALU/AGU、控制转移目标/条件、RAS 合法性、MALIGN、MDU 发射）；控制转移结果寄存到 MEM、由 MEM 重定向；不做架构写；
     * MEM：Rocket 式单次访存级（大端/对齐/`lr`/`sc`/fence）+ 独立的多元素/块复制/分类迭代器子块 + 异常检测/向 WB 传递（帧写/escape/cfx 等 Gewu 架构写在 WB，MEM 不做 Gewu 架构写）；`ret` MemRAS 目标处理保持 DADAO 语义并写清位置；
     * WB：唯一提交/退休点（按程序序）：写口仲裁 + 特殊 0 号/lane/`rf0` 读改写 + RAS 更新 + `ip` 更新 + Gewu 提交/异常/escape/异步进入 MCP 握手；wbq 为写口缓冲；MDU 结果的退休与 FCSR 副作用在 WB commit 时发生；scoreboard 置位/清位边界；
   - §3 DADAO 差异清单：按新结构逐条更新（四组端口/第三源、多目的 wbq、RAS 架构状态、Gewu、大端、`rb0=IP`、立即数分片、0 号旁路等）。
   - §4 Rocket 映射：修正为真实对应（Frontend+fq+IBuf、ID、EX、MEM、WB；注明 DADAO 差异与为什么不能照搬的地方）。
   - §5 冒险/前推/scoreboard/wbq/异常/中断：
     * 三档前推（单结果指令）+ 显式冒险 + scoreboard 置位 WF/WB；多目的与 MDU 走 WB 写口/scoreboard；
     * wbq 定位与不变量（FIFO、同寄存器 WAW/RAW 由忙位+seq tag、redirect 只按 seq 杀年轻、老条目永不丢弃、RA 块写与 RAS 提交显式 stall、读改写合并、每拍每 bank 一写）；
     * MDU 写回：统一队列 + WB 单一退休点；FCSR sticky 只在非丢弃提交执行；kill 语义（年轻杀、老完成）；
     * 精确异常与异步中断：异步中断边界不变量（指令边界、停发射、排空老指令含 wbq 空、杀年轻、不 flush wbq、`swym` 不取、Gewu MCP 入口、源 pending 只 ack 清）；
     * Gewu 边界与 MCP：全部 Gewu 交互寄存/握手（cfx 读/写、帧、escape、异步入口、中断 pending/ack），等待期 MCP stall；引用/对齐 M22 Gewu 规格，不复制 Gewu 内部实现；
     * RAS 架构状态（EX 判、WB 更新）。
   - §6 频率：旧 100 MHz 预算/切段点/§6.3 时序收敛记录标为**历史记录**（保留事实，不作目标/判据）；新增结构判据（无跨模块组合直通、长锥用 MCP/寄存）、50 MHz 不作退化目标；新 S12–S18/重定向惩罚/前推延迟等待 T5 实测重标。
   - §7 同源表：保留与 `sdd/data` 契约的 S8–S11 等共享项；wuqing 侧受新结构影响的项标“待重标”，不得以旧值作门控通过依据；§7.1 门控口径同步；§7.2 未对齐项同步。
   - §8 Gewu 边界：更新为“Gewu 非流水级 + 核侧接口全 MCP/寄存握手 + Gewu 架构写/异常在 WB 提交”。
   - §9 未决项：改为新流水重整链（规格 → RTL 重构 → 重标 → 频率实测），旧 ID 第二拍条目移入历史。
2. **`.tao/adr/adr-0069-wuqing-microarchitecture.md`**：D2 流水线结构改为 Rocket 式五功能段（含前端子结构与级间寄存器）；D4 频率改为上述口径（100 MHz 不作目标、50 MHz 不退化、结构判据=寄存/MCP）；D1 共享规格注明拍数按新结构实测重标；状态说明追加 2026-12-14 用户裁定与本次重整（不写任务号到代码/工具；ADR 内可保留既有引用风格）。
3. **`.tao/adr/adr-0068-gem5-minor-integration.md`**：同步 D6/D7 中“50/100 MHz 由 rtl-wuqing 承担”与同源表参数待重标的表述，使其不与新 D4 矛盾。
4. **`docs/core-implementation-tiers.md`**：若含与新结构冲突的 wuqing 描述则最小同步（否则不动）。
5. 任务书自带的裁定记录/核对清单（写在任务书或规格附录均可，须可机械核对）。

## 不做

- 不改任何 RTL/补丁/配置/仿真脚本（`hdl/` 零改动）；
- 不改 `sdd/spec/`、`sdd/contracts/`、`sdd/data/`、`.tao/contracts/`；
- 不改 `docs/core-wuming-cycle-model.md`、`sdd/data/wuming-cycles.yaml`（wuming 口径）；
- 不提交 git、不 push、不跑 P&R。

## 验收

1. 规格/ADR 改写完成，逐条对照用户裁定 1–9 与“按 Rocket 直接落实”清单，可追溯、无自相矛盾（尤其：不得再把 `idSecondCycle`/`second` 重放写成现行机制；不得再写 100 MHz 目标或旧 S12–S18 作判据；不得保留 MEM 写 Gewu 帧的现行口径）。
2. 每一级都有明确：职责、入口/出口寄存器、stall/flush/redirect、与 Rocket 对应；级间无未说明的跨级组合直通（列出所有允许的组合直通并说明原因）。
3. `run.sh`（运行期证据目录内）检查可达 FAIL，至少覆盖：
   - `sdd/`、`hdl/` 零改动（变更集 = 未提交 ∪ `BASE..HEAD`，`BASE=$(git merge-base HEAD master)`）；
   - 规格关键条目存在：五级骨架与前端 s0/s1/s2+fq+IBuf、ID 单拍与显式第三源读拍、三档前推+显式冒险、wbq 写口缓冲/提交点 WB、MDU 统一写回与 WB 退休、Gewu 写/异常在 WB 且 MCP、异步中断不变量（不含 flush wbq）、频率/MCP 结构判据、ADR-0069 D2/D4 更新；
   - 反例扫描：`idSecondCycle` 不得出现在现行机制段（仅历史/废弃说明允许）、MEM 不得被写成 Gewu 架构写点、无“100 MHz 目标”句式、旧周期值不得作判据；
   - 注入：删除/回改关键段（如删异步中断不变量或把 Gewu 写写回 MEM）⇒ FAIL；`cp`+md5 还原 ⇒ 回绿（现场真实输出）。
4. 门控：`check-knowledge-refs`、`check-manifests-guard`（若涉及）、`check-index-blobs`、`check-task-number-refs`（docs 不新增任务号）等 L1 相关项 rc=0（不跑 P&R/仿真；不新增运行期路径进任务书）；私有 git 分支干净、未提交/未 push。
5. 完成区 ≤30 行、无运行期路径（证据脚本固定写运行期证据目录内的 `run.sh`）；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 独立 worktree（分支 = 任务号）；只改上述文档 + 任务书；显式 staging；不提交。
- 任务书/文档正文不写运行期路径、不新增任务号到 `docs/` 正文（历史事实保留原样）。
- Rocket 只作结构参考，不复制代码。
- 观察事实/裁定/推测分开写；规格中不写“实测”没有的数据，未测定项标“待重标”。
- 每次只改一类文档：先规格，再 ADR，再自检。

## 待裁定

- 无新增：用户 2026-12-14 已裁定 1A/2A/3A/4A/5A/6A/7（`sdd` 不动）与异步中断/Gewu MCP/频率口径；执行中若发现新的结构冲突，写入本节由主会话转用户，不擅自选。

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
