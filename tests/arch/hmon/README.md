# tests/arch/hmon — `cfx3`（cfx_hmon）arch 用例

`m22-testcases-003` 新增。只测 **Kaiwu-Vast**（arch scope 固定），运行模式只
`hmon`（hypv；排除原因见 `../modes.yaml`）。

| case | 槽数 | 内容 | 载体 |
|------|------|------|------|
| `arch-hmon-001` | 27 | 寄存器面（`cg7 rc0`、`cg6` 自持 64 KiB SRAM、`cg3 rc14/rc15/rc12`、`cg15 rc2`、暂存 rc63/62）、hypv 向量（落在 SRAM 窗口、写忽略低 2 位、可还原）、**保存-跳转**（受控 `CFXREG` 的 `cg4 rc0/3/4/5` + `cg7 rc3/rc5` 增量）、四类同步 mask（初值 + 写读 + 还原） | `hmon.body.S`（QEMU/gem5，env 机制）+ `check_hmon.py` |
| `arch-hmon-002` | 12 | 保留 rc / HW-RO 写 / `cg6` 写的 `CFXREG` 拒绝面 | `hmon_reject.body.S` + `check_hmon.py` |

**判据唯一来源**：`hmon_oracle.py`（`spec/DADAO-12` §3.4–§3.8/§4.4、
`spec/Kaiwu`、`contract-see`、`contracts/opcodes.yaml` 现场派生）；
`expected.yaml` 只是登记，由驱动 `--selfcheck` 双向核对。

**RTL 承载**：`hmon_rtl.S`（`hmon_rtl.lds`）+ `check_hmon_rtl.py`，与 QEMU
同一槽序，逐槽一致。RTL 以 cfx_power/hypv 交付测试体（`spec/Kaiwu` 启动链），
受控故障走共享 Tiny 保存-跳转处理器；`HCASE=1/2` 选 case，`HFOOT=1` 换成
板上 `EXIT_BLOCK` 收尾，供 `tests/unit/host/board_cfx_run.py` 复用同一槽体。

```bash
python3 tests/arch/run_arch.py --cfx 3 --platforms qemu,chipyard \
    --chipyard-sim "$SIM"
python3 tests/arch/hmon/check_hmon.py --only arch-hmon-001 --qemu "$QEMU"
python3 tests/arch/hmon/check_hmon_rtl.py --only arch-hmon-001 --sim "$SIM"
```
