# m19-chipyard-029: 控制转移拍按流水模型重排（目标计算与下一条 IP 同拍）

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-026`（已验证）
**可并行分片**：否（chipyard 组件；按文件不相交与其它 chipyard 任务并行）
**预估**：8–16 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**派发条件**：无

**用户裁定（2026-12-05）**：100 MHz 仍是 **M19 目标**，继续推进、不设止损；**036 先合**，029 等其合入后再改 RTL（当前只做只读分析）。

## 背景（用户 2026-12-05 指出的流水模型）

> 「取指是一拍，读操作数是一拍，译码根据情况可以归到某一拍中；而计算跳转目标应该是又一拍，和重新确定下一条指令的地址，可以放在一起。」

**周期契约是实现的派生量**（`AGENTS §1` / `docs/Process-05`：周期数以 RTL 实测为准，定稿后迁入 `docs/core-wuming-cycle-model.md` 并重生成契约），**不是约束实现的先验**。因此本任务先按模型改实现，再重生成周期表/契约数据。

`026` 后 100 MHz 最坏 **−3.142 ns**（13.035 ns、59 级、35×CARRY4），路径：
`qBeat_0_reg[3] → rf/inst[23] → CARRY4 ×35 → rf/srcB[63] → … → nextBeatReg_reg[42]`。

它说明**提交拍里同时存在**：译码/操作数选择（`inst`/`srcB`）、`srcA+srcB+jumpOff`（64 位三输入）、`off = nextIp[45:3] − headBeat`（45 位）、队列 `pop/wait/flush` 决策与 `nextBeatReg` 更新——与用户模型不符。

## 目标

1. **按模型重排**：控制转移的提交拍只保留「**目标计算 + 下一条 IP/队列更新**」，且其输入必须是**已寄存**的（`srcA`/`srcB`/寄存的译码字段 `jumpOff`；`headBeat` 先寄存）。
   - 若当前 `d`/`jumpOff` 或 `headBeat` 是组合进入该拍，改为寄存（不增拍）。
   - 若必须新增一拍才能满足模型（例如把 `jumpTarget` 寄存后再 commit），**照做**；周期表随后按实测重生成。
2. **收锥**：把 `off` 的减法/比较位宽收窄到队列深度（`qCount/pfLive` 只用低位），`off < qCount` 用窄比较。
3. **重生成周期模型**（这是本任务的交付物之一）：`docs/core-wuming-cycle-model.md`、gem5 `src/arch/dadao/wuming_cycles.cc`、`tests/unit/gem5/tiny_hmon/expected.yaml`、周期门控（`check_cycles.py` 等）按新 RTL 实测更新；给「旧值 → 新值」逐类 delta 表（只改实测值，不预设）。
4. **版本号**：周期数据更新不等同于版本升号；若需升 `contracts`/`spec` 版本，**先停下问用户**。

## 验收（贴真实 rc/输出）

1. **100 MHz WNS ≥ 0**、`EXIT=0`+`FLOW_OK`；50 MHz 不退化（基线 **+2.280**）。
2. 功能 58/58、`trap_semihosting` 5 槽、`trap_ciii_cfx`、arch 4 例全 PASS；`check_tiny_hmon` 306。
3. **周期表**：21 类按新 RTL 重测，delta 表逐类给出；gem5/`expected.yaml`/门控同步，`check_cycles` rc=0。
4. **可达 FAIL ≥2**：改回组合译码进提交拍 ⇒ 100 MHz 或功能红；把 `headBeat` 不寄存 ⇒ 时序红。
5. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0。
6. 不接板；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；私有源树；节点 207/208，槽位带 owner；与其它 chipyard 任务按文件不相交并行。
