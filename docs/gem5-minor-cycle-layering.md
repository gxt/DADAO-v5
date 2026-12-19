# gem5 周期表分层（wuming / minor / wuqing）——历史口径

> **状态（2026-12-16 用户裁定）**：gem5 不再维护/消费 `wuming-cycle`：原时序 CPU、周期表/逐指令时延选项、逐指令时延钩子与生成的 C++ 周期表均已删除；功能测试用 `AtomicSimpleCPU`，时序参考用 `MinorCPU`。本册保留为 **RTL/契约侧的历史分层与比值口径**；gem5 Minor 的运行期周期只来自结构时序与内存系统，不读本表。
> **数值真源**：wuming/minor 层拍数只来自 `docs/core-wuming-cycle-model.md`；wuqing 层自有 RTL 周期模型见 `docs/core-wuqing-cycle-model.md`（不借用本册/wuming 数字）；**不新增、不改动任何拍数**，只记录「哪些行在哪个核上」的历史分层口径。
> **生成器**：`sim/tools/gem5/gen_wuming_cycles.py` 现场解析本册与周期模型 §2/§3，生成下方「机器生成」块；改本册必须重跑生成器。
> **关联**：`ADR-0068` D5①/D5②（开关式默认 off；Minor 只保留非访存表值）——历史口径；现行 gem5 不消费本表。

## 1. 分层口径（核型号 × 指令族）

| 核型号 | 周期表 | 访存类（C/D/E）表值 | 非访存类表值 | 状态 |
|---|---|---|---|---|
| `wuming`（RTL） | `sdd/data/wuming-cycles.yaml` 全表 | 表值（RTL 实测口径） | 表值（RTL 实测口径） | RTL/契约口径；gem5 不再消费 |
| `minor`（历史参考层） | 非访存子集 | **0**（交 LSQ + 内存系统） | 表值（历史 T1 口径） | 历史分层口径；gem5 Minor 不读表、不施加 |
| `wuqing`（RTL，`ADR-0069`） | 自有周期模型 `docs/core-wuqing-cycle-model.md`（独立成册） | 自有 RTL 实测（不借本表/wuming 值） | 自有 RTL 实测（不借本表/wuming 值） | 已独立成册；本册 `minor` 口径不变 |

- **访存类 = C（单次 `ld`/`st`）、D（多元素 `ldm`/`stm`）、E（原子 `lr`/`sc`）**。这三类在历史 Minor 分层里由 LSQ + 内存系统计费，表值写 **0**（`ADR-0068` D5① / `ADR-0057` D4 的同一理由）。
- **非访存类**（A/A2/A3/A4/B1/B2/B3/B4/B5/D′/F/G1/G2/G3/G4）保留 RTL 实测表值。
- **gem5 现行**：`configs/dadao/{fs,se}.py` 的 `--cpu-type` 只有 `atomic` / `minor`，无周期表选项；Minor 的访存由 LSQ 发两阶段请求、内存系统真实记拍。

## 2. T1 取舍：非访存表值不在 Minor 流水级重标（历史口径）

- **背景**：Minor 有 fetch/decode/execute/commit 流水级，单条指令的 exec 拍数 ≠ 流水线吞吐；如何把逐指令表值映射进 Minor 的流水线属于 `ADR-0068` D5②，未定即被用户 2026-12-16 的新裁定（gem5 不再维护 wuming-cycle）收束。
- **本件历史取舍（T1 最小口径）**：只做「**访存清零** + **非访存沿用表值**」；不新造 Minor 流水线映射、不改 `src/cpu/minor/**` 结构。比值报告只记录、不设阈值。
- **D5② 历史现状（未定，不替用户裁定）**：原实现下 Minor 运行期不消费任何表值，`numCycles` 只是流水线/LSQ/内存系统的结构时序；上面「Minor 非访存表值」只是历史目标口径与比值报告。
- **D5① 历史运行期路径**：两阶段与 C/D 清零曾共用 `ISA::twoPhaseAccess()`；该钩子已随 wuming-cycle 删除，Minor 保留两阶段 LSQ 路径（`initiateAcc`/`completeAcc`）。

## 3. 为什么不把整表原样搬到 Minor（历史理由）

原 `wuming` 表是「EXEC→写回、访存含一次总线往返」口径，绑定旧时序 CPU + wuming SRAM。Minor 的访存由 LSQ 发真实 packet、内存系统计费；若整表照搬，C/D/E 会同时付「真实往返 + 表里的 8 拍」，`numCycles` 系统性偏大且无法解释。故历史分层为 Minor 只取非访存子集；现行口径是 gem5 不再消费本表。

