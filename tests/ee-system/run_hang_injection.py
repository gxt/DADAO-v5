#!/usr/bin/env python3
"""run_hang_injection.py — prove a single hung case cannot stop the batch.

Builds two tiny static programs in the runtime directory (not corpus sources):

  hang   : ``while (1);``            -> must be killed by the guest alarm
  canary : ``return 0;``             -> must still run afterwards

The plan is ``hang`` first, then ``canary``.  A PASS means the supervisor
reported ``status=timeout`` for the first and ``rc=0`` for the second, i.e. the
batch continued past the hang.  The driver itself exits non-zero when that does
not hold, so the evidence script can assert the *injection's* verdict.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "tests" / "ee-system"))

import system_lib as lib  # noqa: E402

SOURCES = {
    "hang": "int main(void){for(;;){}return 0;}\n",
    "canary": "int main(void){return 0;}\n",
}


def compile_static(src: Path, out: Path) -> Path:
    clang = lib.toolchain_bin() / "clang"
    builtins = lib.subprocess.run(
        [str(clang), "--target=dadao-unknown-elf", "-print-libgcc-file-name"],
        capture_output=True, text=True).stdout.strip()
    cmd = ([clang, "--target=dadao-unknown-elf"] + lib.musl_include_flags()
           + ["-O2", "-c", str(src), "-o", str(out.with_suffix(".o"))])
    lib.run_checked(cmd, what=f"compile {src.name}")
    lld = lib.toolchain_bin() / "ld.lld"
    lib.run_checked([lld, "-o", str(out),
                     str(lib.musl_src() / "lib" / "crt1.o"),
                     str(out.with_suffix(".o")),
                     "--start-group", str(lib.musl_src() / "lib" / "libc.a"),
                     builtins, "--end-group"], what=f"link {src.name}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-progress", type=float, default=30,
                    help="host watchdog: kill the QEMU group when the "
                         "console makes no progress for this many seconds")
    ap.add_argument("--json-out", required=True)
    ap.add_argument("--report-out", default=None)
    ap.add_argument("--hang-timeout", type=int, default=3)
    args = ap.parse_args()
    json_out = Path(args.json_out).resolve()
    report_out = (Path(args.report_out).resolve() if args.report_out else
                  json_out.with_suffix(".log"))
    work = lib.RUN_ROOT / "injection" / "hang"
    work.mkdir(parents=True, exist_ok=True)
    elfs = {}
    for name, text in SOURCES.items():
        src = work / f"{name}.c"
        src.write_text(text)
        elfs[name] = compile_static(src, work / name)

    entries = lib.standard_entries(dynamic=False,
                                   busybox=lib.busybox_product())
    for name, elf in elfs.items():
        lib.add_case(entries, name, elf)
    plan = [lib.plan_line("hang", args.hang_timeout, "/", "/tests/hang"),
            lib.plan_line("canary", 30, "/", "/tests/canary")]
    init_bytes = lib.build_supervisor().read_bytes()

    def rebuild(remaining):
        ents = list(entries)
        ents.append(lib.Entry("plan", lib.MODE_FILE,
                              ("\n".join(remaining) + "\n").encode()))
        ents.append(lib.Entry("init", lib.MODE_FILE, init_bytes))
        image = lib.RUN_ROOT / "images" / "inject-hang.cpio"
        manifest = lib.build_image(ents, image)
        kernel = lib.build_kernel(image)
        return image, kernel, manifest

    done, rounds = lib.execute_plan(rebuild, plan, tag="inject-hang",
                                    case_timeout=args.hang_timeout + 27,
                                    no_progress_s=args.no_progress)
    hang = done.get("hang", {})
    canary = done.get("canary", {})
    hang_ok = hang.get("status") == "timeout"
    canary_ok = canary.get("status") == "exit" and canary.get("rc") == 0
    ok = hang_ok and canary_ok
    rec = {"hang": hang, "canary": canary, "ok": ok, "rounds": rounds}
    lib.write_json(json_out, rec)
    lines = [f"hang injection: ok={ok}",
             f"  hang:   status={hang.get('status')} rc={hang.get('rc')} "
             f"(want status=timeout)",
             f"  canary: status={canary.get('status')} rc={canary.get('rc')} "
             f"(want exit 0)"]
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except lib.SetupError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
