# cfx 寄存器覆盖矩阵（M20 三方一致性口径）

本目录是 `m20-integ-001` 的交付数据：只从 `spec/DADAO-12`（0.8.1）、
`.tao/contracts/contract-see.md`、`spec/Kaiwu-测试机运行环境.md` 与
`contracts/`（`cfx-aliases.txt` / `machine.yaml` / `exec-envs.yaml`）派生，
**不读引擎实现**，也不运行引擎。`m20-integ-002` 用它逐行核对 QEMU / gem5 / RTL。
`cfx_blk`（cfxha 33）的行由 `m23-testcases-001` 按 `DADAO-12 §4.12`（0.8.5-rc）补入。

术语：`bank` = 寄存器组（本矩阵不涉及寄存器组，全部为 cfx 寄存器）。

## 文件

- `cfx-register-matrix.tsv`：寄存器行矩阵。每个**非 reserved cfxha**（12 个）的
  `cg0–63 × rc0–63` 被**恰好一行**覆盖；行可以覆盖 rc/cg 区间或数组（`[i]`）。
- `cfx-platform-applicability.tsv`：cfx 级平台适用性（Tiny / Vast / QEMU user），
  以及 reserved cfxha 段（6–14、16–31、34–60）。
- 检查器：`tools/testcases/integ/check_cfx_coverage.py`（只读上表 + spec/契约，退出码 0/1）。
- `three-way-report.md`：`m20-integ-002` 初版、`m20-integ-005` 随 Vast 新几何
  复核的 QEMU/gem5/RTL × Vast/Tiny 实测报告（覆盖统计、差异清单、不可断言
  复位项的逐类依据）。

## 矩阵列

`cfxha / cfx / cg / rc / regname / access / class / reset / arch / tiny / vast / qemu_user / basis / source / anchor`

- `cg`/`rc`：`N`、`A-B`、`A-B/step`，可用逗号连接多项（如 `1,4-63`、`0-60/4`）。
  数组行用 `[i]` 表示按枚举顺序的第 i 项（`space_*` 为 16 块）。
- `access`：`RW`/`RO`/`WO`/`HW`/`HW/RO`/`HW/RW`；reserved 行固定 `CFXREG`
  （即任何读写都触发 `CFXREG`，与 spec 各表的“访问触发 CFXREG”一致）。
- `class`：复位/语义类别（`sync-mask`、`sync-entry`、`sync-cause`、`exit-intent`、
  `space-*`、`scratch`、`ptw-*`、`cache-*`、`timer`、`dma`、`uart-*`、`blk-*`、
  `time`、`power-ctrl`、`reserved` 等）；`reserved` 与 `arch=reserved` 双向绑定。
- `reset`：spec 表给出的复位值/类别；`HW`、`未定义`、`=exist`、`SRAM_start|platform`
  为非数值表述（按 spec 原文）。
- `arch`：架构层期望，`implemented`（spec 定义了该寄存器）/`reserved`（spec 未定义或
  显式保留，访问 ⇒ `CFXREG`）。
- `tiny`/`vast`/`qemu_user`：该平台**期望状态**，取值 `implemented`/`reserved`/
  `not-applicable`；由 `cfx-platform-applicability.tsv` 与 `arch` 机械派生。
- `basis`：仅当某平台状态与派生值不同（平台特有例外）时给出依据，必须可解析为
  `<doc> §<节>`；平时为 `—`。
- `source`/`anchor`：spec/契约出处（`DADAO-12 §3.1`、`Kaiwu §3` 等）与
  该节内可 grep 的字面锚点；检查器逐行校验节存在且锚点落在节内。
  `cg0`–`cg2` 的 `rc4`–`rc13` 保留规则由 `§3.1` 统一陈述（`§3.2`/`§3.3` 只列寄存器表），
  故这些行引用 `DADAO-12 §3.1`；`rc16`–`rc63` 及各 cfx 未定义的 cg/rc 统一引
  `Kaiwu §3`（未定义 cg/rc ⇒ `CFXREG`）。
- 矩阵**不编码**运行模式与 cg 级授权（cg3 仅 hypv 可访问、`hypv_cg_reg_deleg`、
  `cfxreg`/`cfxmem` 两轴 mask）；这些语义按 `contract-see §3` 由引擎探针核对，
  避免在矩阵里复制一份会漂移的权限表。

### cg7 scratch 窗口（N 相关性，矩阵按缺省 N=2）