## 4. 机器生成：分层总览 + 比值报告

<!-- BEGIN GENERATED: minor-layering -->
### 分层总览（机器生成，勿手改）

- 源表：`sdd/data/opcodes.yaml` **263 条 id**；`wuming` 层 = 原表（RTL/契约口径；gem5 不再消费）。
- `minor` 层：访存类 **C/D/E** 表值 = **0**（62 行交 LSQ + 内存系统；历史分层口径，gem5 Minor 不消费表值）。其余类保留 RTL 实测表值。
- `wuqing` 层：自有周期模型见 `docs/core-wuqing-cycle-model.md`（独立成册）；本册不提供表值，不得借用 `wuming`/`minor` 数字。

### 比值报告（Minor 表值 / RTL 表值，单位 numCycles/指令；不设阈值）

| §3 行 | 族 | 类 | id 数 | 静态 id | RTL 表值和 | Minor 表值和 | 比值 |
|---|---|---|---|---|---|---|---|
| 53 | ld.sb/ub/sw/uw/st/ut/o/t | C | 11 | 11 | 66 | 0 | 0.00 |
| 54 | st.b/w/t/o | C | 8 | 8 | 56 | 0 | 0.00 |
| 55 | ldm.* | D | 5 | 0 | 0 | 0 | — |
| 56 | stm.* | D | 8 | 0 | 0 | 0 | — |
| 57 | rd2rd/rb2rb/rb2rd/rd2rb/rf2rd/rd2rf | D′ | 6 | 0 | 0 | 0 | — |
| 58 | ra2rd / rd2ra | D′ | 2 | 0 | 0 | 0 | — |
| 59 | cs.n/z/p、cs.eq/ne | A | 5 | 5 | 10 | 10 | 1.00 |
| 60 | set.zw/ow、or.w、andn.w、set.w | A | 7 | 7 | 7 | 7 | 1.00 |
| 61 | 逻辑/算术/比较（orrr/orri） | A | 10 | 10 | 10 | 10 | 1.00 |
| 62 | 移位/轮转/rev.o（orrr/orri） | A | 9 | 9 | 18 | 18 | 1.00 |
| 63 | 扩展 ext.uo/ext.so | A | 4 | 4 | 8 | 8 | 1.00 |
| 64 | add.o/sub.o（bbd/dbb） | A | 3 | 3 | 3 | 3 | 1.00 |
| 65 | add.uo/so、sub.uo/so（rrrr 128 位双写） | A | 4 | 4 | 8 | 8 | 1.00 |
| 66 | mul.uo/so | B1 | 2 | 0 | 0 | 0 | — |
| 67 | div.uo/so、rem.uo/so（64 位） | B3 | 4 | 4 | 260 | 260 | 1.00 |
| 68 | add.si（rd/rb）、aip.si、cmp.ui/si | A | 2 | 2 | 2 | 2 | 1.00 |
| 69 | br.eq/ne、br.n/nn/z/nz/p/np | A2 | 10 | 10 | 10 | 10 | 1.00 |
| 70 | jump（iiii/rrii） | A2 | 2 | 2 | 2 | 2 | 1.00 |
| 71 | call（iiii/rrii） | A3/A4 | 2 | 0 | 0 | 0 | — |
| 72 | ret rdHA, imms18 | A3/A4 | 1 | 0 | 0 | 0 | — |
| 73 | FP 转换（ft2fo/it2fo/fo2ft/…） | B4 | 18 | 18 | 90 | 90 | 1.00 |
| 74 | rf2rf（块复制） | D′ | 1 | 0 | 0 | 0 | — |
| 75 | foadd/ftadd、fosub/ftsub、fomul/ftmul | B4 | 6 | 6 | 42 | 42 | 1.00 |
| 76 | fofma/ftfma | B4 | 2 | 2 | 22 | 22 | 1.00 |
| 77 | foqcmp/ftqcmp、fomin/ftmin、fomax/ftmax、fo… | B4 | 8 | 8 | 8 | 8 | 1.00 |
| 78 | fosclb/ftsclb、fornd/ftrnd | B4 | 4 | 4 | 20 | 20 | 1.00 |
| 79 | fosgnj/ftsgnj、fosgnn/ftsgnn | B4 | 4 | 4 | 4 | 4 | 1.00 |
| 80 | ftdiv/fodiv、ftroot/foroot | B5 | 4 | 4 | 178 | 178 | 1.00 |
| 81 | ftrem/forem | B5 | 2 | 1 | 29 | 29 | 1.00 |
| 82 | ftcls/focls | B4 | 2 | 0 | 0 | 0 | — |
| 83 | ftsgn*、set.w rf | B4 | 1 | 1 | 1 | 1 | 1.00 |
| 84 | cs.* rf | B4 | 3 | 3 | 6 | 6 | 1.00 |
| 85 | tetra 算术/乘除全套（add.ut…rem.st） | A/B2/B3 | 21 | 19 | 92 | 92 | 1.00 |
| 86 | tetra 移位/轮转/位操作族（shl.t/shr.ut/shr.st/rol… | A | 9 | 9 | 18 | 18 | 1.00 |
| 87 | wyde 算术/乘除全套（add.uw…rem.sw） | A/B2/B3 | 21 | 19 | 156 | 156 | 1.00 |
| 88 | wyde 移位/轮转/位操作族（shl.w/shr.uw/shr.sw/rol.… | A | 9 | 9 | 18 | 18 | 1.00 |
| 89 | byte 算术/乘除全套（add.ub…rem.sb） | A/B2/B3 | 21 | 19 | 60 | 60 | 1.00 |
| 90 | byte 移位/轮转/位操作族（shl.b/shr.ub/shr.sb/rol.… | A | 9 | 9 | 18 | 18 | 1.00 |
| 91 | trap（semihosting，cfxha==3 且 immu18[17:8]==0x3FF） | F | 1 | 0 | 0 | 0 | — |
| 92 | trap cfx3（其它 immu18） | G2 | 1 | 0 | 0 | 0 | — |
| 93 | trap 到保留/未实现 cfx ⇒ ILLI 进 hmon | G1 | 1 | 0 | 0 | 0 | — |
| 94 | escape cfx3（旧编码形 [cause_ip, 0/4] 实测） | G3 | 1 | 0 | 0 | 0 | — |
| 95 | cfx2rd/cfx2rc | G4 | 2 | 2 | 2 | 2 | 1.00 |
| 96 | fence（hb≠0 ⇒ ILLI） | A | 1 | 1 | 1 | 1 | 1.00 |
| 97 | lr.*（含 .an/.ar） | E | 12 | 12 | 72 | 0 | 0.00 |
| 98 | sc.*（含 .nr/.ar） | E | 12 | 0 | 0 | 0 | — |
| 99 | swym immu18 | A | 1 | 0 | 0 | 0 | — |
| 100 | ctlz/cttz/ctpop | A | 3 | 3 | 6 | 6 | 1.00 |
| 101 | clmul.o | A | 1 | 1 | 3 | 3 | 1.00 |

