# m19-chipyard-013: bank 专用端口（rd/rf/rb 2R1W、ra 1R1W）评测

**模块**：chipyard
**项目里程碑**：M19
**依赖**：`m19-chipyard-012`、`m19-chipyard-011`
**可并行分片**：否
**预估**：8–16 h
**档位**：大改
**状态**：待开始

## 背景与用户结论

当前寄存器堆是 **4 bank 共享端口层**：每个读口带 2 位 bank 选择 ⇒ 每个 bank 为每个读口复刻一套 64:1（3 口 × 4 bank = 12 套读多路），写口同理。存储本身已经是四个独立阵列。

用户 2026-11-30 结论：**四个 bank 完全分开（bank 专用端口）**，端口配置为：

- `rd`：**2 读 1 写**
- `rf`：**2 读 1 写**
- `rb`：**2 读 1 写**
- `ra`：**1 读 1 写**

由 263 条指令的字段统计支撑：rd 最坏 3 读（`cs.*`）/2 写（`rrrr`）、rf 最坏 3 读（`ftfma/fofma`）、rb 最坏 2 读（`st.o`/`stm.*`）、ra 最坏 1 读 1 写。

## 目标

1. 把寄存器堆改为**每 bank 独立端口**：每 bank 自己的 64:1 读多路与写解码；操作数槽在输出处用 4:1 × 64 位选择 bank（不再每 bank 复刻端口）。
2. 端口预算按用户结论：rd/rf/rb 2R1W、ra 1R1W。
3. 超预算的指令按 +1 拍串行化，并逐条记录：
   - `cs.*`（3 rd 读）⇒ 第三源单独一拍
   - `rrrr` 双目的（`add/sub/mul .uo/.so`、`clmul.o`）⇒ 第二写单独一拍；目的为 `rd0` 时丢弃、不占第二拍
   - `ftfma/fofma`（3 rf 读）⇒ 第三源单独一拍
4. 保留特殊 0 号语义：`rd0` 恒 0/写丢弃、`rb0`=IP 只读、`ra0` 合成（RACNT/MRPTR）、`rf0`=FCSR（掩码写/sticky/单精度低 32 位）。
5. 保留 RAS 通道与写优先级（`w1 > w0 > RAS` 的等价关系；改成 bank 专用后要重新定义并断言）。

## 验收（逐条贴真实 rc）

1. **功能等价**：改前 RTL 钉 oracle；`tests/inst` 代表例 + FMA/cs/stm/ldm + 特殊 0 号用例逐值相等；`check_arith/fma/mul/fpcvt` 不回归。
2. **周期**：未超预算指令不变；`cs.*`、`rrrr` 双写、FMA 各 +1 拍逐条记录；`div` 28/57、add/sub/mul 7（无第二写时）、fma 10→11 等。
3. **可达 FAIL ≥2 路**：① 把 FMA 第三源少读一拍 ⇒ 功能/周期红；② 把 `cs` 第二拍去掉 ⇒ 结果错；`cp`+md5+`touch` 还原重建回绿。
4. **综合**：50/100 MHz 两档并测（Vivado 2025.1、`xc7k325tffg900-2`、`runtimeoptimized`、DPI stub）；必须带 `FLOW_OK` + `vivado.EXIT=0`；给 LUT/FF/BRAM/DSP 与 WNS，和基线（011 的 A/CF）对比。
5. `check-patch-tree`（干净私有树）chipyard 段 0、`--source-state` OK；不改 spec/契约；版本未升；不接板。
6. 节点跑完清临时目录、核对无残留 Vivado。

## 约束

独立 `git worktree`；**不提交 git**；组件构建用 `tools/infra/private_source.sh chipyard m19-chipyard-013` 的私有树，共享树只读；综合派 `server207/208`、`zzx-NF5280`（两档并行）；完成区不写具体 `.work/**` 路径。

## 合入顺序

`m19-chipyard-012`（转换/缩放切段）先合入，再合本任务；两者都改 `WumingCore`，合并时以本任务的端口布线为准、保留 012 的切段实现与 010 的 m20-004 地址图改动。
