# step5 BootROM firmware (m20；flat layout)

> moved the step5 `power`/`hmon`/`smon` firmware sources and
> link scripts to `firmware/vast/`; the K1-only `*_k0_vast` carriers and the
> board probes below stay here as execution-environment assets.

64 KiB BootROM (`BOOTROM_BASE` = `0xffff_ffff_0000` – `0xffff_ffff_ffff`)
implementing the chain **power → hmon → test body (hypv)**.  The reset vector
is the image start (offset 0).  The step5 **test** path does not enter `smon`
(user ruling 2026-11-02); the **K1 kernel boot chain**
(`power → hmon → smon → kernel`, `sim/tools/qemu/k0_boot_probe.py`) does
(`sdd/spec/Kaiwu`).

 removed the段表（index table）. The image is a plain
concatenation of **flat segments** (sdd/spec/Kaiwu §6.1):

```text
offset 0          power flat segment (reset vector at 0)
align8(power)     hmon flat segment
align8(hmon end)  smon flat segment
```

Every segment is exported with `objcopy` from its linked ELF; adjacent
segments are 8-byte aligned (zero padded).  The builder computes
`HMON_OFF/HMON_SIZE/SMON_OFF/SMON_SIZE` and injects them with `--defsym`; the
runtime copy code reads only these build-time constants, never an image header.
The builder also writes `<image>.layout.json` (offsets/sizes/entries) for
host-side probes; firmware never reads it.

## Files

- `firmware/vast/power_vast.S` — power stage (cfx63/hypv): copies the hmon
  flat segment to its link base, sets `cfx_hmon.hypv.excp_vector` /
  `switch_run_mode = 3`, then `trap cfx_hmon, <boot_magic>`.
  `POWER_RTL_BODY=1` additionally copies smon and points the hmon return slot
  at the chipyard test body.
- `firmware/vast/hmon_vast.S` — step5 hmon carrier at `0x0fff_0000_2000`
  (cfx3/hypv): builds four 512 MiB superpage PTEs, enables PTW and jumps
  `ENTRY` still as `cfx_hmon`.
- `hmon_k0_vast.S` — K1 boot hmon: copies the smon flat segment (build-time
  constants), opens smon's supv permissions (including `cfx_cache` for the
  kernel's semihosting D-cache clean), `trap cfx_smon`.  Test-only
  `SMON_NEG_CASE=1|2|3` and `HMON_STALE_DMA=1` variants patch boot info or
  leave a stale `dma_status` ERROR before the trap.
- `firmware/vast/smon_vast.S` — smon carrier at `0x0bff_0000_2000`
  (cfx2/supv); kept buildable, not entered by the step5 test path.
- `smon_k0_vast.S` — K1 smon: builds the first page table, enables PTW and
  enters the kernel.  Every `cfx_pmem` DMA clears sticky `DONE`/`ERROR` by
  W1C before `START` and waits for `BUSY=0` with a new `DONE`/`ERROR`
  (`DADAO-12「cfx_pmem - physical memory management」`).
- `semihost_vast.S` + `semihost_vast.lds` — k0-chain semihosting probe using
  only `trap cfx_hmon, 0x3FF00` (SYS_WRITE0/SYS_WRITEC/SYS_READC and
  SYS_EXIT or SYS_EXIT_EXTENDED per `PROBE_EXIT_EXTENDED`); same raw image on
  QEMU, gem5 and the FPGA.  `PROBE_SPIN=1` stops after the intro so the host
  idle-timeout classification can be exercised.
- `marker_kernel_k0_vast.S` — board marker kernel for the FPGA k0 chain
  (`probe_kernel_k0_vast.lds`, raw at VA `0x0200_0010_0000`): copies the
  first 32 bytes of boot info from the mapped VA to PA `0x20_0000` via
  `cfx_pmem` DMA and locks in a self-loop (no semihosting).
- `firmware/vast/power_vast.lds` / `hmon_vast.lds` / `smon_vast.lds` — link
  windows with size `ASSERT`s.  No fixed image offsets are asserted any more.
- `firmware/build/build_step5_bootrom.py` links the three segments, computes
  the 8-byte-aligned layout and patches the `boot_magic_trap` immediate
  (default `0x30001`).

## Board probes (hmon `+0x2000`, no `+loadmem`)

These are absolute-address payloads loaded by `tdd/unit/host/board_cfx_run.py`
at `hmon + 0x2000`; physical memory is only reachable through the PTW, so any
PA the probe needs is seeded with the `cfx_pmem` DMA before `ptw_enable = 1`.

- `ddr_vast.S` + `check_ddr_vast.py` (`arch-ddr-001`) — DDR3/MIG
  pattern checks and `cfx_pmem` DMA in both directions (clears sticky
  `DONE`/`ERROR` before each `START`; waits for `BUSY=0` and `DONE`/`ERROR`).
- `ptw_vast.S` + `check_ptw_vast.py` (`arch-ptw-vast-001`)
  — cfx4: page-table DMA seed, PTBR, TLB miss/fill/hit, VA→PA, A/D writeback,
  `PTWFAULT`, `ptw_enable = 0` ⇒ `CFXMEM`, PTBR alignment.  PTE reads/edits go
  through the identity-superpage VA alias (the PTW shares the cache port, so a
  DMA-written PTE line would be neither seen nor visible).

## Build

```sh
make build-bootrom   # install-root toolchain required
```

Outputs under `.dadao/tests/bootrom/step5/`:
`bootrom_step5.bin`, `bootrom_step5_inst.bin`, `bootrom_vast.bin`,
`bootrom_vast_fpga.bin`, `bootrom_vast_linux.bin`, `bootrom_vast_linux_fpga.bin`
(each exactly 65536 bytes) plus the `.hex` files and `<image>.layout.json`.  The builder is
also run with `--self-test` (hex round-trip, size-limit injection and an
injected non-8-byte-aligned segment offset rejection).
