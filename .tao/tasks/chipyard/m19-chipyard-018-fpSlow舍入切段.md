# m19-chipyard-018: fpSlow 舍入切段（div/rem/sqrt rounder 拆 2 级）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-017`（译码/操作数读切段）
**可并行分片**：否（与 016/017 同改 `WumingCore` 状态机族，本刀改 `WumingFP`，串行）
**预估**：12–20 h
**档位**：中改
**状态**：待开始

## 背景（017 落地后的 routed 实测）

`m19-chipyard-017` 落地后，取指/异常锥已离开 top-100。当前最坏路径（布线报告路径 1，两档同族）：

- 100 MHz：`core/fpSlow/divFo/sigZ_reg[48]/C` → `core/wbRa0Data_reg[36]/D`，**20.421 ns** = logic 6.231（30.5%）+ route 14.190（69.5%），**64 级**（CARRY4=26、LUT6=19、LUT5=8、LUT4=4、LUT3=2、LUT2=4、MUXF7=1）
- 50 MHz：`core/fpSlow/remFo/rmagZ_reg[6]` → `core/wbRa0Data_reg[0]`，同锥，仅差 **0.636 ns**
- 两档 top-100 起点全为 `fpSlow/*`，终点全为 `wb*Data_reg`（写回级寄存器的 D 端）

## 根因定位（已读私有树 RTL）

**关键结论：本刀主收敛对象不是写回 mux，而是 fpSlow（div/rem/sqrt）单元的输出组合锥。**

1. **写回 mux 只有 ~9 级 / ~3 ns**（非关键）：`w0DataLog` 源上 20 层嵌套 `Mux`（`WumingCore.scala` 写回选择：dual/cs/cls/copy/sc/rasRet/mem/semi/cfx2/cvt/fma/fpa/fpm/fpArith/fpMisc/fpSlow/mul/div/loop 共 20 源），综合后约 9 级 LUT。`worst_route.rpt` 里对应 `wbRa0Data[36]_i_187 → _i_108 → _i_94 → _i_67 → _i_44 → MUXF7 → _i_16 → _i_8 → _i_3 → rf/wbRa0Data_reg[36]`，累计仅 ~3.15 ns。**016 已把「单元结果 → mux → wb 寄存器」切好，mux 本身不是瓶颈。**

2. **真瓶颈是 fpSlow 输出的组合「normalise + round + pack」**（~16.6 ns、~50 级）：`WumingDivSqrtRecFN`/`WumingRemRecFN`（`WumingFP.scala`）的 `io.out` 从末次迭代寄存器（`sigZ`/`rmagZ`/`rexpZ`）**全组合**导出——`WumingFPAlu.normalise(sigZ, qExpZ)`（前导零计数 + 移位，CARRY4 链）→ `WumingRoundAnyRawFNToRecFN`（**`split = 0`，纯组合**：对齐/去正规步数/变移位/舍入进位/特值钉位）→ `fNFromRecFN` pack。`worst_route.rpt` 里 `sigZ_reg → … → divFo/i___0_n_0`（rounder 输出）约 16.6 ns，其中高扇出网（`_denormSteps` fo=177、`i___6_i_2_n_2` fo=177、rounding 判定 fo=137）与物理散布（X71–X97/Y70–Y87）贡献了 14.19 ns 布线的绝大部分。

3. **为何 016/017 没碰到**：FP 加减/乘/FMA 在 008/012 已把 `WumingRoundAnyRawFNToRecFN` 用 `split = 2`（内部两级寄存）切段；**fpSlow（div/rem/sqrt）的 rounder 一直留在 `split = 0`**，因为它本来已多周期、rounder 延迟不占拍——但占时序。这正是本刀缺口。

4. 端点 `wb*Data`（016 引入）的 D 端 = `Mux(rdW1, w1DataLog, w0DataLog)` 等 per-bank 2:1 选择；`sigZ` 到写回 mux 之间正是上述 normalise+round+pack 组合锥。

