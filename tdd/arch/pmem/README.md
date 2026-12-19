# `tdd/arch/pmem/` — cfx_pmem（cfxha 32）DMA 完成中断 + 同界多源

`sdd/spec/DADAO-12` 把物理存储器管理放在 `cfx_pmem`（cfxha 32）上：8 KiB
SRAM（`sdd/spec/Kaiwu`）、`cg12/13/14` 的 PM 区域描述、`cg15` 的 SRAM ↔ PA DMA，以及完成事件
`PMEM_DMA` 作为异步源投递 `cfx_hart`（源身份 = 源 cfxha 32，D2）。
DMA 与 D-cache **不保证硬件一致**（A 口径）：软件在 `START` 前对 PA
源区间 `clean`、在 `DONE && BUSY=0` 后对 PA 目标区间 `invalidate`。

本目录两套载体，判据各一份：

| 文件 | 作用 |
| --- | --- |
| `pmem_dma.S` + `pmem_dma.lds` / `pmem_dma_qemu.lds` | **三方承载同一份 case**：DMA 8 B/3 B 搬运、DONE/ERROR+ERR_CODE、一致性 clean/invalidate（A）、屏蔽→pending、捕获（`src_frame=1<<32`、细节回 `cg15 rc4`）、正常异步 `escape cfx_hart`（`cg5 rc0`–`rc3` 出口意图、`rc2` 整字）、同界 TIMER(15)+DMA(32) 一次进入（位图并集、计数 +1）、W1C 后 pending 落、覆盖语义；H/S/U 三模式（`--defsym TMODE=3/2/0`） |
| `pmem_xcut.S` | S2 跨切面 case 源（`pmem_dma.lds` / `pmem_dma_qemu.lds` 同一布局）：hypv 内 `TIMER`+`PMEM_DMA` 置 pending → 切 user 后仍置位 → 两源 `cg16 rc16` 与 umon `cg15 rc2` 双掩码 → 两源放行后**同界一次捕获**（`src_frame`/`pending` = 位并集、`excp_async_num` 只 +1）→ ack 两源 → 硬件出口意图返回 user |
| `pmem_xcut_oracle.py` | `pmem_xcut.S` 的独立判据：复用 `pmem_oracle.facts`，补（一）–（五）（七）的同界多源/双掩码/pending 跨模式/返回点条目与 26 槽槽序 |
| `pmem_oracle.py` | 独立判据：期望值现场取自 `sdd/spec/DADAO-12`、`sdd/spec/Kaiwu`、`contract-see`、`sdd/data/opcodes.yaml`；`cause_ip` 用 ELF 符号精确断言；`--self-test` 对每条记录做可达 FAIL 证明。真源解析/编码复用 `check_pmem.py` |
| `check_pmem_dma.py` | QEMU/gem5 驱动（`run_arch.py` 的 driver 承载）：flat bin `ENTRY=0x0010_0000`，`-icount shift=0`；过 oracle 后写归一化签名（每槽 1） |
| `check_pmem_rtl.py` | RTL 驱动（chipyard 后端按 `check_<cfx_dir>_rtl.py` 发现）：`+loadmem` 同一 ELF 到 H 态 hmon 入口 `0x0fff_0000_2000`；过同一 oracle 后写归一化签名 |
| `expected.yaml` | 归一化签名登记（**不是判据**）：001 = 48 槽、002 = 10 槽、003 = 26 槽，全 1 |
| `pmem.S` + `pmem.lds` + `check_pmem.py` | **寄存器面探针**（`arch-pmem-004`，hmon/69 槽；只在 chipyard RTL 上跑——qemu/gem5 的交付态已开 PTW，本探针按 PA 直接访问）：`pmem_exist`（RO）、`pmem_start/size/attr[0..63]`（RW）、8 KiB SRAM 末字与偏移 `0x2000` 的 `CFXMEM`、`cg15` 寄存器面全量、DMA 双向/部分拍/跨拍、四类 setup 错误、BUSY 期写忽略、DONE/ERROR W1C、`cg16` mask/pending/ack；同一份 `.S` 以 `--defsym TBOARD=1` 作板级载荷（`arch-pmem-vast-001`） |

