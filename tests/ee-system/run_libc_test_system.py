#!/usr/bin/env python3
"""run_libc_test_system.py — libc-test on qemu-system + DADAO Linux.

Same corpus, same enumeration, same compile command lines as the qemu-user
driver: this script **invokes** ``tests/ee-user/run_libc_test_user.py`` (it does
not re-implement the corpus view) and reuses the ELFs that run produced.  The
only new layer is the execution backend:

  user driver (qemu-user, one process per case)
      -> run.json: case id, class, ELF path
  this driver (qemu-system, one boot per link mode)
      -> test initramfs with every ELF under /tests
      -> guest supervisor runs each ELF in its own process with its own alarm
      -> per-case verdict from the guest exit status (the case's own t_status)

Alignment: every case present in both runs is compared one by one; a case that
passes in one round and not in the other is a difference with a classification
and its console evidence.  Structural exclusions and build-time known-fails are
carried over verbatim from the user driver (they never reach an ELF).

Usage:
  python3 tests/ee-system/run_libc_test_system.py --mode static
  python3 tests/ee-system/run_libc_test_system.py --mode dynamic \
      --baseline-json <existing run.json> --baseline-work <its work dir>

Exit status: 0 = the system round ran and every comparable case aligned;
1 = at least one difference (or a missing/unterminated case); 2 = setup error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "tests" / "ee-system"))
sys.path.insert(0, str(_REPO / "tests" / "ee-user"))

import system_lib as lib  # noqa: E402


def run_user_driver(mode: str, work: Path, json_out: Path, jobs: int,
                    filt: str | None, log: Path,
                    src: str | None = None) -> dict:
    driver = _REPO / "tests" / "ee-user" / "run_libc_test_user.py"
    cmd = [sys.executable, str(driver), "--link-mode", mode,
           "--work-dir", str(work), "--json-out", str(json_out),
           "--jobs", str(jobs), "--allow-concurrent"]
    if filt:
        cmd += ["--filter", filt]
    if src:
        cmd += ["--src", src]
    print(f"[system] user baseline: {' '.join(cmd)}", flush=True)
    lib.run_checked(cmd, what=f"libc-test user driver ({mode})", log=log,
                    ok_codes=(0, 1))
    return lib.read_json(json_out)


def guest_id(cid: str) -> str:
    return cid.replace("/", "__")


def collect_plan(record: dict, mode: str, timeout: int,
                 entries: list, plan: list, mapping: dict) -> tuple[int, list]:
    """Copy every built ELF into the image and apportion the plan."""
    runnable = 0
    carried = []
    seen: dict[str, str] = {}
    for case in record["cases"]:
        cid = case["case"]
        gid = guest_id(cid)
        if gid in seen:
            raise lib.SetupError(f"guest id collision: {cid} / {seen[gid]}")
        seen[gid] = cid
        elf = case.get("elf") or ""
        if not elf or not os.path.isfile(elf):
            carried.append({"case": cid, "baseline": case.get("klass"),
                            "reason": case.get("reason", ""),
                            "system": "not-built"})
            continue
        outdir = Path(elf).parent
        helpers = sorted(outdir.glob("*.so")) if mode == "dynamic" else []
        lib.add_case(entries, gid, Path(elf), helpers,
                     mirror_functional=(cid.startswith("functional/")))
        plan.append(lib.plan_line(gid, timeout, "/tests", f"/tests/{gid}"))
        mapping[gid] = cid
        runnable += 1
    return runnable, carried


def compare(record: dict, parsed: dict, mapping: dict, mode: str) -> dict:
    base = {c["case"]: c for c in record["cases"]}
    rows = []
    diffs = []
    for gid, cid in sorted(mapping.items()):
        case = base[cid]
        got = parsed["cases"].get(gid)
        base_class = case.get("klass")
        base_pass = base_class == "pass"
        if got is None:
            sys_class, sys_status, out = "missing", "missing", ""
        else:
            sys_class = lib.system_class(got["rc"], got["status"])
            sys_status = got["status"]
            out = got.get("output", "")
        sys_pass = sys_class == "pass"
        differs = base_pass != sys_pass
        row = {
            "case": cid,
            "baseline": base_class,
            "system": sys_class,
            "system_status": sys_status,
            "rc": (got or {}).get("rc"),
            "differs": differs,
            "first_error": first_error(out),
            "console_evidence": evidence_line(cid, out),
        }
        rows.append(row)
        if differs:
            ce = evidence_line(cid, out)
            if not ce and sys_status == "signal":
                ce = f"guest signal rc={(got or {}).get('rc')}"
            diffs.append(dict(row, classification=classify(row, out),
                              classification_evidence=ce,
                              evidence=out[-600:]))
    # Cases the user round never built (compile/link blocked, known-fail at
    # compile time) stay non-pass on both sides; they are listed, not aligned.
    carried = [c for c in record["cases"]
               if not c.get("elf") or not os.path.isfile(c.get("elf") or "")]
    counts = {k: sum(1 for r in rows if r["system"] == k)
              for k in ("pass", "fail", "blocked", "missing")}
    return {
        "mode": mode,
        "baseline_total": len(record["cases"]),
        "compared": len(rows),
        "counts": counts,
        "baseline_counts": record.get("counts", {}),
        "differences": len(diffs),
        "rows": rows,
        "diff_rows": diffs,
        "carried": [{"case": c["case"], "baseline": c.get("klass"),
                     "reason": c.get("reason", "")} for c in carried],
    }


def first_error(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines:
        if re.search(r"error|fail|FAIL|assert|Errno|errno", line):
            return line[:300]
    # A host-timeout has no case output; its ``output`` is the console tail at
    # the wedge, so the last non-empty line *is* the kernel evidence.
    return lines[-1][:300] if lines else ""


#: Image gaps that the first rounds exposed: libc-test's popen/vfork cases run
#: ``kill``/``test`` through /bin/sh, and the sem_open/shm_open cases need
#: /dev/shm.  These are *image* differences, not kernel semantics.
SHELL_APPLET_CASES = {"functional/popen", "functional/vfork"}
SHM_CASES = {"functional/sem_open", "functional/pthread_cancel-points",
             "regression/sem_close-unmap"}


def evidence_line(cid: str, out: str) -> str:
    """The one console line that decides *this* case's classification."""
    lines = [line.strip() for line in out.splitlines() if line.strip()]

    def find(pred):
        return next((line for line in lines if pred(line)), "")

    if cid in SHELL_APPLET_CASES:
        line = find(lambda x: "kill: not found" in x or "test: not found" in x)
        if line:
            return line
    if cid in SHM_CASES:
        line = find(lambda x: ("sem_open" in x or "shm_open" in x
                               or "could not open sem" in x))
        if line:
            return line
    line = find(lambda x: "Function not implemented" in x or "ENOSYS" in x)
    if line:
        return line
    line = find(lambda x: ("die mode=" in x or "page-table cause" in x
                           or "succeeded despite rlimit" in x))
    if line:
        return line
    line = find(lambda x: "kill: not found" in x or "test: not found" in x)
    if line:
        return line
    return first_error(out) or (lines[-1] if lines else "")


