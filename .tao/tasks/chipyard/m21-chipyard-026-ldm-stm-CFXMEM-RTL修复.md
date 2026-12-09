# m21-chipyard-026: wuming RTL 的 ldm/stm 多元素 CFXMEM info/预检对齐

**模块**：chipyard
**项目里程碑**：M21
**依赖**：`m21-gem5-005`（ldm/stm CFXMEM 语义判定；005 验收后再派本件）
**可并行分片**：否（`WumingCore.scala` 单写者）
**预估**：3–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 chipyard 树 + 仿真）

## 背景（005 证据，语义判定已签认）

`m21-gem5-005` 判定结论已由用户签认（2026-12-09）：**gem5 正确、wuming RTL 错**——`ldm/stm` 多元素越界（guard 边界）时，RTL 的 CFXMEM `info` 报**块基址**、且**无部分写回**，与 gem5 的逐元素语义不符。判定依据：

- `DADAO-12 §3.5`：CFXMEM 的 `info` = **被访问的核内地址**；`contract-tlb` TLB-33 同口径。
- IDL `_ldm`/`_stm` 逐元素 `read`/`write`，越界抛 `CfxMem(info=addr)`（即**触发元素地址**）。
- RTL 现状（`WumingCore`）：`memRangeLegalNow` 只查**首/末 beat**，失败 `enterMemFault(memAddrNow)` 报**块基址**；中途 `enterHmonMem` 的 beat 地址也用 `memBeat`（首 beat）而非当前元素地址。
- `m21-gem5-003` 证据：`ldm` pos704 / `stm` pos886，`info=0x…3fff8`（基址）vs 期望 `0x…40000`（触发元素地址），且 RTL 无部分写回。

## 范围

1. 预检改**逐元素**（覆盖 `guard_lo` 内部空洞，不只查首/末 beat）。
2. `info` = **第一个失败元素的访问地址**（`memNav + k<<width`，`k` 为该元素序号）。
3. 中途 `enterHmonMem` 的 beat 地址同改为当前元素地址（与预检一致）。
4. 修后 `m21-gem5-005` 的比较器 RTL 侧从 KNOWN-DIFF 转 **`RTL aligned`**；`m21-gem5-003` 的 `ldm`/`stm` 两例 PASS。

## 接口规范

- 输入：`DADAO-12 §3.5`、`contract-tlb` TLB-33、`idl/*.idl`（`_ldm`/`_stm`）、`m21-gem5-003` 的对拍证据（pos704/886）。
- 输出：`WumingCore.scala` 的 `ldm/stm` 预检 + `info` 修复 + 005 比较器回归证据。
- 约束：不改 `spec/`、`.tao/contracts/`、版本号；本件**只改 RTL**，不改 gem5；语义 golden = spec/IDL。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 预检逐元素：`ldm/stm` 越界时按**第一个失败元素**报 `info`，覆盖 `guard_lo` 内部空洞（不是只查首/末 beat）。
2. `info` 值 = 触发元素访问地址（`memNav + k<<width`），与 IDL `CfxMem(info=addr)` 一致。
3. 修后 `m21-gem5-005` 比较器 RTL 侧转 `RTL aligned`（不再 KNOWN-DIFF）；`m21-gem5-003` 的 `ldm`（pos704）/`stm`（pos886）两例 PASS。
4. **注入**：把 `info` 改回基址 / 预检改回首末 beat ⇒ 005 比较器 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. 既有板级/仿真门控不回归（按实际可跑项，如 `check-patch-tree`、相关 chipyard 冒烟；无法跑的大项显式 KNOWN-RED + 理由）。

## 约束

只改 `components/chipyard/patches/**`（`WumingCore.scala`）（+ 本任务书）；私有 chipyard 树构建仿真，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：若 `spec/SimRISC-01`/`DADAO-12` 对 `ldm/stm` 预检顺序（整段预检 vs 逐元素）有更明确要求，以 spec 为准；本件默认按「逐元素、部分生效」口径（`DADAO-12` 已允许部分生效）。
- **T2**：本件只改 RTL，不改 gem5；若修复后仍与 gem5 有其它字段差，登记并另行评估，不回改 gem5。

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