## 目标

1. 把 fpSlow 的「normalise + round + pack」组合锥**切成 2–3 级**：复用 `WumingRoundAnyRawFNToRecFN` 已有的 `split` 参数（0 → 2，与 add/mul/FMA 一致），必要时对 rounder 之外的 `normalise` 输出（`sigNorm`/`sExpNorm`）追加一级寄存，使最坏段 ≤ ~8 ns。
2. 重对齐 `io.done`（及 `io.flags`）与切段后的输出：rounder 切段后 `io.out` 延后 2 拍，`io.done` 同步延后 2 拍，保证写回/`fcsr.io.fflags` 采样到正确结果（本刀默认「在 `WumingFpSlow` 内把 `io.done` 延后 2 拍」，core 侧 `fpSlowW0 = state===sFpSlow && fpSlow.io.done` 不变）。
3. 复测 50/100 MHz：**目标 100 MHz WNS ≥ 0**；若某段仍超 10 ns（预计第一段 normalise+align 最险），追加寄存 `normalise` 输出并回报缺口。
4. 功能等价与周期：fpSlow 族（ftdiv/fodiv/ftrem/forem/ftroot/foroot）**+2 拍**（split=2）；周期契约由主会话统一更新，engineer 只给实测值。

## 候选切法（已比选，本刀采用 B）

- **A（不加拍）写回 mux 重组：one-hot 消优先级链 + 按 bank 就近复制**。改 `w0DataLog`/`w0IdxLog`/`w0BankLog` 的 20/14/14 层嵌套 `Mux` 为 one-hot `Mux1H`（消 ~9 级 LUT → ~5 级），并按 bank 复制浅 mux 降扇出/布线。削 ~2–3 ns（只动 mux 尾）。**结论：能让 50 MHz 收敛（缺口 0.636 ns < 收益 2–3 ns），不能修 100 MHz（缺口 10.59 ns，mux 只占 3 ns）**。+0 拍，LUT +~1–2 K，无周期/功能影响，风险低。作短期 50 MHz 收益点或伴随优化。
- **B（加拍，推荐）fpSlow rounder 切段**：见「目标」。把 ~16.6 ns 的 normalise+round+pack 切成 3 段（rounder `split=2` 两边界 + 必要时 normalise 寄存），最坏段 20.42 → ~7–8 ns，**修 100 MHz（目标 WNS ≥ 0，余量 ~2 ns）且 50 MHz 同步收敛**。fpSlow 族 +2 拍（已多周期，代价可忽略）。风险中低（切段机制已在 add/mul/FMA 验证；FP 语义由 46 镜像 oracle + div 回归钉死）。
- **C（加拍，轻）rounder `split=1`**：+1 拍，两段（normalise+align 为一段、mask/shift/round+pack 为一段）。第一段仍 ~25 级 ≈ 8–9 ns，**贴 10 ns 边，边际不足**；仅作 B 下探到 +1 拍的备选（若实测第一段有余量）。

> **50 MHz 直接回答**：不加拍方案 A 即可让 50 MHz 收敛（0.636 ns 缺口 ≪ 2–3 ns 收益）；但 100 MHz 必须靠加拍的 B（rounder 组合锥 16.6 ns 无法靠 mux 重组消掉）。本刀以 B 一次修两档。

## 口径

- 判据用**布线后** WNS/TNS（`Process-07 §5c`），非综合后；阶段延迟读 `DATAPATH_DELAY`，与 slack 分列不换算（`10−slack ≠ delay`）。
- 「100 MHz WNS ≥ 0」为通过；50 MHz 为回退档，两档并测。
- 周期契约由主会话统一更新（engineer 只给实测值）；本刀不得升版本号、不改 spec/契约语义。

## 周期变化表（预期，实测为准）

