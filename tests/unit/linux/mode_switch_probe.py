#!/usr/bin/env python3
"""mode_switch_probe.py — user-return mode switch (m20-linux-009, ISS-m20-086).

The kernel body runs in `cfx_umon` (ADR-0066 D1), but the hardware's
`inner_cfx_code` is a per-hart value that software cannot write: a task that
slept in an S-mode handler (the page-fault channel takes `mmap_read_lock()` and
may sleep) leaves the hart in `cfx_smon`.  The next task that returns to user
then writes the exit intent into `cfx_umon cg5` and finds `escape cfx_umon`
refused with CFXESC *after* the register file is already the user's — the supv
entry can only name it (`dadao: die mode=2 code=0x82`, ISS-m20-110's signature;
the superseded `trap cfx_umon` return put `rc0 = supv` into the same shared
frame and ran the user IP in supv, ISS-m20-086).

The kernel side is case 8 of `mm/k4_stack_selftest.c`: it leaves the hart in
cfx_smon through a legal supv->supv `escape cfx_umon`, enters user mode, and
requires the program to trap back from **user** mode.  The entry record must
say `prev_run_mode = user`.

Case 9 is the same root's second instance (m20-linux-016, ISS-m20-114): a task
that *slept in the S-mode handler* resumes after another task returned to user
and moved the hart back to cfx_umon (through the case-8 path).  Its
`DADAO_TRAP_RESTORE_AND_ESCAPE` must re-establish cfx_smon before
`escape cfx_smon`; without that the resume escapes from cfx_umon and the
continuation never runs.

`--inject` removes the cfx re-establishment from `kernel/trap.S` (backup with
`cp`, restore with `cp` + md5), rebuilds, and requires the failures back:
case 8 gives `dadao: supv entry frame off the kernel stack cause=CFXESC(0x8)`
with the user SP and `die mode=2 code=0x82`; case 9 never reaches
`K4 resume2: path done` (the resume escapes from cfx_umon and faults).  The
restored source rebuilds and runs green again.

Exit status: 0 = every check passed; 1 = a FAIL; 2 = setup (source/build).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[3]
for _p in (str(_REPO), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import k4_stack_probe as k4s          # noqa: E402  (build/boot/console helpers)

TRAP_S = "arch/dadao/kernel/trap.S"
#: The whole re-establishment block of `dadao_umon_enter_user` (first line to
#: the `.Lumon_ctx_ok:` it jumps to).  The revert deletes exactly this.
FIX_START = "\tcfx2rd\tcfx_hart, cg8, rc1, rd20\t/* current cfx (ADR-0065 D5) */"
FIX_END = ".Lumon_ctx_ok:\n"

DIE_110 = "dadao: die mode=2 code=0x82"
OFF_STACK = "dadao: supv entry frame off the kernel stack"
REPORT = "K4 modesw report: prev_mode="


def md5(path: Path) -> str:
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


class Report:
    def __init__(self) -> None:
        self.total = 0
        self.failed: list[str] = []

    def check(self, name: str, expected, actual) -> bool:
        self.total += 1
        ok = expected == actual
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: want={expected!r} "
              f"got={actual!r}", flush=True)
        if not ok:
            self.failed.append(name)
        return ok


def judge_green(rep: Report, rc: int, text: str) -> None:
    rep.check("S8: case 8 reached", 1, text.count("K4 stack: begin case=8"))
    # Construction valid: the probe left the hart in cfx_smon (2) before the
    # return.  Without that the case would not exercise the defect.
    enter = [ln for ln in text.splitlines() if ln.startswith("K4 modesw enter:")]
    rep.check("S8: construction left the hart in cfx_smon", "0x2",
              enter[0].split("cfx=")[1].split()[0] if enter else None)
    # The assertion: the program got back from *user* mode.
    rep.check("S8: entry record says prev_run_mode=user", 1,
              text.count(REPORT + "0x0 "))
    rep.check("S8: kernel's own check line is ok", 1,
              text.count("K4 check modesw-prev-mode-user want=0x0 got=0x0 ok"))
    rep.check("S8: program ended cleanly", 1, text.count("K4 modesw done"))
    rep.check("S8: no named stop", 0, text.count("dadao: die"))
    rep.check("S8: no off-stack entry", 0, text.count(OFF_STACK))
    rep.check("S8: whole boot rc == 0", 0, rc)


def judge_red(rep: Report, rc: int, text: str) -> None:
    # Reverting the fix must reproduce the named stop, not silently pass.
    rep.check("inject: named 110 signature present", 1, text.count(DIE_110))
    rep.check("inject: entry named off the kernel stack", 1,
              text.count(OFF_STACK))
    rep.check("inject: cause is CFXESC", 1,
              text.count("cause=CFXESC(0x8)"))
    rep.check("inject: no modesw report (return did not reach user)", 0,
              text.count(REPORT))
    rep.check("inject: whole boot rc == 0x82", 0x82, rc & 0xff)


def revert(path: Path, scratch: Path) -> tuple[Path, str]:
    backup = scratch / "trap.S.pre"
    shutil.copy2(path, backup)
    digest = md5(path)
    text = path.read_text()
    if text.count(FIX_START) != 1:
        raise SystemExit(f"inject: FIX_START count={text.count(FIX_START)}")
    start = text.index(FIX_START)
    end = text.index(FIX_END, start) + len(FIX_END)
    path.write_text(text[:start] + text[end:])
    if md5(path) == digest:
        raise SystemExit("inject: the revert did not change the file")
    return backup, digest


def restore(path: Path, backup: Path, digest: str) -> None:
    shutil.copy2(backup, path)
    # The kernel build is timestamp driven: the backup's old mtime would let
    # the object from the injected source be reused.
    os.utime(path, None)
    got = md5(path)
    if got != digest:
        raise SystemExit(f"restore: md5 mismatch {got} != {digest}")
    print(f"[PASS] restore {path.name} md5={got}", flush=True)


#: S9 (ISS-m20-114): the restore-path re-establishment, called from
#: `DADAO_TRAP_RESTORE_AND_ESCAPE`.
RESTORE_CFX_CALL = "\tDADAO_RESTORE_CFX \\tag\n"
S9_RESUME = "K4 resume2: A resumed cfx="
S9_PATH = "K4 resume2: path done cfx="
S9_DONE = "K4 resume2 done"


def judge_s9_green(rep: Report, rc: int, text: str) -> None:
    rep.check("S9: case 9 reached", 1, text.count("K4 stack: begin case=9"))
    # Construction valid: the sleeper entered from cfx_smon...
    rep.check("S9: sleeper entered in cfx_smon", 1,
              text.count("K4 resume2: A in smon handler cfx=0x2"))
    # ...the boot task returned to user while the hart was still in smon...
    rep.check("S9: boot task entered user from cfx_smon", 1,
              text.count("K4 resume2: boot enters user cfx=0x2"))
    # ...and the sleeper resumed with the hart already back in cfx_umon.
    rep.check("S9: sleeper resumed with cfx_umon", 1,
              text.count(S9_RESUME + "0x0"))
    rep.check("S9: kernel check line (resume cfx) is ok", 1,
              text.count("K4 check resume2-resume-cfx-umon"))
    rep.check("S9: restore path completed in cfx_umon", 1,
              text.count(S9_PATH + "0x0"))
    rep.check("S9: kernel check line (return cfx) is ok", 1,
              text.count("K4 check resume2-return-cfx-umon want=0x0 got=0x0 ok"))
    rep.check("S9: boot task saw the resumed task", 1,
              text.count("K4 check resume2-a-resumed want=0x2 got=0x2 ok"))
    rep.check("S9: probe ended by name", 1, text.count(S9_DONE))
    rep.check("S9: no named stop", 0, text.count("dadao: die"))
    rep.check("S9: no umon fault", 0, text.count("K4 umon fault"))
    rep.check("S9: whole boot rc == 0", 0, rc)


def judge_s9_red(rep: Report, rc: int, text: str) -> None:
    """Removing the restore-path re-establishment must break the resume."""
    rep.check("inject S9: construction still reached", 1,
              text.count("K4 stack: begin case=9"))
    rep.check("inject S9: the resume did happen with cfx_umon", 1,
              text.count(S9_RESUME + "0x0"))
    # The point of the revert: `escape cfx_smon` runs from cfx_umon, so the
    # frame is never restored at the continuation.
    rep.check("inject S9: restore path did NOT complete", 0,
              text.count(S9_PATH))
    rep.check("inject S9: boot did NOT finish green", 0, text.count(S9_DONE))
    rep.check("inject S9: no clean return-cfx check", 0,
              text.count("K4 check resume2-return-cfx-umon want=0x0 got=0x0 ok"))
    # The bad escape's exit intent resumes at a corrupt address: the resumed
    # task never reaches its continuation, so the S9 handshake never reports
    # its verdict.  The boot's own rc is not asserted here: once the resumed
    # task faults, the engine's response (a signal to that task, the boot task
    # still parked) is not the probe's criterion — the criterion is that the
    # S9 completion lines are absent while the handshake was entered.
    rep.check("inject S9: boot task reached the fault hook", 1,
              text.count("K4 resume2: boot task in umon fault path"))


def revert_s9(path: Path, scratch: Path) -> tuple[Path, str]:
    backup = scratch / "trap.S.s9.pre"
    shutil.copy2(path, backup)
    digest = md5(path)
    text = path.read_text()
    if text.count(RESTORE_CFX_CALL) != 1:
        raise SystemExit(f"inject S9: anchor count={text.count(RESTORE_CFX_CALL)}")
    path.write_text(text.replace(RESTORE_CFX_CALL, "", 1))
    if md5(path) == digest:
        raise SystemExit("inject S9: the revert did not change the file")
    return backup, digest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inject", action="store_true")
    args = ap.parse_args(argv)

    source = Path(k4s.SOURCE)
    trap = source / TRAP_S
    if not trap.is_file():
        print(f"mode_switch_probe: SETUP: {trap} missing", file=sys.stderr)
        return 2

    rep = Report()
    scratch = Path(tempfile.mkdtemp(prefix="modesw-"))
    rom = k4s.firmware()
    delivered = scratch / "trap.S.delivered"
    shutil.copy2(trap, delivered)
    trap_md5 = md5(trap)

    try:
        rc = k4s.build_image(8, "mode-switch")
        rep.check("B: S8 image builds", 0, rc)
        if rc != 0:
            return 1
        rc, text = k4s.boot("modesw", rom)
        judge_green(rep, rc, text)

        rc = k4s.build_image(9, "smon-resume")
        rep.check("B: S9 image builds", 0, rc)
        if rc != 0:
            return 1
        rc, text = k4s.boot("modesw-s9", rom)
        judge_s9_green(rep, rc, text)

        if args.inject:
            backup, digest = revert(trap, scratch)
            try:
                rc = k4s.build_image(8, "mode-switch-inject")
                rep.check("inject: S8 image builds", 0, rc)
                rc, text = k4s.boot("modesw-inject", rom)
                judge_red(rep, rc, text)
            finally:
                restore(trap, backup, digest)
            rc = k4s.build_image(8, "mode-switch-restored")
            rep.check("restored: S8 image builds", 0, rc)
            rc, text = k4s.boot("modesw-restored", rom)
            judge_green(rep, rc, text)

            backup, digest = revert_s9(trap, scratch)
            try:
                rc = k4s.build_image(9, "smon-resume-inject")
                rep.check("inject S9: image builds", 0, rc)
                rc, text = k4s.boot("modesw-s9-inject", rom)
                judge_s9_red(rep, rc, text)
            finally:
                restore(trap, backup, digest)
            rc = k4s.build_image(9, "smon-resume-restored")
            rep.check("restored S9: image builds", 0, rc)
            rc, text = k4s.boot("modesw-s9-restored", rom)
            judge_s9_green(rep, rc, text)
    finally:
        if md5(trap) != trap_md5:
            shutil.copy2(delivered, trap)
            os.utime(trap, None)
        if md5(trap) != trap_md5:
            print("[FAIL] trap.S is not the delivered content", file=sys.stderr)
            rep.failed.append("trap.S restore")

    if rep.failed:
        print(f"\nmode_switch_probe: FAIL ({len(rep.failed)}): "
              + "; ".join(rep.failed), file=sys.stderr)
        return 1
    print(f"\nmode_switch_probe: PASS ({rep.total} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
