#!/usr/bin/env python3
"""board_linux_run -- fixed-script / interactive runner for the FPGA Linux image.

Loads the external-initramfs kernel and the minifs busybox initramfs over TSI
into DDR, boots the Vast Linux k0 chain to the guest `/bin/sh`, and either:

  * ``--mode script``      feeds the fixed command suite
                           (``linux_cmd_suite.txt``) and judges every case's
                           output and exit status against independent
                           expectations in that file;
  * ``--mode interactive`` bridges the local terminal to the guest shell over
                           an ``ssh -tt`` pty, returning the guest exit code.

The loader, semihosting channel, Board lock and bitstream re-program protocol
are the shared implementations in ``board_vast_linux_boot.py`` /
``board_vast_linux.py`` / ``board_common.py``; this module only adds artifact
binding, the suite/verdict logic, attempt/retry handling and the interactive
bridge.

Artifacts are selected by core profile (``wuming`` / ``wuqing``) with explicit
``--bit/--image/--initramfs`` overrides.  A profile pins the md5 of the
bitstream and image it was validated against; both the local file and the
board copy must match that pin.  The initramfs is validated by the real
host loader on a mock transport before any board access (bad archives fail
closed with ``INITRAMFS-FORMAT``).

``--preflight`` validates artifacts/suite/host without touching the board;
``--selftest`` exercises the suite parser, verdict, retry/timeout branches
and preflight failures with a fake board and a fake host script.

Exit status: 0 = PASS (or guest exit code for interactive mode), 1 = a
board/suite/preflight check failed, 2 = setup error.
"""
from __future__ import annotations

import argparse
import contextlib
import dataclasses
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO))

import board_vast_linux as bvl  # noqa: E402
import board_vast_linux_boot as bboot  # noqa: E402
from board_common import (  # noqa: E402
    Board, DesyncError, RemoteTimeout, SetupError, TRANSPORT_MARKERS,
    board_lock, md5,
)

SUITE_DEFAULT = REPO / "tdd" / "unit" / "host" / "linux_cmd_suite.txt"
DEFAULT_PROGRAM_TCL = REPO / "hdl" / "board-genesys2" / "program.tcl"
DEFAULT_VIVADO_LAB = "/tools/Xilinx/2025.1.1/Vivado_Lab/bin/vivado_lab"
DEFAULT_HOST = REPO / ".work" / "build" / "host" / "dadao_tsi_host"
DEFAULT_HOST_FLAGS = ("--linux-kernel=", "--linux-initramfs=",
                      "--semihost-vast", "--semihost-interactive")

# Profiles bind the core name to the artifact baseline it is validated against.
# Each core pins its own Vast Linux bit (the WuqingVastFPGAConfig bit for
# wuqing, the WumingVastFPGAConfig bit for wuming); the kernel and initramfs
# are shared between both cores.
PROFILES = {
    "wuming": {
        "bit_name": "top_genesys2_vast_50mhz.bit",
        "image_name": "vmlinux",
        "initramfs_name": "initramfs.cpio",
        "bit_md5": "d05fb2a58b29e40ed00bbd4e6115c6ef",
        "image_md5": "61f85ccce2401f5cf2813445a8f0b226",
        "initramfs_md5": "77b655f6ebd3ed20710efa93173ff97e",
    },
    "wuqing": {
        "bit_name": "top_genesys2_vast_50mhz.bit",
        "image_name": "vmlinux",
        "initramfs_name": "initramfs.cpio",
        "bit_md5": "de5bffeafec4608bb76693b4bf80e262",
        "image_md5": "61f85ccce2401f5cf2813445a8f0b226",
        "initramfs_md5": "77b655f6ebd3ed20710efa93173ff97e",
    },
}


# ---------------------------------------------------------------------------
# Suite parsing / script generation
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class Case:
    name: str
    cmd: str
    expect: list[str] = dataclasses.field(default_factory=list)
    expect_re: list[str] = dataclasses.field(default_factory=list)
    rc: int = 0
    guest_exit: int | None = None


@dataclasses.dataclass
class Suite:
    path: Path
    cases: list[Case]


def load_suite(path: str | os.PathLike) -> Suite:
    p = Path(path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise SetupError(f"cannot read command suite {p}: {exc}") from exc
    cases: list[Case] = []
    cur: Case | None = None
    names: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip("\r")
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 1)
        directive = parts[0]
        rest = parts[1].strip() if len(parts) > 1 else ""
        if directive == "case":
            if not re.match(r"^[a-z0-9][a-z0-9-]*$", rest):
                raise SetupError(f"{p}:{lineno}: bad case name {rest!r}")
            if rest in names:
                raise SetupError(f"{p}:{lineno}: duplicate case {rest!r}")
            if cases and cases[-1].guest_exit is not None:
                raise SetupError(f"{p}:{lineno}: case after terminal exit case")
            names.add(rest)
            cur = Case(name=rest, cmd="")
            cases.append(cur)
            continue
        if cur is None:
            raise SetupError(f"{p}:{lineno}: directive {directive!r} before case")
        if directive == "cmd":
            if cur.cmd:
                raise SetupError(f"{p}:{lineno}: duplicate cmd in {cur.name}")
            if not rest or "\n" in rest:
                raise SetupError(f"{p}:{lineno}: empty/multiline cmd in {cur.name}")
            cur.cmd = rest
        elif directive == "expect":
            if not rest:
                raise SetupError(f"{p}:{lineno}: empty expect in {cur.name}")
            cur.expect.append(rest)
        elif directive == "expect-re":
            if not rest:
                raise SetupError(f"{p}:{lineno}: empty expect-re in {cur.name}")
            try:
                re.compile(rest)
            except re.error as exc:
                raise SetupError(f"{p}:{lineno}: bad regex {rest!r}: {exc}") from exc
            cur.expect_re.append(rest)
        elif directive == "rc":
            try:
                value = int(rest, 0)
            except ValueError as exc:
                raise SetupError(f"{p}:{lineno}: bad rc {rest!r}") from exc
            if not 0 <= value <= 255:
                raise SetupError(f"{p}:{lineno}: rc out of range {value}")
            cur.rc = value
        elif directive == "guest-exit":
            try:
                value = int(rest, 0)
            except ValueError as exc:
                raise SetupError(f"{p}:{lineno}: bad guest-exit {rest!r}") from exc
            if not 0 <= value <= 255:
                raise SetupError(f"{p}:{lineno}: guest-exit out of range {value}")
            if cur.guest_exit is not None:
                raise SetupError(f"{p}:{lineno}: duplicate guest-exit in {cur.name}")
            cur.guest_exit = value
        else:
            raise SetupError(f"{p}:{lineno}: unknown directive {directive!r}")
    if not cases:
        raise SetupError(f"{p}: suite has no cases")
    for case in cases:
        if not case.cmd:
            raise SetupError(f"{p}: case {case.name!r} has no cmd")
    if cases[-1].guest_exit is None:
        raise SetupError(f"{p}: last case must declare guest-exit")
    if sum(1 for c in cases if c.guest_exit is not None) != 1:
        raise SetupError(f"{p}: exactly one terminal guest-exit case is allowed")
    return Suite(path=p, cases=cases)


