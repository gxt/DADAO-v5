# M19 回顾（FPGA-Tiny：流程 + 上板 + 实测）

> **达成**：2026-12-07 ｜ **册数**：95（见 `README.md` §1）｜ **关闭 issue**：18（见 `issues-closed.md`）

## 1 目标与范围

- **原始目标（用户 2026-11-20）**：**FPGA-Tiny**（Genesys2 `XC7K325T`，无 DDR、裸机）——打通 **Vivado 流程 + 板上签名流回传 + 真实周期/资源实测**；**只上 wuming**（wuqing 留后续机型）。
- **中途加入的时序目标**：2026-12-04 把 **100 MHz** 恢复为正式目标（50 MHz 为回退档），于是整个 12 月上半月都在做关键路径族收敛。
- **2026-12-07 重定义（用户裁定）**：M19 只保留「Vivado 流程 + 板上签名回传 + 周期/资源实测，只 wuming + tiny」，**不再新增任务**；期间 23 件时序任务整册迁 **M21**（流水线：gem5 Minor + rtl-wuqing），wuming 回正轨（常见运算 1 拍等）归 **M22**（FPGA-Vast）。
- **频率判据**：两档并测，100 MHz 为正式目标、50 MHz 为回退档；WNS ≥ 0 为收敛，上板另要求 ≥ 0.5 ns 余量。

## 2 实际交付

- **板级通道（`m19-fpga-001`–`045`，19 册）**：Vivado 流程（`uart_tsi`、`+loadmem` 握手字、TSI 重同步）、one-bitstream + rearm 协议、多放核 + settle（27.9 s/例 → **5.15 s/例**）、签名流回传与 QEMU 逐字节比对。
- **板级正确性（`chipyard-035/036/042`）**：rearm 链挂死根因 = RegRAS 跨例累积（`035`）；rearm 恢复 RF/cfx 复位态（`036`，使 one-bitstream 达到 275/275）；`cfxtrap_deny_cfxperm` 挂起定位 = semihosting 单形态后的收尾 `trap` 需回写 hmon mask（`042`）。
- **语义收敛（`chipyard-030`）**：semihosting 单形态——仿真也走 `hmon→tohost`，Vast 保留 direct 模式；板上与 chipyard 走同一条路径。
- **实测结论**：板上 rearm 全量 **275/275**；50 MHz **+3.165**（达标）；100 MHz **−1.569**（未达标）；资源 LUT 68551 / FF 37858 / BRAM36 64 / DSP 38。
- **周期模型**：264 行周期表按 RTL 实测回填（`docs/core-wuming-cycle-model.md`），21 类周期门控 delta 0。

## 3 关键修复链（板级 13 例超时）

1. **`fpga-014` 发现 13 例 120 s 超时**：同 ELF QEMU 13/13 rc=0 且 console 逐字节一致 ⇒ 不是语义问题。
2. **`testcases-031` / `gem5-032` 定性**：3 例补跑；5 例在 gem5 上也是 0.93–2.05 B 指令的慢例，无 gem5 缺陷。
3. **`fpga-033` 板级定位**：单例可复现 6 例（`raise` 189.9 s 等），但**19 例 rearm 链必挂** ⇒ 把矛头从"慢"转到"链"。
4. **`chipyard-035` 根因**：RegRAS 跨例累积（`SYS_EXIT` 不展开调用链，picolibc 每例留 3 帧，`RACNT=63` 后下一例 `RASOF` 永久循环）；re-arm 分支加 `rd2ra {ra0},{rd0}` 清 RACNT/MRPTR。
5. **`chipyard-036` 补齐**：re-arm 同时恢复 RF/cfx 复位态，one-bitstream + rearm 达到 **275/275**；`fpga-037` 把 `fread` 预算递进到 3600 s（实测 3469.5 s PASS）。

## 4 收尾状态（2026-12-07）

