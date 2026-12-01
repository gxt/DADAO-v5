#!/usr/bin/env python3
"""run_llvm_ts_system.py — llvm-test-suite on qemu-system + DADAO Linux.

Same corpus, same enumeration and same compile/link command lines as the
qemu-user driver: this script **imports** ``tests/ee-user/run_llvm_ts_user``
and uses its ``discover`` / ``prepare_cases`` (live enumeration, RUN_OPTIONS
argv/stdin, oracle kind and reference split).  It does not re-implement the
suite view.  The only new layer is the execution backend:

  user driver (qemu-user, one process per case)
      -> run.json: case id, class, ELF path, per-channel reference, timings
      -> prepared run tree snapshot (``--snapshot-runs``): the exact input
         directory the user run saw, taken before the program started
  this driver (qemu-system, one boot, guest supervisor per case)
      -> test initramfs with every prepared tree under /work/<id> and the ELF
      -> the supervisor redirects each case's stdout/stderr to guest files,
         then reports SHA-256 of both channels, MD5 of the non-empty channel
         plus RunSafely's ``exit N\\n`` tail, and a 1 KiB head; fpcmp/raw cases
         are fully dumped because their verdict needs the actual bytes
      -> the host applies the **same oracle** as the user driver: byte-exact
         channels, fpcmp with the recorded options, MD5 for hash references,
         or exit-only for cases with no upstream reference.

Layering (m20-testcases-040): the tier is derived live from the qemu-user
``run_seconds`` measured in this run — ``SingleSource/Benchmarks`` is all
``default``; ``MultiSource`` is ``default`` under 60 s and ``night`` at or
above 60 s.  Nothing is a hand-written case list.

Usage:
  python3 tests/ee-system/run_llvm_ts_system.py --link-mode static \
      --tier default --baseline-json <user-static.json> \
      --snapshot-root <snap> --json-out <out.json>
  ... --link-mode dynamic --only-tree SingleSource/Benchmarks ...

Exit status: 0 = every selected case was judged and aligned with the qemu-user
verdict; 1 = at least one difference or missing case; 2 = setup error.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
for _sub in ((), ("tests", "ee-system"), ("tests", "ee-user")):
    _p = str(_REPO.joinpath(*_sub))
    if _p not in sys.path:
        sys.path.insert(0, _p)

import system_lib as lib          # noqa: E402

# Import the real driver by path: ``tools/testcases/run_llvm_ts_user.py`` is a
# CLI shim that runs the implementation through runpy, so a plain import could
# resolve to the shim (and execute main) depending on sys.path order.
import importlib.util as _ilu  # noqa: E402

_IMPL = _REPO / "tests" / "ee-user" / "run_llvm_ts_user.py"
_spec = _ilu.spec_from_file_location("llvm_ts_user_impl", _IMPL)
userdrv = _ilu.module_from_spec(_spec)
sys.modules["llvm_ts_user_impl"] = userdrv
_spec.loader.exec_module(userdrv)

DEFAULT_SUITE = _REPO / ".work" / "source" / "llvm-test-suite"

#: Kernel-side fault diagnostics that make a case's failure a kernel-semantics
#: difference rather than an image or corpus one.  Same vocabulary as 039.
KERNEL_FAULT_RE = re.compile(
    r"K3 pf:|K4 umon->smon|K2 async user|dadao: die mode=|page-table cause")

#: Image/environment signatures (missing file, missing applet, bad loader).
IMAGE_HINT_RE = re.compile(
    r"No such file or directory|not found|Permission denied|cannot open|"
    r"cannot execute|Exec format error|error while loading shared libraries")

END_RE = re.compile(
    r"^SYS CASE END (?P<id>\S+) rc=(?P<rc>-?\d+) status=(?P<status>\w+)"
    r"(?: out=(?P<out>-?\d+) err=(?P<err>-?\d+) osha=(?P<osha>\S+)"
    r" esha=(?P<esha>\S+) md5=(?P<md5>\S+) secs=(?P<secs>[0-9.]+))?$")
HEAD_RE = re.compile(r"^SYS HEAD (?P<id>\S+) (?P<stream>[OE]) (?P<b64>\S+)$")
DUMP_RE = re.compile(
    r"^SYS DUMP (?P<id>\S+) (?P<stream>[OE]) (?P<seq>\d+) (?P<b64>\S+)$")


# ---------------------------------------------------------------------------
# live enumeration (the user driver is the single source)
# ---------------------------------------------------------------------------
def live_enumeration(suite_root: Path):
    cases, excluded, census = userdrv.discover(str(suite_root))
    userdrv.prepare_cases(cases, str(suite_root))
    return cases, excluded, census


def tier_of(row: dict) -> str:
    """Live tier from the qemu-user run time recorded in this run."""
    if row.get("tree") == "SingleSource/Benchmarks":
        return "default"
    seconds = row.get("run_seconds")
    seconds = float(seconds) if seconds is not None else 0.0
    return "night" if seconds >= 60.0 else "default"


def case_timeout(row: dict, args) -> int:
    """Guest budget: ``scale x`` the measured user run, clamped."""
    seconds = float(row.get("run_seconds") or 0.0)
    value = seconds * args.timeout_scale
    user_budget = float(row.get("run_timeout") or 0.0)
    # Only the cases whose user budget is a measured per-case table entry
    # (> the 300 s default) scale that budget: the default is a floor, not a
    # measured duration.
    if user_budget > 300.0:
        value = max(value, user_budget * args.timeout_scale)
    value = max(value, float(args.min_timeout))
    return int(min(value, float(args.max_timeout)) + 0.999)


# ---------------------------------------------------------------------------
# console parsing (capture protocol)
# ---------------------------------------------------------------------------
def parse_console(text: str) -> dict:
    cases: dict[str, dict] = {}
    order: list[str] = []
    current = None
    heads: dict[str, dict] = {}
    dumps: dict[str, dict] = {}
    tails: dict[str, list[str]] = {}
    kern_first: dict[str, str] = {}
    kernel_lines: list[str] = []
    fatal: list[str] = []
    started = done = False
    for line in text.splitlines():
        if line == "SYS START":
            started = True
            continue
        if line.startswith("SYS FATAL"):
            fatal.append(line)
        if KERNEL_FAULT_RE.search(line):
            kernel_lines.append(line)
        if line.startswith("SYS CASE BEGIN "):
            current = line[len("SYS CASE BEGIN "):].strip()
            order.append(current)
            tails.setdefault(current, [])
            continue
        m = END_RE.match(line)
        if m and current is not None and m.group("id") == current:
            got = {
                "guest_id": current,
                "rc": int(m.group("rc")),
                "status": m.group("status"),
                "out": None,
                "err": None,
                "osha": None,
                "esha": None,
                "md5": None,
                "secs": None,
            }
            if m.group("out") is not None:
                got.update(out=int(m.group("out")),
                           err=int(m.group("err")),
                           osha=m.group("osha"), esha=m.group("esha"),
                           md5=(None if m.group("md5") == "-"
                                else m.group("md5")),
                           secs=float(m.group("secs")))
                h = heads.get(current, {})
                d = dumps.get(current, {})
                got["head_stdout"] = h.get("O", b"")
                got["head_stderr"] = h.get("E", b"")
                got["dump_stdout"] = _join_dump(d.get("O"))
                got["dump_stderr"] = _join_dump(d.get("E"))
            got["console_tail"] = "\n".join(tails.get(current, []))
            got["kernel_evidence"] = kern_first.get(current, "")
            cases[current] = got
            current = None
            continue
        if line == "SYS DONE" or line.startswith("SYS DONE "):
            done = True
            continue
        hm = HEAD_RE.match(line)
        if hm:
            heads.setdefault(hm.group("id"), {})[hm.group("stream")] = \
                base64.b64decode(hm.group("b64"))
            continue
        dm = DUMP_RE.match(line)
        if dm:
            entry = dumps.setdefault(dm.group("id"), {}).setdefault(
                dm.group("stream"), {})
            entry[int(dm.group("seq"))] = base64.b64decode(dm.group("b64"))
            continue
        if line.startswith("SYS ALIVE "):
            continue
        if current is not None:
            tail = tails.setdefault(current, [])
            tail.append(line)
            if len(tail) > 8:
                del tail[0]
            # The first *specific* fault line is better evidence than the
            # per-tick K2 heartbeat that follows a fault storm.
            if (KERNEL_FAULT_RE.search(line)
                    and "K2 async user" not in line
                    and current not in kern_first):
                kern_first[current] = line
    return {"cases": cases, "order": order, "started": started, "done": done,
            "kernel_lines": kernel_lines, "fatal": fatal,
            "tails": {k: "\n".join(v) for k, v in tails.items()}}


def _join_dump(parts) -> bytes:
    if not parts:
        return b""
    return b"".join(parts[i] for i in sorted(parts))


# ---------------------------------------------------------------------------
# image assembly / boot rounds
# ---------------------------------------------------------------------------
def guest_id(cid: str) -> str:
    return cid.replace("/", "__")


def add_cases(entries: list, rows: list, live_by_id: dict, args,
              plan: list, caps: list, timeouts: dict, sizes: dict) -> list:
    carried = []
    seen = {}
    for row in rows:
        cid = row["case"]
        live = live_by_id[cid]
        elf = row.get("elf") or ""
        if not elf or not os.path.isfile(elf):
            carried.append({"case": cid, "baseline": row.get("klass"),
                            "reason": row.get("reason", "")})
            continue
        gid = guest_id(cid)
        if gid in seen:
            raise lib.SetupError(f"guest id collision: {cid} / {seen[gid]}")
        seen[gid] = cid
        snap = Path(args.snapshot_root) / args.link_mode / userdrv._slug(cid)
        if not snap.is_dir():
            raise lib.SetupError(
                f"prepared snapshot missing for {cid}: {snap} (run the user "
                "driver with --snapshot-runs in the same --work-dir)")
        lib.add_tree(entries, f"work/{gid}", snap)
        target = live.target or row.get("target") or "a.out"
        prog = f"/work/{gid}/{target}"
        entries.append(lib.Entry(prog.lstrip("/"), lib.MODE_FILE,
                                 Path(elf).read_bytes()))
        # RUN_OPTIONS expands ``%S`` to the host unit directory.  The guest
        # work dir is the prepared copy of that unit, so every host path
        # token is remapped; otherwise the program would be handed a host
        # path that does not exist in the guest (ClamAV's ``-d<dbdir>``).
        unit_dir = str(live.unit_dir).rstrip("/")

        def guestify(token: str) -> str:
            if unit_dir and unit_dir in token:
                return token.replace(unit_dir, f"/work/{gid}")
            return token

        argv = [prog] + [guestify(t) for t in live.run_argv]
        if live.stdin_name:
            stdin_file = snap / live.stdin_name
            if not stdin_file.is_file():
                raise lib.SetupError(
                    f"{cid}: RUN_OPTIONS stdin {live.stdin_name} is missing "
                    f"from the prepared snapshot {snap}")
            stdin = f"/work/{gid}/{live.stdin_name}"
        else:
            stdin = "-"
        dump = 1 if (row.get("compare") == "fpcmp"
                     or row.get("oracle_kind") == "raw") else 0
        caps.append(f"{gid} {stdin} {dump}")
        timeout = case_timeout(row, args)
        timeouts[gid] = timeout
        sizes[gid] = (row.get("stdout_size") or 0) + \
                     (row.get("stderr_size") or 0)
        plan.append(lib.plan_line(gid, timeout, f"/work/{gid}", prog, argv[1:]))
    return carried


def rebuild_factory(base_entries: list, caps: list, tag: str):
    init_bytes = lib.build_supervisor().read_bytes()
    cache: dict[tuple, tuple] = {}

    def rebuild(remaining: list[str]):
        key = tuple(remaining)
        if key in cache:
            return cache[key]
        ents = list(base_entries)
        keep = {line.split()[0] for line in remaining}
        ents.append(lib.Entry("plan", lib.MODE_FILE,
                              ("\n".join(remaining) + "\n").encode()))
        caps_keep = [line for line in caps if line.split()[0] in keep]
        ents.append(lib.Entry("caps", lib.MODE_FILE,
                              ("\n".join(caps_keep) + "\n").encode()))
        ents.append(lib.Entry("init", lib.MODE_FILE, init_bytes))
        image = lib.RUN_ROOT / "images" / f"{tag}.cpio"
        manifest = lib.build_image(ents, image)
        kernel = lib.build_kernel(image)
        cache[key] = (image, kernel, manifest)
        return image, kernel, manifest

    return rebuild


def execute_plan(rebuild, plan: list[str], args, tag: str,
                 timeouts: dict, log_lines: list,
                 retry_enabled: bool = True) -> tuple[dict, list]:
    remaining = list(plan)
    done: dict[str, dict] = {}
    rounds: list[dict] = []
    no_progress = float(args.no_progress)
    for attempt in range(args.max_rounds):
        if not remaining:
            break
        image, kernel, manifest = rebuild(remaining)
        hard = min(sum(timeouts[l.split()[0]] for l in remaining) + 1200.0,
                   6 * 3600.0)
        log_lines.append(
            f"[system] boot round {attempt}: {len(remaining)} case(s), "
            f"image {manifest['bytes']} B, no-progress={no_progress}s "
            f"hard={int(hard)}s")
        text, meta = lib.boot_round(
            kernel, f"{tag}-r{attempt}", hard_timeout=hard,
            no_progress=no_progress)
        parsed = parse_console(text)
        round_ids = [line.split()[0] for line in remaining]
        for gid in round_ids:
            if gid in parsed["cases"]:
                done[gid] = parsed["cases"][gid]
        in_flight = None
        if not parsed["done"]:
            for gid in parsed["order"]:
                if gid not in parsed["cases"]:
                    in_flight = gid
        tail = "\n".join(text.splitlines()[-12:])
        kern = [ln for ln in parsed["kernel_lines"]
                if "K2 async user" not in ln]
        kern_ev = kern[0] if kern else ""
        if in_flight is not None and in_flight not in done:
            done[in_flight] = {"guest_id": in_flight, "rc": None,
                               "status": "host-timeout", "output": tail,
                               "console_tail": tail,
                               "kernel_evidence": kern_ev,
                               "kernel_die": bool(meta.get("kernel_die")),
                               "kernel_lines": kern[-5:]}
            if meta.get("kernel_die"):
                log_lines.append(f"[system] kernel die while in flight: "
                                 f"{in_flight}")
        elif in_flight is None and not parsed["done"] and remaining:
            head = remaining[0].split()[0]
            done[head] = {"guest_id": head, "rc": None,
                          "status": "host-timeout", "output": tail,
                          "console_tail": tail,
                          "kernel_evidence": kern_ev,
                          "kernel_lines": kern[-5:]}
            in_flight = head
        rounds.append({"attempt": attempt, "boot": meta,
                       "ended": len(parsed["cases"]),
                       "done_marker": parsed["done"],
                       "in_flight": in_flight,
                       "kernel_die": bool(meta.get("kernel_die")),
                       "fatal": parsed["fatal"][:5],
                       "kernel_lines": parsed["kernel_lines"][-5:]})
        remaining = [line for line in remaining
                     if line.split()[0] not in done]
        if parsed["done"]:
            break
    # Retry kernel wedges once in a fresh boot (039 behaviour).
    stuck = [line for line in plan
             if done.get(line.split()[0], {}).get("status") == "host-timeout"]
    if stuck and retry_enabled and args.retry_host_timeouts:
        log_lines.append(f"[system] retry {len(stuck)} host-timeout case(s)")
        retry_done, retry_rounds = execute_plan(
            rebuild, stuck, args, tag=f"{tag}-retry", timeouts=timeouts,
            log_lines=log_lines, retry_enabled=False)
        for gid, case in retry_done.items():
            if case.get("status") != "host-timeout":
                done[gid] = case
        rounds.extend(retry_rounds)
    return done, rounds


# ---------------------------------------------------------------------------
# oracle (same rules as the user driver)
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ref_path(row: dict, value: str | None, args) -> Path | None:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        path = _REPO / path
    if args.refs_root:
        path = Path(args.refs_root) / path.name
    return path


def expected_md5(row: dict, suite_root: Path) -> str:
    oracle = row.get("oracle_file")
    if not oracle:
        raise lib.SetupError(f"{row['case']}: md5 oracle has no reference file")
    path = suite_root / oracle
    text = path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{32}", text):
        raise lib.SetupError(f"{row['case']}: reference is not one md5 line: "
                             f"{path}")
    return text.lower()


def judge(row: dict, got: dict | None, live, args, suite_root: Path,
          fpcmp_tmp: Path) -> dict:
    """Return one comparison row (baseline class vs system class)."""
    base_pass = row.get("klass") == "pass"
    if got is None:
        return {"case": row["case"], "baseline": row.get("klass"),
                "baseline_reason": row.get("reason", ""),
                "baseline_seconds": row.get("run_seconds"),
                "system": "missing", "system_status": "missing", "rc": None,
                "differs": base_pass, "reason": "guest never reported the case",
                "first_error": "", "evidence": "", "secs": None,
                "kernel_evidence": ""}
    status = got["status"]
    rc = got.get("rc")
    reason = ""
    if status == "host-timeout":
        sys_class = "blocked"
        if got.get("kernel_die"):
            reason = ("kernel die (`dadao: die mode=` printed; the boot "
                      "cannot continue)")
        else:
            reason = "host watchdog fired (kernel wedge)"
    elif status == "timeout":
        sys_class = "blocked"
        reason = f"guest alarm at the case budget ({got.get('secs')} s)"
    elif status == "signal":
        sys_class = "fail"
        reason = f"guest died of signal (rc={rc})"
    elif status == "exit":
        sys_class, reason = judge_exit(row, got, live, args, suite_root,
                                       fpcmp_tmp)
    else:
        sys_class, reason = "blocked", f"unknown supervisor status {status!r}"
    sys_pass = sys_class == "pass"
    head_o = (got.get("head_stdout") or b"").decode("utf-8", "replace")
    head_e = (got.get("head_stderr") or b"").decode("utf-8", "replace")
    first = _first_line(head_o + "\n" + head_e) or _first_line(
        got.get("console_tail") or "")
    return {
        "case": row["case"],
        "baseline": row.get("klass"),
        "baseline_reason": row.get("reason", ""),
        "baseline_seconds": row.get("run_seconds"),
        "system": sys_class,
        "system_status": status,
        "rc": rc,
        "differs": base_pass != sys_pass,
        "reason": reason,
        "first_error": first,
        "head_stdout": head_o[:1200],
        "head_stderr": head_e[:1200],
        "evidence": ((got.get("kernel_evidence") or "") + "\n"
                     + (got.get("console_tail") or ""))[-600:],
        "secs": got.get("secs"),
        "kernel_evidence": got.get("kernel_evidence") or "",
        "kernel_die": bool(got.get("kernel_die")),
    }


def judge_exit(row, got, live, args, suite_root: Path, fpcmp_tmp: Path):
    kind = row.get("oracle_kind") or "none"
    rc = got["rc"]
    expected_exit = row.get("expected_exit")
    if kind == "none":
        if expected_exit is not None and rc == expected_exit:
            return "pass", f"exit {rc} (exit-only oracle)"
        return "fail", f"exit {rc}, expected {expected_exit} (exit-only)"
    if kind == "unsplittable":
        return "blocked", "upstream reference is an unsplittable stream"
    if kind == "md5":
        if not got.get("md5"):
            return ("blocked",
                    "both output channels non-empty; md5 document is not "
                    "attributable (same rule as the user driver)")
        expected = expected_md5(row, suite_root)
        if got["md5"] == expected:
            return "pass", f"md5(output+exit) == {expected}"
        return ("fail", f"md5(output+exit)={got['md5']} expected {expected}")
    out_ref = ref_path(row, row.get("ref_stdout"), args)
    err_ref = ref_path(row, row.get("ref_stderr"), args)
    if out_ref is None:
        raise lib.SetupError(f"{row['case']}: no per-channel reference in the "
                             "baseline JSON (re-run the user driver)")
    if not out_ref.is_file():
        raise lib.SetupError(f"{row['case']}: reference missing: {out_ref}")
    if row.get("compare") == "fpcmp":
        actual = got.get("dump_stdout") or b""
        if got.get("out") is not None and len(actual) != got["out"]:
            return ("blocked",
                    f"fpcmp dump incomplete: {len(actual)} != {got['out']} B")
        actual_path = fpcmp_tmp / (guest_id(row["case"]) + ".stdout")
        actual_path.write_bytes(actual)
        cmd = list(row.get("compare_cmd") or [])
        if len(cmd) < 3:
            raise lib.SetupError(
                f"{row['case']}: fpcmp compare_cmd not recorded")
        opts = cmd[1:-2]
        proc = subprocess.run([cmd[0]] + opts + [str(actual_path),
                                                 str(out_ref)],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            return ("fail", f"fpcmp reported a difference "
                            f"(rc={proc.returncode})")
        out_ok = True
    else:
        out_ok = sha256_file(out_ref) == got.get("osha")
    if err_ref is not None:
        err_ok = sha256_file(err_ref) == got.get("esha")
        err_empty = err_ref.stat().st_size == 0
    else:
        err_ok, err_empty = True, True
    if not err_ok and err_empty and (got.get("err") or 0) > 0:
        return ("blocked",
                f"guest wrote {(got.get('err') or 0)} B to stderr but the "
                "reference stderr channel is empty (split incomplete)")
    exit_ok = expected_exit is not None and rc == expected_exit
    if out_ok and err_ok and exit_ok:
        return ("pass",
                f"channels matched ({'fpcmp' if row.get('compare') == 'fpcmp' else 'byte-exact'}), exit {rc}")
    detail = []
    if not out_ok:
        detail.append("stdout differs")
    if not err_ok:
        detail.append("stderr differs")
    if not exit_ok:
        detail.append(f"exit {rc} != {expected_exit}")
    return "fail", "oracle mismatch: " + ", ".join(detail)


def _first_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:300]
    return ""


def classify(row: dict, got: dict,
             injected: bool = False) -> tuple[str, str]:
    """Per-case classification from that case's own evidence.

    Kernel page-fault lines appear during *normal* execution, so they only
    classify a non-exit verdict (signal / timeout / host-timeout).  An oracle
    mismatch whose program ran to completion is not a kernel verdict unless a
    fatal kernel line (``die mode=`` / ``cause 0x100``) is present.
    """
    text = "\n".join([row.get("head_stdout") or "",
                      row.get("head_stderr") or "",
                      row.get("evidence") or ""])
    low = text.lower()
    status = row.get("system_status")
    if row.get("kernel_die"):
        line = next((ln for ln in text.splitlines()
                     if "die mode=" in ln or "not a page-table cause" in ln),
                    row.get("reason") or "kernel die")
        return "内核语义差异", line[:300]
    if ("function not implemented" in low or "enosys" in low
            or "die mode=" in low):
        return "内核语义差异", _first_line(
            next((ln for ln in text.splitlines()
                  if "not implemented" in ln.lower() or "enosys" in ln.lower()
                  or "die mode=" in ln), ""))
    if status in ("signal", "timeout", "host-timeout"):
        if KERNEL_FAULT_RE.search(text):
            return "内核语义差异", _first_line(
                next((ln for ln in text.splitlines()
                      if KERNEL_FAULT_RE.search(ln)), ""))
        if status == "signal":
            return "内核语义差异", row.get("reason") or "guest signal"
        if status == "host-timeout":
            return ("未分类（host-timeout 无内核证据）",
                    row.get("reason") or "no kernel console")
        return ("用例本身不适用（超时预算）", row.get("reason") or "guest alarm")
    m = IMAGE_HINT_RE.search(text)
    if m:
        return "镜像环境差异", _first_line(
            next((ln for ln in text.splitlines() if IMAGE_HINT_RE.search(ln)),
                 ""))
    if row.get("system") == "fail":
        if injected:
            return ("注入（期望输出被改坏）",
                    "the runtime reference copy was corrupted; the clean "
                    "reference restored the verdict")
        return "未分类（需查因）", row.get("reason") or ""
    if row.get("system") == "pass":
        # Baseline non-pass, system pass: a user-side budget/blocked verdict,
        # not a kernel defect (the system run completed the same oracle).
        return ("用例本身不适用（基线侧预算/阻塞）",
                (row.get("baseline_reason") or "")[:300])
    return "未分类（需查因）", row.get("reason") or ""


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--link-mode", choices=("static", "dynamic"),
                    required=True)
    ap.add_argument("--tier", choices=("default", "night", "all"),
                    default="default")
    ap.add_argument("--baseline-json", required=True,
                    help="qemu-user run.json for the same link mode")
    ap.add_argument("--snapshot-root", required=True,
                    help="root passed to the user driver's --snapshot-runs")
    ap.add_argument("--suite-src", default=str(DEFAULT_SUITE))
    ap.add_argument("--only-tree", action="append", default=None,
                    help="restrict to case ids with this tree prefix "
                         "(repeatable; default: whole scope A)")
    ap.add_argument("--timeout-scale", type=float, default=2.5)
    ap.add_argument("--min-timeout", type=float, default=300)
    ap.add_argument("--max-timeout", type=float, default=5400)
    ap.add_argument("--no-progress", type=float, default=180,
                    help="host watchdog: kill the QEMU group when the console "
                         "shows no marker and no SYS ALIVE heartbeat")
    ap.add_argument("--max-rounds", type=int, default=16)
    ap.add_argument("--retry-host-timeouts", type=int, default=1)
    ap.add_argument("--refs-root", default=None,
                    help="remap reference split files to this directory "
                         "(injection runs; the shared refs are never edited)")
    ap.add_argument("--filter", default=None,
                    help="only cases whose id matches this regex (pilots)")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--max-image-bytes", type=int, default=96 << 20,
                    help="raw cpio budget per shard")
    ap.add_argument("--max-kernel-bytes", type=int, default=58 << 20,
                    help="the K0 loader accepts a kernel ELF only inside "
                         "[1 MiB, 64 MiB) of PA RAM; keep a margin.  A shard "
                         "whose vmlinux exceeds this is split and retried")
    ap.add_argument("--max-cases-per-shard", type=int, default=80)
    ap.add_argument("--shard-index", type=int, default=1,
                    help="1-based shard group to run in this process "
                         "(parallel drivers use distinct M20_SYSTEM_RUN roots)")
    ap.add_argument("--shard-count", type=int, default=1,
                    help="split the packed shards round-robin across this many "
                         "driver processes; merge their JSONs afterwards")
    ap.add_argument("--skip-boot", action="store_true")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--report-out", default=None)
    args = ap.parse_args()
    started = time.time()
    started_epoch = started
    if args.shard_count < 1 or not 1 <= args.shard_index <= args.shard_count:
        raise lib.SetupError("--shard-index must be in 1..--shard-count")
    suite_root = Path(args.suite_src).resolve()

    lib.require_headroom()
    baseline = lib.read_json(Path(args.baseline_json).resolve())
    if baseline.get("mode") and baseline["mode"] != args.link_mode:
        raise lib.SetupError(
            f"baseline mode {baseline['mode']} != --link-mode "
            f"{args.link_mode}")
    rows = baseline.get("cases") or []
    if not rows:
        raise lib.SetupError("baseline JSON has no cases")

    live_cases, live_excluded, census = live_enumeration(suite_root)
    live_by_id = {c.cid: c for c in live_cases}
    base_ids = {r["case"] for r in rows}
    live_ids = set(live_by_id)
    filtered = bool(baseline.get("filtered"))
    if filtered:
        # Pilot/injection baseline: the user driver ran a subset of scope A.
        # The live enumeration must still contain every baseline case.
        if not base_ids <= live_ids:
            raise lib.SetupError(
                "filtered baseline has case ids the live enumeration does "
                f"not know: {sorted(base_ids - live_ids)[:5]}")
    elif base_ids != live_ids:
        raise lib.SetupError(
            "baseline enumeration != live enumeration: "
            f"only-baseline={sorted(base_ids - live_ids)[:5]} "
            f"only-live={sorted(live_ids - base_ids)[:5]}")
    live_excl = {cid for cid, _reason in live_excluded}
    base_excl = {e["id"] for e in baseline.get("excluded") or []}
    if live_excl != base_excl:
        raise lib.SetupError(
            f"exclusion drift: live={sorted(live_excl)} "
            f"baseline={sorted(base_excl)}")
    if not census.get("a_census_ok"):
        raise lib.SetupError("live scope-A census self-check failed")

    # Live tier table (the report takes it from here, not from a literal list).
    tier_table = {t: [] for t in ("default", "night")}
    for row in rows:
        tier_table[tier_of(row)].append(row["case"])
    selection = {
        "default": sum(1 for r in rows
                       if tier_of(r) == "default"
                       and r.get("elf") and os.path.isfile(r["elf"])),
        "night": sum(1 for r in rows
                     if tier_of(r) == "night"
                     and r.get("elf") and os.path.isfile(r["elf"])),
        "carried": sum(1 for r in rows
                       if not (r.get("elf") and os.path.isfile(r["elf"]))),
        "total": len(rows),
    }

    selected = []
    for row in rows:
        if args.tier != "all" and tier_of(row) != args.tier:
            continue
        if args.only_tree and not any(row["case"].startswith(prefix)
                                      for prefix in args.only_tree):
            continue
        if args.filter and not re.search(args.filter, row["case"]):
            continue
        selected.append(row)
    if args.limit is not None:
        selected = selected[:args.limit]
    if not selected:
        raise lib.SetupError("selection is empty")

    executable = [r for r in selected
                  if r.get("elf") and os.path.isfile(r["elf"])]
    if not executable:
        raise lib.SetupError("no selected case produced an ELF")
    tag = args.tag or Path(args.json_out).stem
    log_lines: list[str] = []

    # The K0 boot loader only accepts the kernel ELF inside
    # [1 MiB, 64 MiB) of PA RAM, so one initramfs cannot hold the whole suite.
    # Shard by the prepared input size, then (after the build) split any shard
    # whose vmlinux is too large.  Each shard is its own boot.
    def shard(rows: list, st: str) -> dict:
        entries = lib.standard_entries(
            dynamic=(args.link_mode == "dynamic"),
            busybox=lib.busybox_product())
        plan: list[str] = []
        caps: list[str] = []
        timeouts: dict[str, int] = {}
        add_cases(entries, rows, live_by_id, args, plan, caps, timeouts, {})
        rebuild = rebuild_factory(entries, caps, st)
        image, kernel, manifest = rebuild(plan)
        ksize = kernel.stat().st_size
        if ksize > args.max_kernel_bytes and len(rows) > 1:
            mid = len(rows) // 2
            log_lines.append(
                f"[system] shard {st}: kernel {ksize} B > "
                f"{args.max_kernel_bytes} B; splitting {len(rows)} into "
                f"{mid}+{len(rows) - mid}")
            left = shard(rows[:mid], st + "a")
            right = shard(rows[mid:], st + "b")
            return {
                "done": {**left["done"], **right["done"]},
                "rounds": left["rounds"] + right["rounds"],
                "images": left["images"] + right["images"],
                "timeouts": {**left["timeouts"], **right["timeouts"]},
            }
        log_lines.append(
            f"[system] shard {st}: {len(plan)} case(s), image "
            f"{manifest['bytes']} B in {manifest['entries']} entries, "
            f"kernel {ksize} B")
        if args.skip_boot:
            return {"done": {}, "rounds": [],
                    "images": [dict(manifest, kernel_bytes=ksize)],
                    "timeouts": timeouts}
        done, rounds = execute_plan(rebuild, plan, args, st, timeouts,
                                    log_lines)
        return {"done": done, "rounds": rounds,
                "images": [dict(manifest, kernel_bytes=ksize)],
                "timeouts": timeouts}

    # Pack the selected cases into shards by input size (greedy in case order).
    size_cache: dict[str, int] = {}

    def weight(row: dict) -> int:
        cid = row["case"]
        if cid not in size_cache:
            snap = Path(args.snapshot_root) / args.link_mode / \
                userdrv._slug(cid)
            total = os.path.getsize(row["elf"])
            for p in snap.rglob("*"):
                if p.is_file():
                    total += p.stat().st_size
            size_cache[cid] = total
        return size_cache[cid]

    shards: list[list] = []
    current: list = []
    current_size = 0
    for row in executable:
        w = weight(row)
        if current and (current_size + w > args.max_image_bytes
                        or len(current) >= args.max_cases_per_shard):
            shards.append(current)
            current, current_size = [], 0
        current.append(row)
        current_size += w
    if current:
        shards.append(current)
    if args.shard_count > 1:
        groups: list[list] = [[] for _ in range(args.shard_count)]
        for index, packed in enumerate(shards):
            groups[index % args.shard_count].append(packed)
        log_lines.append(
            f"[system] {args.link_mode}/{args.tier}: {len(executable)} case(s) "
            f"in {len(shards)} packed shard(s); this process runs group "
            f"{args.shard_index}/{args.shard_count}")
        my_shards = groups[args.shard_index - 1]
    else:
        log_lines.append(
            f"[system] {args.link_mode}/{args.tier}: {len(executable)} "
            f"case(s) in {len(shards)} shard(s) (raw input budget "
            f"{args.max_image_bytes} B/shard)")
        my_shards = shards

    merged = {"done": {}, "rounds": [], "images": [], "timeouts": {}}
    for index, packed in enumerate(my_shards, 1):
        part = shard(packed, f"{tag}-s{index}")
        merged["done"].update(part["done"])
        merged["rounds"].extend(part["rounds"])
        merged["images"].extend(part["images"])
        merged["timeouts"].update(part["timeouts"])
    done = merged["done"]
    rounds = merged["rounds"]
    timeouts = merged["timeouts"]
    images = merged["images"]
    carried = [] if (args.shard_count > 1 and args.shard_index != 1) else [
        {"case": r["case"], "baseline": r.get("klass"),
         "reason": r.get("reason", "")}
        for r in selected
        if not (r.get("elf") and os.path.isfile(r["elf"]))]
    selected_here = sum(len(packed) for packed in my_shards)
    if args.skip_boot:
        print("\n".join(log_lines))
        return 0
    fpcmp_tmp = Path(tempfile.mkdtemp(prefix="m20-040-fpcmp-"))
    out_rows = []
    diff_rows = []
    here_ids = {r["case"] for packed in my_shards for r in packed}
    try:
        for row in selected:
            if row["case"] not in here_ids:
                continue
            if not (row.get("elf") and os.path.isfile(row["elf"])):
                continue
            live = live_by_id[row["case"]]
            got = done.get(guest_id(row["case"]))
            res = judge(row, got, live, args, suite_root, fpcmp_tmp)
            out_rows.append(res)
            if res["differs"]:
                cls, ce = classify(res, got or {},
                                   injected=bool(args.refs_root))
                res["classification"] = cls
                res["classification_evidence"] = ce
                diff_rows.append(res)
    finally:
        shutil.rmtree(fpcmp_tmp, ignore_errors=True)

    counts = {k: sum(1 for r in out_rows if r["system"] == k)
              for k in ("pass", "fail", "blocked", "missing")}
    host_timeouts = [gid for gid, c in done.items()
                     if c.get("status") == "host-timeout"]
    missing = [r["case"] for r in out_rows if r["system"] == "missing"]
    if missing:
        print(f"ERROR: {len(missing)} planned case(s) never reported: "
              f"{missing[:10]}", file=sys.stderr)
    rec = {
        "mode": args.link_mode,
        "tier": args.tier,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "baseline_json": str(Path(args.baseline_json).resolve()),
        "baseline_counts": baseline.get("counts"),
        "baseline_total": len(rows),
        "compared": len(out_rows),
        "selection": selection,
        "selected": len(selected),
        "selected_here": selected_here,
        "shard_index": args.shard_index,
        "shard_count": args.shard_count,
        "started_epoch": round(started_epoch, 3),
        "finished_epoch": round(time.time(), 3),
        "tiers": tier_table,
        "tier_rule": ("SingleSource/Benchmarks = default (all); MultiSource "
                      "= default when the qemu-user run_seconds < 60 s, "
                      "night otherwise"),
        "enumeration": {
            "live": census,
            "excluded": [{"id": cid, "reason": reason}
                         for cid, reason in live_excluded],
            "reconciled": {
                "baseline_total": len(rows),
                "live_total": len(live_cases),
                "baseline_filtered": filtered,
                # A filtered (pilot/injection) baseline is a strict subset;
                # the full baseline must equal the live scope-A set.
                "campaign_ids_equal": (base_ids <= live_ids if filtered
                                       else base_ids == live_ids),
                "exclusion_ids_equal": live_excl == base_excl,
                "a_census_ok": bool(census.get("a_census_ok")),
            },
        },
        "counts": counts,
        "differences": len(diff_rows),
        "rows": out_rows,
        "diff_rows": diff_rows,
        "carried": carried,
        "host_timeouts": host_timeouts,
        "case_timeouts": timeouts,
        "wall_seconds": round(time.time() - started, 1),
        "args": {"timeout_scale": args.timeout_scale,
                 "min_timeout": args.min_timeout,
                 "max_timeout": args.max_timeout,
                 "no_progress": args.no_progress,
                 "max_image_bytes": args.max_image_bytes,
                 "max_kernel_bytes": args.max_kernel_bytes,
                 "shard_count": args.shard_count},
        "image": {"bytes": sum(i["bytes"] for i in images),
                  "entries": sum(i["entries"] for i in images),
                  "shards": len(images)},
        "images": images,
        "rounds": rounds,
        "argv": sys.argv,
    }
    json_out = Path(args.json_out).resolve()
    lib.write_json(json_out, rec)
    report_out = (Path(args.report_out).resolve() if args.report_out
                  else json_out.with_suffix(".log"))
    lines = list(log_lines)
    lines.append(
        f"llvm-ts system: mode={args.link_mode} tier={args.tier} "
        f"selected={len(selected)} compared={len(out_rows)} "
        f"pass={counts['pass']} fail={counts['fail']} "
        f"blocked={counts['blocked']} missing={counts['missing']} "
        f"differences={len(diff_rows)} wall={rec['wall_seconds']}s")
    for r in out_rows:
        mark = "DIFF" if r["differs"] else "same"
        lines.append(f"  {mark} {r['case']} baseline={r['baseline']} "
                     f"system={r['system']} rc={r['rc']} "
                     f"secs={r['secs']} {r['reason'][:160]}")
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    print(f"[system] artifacts: {json_out} , {report_out}", flush=True)
    ok = (not missing and not diff_rows)
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except lib.SetupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
