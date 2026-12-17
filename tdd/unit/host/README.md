# `tdd/unit/host/` — host-side board runners

Board runners drive the shared Genesys2 board (`fire`) over ssh/scp and the
TSI/semihosting host tool `dadao_tsi_host`; they serialize the board through
`board_common.Board` / `.dadao/board.lock`, program the bitstream under that
lock, and keep every attempt under `~/fpga/<runner>-<attempt>-<date>/`.

## FPGA Linux fixed command regression

`board_linux_run.py` loads the external-initramfs Linux kernel + minifs
initramfs into DDR over TSI, boots to the guest `/bin/sh`, and runs the fixed
suite `linux_cmd_suite.txt` (echo, ls `/bin`, cat `/proc/mounts`, grep,
cp/mv/mkdir/rm under `/tmp`, tmpfs/mount, df, ps, `busybox --list`, command
and shell exit status, terminal `exit N`). Expectations are fixed in the suite
file and judged independently of guest output.

```sh
# validate artifacts, bit md5 binding, suite and initramfs without a board
python3 tdd/unit/host/board_linux_run.py --core wuming --preflight

# fake-board / fake-host checks, no hardware
python3 tdd/unit/host/board_linux_run.py --selftest

# board run (new attempt under ~/fpga/; Board lock; current bit is not rebuilt)
python3 tdd/unit/host/board_linux_run.py --mode script --core wuming \
  --board-dir ~/fpga/fpga-linux-run-wuming-1-$(date +%F) --json-out <out.json>

# terminal mode bridged to the guest /bin/sh
python3 tdd/unit/host/board_linux_run.py --mode interactive --core wuming \
  --board-dir ~/fpga/fpga-linux-run-interactive-1-$(date +%F)
```

`--core wuqing` selects the same runner/interface for the Wuqing Vast Linux
bit: the runner profile pins the WuqingVastFPGAConfig bit md5
(`de5bffeafec4608bb76693b4bf80e262`) and shares the Wuming minifs kernel +
initramfs image; explicit `--bit/--image/--initramfs` and
`--expect-bit-md5/--expect-image-md5/--expect-initramfs-md5` override the
profile defaults. `--preflight` fails closed on an unbound bit, md5 mismatch or
a bad newc initramfs (validated by the real host loader on a mock transport).

## Explicit Linux + interactive shell entry (wuming / wuqing)

`fpga_linux_shell.py` is the explicit interactive entry. It runs on the
controller checkout machine (not on `fire`): it holds `.dadao/board.lock`,
stages `dadao_tsi_host`, the bitstream, `program.tcl`, `vmlinux` and
`initramfs.cpio` to `~/fpga/fpga-linux-shell-<core>-<attempt>-<date>/` with
scp, programs the bit with Vivado Lab (unless `--no-program`), loads the
kernel + initramfs into DDR over TSI and bridges the local terminal over
`ssh -tt fire` to `dadao_tsi_host --semihost-interactive` → guest `/bin/sh`.
`exit N` at the guest prompt is returned as the guest exit code. The current
busybox `config.min` supports line input/output (no line editing/job control).

```sh
# interactive shell on the board (run from the controller checkout)
make fpga-linux-shell CORE=wuming
python3 tdd/unit/host/fpga_linux_shell.py --core wuming

# Wuqing uses the same script/target and shares the minifs image; its profile
# pins the Wuqing Vast bit md5 (de5bffeafec4608bb76693b4bf80e262):
make fpga-linux-shell CORE=wuqing
python3 tdd/unit/host/fpga_linux_shell.py --core wuqing
make fpga-linux-shell CORE=wuqing FPGA_LINUX_SHELL_ARGS="--print-plan"
python3 tdd/unit/host/fpga_linux_shell.py --core wuqing --print-plan
# explicit override (still fails closed on a pin mismatch):
python3 tdd/unit/host/fpga_linux_shell.py --core wuqing \
  --bit <wuqing-bit> --expect-bit-md5 <md5> --print-plan

# print the full controller/scp/fire/lock plan without touching hardware
make fpga-linux-shell CORE=wuming FPGA_LINUX_SHELL_ARGS="--print-plan"
python3 tdd/unit/host/fpga_linux_shell.py --core wuming --print-plan
python3 tdd/unit/host/fpga_linux_shell.py --help
```

`--print-plan` prints, separately: the controller-side command (and the
equivalent `make` line), the scp staging list (host/bit/program.tcl/vmlinux/
initramfs/README), the fire-side Vivado Lab program command (with
`PROGRAM OK` check and settle probe), the fire-side `dadao_tsi_host` command,
the controller `ssh -tt` tty bridge, `.dadao/board.lock`, the bit/image/
initramfs paths and md5s, and remote/tty/baud/shell mode. Overrides:
`--bit/--image/--initramfs/--expect-*-md5/--host/--remote/--tty/--baud/
--board-dir/--no-program`.

The loader (`stage_common`/`program_and_settle`/`host_command`), Board lock and
semihosting protocol are shared with `board_vast_linux_boot.py`,
`board_vast_linux.py` and `board_common.py`; `fpga_linux_shell.py` and
`board_linux_run.py` add no second loader or lock.
