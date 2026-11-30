# Vast arch 三平台 cfx 盘点矩阵

> 任务：`m16-testcases-004`（只读盘点；不改组件）。
> 盘点基线：分支 `m16-testcases-004` 的 `0eb640c5`。组件证据按 `docs/Process-01` 口径
> 指向**补丁树**（`components/<c>/patches/**`，行号 = 该补丁文件内行号）；仓库内脚本/用例
> 直接指文件行号。所有引用均现场核对，未凭记忆补写。
>
> 范围：**只 Kaiwu-Vast**、cfx **0/2/3/4/5/15/32/34/63**、不含 Tiny / linux-user。
> 统计口径：9 cfx × 3 平台 = **27 格**；本文按 `### cfx<N> <name> — <平台>` 一格一节，
> 每节固定五面（寄存器面 / 命令与副作用 / 异常与子原因 / 现有测试载体 / 现有门控）。
> 「缺」的判定依据写在格内（全树 grep 0 命中、cfx 不在实现集合、或契约存在但无对应行）。
>
> **迁移后注（`m16-testcases-006`，2026-11-22）**：Tiny 的 `tests/arch/hmon/` 与
> `tools/gem5/check_tiny_hmon.py` 已迁到 `tests/unit/gem5/`；本文是盘点基线快照，
> 下方「现有测试载体/门控」中的旧路径**保持原样**（不改写历史证据）。Vast 侧无变化。

## 结论摘要

- **QEMU**：cfx0/2/3/4/15/32/34/63 有实现；**cfx5 cache 整体缺**（无 cache 模型，
  cfx5 不在实现掩码 ⇒ 访问按未实现 cfx 报 CFXREG）。待 `m16-qemu-001`。
- **gem5**：与 QEMU 同一实现集合（0/1/2/3/4/15/32/34/63）；**cfx5 缺**，
  且无 `--caches`/访存类型标志。待 `m16-gem5-020`。
- **RTL（chipyard）**：实现集合只有 **cfx3 hmon / cfx4 ptw / cfx63 power**
  （`WumingCfxHa` 仅三个常量）。cfx0/2/15/32/34 缺；cfx5 的 cache 阵列已有，
  但 **cfx5 寄存器/命令面缺**（源码明写「later task」）。待 `m16-chipyard-016`。

---

## cfx0 umon（user monitor）

### cfx0 umon — QEMU