> 比值 = Minor 生效表值 / RTL 实测表值（静态列求和；动态行是参数化拍数，不计入和）。访存族 C/D/E 的 0.00 即「交 LSQ + 内存系统」后的重标结果。
> 本表只作 RTL/契约侧历史分层口径；gem5 不再维护 wuming-cycle，Minor 周期报告由 `sim/tools/gem5/check_minor_cycles.py` 现场从 gem5/RTL 输出派生，不读本表、不设阈值。
<!-- END GENERATED: minor-layering -->

## 5. T2 参考重测口径（历史，不再重跑）

- 原「开关 off/on」对照（旧时序 CPU 全表 + functionalMem vs 旧两阶段开关）已随旧时序 CPU 退役，条目作废；不再作为基线或重测依据。
- 现行 Minor/RTL 周期比值由 `make check-gem5-fs-minor`（`sim/tools/gem5/check_minor_cycles.py`）现场从 gem5/RTL 输出派生，不读本表、不设逐拍阈值。

## 6. 维护

- **谁改**：周期模型 §2/§3 或分层策略变化时，改 `sim/tools/gem5/gen_wuming_cycles.py` 与本节，重跑生成器同步下方块。
- **怎么改**：只改「分层策略 / 清零类」与生成块；**不得**在本册新增拍数（拍数归周期模型）。任何拍数变化必须回周期模型 §5 登记。
- **生成器**：`sim/tools/gem5/gen_wuming_cycles.py --check` 校验本册生成块 + `minor-memory-zero` 断言；生成器只产 `sdd/data/wuming-cycles.yaml` 与本册生成块，不再生成 C++ 表。本册不为 `wuqing` 层提供 wuming/minor 表值（自有模型见 `docs/core-wuqing-cycle-model.md`），不得借用。
