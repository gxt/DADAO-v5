#!/usr/bin/env python3
"""board_inst_run -- run `tests/inst` `.S` carriers on the real Genesys2 board.

For every given `.S`:

  1. build two ELFs from the same source:
       * default image  -> semihosting `trap` path (the *sim oracle*, QEMU);
       * `-defsym DADAO_SEMIHOST_TOHOST=1` -> board image (path A, m19-fpga-005);
  2. capture the oracle signature stream by running the default image on
     `qemu-system-dadao -M kaiwu-tiny` (the same oracle as L2 `check-inst-asm`);
     its length is `8 * <checkpoints>` derived from the `.S` by
     `tests/ee-tiny/run_inst_tiny.py:scan_source` (no hard-coded counts);
  3. on the board (burner host, `m19-fpga-006` flow): reprogram the bitstream
     (= reset, measured requirement), clear `tohost`/`fromhost`, probe
     `VERSION`, `--load=<bin>@0x2000` and capture guest exit + console;
  4. a **separate** `--read=0x1000@<8*checks>` invocation fetches the SRAM
     signature (load and read must not share one invocation);
  5. compare, byte for byte: board console == oracle, SRAM SIGNATURE == oracle,
     guest exit == oracle exit.

Failure split (`ISS-548`): a transport error (UART timeout / closed tty / a
post-reset `VERSION` probe that is not zero) is reported as **LINK-DESYNC**,
never as a case failure; a desynced link is recovered by re-programming the
bitstream, at most `--max-reburn` (default 3) times, then the case is reported
as DESYNC and the runner moves on.  A guest exit code (0..255) with a clean
transport is a **case** result and is compared with the oracle.

`--inject-sig-flip <byte>` flips one byte of the expected signature.  It exists
only to prove the signature check has a reachable FAIL; the board result is
unchanged.

Exit code: 0 iff every case is PASS; 1 if any case is FAIL/DESYNC; 2 setup
error (missing tool, build/oracle failure, ssh failure).

Requires ssh/scp access to the burner host (`--remote`, default `fire`) and the
board already wired (UART + JTAG).  Power cycling / replugging is never done
here.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools" / "infra"))
sys.path.insert(0, str(REPO / "tests" / "shared"))
import paths  # noqa: E402
import signature  # noqa: E402

DEFAULT_LDS = REPO / "tests/ee-tiny/tests_inst_tiny.lds"
DEFAULT_HOST = REPO / ".work/build/host/dadao_tsi_host"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
READ_RE = re.compile(r"^READ 0x([0-9a-fA-F]+) ([0-9]+) ([0-9a-fA-F]*)$")
TRANSPORT_MARKERS = ("timed out", "tty closed", "uart: send", "uart: receive")


def md5(blob: bytes) -> str:
    return hashlib.md5(blob).hexdigest()


def load_scan_source():
    """Import `scan_source` from tests/ee-tiny/run_inst_tiny.py (single source)."""
    path = REPO / "tests/ee-tiny/run_inst_tiny.py"
    spec = importlib.util.spec_from_file_location("inst_suite", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.scan_source


class SetupError(RuntimeError):
    pass


class DesyncError(RuntimeError):
    """Transport-level failure: the TSI link lost frame sync (ISS-548)."""


class RemoteTimeout(RuntimeError):
    """The guest did not finish within the per-case process budget."""


# ---------------------------------------------------------------------------
# Board access
# ---------------------------------------------------------------------------
class Board:
    def __init__(self, remote: str, directory: str, timeout: int = 240):
        self.remote = remote
        self.dir = directory.rstrip("/")
        self.timeout = timeout
        # `cd '~/x'` would not expand the tilde; keep $HOME unquoted.
        if self.dir == "~" or self.dir.startswith("~/"):
            self._cd = f'cd "$HOME"/{self.dir[2:]}' if self.dir != "~" else 'cd "$HOME"'
        else:
            self._cd = f"cd {shlex.quote(self.dir)}" if self.dir else ""

    def _ssh(self, cmd: str, timeout: int | None = None) -> subprocess.CompletedProcess:
        full = cmd if not self._cd else f"{self._cd} && {cmd}"
        try:
            return subprocess.run(["ssh", self.remote, full],
                                  capture_output=True, timeout=timeout or self.timeout)
        except subprocess.TimeoutExpired as exc:
            raise SetupError(f"ssh timed out: {cmd}: {exc}") from exc

    def run(self, cmd: str, timeout: int | None = None) -> subprocess.CompletedProcess:
        res = self._ssh(cmd, timeout)
        if res.returncode == 255:
            raise SetupError("ssh transport failed (rc=255): "
                             + res.stderr.decode("utf-8", "replace")[-400:])
        return res

    def run_timed(self, cmd: str, seconds: int) -> subprocess.CompletedProcess:
        """Run under a remote `timeout` so a hung guest cannot outlive us."""
        res = self._ssh(f"timeout {seconds}s {cmd}", timeout=seconds + 30)
        if res.returncode in (124, 137):
            raise RemoteTimeout(f"guest did not finish within {seconds}s")
        if res.returncode == 255:
            raise SetupError("ssh transport failed (rc=255): "
                             + res.stderr.decode("utf-8", "replace")[-400:])
        return res

    def make_dir(self) -> None:
        res = self._ssh(f"mkdir -p {shlex.quote(self.dir)}")
        if res.returncode != 0:
            raise SetupError("cannot create board directory: "
                             + res.stderr.decode("utf-8", "replace")[-400:])

    def _remote_md5(self, name: str) -> str:
        res = self._ssh(f"md5sum {shlex.quote(name)} 2>/dev/null | cut -d' ' -f1")
        return res.stdout.decode().strip() if res.returncode == 0 else ""

    def stage(self, local: Path, name: str) -> None:
        """Upload only when the board copy differs (keeps the payload minimal)."""
        blob = local.read_bytes()
        if self._remote_md5(name) == md5(blob):
            return
        res = subprocess.run(["scp", "-q", str(local),
                              f"{self.remote}:{self.dir}/{name}"],
                             capture_output=True, timeout=self.timeout)
        if res.returncode != 0:
            raise SetupError(f"scp {local} failed: "
                             + res.stderr.decode("utf-8", "replace")[-400:])

    # -- board operations ---------------------------------------------------
    def reburn(self, vivado_lab: str, tcl: str, bit: str, tag: str) -> str:
        """Program the bitstream: this is the per-case reset (measured)."""
        log = f"program-{tag}.log"
        cmd = (f"{shlex.quote(vivado_lab)} -mode batch -nojournal -log {log} "
               f"-source {shlex.quote(tcl)} -tclargs {shlex.quote(bit)} "
               f">program-{tag}.stdout 2>&1; "
               f"grep -q 'PROGRAM OK' {log}")
        res = self.run(cmd, timeout=300)
        if res.returncode != 0:
            raise SetupError(f"bitstream programming failed (rc={res.returncode})")
        return log

    def clear_tohost(self, host: str, tty: str, baud: int, timeout_ms: int) -> subprocess.CompletedProcess:
        return self.run(f"{host} --transport=uart:{tty}:{baud} "
                        f"--write=zero8.bin@0x110 --write=zero8.bin@0x118 "
                        f"--uart-timeout-ms={timeout_ms}")

    def drain_tty(self, tty: str, baud: int) -> None:
        """Drop stale reply bytes after a killed host so the next probe can sync."""
        self._ssh(f"stty -F {shlex.quote(tty)} raw -echo {baud} 2>/dev/null; "
                  f"timeout 0.5 cat {shlex.quote(tty)} >/dev/null 2>&1; true",
                  timeout=20)

    def probe_version(self, host: str, tty: str, baud: int, timeout_ms: int,
                      expect_zero: bool = True) -> bytes:
        res = self.run(f"{host} --transport=uart:{tty}:{baud} "
                       f"--read=0x0@8 --uart-timeout-ms={timeout_ms}")
        if res.returncode != 0:
            raise _desync_from(res.stderr)
        m = READ_RE.match(res.stdout.decode("utf-8", "replace").strip())
        if not m or int(m.group(2)) != 8:
            raise DesyncError("VERSION probe returned no READ line")
        data = bytes.fromhex(m.group(3))
        if expect_zero and data != b"\x00" * 8:
            raise DesyncError("VERSION probe after reset is not zero: " + data.hex())
        return data

    def load(self, host: str, tty: str, baud: int, image: str, timeout_ms: int,
             proc_timeout_s: int):
        return self.run_timed(f"{host} --transport=uart:{tty}:{baud} "
                              f"--load={shlex.quote(image)}@0x2000 "
                              f"--uart-timeout-ms={timeout_ms}", proc_timeout_s)

    def read_sram(self, host: str, tty: str, baud: int, offset: int, length: int,
                  timeout_ms: int, proc_timeout_s: int) -> bytes:
        res = self.run_timed(f"{host} --transport=uart:{tty}:{baud} "
                             f"--read=0x{offset:x}@{length} --uart-timeout-ms={timeout_ms}",
                             proc_timeout_s)
        if res.returncode != 0:
            raise _desync_from(res.stderr)
        m = READ_RE.match(res.stdout.decode("utf-8", "replace").strip())
        if not m or int(m.group(2)) != length:
            raise DesyncError("--read returned an unexpected line")
        return bytes.fromhex(m.group(3))


def _desync_from(stderr: bytes) -> Exception:
    text = stderr.decode("utf-8", "replace")
    if any(marker in text for marker in TRANSPORT_MARKERS):
        return DesyncError(text.strip().splitlines()[-1] if text.strip() else "uart error")
    # A host-level error while addressing/loading is a setup problem, not a
    # guest result; never silently turn it into "case failed".
    return SetupError("dadao_tsi_host error: " + text.strip()[-400:])


# ---------------------------------------------------------------------------
# Local build / oracle
# ---------------------------------------------------------------------------
def build_image(toolbin: Path, src: Path, lds: Path, outdir: Path, stem: str,
                board: bool) -> Path:
    suffix = "board" if board else "sim"
    obj = outdir / f"{stem}.{suffix}.o"
    elf = outdir / f"{stem}.{suffix}.elf"
    cmd = [str(toolbin / "llvm-mc"), "--triple=dadao-unknown-elf", "-filetype=obj"]
    if board:
        cmd += ["-defsym", "DADAO_SEMIHOST_TOHOST=1"]
    cmd += [str(src), "-o", str(obj)]
    for step in (cmd,
                 [str(toolbin / "ld.lld"), "-T", str(lds), str(obj), "-o", str(elf)]):
        res = subprocess.run(step, capture_output=True, text=True)
        if res.returncode != 0:
            raise SetupError(f"build failed: {' '.join(step)}\n{res.stderr[-800:]}")
    return elf


def make_payload(toolbin: Path, elf: Path, outdir: Path, stem: str) -> Path:
    out = outdir / f"{stem}.board.bin"
    res = subprocess.run([str(toolbin / "llvm-objcopy"), "-O", "binary",
                          str(elf), str(out)], capture_output=True, text=True)
    if res.returncode != 0:
        raise SetupError(f"objcopy failed: {res.stderr[-400:]}")
    return out


def oracle(cfg, sim_elf: Path, outdir: Path, stem: str, checks: int) -> bytes:
    out = outdir / f"{stem}.qemu.out"
    log = outdir / f"{stem}.qemu.log"
    qemu = cfg["toolbin"] / "qemu-system-dadao"
    rc, blob, _ = signature.capture("qemu", image=sim_elf, bootrom=cfg["bootrom"],
                                    out=out, log=log,
                                    timeout=cfg["qemu_timeout"], qemu=qemu)
    if rc != 0:
        raise SetupError(f"QEMU oracle rc={rc} (expected 0); see {log}")
    try:
        slots = signature.parse(blob, checks, sentinel=False)
    except signature.SignatureError as exc:
        raise SetupError(f"QEMU oracle stream invalid: {exc}")
    if not checks:
        return blob
    if signature.unwritten(slots):
        raise SetupError("QEMU oracle left signature slots unwritten")
    return blob


# ---------------------------------------------------------------------------
# One case
# ---------------------------------------------------------------------------
def run_case(cfg, board: Board, src: Path, record_list) -> dict:
    rel = src.relative_to(REPO).as_posix()
    stem = rel.replace("/", "__").removesuffix(".S")
    rec = {"src": rel, "status": "SETUP", "attempts": 0, "wall_s": 0.0}
    started = time.time()
    outdir = cfg["work"] / stem
    outdir.mkdir(parents=True, exist_ok=True)

    scan = cfg["scan_source"](src)
    if not scan["pts_ok"]:
        raise SetupError(f"{rel}: checkpoint numbers are not contiguous")
    checks = scan["checks"]
    rec["checks"] = checks
    rec["faults"] = len(scan["faults"])
    rec["sig_len"] = 8 * checks

    sim_elf = build_image(cfg["toolbin"], src, cfg["lds"], outdir, stem, board=False)
    board_elf = build_image(cfg["toolbin"], src, cfg["lds"], outdir, stem, board=True)
    payload = make_payload(cfg["toolbin"], board_elf, outdir, stem)

    want = oracle(cfg, sim_elf, outdir, stem, checks)
    if cfg["inject_sig_flip"] is not None and cfg["inject_used"][0] is False:
        flip = cfg["inject_sig_flip"]
        if flip >= len(want):
            raise SetupError(f"--inject-sig-flip {flip} outside {len(want)}-byte stream")
        mutated = bytearray(want)
        mutated[flip] ^= 0xFF
        want = bytes(mutated)
        cfg["inject_used"][0] = True
        rec["injected"] = f"sig byte {flip} flipped"
    rec["oracle_len"] = len(want)
    rec["oracle_md5"] = md5(want)

    board.stage(payload, payload.name)
    rec["payload"] = payload.name
    rec["payload_bytes"] = payload.stat().st_size

    tag = stem
    result = None
    last_error = ""
    for attempt in range(1, cfg["max_reburn"] + 1):
        rec["attempts"] = attempt
        try:
            rec["program_log"] = board.reburn(cfg["vivado_lab"], cfg["program_tcl"],
                                              cfg["bit_name"], f"{tag}-{attempt}")
            board.clear_tohost(cfg["host_remote"], cfg["tty"], cfg["baud"],
                               cfg["uart_timeout_ms"])
            board.probe_version(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                cfg["uart_timeout_ms"])
            try:
                load = board.load(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                  payload.name, cfg["load_timeout_ms"],
                                  cfg["proc_timeout_s"])
            except RemoteTimeout as exc:
                # The guest neither exited nor answered semihosting.  A live
                # link (VERSION still readable) means a guest hang = case
                # failure; a dead link means the timeout wedged the frame.
                board.drain_tty(cfg["tty"], cfg["baud"])
                try:
                    board.probe_version(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                        cfg["uart_timeout_ms"], expect_zero=False)
                except DesyncError:
                    raise DesyncError(str(exc) + " (link probe failed after timeout)")
                # A live link after the timeout = guest hang.  The signature
                # may already be complete (all checks ran, only the final
                # semihosting dump/exits hung); record it so the diagnosis is
                # "hang", not "wrong result".
                sig = b""
                if checks:
                    try:
                        sig = board.read_sram(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                              0x1000, 8 * checks, cfg["uart_timeout_ms"],
                                              cfg["proc_timeout_s"])
                    except (RemoteTimeout, DesyncError):
                        pass
                    (outdir / f"{stem}.sig.bin").write_bytes(sig)
                rec.update({"exit": None, "want_exit": 0, "sig_len": 8 * checks,
                            "sig_got_md5": md5(sig), "sig_ok": sig == want,
                            "console_len": 0, "console_ok": (b"" == want),
                            "sig_first_diff": next((i for i, (a, b) in
                                                    enumerate(zip(sig, want)) if a != b),
                                                   min(len(sig), len(want))) if sig != want else None})
                rec["status"] = "FAIL"
                rec["detail"] = str(exc) + ("; signature matches oracle"
                                            if rec["sig_ok"] else "; signature differs")
                rec["wall_s"] = round(time.time() - started, 2)
                record_list.append(rec)
                return rec
            console = load.stdout
            (outdir / f"{stem}.console").write_bytes(console)
            (outdir / f"{stem}.stdout.log").write_bytes(load.stderr)
            if load.returncode != 0:
                # A clean transport with a non-zero rc is a guest result and is
                # compared with the oracle; transport markers are a desync.
                err = _desync_from(load.stderr)
                if isinstance(err, DesyncError):
                    raise err
                if "ERROR:" in load.stderr.decode("utf-8", "replace"):
                    raise err
            sig = b""
            if checks:
                try:
                    sig = board.read_sram(cfg["host_remote"], cfg["tty"], cfg["baud"],
                                          0x1000, 8 * checks, cfg["uart_timeout_ms"],
                                          cfg["proc_timeout_s"])
                except RemoteTimeout as exc:
                    raise DesyncError(f"signature read timed out: {exc}")
                (outdir / f"{stem}.sig.bin").write_bytes(sig)
            result = {"exit": load.returncode, "console": console, "sig": sig}
            break
        except DesyncError as exc:
            last_error = str(exc)
            rec.setdefault("desync_events", []).append(f"attempt {attempt}: {last_error}")
            if attempt < cfg["max_reburn"]:
                continue
            rec["status"] = "DESYNC"
            rec["detail"] = last_error
            rec["wall_s"] = round(time.time() - started, 2)
            record_list.append(rec)
            return rec

    if result is None:
        raise SetupError(f"{rel}: no result after {cfg['max_reburn']} attempts")

    if result["sig"] != want:
        first = next((i for i, (a, b) in enumerate(zip(result["sig"], want)) if a != b),
                     min(len(result["sig"]), len(want)))
        rec["sig_first_diff"] = first
    rec["exit"] = result["exit"]
    rec["want_exit"] = 0
    rec["console_len"] = len(result["console"])
    rec["console_md5"] = md5(result["console"])
    rec["sig_got_md5"] = md5(result["sig"])
    ok_exit = result["exit"] == 0
    ok_console = result["console"] == want
    ok_sig = result["sig"] == want
    rec.update({"exit_ok": ok_exit, "console_ok": ok_console, "sig_ok": ok_sig})
    rec["status"] = "PASS" if (ok_exit and ok_console and ok_sig) else "FAIL"
    if not ok_sig:
        rec["detail"] = f"signature mismatch at byte {rec.get('sig_first_diff')}"
    elif not ok_console:
        rec["detail"] = "console stream differs from oracle"
    elif not ok_exit:
        rec["detail"] = f"guest exit {result['exit']} != oracle 0"
    rec["wall_s"] = round(time.time() - started, 2)
    record_list.append(rec)
    return rec


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", action="append", default=[],
                    help="`.S` carrier (relative to repo root; repeatable)")
    ap.add_argument("--list", default=None, help="file with one `.S` path per line")
    ap.add_argument("--remote", default="fire", help="ssh alias of the burner host")
    ap.add_argument("--board-dir", required=True,
                    help="payload directory on the burner (Process-07 §5d layout)")
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--load-timeout-ms", type=int, default=60000)
    ap.add_argument("--proc-timeout-s", type=int, default=180,
                    help="per-invocation remote process budget (a normal load "
                         "takes ~40-55 s; a hung guest is cut at this)")
    ap.add_argument("--bit", default=None, help="local bitstream to stage")
    ap.add_argument("--bit-name", default="top_genesys2_50mhz.bit",
                    help="bitstream file name used on the board")
    ap.add_argument("--program-tcl", default=str(REPO / "fpga/genesys2/program.tcl"))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--host", default=str(DEFAULT_HOST),
                    help="local dadao_tsi_host binary to stage")
    ap.add_argument("--llvm-mc-dir", default=None, help="override tool bin directory")
    ap.add_argument("--lds", default=str(DEFAULT_LDS))
    ap.add_argument("--bootrom", default=None)
    ap.add_argument("--work", default="/tmp/opencode/m19-fpga-007/build")
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--qemu-timeout", type=int, default=120)
    ap.add_argument("--inject-sig-flip", type=int, default=None,
                    help="flip one expected signature byte (reachable-FAIL self-test)")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    srcs = list(args.src)
    if args.list:
        for line in Path(args.list).read_text().splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                srcs.append(line)
    if not srcs:
        print("board_inst_run: no --src/--list given", file=sys.stderr)
        return 2
    src_paths = [(REPO / s).resolve() if not Path(s).is_absolute() else Path(s)
                 for s in srcs]
    for p in src_paths:
        if not p.is_file():
            print(f"board_inst_run: missing source {p}", file=sys.stderr)
            return 2

    toolbin = Path(args.llvm_mc_dir) if args.llvm_mc_dir else paths.host_toolchain_bin()
    bootrom = Path(args.bootrom) if args.bootrom else (
        paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin")
    for name, path in (("llvm-mc", toolbin / "llvm-mc"), ("ld.lld", toolbin / "ld.lld"),
                       ("llvm-objcopy", toolbin / "llvm-objcopy"),
                       ("qemu", toolbin / "qemu-system-dadao"),
                       ("bootrom", bootrom)):
        if not path.exists():
            print(f"board_inst_run: missing {name}: {path}", file=sys.stderr)
            return 2
    host_bin = Path(args.host)
    if not host_bin.is_file():
        print(f"board_inst_run: missing host tool: {host_bin}", file=sys.stderr)
        return 2

    if args.bit:
        bit = Path(args.bit)
    else:
        bit = REPO / "fpga/genesys2/out/top_genesys2_50mhz.bit"
    if not bit.is_file():
        print(f"board_inst_run: missing bitstream: {bit} (pass --bit)", file=sys.stderr)
        return 2
    program_tcl = Path(args.program_tcl)
    if not program_tcl.is_file():
        print(f"board_inst_run: missing program.tcl: {program_tcl}", file=sys.stderr)
        return 2

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)

    cfg = {"toolbin": toolbin, "bootrom": bootrom, "lds": Path(args.lds),
           "work": work, "qemu_timeout": args.qemu_timeout,
           "bit_name": args.bit_name, "program_tcl": program_tcl.name,
           "vivado_lab": args.vivado_lab, "host_remote": f"./{host_bin.name}",
           "tty": args.tty, "baud": args.baud,
           "uart_timeout_ms": args.uart_timeout_ms,
           "load_timeout_ms": args.load_timeout_ms,
           "proc_timeout_s": args.proc_timeout_s,
           "max_reburn": args.max_reburn,
           "inject_sig_flip": args.inject_sig_flip, "inject_used": [False],
           "scan_source": load_scan_source()}

    board = Board(args.remote, args.board_dir)
    print(f"board_inst_run: remote={args.remote} dir={args.board_dir} "
          f"tty={args.tty} baud={args.baud} cases={len(src_paths)}")
    try:
        board.make_dir()
        board.stage(host_bin, host_bin.name)
        board.stage(bit, args.bit_name)
        board.stage(program_tcl, program_tcl.name)
        zero = work / "zero8.bin"
        zero.write_bytes(b"\x00" * 8)
        board.stage(zero, "zero8.bin")
    except SetupError as exc:
        print(f"board_inst_run: SETUP ERROR: {exc}", file=sys.stderr)
        return 2

    records = []
    total_start = time.time()
    for src in src_paths:
        try:
            rec = run_case(cfg, board, src, records)
        except SetupError as exc:
            print(f"board_inst_run: SETUP ERROR: {exc}", file=sys.stderr)
            return 2
        line = (f"[{rec['status']:6s}] {rec['src']} checks={rec['checks']} "
                f"exit={rec.get('exit', '-')} sig={rec.get('oracle_len')}B "
                f"attempts={rec['attempts']} wall={rec['wall_s']}s")
        if rec["status"] == "PASS":
            line += f" console={rec['console_len']}B md5={rec['console_md5'][:8]}"
        else:
            line += f" | {rec.get('detail', '')}"
        print(line, flush=True)

    elapsed = time.time() - total_start
    passed = sum(1 for r in records if r["status"] == "PASS")
    failed = [r for r in records if r["status"] != "PASS"]
    avg = elapsed / max(1, len(records))
    print(f"SUMMARY: PASS={passed}/{len(records)} FAIL={len(failed)} "
          f"wall={elapsed:.1f}s avg={avg:.1f}s/case")
    if len(records) < 274:
        print(f"FULL-RUN ESTIMATE: {avg:.1f}s/case x 274 = "
              f"{avg * 274 / 3600:.2f} h (subset size {len(records)})")
    if failed:
        for r in failed:
            print(f"  {r['status']}: {r['src']} {r.get('detail', '')}")

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(
            {"records": records, "elapsed_s": round(elapsed, 2),
             "avg_s_per_case": round(avg, 2), "passed": passed,
             "total": len(records)}, indent=2) + "\n")
    return 0 if not failed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SetupError as exc:
        print(f"board_inst_run: SETUP ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