def build_script(suite: Suite) -> str:
    """Emit the guest shell script; the terminal case runs last."""
    lines: list[str] = []
    for case in suite.cases:
        lines.append(f"echo '@@B''EGIN {case.name}'")
        lines.append(case.cmd)
        if case.guest_exit is None:
            lines.append("__rc=$?")
            lines.append('echo "@@E""ND rc=$__rc"')
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------------------
_BEGIN_RE = re.compile(r"^@@BEGIN (\S+)$")
_END_RE = re.compile(r"^@@END rc=(-?\d+)$")
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def judge_script(suite: Suite, text: str, guest_rc: int,
                 prompt: str) -> dict:
    lines = [_ANSI_RE.sub("", ln) for ln in text.replace("\r", "").split("\n")]
    problems: list[str] = []
    results: list[dict] = []
    prev_begin = -1
    begin_positions: dict[str, list[int]] = {}
    for idx, line in enumerate(lines):
        m = _BEGIN_RE.match(line.strip())
        if m:
            begin_positions.setdefault(m.group(1), []).append(idx)
    for case in suite.cases:
        idxs = begin_positions.get(case.name, [])
        res = {"name": case.name, "ok": True, "problems": []}
        if len(idxs) != 1:
            msg = f"case {case.name}: BEGIN marker count={len(idxs)}"
            res["ok"] = False
            res["problems"].append(msg)
            problems.append(msg)
            results.append(res)
            continue
        b = idxs[0]
        if b < prev_begin:
            msg = f"case {case.name}: markers out of suite order"
            res["ok"] = False
            res["problems"].append(msg)
            problems.append(msg)
        prev_begin = b
        if case.guest_exit is not None:
            res["guest_exit_expected"] = case.guest_exit
            res["guest_exit_actual"] = guest_rc
            if guest_rc != case.guest_exit:
                msg = (f"case {case.name}: guest exit {guest_rc} "
                       f"!= expected {case.guest_exit}")
                res["ok"] = False
                res["problems"].append(msg)
                problems.append(msg)
            results.append(res)
            continue
        next_begin = len(lines)
        for positions in begin_positions.values():
            for pos in positions:
                if b < pos < next_begin:
                    next_begin = pos
        end_hits = []
        for pos in range(b + 1, next_begin):
            m = _END_RE.match(lines[pos].strip())
            if m:
                end_hits.append((pos, int(m.group(1))))
        if len(end_hits) != 1:
            msg = f"case {case.name}: END marker count={len(end_hits)}"
            res["ok"] = False
            res["problems"].append(msg)
            problems.append(msg)
            results.append(res)
            continue
        e, rc_got = end_hits[0]
        res["rc_expected"] = case.rc
        res["rc_actual"] = rc_got
        if rc_got != case.rc:
            msg = f"case {case.name}: rc {rc_got} != expected {case.rc}"
            res["ok"] = False
            res["problems"].append(msg)
            problems.append(msg)
        body = [ln.rstrip() for ln in lines[b + 1:e]
                if not (prompt and ln.startswith(prompt))]
        for want in case.expect:
            if not any(ln.strip() == want.strip() for ln in body):
                msg = f"case {case.name}: missing output line {want!r}"
                res["ok"] = False
                res["problems"].append(msg)
                problems.append(msg)
        for pattern in case.expect_re:
            rx = re.compile(pattern)
            if not any(rx.search(ln) for ln in body):
                msg = f"case {case.name}: no output line matches {pattern!r}"
                res["ok"] = False
                res["problems"].append(msg)
                problems.append(msg)
        results.append(res)
    failed = sum(1 for r in results if not r["ok"])
    return {
        "status": "PASS" if not problems else "FAIL",
        "problems": problems,
        "cases": results,
        "checked_cases": len(results),
        "failed_cases": failed,
    }


# ---------------------------------------------------------------------------
# Artifact / host resolution and preflight
# ---------------------------------------------------------------------------
_HOST_CACHE: dict[str, bool] = {}


def host_has_linux_shell(path: Path) -> bool:
    key = str(path)
    if key in _HOST_CACHE:
        return _HOST_CACHE[key]
    ok = False
    if path.is_file() and os.access(path, os.X_OK):
        try:
            res = subprocess.run([str(path), "--help"],
                                 stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, timeout=10)
            text = (res.stdout or "") + (res.stderr or "")
            ok = res.returncode == 0 and all(flag in text for flag in DEFAULT_HOST_FLAGS)
        except (OSError, subprocess.TimeoutExpired):
            ok = False
    _HOST_CACHE[key] = ok
    return ok


def find_host(override: str | None = None) -> tuple[Path | None, str | None]:
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override).expanduser())
    else:
        env = os.environ.get("DADAO_TSI_HOST")
        if env:
            candidates.append(Path(env).expanduser())
        candidates.append(DEFAULT_HOST)
    tried = []
    for cand in candidates:
        tried.append(str(cand))
        if host_has_linux_shell(cand):
            return cand, None
    return None, (
        "no dadao_tsi_host with --linux-kernel/--linux-initramfs/--semihost-vast/"
        "--semihost-interactive (tried: " + ", ".join(tried) +
        "; run `HOST_BUILD_DIR=.work/build/host hdl/host/build.sh` or pass --host)")


def resolve_host(override: str | None = None) -> Path:
    path, err = find_host(override)
    if path is None:
        raise SetupError(err or "host tool not found")
    return path


def _discover_artifact(kind: str, filename: str, expected_md5: str | None,
                       search_root: Path) -> tuple[Path | None, str | None]:
    if expected_md5 is None:
        return None, None
    sub = "bit" if kind == "bit" else "image"
    for cand in sorted(search_root.glob(f"*/{sub}/{filename}")):
        if not cand.is_file():
            continue
        try:
            actual = md5(cand.read_bytes())
        except OSError:
            continue
        if actual == expected_md5:
            return cand, actual
    return None, None