- **寄存器面**：有。cfx0 在 Vast 实现掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`），通用寄存器行由 `cfx_reg_ptr` 解析：cg0–cg2 模式行、cg4 id/version/计数、cg5 异常帧、cg6 scratch、cg15 rc3 本模式异步来源掩码（`cfx_<mode>_async_intr_mask`，复位全 1；旧 `cg8 rc1` 归 reserved ⇒ `CFXREG`）。
- **命令与副作用**：有。`trap`/`escape`/`cfx2rd`/`cfx2rc` 的通用路径（`components/qemu/patches/target/dadao/helper.c.patch:2814`、`components/qemu/patches/target/dadao/helper.c.patch:2872`、`components/qemu/patches/target/dadao/helper.c.patch:2936`、`components/qemu/patches/target/dadao/helper.c.patch:3035`）；U-mode 同步异常目标 = cfx0（`components/qemu/patches/target/dadao/helper.c.patch:343`，`U->0`）。
- **异常与子原因**：有。大类编码 `components/qemu/patches/target/dadao/cpu.h.patch:299`；两轴权限拒绝 `CFXPERM`（`components/qemu/patches/target/dadao/helper.c.patch:63`）；未实现/保留寄存器 ⇒ `CFXREG`（`components/qemu/patches/target/dadao/helper.c.patch:2955`）。
- **现有测试载体**：QEMU bootrom 探针。`tests/arch.yaml:14` 起 10 条 `arch-umon-*`，载体 `tests/arch/umon/*.s`，由 `tools/testcases/arch/run_m5_e2e.py` 配 step5 BootROM 执行（`Makefile:1717`）。
- **现有门控**：`check-arch-smoke`（L2，`Makefile:1708` 的目标，`Makefile:1717` 调 `tools/testcases/arch/run_m5_e2e.py`）。

### cfx0 umon — gem5

- **寄存器面**：有。cfx0 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`），行结构 `NodeCfxRegs`（`components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:124`），通用解析 `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:483`。
- **命令与副作用**：有。`nodeTrap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:929`）、`nodeEscape`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:968`）、`nodeCfxRead/Write`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:1009`/`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:1077`）、异常进入 `nodeCfxEnter`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:308`）。
- **异常与子原因**：有。cause 常量（`components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:55`），结构校验 `checkCauseId`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:319`）。
- **现有测试载体**：无。`tools/gem5/` 只有 Tiny 的 `tools/gem5/check_tiny_hmon.py`，无 Vast 的 umon 用例；`components/gem5/patches/configs/dadao/fs.py.patch` 只提供 `--profile vast` 装载（`components/gem5/patches/configs/dadao/fs.py.patch:118`）。
- **现有门控**：无。

### cfx0 umon — RTL

- **寄存器面**：缺。`WumingCfxHa` 只有 hmon/power/ptw（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:89`），cfx0 无寄存器行；现场 `grep -rl cfx_umon components/chipyard/patches` = 0 命中 ⇒ 未实现 cfxha 在 `GewuFile` 读/写均报 CFXREG。
- **命令与副作用**：缺。`trap`/`escape`/`cfx2rd`/`cfx2rc` 指令译码存在（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1421`、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1565`），但目标 cfx0 无寄存器行/无向量，只能落 CFXREG；无 umon 专属副作用。
- **异常与子原因**：缺。同步异常固定进 hmon（`monitor = 0`，`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:154`），没有 U-mode → cfx0 的路由。
- **现有测试载体**：无。
- **现有门控**：无。

---

## cfx2 smon（supervisor monitor）

### cfx2 smon — QEMU

- **寄存器面**：有。cfx2 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；通用行同 cfx0（`components/qemu/patches/target/dadao/helper.c.patch:1996`）；cg7 的 smon 空间块（`components/qemu/patches/target/dadao/helper.c.patch:1971`）；smon SRAM 64 KiB（`components/qemu/patches/hw/dadao/dadao-machine.c.patch:1155`）。
- **命令与副作用**：有。S-mode 中断源轴读 cfx_smon `cg2 rc4`（`components/qemu/patches/target/dadao/helper.c.patch:2139`）；S-mode 同步异常目标 = cfx2（`components/qemu/patches/target/dadao/helper.c.patch:343`，`S->2`）。
- **异常与子原因**：有。与 cfx0 同一通用 cause 表（`components/qemu/patches/target/dadao/cpu.h.patch:299`）与两轴权限（`components/qemu/patches/target/dadao/helper.c.patch:63`）。
- **现有测试载体**：QEMU bootrom 探针。step5 BootROM 编入 smon 固件（`Makefile:828`），`tools/testcases/arch/min_rom_probe_integ046t.py:391` 经 `cfx2rd` 校验 smon 的向量/切换值（明示「smon is reserved, never entered」）。
- **现有门控**：`check-arch`（L3，`integ046t` 在 `ARCH_CFX_PROBES`，`Makefile:1706`、`Makefile:1733`）。

### cfx2 smon — gem5

- **寄存器面**：有。cfx2 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`），通用解析 `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:483`，cg7 smon 块 `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:457`；smon 64 KiB 区间（`components/gem5/patches/configs/dadao/fs.py.patch:103`）。
- **命令与副作用**：有。异常进入/寄存器读写同 cfx0（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:308`、`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:1009`、`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:1077`）；无 smon 专属命令。
- **异常与子原因**：有。`components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:55` 的 cause 常量；`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:319` 结构校验。
- **现有测试载体**：无（Vast cfx2 无用例；Tiny `check_tiny_hmon` 不覆盖 smon）。
- **现有门控**：无。

### cfx2 smon — RTL

- **寄存器面**：缺。`WumingCfxHa` 无 smon（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:89`）；现场 `grep -rl cfx_smon components/chipyard/patches` = 0 命中。
- **命令与副作用**：缺。无 cfx2 行，寄存器访问报 CFXREG；异常只进 hmon。
- **异常与子原因**：缺。无 S-mode → cfx2 路由（`monitor = 0`，`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:154`）。
- **现有测试载体**：无。
- **现有门控**：无。

---

## cfx3 hmon（hypervisor monitor）

### cfx3 hmon — QEMU

- **寄存器面**：有。cfx3 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；通用行 + cg7 hmon 空间块（`components/qemu/patches/target/dadao/helper.c.patch:1972`）；hmon SRAM 64 KiB（`components/qemu/patches/hw/dadao/dadao-machine.c.patch:1135`）；H-mode 目标 = cfx3（`components/qemu/patches/target/dadao/helper.c.patch:343`）。
- **命令与副作用**：有。`trap` 移交/`escape` 返回与帧块异步（`components/qemu/patches/target/dadao/helper.c.patch:2814`、`components/qemu/patches/target/dadao/helper.c.patch:2872`、`components/qemu/patches/target/dadao/helper.c.patch:2254`）；异常进入 `cfx_enter` 保存 prev-mode/prev-cfx（`components/qemu/patches/target/dadao/helper.c.patch:2123`）。
- **异常与子原因**：有。全部同步大类（`components/qemu/patches/target/dadao/cpu.h.patch:299`）+ `CFXMEM`/`CFXPERM` 子原因（`components/qemu/patches/target/dadao/helper.c.patch:570`、`components/qemu/patches/target/dadao/helper.c.patch:792`）。
- **现有测试载体**：QEMU bootrom 探针。`tools/testcases/arch/min_rom_probe_integ046t.py:7` 覆盖 power→hmon→测试体链与 hmon 帧；`tests/arch/hmon/tiny_hmon_min.S` 走 Tiny 的 `integ007t`（不在 Vast 范围）。
- **现有门控**：`check-arch`（L3，`integ046t`/`integ007t` 均在 `ARCH_CFX_PROBES`，`Makefile:1706`）。

### cfx3 hmon — gem5

- **寄存器面**：有。cfx3 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`），cg7 hmon 块 `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:457`，hmon 区间 `components/gem5/patches/configs/dadao/fs.py.patch:102`。
- **命令与副作用**：有。`nodeCfxEnter`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:308`）、`nodeTrap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:929`）、`nodeEscape`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:968`）、帧屏蔽异步（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:283`）。
- **异常与子原因**：有。`components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:55` cause 常量；`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:319` 结构校验；`CFXMEM` 子原因在 TLB 侧（`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:151`）。
- **现有测试载体**：gem5 FS，但**仅 Tiny**：`tools/gem5/check_tiny_hmon.py:1`（Tiny 两件装载 + hmon）；Vast 无 hmon 用例。
- **现有门控**：手工脚本（`python3 tools/gem5/check_tiny_hmon.py`；`Makefile` 无该目标）。Vast 侧无。

### cfx3 hmon — RTL

- **寄存器面**：有。hmon 是 `WumingGewuParams` 的第一项（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:134`），通用行解析 `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:467`；hmon 帧归属 `monitor = 0`（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:154`）。
- **命令与副作用**：有。`trap`/`escape`（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1421`、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1565`），异常进入/返回 `GewuFile`（`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:721`）。
- **异常与子原因**：有。`GewuCauseId` 子原因表与 wyde 规则（`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:100`），帧写入点结构断言（`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:742`）。
- **现有测试载体**：RTL ELF+loadmem。`tools/chipyard/excp/causeid.S:1`（全宽 cause_id/cause_info）与 `tools/chipyard/excp/prevcfx.S:1`（power→hmon 移交与 `cg5 rc1`）。
- **现有门控**：手工脚本（`tools/chipyard/excp/check_causeid.py:1`、`tools/chipyard/excp/check_prevcfx.py`；`Makefile` 无 chipyard 目标）。

---

## cfx4 ptw（page table walker / TLB）

> **迁移后注（`m16-testcases-010`，2026-11-22）**：cfx4 的 QEMU 载体已迁到
> `tests/arch/ptw/ptw_carrier_tlb.py`，`tests/arch.yaml` 登记 15 条 `arch-ptw-*`
> （`kind: driver`、`machine: vast`、`platforms: [system]`）；QEMU 与 gem5（shim）
> 逐条 29/29 检查通过，`arch-ptw-002/006/007` 的 10 个签名槽逐槽相同。RTL 侧
> 仍由 `m16-chipyard-018` 接。下方 QEMU 行的旧路径注记保留为盘点基线。
>
> **S/U 运行模式注（`m16-testcases-019`，2026-11-25）**：同一 15 条在
> hmon/smon/umon 各跑一次（共享 `common/env-*`；测试页 PTE 的 HSJU = H|S|U），
> PTE 的 S/U 轴在 `arch-ptw-011` 的 `checks_by_mode` 里逐模式构造；`arch-ptw-013`
> 提升为 RTL `signature`（`PTW_CASE=13`，3 槽）。
>
> **ADWBFAIL 收口注（`m16-testcases-023`，2026-11-25）**：用户裁定**页表必须放内存**
> （PTE 一律用内存物理地址，不得放 BootROM/只读镜像）且**不构建 ADWBFAIL 用例** ⇒
> `arch-ptw-007` 删除 `flush_adwbfail` 子项（签名槽 13 → 11，`007` 只留 `flush_ok` 2 槽），
> **`arch-ptw-014` 整条删除**（同类 ADWBFAIL 构造，case 数 15 → 14，RTL 的 gap 只剩
> `015`）、`DIV-14` 删除、`DIV-04` 关闭（`wont-fix`）。RTL 的 `ptw_walk`（`CASE_ADWB`）/
> `ptw_tlb`（`CASE_OR`）注入镜像仅为实现层内部证据，**不构成用例覆盖**。

### cfx4 ptw — QEMU

- **寄存器面**：有。cfx4 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；ptw enable（`cg8 rc8`）、PTW 故障细节（`cg8 rc4`，16 位 one-hot）、`cg9 rc0` PTBR、`cg12 rc0..3` TLB 控制/ASID/始/长（`components/qemu/patches/target/dadao/helper.c.patch:2048`）。
- **命令与副作用**：有。`tlb_control` 写即执行（`components/qemu/patches/target/dadao/helper.c.patch:707`、`components/qemu/patches/target/dadao/helper.c.patch:3125`）；两级步查 `dadao_ptw_walk`（`components/qemu/patches/target/dadao/helper.c.patch:771`）；TLB 命中/填充（`components/qemu/patches/target/dadao/helper.c.patch:536`、`components/qemu/patches/target/dadao/helper.c.patch:633`）。
- **异常与子原因**（0.8.1 口径）：有。PTW 缺失/小页缺失/权限拒绝/PTE 回写失败统一为同步 cause `PTWFAULT`（`1<<15`），细节写 `cfx_ptw cg8 rc4` 的 16 位 one-hot（`MISSIGP/MISSISP/MISSIGPF/MISSISPF/MISSDGP/MISSDSP/MISSDGPF/MISSDSPF/NUPERM/NJPERM/NSPERM/NHPERM/NRPERM/NWPERM/NXPERM/PTWACCERR`），父 `CFXPERM`/`CFXMEM` = 0，`cause_info` = 访问 VA（`PTWACCERR` = PTE 物理地址）；`CFXPERM` 只表示 cfx 来源掩码拒绝、`CFXMEM` 只表示非 PTW 核内访存（`components/qemu/patches/target/dadao/helper.c.patch` 的 `dadao_sync_cause`/`dadao_tlb_check`/`dadao_ptw_walk`、`components/qemu/patches/target/dadao/cpu.h.patch`）。
- **现有测试载体**：QEMU bootrom 探针。`tests/arch/ptw/ptw_carrier_tlb.py:1`（14 条 `arch-ptw-001..013`/`015`，期望清单 `tests/arch/ptw/expected.yaml:1`，驱动 `tests/arch/ptw/check_tlb.py`）；`m16-testcases-010` 由 `tools/testcases/arch/min_rom_probe_tlb.py` 迁入。另有 `tools/testcases/arch/min_rom_probe_integ039t.py`、`tools/testcases/arch/min_rom_probe_integ040t.py`（RAM/页表场景，未迁）。
- **检查点 → `contract-tlb` 条款**：`001` 填充/命中（TLB-08/10）；`002` 命中不重读 PTE（TLB-07）；`003` invalid+VA（TLB-23）；`004` range/size=0/保留 scope/scope=all（TLB-22/23/24）；`005` ASID_ANY/G（TLB-05/25/26）；`006` clean A/D 回写/保留（TLB-14/15/17）；`007` flush 回写+删除（TLB-17/15）；`008` 写 PTBR/ASID/`ptw_enable` 不隐含失效（TLB-29）；`009` `ptw_enable=0` bypass（TLB-41/43）；`010` 未映射 `PTWFAULT` + `MISSDGP`/`MISSIGP`（TLB-35）；`011` 权限子原因（TLB-32/34）；`012` 改 PTE 需显式失效（TLB-07/18）；`013` `VA[47:42]≠0` bypass（TLB-40/41）；`015` 内存窗口 ILLI `cause_info`（ADR-0004 D5.6 + `contract-see §6.1`）。**`PTWACCERR`（原 ADWBFAIL）不做用例**（用户 2026-11-25 裁定：页表必须放内存 + 不构建 ADWBFAIL 用例；`DIV-04`）。
- **现有门控**：`check-arch`（L3；`integr039t`/`integr040t` 在 `ARCH_CFX_PROBES`；`tests/arch/ptw/ptw_carrier_tlb.py` 由 `ARCH_PTW_CARRIER` 单独调起）。

### cfx4 ptw — gem5

- **寄存器面**：有。cfx4 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`）；ptw 行解析 `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:526`（enable/PTBR/TLB 控制）。
- **命令与副作用**：有。TLB 维护与步查在 `components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:127`（PTE 回写）与 `components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:146`（缺页子原因）+ `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:1080` 一带的 `tlbControl` 执行。
- **异常与子原因**：有。`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:151`（IGPTRAP/DGPTRAP/ISPFTRAP/DSPFTRAP）、`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:167`（NU/NH PERM）、`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:262`（NX/NW/NR）、`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:308`（ADWBFAIL）、`components/gem5/patches/src/arch/dadao/node_tlb.cc.patch:378`（NONPTW）。
- **现有测试载体**：`tests/arch/ptw/check_tlb.py` 经 `tools/testcases/parity/qemu_gem5_shim.py`（`-machine kaiwu-vast`）跑 14 条 `arch-ptw-*`（`m16-testcases-010`；QEMU 与 gem5 逐条通过，已接线签名流逐槽相同）。
- **现有门控**：无（`run_arch.py` 按需跑，不进 L2/L3）。

### cfx4 ptw — RTL

- **寄存器面**：有。`GewuPtwParams`（`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:225`）与六个行译码（`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:479`）；ptw 仅 `useVM = true` 的 Vast 注入（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:147`）。
- **命令与副作用**：有。`tlb_control` 写脉冲与 scope/size 校验（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1582`）；步查 `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingPtw.scala.patch:415`；I/D TLB `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingTlb.scala.patch:65`。
- **异常与子原因**：有。`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingPtw.scala.patch:303`（HSJU→NU/NH PERM）、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingPtw.scala.patch:306`（NX/NW/NR）、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingPtw.scala.patch:491`（ADWBFAIL）、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingPtw.scala.patch:417`（NONPTW）；`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingTlb.scala.patch:171`（IGPTRAP/DGPTRAP）。
- **现有测试载体**：RTL ELF+loadmem。`tests/arch/ptw/ptw_regs.S:1`（寄存器面 19 记录）、`tests/arch/ptw/ptw_walk.S:1`（两级步查/A-D）、`tests/arch/ptw/ptw_tlb.S:1`（I/D TLB）；`tests/arch/ptw/ptw_sig.S` 是 14 条 `arch-ptw-*` 的 RTL 承载（002/006/007 逐槽签名，其余 guest 断言）。
- **现有门控**：`tests/arch/ptw/check_ptw_rtl.py`（cfx4 的 RTL 驱动，`rtl-coverage.yaml` 映射 14 条）；额外检查点 `check_ptw_regs.py` / `check_ptw_walk.py` / `check_ptw_tlb.py`（`Makefile` 无单独目标；RTL 经 `run_arch.py --platforms chipyard`）。

---

## cfx5 cache（cache organization）

> 下面三格是 `m16-testcases-004` 的**盘点基线**（cfx5 未实现）；实施状态与
> `m16-testcases-009` 的三方用例覆盖映射见本节末「三方用例覆盖映射」。

### cfx5 cache — QEMU

- **寄存器面**：缺。cfx5 不在 Vast 实现掩码（`components/qemu/patches/target/dadao/cpu.c.patch:55` 只有 0/1/2/3/4/15/32/34/63），访问按未实现 cfx 报 `CFXREG`（`components/qemu/patches/target/dadao/helper.c.patch:2955`）；现场 `grep -rn "cfx_cache\|cache-model" components/qemu/patches` = 0 命中。
- **命令与副作用**：缺。无 cache 模型、无 cfx5 clean/invalidate 命令；同样 0 命中（arch 规定 `-machine kaiwu-vast,cache-model=on` 属 `m16-qemu-001`）。
- **异常与子原因**：缺。除「cfx5 寄存器访问 ⇒ CFXREG」外，无 cfx5 自身 cause/子原因。
- **现有测试载体**：无。
- **现有门控**：无。

### cfx5 cache — gem5

- **寄存器面**：缺。`kCfxhaMap` 无 5（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`）；现场 `grep -rn "cfx_cache\|CfxhaCache\|cache-model" components/gem5/patches` = 0 命中。
- **命令与副作用**：缺。FS 配置明写 `no caches`（`components/gem5/patches/configs/dadao/fs.py.patch:23`），未接 `--caches`，也无 `IsLoad/IsStore/IsAtomic`（现场 grep 0 命中）。
- **异常与子原因**：缺。无 cfx5 专属 cause；cache 相关访存异常仍走 cfx4/cfx3。
- **现有测试载体**：无。
- **现有门控**：无。

### cfx5 cache — RTL

- **寄存器面**：缺。`GewuParams` 的 cfx 序列只有 hmon/power/ptw（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:132`），无 cache 行 ⇒ CFXREG。
- **命令与副作用**：缺。cache 阵列已实现（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCache.scala.patch:135`），但 clean/invalidate 端口仅供内部，源码明写「`cfx5` wiring is a later task」（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCache.scala.patch:49`、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCache.scala.patch:158`；`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:747`、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch:1060`）。
- **异常与子原因**：缺。无 cfx5 命令面，故无 cfx5 自身异常；cache 访存异常仍走 cfx4/cfx3。
- **现有测试载体**：无 cfx5 寄存器用例。`tools/chipyard/dcache/vastdcache.S:1` 与 `tools/chipyard/icache/vasticache.S:1` 只测 cache 阵列（命中/缺失/替换），不测 cfx5 寄存器/命令。
- **现有门控**：手工脚本（`tools/chipyard/dcache/check_vastdcache.py:1`、`tools/chipyard/icache/check_vasticache.py:1`；不覆盖 cfx5）。

### cfx5 cache — 三方用例覆盖映射（`m16-testcases-009`）

实际状态：QEMU（`m16-qemu-001/002/003/005`）、gem5（`m16-gem5-020/021/022/023/024`）、
RTL（`m16-chipyard-016/017`）均已实现 cfx5；`run_arch.py --cfx 5` 的三个后端
（QEMU/gem5 经 `check_cache.py`、RTL 经 `check_cache_rtl.py`）用**同一 case、
同一槽序**逐槽比较（期望源 `tests/arch/cache/cache_oracle.py`）。

| case / 槽组 | 覆盖条款（`m16-spec-001` 落地的 `contract-cache`） |
| --- | --- |
| `arch-cache-001` `exist`/`enable_*` | CACHE-03/06/07/27（bit0=I、bit1=D、复位=exist、保留位读 0） |
| `arch-cache-001` `addr_start_*`/`addr_size` | CACHE-03/18（`PA[55:0]`，`[63:56]` 读 0）/ CACHE-17 的操作数宽度 |
| `arch-cache-001` `d_invalidate_single` | CACHE-15/16/20（单行 invalidate 丢弃脏行、不写回） |
| `arch-cache-001` `d_clean_single` | CACHE-16/20（clean 写回并保留行） |
| `arch-cache-001` `d_flush_single` | CACHE-16/20（flush 写回；行删除由 RTL 日志断言） |
| `arch-cache-001` `i_invalidate_single`/`i_flush_single`/`i_invalidate_range` | CACHE-17/19（I 侧 invalidate 丢弃、flush 等价；取指重取） |
| `arch-cache-001` `id_invalidate_nodrop`/`id_flush_refetch`/`id_clean_writeback` | CACHE-21（`[15:14] = 11` 同选：操作/范围两维两侧共用 ⇒ clean/invalidate/flush 三条合法命令各一；`11\|flush` 的 I 侧丢弃 + D 侧写回 ⇒ 取新码，先 I 后 D 由 RTL 日志核） |
| `arch-cache-001` `enable0_invalidate_noop` | CACHE-08（使能位为 0 时该侧不维护） |
| `arch-cache-001` `mmio_noop` | CACHE-22（无行/不可缓存 PA 无效果、不报异常） |
| `arch-cache-001` `noop_sel0`/`noop_opnone` | CACHE-09/11/12/13（判序；两处无条件 no-op 不检查范围/size） |
| `arch-cache-002` `d_line_*` | CACHE-16（PA 单行只匹配包含 `addr_start` 的行） |
| `arch-cache-002` `d_*_range_*` | CACHE-17/20（区间相交匹配；两行都作用） |
| `arch-cache-002` `d_range_outside_kept` | CACHE-17（区间外不匹配） |
| `arch-cache-002` `d_*_all` | CACHE-15/20（all 忽略 start/size） |
| `arch-cache-003` `cfxreg_*` | CACHE-03/04/08/14/25（读 WO/写 RO/保留 rc/非法编码 ⇒ `CFXREG`；`cause_info` = 指令编码；`enable=0` 不抑制校验） |
| `arch-cache-003` `no-partial-effect` | CACHE-14/25（非法命令在任何维护动作之前失败） |
| `arch-cache-004` `off-*` | CACHE-27（off：cfx5 存在、`exist=0`、寄存器可访问、合法命令接受无效果、非法仍 `CFXREG`） |
| `arch-cache-001/002` RTL 缓存日志 | CACHE-08/17/19/20（I|clean 不发出；flush 写回+删除；区间只枚举两行） |

**未覆盖（显式登记，不假装全覆盖）**：

- CACHE-21「两侧全选先 I 后 D」的**逐侧不同操作**（如任务书写的
  `I|invalidate` + `D|clean`）在本编码下**不可表达**：控制字的操作（`[1:0]`）与
  范围（`[3:2]`）两维两侧共用，`[15:14] = 11` 只多选一个侧（CACHE-09/10）。
  同选面因此按三条合法命令覆盖（`arch-cache-001` 的 `id_*` 三槽）：
  `11|invalidate`（两侧都丢弃、脏行不写回 ⇒ 读回内存旧值）、`11|flush`
  （I 侧丢弃 + D 侧写回 ⇒ 取指新码；「先 I 后 D」由 RTL 缓存日志的 I 侧事件
  不晚于 D 侧事件核）、`11|clean`（I 侧 no-op + D 侧写回）。**顺序本身在签名槽
  上没有可观测差**（I/D 独立、同步完成），只有 RTL 日志能核 I→D；
  QEMU/gem5 侧只判「一条命令的两侧效果都成立」。
- CACHE-29 per-hart：本测试机单 hart，跨 hart 维护/一致性不在范围。
- CACHE-05 组织（容量/行大小/组数/替换）：实现自由，`arch-cache-004` 之外不设
  geometry 断言；RTL 的专项探针（`cfx5_maint.S`）仍保留日志级几何检查。
- **Tiny 无 cfx5**（CACHE-28）不在 `tests/arch` 的 scope（本目录只测 Vast）；由
  `tools/testcases/arch/min_rom_probe_integ042t.py` 的 Tiny 面与 `m16-qemu-001` 的
  `-M kaiwu-tiny,cache-model=on` 启动拒绝覆盖。
- **DMA 直读内存**：D 侧可见性由「invalidate/flush 后重填读回」观察，没有使用
  `cfx_pmem` 的 PA→SRAM DMA；DMA 直读要访问 `cfx_pmem` SRAM（PTW 之外的内部窗口），
  其权限/模式面另立子用例。
- QEMU 的 I 侧「D clean 后不失效仍取到新码」不可判（TB 自动失效），见
  `tests/arch/expected-divergences.yaml` DIV-15；该点由 RTL 缓存日志承担。
- `arch-cache-004` 无 RTL 承载（无 `cache-model` 开关），`rtl-coverage.yaml` 记 gap。

---



## cfx15 hart（hart 标识 / 定时器）

### cfx15 hart — QEMU

- **寄存器面**：有。cfx15 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；`cg8 rc0/2/3` = hart_id/cycle/insn，`cg8 rc4/rc5` 归 reserved ⇒ `CFXREG`；`cg15` 为异步入口记录/捕获缓冲（`rc0`–`rc2` prev run mode / prev cfx / prev ip、`rc3` prev intr mask、`rc4` `async_src_frame`、`rc5` 原始 pending 汇总，均 HW/RO 且软件写忽略）+ `rc14` switch（复位 2，同时是异步进入的运行模式上限：仅当前模式 ≤ 该值才进入）、`rc15` vector（低 2 位写忽略），`rc6`–`rc13` ⇒ `CFXREG`，`cg9` 归 reserved ⇒ `CFXREG`；`cg16` 为定时器源接口：`rc0` ctrl（仅 bit0 ENABLE）、`rc1` cmp、`rc16` mask（复位全 1）、`rc17` pending（RO）、`rc18` ack（W1C）（`m18-qemu-009`；`dadao_hart_async_reg_read`/`_write`、`dadao_hart_timer_reg_read`/`_write`）。
- **命令与副作用**：有。单 hart 一次性定时器：`cg16 rc0/rc1` 写、arming（`dadao_hart_timer_reg_write`/`dadao_hart_timer_arm`）；到期置 `cg16 rc17` bit0（ack 才清、进入不清）；hart-first 下 TIMER/PMEM_DMA 的源 pending 各归源 `cg16`，来源 mask 在**当前运行模式 monitor** 的 `cg15 rc3`（复位全 1），投递目标固定 `cfx_hart` 的 `cg15 rc15` 向量 / `cg15 rc14` 模式；同一指令边界把所有 `pending & ~源mask` 且 monitor 放行的源合并成一次捕获（`cg15 rc4` `async_src_frame` 位图并集，`excp_async_num` 每次进入 +1）。
- **异常与子原因**：有。异步源**不占 `excp_cause_id`**、无 `cause_info`，源身份 = 源 cfxha（TIMER 15、PMEM_DMA 32）；异步进入只写 `cg15 rc0`–`rc4` 与 **hart 自己的 `cg5 rc8`–`rc11`**（出口意图），**不写** hart `cg5 rc0`–`rc3`；`cg15` 是**进入瞬间的捕获缓冲**：每次进入整体覆盖，无 `frame_valid`、无软件清 `src_frame`、无「帧活动期」门控；异步返回走 `escape cfx_hart`（同步/异步共用出口：跳 `cg5 rc10`、切 `rc8`/`rc9`、`rc11` 整字恢复目标模式 monitor `cg15 rc3`），`escape` 的 `imms18` 必须 0（非 0 ⇒ `ILLI`），目标升权/未实现 cfx/无 monitor ⇒ `CFXESC`（`m18-qemu-008`/`m18-qemu-009`）。
- **现有测试载体**：QEMU 单元探针。`tools/testcases/arch/min_rom_probe_m18qemu009.py:1`（20 例 / 164 断言：cg15/cg16 布局与 reserved、timer 事件/ack/使能即检、mask 门控、进入不清 pending、双源合并、DMA ack 只清 pending、escape rc11 → monitor `cg15 rc3`、`cg15 rc14` 进入上限（默认 2 时 `hypv` 不进入且 pending 保留、回到 `supv` 进入；`rc14=3` 时 `hypv` 进入并 `escape` 返回）；cfx1（jmon）未实现时 `trap cfx1`/寄存器访问 ⇒ `CFXREG`；`--self-test` 逐断言可达 FAIL）；`tools/testcases/arch/min_rom_probe_m18qemu008.py:1`（cg5 入口记录/出口意图、cg0–cg3 rc14/rc15、`escape` 四类拒绝；`m18-testcases-005` 已迁到 0.8.1-rc）；`tests/arch/hart/cfx15.S` + `check_cfx15.py` 的静态布局解析已同步 0.8.1-rc，已由 `m18-testcases-005` 迁到 0.8.1-rc 并在 QEMU 逐槽 PASS。
- **现有门控**：`check-arch`（L3 保留清单，`integ050t`/`integ051t` 在 `ARCH_CFX_PROBES`；当前 `check-arch` 只跑 smoke/046t/tlb 载体）。

### cfx15 hart — gem5

> `m18-gem5-004` 落 **R3 出口帧**，`m18-gem5-005` 迁到 **0.8.1-rc 源接口**（`cfx_hart cg15` 捕获、monitor `cg15 rc3` 掩码、`cg16` mask/pending/ack、`escape cfxHA`；`DIV-16` 已关闭）。

- **寄存器面**：有。cfx15 在 `kCfxhaMap`；`hartRegRead`（cg8 rc0/2/3；rc1/rc4/rc5 归 reserved ⇒ `CFXREG`）、`hartAsyncRegRead`/`hartAsyncRegWrite`（`cg15 rc0`–`rc5` 入口记录/汇总 HW/RO、`rc6`–`rc13` ⇒ `CFXREG`、`rc14` RW 复位 2、`rc15` RW 48 位低 2 位忽略）与 `hartTimerRegRead`/`hartTimerRegWrite`（`cg16 rc0` ctrl 仅 ENABLE、`rc1` cmp、`rc16` mask、`rc17` pending RO、`rc18` ack W1C）——`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch`。
- **命令与副作用**：有。定时器事件 `NodeTimerEvent`/`nodeTimerExpire` 置 `cfx_hart cg16 rc17` bit0（边沿一次、ack 才清、进入不清；写 cmp 只 re-arm；ENABLE 0→1 即使能即检）；`nodeDeliverAsync` 在事件/放行写之后的指令边界按源 `cg16 rc16` mask、**当前运行模式 monitor** 的 `cg15 rc3` 与运行模式上限 `cg15 rc14` 求值，`pending & ~源mask` **一次性**进一次捕获（`cg15 rc0`–`rc4`：prev mode/cfx/ip/mask + 源位图；`rc5` = 源 pending 实时汇总、进入不清；`excp_async_num` 每次 +1），**每次进入整体覆盖** `cg15`（无 `frame_valid`），入口 = `cg15 rc15` 的 supv 单向量、`rc14` 进入模式/上限、`cause_ip` = 提交后的 `rb0`。
- **异常与子原因**：有。异步源**不占 `excp_cause_id`**（源身份 = 源 cfxha 15），无 `cause_info`；`cg5 rc0`–`rc5` 入口记录/原因字段 HW/RO（写 ⇒ `CFXREG`）、`rc8`–`rc11` 出口意图（进入复制、`rc11` 复位全 1）；`cg0`–`cg3` 的 switch/vector 在 `rc14`/`rc15`，旧 `rc8`/`rc10` ⇒ `CFXREG`；异步进入只写 hart `cg5 rc8`–`rc11`、不写 `rc0`–`rc3`；`escape cfxHA`（`imms18` 非 0 ⇒ `ILLI`）按当前 cfx 的 `rc8`–`rc11` 返回：`cfxha` 不符/升权/目标未实现/无 monitor ⇒ `CFXESC`，`rc11` 整字写目标 monitor `cg15 rc3`。
- **现有测试载体**：`arch-hart-001/002`（`tests/arch/hart/check_hart.py`，QEMU/gem5 与 RTL 共用同一 `cfx15.S`）；三方逐槽。
- **现有门控**：`run_arch --cfx 15 --platforms qemu,gem5,chipyard`。

### cfx15 hart — RTL

> `m18-chipyard-002/003` 已迁到 `ADR-0061` R3 出口帧 + `ADR-0064` 0.8.1-rc
> 源接口（`cg15` 捕获、`cg15 rc3` monitor 掩码、`cg16 rc16/17/18`）。

- **寄存器面**：有。`cg8 rc0/2/3` hart_id/cycle/insn（`rc1`/`rc4`/`rc5` 归 reserved ⇒ `CFXREG`）；`cg15` 捕获组 `rc0`–`rc5` HW/RO、`rc14` switch（复位 2，兼运行模式上限）、`rc15` vector、`rc6`–`rc13` ⇒ `CFXREG`；`cg16` TIMER 源接口 `rc0` ctrl（仅 ENABLE）/`rc1` cmp/`rc16` mask/`rc17` pending（RO）/`rc18` ack（W1C）；`cg9` 归 reserved。
- **命令与副作用**：有。TIMER 到期边沿置 `cg16 rc17` bit0（ack 才清、进入不清、写 cmp 只 re-arm、ENABLE 0→1 即使能即检）；每源 `pending & ~源mask` + monitor `cg15 rc3` + 运行模式上限 `cg15 rc14` 一次性合并进入；`cg15 rc4` = 本次源集合、`rc5` = 原始 pending 实时汇总（进入不清）；`cg15` 每次进入整体覆盖。
- **异常与子原因**：有。异步源不占 `excp_cause_id`；`escape` 按 `cg5 rc8`–`rc11` 返回、`rc11` 整字写目标 monitor `cg15 rc3`。
- **现有测试载体**：`tests/arch/hart/cfx15.S`（RTL 承载 `cfx15.lds` + `check_hart_rtl.py`；`arch-hart-001/002` 在 Vast 上逐槽 PASS，仅 `DIV-17` 的 2 槽为 BootROM 交付环境差异）。
- **现有门控**：`run_arch --case arch-hart-001/002 --platforms chipyard`（`m16-testcases-013`）。

---

## cfx32 pmem（64 KiB SRAM + DMA）

### cfx32 pmem — QEMU

- **寄存器面**：有。cfx32 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；64 KiB SRAM 窗口（`components/qemu/patches/target/dadao/helper.c.patch:1058`；宿主侧映射 `components/qemu/patches/hw/dadao/dadao-machine.c.patch:1119`）；`cg15 rc0..4` DMA 引擎寄存器（`components/qemu/patches/target/dadao/helper.c.patch`）、`cg16 rc16/17/18` 中断面（mask/pending/ack；`m18-qemu-009`）；cg7 pmem 块。
- **命令与副作用**：有。`cg15 rc3` 写 START 触发 DMA，1 ms 虚拟时间完成；BUSY 期间写 rc0..3 被忽略；`dma_ctrl` bit2 及以下保留（读 0/写忽略，删除 `IRQ_EN`）；完成（`DONE` 或 `ERROR`）置 `cg16 rc17` bit0（`DONE|ERROR` 合并、ack 前多次完成不计数）；`cg16 rc18` W1C 只清中断 pending，`dma_status` 的 `DONE/ERROR/ERR_CODE` 仍由自身 W1C 清。
- **异常与子原因**：有。`PMEM_DMA` 源身份 = 源 cfxha 32（不占 `excp_cause_id`）；PA/尺寸/CFX 越界错误码。
- **现有测试载体**：QEMU 单元探针 `tools/testcases/arch/min_rom_probe_m18qemu009.py:1`（cg16 布局、ack vs status、双源合并）；`tools/testcases/arch/min_rom_probe_integ042t.py` 的寄存器槽位已迁到 0.8.1-rc（异步返回路径 KNOWN-RED）；`integ047t` 不受寄存器搬迁影响；**arch 用例** `arch-pmem-001/002`（`tests/arch/pmem/check_pmem_dma.py`，静态布局与运行时槽位均已按 `m18-testcases-005` 迁到 0.8.1-rc 并在 QEMU 三模式 PASS）。
- **现有门控**：`check-arch`（L3，`integ042t`/`integ047t` 在 `ARCH_CFX_PROBES`，`Makefile:1706`）；`run_arch --cfx 32 --platforms qemu,chipyard`（逐槽）。

### cfx32 pmem — gem5

- **寄存器面**：有。cfx32 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`）；`dmaRegRead`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:556`）、`dmaRegWrite`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:624`）；pmem 64 KiB 区间（`components/gem5/patches/configs/dadao/fs.py.patch:104`）。
- **命令与副作用**：有。DMA 事件 `NodeDmaEvent`/`nodeDmaComplete`；完成（`DONE` 或 `ERROR`，含 START 判定错误）置 `cfx_pmem cg16 rc17` bit0（ack 前多次完成合并为一位），只有 `cg16 rc18` W1C 才清；`dma_ctrl` bit2 为保留（读 0/写忽略）——`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch`。
- **异常与子原因**：有。`PMEM_DMA` 源身份 = 源 cfxha 32（无 cause id）；异步进入写 `cfx_hart cg15` 的捕获缓冲（`m18-gem5-005` 起），可与 TIMER(15) 同界并入一次捕获；`cg16 rc18` 只清中断 pending，`dma_status` 仍由自身 W1C 清。
- **现有测试载体**：`arch-pmem-001/002`（`tests/arch/pmem/check_pmem_dma.py` 经 shim）；三方逐槽。
- **现有门控**：`run_arch --cfx 32 --platforms qemu,gem5,chipyard`。

### cfx32 pmem — RTL

- **寄存器面**：有（`m16-chipyard-022`）：`cg8 pmem_exist`、`cg12/13/14`、`cg15` 全量。
- **命令与副作用**：有。64 KiB SRAM + SRAM↔PA DMA（逐字节、四类 setup 错误、ROM 只读、BUSY 期写忽略）。
- **异常与子原因**：有。`PMEM_DMA` 源 = 源 cfxha 32；完成（DONE 或 ERROR，含 START 判定错误）置 `cfx_pmem cg16 rc17` bit0，只有 `cg16 rc18` W1C 才清；`dma_status` W1C 只是引擎状态清理；异步进入写 `cfx_hart cg15` 捕获组（`m18-chipyard-003`）。
- **现有测试载体**：`tests/arch/pmem/pmem.S`（RTL 寄存器面探针 `check_pmem.py`，不进索引；已随 0.8.1-rc 迁移）+ `pmem_dma.S`（`check_pmem_rtl.py`；`arch-pmem-001` hmon 48 槽、`arch-pmem-002` smon/umon 10 槽，`m16-testcases-014`）。
- **现有门控**：`run_arch --cfx 32 --platforms chipyard`（与 QEMU 两方逐槽）。

---

## cfx34 time（全局时间）

### cfx34 time — QEMU

- **寄存器面**：有。cfx34 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；`cg10 rc0` = 频率、`rc1` = 64 位时间值（`components/qemu/patches/target/dadao/helper.c.patch:2531`）。
- **命令与副作用**：有。时间值取自 `QEMU_CLOCK_VIRTUAL`，epoch = 复位时刻（`components/qemu/patches/target/dadao/helper.c.patch:2524`）；`cg10` 只读，写报 `CFXREG`（`components/qemu/patches/target/dadao/helper.c.patch:3079`）。
- **异常与子原因**：有（仅 CFXREG）。无 cfx34 自身 cause/子原因；非法写走通用 CFXREG（`components/qemu/patches/target/dadao/helper.c.patch:3079`）。
- **现有测试载体**：QEMU bootrom 探针。`tools/testcases/arch/min_rom_probe_integ050t.py:1`（cfx_time 1 GHz/64 位）。
- **现有门控**：`check-arch`（L3，`integ050t` 在 `ARCH_CFX_PROBES`，`Makefile:1706`）。

### cfx34 time — gem5

- **寄存器面**：有。cfx34 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`）；`timeRegRead`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:729`，rc0=freq、rc2=time value）。
- **命令与副作用**：有。`nodeTimeValue` 取 `curTick()` 并换算纳秒（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:177`）；cfx34 只读。
- **异常与子原因**：有（仅 CFXREG）。非法写走通用寄存器判定（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:1077` 起的 `nodeCfxWrite`）。
- **现有测试载体**：无（Vast cfx34 无 gem5 用例）。
- **现有门控**：无。

### cfx34 time — RTL

- **寄存器面**：缺。`WumingCfxHa` 无 time（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:89`）；现场 `grep -rl cfx_time components/chipyard/patches` = 0 命中。
- **命令与副作用**：缺。无时间寄存器。
- **异常与子原因**：缺。无 cfx34 行，访问报 CFXREG。
- **现有测试载体**：无。
- **现有门控**：无。

---

## cfx63 power（BootROM / 复位）

### cfx63 power — QEMU

- **寄存器面**：有。cfx63 在 Vast 掩码内（`components/qemu/patches/target/dadao/cpu.c.patch:55`）；通用行 + cg7 BootROM 块（`components/qemu/patches/target/dadao/helper.c.patch:1978`）；复位 `inner_cfx_code = 63`（`components/qemu/patches/target/dadao/cpu.c.patch:286`）。
- **命令与副作用**：有。复位向量/BootROM 装载（`components/qemu/patches/target/dadao/cpu.h.patch:227` 的 Vast 几何），`trap cfx_hmon` 移交属固件（`tests/ee-vast/power_vast.S:1`）。
- **异常与子原因**：有。cfx63 作为普通 cfx 参与通用 cause/两轴权限（`components/qemu/patches/target/dadao/cpu.h.patch:299`、`components/qemu/patches/target/dadao/helper.c.patch:63`）。
- **现有测试载体**：QEMU bootrom 探针。`tools/testcases/arch/min_rom_probe_integ046t.py:1`（step5 启动链 power→hmon）；镜像源 `tests/ee-vast/power_vast.S:1`。
- **现有门控**：`check-arch`（L3，`integ046t`/`integ049t` 在 `ARCH_CFX_PROBES`，`Makefile:1706`；`check-arch-smoke` 也用同一 BootROM，`Makefile:1717`）。

### cfx63 power — gem5

- **寄存器面**：有。cfx63 在 `kCfxhaMap`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:33`）；复位 `s.cfxCode = CfxhaPower`（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:197`）；cg7 BootROM 块（`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:457`）。
- **命令与副作用**：有。Vast BootROM 区间 4 MiB（`components/gem5/patches/configs/dadao/fs.py.patch:92`），复位/装载由 FS 配置驱动。
- **异常与子原因**：有。`components/gem5/patches/src/arch/dadao/node_cfx.hh.patch:55` cause 常量与 `components/gem5/patches/src/arch/dadao/node_cfx.cc.patch:319` 结构校验。
- **现有测试载体**：无（Vast cfx63 无 gem5 用例；Tiny `check_tiny_hmon` 覆盖 power→hmon，但不在 Vast 范围）。
- **现有门控**：无（Vast）。

### cfx63 power — RTL

- **寄存器面**：有。power 是 `WumingGewuParams` 第二项（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:142`），BootROM 描述 `exists|ROM`（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:143`）、`R|X`（`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingParams.scala.patch:145`）；通用行解析 `components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:467`。
- **命令与副作用**：有。复位从 BootROM 取指、`trap cfx_hmon` 移交由固件完成（`tests/ee-vast/power_vast.S:1`）；Tiny 的 bootrom hex 资源在同名补丁树（`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.tiny.hex.patch:1`）。
- **异常与子原因**：有。通用 cause 表/两轴权限（`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:100`、`components/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch:735`）。
- **现有测试载体**：RTL ELF+loadmem。`tools/chipyard/excp/prevcfx.S:1` 校验 power→hmon 移交的 `cg5 rc1`；`tools/chipyard/excp/causeid.S:1` 走同一固件链。
- **现有门控**：手工脚本（`tools/chipyard/excp/check_prevcfx.py`、`tools/chipyard/excp/check_causeid.py`；`Makefile` 无 chipyard 目标）。
