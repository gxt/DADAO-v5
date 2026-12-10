# fpga/fesvr — DADAO fesvr patch tree (dual-endian + DADAO ELF)

Host-side `libfesvr` used to initialise simulation memory from a **big-endian
DADAO ELF**.  Upstream fesvr already has the big-endian loader behind
`RISCV_ENABLE_DUAL_ENDIAN`, and the simulator-side memory model already reports
its target endianness (`SimDRAM.cc`: `+loadmem_be` →
`get_target_endianness() == endianness_big`).  The conda `riscv-tools` package
is built without `--enable-dual-endian`, so its `load_elf()` throws on a
big-endian image (and its `assert` on `e_machine` also rejects `EM_DADAO`).

This directory keeps the required change as a **patch tree**, not as vendored
upstream source: patches, scripts and documentation only.  The RISC-V core is
not touched; only the host library is rebuilt.

## Layout

- `upstream.lock` — data link to the locked riscv-isa-sim submodule
  (`manifests/chipyard-submodules.lock.toml`); the commit is read from the
  manifest, not duplicated here.
- `patches/` + `series` — the patch series, applied in `series` order.
  - `0001-elfloader-enable-dual-endian.patch` — the
    `configure --enable-dual-endian` equivalent: the big-endian branch of
    `fesvr/elfloader.cc` is compiled unconditionally (upstream keeps it behind
    `#ifndef RISCV_ENABLE_DUAL_ENDIAN`).
  - `0002-elf-accept-dadao-machine.patch` — accept `EM_DADAO` (`0x0DA0`) in the
    input check.  Upstream accepts RISC-V images and `EM_NONE`; a DADAO image
    carries its own machine id, and without this the host `assert` aborts
    before the endianness check is even reached.
- `apply.sh` — copies `fesvr/` out of the locked source tree, applies the
  series, and writes a provenance file.  `riscv/` and `softfloat/` are needed
  only for two upstream headers (`../riscv/cfg.h`, `platform.h`) and are
  referenced through relative symlinks into the locked tree.
- `build.sh` — builds `libfesvr.a` from the patched tree (fesvr only, never the
  core).  The source list is parsed from upstream's `fesvr/fesvr.mk.in`, and
  `config.h` is generated from host probes (`__int128`, `struct statx`,
  `statx.stx_mnt_id`) instead of `configure`.
- `link.sh` — relinks a Verilator simulator with one extra `-L` **ahead of** the
  conda `-L`, so `-lfesvr` resolves to the local archive.  The conda install
  root and the shared chipyard tree are never modified; the new binary is
  written under the build directory.  `WumingTinyFPGAConfig` is an FPGA
  (Vivado) configuration with no Verilator simulator, so only Tiny and Vast are
  relinked.

## Source of the upstream tree (offline)

`apply.sh` searches, in order: `$DADAO_FESVR_SRC`, then
`<repo>/.work/source/chipyard/toolchains/riscv-tools/riscv-isa-sim`, then the
same path in the main worktree.  That submodule is part of the chipyard
checkout (`dadao_extra = true` in the lock) and is materialised by the existing
fetch/sync flow, including offline nodes.  When the tree has a `.git`, its HEAD
must equal the manifest commit or `apply.sh` fails; no network access is added.

## Usage

```
fpga/fesvr/apply.sh     # -> <build-dir>/src (patched fesvr tree + PROVENANCE)
fpga/fesvr/build.sh     # -> <build-dir>/lib/libfesvr.a
fpga/fesvr/link.sh      # -> <build-dir>/link/<Config>/simulator-...
```

Default `<build-dir>` is `<repo>/.work/build/fesvr`; override with
`DADAO_FESVR_BUILD_DIR`.  Other knobs: `DADAO_FESVR_SRC`, `DADAO_FESVR_PREFIX`
(default `/usr/local`, only feeds `htif_t`'s payload path lookup),
`DADAO_FESVR_CFLAGS`, `CXX` (default: the conda toolchain the simulators are
linked with, else `g++`), and `CHIPYARD_SRC` for `link.sh`.  `link.sh`
options: `--config NAME` (repeatable; default `WumingVastConfig
WumingTinyConfig`) and `--objdir DIR` (single config).  All three scripts
require a linked worktree (they refuse to run in the main worktree) and run
from the repository root.

## How the link switch works (and is proven)

The generated link line is not enough on its own: conda's `libriscv.so` is
built from the same riscv-isa-sim objects and **also exports** `load_elf`,
`htif_t`, `memif_t`, so with the stock order (`-lriscv` before `-lfesvr`, and
the conda `-L` first) the linker resolves those symbols from the shared library
and never opens a static `libfesvr.a` at all.  `link.sh` therefore reconstructs
the exact link line from the generated `VTestDriver.mk` (`make -n -B`, with the
stale absolute paths of the original build rewritten to this checkout) and
changes three things:

- `-L<build-dir>/lib` is inserted **before** the conda `-L` (whose archive);
- `-lfesvr` is moved **before** `-lriscv` (the archive is scanned while the
  fesvr symbols are still undefined);
- `-Wl,-u,<mangled load_elf>` forces the definition into the binary even for a
  simulator that does not call `load_elf` yet (today's Vast harness), so a
  later SimDRAM-backed memory binds to the patched implementation.

`libriscv.so` still supplies the `riscv/` part (`-lriscv` and its rpath are
untouched).  The command line is saved next to the binary (`link-cmd.sh`); with
`DADAO_FESVR_LINK_TRACE=1` the real link runs with `ld -t`, and its log shows
`<build-dir>/lib/libfesvr.a` being opened and never the conda `libfesvr.a`.
After every link the script asserts `nm -C <binary>` defines `load_elf`.
`nm` on the relinked Tiny binary also shows `htif_t`/`memif_t` defined (they
were `U` in the baseline); `LD_DEBUG=bindings` shows the baseline binding those
symbols to `libriscv.so` while in the relinked binary `libriscv.so` resolves
its own references against the executable's definitions.

`build.sh` prints whether the dual-endian branch is present (the thrown
`Configure with --enable-dual-endian` string disappears from the patched
object), and `nm` checks that `load_elf` and `memif_t::write` are in the
archive.

## Scope

- Host library only: no RISC-V core code, no chipyard component patch, no
  change to `components/`, `tools/`, `spec/` or the contracts.
- The conda `riscv-tools` install root is read-only to these scripts.
- `config.h` is generated per build host; a host without `struct statx` gets
  `SYS_statx` → `ENOSYS` from fesvr (explicit failure), matching upstream's
  fallback.
- As of `m16-chipyard-007` the Vast simulation memory is a TileLink window and
  `+loadmem` is streamed by `WumingLoadMem`, so the current Vast simulator does
  not call fesvr.  The fesvr path is validated against the unmodified
  `SimDRAM.cc` `memory_init` (the same function a SimDRAM-backed simulation
  memory runs with `+loadmem_be`), and the link switch is exercised on the
  current Vast/Tiny simulators; `-Wl,-u` keeps `load_elf` defined in both, so a
  SimDRAM-backed memory added later reuses the static implementation
  unchanged.

## License

fesvr is part of riscv-isa-sim, Copyright (c) 2010-2017 The Regents of the
University of California, BSD 3-clause.  The full notice is in `NOTICE`.  No
upstream source is stored in this directory; the patch files contain only the
changed lines.
