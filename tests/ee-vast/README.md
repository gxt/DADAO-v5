# step5 BootROM firmware (INTEG-046t)

64 KiB BootROM (`BOOTROM_BASE` = `0xffff_ffff_0000` – `0xffff_ffff_ffff`)
implementing the ADR-0043 chain **power → hmon → test body (hypv)**.  The
reset vector is the image start (offset 0).  The step5 **test** path does not
enter `smon` (user ruling 2026-11-02); the **K1 kernel boot chain**
(`power → hmon → smon → kernel`, `tools/qemu/k0_boot_probe.py`) does
(`spec/Kaiwu §6.3`).  The interface truth for the image index table, ELF
checks and failure codes is the task file
`.tao/tasks/integ/INTEG-046t-Step5启动链落地.md` §接口规范 1/2/5.

## Files

- `power_vast.S` — power stage (cfx63/hypv) plus the two shared ROM routines:
  - `rom_validate_table` at ROM base + `0x2000`: validates the header
    (`magic 0x44424F54`, version 1, count 2, reserved 0) and every entry
    (`type ∈ {1,2}`, flags bits `[31:3] = 0`); looks up one entry by type.
    Returns `rd8` (0 / `0xB1` / `0xB2` / `0xB6`), `rd2` offset, `rd3` size,
    `rd4` flags.  The table itself is at ROM offset `0xe000`.
  - `elf_loader` at ROM base + `0x2400`: validates/loads an ELF image.
    Inputs `rd2` file offset, `rd3` size, `rb2` target SRAM base, `rd4` flags;
    returns `rd8` (0 / `0xB3` / `0xB4` / `0xB5`) and `rd5 = e_entry`.
- `hmon_vast.S` — hmon carrier in the hmon 64 KiB SRAM code window at
  `0x0fff_0000_2000` (cfx3/hypv), SP = `0x0fff_0001_0000`.
- `smon_vast.S` — smon carrier in the smon 64 KiB SRAM code window at
  `0x0bff_0000_2000` (cfx2/supv), SP = `0x0bff_0001_0000`.
- `power_vast.lds` / `hmon_vast.lds` / `smon_vast.lds` — link windows with size
  `ASSERT`s; `power_vast.lds` also pins the two shared routine offsets and the
  10 KiB power image area.
- `../build_step5_bootrom.py` (in `tools/testcases/arch/`) packs the table and
  the three images; it patches the `boot_magic_trap` immediate to the table's
  `boot_magic` (default `0x30001`).  The hmon window (`0x2800`-`0x4420`) limits
  the ELF *file length*, so the canonical `make build-bootrom` passes
  `--llvm-strip` and the builder packs a `--strip-all` copy: the symbol/string
  tables are never referenced at run time but would otherwise overflow the
  window (`ISS-m20-480`).

## Image layout (big-endian, 64 KiB)

The internal offsets are the implementation choice frozen on the RTL side by
`m20-chipyard-004` (user ruling pending):

```text
0x00000   power flat segment, linked at RESET_PC (reset vector at 0; 10 KiB area)
0x02800   hmon.elf (16-byte aligned)
0x04420   smon.elf (16-byte aligned)
0x0e000   image index table: 16-byte header + 2 × 32-byte entries
0x10000   end (exactly 64 KiB)
```

Flags used: `REQUIRED=1`, `LOAD=2`, `VERIFY=4` (default `0x7`).

## Loading semantics used by the firmware

- power validates the table, loads hmon into hmon SRAM (target from the hmon
  ELF), writes `cfx_hmon.hypv.excp_vector = e_entry` and `switch_run_mode = 3`,
  then `trap cfx_hmon, <boot_magic>`.
- hmon checks `CFXTRAP` + the magic, builds four 512 MiB superpage PTEs in
  hmon SRAM scratch (`HSJU=0xC` = `H=1/S=1/U=J=0`, `SPF=0xFF`, `PPN=i`), DMAs
  them to PA 0 through `cfx_pmem` (`DIR=0`), invalidates the TLB, sets
  `PTBR=0` then `PTW_ENABLE=1`, programs `cfx_umon.hypv.excp_vector = ENTRY`
  with `switch_run_mode = hypv`, then `trap cfx_umon`.
- `smon_vast.S` is kept buildable but is not entered by the step5 test path; the
  kernel/smon tests keep the `power → hmon → smon` route in a later task.

## Observation registers (`-d cpu`)

`rd5` VA round-trip, `rd6` DMA readback of the same word, `rd7` reverse
direction word, `rd8` PTBR, `rd9` PTW enable, `rd10/11/12` power/hmon/smon
stage markers, `rd13` park-poison OR (must be 0), `rd14` PTE read back from PA
`0x8000`, `rd15` DMA status of the page-table copy (`DONE = 2`),
`rd17/rd18/rd19` the `cg_reg_deleg` readback of `cfx_ptw`/`cfx_pmem`/`cfx_smon`
(all `0x8`), `rd20` the power BootROM table magic at `BOOTROM_BASE + 0xe000`
(`0x4442_4f54_0001_0002`), `rd21` `cfx_power` supv cfxmem
(`0xffff_ffff_ffff_fff3`), `rd22` `cfx_power` `cg_reg_deleg` (all ones).

## Build

```sh
make build-bootrom   # install-root toolchain required
```

Outputs under `.dadao/tests/bootrom/step5/`:
`power.{o,elf,bin}`, `hmon.{o,elf}`, `smon.{o,elf}`, `bootrom_step5.bin`
(exactly 65536 bytes).  The builder is invoked twice: once for the real
image, once for `--self-test` (layout/table/trap checks plus an injected
`--max-image-size=4096` rejection).
