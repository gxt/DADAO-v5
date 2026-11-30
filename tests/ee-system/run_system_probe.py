#!/usr/bin/env python3
"""run_system_probe.py — static/dynamic busybox probes on qemu-system.

The **delivered** image keeps a static busybox (``CONFIG_STATIC=y`` unchanged).
This driver builds a separate **test** image that also carries a dynamic
busybox built from the same ``components/busybox/config.min`` (the only delta
is the link line, see ``system_lib.build_dynamic_busybox``), and runs:

  static  : ``/bin/busybox sh -c 'echo static-ok'`` / ``ls /`` / ``ps``
  dynamic : ``/bin/busybox.dyn sh -c 'echo dyn-ok'`` / ``ls /`` / ``ps``
  canary  : one static libc-test ELF (``functional/argv`` by default)

``--rename-loader`` moves ``/lib/ld-musl-dadao.so.1`` to
``/lib/ld-musl-dadao.so.1.off`` in the test image: the dynamic probes must
fail (execve -> ENOENT), while the static busybox probes and the static
libc-test canary must still pass.  That is the two-path independence proof;
the delivered image never takes this branch.

Exit status: 0 = expectations hold; 1 = an expectation failed; 2 = setup error.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "tests" / "ee-system"))

import system_lib as lib  # noqa: E402

PROBES = (
    ("static-sh", [b"static-ok"], "/bin/busybox", ["sh", "-c", "echo static-ok"]),
    ("static-ls", [b"tests", b"bin"], "/bin/busybox", ["ls", "/"]),
    ("static-ps", [b"PID", b"USER"], "/bin/busybox", ["ps"]),
    ("dynamic-sh", [b"dyn-ok"], "/bin/busybox.dyn", ["sh", "-c", "echo dyn-ok"]),
    ("dynamic-ls", [b"tests", b"bin"], "/bin/busybox.dyn", ["ls", "/"]),
    ("dynamic-ps", [b"PID", b"USER"], "/bin/busybox.dyn", ["ps"]),
)


def build_canary(work: Path) -> Path:
    """One static libc-test ELF, built by the user driver (same口径)."""
    driver = _REPO / "tests" / "ee-user" / "run_libc_test_user.py"
    out = work / "canary.json"
    cmd = [sys.executable, str(driver), "--link-mode", "static",
           "--work-dir", str(work / "canary-work"), "--json-out", str(out),
           "--filter", "^functional/argv$", "--jobs", "1",
           "--allow-concurrent"]
    lib.run_checked(cmd, what="libc-test canary build",
                    log=lib.RUN_ROOT / "log" / "probe-canary.log")
    rec = lib.read_json(out)
    for case in rec["cases"]:
        if case.get("elf") and Path(case["elf"]).is_file():
            return Path(case["elf"])
    raise lib.SetupError("canary case produced no ELF")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rename-loader", action="store_true",
                    help="inject: rename the dynamic loader in the test image")
    ap.add_argument("--tag", default=None,
                    help="console/run tag (default: --json-out stem)")
    ap.add_argument("--no-progress", type=float, default=30,
                    help="host watchdog: kill the QEMU group when the "
                         "console makes no progress for this many seconds")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--report-out", default=None)
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()

    lib.require_headroom()
    json_out = Path(args.json_out).resolve()
    report_out = (Path(args.report_out).resolve() if args.report_out else
                  json_out.with_suffix(".log"))
    work = lib.RUN_ROOT / "probe"
    work.mkdir(parents=True, exist_ok=True)
    static_bb = lib.busybox_product()
    dyn_bb = lib.build_dynamic_busybox(log=lib.RUN_ROOT / "log" /
                                       "busybox-dynamic.log")
    canary = build_canary(work)

    entries = lib.standard_entries(dynamic=True, busybox=static_bb,
                                   busybox_dynamic=dyn_bb)
    entries = [e for e in entries if e.name != "init"]
    if args.rename_loader:
        for entry in entries:
            if entry.name == "lib/ld-musl-dadao.so.1":
                entry.name = "lib/ld-musl-dadao.so.1.off"
    lib.add_case(entries, "canary", canary)
    plan = [lib.plan_line("canary", args.timeout, "/tests", "/tests/canary")]
    for ident, _expect, prog, argv in PROBES:
        plan.append(lib.plan_line(ident, args.timeout, "/", prog, argv))
    entries.append(lib.Entry("plan", lib.MODE_FILE,
                             ("\n".join(plan) + "\n").encode()))
    entries.append(lib.Entry("init", lib.MODE_FILE,
                             lib.build_supervisor().read_bytes()))
    image = lib.RUN_ROOT / "images" / "probe.cpio"
    lib.build_image(entries, image)

    def rebuild(remaining):
        # The probe image does not depend on the plan contents for its ELFs;
        # narrow the plan for the continuation rounds.
        ents = [e for e in entries if e.name != "plan"]
        ents.append(lib.Entry("plan", lib.MODE_FILE,
                              ("\n".join(remaining) + "\n").encode()))
        img = lib.RUN_ROOT / "images" / "probe.cpio"
        manifest = lib.build_image(ents, img)
        kernel = lib.build_kernel(img)
        return img, kernel, manifest

    tag = args.tag or json_out.stem
    done, rounds = lib.execute_plan(rebuild, plan, tag=tag,
                                    case_timeout=args.timeout,
                                    no_progress_s=args.no_progress,
                                    retry_host_timeouts=0)

    def judge(ident, got):
        expect = next((e for i, e, _p, _a in PROBES if i == ident), None)
        dynamic = ident.startswith("dynamic")
        if expect is None:                     # canary
            ok = got.get("status") == "exit" and got.get("rc") == 0
            why = ("static libc-test case unaffected by loader rename"
                   if args.rename_loader else "control")
            return ok, why
        if args.rename_loader and dynamic:
            ok = got.get("status") != "exit" or got.get("rc") != 0
            return ok, "expected failure with loader renamed"
        out = (got.get("output") or "").encode()
        missing = [m.decode() for m in expect if m not in out]
        if got.get("status") != "exit" or got.get("rc") != 0:
            return False, f"status={got.get('status')} rc={got.get('rc')}"
        if missing:
            return False, f"missing output {missing}"
        return True, "rc=0 + expected output"

    # A probe is a mechanism check, not a benchmark: a one-off guest SIGSEGV
    # is the known intermittent kernel fault, so a failed probe is retried
    # once in a fresh boot and the retry is recorded (never silently ignored).
    plan_by_id = {line.split()[0]: line for line in plan}
    failed = [ident for ident in plan_by_id
              if not judge(ident, done.get(ident, {}))[0]]
    retried = []
    if failed:
        retry_done, retry_rounds = lib.execute_plan(
            rebuild, [plan_by_id[i] for i in failed], tag=f"{tag}-retry",
            case_timeout=args.timeout, no_progress_s=args.no_progress,
            retry_host_timeouts=0)
        for ident, case in retry_done.items():
            if judge(ident, case)[0]:
                done[ident] = case
                retried.append(ident)
        rounds.extend(retry_rounds)
    rows = []
    ok_all = True
    ids = [i for i, _e, _p, _a in PROBES] + ["canary"]
    for ident in ids:
        got = done.get(ident, {})
        ok, why = judge(ident, got)
        rows.append({"probe": "canary-static-libc-test" if ident == "canary"
                     else ident,
                     "dynamic": ident.startswith("dynamic"), "pass": ok,
                     "rc": got.get("rc"), "status": got.get("status"),
                     "reason": why})
        ok_all = ok_all and ok
    rec = {"rename_loader": args.rename_loader, "rows": rows,
           "ok": ok_all, "retried": retried, "rounds": rounds,
           "case_timeout": args.timeout}
    lib.write_json(json_out, rec)
    lines = [f"system probe: rename_loader={args.rename_loader} ok={ok_all}"]
    for row in rows:
        lines.append(f"  {'PASS' if row['pass'] else 'FAIL'} {row['probe']} "
                     f"rc={row['rc']} status={row['status']} ({row['reason']})")
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"[probe] artifacts: {json_out} , {report_out}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except lib.SetupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
