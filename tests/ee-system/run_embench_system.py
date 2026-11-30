#!/usr/bin/env python3
"""run_embench_system.py — Embench-IoT on qemu-system + DADAO Linux.

Mirror of ``run_libc_test_system.py`` for the Embench corpus:

* enumeration, compile flags, opt levels and the board shim stay in
  ``tests/ee-user/run_embench_user.py`` (invoked, never copied);
* the system round boots **all** built ELFs in one image (static by default,
  ``--mode dynamic`` also accepted);
* a system PASS keeps the benchmark's own oracle: guest exit 0 **and** the
  three board markers (``[board:init/start/stop]``);
* the benchmark's timing numbers are recorded from the console and never
  asserted (ADR-0058 D5).

Exit status: 0 = every comparable case aligned; 1 = a difference/missing case;
2 = setup error.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "tests" / "ee-system"))
sys.path.insert(0, str(_REPO / "tests" / "ee-user"))

import system_lib as lib  # noqa: E402

BOARD_MARKERS = (b"[board:init]", b"[board:start]", b"[board:stop]")


def run_user_driver(mode: str, work: Path, json_out: Path, jobs: int,
                    log: Path) -> dict:
    driver = _REPO / "tests" / "ee-user" / "run_embench_user.py"
    cmd = [sys.executable, str(driver), "--link-mode", mode,
           "--work-dir", str(work), "--json-out", str(json_out),
           "--jobs", str(jobs), "--allow-concurrent"]
    print(f"[system] user baseline: {' '.join(cmd)}", flush=True)
    lib.run_checked(cmd, what=f"embench user driver ({mode})", log=log,
                    ok_codes=(0, 1))
    return lib.read_json(json_out)


def gid(bench: str, opt: str) -> str:
    return f"embench__{bench}__{opt}"


def build_plan(record: dict, timeout: int, entries: list, plan: list,
               mapping: dict) -> int:
    n = 0
    for case in record["cases"]:
        elf = case.get("elf") or ""
        if not elf or not (Path(elf).is_file()):
            continue
        ident = gid(case["benchmark"], case["opt"])
        lib.add_case(entries, ident, Path(elf))
        plan.append(lib.plan_line(ident, timeout, "/tests", f"/tests/{ident}"))
        mapping[ident] = case
        n += 1
    return n


def compare(record: dict, parsed: dict, mapping: dict, mode: str) -> dict:
    rows, diffs = [], []
    for ident, case in sorted(mapping.items()):
        got = parsed["cases"].get(ident)
        base_pass = case.get("klass") == "pass"
        if got is None:
            sys_class, status, out = "missing", "missing", ""
        else:
            sys_class = lib.system_class(got["rc"], got["status"])
            status = got["status"]
            out = got.get("output", "")
            if sys_class == "pass":
                missing = [m.decode() for m in BOARD_MARKERS
                           if m.decode() not in out]
                if missing:
                    sys_class = "fail"
        sys_pass = sys_class == "pass"
        differs = base_pass != sys_pass
        row = {"benchmark": case["benchmark"], "opt": case["opt"],
               "baseline": case.get("klass"), "system": sys_class,
               "system_status": status, "rc": (got or {}).get("rc"),
               "differs": differs,
               # recorded, never asserted (ADR-0058 D5)
               "timing_lines": [ln for ln in out.splitlines()
                                if "board:" not in ln][-6:]}
        rows.append(row)
        if differs:
            diffs.append(dict(row, classification=classify(row),
                              evidence=out[-600:]))
    counts = {k: sum(1 for r in rows if r["system"] == k)
              for k in ("pass", "fail", "blocked", "missing")}
    return {"mode": mode, "baseline_total": len(record["cases"]),
            "compared": len(rows), "counts": counts,
            "baseline_counts": record.get("counts", {}),
            "differences": len(diffs), "rows": rows, "diff_rows": diffs}


def classify(row: dict) -> str:
    if row["system"] in ("missing", "blocked"):
        return "镜像环境差异"
    if row["system_status"] == "signal":
        return "内核语义差异"
    return "内核语义差异"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=("static", "dynamic"), default="static")
    ap.add_argument("--work-root", default=str(lib.RUN_ROOT / "embench"))
    ap.add_argument("--baseline-json", default=None)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--jobs", type=int, default=lib.JOBS)
    ap.add_argument("--tag", default=None,
                    help="console/run tag (default: --json-out stem)")
    ap.add_argument("--no-progress", type=float, default=300,
                    help="host watchdog: kill the QEMU group when the "
                         "console makes no progress for this many seconds")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--report-out", default=None)
    ap.add_argument("--skip-boot", action="store_true")
    args = ap.parse_args()
    started = time.time()

    lib.require_headroom()
    work = Path(args.work_root).resolve() / args.mode
    json_out = Path(args.json_out).resolve()
    report_out = (Path(args.report_out).resolve() if args.report_out else
                  json_out.with_suffix(".log"))
    log = lib.RUN_ROOT / "log" / f"embench-user-{args.mode}.log"
    if args.baseline_json:
        baseline = lib.read_json(Path(args.baseline_json))
    else:
        baseline = run_user_driver(args.mode, work,
                                   work / "user-baseline.json", args.jobs, log)

    entries = lib.standard_entries(dynamic=(args.mode == "dynamic"),
                                   busybox=lib.busybox_product())
    plan: list[str] = []
    mapping: dict[str, dict] = {}
    n = build_plan(baseline, args.timeout, entries, plan, mapping)
    if n == 0:
        raise lib.SetupError("no Embench case produced an ELF")
    if len(plan) != 38 and args.mode == "static":
        print(f"[system] NOTE: {len(plan)} cases (expected 38 for 19 x O0/O2)",
              flush=True)
    init_bytes = lib.build_supervisor().read_bytes()

    def rebuild(remaining):
        ents = list(entries)
        ents.append(lib.Entry("plan", lib.MODE_FILE,
                              ("\n".join(remaining) + "\n").encode()))
        ents.append(lib.Entry("init", lib.MODE_FILE, init_bytes))
        image = lib.RUN_ROOT / "images" / f"embench-{args.mode}.cpio"
        manifest = lib.build_image(ents, image)
        kernel = lib.build_kernel(image)
        return image, kernel, manifest

    image, kernel, manifest = rebuild(plan)
    print(f"[system] {args.mode}: {n} case(s); image {manifest['bytes']} B; "
          f"kernel {kernel}", flush=True)
    if args.skip_boot:
        return 0
    tag = args.tag or json_out.stem
    done, rounds = lib.execute_plan(rebuild, plan, tag=tag,
                                    case_timeout=args.timeout,
                                    no_progress_s=args.no_progress)
    parsed = {"cases": done, "done": all(
        line.split()[0] in done for line in plan)}
    missing = lib.missing_cases(list(mapping), parsed)
    if missing:
        print(f"ERROR: {len(missing)} planned case(s) missing: {missing[:10]}",
              file=sys.stderr)
        return 1
    rec = compare(baseline, parsed, mapping, args.mode)
    rec["case_timeout"] = args.timeout
    rec["no_progress"] = args.no_progress
    rec["wall_seconds"] = round(time.time() - started, 1)
    rec["image_manifest"] = manifest
    rec["rounds"] = rounds
    rec["host_timeouts"] = [gid for gid, c in done.items()
                            if c.get("status") == "host-timeout"]
    boot_meta = rounds[-1]["boot"] if rounds else {}
    lib.write_json(json_out, rec)
    lines = [f"embench system round: mode={args.mode}",
             f"  image={image} kernel={kernel}",
             f"  boot rc={boot_meta['rc']} timed_out={boot_meta['timed_out']} "
             f"survivors={boot_meta['survivors']}",
             f"  compared={rec['compared']} pass={rec['counts']['pass']} "
             f"fail={rec['counts']['fail']} blocked={rec['counts']['blocked']} "
             f"missing={rec['counts']['missing']} "
             f"differences={rec['differences']}",
             f"  baseline counts: {rec['baseline_counts']}"]
    for d in rec["diff_rows"]:
        lines.append(f"  DIFF {d['baseline']} -> {d['system']} "
                     f"{d['benchmark']} (-{d['opt']}) [{d['classification']}]")
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"[system] artifacts: {json_out} , {report_out}")
    return 0 if rec["differences"] == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except lib.SetupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