def classify(row: dict, out: str) -> str:
    """Per-case classification from the case's own console lines.

    There is no blanket "kernel" fallback: a case that matches no rule is
    ``未分类（需查因）`` and must be investigated, so a wrong image gap cannot
    be reported as a kernel defect (or vice versa).
    """
    cid = row["case"]
    low = out.lower()
    if cid in SHELL_APPLET_CASES and ("kill: not found" in low
                                      or "test: not found" in low):
        return "镜像环境差异"
    if cid in SHM_CASES and ("could not open sem" in low
                             or "shm_open" in low
                             or "no such file or directory" in low):
        return "镜像环境差异"
    if "function not implemented" in low or "enosys" in low:
        return "内核语义差异"
    if "die mode=" in low or "page-table cause" in low:
        return "内核语义差异"
    if "succeeded despite rlimit" in low:
        return "内核语义差异"
    if row["system"] == "missing":
        return "镜像环境差异"
    if row["system_status"] == "host-timeout":
        # Host watchdog fired: the kernel stopped issuing case markers.  With
        # a kernel console tail (K3/K4/die) that is a kernel wedge; without one
        # it is left unclassified instead of being guessed.
        if ("die mode=" in low or "page-table cause" in low
                or "k3 pf:" in low or "k4 umon->smon" in low
                or "k2 async user" in low):
            return "内核语义差异"
        return "未分类（host-timeout 无内核证据）"
    if row["system_status"] == "timeout":
        # A guest alarm timeout is only "case not applicable" when the console
        # shows no kernel fault.  A timeout with a kernel fault storm
        # (K3/K4/die) is the kernel failing to make progress, not the case.
        if ("k3 pf:" in low or "k4 umon->smon" in low
                or "die mode=" in low or "page-table cause" in low):
            return "内核语义差异"
        return "用例本身不适用"
    if row["system_status"] == "signal":
        # The guest died on a signal the kernel delivered; the supervisor
        # recorded the signal number.  No image path matches.
        return "内核语义差异"
    if row["baseline"] == "known-fail":
        return "用例本身不适用"
    return "未分类（需查因）"