**现周期 = 017 落地后的实测值**（016「写回族 +1」+ 017「全族 +1」已叠加）。本刀（B，split=2）对 fpSlow 族再 **+2**；叠加后相对 M19 起点（016 前）：fpSlow 族 **+4**。engineer 逐族实测后回报，主会话批量更新 `contracts/wuming-cycles.yaml` + `docs/core-wuming-cycle-model.md` + gem5 `wuming_cycles.cc`。

| 指令 | 现周期（017 后实测） | 预期（B，+2） | 叠加后终值（相对 M19 起点） |
| --- | --- | --- | --- |
| ftdiv | 30 | 32 | 28 → 32（+4） |
| fodiv | 59† | 61 | 57 → 61（+4） |
| ftroot | 30† | 32 | 28 → 32（+4） |
| foroot | 59† | 61 | 57 → 61（+4） |
| ftrem | 29† | 31 | 27 → 31（+4） |
| forem（d=指数差） | 55+d+1† | 57+d+1 | 53+d+1 → 57+d+1（+4） |
| 特殊操作数（NaN/±Inf/0 早退） | 4† | 6 | 2 → 6（+4） |

† 除 `ftdiv`（017 实测 30，`cycles_new.json`）外，其余 fpSlow 族现周期为「契约（016 前）+ 016/017 各 +1」推导值，engineer 逐族实测确认；终值以实测为准。split=1（候选 C）时为 +1/+3。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle；40 个 `tests/inst` 代表例 + 零号探针 + FMA/cs/stm/LR-SC 逐字节相同；`arith`/`fma`/`mul`/`fpcvt`/`div` 全绿（重点覆盖 div/rem/sqrt 的 NaN/Inf/0/去正规/舍入进位/`ftrem` 平局取偶样本）。
2. **周期**：fpSlow 族全 +2 拍（逐类记录：ftdiv/fodiv/ftrem/forem/ftroot/foroot + 特殊操作数早退）；非 fpSlow 族不变（加/乘/FMA/转换/整数除/访存等 +0）。
3. **可达 FAIL ≥3 路**：① 去掉切段（`split=2 → 0` 直连）⇒ 时序断言红（100 MHz WNS 回到 ~−10.6 ns）；② 周期断言「+2」改「+0」⇒ 周期红；③ `io.done` 不重对齐（只切 rounder 不延 done）⇒ 写回读 stale 结果 / `fcsr.fflags` 错 ⇒ 功能红；`cp`+md5+`touch` 还原重建回绿。
4. **综合**：50/100 MHz 两档（`Process-07 §5c`：私有树载荷、节点目录、md5 校验、用完即清、只按自己进程组杀）；必须 `EXIT=0`+`FLOW_OK`；给 LUT/FF/BRAM/DSP 与 WNS；报告最坏路径是否离开 `fpSlow→wb*Data` 锥、落到哪一段、各段 `DATAPATH_DELAY` 分项。
5. `check-patch-tree`（私有树）chipyard 段 0；不改 spec/契约语义、版本未升、不接板。
6. 完成区写清与 015/016/017 的合并处置（016/017 改 `WumingCore`，本刀改 `WumingFP.scala`；文件面不相交，合并取并集、以本刀为准）。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-018` 的私有树，共享树只读；综合按 `§5c`；完成区不写具体 `.work/**` 路径。

## 待裁定

1. ~~加拍数~~ **已定（用户 2026-12-02）：split=2，fpSlow 族 +2 拍**（与 add/mul/FMA 一致）。
2. ~~候选 A 是否并刀~~ **已定（用户 2026-12-02）：不并刀**，本刀只做 fpSlow rounder 切段；写回 mux 重组留待后续按需。
3. **第一段（normalise+align）余量**：split=2 后第一段（`sigZ → normalise → 对齐 → midA`）预计 ~7–8 ns，最险；若实测超 10 ns，追加寄存 `normalise` 输出（`sigNorm`/`sExpNorm`）再 +1 拍（fpSlow 族 +3）。engineer 实测后回报。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