def resolve_artifacts(core: str, *, bit: str | None = None,
                      image: str | None = None,
                      initramfs: str | None = None,
                      expect_bit_md5: str | None = None,
                      expect_image_md5: str | None = None,
                      expect_initramfs_md5: str | None = None,
                      search_root: Path | None = None) -> dict:
    if core not in PROFILES:
        raise SetupError(f"unknown core {core!r} (known: {', '.join(PROFILES)})")
    profile = PROFILES[core]
    root = search_root or (REPO / ".work" / "evidence")
    specs = (
        ("bit", bit, expect_bit_md5, profile["bit_md5"], profile["bit_name"]),
        ("image", image, expect_image_md5, profile["image_md5"],
         profile["image_name"]),
        ("initramfs", initramfs, expect_initramfs_md5,
         profile["initramfs_md5"], profile["initramfs_name"]),
    )
    out: dict = {"core": core, "artifacts": {}}
    for kind, override, exp_override, exp_profile, filename in specs:
        expected = exp_override if exp_override is not None else exp_profile
        entry = {
            "kind": kind,
            "filename": filename,
            "path": None,
            "actual_md5": None,
            "expected_md5": expected,
            "source": "missing",
        }
        if override:
            p = Path(override).expanduser()
            entry["source"] = "override"
            if p.is_file():
                entry["path"] = p
                entry["actual_md5"] = md5(p.read_bytes())
            else:
                entry["missing_path"] = str(p)
        elif expected is not None:
            found, actual = _discover_artifact(kind, filename, expected, root)
            if found is not None:
                entry["path"] = found
                entry["actual_md5"] = actual
                entry["source"] = "discovered"
        else:
            entry["source"] = "unbound"
        out["artifacts"][kind] = entry
    return out


def _artifact_problems(artifacts: dict) -> list[str]:
    core = artifacts["core"]
    problems: list[str] = []
    for kind in ("bit", "image", "initramfs"):
        e = artifacts["artifacts"][kind]
        if e["path"] is None:
            if e.get("missing_path"):
                problems.append(f"{kind}: file not found: {e['missing_path']}")
            elif e["expected_md5"] is None:
                problems.append(
                    f"{kind}: no artifact and no md5 pin for core {core} "
                    f"(pass --{kind} <path> --expect-{kind}-md5 <md5>)")
            else:
                problems.append(
                    f"{kind}: no file in .work/evidence/* matching pinned md5 "
                    f"{e['expected_md5']} ({e['filename']}); pass --{kind} <path>")
            continue
        if e["expected_md5"] is None:
            problems.append(
                f"{kind}: md5 pin missing for core {core}; "
                f"pass --expect-{kind}-md5 <md5>")
        elif e["actual_md5"] != e["expected_md5"]:
            problems.append(
                f"{kind}: md5 {e['actual_md5']} != expected "
                f"{e['expected_md5']}")
    return problems


