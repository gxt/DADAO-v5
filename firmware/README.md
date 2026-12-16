# firmware — Kaiwu BootROM 固件与构建器

本目录是 **BootROM 固件（被测产品代码）** 的唯一真源，与 `tdd/ee-*`
（执行环境 / 测试资产）分开。

## 布局

```text
firmware/
  tiny/     Kaiwu-Tiny 8 KiB BootROM：cfx_power_tiny.{S,lds}、cfx_hmon_tiny.{S,lds}
  vast/     Kaiwu-Vast 64 KiB BootROM：power/hmon/smon_vast.{S,lds}
  build/    build_tiny_bootrom.py、build_step5_bootrom.py
  lib/      bootrom_guard.py（chipyard 内嵌镜像 ↔ canonical 固件一致性守卫）
```

## 构建入口

```sh
make install-host    # 先装 llvm-mc / ld.lld / llvm-objcopy / llvm-nm
make build-bootrom   # 生成 Tiny / Vast / Vast-FPGA 镜像与 .hex，跑 --check-hex 与 --compare
```

`build_tiny_bootrom.py` 产出 8 KiB `bootrom_tiny.bin`；`build_step5_bootrom.py`
产出 64 KiB `bootrom_step5.bin`、`bootrom_step5_inst.bin`（`HMON_FAULT_POLICY=1`）
以及 chipyard RTL 用的 `bootrom_vast.bin`；历史中间产物 `bootrom_vast_fpga.bin` 仍由
构建器产出但不再被任何配置引用；另有 Linux k0 链镜像：`bootrom_vast_linux.bin`
（QEMU/gem5：`tdd/ee-vast/hmon_k0_vast.S` + `smon_k0_vast.S`）与
`bootrom_vast_linux_fpga.bin` + `bootrom.vast.linux.fpga.hex`（同一链 + hmon 窗口
`VERSION`/`MAILBOX` 放核轮询 + `hmon+0x2000` 旧板级载荷分派，供单一
`WumingVastFPGAConfig`）。`smon_k0` 的 `cfx_pmem` DMA 在每次 `START` 前 W1C 清
sticky `DONE`/`ERROR`，`START` 后等 `BUSY=0` 且 `DONE`/`ERROR` 置位
（`DADAO-12「cfx_pmem - physical memory management」`）。
两个构建器都按 `--defsym` 把段偏移/大小注入固件，运行期不解析镜像表。

## 与 spec 的关系

- 段布局、8 KiB / 64 KiB 几何、`power → hmon → 应用` 移交与
  `VERSION`/`MAILBOX` 放核握手见 `sdd/spec/Kaiwu-测试机运行环境.md` 的启动固件 /
  BootROM 布局章节；无表 flat 布局的决策见 `ADR-0043`。
- `.S`/`.lds` 是规范伪指令写成的固件源码；改动后必须重建并重出 chipyard
  `bootrom*.hex` 资源，不能只改入库 hex（`--check-hex` 会独立比对）。
- 内嵌镜像与 canonical 固件的一致性判据由 `lib/bootrom_guard.py` 提供；
  `tdd/arch/common/platform.py`、`hdl/tools/lib/chipyard_engine.py`、
  `tdd/ee-tiny/run_inst_tiny.py` 在跑批前调用 `verify()`。