`cg7 rc6 = cfx_⟨cfxname⟩_scratch_regs_num`（`DADAO-12 §3.8`）声明 scratch 总数
`N`（范围 **2..16**，复位/缺省 **2**），窗口 = **最高 N 个 rc**（`rc = 64−N … 63`）。
矩阵固定按**缺省 N=2** 表达这一分界：

- `rc62`/`rc63` = scratch（RW、初值未定义）；
- `rc48–61` = reserved（N=2 时不在窗口内 ⇒ 访问 `CFXREG`）；
- `rc7–47` = reserved（永不作为 scratch；`rc0–6` 为配置/计数）。

**N 可配 2..16 ⇒ 分界随 N 移动**：`N>2` 时 `rc48–61` 中落入 `rc=64−N…63` 的槽
变为 scratch（合法实现，访问不再 `CFXREG`）；`N=16` 时整个 `rc48–63` 都是 scratch。
因此本表是**缺省 N=2 的视图，不代表任意 N**；`m20-integ-002` 实测时应先读
`cg7 rc6` 得到 N，再按上式计算窗口，窗口外的 `rc48–61` 才期望 `CFXREG`。
检查器的 `scratch-window` 断言把这一分界冻结为 N=2 视图（改分界即失败），
避免把矩阵当作与 N 无关。

### cfx_blk（cfxha 33，M23）

`cfx_blk` 是块设备层，寄存器面与 `cfx_pmem` 同构，投影自 `DADAO-12 §4.12`：

- `cg8`（INFO/几何，全部只读）：`rc0 exist`、`rc1 sector_size`、`rc2/3
  total_sectors_lo/hi`、`rc4 flags`、`rc5 max_transfer`；`rc6–63` reserved。
- `cg15`（命令/DMA/状态）：`rc0/1 lba_lo/hi`、`rc2 count`、`rc3/4
  dma_addr_lo/hi`、`rc5 cmd`、`rc6 status`、`rc7 err_code`；`rc8–63` reserved。
- `cg16`（中断面）：`rc16 mask`、`rc17 pending`、`rc18 ack`；其余 rc reserved
  （`cg16` 只在 `cfx_hart`/`cfx_pmem`/`cfx_blk` 实现）。`rc16` 复位值按有效位记
  `0x1`（spec 写“全 1”，保留位读 0，与 `cfx_pmem`/`cfx_uart` 同口径）。
- 64 位字段用 **rc 对**：低 rc 存低 32 位、紧随的 rc 存高 32 位
  （`value = (hi << 32) | lo`）；`lba_hi` 当前 SD 只填低 32 位。
- `status`：`bit0 BUSY`（RO）、`bit1 DONE`/`bit2 ERROR`（W1C）；`err_code` 只读、
  `bit0–7` 请求错误与 `bit8–15` 介质错误各自 one-hot，`ERROR` W1C 时一并清除。
- `cg8` 固定字段在 `INFO` 完成前无保证；`cg15` 写入在 `BUSY=1` 期间被忽略。
- 平台：当前三平台均 `not-applicable`（访问 ⇒ `CFXREG`）；M23 计划在 QEMU/gem5
  Vast 实现 `cfx_blk`，实现落地并随 `contract-see §3` 补列（含异步源表 `BLK`）后
  翻 `implemented`。

## 平台适用性列

`cfxha / cfx / tiny / vast / qemu_user / effect / basis_tiny / basis_vast / basis_qemu_user / note`

- 状态词表同上；`effect` 为该平台未实现时的异常：寄存器访问 `CFXREG`；
  reserved cfxha 段另在 `trap`/`escape`/`cfx2rd`/`cfx2rc` 上触发 `ILLI`（`effect=ILLI`）。
- 任何非 `implemented` 状态都必须带至少一条可解析引用：
  Tiny 的边界取 `Kaiwu §3`（测试机实现范围）与 `machine.yaml` 能力位；
  Vast 未实现项取 `contract-see §3`（`cfx1` 取用户 2026-11-29 裁定）；user 机型取
  `machine#user`/`exec-envs#user`
  （无 BootROM、无 monitor/cfx 寄存器面，仅 `trap cfx0,0` 系统调用路径）。
- `cfx_power_ctrl`（`cfx63 cg8 rc1`）在 Tiny 显式未实现（访问 ⇒ `CFXREG`），
  由行内 `basis=Kaiwu §3` 记录，属唯一的一行级例外。