def validate_initramfs_with_host(host: Path, cpio: Path,
                                 work_dir: Path | None = None) -> tuple[bool, str]:
    """Run the real host loader's newc validation on a mock transport.

    A 4-byte raw kernel skips the kernel ELF path; the initramfs is still
    parsed by the production `validate_initramfs` before any write.  The mock
    regions only cover the kernel/boot-info/initramfs addresses.
    """
    tmp_parent = str(work_dir) if work_dir else None
    if tmp_parent:
        Path(tmp_parent).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="linux-initramfs-preflight-",
                                     dir=tmp_parent) as td:
        td_path = Path(td)
        kernel = td_path / "kernel-probe.bin"
        kernel.write_bytes(b"RAW!")
        mock = td_path / "mock.bin"
        size = max(cpio.stat().st_size, 1)
        cmd = [
            str(host),
            f"--transport=mock:{mock}",
            "--mock-region=0x100000:0x1000:0",
            "--mock-region=0x10000:0x10000:0x1000",
            f"--mock-region=0x4000000:{size}:0x11000",
            "--profile=vast", "--window=ddr",
            f"--linux-kernel={kernel}",
            f"--linux-initramfs={cpio}",
            "--linux-no-release",
        ]
        try:
            res = subprocess.run(cmd, stdin=subprocess.DEVNULL,
                                 capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return False, f"host validation failed to run: {exc}"
        if res.returncode == 0:
            return True, "host loader accepted the newc archive"
        err = (res.stderr or "").strip().splitlines()
        tail = err[-1] if err else (res.stdout or "").strip()
        return False, f"host rc={res.returncode}: {tail}"


def preflight(artifacts: dict, suite: Suite | None, host: Path | None,
              program_tcl: Path | None, work_dir: Path | None = None,
              *, check_initramfs: bool = True) -> dict:
    checks: list[dict] = []
    problems: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            problems.append(name + (f": {detail}" if detail else ""))

    art_problems = _artifact_problems(artifacts)
    check("artifact paths and md5 binding", not art_problems,
          "; ".join(art_problems))
    if suite is not None:
        check("command suite parsed", bool(suite.cases),
              f"{len(suite.cases)} case(s)")
    if host is None:
        check("host tool present with Linux/semihost flags", False,
              "no suitable dadao_tsi_host")
    else:
        check("host tool present with Linux/semihost flags", True, str(host))
    if program_tcl is None or not Path(program_tcl).is_file():
        check("program.tcl present", False, str(program_tcl))
    else:
        check("program.tcl present", True, str(program_tcl))
    if check_initramfs and not art_problems:
        cpio = artifacts["artifacts"]["initramfs"]["path"]
        if host is not None and cpio is not None:
            ok, detail = validate_initramfs_with_host(host, Path(cpio),
                                                      work_dir)
            check("initramfs accepted by host loader (newc/mock)", ok, detail)
        else:
            check("initramfs accepted by host loader (newc/mock)", False,
                  "host or initramfs missing")
    status = "PASS" if not problems else "FAIL"
    return {"status": status, "checks": checks, "problems": problems}


# ---------------------------------------------------------------------------
# Board execution
# ---------------------------------------------------------------------------
def next_attempt_dir(remote: str, prefix: str, attempt: int | None = None) -> str:
    today = date.today().isoformat()
    if attempt is None:
        res = subprocess.run(
            ["ssh", remote, 'ls -1 "$HOME"/fpga 2>/dev/null'],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        pat = re.compile(rf"^{re.escape(prefix)}-(\d+)-{re.escape(today)}$")
        used = []
        for line in (res.stdout or b"").decode("utf-8", "replace").splitlines():
            m = pat.match(line.strip())
            if m:
                used.append(int(m.group(1)))
        attempt = max(used, default=0) + 1
    return f"~/fpga/{prefix}-{attempt}-{today}"


def _desync_text(stderr: bytes) -> bool:
    text = (stderr or b"").decode("utf-8", "replace")
    return any(marker in text for marker in TRANSPORT_MARKERS)


def _stage_and_program(args, board, artifacts: dict, extra_files, *, program: bool,
                       tag: str, max_reburn: int = 3) -> tuple[float | None, str]:
    bvl.stage_common(board, args, extra_files)
    remote_bit = board._remote_md5(args.bit_name)
    if remote_bit != artifacts["artifacts"]["bit"]["actual_md5"]:
        raise SetupError(
            f"staged bit md5 mismatch: remote={remote_bit!r} "
            f"local={artifacts['artifacts']['bit']['actual_md5']!r}")
    if not program:
        return None, "skipped (--no-program)"
    events = []
    for attempt in range(1, max_reburn + 1):
        try:
            return bvl.program_and_settle(board, args, f"{tag}-{attempt}"), ""
        except DesyncError as exc:
            events.append(f"attempt {attempt}: {exc}")
            try:
                board.drain_tty(args.tty, args.baud)
            except Exception:
                pass
            if attempt == max_reburn:
                raise DesyncError(
                    f"program/settle failed after {max_reburn} attempts: "
                    + "; ".join(events)) from exc
    return None, ""


def _artifacts_paths(artifacts: dict) -> dict[str, Path]:
    return {k: artifacts["artifacts"][k]["path"]
            for k in ("bit", "image", "initramfs")}


def run_script_on_board(args, board, artifacts: dict, suite: Suite,
                        *, max_reburn: int | None = None) -> dict:
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    script_path = work / "script.generated.sh"
    script_path.write_text(build_script(suite), encoding="utf-8")
    paths = _artifacts_paths(artifacts)
    extra = [
        (str(paths["image"]), "vmlinux"),
        (str(paths["initramfs"]), "initramfs.cpio"),
        (str(script_path), "input.txt"),
    ]
    marker, prompt = bboot.init_contract()
    prompt_text = prompt.decode("utf-8", "replace")
    limit = max_reburn if max_reburn is not None else args.max_reburn
    rec: dict = {
        "mode": "script",
        "core": artifacts["core"],
        "suite": str(suite.path),
        "remote": getattr(args, "remote", None),
        "board_dir": getattr(args, "board_dir", None),
        "attempts": 0,
        "desync_events": [],
        "settle_ms": None,
        "problems": [],
    }
    last_stdout = b""
    last_stderr = b""

    def add_problem(msg: str) -> None:
        rec["problems"].append(msg)

    with board_lock(board):
        for attempt in range(1, limit + 1):
            rec["attempts"] = attempt
            try:
                settle_ms, _ = _stage_and_program(
                    args, board, artifacts, extra,
                    program=not getattr(args, "no_program", False),
                    tag="script", max_reburn=1)
                rec["settle_ms"] = settle_ms
                remote_bit = board._remote_md5(args.bit_name)
                rec["remote_bit_md5"] = remote_bit
                cmd = bboot.cmd_string(
                    bboot.host_command(args, interactive=False,
                                       script_name="input.txt"))
                t0 = time.monotonic()
                res = board.run_timed(cmd, args.proc_timeout_s)
                rec["wall_s"] = round(time.monotonic() - t0, 2)
                stdout = res.stdout or b""
                stderr = res.stderr or b""
                last_stdout, last_stderr = stdout, stderr
                if _desync_text(stderr):
                    rec["desync_events"].append(
                        f"attempt {attempt}: transport error in host stderr")
                    if attempt < limit:
                        board.drain_tty(args.tty, args.baud)
                        continue
                    rec["status"] = "DESYNC"
                    add_problem("transport DESYNC on every attempt")
                    break
                text = stdout.decode("utf-8", "replace")
                verdict = judge_script(suite, text, res.returncode, prompt_text)
                rec["guest_exit"] = res.returncode
                rec["verdict"] = verdict
                rec["host_rc"] = res.returncode
                rec["bit_md5"] = artifacts["artifacts"]["bit"]["actual_md5"]
                rec["expect_bit_md5"] = artifacts["artifacts"]["bit"]["expected_md5"]
                rec["image_md5"] = artifacts["artifacts"]["image"]["actual_md5"]
                rec["initramfs_md5"] = artifacts["artifacts"]["initramfs"]["actual_md5"]
                rec["host_md5"] = md5(Path(args.host).read_bytes())
                timings = bboot.load_timings(stderr.decode("utf-8", "replace"))
                rec.update(timings)
                rec.update({
                    "bit_locally_bound": (
                        artifacts["artifacts"]["bit"]["actual_md5"] ==
                        artifacts["artifacts"]["bit"]["expected_md5"]),
                    "remote_bit_md5_matches": (
                        remote_bit == artifacts["artifacts"]["bit"]["actual_md5"]),
                })
                for problem in verdict["problems"]:
                    add_problem(problem)
                if remote_bit != artifacts["artifacts"]["bit"]["actual_md5"]:
                    add_problem("remote bit md5 differs from local bit")
                for token in (b"Run /init as init process", marker, prompt):
                    if token not in stdout:
                        add_problem(f"stdout missing {token!r}")
                if not any(ln.startswith(prompt_text)
                           for ln in text.replace("\r", "").split("\n")):
                    add_problem("guest shell prompt missing from stdout")
                if re.search(r"(Kernel panic|\bOops\b|^BUG:|Call Trace)", text,
                             re.MULTILINE):
                    add_problem("kernel panic/oops marker in stdout")
                if timings.get("kernel_size") is None:
                    add_problem("host stderr missing linux load kernel size")
                if timings.get("initramfs_size") != paths["initramfs"].stat().st_size:
                    add_problem("host load initramfs_size differs from cpio size")
                if not (timings.get("kernel_write_s", 0) > 0 and
                        timings.get("initramfs_write_s", 0) > 0):
                    add_problem("load write timings missing from host stderr")
                if not (args.min_load_s <= timings.get("total_write_s", 0.0)
                        <= args.max_load_s):
                    add_problem(
                        f"total write {timings.get('total_write_s')} s outside "
                        f"[{args.min_load_s}, {args.max_load_s}] s")
                rec["status"] = "PASS" if not rec["problems"] else "FAIL"
                break
            except RemoteTimeout as exc:
                last_stdout = exc.stdout or b""
                last_stderr = exc.stderr or b""
                rec["status"] = "TIMEOUT"
                add_problem(f"guest session timed out: {exc}")
                break
            except DesyncError as exc:
                rec["desync_events"].append(f"attempt {attempt}: {exc}")
                try:
                    board.drain_tty(args.tty, args.baud)
                except Exception:
                    pass
                if attempt == limit:
                    rec["status"] = "DESYNC"
                    add_problem(f"transport DESYNC: {exc}")
                    break
        if "status" not in rec:
            rec["status"] = "FAIL"
    (work / "host.out").write_bytes(last_stdout)
    (work / "host.err").write_bytes(last_stderr)
    return rec


def interactive_ssh(board, args, *, program: bool, tag: str = "interactive",
                    max_reburn: int = 3) -> int:
    if not sys.stdin.isatty():
        raise SetupError(
            "interactive mode needs a terminal on stdin; run from a real tty "
            "or wrap with a pty/script helper (use --mode script for fixed runs)")
    artifacts = getattr(args, "_artifacts", None)
    if artifacts is None:
        raise SetupError("interactive_ssh: missing resolved artifacts")
    paths = _artifacts_paths(artifacts)
    extra = [
        (str(paths["image"]), "vmlinux"),
        (str(paths["initramfs"]), "initramfs.cpio"),
    ]
    with board_lock(board):
        settle_ms, detail = _stage_and_program(
            args, board, artifacts, extra, program=program, tag=tag,
            max_reburn=max_reburn)
        print(f"fpga_linux: settle_ms="
              f"{settle_ms if settle_ms is not None else 'n/a'} "
              f"program={detail or 'ok'}", file=sys.stderr, flush=True)
        host_cmd = bboot.host_command(args, interactive=True, script_name=None)
        remote_cmd = (f"{board._cd} && timeout {args.proc_timeout_s}s "
                      f"{bboot.cmd_string(host_cmd)}")
        print("fpga_linux: entering guest /bin/sh (busybox config.min: line "
              "input/output only, no line editing/job control); "
              "type `exit N` to return the guest exit code",
              file=sys.stderr, flush=True)
        rc = subprocess.call(["ssh", "-tt", board.remote, remote_cmd])
    if rc == 124:
        print(f"fpga_linux: session timed out after {args.proc_timeout_s}s",
              file=sys.stderr)
    return rc


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------
SELFTEST_FIXTURE = """Linux version 7.2.10 (selftest)
Run /init as init process
DADAO initramfs: /init -> busybox sh
dadao# printf '%s%s\\n' '@@B' 'EGIN echo-basic'
@@BEGIN echo-basic
dadao# echo DADAO-LINUX-ECHO-OK
DADAO-LINUX-ECHO-OK
dadao# __rc=$?
dadao# printf '%s%s\\n' '@@E' "ND rc=$__rc"
@@END rc=0
@@BEGIN ls-bin
busybox
sh
ls
cp
mv
mkdir
rm
grep
mount
df
ps
stty
test
@@END rc=0
@@BEGIN cat-proc-mounts
proc /proc proc rw,relatime 0 0
sysfs /sys sysfs rw,relatime 0 0
tmpfs /tmp tmpfs rw,relatime 0 0
devtmpfs /dev devtmpfs rw,relatime 0 0
@@END rc=0
@@BEGIN grep-match
beta
@@END rc=0
@@BEGIN grep-miss
@@END rc=1
@@BEGIN mkdir-tmp
@@END rc=0
@@BEGIN cp-tmp
payload-cp
@@END rc=0
@@BEGIN mv-tmp
payload-cp
@@END rc=0
@@BEGIN ls-tmp
a
c
@@END rc=0
@@BEGIN rm-tmp
RM-A-GONE
@@END rc=0
@@BEGIN tmpfs-write
tmpfs-ok
@@END rc=0
@@BEGIN mount
proc on /proc type proc (rw,relatime)
sysfs on /sys type sysfs (rw,relatime)
tmpfs on /tmp type tmpfs (rw,relatime)
devtmpfs on /dev type devtmpfs (rw,relatime)
@@END rc=0
@@BEGIN df
Filesystem 1K-blocks Used Available Use% Mounted on
tmpfs 16384 4 16380 0% /tmp
devtmpfs 1024 0 1024 0% /dev
@@END rc=0
@@BEGIN ps
  PID USER     TIME COMMAND
    1 root      0:00 /bin/sh
  123 root      0:00 ps
@@END rc=0
@@BEGIN busybox-list
ash
cp
df
echo
false
grep
ls
mkdir
mount
mv
ps
rm
sh
stty
test
tr
wc
@@END rc=0
@@BEGIN busybox-count
425
@@END rc=0
@@BEGIN false-status
@@END rc=1
@@BEGIN child-exit-status
@@END rc=3
@@BEGIN cleanup
@@END rc=0
@@BEGIN exit-status
"""


class FakeBoard:
    def __init__(self, stdout: str, rc: int, stderr: str = ""):
        self.stdout = stdout
        self.rc = rc
        self.stderr = stderr
        self.staged: dict[str, Path] = {}
        self.calls: list[str] = []

    def lock(self):
        return contextlib.nullcontext()

    def make_dir(self) -> None:
        self.calls.append("make_dir")

    def stage(self, local, name: str, *, check_window: bool = False) -> None:
        self.staged[name] = Path(local)

    def _remote_md5(self, name: str) -> str:
        p = self.staged.get(name)
        return md5(p.read_bytes()) if p and p.is_file() else ""

    def reburn(self, vivado_lab, tcl, bit, tag) -> str:
        self.calls.append(f"reburn:{tag}")
        return f"program-{tag}.log"

    def settle(self, host, tty, baud, timeout_ms, settle_timeout_ms=120000,
               settle_interval_ms=20, profile="tiny", window=None) -> float:
        self.calls.append("settle")
        return 12.5

    def drain_tty(self, tty: str, baud: int) -> None:
        self.calls.append("drain")

    def run_timed(self, cmd: str, seconds: int):
        self.calls.append("run_timed")
        return subprocess.CompletedProcess(
            args=cmd, returncode=self.rc,
            stdout=self.stdout.encode(), stderr=self.stderr.encode())


def _selftest_fake_host(directory: Path) -> Path:
    path = directory / "fake-host"
    path.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "args = sys.argv[1:]\n"
        "if '--help' in args:\n"
        "    print('--linux-kernel= --linux-initramfs= --semihost-vast "
        "--semihost-interactive')\n"
        "    raise SystemExit(0)\n"
        "for a in args:\n"
        "    if a.startswith('--linux-initramfs='):\n"
        "        data = open(a.split('=', 1)[1], 'rb').read()\n"
        "        if b'TRAILER!!!' not in data:\n"
        "            print('dadao_tsi_host: ERROR: INITRAMFS-FORMAT: bad cpio', "
        "file=sys.stderr)\n"
        "            raise SystemExit(2)\n"
        "raise SystemExit(0)\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def selftest(suite_path: str | os.PathLike) -> int:
    checks: list[tuple[str, bool, str]] = []

    def expect(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}"
              + (f"  [{detail}]" if detail else ""))

    suite = load_suite(suite_path)
    expect("suite parses and has a terminal exit case",
           len(suite.cases) >= 10 and suite.cases[-1].guest_exit == 7,
           f"cases={len(suite.cases)}")
    script = build_script(suite)
    expect("generated script ends with guest exit command",
           script.rstrip().endswith("exit 7"))
    verdict = judge_script(suite, SELFTEST_FIXTURE, 7, "dadao# ")
    expect("default suite passes the fixed fake transcript",
           verdict["status"] == "PASS" and not verdict["problems"],
           f"cases={verdict['checked_cases']} failed={verdict['failed_cases']}")

    bad_suite = Suite(path=suite.path, cases=[
        dataclasses.replace(c) for c in suite.cases])
    for c in bad_suite.cases:
        if c.name == "echo-basic":
            c.expect = ["TAMPERED-OUTPUT"]
    v_bad_out = judge_script(bad_suite, SELFTEST_FIXTURE, 7, "dadao# ")
    expect("tampered expected output fails the verdict",
           v_bad_out["status"] == "FAIL", "; ".join(v_bad_out["problems"][:1]))
    bad_exit_suite = Suite(path=suite.path, cases=[
        dataclasses.replace(c) for c in suite.cases])
    for c in bad_exit_suite.cases:
        if c.name == "exit-status":
            c.guest_exit = 8
    v_bad_exit = judge_script(bad_exit_suite, SELFTEST_FIXTURE, 7, "dadao# ")
    expect("tampered expected guest exit fails the verdict",
           v_bad_exit["status"] == "FAIL",
           "; ".join(v_bad_exit["problems"][:1]))
    v_rc = judge_script(suite, SELFTEST_FIXTURE, 8, "dadao# ")
    expect("actual guest exit mismatch fails the verdict",
           v_rc["status"] == "FAIL")
    v_missing = judge_script(suite, SELFTEST_FIXTURE.replace(
        "@@BEGIN grep-match\nbeta\n", "@@BEGIN grep-match\n"),
        7, "dadao# ")
    expect("missing expected output fails the verdict",
           v_missing["status"] == "FAIL")

    with tempfile.TemporaryDirectory(prefix="board-linux-selftest-") as td:
        tmp = Path(td)
        bit = tmp / "bit.bin"
        image = tmp / "vmlinux"
        cpio = tmp / "initramfs.cpio"
        tcl = tmp / "program.tcl"
        host = _selftest_fake_host(tmp)
        bit.write_bytes(b"BIT-BYTES")
        image.write_bytes(b"IMG-BYTES")
        cpio.write_bytes(b"070701" + b"TRAILER!!!" + b"\0" * 4)
        tcl.write_text("# selftest tcl\n", encoding="utf-8")

        art = resolve_artifacts(
            "wuming", bit=str(bit), image=str(image), initramfs=str(cpio),
            expect_bit_md5=md5(bit.read_bytes()),
            expect_image_md5=md5(image.read_bytes()),
            expect_initramfs_md5=md5(cpio.read_bytes()))
        pf = preflight(art, suite, host, tcl, tmp)
        expect("preflight passes good artifacts and fake host",
               pf["status"] == "PASS", "; ".join(pf["problems"][:1]))

        bad_bit = tmp / "bad-bit.bin"
        bad_bit.write_bytes(b"BIT-BYTES-X")
        art_bad_bit = resolve_artifacts(
            "wuming", bit=str(bad_bit), image=str(image), initramfs=str(cpio),
            expect_bit_md5=md5(bit.read_bytes()),
            expect_image_md5=md5(image.read_bytes()),
            expect_initramfs_md5=md5(cpio.read_bytes()))
        pf_bit = preflight(art_bad_bit, suite, host, tcl, tmp)
        expect("bit md5 mismatch fails preflight",
               pf_bit["status"] == "FAIL" and
               any("bit: md5" in p for p in pf_bit["problems"]),
               "; ".join(pf_bit["problems"][:1]))
        expect("wuqing profile pins its own Vast Linux bit",
               isinstance(PROFILES["wuqing"]["bit_md5"], str) and
               bool(re.fullmatch(r"[0-9a-f]{32}",
                                 PROFILES["wuqing"]["bit_md5"])) and
               PROFILES["wuqing"]["bit_md5"] !=
               PROFILES["wuming"]["bit_md5"],
               str(PROFILES["wuqing"]["bit_md5"]))
        saved_wq_pin = PROFILES["wuqing"]["bit_md5"]
        search = tmp / "evidence"
        wq_dir = search / "wuqing-005"
        wq_bit = wq_dir / "bit" / PROFILES["wuqing"]["bit_name"]
        wq_img = wq_dir / "image" / PROFILES["wuqing"]["image_name"]
        wq_cpio = wq_dir / "image" / PROFILES["wuqing"]["initramfs_name"]
        foreign = (search / "wuming-003" / "bit" /
                   PROFILES["wuqing"]["bit_name"])
        for path, data in ((wq_bit, b"WUQING-BIT-BYTES"),
                           (wq_img, image.read_bytes()),
                           (wq_cpio, cpio.read_bytes()),
                           (foreign, b"WUMING-BIT-BYTES")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        try:
            PROFILES["wuqing"]["bit_md5"] = md5(wq_bit.read_bytes())
            art_disc = resolve_artifacts(
                "wuqing",
                expect_image_md5=md5(image.read_bytes()),
                expect_initramfs_md5=md5(cpio.read_bytes()),
                search_root=search)
            expect("wuqing discovery picks the pinned bit, not a foreign bit",
                   art_disc["artifacts"]["bit"]["path"] == wq_bit and
                   not _artifact_problems(art_disc),
                   str(art_disc["artifacts"]["bit"]["path"]))
            PROFILES["wuqing"]["bit_md5"] = md5(b"OTHER-PIN")
            art_rej = resolve_artifacts(
                "wuqing",
                expect_image_md5=md5(image.read_bytes()),
                expect_initramfs_md5=md5(cpio.read_bytes()),
                search_root=search)
            expect("wuqing discovery rejects bits not matching the pin",
                   art_rej["artifacts"]["bit"]["path"] is None and
                   any("matching pinned md5" in p
                       for p in _artifact_problems(art_rej)),
                   "; ".join(_artifact_problems(art_rej)[:1]))
            PROFILES["wuqing"]["bit_md5"] = None
            art_unpinned = resolve_artifacts(
                "wuqing", bit=str(bit), image=str(image), initramfs=str(cpio),
                expect_bit_md5=None,
                expect_image_md5=md5(image.read_bytes()),
                expect_initramfs_md5=md5(cpio.read_bytes()))
            pf_unpinned = preflight(art_unpinned, suite, host, tcl, tmp)
            expect("missing bit md5 pin fails preflight",
                   pf_unpinned["status"] == "FAIL" and
                   any("md5 pin missing" in p for p in pf_unpinned["problems"]),
                   "; ".join(pf_unpinned["problems"][:1]))
            wuqing_unbound = resolve_artifacts("wuqing", search_root=search)
            expect("unbound wuqing bit reports a clear missing error",
                   wuqing_unbound["artifacts"]["bit"]["path"] is None and
                   any("no artifact and no md5 pin" in p
                       for p in _artifact_problems(wuqing_unbound)),
                   "; ".join(_artifact_problems(wuqing_unbound)[:1]))
        finally:
            PROFILES["wuqing"]["bit_md5"] = saved_wq_pin
        bad_cpio = tmp / "bad.cpio"
        bad_cpio.write_bytes(b"070701truncated")
        art_bad_cpio = resolve_artifacts(
            "wuming", bit=str(bit), image=str(image), initramfs=str(bad_cpio),
            expect_bit_md5=md5(bit.read_bytes()),
            expect_image_md5=md5(image.read_bytes()),
            expect_initramfs_md5=md5(bad_cpio.read_bytes()))
        pf_cpio = preflight(art_bad_cpio, suite, host, tcl, tmp)
        expect("bad initramfs fails host newc validation in preflight",
               pf_cpio["status"] == "FAIL" and
               any("INITRAMFS-FORMAT" in p for p in pf_cpio["problems"]),
               "; ".join(pf_cpio["problems"][:2]))
        missing = resolve_artifacts(
            "wuming", bit=str(tmp / "nope.bin"), image=str(image),
            initramfs=str(cpio),
            expect_bit_md5=md5(bit.read_bytes()),
            expect_image_md5=md5(image.read_bytes()),
            expect_initramfs_md5=md5(cpio.read_bytes()))
        pf_missing = preflight(missing, suite, host, tcl, tmp)
        expect("missing artifact file fails preflight",
               pf_missing["status"] == "FAIL" and
               any("file not found" in p for p in pf_missing["problems"]),
               "; ".join(pf_missing["problems"][:1]))

        fake_args = argparse.Namespace(
            mode="script", core="wuming", bit=str(bit),
            bit_name="top_genesys2_vast_50mhz.bit", image=str(image),
            initramfs=str(cpio), host=str(host), program_tcl=str(tcl),
            vivado_lab=DEFAULT_VIVADO_LAB, work_dir=str(tmp / "work"),
            tty="/dev/ttyUSB0", baud=115200, uart_timeout_ms=10000,
            settle_timeout_ms=120000, settle_interval_ms=20,
            proc_timeout_s=120, max_reburn=3,
            min_load_s=0.0, max_load_s=1e9, no_program=False,
            host_remote="./fake-host")
        fake_stderr = (
            "dadao_tsi_host: kernel[0] wrote 10 bytes at 0x100000 in 1.00 s\n"
            "dadao_tsi_host: initramfs wrote 20 bytes at 0x4000000 in 2.00 s\n"
            "dadao_tsi_host: bootinfo-page zeroed 40 bytes at 0x10000 in 0.50 s\n"
            "dadao_tsi_host: linux load wrote kernel_size=100 "
            f"initramfs_size={cpio.stat().st_size} bootinfo at PA 0x10000\n")
        board = FakeBoard(SELFTEST_FIXTURE, 7, fake_stderr)
        rec = run_script_on_board(fake_args, board, art, suite)
        expect("fake board script flow passes",
               rec["status"] == "PASS" and rec["guest_exit"] == 7 and
               rec["attempts"] == 1 and "settle" in board.calls,
               f"status={rec['status']} attempts={rec['attempts']}")

        board_bad = FakeBoard(SELFTEST_FIXTURE, 8, fake_stderr)
        rec_bad = run_script_on_board(fake_args, board_bad, art, suite)
        expect("fake board wrong guest exit fails",
               rec_bad["status"] == "FAIL" and
               any("guest exit" in p for p in rec_bad["problems"]))

        class FlakyBoard(FakeBoard):
            def __init__(self, failures: int, *a, **kw):
                super().__init__(*a, **kw)
                self.left = failures

            def run_timed(self, cmd: str, seconds: int):
                self.calls.append("run_timed")
                if self.left > 0:
                    self.left -= 1
                    raise DesyncError("transport lost frame sync")
                return subprocess.CompletedProcess(
                    args=cmd, returncode=7,
                    stdout=SELFTEST_FIXTURE.encode(),
                    stderr=fake_stderr.encode())

        rec_retry = run_script_on_board(
            fake_args, FlakyBoard(1, SELFTEST_FIXTURE, 7, fake_stderr),
            art, suite)
        expect("desync retry recovers on the next attempt",
               rec_retry["status"] == "PASS" and rec_retry["attempts"] == 2 and
               len(rec_retry["desync_events"]) == 1,
               f"status={rec_retry['status']} attempts={rec_retry['attempts']}")
        rec_desync = run_script_on_board(
            fake_args, FlakyBoard(99, SELFTEST_FIXTURE, 7, fake_stderr),
            art, suite)
        expect("desync stops at max attempts and reports DESYNC",
               rec_desync["status"] == "DESYNC" and
               rec_desync["attempts"] == fake_args.max_reburn,
               f"status={rec_desync['status']} attempts={rec_desync['attempts']}")

        class TimeoutBoard(FakeBoard):
            def run_timed(self, cmd: str, seconds: int):
                raise RemoteTimeout("guest did not finish", b"", b"")

        rec_to = run_script_on_board(
            fake_args, TimeoutBoard(SELFTEST_FIXTURE, 7, fake_stderr),
            art, suite)
        expect("remote timeout is classified TIMEOUT",
               rec_to["status"] == "TIMEOUT", f"status={rec_to['status']}")

        class DesyncStderrBoard(FakeBoard):
            def __init__(self, *a, **kw):
                super().__init__(*a, **kw)
                self.first = True

            def run_timed(self, cmd: str, seconds: int):
                self.calls.append("run_timed")
                if self.first:
                    self.first = False
                    return subprocess.CompletedProcess(
                        args=cmd, returncode=4, stdout=b"",
                        stderr=b"DESYNC: bad frame\n")
                return super().run_timed(cmd, seconds)

        rec_stderr = run_script_on_board(
            fake_args, DesyncStderrBoard(SELFTEST_FIXTURE, 7, fake_stderr),
            art, suite)
        expect("host stderr DESYNC marker retries and passes",
               rec_stderr["status"] == "PASS" and
               rec_stderr["attempts"] == 2,
               f"status={rec_stderr['status']} attempts={rec_stderr['attempts']}")

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"board_linux_run selftest: {passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _make_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true",
                    help="fake-board/fake-host checks, no hardware")
    ap.add_argument("--preflight", action="store_true",
                    help="validate artifacts/suite/host only, no board access")
    ap.add_argument("--mode", choices=("script", "interactive"),
                    default="script")
    ap.add_argument("--core", choices=tuple(PROFILES), default="wuming")
    ap.add_argument("--suite", default=str(SUITE_DEFAULT))
    ap.add_argument("--bit", default=None)
    ap.add_argument("--bit-name", default=None)
    ap.add_argument("--image", default=None)
    ap.add_argument("--initramfs", default=None)
    ap.add_argument("--expect-bit-md5", default=None)
    ap.add_argument("--expect-image-md5", default=None)
    ap.add_argument("--expect-initramfs-md5", default=None)
    ap.add_argument("--host", default=None)
    ap.add_argument("--program-tcl", default=str(DEFAULT_PROGRAM_TCL))
    ap.add_argument("--vivado-lab", default=DEFAULT_VIVADO_LAB)
    ap.add_argument("--remote", default="fire")
    ap.add_argument("--board-dir", default=None)
    ap.add_argument("--attempt", type=int, default=None)
    ap.add_argument("--tty", default="/dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--uart-timeout-ms", type=int, default=10000)
    ap.add_argument("--settle-timeout-ms", type=int, default=120000)
    ap.add_argument("--settle-interval-ms", type=int, default=20)
    ap.add_argument("--proc-timeout-s", type=int, default=None)
    ap.add_argument("--max-reburn", type=int, default=3)
    ap.add_argument("--min-load-s", type=float, default=360.0)
    ap.add_argument("--max-load-s", type=float, default=1500.0)
    ap.add_argument("--work-dir", default="/tmp/opencode/board-linux-run")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--no-program", action="store_true")
    ap.add_argument("--lock-timeout", type=float, default=900.0)
    return ap


def _print_preflight(pf: dict) -> None:
    for chk in pf["checks"]:
        print(f"  [{'PASS' if chk['ok'] else 'FAIL'}] {chk['name']}"
              + (f" | {chk['detail']}" if chk["detail"] else ""))
    print(f"preflight: {pf['status']}")


def main(argv: list[str] | None = None) -> int:
    args = _make_parser().parse_args(argv)
    if args.selftest:
        try:
            return selftest(args.suite)
        except SetupError as exc:
            print(f"board_linux_run: SETUP ERROR: {exc}", file=sys.stderr)
            return 2
    if args.proc_timeout_s is None:
        args.proc_timeout_s = 7200 if args.mode == "interactive" else 3600
    try:
        suite = None
        if args.mode == "script" or args.preflight:
            suite = load_suite(args.suite)
        artifacts = resolve_artifacts(
            args.core, bit=args.bit, image=args.image,
            initramfs=args.initramfs,
            expect_bit_md5=args.expect_bit_md5,
            expect_image_md5=args.expect_image_md5,
            expect_initramfs_md5=args.expect_initramfs_md5)
        profile = PROFILES[args.core]
        args.bit_name = args.bit_name or profile["bit_name"]
        host, host_err = find_host(args.host)
        program_tcl = Path(args.program_tcl)
        Path(args.work_dir).mkdir(parents=True, exist_ok=True)
        pf = preflight(artifacts, suite, host, program_tcl,
                       Path(args.work_dir))
        if args.preflight:
            _print_preflight(pf)
            rec = {"artifacts": {
                k: {kk: str(vv) if isinstance(vv, Path) else vv
                    for kk, vv in v.items()}
                for k, v in artifacts["artifacts"].items()},
                "preflight": pf}
            if args.json_out:
                Path(args.json_out).write_text(
                    json.dumps(rec, indent=2) + "\n")
            return 0 if pf["status"] == "PASS" else 1
        if pf["status"] != "PASS":
            _print_preflight(pf)
            if host_err:
                print(f"board_linux_run: SETUP ERROR: {host_err}",
                      file=sys.stderr)
            return 1
        if args.board_dir is None:
            prefix = f"fpga-linux-run-{args.core}"
            args.board_dir = next_attempt_dir(args.remote, prefix, args.attempt)
        args.bit = str(artifacts["artifacts"]["bit"]["path"])
        args.host = str(host)
        args.program_tcl = str(program_tcl)
        args.host_remote = "./" + Path(args.host).name
        args._artifacts = artifacts
        board = Board(args.remote, args.board_dir,
                      lock_timeout=args.lock_timeout)
        if args.mode == "script":
            rec = run_script_on_board(args, board, artifacts, suite)
            if args.json_out is None:
                args.json_out = str(Path(args.work_dir) / "board-linux-run.json")
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(
                json.dumps(rec, indent=2) + "\n")
            print(json.dumps(rec, indent=2))
            return 0 if rec["status"] == "PASS" else 1
        rc = interactive_ssh(board, args, program=not args.no_program,
                             tag="interactive", max_reburn=args.max_reburn)
        if args.json_out:
            rec = {"mode": "interactive", "core": args.core,
                   "guest_exit": rc, "bit_md5":
                   artifacts["artifacts"]["bit"]["actual_md5"]}
            Path(args.json_out).write_text(json.dumps(rec, indent=2) + "\n")
        return rc
    except SetupError as exc:
        print(f"board_linux_run: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    except (RemoteTimeout, DesyncError) as exc:
        print(f"board_linux_run: BOARD ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