## 用例

- **`arch-pmem-001`**（hmon/hypv，48 槽）：DMA 往返/部分拍、状态与错误码、
  一致性（A）、ILLI 非法 `escape`、捕获/正常异步返回、同界多源、ack、覆盖。
- **`arch-pmem-002`**（smon/supv、umon/user，10 槽）：DMA 在 hypv 启动、完成
  事件落在目标模式；各写**自己** monitor 的 `cg15 rc2` 掩码行 → 只置 pending →
  放行 → 同一界投递（`src_frame = 1<<32`、pending 投递后清、`excp_async_num=1`）。
- **`arch-pmem-004`**（hmon/hypv，69 槽）：`pmem.S` 寄存器面 + 8 KiB SRAM/`CFXMEM`
  + DMA + 四类 setup 错误 + BUSY 写忽略 + `cg16` pending/ack。RTL 侧逐槽证据；
  板级用例 `arch-pmem-vast-001` 与其同源（`TBOARD=1` 只换收尾）。
- **`arch-pmem-003`**（umon/user，26 槽，S2 跨切面）：`pmem_xcut.S`。只补
  001/002 单源矩阵之外的同界多源跨源（TIMER 15 + DMA 32 位并集、计数只 +1）、
  两源 `cg16 rc16` 与 umon `cg15 rc2` 双掩码、pending 跨模式不迁移/进入不清/
  ack 才清，以及纯硬件出口意图返回 user。

## 测试机约定（非 spec 常量）

- **PA 测试窗**：`0x20_0000` 起（PTW 首张页表的 PTE0 覆盖 PA `[0, 512 MiB)`，
  VA = PA）；DMA 与 CPU 访问同一窗。`pmem_dma.lds` 把首张页表（4 个 512 MiB
  超页）装到 PA 0，探针在 `_start` 写 PTBR/`ptw_enable`（QEMU/gem5 的 step5
  BootROM 已做，幂等）；U 模式把 PTE0 的 HSJU 改成 `0xF` 并失效 TLB。
- **DMA 的 PA 可访问面**：RAM 可读可写、BootROM 只可读（`sdd/spec/Kaiwu`）；
  其余 PA 属 `PA_FAULT`。

## 运行

```sh
python3 tdd/arch/run_arch.py --cfx 32 --platforms qemu,gem5,chipyard --mode hmon
python3 tdd/arch/run_arch.py --cfx 32 --platforms qemu,gem5,chipyard --mode smon
python3 tdd/arch/run_arch.py --cfx 32 --platforms qemu,gem5,chipyard --mode umon
# 寄存器面探针（RTL-only，不进 run_arch 索引）：
python3 tdd/arch/pmem/check_pmem_rtl.py --only arch-pmem-004 \
    --sim .work/source/chipyard/sims/verilator/simulator-chipyard.harness-WumingVastConfig
```

`arch-pmem-001/002` 三方逐槽（QEMU+gem5+RTL）：gem5 的异步面已补齐、迁到
R3 出口帧、再迁到 **0.8.1-rc 源接口**（`cfx_hart cg15` 捕获 / monitor `cg15 rc2` 掩码 /
`cfx_pmem cg16 rc16/17/18`，`cg16 rc18` 只清 pending）；与 QEMU 同槽位、同 ELF 签名一致。`arch-pmem-001` 的 hmon 首帧
把 `cg15 rc14` 抬到 3（hypv），handler ack 后恢复 2。RTL 迁到同一模型（`cfx_hart cg15` 捕获 / monitor
`cg15 rc2` 掩码 / `cfx_pmem cg16 rc16/17/18`，进入不清 pending、`rc18` 才 ack）。
RTL 寄存器面探针 `pmem.S` 单独直跑（见该目录 README 历史）；
0.8.1-rc 起其运行时槽位与本目录其它载体同口径（无 `IRQ_EN`、无 `cg9`）。
