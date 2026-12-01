# m20-spec-005: BootROM store 归 CFXMEM（三方一致；ISS-m20-040 选 B）

**模块**：spec
**项目里程碑**：M20
**依赖**：无（`m20-infra-015` 的节点重建可并行）
**可并行分片**：否
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景（用户 2026-11-30/12-01 裁定 B）

`ISS-m20-040`：Vast 上「store 到 BootROM」三方不一致——chipyard RTL 走 `enterMemFault` 给 **CFXMEM**，QEMU（`helper.c` TLB fill 特判）与 gem5（`fs_tlb.cc`）给 **ILLI**；`ADR-0004 D5.6` 表里写 ILLI，但该 ADR 自注「无 spec 依据」，而 `spec/DADAO-12 §5` 明写「对核内地址空间非法访问 ⇒ 对应 cfx 的 CFXMEM」。

用户裁定 **B**：ADR/契约按 spec 改，三方统一 **CFXMEM**。

## 目标

1. **ADR-0004 D5.6**：boot ROM 对齐 store 一格 **ILLI → CFXMEM**，删「ROM store → ILLI」的自定义项；注明依据 `spec/DADAO-12 §5`（BootROM 属 `cfx_power` 核内空间）。
2. **`contract-see §6.1`**：ILLI 语义收窄为「编码/译码类」；ROM store 不再列 ILLI。
3. **QEMU**：删除 `helper.c` TLB fill 里 `rom_base` + `MMU_DATA_STORE ⇒ ILLI` 的特判，落通用路径 ⇒ **CFXMEM**，`cause_info` = 故障地址。
4. **gem5**：`fs_tlb.cc.patch` 的「store to BootROM ⇒ ILLI」改 **CFXMEM**（`node_cfx` mem fault 路径），`cause_info` 同口径。
5. **测试**：
   - `tests/arch/ptw/ptw_carrier_tlb.py::_c015`：改为 spec 依据的 ILLI 触发——IP 在内存窗口页、stub 首指令 **`trap cfx<reserved>, 0`**（与 `ptw_sig.S` 一致），`cause_info` = 该 trap 编码；**不得**改用「cfx_ptw SRAM 内非法指令」（不经过 PTW，测不到窗口内取指）；
   - `tools/testcases/arch/min_rom_probe_006t.py` T22：期望 `ILLI_EXIT` → **CFXMEM**，并核 `cause_info` = ROM 地址。
6. **重建**：`replay_source.sh qemu`、`replay_source.sh gem5` → 重建 → `install-host`（顺序与判据见 `Process-01 §7.1`）。

## 验收

1. 三方实测：ROM store 在 **QEMU / gem5 / chipyard RTL** 均为 `CFXMEM`，`cause_info` = ROM 地址（贴三份现场行）。
2. `ptw` 20 例 × hmon/smon/umon、`min_rom_probe_006t` 全绿；ILLI 用例仍由 `trap`-to-reserved 覆盖（`cause_info` = trap 编码）。
3. **注入**：把 QEMU 的 ROM-store ILLI 特判加回（或把 gem5 改回）⇒ 必须红；还原回绿。
4. `check-patch-tree`（qemu/gem5 段 0 problem）、`check-index-blobs`、`check-contract-spec-facts`、`check-spec-drift`、`make check`、`make check-modules` rc=0。
5. 版本号**不升**（用户未认可）；只记内容。
6. 不改 chipyard RTL（它已正确）；不改 spec 正文以外的语义。

## 约束

独立 worktree（分支 = `m20-spec-005`）；不提交 git；组件补丁走私有源树 + 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-220`–`229`；并发按 3/4 规则；清理只按自己的 PID/进程组。