## 一致性规则（检查器逐条判定）

1. **覆盖完整 + 唯一归属**：每个非 reserved cfx 的 `64 cg × 64 rc` 恰好一行；
   任何缺格/重复格都失败。计数现场派生（检查器打印），不写死在本文件。
2. **spec 寄存器 1:1**：`arch=implemented` 且有名寄存器必须与 `contracts/cfx-aliases.txt`
   （由 `tools/spec/gen_cfx_aliases.py` 从 spec 生成）逐格一一对应：缺一、多个、
   名字不符都失败。`cfx_ptw cg8 rc4`（spec 无符号名）与 `cg7` scratch
   （`DADAO-12 §3.8`：无符号别名）是两处显式例外。
3. **reserved ⇒ CFXREG**：`arch=reserved ⇔ class=reserved ⇔ access=CFXREG`，
   且不得被任何平台标为 `implemented`、不得出现在别名表。`cg7` 的 scratch/reserved
   分界按缺省 `N=2` 固定（见上节），不是与 `N` 无关的常量。
4. **平台派生一致**：每行三平台状态必须等于由适用性表派生的值；例外必须给
   可解析的 `basis`（当前只有 `cfx_power_ctrl` 一行）。
5. **平台一致性**：某行在任一平台 `implemented` 时，其它平台的非 `implemented`
   状态必须在该 cfx 级或该行级有显式依据；`arch=implemented` 的行通常至少一个
   平台实现，若三平台全部未实现，则每个平台都必须有可解析依据（当前唯一：
   `cfx1 jmon`，用户 2026-11-29 裁定 Vast 不实现）。
6. **出处可 grep**：每行 `source` 的节必须存在，`anchor` 必须落在该节正文内。

## 平台期望（cfx 级）

- **Tiny**：仅 `cfx3 hmon` 与 `cfx63 power`；其余 cfx 不适用（`Kaiwu §3`）。
  `hmon` 的 `cg15 rc3`（`async_intr_mask`）按 `§4.4` 寄存器表存在（无异步源
  不改变寄存器面）；`cfx_power_ctrl` 是唯一显式未实现的寄存器（`Kaiwu §3`）。
- **Vast**：10 个非 reserved cfx 期望实现；`cfx1 jmon` 不实现（用户 2026-11-29
  裁定，寄存器访问 ⇒ `CFXREG`，依据见适用性表 `basis_vast`/`note`）；`cfx61 uart`
  见待裁定。`cfx1` 与 `cfx33 blk` 的 `arch` 仍为 `implemented`（`DADAO-12` 定义了
  这两个 cfx），但当前三平台均不实现，属“spec 定义、无测试机实现”的显式状态
  （`cfx33` 待 M23 实现落地后翻状态）。
- **QEMU user**：全部不适用（`machine#user` / `exec-envs#user`）。
- **reserved cfxha**（6–14、16–31、34–60）：无寄存器面，四类指令 ⇒ `ILLI`。

## 用法

```sh
python3 tools/testcases/integ/check_cfx_coverage.py   # rc=0 全过；rc=1 有 FAIL；rc=2 输入不可读
```

检查器只打印 `PASS/FAIL <check>: <说明>` 与现场派生的 `INFO` 计数，
不写任何文件、不依赖构建产物，可在任意副本上离线运行。

## 待裁定

`cfx61 uart`：`contract-see §3` 的 Vast 实现范围未列 `cfx_uart`，但
`DADAO-12 §4.10` 定义了该 cfx、`contract-see §3/§6.3` 把 UART 列为异步源
（cfxha 61），M20 引擎任务（QEMU/gem5/RTL）也按异步源实现。本矩阵按“Vast 实现”
标注并在适用性表 `note` 记录；若裁定 Vast 不实现该 cfx，需同步改矩阵与
`contract-see §3`（契约正文归 spec 面）。

`cfx33 blk`：`contract-see §3` 的 Vast 实现范围与异步源表当前均未列 `cfx33`/`BLK`，
故适用性表按 `not-applicable` 投影（`basis_vast=contract-see §3`，访问 ⇒ `CFXREG`）。
M23 计划在 QEMU/gem5 Vast 实现 `cfx_blk`；实现落地并随契约补列（Vast 实现范围 +
异步源表 `BLK`）后，把适用性行改为 `implemented` 并将矩阵 82 行 `vast` 列翻回
`implemented`/`reserved`（派生规则同其它 cfx；本目录不改契约）。
