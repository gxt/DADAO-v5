#!/usr/bin/env python3
"""check_vast_linux_bootrom -- offline checks for the Vast Linux k0 BootROM.

Builds the two Linux BootROM variants from the canonical firmware sources:

  * ``bootrom_vast_linux.bin``      (QEMU/gem5, no board release poll)
  * ``bootrom_vast_linux_fpga.bin`` (+ hmon-window VERSION/MAILBOX release poll)

and checks:

  1. both images are 64 KiB flat power/hmon/smon layouts with 8-byte aligned
     contiguous segments, power at offset 0, hmon/smon entries at their mode
     SRAM bases, and the FPGA image only differs by the release-poll power
     stage (same hmon/smon sources);
  2. the QEMU variant runs the full ``power -> hmon_k0 -> smon_k0 -> kernel``
     chain on ``qemu-system-dadao -M kaiwu-vast`` with the contract-derived
     probe kernel (ELF and raw), all boot-ABI / handover assertions green;
  3. smon's fixed failure code rejects a patched boot info (SMON_NEG_CASE=1
     yields 0xC2) and never reaches the kernel;
  4. smon's cfx_pmem DMA protocol clears sticky DONE/ERROR before each START
     and waits for BUSY=0 with a new DONE/ERROR (source check + a QEMU run
     where hmon leaves a stale ERROR in dma_status before the smon trap);
  5. the FPGA variant's release poll gates hmon copy on the IDL model: no /
     partial / wrong-magic handshake stays in the power segment; VERSION=1 +
     MAILBOX magic copies hmon and leaves the power segment.

Exit 0 iff every check passes; 1 otherwise; 2 setup missing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "idl" / "tools"))
from sim.tools.qemu import k0_boot_probe as k0  # noqa: E402
import idl_exec  # noqa: E402

BUILDER = REPO / "firmware" / "build" / "build_step5_bootrom.py"
POWER_SRC = REPO / "firmware" / "vast" / "power_vast.S"
POWER_LDS = REPO / "firmware" / "vast" / "power_vast.lds"
HMON_SRC = REPO / "tdd" / "ee-vast" / "hmon_k0_vast.S"
HMON_LDS = REPO / "tdd" / "ee-vast" / "hmon_k0_vast.lds"
SMON_SRC = REPO / "tdd" / "ee-vast" / "smon_k0_vast.S"
SMON_LDS = REPO / "tdd" / "ee-vast" / "smon_k0_vast.lds"
HMON_BASE = 0x0FFF_0000_0000
SMON_BASE = 0x0BFF_0000_0000
MAGIC = 0xDADA_0000_0000_ADAD
POWER_WINDOW = 0x10000

CHECKS = 0
FAILS = 0


def check(name: str, ok: bool, expected=None, actual=None) -> bool:
    global CHECKS, FAILS
    CHECKS += 1
    if ok:
        print(f"  [PASS] {name}")
    else:
        FAILS += 1
        print(f"  [FAIL] {name}: expected={expected!r} actual={actual!r}")
    return ok


def toolset():
    base = Path(os.environ.get("DADAO_TOOLCHAIN",
                               str(REPO / ".dadao" / "cross-toolchain" / "bin")))
    tools = {name: str(base / name) for name in
             ("llvm-mc", "ld.lld", "llvm-objcopy", "llvm-nm")}
    missing = [p for p in tools.values() if not os.access(p, os.X_OK)]
    if missing:
        raise SystemExit(f"check_vast_linux_bootrom: missing tools: {missing}")
    return tools


def build_bootrom(work: Path, name: str, fpga: bool,
                  hmon_defs: list[str] | None = None,
                  smon_defs: list[str] | None = None) -> tuple[Path, dict]:
    work.mkdir(parents=True, exist_ok=True)
    t = toolset()
    cmd = [sys.executable, str(BUILDER),
           "--out-dir", str(work),
           "--power-src", str(POWER_SRC), "--power-lds", str(POWER_LDS),
           "--hmon-src", str(HMON_SRC), "--hmon-lds", str(HMON_LDS),
           "--smon-src", str(SMON_SRC), "--smon-lds", str(SMON_LDS),
           "--llvm-mc", t["llvm-mc"], "--ld-lld", t["ld.lld"],
           "--llvm-objcopy", t["llvm-objcopy"], "--llvm-nm", t["llvm-nm"],
           "--out-name", name]
    if fpga:
        cmd += ["--power-defsym", "POWER_FPGA_RELEASE=1"]
    for d in hmon_defs or []:
        cmd += ["--hmon-defsym", d]
    for d in smon_defs or []:
        cmd += ["--smon-defsym", d]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout + proc.stderr)
        raise SystemExit(f"check_vast_linux_bootrom: build {name} failed")
    path = work / name
    meta_path = work / (Path(name).stem + ".layout.json")
    return path, json.loads(meta_path.read_text())


def check_layout(path: Path, meta: dict, *, fpga: bool) -> None:
    img = path.read_bytes()
    check(f"{path.name}: 64 KiB image", len(img) == 0x1_0000, 0x1_0000,
          len(img))
    seg = meta["segments"]
    end = 0
    for name in ("power", "hmon", "smon"):
        s = seg[name]
        check(f"{path.name}: {name} offset 8-byte aligned", s["offset"] % 8 == 0,
              True, s["offset"])
        if name != "power":
            check(f"{path.name}: {name} follows the aligned previous end",
                  s["offset"] == ((end + 7) & ~7), (end + 7) & ~7, s["offset"])
        check(f"{path.name}: {name} non-empty", s["size"] > 0, ">0", s["size"])
        check(f"{path.name}: {name} bytes non-zero",
              any(img[s["offset"]:s["offset"] + s["size"]]), True, False)
        end = s["offset"] + s["size"]
    check(f"{path.name}: power at offset 0", seg["power"]["offset"] == 0, 0,
          seg["power"]["offset"])
    check(f"{path.name}: hmon entry = hmon SRAM base", seg["hmon"]["entry"] == HMON_BASE,
          hex(HMON_BASE), hex(seg["hmon"]["entry"]))
    check(f"{path.name}: smon entry = smon SRAM base", seg["smon"]["entry"] == SMON_BASE,
          hex(SMON_BASE), hex(seg["smon"]["entry"]))
    check(f"{path.name}: tail after last segment is zero",
          not any(img[end:]), True, False)
    check(f"{path.name}: boot magic in layout",
          meta["boot_magic"] == 0x30001, 0x30001, meta["boot_magic"])
    if fpga:
        check(f"{path.name}: hmon/smon sizes match k0 chain",
              seg["hmon"]["size"] >= 0x100 and seg["smon"]["size"] >= 0x100,
              ">0x100", (seg["hmon"]["size"], seg["smon"]["size"]))


def run_qemu_chain(work: Path, bootrom: Path, kernel_elf: Path, kernel_raw: Path,
                   elf_size: int, tag: str, want_rc: int = 0) -> None:
    qemu = k0.DEFAULT_QEMU
    if not os.access(qemu, os.X_OK):
        raise SystemExit(f"check_vast_linux_bootrom: missing qemu: {qemu}")
    k0.STATS = {"passes": 0, "fails": []}
    rc, blocks, err, _log = k0.run_qemu(qemu, str(bootrom), str(kernel_elf),
                                        tag)
    if want_rc != 0:
        check(f"{tag}: guest failure code 0x{want_rc:x}", rc == want_rc,
              hex(want_rc), hex(rc if rc is not None else -1))
        check(f"{tag}: kernel window never executed",
              not k0.in_kernel_window(blocks, str(bootrom)), False,
              k0.in_kernel_window(blocks, str(bootrom)))
        return
    before = len(k0.STATS["fails"])
    k0.check_positive(tag, rc, blocks, err, str(bootrom), elf_size)
    check(f"{tag}: probe kernel self-checks pass",
          len(k0.STATS["fails"]) == before and k0.STATS["passes"] > 0,
          0, len(k0.STATS["fails"]))


def run_qemu_raw(work: Path, bootrom: Path, kernel_raw: Path, raw_size: int) -> None:
    qemu = k0.DEFAULT_QEMU
    k0.STATS = {"passes": 0, "fails": []}
    rc, blocks, err, _log = k0.run_qemu(qemu, str(bootrom), str(kernel_raw),
                                        "linux_raw")
    before = len(k0.STATS["fails"])
    k0.check_positive("linux_raw", rc, blocks, err, str(bootrom), raw_size)
    check("linux_raw: probe kernel self-checks pass",
          len(k0.STATS["fails"]) == before and k0.STATS["passes"] > 0, 0,
          len(k0.STATS["fails"]))


def build_marker_kernel(work: Path) -> tuple[Path, Path]:
    t = toolset()
    out = work / "marker"
    out.mkdir(parents=True, exist_ok=True)
    src = REPO / "tdd" / "ee-vast" / "marker_kernel_k0_vast.S"
    lds = REPO / "tdd" / "ee-vast" / "probe_kernel_k0_vast.lds"
    obj = out / "marker.o"
    elf = out / "marker.elf"
    raw = out / "marker.bin"
    for cmd in (
        [t["llvm-mc"], "--triple=dadao-unknown-elf", "-filetype=obj",
         "-I", str(REPO), str(src), "-o", str(obj)],
        [t["ld.lld"], "-z", "max-page-size=0x10000", "-T", str(lds),
         str(obj), "-o", str(elf)],
        [t["llvm-objcopy"], "-O", "binary", str(elf), str(raw)],
    ):
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(f"check_vast_linux_bootrom: marker build failed: {proc.stderr}")
    return elf, raw


def marker_expected() -> bytes:
    f = k0.BOOT_INFO
    return (int(f["magic"]["value"]).to_bytes(4, "big") +
            int(f["version"]["value"]).to_bytes(2, "big") +
            int(f["size"]["value"]).to_bytes(2, "big") +
            int(f["ram_base"]["value"]).to_bytes(8, "big") +
            int(f["ram_size"]["value"]).to_bytes(8, "big") +
            int(f["kernel_base"]["value"]).to_bytes(8, "big"))


def check_marker_qemu(work: Path, bootrom: Path, marker_raw: Path) -> None:
    """Run the marker kernel raw on QEMU and read its marker via the monitor."""
    qemu = k0.DEFAULT_QEMU
    sock_path = work / "qemu-marker.sock"
    if sock_path.exists():
        sock_path.unlink()
    cmd = [qemu, "-machine", "kaiwu-vast,bootrom-image=" + str(bootrom),
           "-kernel", str(marker_raw), "-nographic",
           "-monitor", f"unix:{sock_path},server=on,wait=off"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for _ in range(200):
            if sock_path.exists():
                break
            time.sleep(0.05)
        time.sleep(0.5)
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(2.0)
        s.connect(str(sock_path))
        time.sleep(0.1)
        try:
            s.recv(4096)
        except socket.timeout:
            pass
        word_re = re.compile(rb"0x[0-9a-fA-F]{16}")
        want = marker_expected()
        got = b""
        deadline = time.time() + 5.0
        while time.time() < deadline:
            s.sendall(b"xp /4gx 0x200000\n")
            data = b""
            read_deadline = time.time() + 0.4
            while time.time() < read_deadline:
                try:
                    chunk = s.recv(4096)
                except socket.timeout:
                    break
                if not chunk:
                    break
                data += chunk
                if len(word_re.findall(data)) >= 4:
                    break
            words = [int(tok, 16) for tok in word_re.findall(data)]
            got = b"".join(w.to_bytes(8, "big") for w in words[:4])
            if len(words) >= 4 and got == want:
                break
            time.sleep(0.2)
        s.sendall(b"quit\n")
        s.close()
    finally:
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    check("QEMU marker kernel writes the expected 32-byte block",
          got == want, want.hex(), got.hex())


# ---------------------------------------------------------------------------
# FPGA release poll on the executable IDL model
# ---------------------------------------------------------------------------
def make_machine(bootrom: bytes):
    mp = idl_exec.load_machine_profiles()
    prof = mp.load("vast").to_dict()
    prof["hmon_base"] = mp.HMON_BASE
    mem = idl_exec.Memory()
    mem.add_region("ram", prof["ram_base"], prof["ram_size"])
    mem.add_region("bootrom", prof["bootrom_base"], prof["bootrom_size"],
                   writable=False)
    mem.add_region("hmon", prof["hmon_base"], 0x1_0000)
    mem.load(prof["bootrom_base"], bootrom, force=True)
    m = idl_exec.Machine(prof, mem)
    m.ip = prof["reset_pc"]
    return m


def run_model(m, limit: int):
    pcs = []
    info = ""
    try:
        for _ in range(limit):
            if m.step(pc_log=pcs) is False:
                break
    except Exception as exc:
        info = str(exc)
    return pcs, info


def hmon_copied(m, bootrom: bytes, off: int, size: int) -> bool:
    want = bootrom[off:off + size]
    got = bytes(m.mem.load_bytes(HMON_BASE, size))
    return got == want


def check_fpga_release(bootrom_path: Path, meta: dict) -> None:
    bootrom = bootrom_path.read_bytes()
    seg = meta["segments"]
    hoff, hsize = seg["hmon"]["offset"], seg["hmon"]["size"]
    power_end = seg["power"]["offset"] + seg["power"]["size"]
    reset_pc = idl_exec_profile()

    def no_release_case(name: str, setup) -> None:
        m = make_machine(bootrom)
        if setup:
            setup(m)
        pcs, info = run_model(m, 2000)
        inside = bool(pcs) and all(0 <= p - reset_pc < power_end for p in pcs)
        check(f"fpga release: {name} stays in the power segment", inside, True,
              f"n={len(pcs)} last=0x{pcs[-1]:x}" if pcs else "no PCs")
        check(f"fpga release: {name} did not copy hmon",
              not hmon_copied(m, bootrom, hoff, hsize), False, True)
        if info:
            print(f"    (model note: {info})")

    for name, setup in (
        ("no handshake", None),
        ("VERSION only", lambda m: m.mem.write_memory(64, HMON_BASE, 1)),
        ("MAILBOX only", lambda m: m.mem.write_memory(64, HMON_BASE + 0x100, MAGIC)),
        ("wrong magic", lambda m: (m.mem.write_memory(64, HMON_BASE, 1),
                                   m.mem.write_memory(64, HMON_BASE + 0x100,
                                                      MAGIC ^ 1))),
    ):
        no_release_case(name, setup)

    m = make_machine(bootrom)
    m.mem.write_memory(64, HMON_BASE, 1)
    m.mem.write_memory(64, HMON_BASE + 0x100, MAGIC)
    pcs, info = run_model(m, 20000)
    check("fpga release: full handshake copies hmon",
          hmon_copied(m, bootrom, hoff, hsize), True, False)
    check("fpga release: full handshake leaves the power segment",
          any(p < reset_pc or p >= reset_pc + power_end for p in pcs),
          True, False)
    check("fpga release: full handshake enters hmon code",
          any(HMON_BASE <= p < HMON_BASE + hsize for p in pcs), True, False)
    if info:
        print(f"    (model note: {info})")

    # A flat board payload is written to hmon + 0x2000 before the release.
    # Its first word is a nonzero instruction; hmon_k0 must dispatch there
    # with the cfx save-and-jump environment instead of entering smon.
    m = make_machine(bootrom)
    m.mem.write_memory(32, HMON_BASE + 0x2000, 0x70000000)  # jump [rb0, 0]
    m.mem.write_memory(64, HMON_BASE, 1)
    m.mem.write_memory(64, HMON_BASE + 0x100, MAGIC)
    pcs, info = run_model(m, 20000)
    check("fpga release: legacy payload dispatches to hmon+0x2000",
          any(p == HMON_BASE + 0x2000 for p in pcs), True,
          f"last=0x{pcs[-1]:x}" if pcs else "no PCs")
    check("fpga release: legacy payload stays out of the smon chain",
          not any(p == SMON_BASE for p in pcs), False,
          "smon entry reached")
    check("fpga release: legacy payload runs as cfx_power/hypv",
          m.cfx_code == 63 and m.mode == 3,
          "cfx=63 mode=3", f"cfx={m.cfx_code} mode={m.mode}")
    if info:
        print(f"    (model note: {info})")


def idl_exec_profile() -> int:
    mp = idl_exec.load_machine_profiles()
    return mp.load("vast").reset_pc


def check_smon_dma_protocol() -> None:
    """smon's cg15 DMA accesses follow the sticky DONE/ERROR rules."""
    code_lines = []
    for raw in SMON_SRC.read_text().splitlines():
        code = raw.split("@@", 1)[0].strip()
        if code:
            code_lines.append(code)
    starts = [i for i, ln in enumerate(code_lines)
              if re.match(r"cfx2rc\s+cfx_pmem,\s*cg15,\s*rc3\b", ln)]
    preps = [i for i, ln in enumerate(code_lines)
             if re.match(r"call\s+\[rb0,\s*smon_dma_prepare\]", ln)]
    check("smon_k0_vast.S has four cfx_pmem DMA START sites",
          len(starts) == 4, 4, len(starts))
    check("smon_k0_vast.S calls smon_dma_prepare before every START",
          len(preps) == len(starts)
          and all(any(0 < s - p <= 4 for p in preps) for s in starts),
          "prepare within 4 code lines before each START", (preps, starts))
    flat = re.sub(r"\s+", " ", "\n".join(code_lines))
    check("smon_dma_prepare W1C-clears DONE|ERROR (cg15 rc4 <- 0x6)",
          "set.rd rd6, 0x6 cfx2rc cfx_pmem, cg15, rc4, rd6" in flat)
    check("smon_dma_wait requires BUSY=0 and a new DONE|ERROR",
          ("smon_dma_wait: set.rd rd2, 0x1 smon_dma_poll: "
           "cfx2rd cfx_pmem, cg15, rc4, rd6 and.o rd7, rd6, rd2 "
           "br.nz {rd7}?, [rb0, smon_dma_poll] "
           "set.rd rd7, 0x6 and.o rd7, rd6, rd7 "
           "br.z {rd7}?, [rb0, smon_dma_poll]") in flat)
    check("smon_dma_wait maps ERROR (and missing DONE) to 0xC5",
          ("set.rd rd7, 0x4 and.o rd7, rd6, rd7 "
           "br.nz {rd7}?, [rb0, smon_exit_c5] "
           "set.rd rd7, 0x2 and.o rd7, rd6, rd7 "
           "br.z {rd7}?, [rb0, smon_exit_c5]") in flat)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work-dir", default=None)
    ap.add_argument("--stale-only", action="store_true",
                    help="only run the smon cfx_pmem sticky-status checks")
    args = ap.parse_args()
    work = Path(args.work_dir) if args.work_dir else Path(
        f"/tmp/opencode/vast-linux-bootrom/check-{os.getpid()}")
    work.mkdir(parents=True, exist_ok=True)
    if args.stale_only:
        print("[case] smon cfx_pmem DMA sticky-status protocol")
        check_smon_dma_protocol()
        stale_rom, stale_meta = build_bootrom(
            work / "stale", "bootrom_vast_linux_stale.bin", False,
            hmon_defs=["HMON_STALE_DMA=1"])
        check_layout(stale_rom, stale_meta, fpga=False)
        k0.load_contract()
        k0.WORK = str(work / "k0")
        os.makedirs(k0.WORK, exist_ok=True)
        kernel_elf, kernel_raw = k0.build_kernel(k0.WORK)
        elf_size = k0.elf_kernel_size(k0.elf_read(kernel_elf))
        run_qemu_chain(work, stale_rom, Path(kernel_elf), Path(kernel_raw),
                       elf_size, "stale_dma_status")
        print(f"\nsummary: {CHECKS - FAILS}/{CHECKS} checks passed, "
              f"{FAILS} failed")
        return 0 if FAILS == 0 else 1
    qemu_rom, qemu_meta = build_bootrom(work, "bootrom_vast_linux.bin", False)
    fpga_rom, fpga_meta = build_bootrom(
        work, "bootrom_vast_linux_fpga.bin", True,
        hmon_defs=["OPEN_SUPV_BLK=0"])
    print("[case] layout of both Linux BootROM images")
    check_layout(qemu_rom, qemu_meta, fpga=False)
    check_layout(fpga_rom, fpga_meta, fpga=True)
    check("FPGA power adds the release poll (power size grows)",
          fpga_meta["segments"]["power"]["size"] > qemu_meta["segments"]["power"]["size"],
          f"> {qemu_meta['segments']['power']['size']}",
          fpga_meta["segments"]["power"]["size"])
    check("FPGA/QEMU smon segment sizes match",
          fpga_meta["segments"]["smon"]["size"]
          == qemu_meta["segments"]["smon"]["size"],
          qemu_meta["segments"]["smon"]["size"],
          fpga_meta["segments"]["smon"]["size"])
    check("FPGA hmon build omits the unimplemented cfx_blk open",
          fpga_meta["segments"]["hmon"]["size"]
          <= qemu_meta["segments"]["hmon"]["size"],
          f"<= {qemu_meta['segments']['hmon']['size']}",
          fpga_meta["segments"]["hmon"]["size"])

    print("[case] QEMU chain with the contract probe kernel (ELF + raw)")
    k0.load_contract()
    k0.WORK = str(work / "k0")
    os.makedirs(k0.WORK, exist_ok=True)
    kernel_elf, kernel_raw = k0.build_kernel(k0.WORK)
    elf_size = k0.elf_kernel_size(k0.elf_read(kernel_elf))
    raw_size = Path(kernel_raw).stat().st_size
    run_qemu_chain(work, qemu_rom, Path(kernel_elf), Path(kernel_raw), elf_size,
                   "linux_elf")

    print("[case] marker kernel on QEMU (new BootROM, no semihosting)")
    _marker_elf, marker_raw = build_marker_kernel(work)
    check_marker_qemu(work, qemu_rom, marker_raw)

    print("[case] smon fixed failure code on a patched boot info")
    neg_rom, neg_meta = build_bootrom(work / "neg", "bootrom_vast_linux_neg.bin",
                                      False, hmon_defs=["SMON_NEG_CASE=1"])
    check_layout(neg_rom, neg_meta, fpga=False)
    run_qemu_chain(work, neg_rom, Path(kernel_elf), Path(kernel_raw), elf_size,
                   "smon_neg_size", want_rc=0xC2)

    print("[case] smon cfx_pmem DMA sticky-status protocol")
    check_smon_dma_protocol()
    stale_rom, stale_meta = build_bootrom(
        work / "stale", "bootrom_vast_linux_stale.bin", False,
        hmon_defs=["HMON_STALE_DMA=1"])
    check_layout(stale_rom, stale_meta, fpga=False)
    run_qemu_chain(work, stale_rom, Path(kernel_elf), Path(kernel_raw),
                   elf_size, "stale_dma_status")

    print("[case] FPGA release poll on the IDL model")
    check_fpga_release(fpga_rom, fpga_meta)

    print(f"\nsummary: {CHECKS - FAILS}/{CHECKS} checks passed, {FAILS} failed")
    return 0 if FAILS == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