- **任务**：95 册全部 `已验证`；M19 活台账「待开始 / 进行中」为空；23 件时序任务已迁 M21（重编号 `m21-chipyard-001..023`）。
- **issue**：`closed_in: M19` 共 **18** 条（本册 17 + `issues-m20.yaml` 的 1 条跨册项）；M19 open=0。
- **终局证据**：板上 275/275；50 MHz +3.165；功能 57 PASS + 1 KNOWN-RED；周期 21/21；`check-tiny-hmon` 306；`check-idl` 275/275。
- **未达标**：100 MHz −1.569（post-place −1.067），主族 `qHead→memData` 63 条。按 2026-12-07 重定义，该目标移出 M19。
- **基线/未跑**：L1 被其他 M20 会话的过期临时目录挡住、未能在本会话收口；L2 最后一次绿灯在 046 时点，049 之后未重跑。

## 5 关键裁定（最终口径）

| 主题 | 裁定 |
| --- | --- |
| M19 范围 | 只保留流程/板上/实测，只 wuming + tiny；100 MHz 与流水线归 M21，wuming 回正轨归 M22 |
| semihosting 判定 | 统一为 `cfxha == 3 && immu18[17:8] == 0x3FF`；仿真与板上同一条 `trap→hmon→tohost` 路径，Vast 保留 direct |
| 慢例预算 | 按指令数扩展（≥600 s）；`fread` 3600 s 下 PASS（3469.5 s），600 s 常规预算下仍会超时 |
| cfx 寄存器宽度 | 窄字段按自然位宽存储、读写边界截断/补 0（`chipyard-050`） |
| 时序任务归属 | 23 件因频率而做的任务迁 M21 并重编号；M19 不再背 100 MHz 总账 |

## 6 经验与坑（供后续复用）

1. **族条数归零 ≠ 锥被消除**：`chipyard-047` 让 `qHead→memData` 从 19 条归零、100 MHz −0.712，但同一锥只是换成 `qBeat_3` 源 57 条，合并后重放又变回 `qHead` 源 63 条并成为最差。验收必须同时看"同族是否换源继续出现"和 post-place 是否真改善。
2. **route 占比 75–89% 时改逻辑无效**：应削扇出 / 就近寄存 / 换布局策略；`chipyard-020` 的"写回 mux 压平"是负结果（LUT +374、WNS 持平或略差）。
3. **不同 directive 的 WNS 不可互加**：同一 RTL 在 Default 与 AltSpread 下差 0.2–0.9 ns；100 MHz 默认 `place_design` 会布不通（262 overlaps、白跑 5 h 14 m）。
4. **单次放置有随机性**：同构 RTL 多轮 100 MHz 在 −0.71 ~ −1.57 之间摆动，post-place 更可比但不等于稳定。
5. **任务号写进代码/工具会放大耦合**：`2026-12-07` 重编号一次改了 86 个文件（含 9 个 RTL 补丁的注释与 `index` 哈希）。清理议题已记入 `discussing.md`（A/B/C 待裁）。
6. **重放/还原纪律**：M19 全程用 `replay_source` + `cp`+md5 对账；未出现因还原导致的重建不一致。

## 7 遗留（不属 M19 收口阻断）

- **100 MHz 未达成**：主族 `qHead→memData`（93/100 条 `qHead` 源）；后续在 M21 处理，判据与教训见 `docs/DDLN/E-核芯设计/DD-E006` §7。
- **`contract-semihosting §1` 旧表述**：仍写"仿真实现层译码短路"的两形态，而 030 之后已是单形态（`trap→hmon→tohost`）——文档待修，不影响已归档语义。
- **`fread` 慢例**：3600 s 下 PASS（余量 3.6%），600 s 常规预算下会超时；`repeat` 未缩。
- **门控欠账**：L1 未在本会话收口（外部临时目录）；L2 未在 049 之后复跑。
- **任务号清理**：`discussing.md` 记录在案（patch 391 / tools 352 / docs 49 / fpga 22 处装饰性引用），A/B/C 待裁。
