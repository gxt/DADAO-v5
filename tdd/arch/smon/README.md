# `tdd/arch/smon/` — cfx_smon（cfxha 2）S 态进入链与寄存器面用例

- `arch-smon-001`（`hmon`/`smon`，34 槽）：S 态入口 `SMON_BASE+0x2000` 与栈顶
  `+0x10000`；`cfx_smon` 的 `cg7 rc0`、`cg6` 块 0（64 KiB SRAM）/块 1/块 15、
  `cg0`–`cg2` `switch_run_mode`、`cg2` 源掩码读写/复位、`cg4` 入口帧 / `cg5` 出口意图、`cg15 rc2`、`cg7`
  scratch、S 态向量 `cg2 rc15`（低 2 位清零 + 安装）；S 态内建首张 L1 页表
  （`cfx_pmem` DMA → PA `0x10000`、PTBR、`ptw_enable=1`、VA 读写）。
- `arch-smon-002`（`hmon`/`smon`，11 槽）：`cg15 rc3`/`cg8 rc1`/`cg0 rc9`/
  `cg7 rc7`/`cg2 rc4` 保留 rc 与 `cg4 rc0`/`cg6 rc0` 写 ⇒ `CFXREG`；supv 读
  `cg3` ⇒ `CFXPERM`（`cg_reg_deleg` bit3 恒 1）；被拒访问不改 `cfx_id`。

判据只有一份：`smon_oracle.py`（从 `sdd/spec/DADAO-12` §3/§4.3/§4.5/§4.8、
`Kaiwu` §1.1、`contract-see.md` 现场派生）。QEMU/gem5 走 `smon.body.S` +
`common/env-smon`；RTL 走 `smon_rtl.S`（power → hmon → smon）；板上复用
`smon_rtl.S`（`TBOARD=1`），经 `board_cfx_run.py --case arch-smon-001`。

```sh
python3 tdd/arch/run_arch.py --cfx 2 --platforms qemu,chipyard
python3 tdd/unit/host/board_cfx_run.py --case arch-smon-001,arch-smon-002
```