def render(rec: dict, boot: dict, paths: dict) -> str:
    lines = [
        f"libc-test system round: mode={rec['mode']}",
        f"  baseline: {paths['baseline_json']} (user driver, qemu-user)",
        f"  image: {paths['image']}  kernel: {paths['kernel']}",
        f"  boot rc={boot['rc']} timed_out={boot['timed_out']} "
        f"survivors={boot['survivors']} console={boot['log']}",
        f"  baseline cases={rec['baseline_total']} compared={rec['compared']} "
        f"system pass={rec['counts']['pass']} fail={rec['counts']['fail']} "
        f"blocked={rec['counts']['blocked']} missing={rec['counts']['missing']}",
        f"  differences={rec['differences']} "
        f"(baseline counts: {rec['baseline_counts']})",
    ]
    if rec["carried"]:
        lines.append(f"  carried over (no ELF, same non-pass on both rounds): "
                     f"{len(rec['carried'])}")
        for c in rec["carried"]:
            lines.append(f"    CARRIED {c['baseline']:10s} {c['case']} "
                         f"({c['reason'][:120]})")
    for d in rec["diff_rows"]:
        lines.append(f"  DIFF {d['baseline']} -> {d['system']} {d['case']} "
                     f"[{d['classification']}] {d['first_error'][:160]}")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=("static", "dynamic"), required=True)
    ap.add_argument("--work-root", default=str(lib.RUN_ROOT / "libc-test"))
    ap.add_argument("--baseline-json", default=None,
                    help="reuse an existing user-driver run.json (skips the "
                         "baseline run and its rebuild)")
    ap.add_argument("--baseline-work", default=None,
                    help="work dir that produced --baseline-json (needed only "
                         "to rebuild; the ELF paths are in the JSON)")
    ap.add_argument("--timeout", type=int, default=60,
                    help="per-case guest timeout (seconds)")
    ap.add_argument("--jobs", type=int, default=lib.JOBS)
    ap.add_argument("--filter", default=None, help="pilot subset (user driver)")
    ap.add_argument("--src", default=None,
                    help="override the libc-test corpus tree for the baseline "
                         "run (injection runs use a runtime copy; the shared "
                         "checkout is never edited)")
    ap.add_argument("--system-src", default=None,
                    help="build the *system* ELFs from this corpus tree while "
                         "comparing against the original --baseline-json "
                         "(injection: one case rebuilt from a patched copy)")
    ap.add_argument("--tag", default=None,
                    help="console/run tag (default: --json-out stem) so phases "
                         "cannot overwrite each other's round-0 console")
    ap.add_argument("--no-progress", type=float, default=25,
                    help="host watchdog: kill the QEMU group when the "
                         "console makes no progress for this many seconds")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--report-out", default=None)
    ap.add_argument("--skip-boot", action="store_true",
                    help="build image/kernel only (diagnostics)")
    args = ap.parse_args()
    started = time.time()

    lib.require_headroom()
    work = Path(args.work_root).resolve() / args.mode
    json_out = Path(args.json_out).resolve()
    report_out = (Path(args.report_out).resolve() if args.report_out else
                  json_out.with_suffix(".log"))
    log_dir = lib.RUN_ROOT / "log"
    log_dir.mkdir(parents=True, exist_ok=True)

    if args.baseline_json:
        baseline = lib.read_json(Path(args.baseline_json))
    else:
        baseline_json = work / "user-baseline.json"
        baseline = run_user_driver(args.mode, work, baseline_json, args.jobs,
                                   args.filter, log_dir / f"user-{args.mode}.log",
                                   src=args.src)
    if args.system_src:
        sysrec = run_user_driver(args.mode, work / "system-src",
                                 work / "system-src.json", args.jobs,
                                 args.filter,
                                 log_dir / f"user-{args.mode}-system-src.log",
                                 src=args.system_src)
    else:
        sysrec = baseline

    entries = lib.standard_entries(dynamic=(args.mode == "dynamic"),
                                   busybox=lib.busybox_product())
    plan: list[str] = []
    mapping: dict[str, str] = {}
    runnable, carried = collect_plan(sysrec, args.mode, args.timeout,
                                     entries, plan, mapping)
    if runnable == 0:
        raise lib.SetupError("no case produced an ELF to run")
    base_entries = entries
    init_bytes = lib.build_supervisor().read_bytes()

    def rebuild(remaining):
        ents = list(base_entries)
        ents.append(lib.Entry("plan", lib.MODE_FILE,
                              ("\n".join(remaining) + "\n").encode()))
        ents.append(lib.Entry("init", lib.MODE_FILE, init_bytes))
        image = lib.RUN_ROOT / "images" / f"libc-{args.mode}.cpio"
        manifest = lib.build_image(ents, image)
        kernel = lib.build_kernel(image)
        return image, kernel, manifest

    image, kernel, manifest = rebuild(plan)
    print(f"[system] {args.mode}: {runnable} case(s) in {manifest['entries']} "
          f"image entries, {manifest['bytes']} B; kernel {kernel}", flush=True)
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
        print(f"ERROR: {len(missing)} planned case(s) never reported: "
              f"{missing[:10]}", file=sys.stderr)
        return 1

    rec = compare(baseline, parsed, mapping, args.mode)
    rec["case_timeout"] = args.timeout
    rec["no_progress"] = args.no_progress
    rec["wall_seconds"] = round(time.time() - started, 1)
    rec["image_manifest"] = manifest
    rec["rounds"] = rounds
    rec["host_timeouts"] = [gid for gid, c in done.items()
                            if c.get("status") == "host-timeout"]
    rec["paths"] = {"baseline_json": args.baseline_json or str(work / "user-baseline.json"),
                    "image": str(image), "kernel": str(kernel)}
    boot_meta = rounds[-1]["boot"] if rounds else {}
    lib.write_json(json_out, rec)
    report = render(rec, boot_meta, rec["paths"])
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text(report, encoding="utf-8")
    print(report, end="")
    print(f"[system] artifacts: {json_out} , {report_out}")
    return 0 if rec["differences"] == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except lib.SetupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
