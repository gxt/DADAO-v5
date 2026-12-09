#!/usr/bin/env python3
"""run_m5_e2e.py -- arch（cfx_umon）Vast / semihosting 端到端驱动（TESTCASES-073t 迁入）。

本文件由 TESTCASES-073t 从集成驱动目录迁入（M5 gate，TESTCASES-033t）——搬家不改
判据；旧薄 wrapper 已由 TESTCASES-076t 删除。

Runs every program in ``tests/arch/umon/expected.yaml`` through the M5
flat-bin pipeline and compares the observed result against the manifest:

    llvm-mc --triple=dadao-unknown-elf -filetype=obj <prog.s> -> <prog>.o
    llvm-objcopy -O binary --only-section=.text  <prog>.o    -> <prog>.bin
    qemu-system-dadao -machine kaiwu-vast,bootrom-image=<step5/bootrom_step5.bin> \
        -kernel <prog>.bin \
        -semihosting-config enable=on,target=native,chardev=semi \
        -chardev file,id=semi,path=<console> -d cpu -D <log>
                                                             -> host exit code

The bin is loaded at the Vast profile ENTRY by `-kernel`; the Vast BootROM
(`-machine kaiwu-vast,bootrom-image=.dadao/tests/bootrom/step5/bootrom_step5.bin`) starts at reset
0xffff_ffff_0000, runs power -> hmon, hmon installs page tables/PTW and hands
the app to *hypv*.  Tiny has no cfx and is rejected by this driver.  Every vector carries a hand-derived expectation in the
manifest; the expected values come from `.tao/contracts/contract-*.md` +
`spec/`, never from QEMU (see ``tools/testcases/validate_m5_vectors.py``).

Judgement (fail-closed), per case:

  * host exit code == ``expected_exit_code``           (else FAIL)
  * semihosting console == ``expected_console``         (when declared)
  * produced host file == ``expected_file``             (when declared)
  * bootrom effective: first ``-d cpu`` block PC == 0xffff_ffff_0000 and the
    app is observed running in the profile RAM (Vast: hypv, MODE == 3)

Exit status:
  0  all cases PASS
  1  at least one case FAIL
  2  setup error (missing tool / vector / bootrom, zero cases, bad options)

``--inject`` runs the built-in counter-example self-test: it takes a baseline
PASSing case, flips its expected exit code in memory, requires the gate to FAIL,
then restores it and re-runs the whole suite requiring green again.  This proves
the comparison is live (the gate can fail).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("ERROR: PyYAML is required (used elsewhere in the repo)\n")
    sys.exit(2)

REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
)

# Install root (ADR-0016 D9): resolve the host toolchain bin and the test
# artifact (bootrom) directory from the single source of truth
# (tools/infra/paths.py, ADR-0016 D7) instead of hardcoding .work/build.
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "infra"))
import paths as _dadao_paths  # noqa: E402
import writer_guard  # noqa: E402
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "testcases", "lib"))
import machine_profile  # noqa: E402
# arch 载体的失败形态上限（`-d cpu` dump 上限 + 短时限）：与 `tests/arch` 的
# 驱动共用同一份机制（ISS-522）。
sys.path.insert(0, os.path.join(REPO_ROOT, "tests", "arch"))
from common import runlimit  # noqa: E402

_TOOLCHAIN_BIN = str(_dadao_paths.host_toolchain_bin())
_TEST_ARTIFACTS = _dadao_paths.test_artifacts_dir()

# Machine fault exit codes (spec/Kaiwu): monitor 0xC0-0xFF
# (bit5:4 = run mode, bit3:0 = cause index) and other cfx 0x80-0xBF (cfxHA).
# Only the cfx resources the SEE defines get a CFX<..> name
# (spec/DADAO-12 section 1: cfxha 0-5, 15, 32, 33, 61-63); 6-14/16-31/34-60
# are reserved -- a 128+signo guest-death status such as 141 must not become
# CFX13.  Used only to *explain* a mismatch; the primary comparison is exact.
_OTHER_CFX_HA = frozenset((0, 1, 2, 3, 4, 5, 15, 32, 33, 61, 62, 63))

_MONITOR_FAULT_NAMES = {
    0: "CFXTRAP", 1: "CFXMEM", 2: "CFXREG", 3: "CFXESC", 7: "CFXPERM",
    8: "ILLI", 9: "UNDI", 10: "RASOF", 11: "RASUF", 12: "MALIGN",
    13: "IALIGN",
}
FAULT_NAMES = {0xC0 | (mode << 4) | idx: name
               for mode in range(4)
               for idx, name in _MONITOR_FAULT_NAMES.items()}
FAULT_NAMES.update({code: "CFX%d" % (code & 0x3F)
                    for code in range(0x80, 0xC0)
                    if (code & 0x3F) in _OTHER_CFX_HA})

#: gem5 SE ends a guest whose last process took an uncaught fatal signal with
#: the Linux 128+signo status and names the signal in the log.  The qemu
#: engine never prints this line (a guest fault leaves through the monitor
#: segment, not a host signal), so on qemu it is simply "no evidence".
GUEST_SIGNAL_RE = re.compile(
    r"DADAO SE: signal (\d+) terminates the guest \(default action\)")


def guest_signal_death(sim_log, rc):
    """Signal number when ``rc`` is the SE ``128+signo`` guest-death status.

    ``sim_log`` may be a path or raw text; both are accepted, a
    missing/unreadable log is "no evidence".  Only the *last*
    signal-termination line can explain the final status.
    """
    if not sim_log or not 128 < rc <= 128 + 64:
        return None
    if os.path.isfile(sim_log):
        try:
            with open(sim_log, "r", encoding="utf-8",
                      errors="replace") as fh:
                text = fh.read()
        except OSError:
            return None
    else:
        text = sim_log
    sig = rc - 128
    last_sig = None
    for m in GUEST_SIGNAL_RE.finditer(text):
        last_sig = int(m.group(1))
    return sig if last_sig == sig else None


def classify_rc(rc, expected, sim_log=""):
    """(passed, reason) for the guest exit-status channel."""
    if rc == expected:
        return True, "match"
    signal = guest_signal_death(sim_log, rc)
    if signal is not None:
        return False, f"guest died from signal {signal}"
    if rc in FAULT_NAMES:
        return False, f"machine fault {FAULT_NAMES[rc]} (0x{rc:02X})"
    if rc > 128:
        # >192 is outside 128+signo (sig > 64); a reserved cfxha code lands
        # here too and must not be invented as a name.
        sig = rc - 128
        if sig <= 64:
            return False, f"guest died from signal {sig}"
        return False, (f"guest exit 0x{rc:02X} (unrecognised "
                       "machine-fault code)")
    return False, f"rc={rc} != expected {expected}"


DEFAULT_LLVM_MC = os.path.join(_TOOLCHAIN_BIN, "llvm-mc")
DEFAULT_LLVM_OBJCOPY = os.path.join(_TOOLCHAIN_BIN, "llvm-objcopy")
DEFAULT_QEMU = os.path.join(_TOOLCHAIN_BIN, "qemu-system-dadao")
# Vast step5 BootROM, produced by `make build-bootrom` into the test-artifacts
# root; never hardcode the path.
DEFAULT_BOOTROM_VAST = str(_TEST_ARTIFACTS / "bootrom" / "step5" / "bootrom_step5.bin")
DEFAULT_VECTORS_DIR = "tests/arch/umon"
DEFAULT_EXPECTED = "tests/arch/umon/expected.yaml"
DEFAULT_WORK_DIR = str(_TEST_ARTIFACTS / "arch" / "m5-e2e")
DEFAULT_TIMEOUT = runlimit.DEFAULT_TIMEOUT

# Geometry is selected from contracts/machine.yaml + tests/ee-<env>/runtime.yaml
# (through machine_profile) in main().
PROFILE = None
RESET_PC = None
RAM_BASE = None
RAM_SIZE = None
# Tiny has no cfx/mode; Vast runs the body in hypv (mode 3).
HYPV_MODE = 3


def set_profile(name):
    global PROFILE, RESET_PC, RAM_BASE, RAM_SIZE
    PROFILE = machine_profile.load(name)
    RESET_PC = PROFILE.reset_pc
    RAM_BASE = PROFILE.ram_base
    RAM_SIZE = PROFILE["ram_size"]
    return PROFILE


def _defsym_args(prof):
    def h(val):
        return "%#x" % val
    args = [
        "-I", os.path.join(REPO_ROOT, "tests", "shared", "asm"),
        "--defsym", "RAM_BASE=" + h(prof.ram_base),
        "--defsym", "RAM_END=" + h(prof.ram_end),
        "--defsym", "ENTRY=" + h(prof.entry),
        "--defsym", "SP=" + h(prof.sp),
        "--defsym", "BOOTROM_BASE=" + h(prof.bootrom_base),
        "--defsym", "RESET_PC=" + h(prof.reset_pc),
    ]
    # TESTCASES-092t /: the hmon fault-record slot is profile data, so the
    # arch vectors read the cause from it (VA=PA identity) instead of relying on
    # cross-cfx register reads.  Profiles without a monitor define no slot.
    if prof.fault_record is not None:
        args += ["--defsym", "FAULT_RECORD=" + h(prof.fault_record)]
    return args


class CaseResult:
    __slots__ = ("name", "category", "expected", "actual", "passed", "reason",
                 "expected_cause", "cmdline",
                 "console_expected", "console_actual", "console_ok",
                 "bootrom_ok", "bootrom_detail")

    def __init__(self, name, category, expected):
        self.name = name
        self.category = category
        self.expected = expected
        self.actual = None
        self.passed = False
        self.reason = ""
        self.expected_cause = None
        self.cmdline = ""
        # Semihosting console capture (chardev file): expected is None when the
        # manifest declares no console expectation for this case.
        self.console_expected = None
        self.console_actual = None
        self.console_ok = None
        self.bootrom_ok = None
        self.bootrom_detail = ""


def _abspath(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)


def _run(cmd, timeout=None, cwd=None):
    """Run cmd; return (rc, stdout, stderr, timed_out).  The command's own exit
    code is captured directly (no shell pipe, so nothing can swallow it)."""
    try:
        proc = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, cwd=cwd,
        )
        return (
            proc.returncode,
            proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"),
            False,
        )
    except subprocess.TimeoutExpired:
        return None, "", "", True


def _require_exec(path: str, what: str) -> None:
    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        sys.stderr.write(f"ERROR: {what} not found / not executable: {path}\n")
        sys.stderr.write("       run 'make install-host' first\n")
        sys.exit(2)


def load_programs(expected_path: str):
    with open(expected_path, "r", encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    if not isinstance(doc, dict) or not isinstance(doc.get("programs"), list):
        sys.stderr.write(f"ERROR: {expected_path}: missing 'programs' list\n")
        sys.exit(2)
    programs = []
    for entry in doc["programs"]:
        rules = [s for s in entry.get("sources", []) if s.endswith(".S")]
        programs.append({
            "name": entry["name"],
            "category": entry.get("category", "?"),
            "expected": int(entry["expected_exit_code"]),
            "console": entry.get("expected_console"),
            "file": entry.get("expected_file"),
            "cause": entry.get("expected_cause"),
            "source": rules[0] if rules else entry["sources"][0],
        })
    if not programs:
        sys.stderr.write(f"ERROR: {expected_path}: zero programs\n")
        sys.exit(2)
    return programs


def parse_cpu_log(text: str):
    """Return the list of (pc, mode) pairs from a `-d cpu` dump."""
    blocks = []
    pc = None
    for line in text.splitlines():
        m = re.match(r"^PC: ([0-9a-fA-F]+)$", line.strip())
        if m:
            if pc is not None:
                blocks.append((pc, None))
            pc = int(m.group(1), 16)
            continue
        m = re.match(r"^MODE: (\d+)$", line.strip())
        if m and pc is not None:
            blocks.append((pc, int(m.group(1))))
            pc = None
    if pc is not None:
        blocks.append((pc, None))
    return blocks


def check_bootrom(log: str):
    """Return (ok, detail) for the bootrom-effectiveness observation."""
    blocks = parse_cpu_log(log)
    if not blocks:
        return False, "no `-d cpu` dump blocks"
    if blocks[0][0] != RESET_PC:
        return False, f"first PC 0x{blocks[0][0]:x} != reset PC 0x{RESET_PC:x}"
    want_mode = HYPV_MODE if PROFILE.get("cfx", False) else None
    hit = any(
        RAM_BASE <= pc < RAM_BASE + RAM_SIZE
        and (want_mode is None or mode == want_mode)
        for pc, mode in blocks
    )
    if not hit:
        if want_mode is None:
            return False, "application not observed running in Tiny RAM"
        return False, "application not observed running in hypv (MODE==3)"
    return True, "reset PC ok; application entered the profile RAM"


def build_and_run(prog, tools, work_dir, timeout, verbose=False):
    res = CaseResult(prog["name"], prog["category"], prog["expected"])
    res.expected_cause = prog.get("cause")
    src = os.path.join(tools["vectors_dir"], prog["source"])
    if not os.path.isfile(src):
        res.reason = f"source not found: {src}"
        return res

    stem = os.path.splitext(os.path.basename(prog["source"]))[0]
    obj = os.path.join(work_dir, stem + ".o")
    bin_path = os.path.join(work_dir, stem + ".bin")
    console_path = os.path.join(work_dir, stem + ".console")
    cpu_log = os.path.join(work_dir, stem + ".cpu.log")

    # 1. llvm-mc -filetype=obj -> .o
    rc, _out, err, timed = _run(
        [tools["llvm_mc"], "--triple=dadao-unknown-elf", "-filetype=obj"]
        + tools["defsyms"] + [src, "-o", obj])
    if timed or rc != 0:
        res.reason = f"llvm-mc failed (rc={rc})" + (
            f": {err.strip()[:200]}" if err.strip() else "")
        return res

    # 2. llvm-objcopy -O binary --only-section=.text -> .bin
    rc, _out, err, timed = _run(
        [tools["llvm_objcopy"], "-O", "binary", "--only-section=.text",
         obj, bin_path])
    if timed or rc != 0:
        res.reason = f"llvm-objcopy failed (rc={rc})" + (
            f": {err.strip()[:200]}" if err.strip() else "")
        return res

    if tools.get("build_only"):
        res.passed = True
        res.reason = "build-only (no QEMU)"
        return res

    # 3. qemu: bootrom + -kernel bin + semihosting (-chardev capture).
    #    The arch suite is Vast-only: the step5 BootROM goes through
    #    `bootrom-image`; its power -> hmon -> hypv chain enables the PTW
    #    identity map before the body runs.
    for stale in (console_path, cpu_log):
        if os.path.exists(stale):
            os.remove(stale)
    machine_args = ["-machine", "kaiwu-vast,bootrom-image=" + tools["bootrom"]]
    # `-d cpu` needs a bounded window (ISS-465 / run_group.check_debug_window).
    # Keep the reset/bootrom window and the loaded body window: check_bootrom()
    # needs both the RESET_PC block and a RAM/hypv block.
    dfilter = "0x%x+0x%x,0x%x+0x%x" % (
        RESET_PC, PROFILE["bootrom_size"], PROFILE.entry, 0x20000)
    cmd = [
        tools["qemu"],
        *machine_args,
        "-kernel", bin_path,
        "-semihosting-config", "enable=on,target=native,chardev=semi",
        "-chardev", "file,id=semi,path=" + console_path,
        "-display", "none",
        "-nographic",
        "-d", "cpu",
        "-dfilter", dfilter,
        "-D", cpu_log,
    ]
    res.cmdline = " ".join(cmd)
    guarded = runlimit.run(cmd, timeout=timeout, dump=cpu_log, cwd=work_dir)
    if guarded.timed_out:
        res.reason = f"qemu timeout after {guarded.timeout}s"
        runlimit.finish_dump(cpu_log, guarded)
        return res
    if guarded.dump_capped:
        res.reason = (f"`-d cpu` dump {guarded.dump_bytes} B > "
                      f"{runlimit.max_dump_bytes()} B (terminated)")
        runlimit.finish_dump(cpu_log, guarded)
        return res
    if guarded.rss_capped:
        res.reason = (f"qemu RSS > {guarded.rss_limit_mb} MB (RSS_LIMIT, "
                      f"terminated; smaps next to {cpu_log})")
        runlimit.finish_dump(cpu_log, guarded)
        return res
    rc = guarded.rc
    res.actual = rc
    if rc is None:
        res.reason = "qemu did not return an exit code"
        return res

    # 4. observations
    console = b""
    if os.path.exists(console_path):
        with open(console_path, "rb") as fh:
            console = fh.read()
    res.console_actual = console
    log = ""
    if os.path.exists(cpu_log):
        with open(cpu_log, "r", encoding="utf-8", errors="replace") as fh:
            log = fh.read()

    problems = []
    passed_rc, rc_reason = classify_rc(rc, prog["expected"],
                                       console.decode("utf-8", "replace"))
    if not passed_rc:
        problems.append(rc_reason)

    if prog["console"] is not None:
        want = prog["console"].encode("latin-1")
        res.console_expected = want
        res.console_ok = (console == want)
        if not res.console_ok:
            problems.append(f"console={console!r} != {want!r}")

    file_expect = prog.get("file")
    if file_expect:
        fpath = os.path.join(work_dir, file_expect["name"])
        got = None
        if os.path.exists(fpath):
            with open(fpath, "rb") as fh:
                got = fh.read()
        want = str(file_expect["contents"]).encode("latin-1")
        if got != want:
            problems.append(f"file {file_expect['name']}={got!r} != {want!r}")

    ok, detail = check_bootrom(log)
    res.bootrom_ok = ok
    res.bootrom_detail = detail
    if not ok:
        problems.append(f"bootrom: {detail}")

    if problems:
        res.reason = "; ".join(problems)
    else:
        res.passed = True
        res.reason = "match"
    if verbose:
        sys.stdout.write(f"    [bootrom] {detail}\n")
    return res


def case_status(res):
    if res.passed:
        return "PASS"
    if res.reason.startswith("qemu timeout"):
        return "TIMEOUT"
    if res.actual is None:
        return "ERROR"
    return "FAIL"


def write_json(path, profile_name, results):
    rows = []
    for res in results:
        rows.append({
            "case_id": "arch/umon/" + res.name,
            "profile": profile_name,
            "scope": "arch",
            "status": case_status(res),
            "exit": res.actual,
            "arch_visible": {
                "expected_exit": res.expected,
                "console_expected": (res.console_expected.hex()
                                     if res.console_expected is not None
                                     else None),
                "console_actual": (res.console_actual.hex()
                                   if res.console_actual is not None else None),
                "console_ok": res.console_ok,
                "bootrom_ok": res.bootrom_ok,
                "bootrom_detail": res.bootrom_detail,
                "reason": res.reason,
            },
            "note": res.reason,
        })
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"scope": "arch", "profile": profile_name, "cases": rows},
                  fh, indent=1, sort_keys=True)
        fh.write("\n")


def run_suite(programs, tools, work_dir, timeout, verbose=False):
    results = []
    for prog in programs:
        res = build_and_run(prog, tools, work_dir, timeout, verbose)
        actual = "?" if res.actual is None else str(res.actual)
        status = "PASS" if res.passed else "FAIL"
        cause = f" cause={res.expected_cause}" if res.expected_cause else ""
        sys.stdout.write(f"  [qemu] {res.cmdline}\n")
        sys.stdout.write(
            f"  {status}  {res.name}  expected={res.expected} actual={actual} "
            f"exit={actual}{cause}  ({res.reason})\n")
        # Console capture (chardev file) is compared byte-exactly; echo the
        # expected/actual bytes so the comparison is visible in the gate log.
        if res.console_expected is not None:
            verdict = "match" if res.console_ok else "MISMATCH"
            sys.stdout.write(
                f"  console {res.name}  expected={res.console_expected!r} "
                f"actual={res.console_actual!r} {verdict} (byte-exact)\n")
        sys.stdout.flush()
        results.append(res)
    return results


def main():
    ap = argparse.ArgumentParser(
        description="M5 SEE/semihosting end-to-end gate (TESTCASES-033t)")
    ap.add_argument("--llvm-mc", dest="llvm_mc",
                    default=os.environ.get("LLVM_MC", DEFAULT_LLVM_MC))
    ap.add_argument("--llvm-objcopy", dest="llvm_objcopy",
                    default=os.environ.get("LLVM_OBJCOPY", DEFAULT_LLVM_OBJCOPY))
    ap.add_argument("--qemu", default=os.environ.get("QEMU_SYSTEM_DADAO", DEFAULT_QEMU))
    ap.add_argument("--bootrom", default=None,
                    help="bootrom image (default: profile-specific)")
    ap.add_argument("--vectors-dir", default=DEFAULT_VECTORS_DIR)
    ap.add_argument("--expected", default=DEFAULT_EXPECTED)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR)
    ap.add_argument("--timeout", type=int, default=None,
                    help="qemu 时限（秒）；缺省 = $DADAO_ARCH_TIMEOUT 或 %d"
                         % DEFAULT_TIMEOUT)
    ap.add_argument("--only", default=None, help="run a single case by name")
    ap.add_argument("--profile",
                    default=os.environ.get("DADAO_TEST_PROFILE") or "vast",
                    choices=sorted(machine_profile.all_profiles()),
                    help="machine profile (arch is Vast-only; default vast)")
    ap.add_argument("--build-only", action="store_true",
                    help="assemble/objcopy only; do not start QEMU")
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--json-out", default=None,
                    help="optional: write one JSON record per program (GEM5-017t)")
    ap.add_argument("--inject", action="store_true",
                    help="counter-example self-test: flip a baseline-PASSing "
                         "expected exit code and require the gate to FAIL, then "
                         "restore and re-run the whole suite for green")
    writer_guard.add_arguments(ap)
    args = ap.parse_args()
    if args.timeout is None:
        try:
            args.timeout = runlimit.timeout()
        except runlimit.RunLimitError as exc:
            sys.stderr.write("ERROR: %s\n" % exc)
            return 2

    try:
        prof = set_profile(args.profile)
    except machine_profile.ProfileError as exc:
        sys.stderr.write("ERROR: %s\n" % exc)
        return 2
    if not machine_profile.suite_enabled(prof, "arch"):
        sys.stderr.write(
            "ERROR: profile %r does not run the arch suite "
            "(contracts/tests-matrix.yaml; Tiny has no cfx)\n" % prof.name)
        return 2
    bootrom = args.bootrom or DEFAULT_BOOTROM_VAST

    tools = {
        "llvm_mc": _abspath(args.llvm_mc),
        "llvm_objcopy": _abspath(args.llvm_objcopy),
        "qemu": _abspath(args.qemu),
        "bootrom": _abspath(bootrom),
        "vectors_dir": _abspath(args.vectors_dir),
        "defsyms": _defsym_args(prof),
        "build_only": args.build_only,
    }
    expected_path = _abspath(args.expected)
    work_dir = _abspath(args.work_dir)

    _require_exec(tools["llvm_mc"], "llvm-mc")
    _require_exec(tools["llvm_objcopy"], "llvm-objcopy")
    if not args.build_only:
        _require_exec(tools["qemu"], "qemu-system-dadao")
        if not os.path.isfile(tools["bootrom"]):
            sys.stderr.write(
                f"ERROR: bootrom not found: {tools['bootrom']}\n"
                "       run 'make build-bootrom' first (QEMU-047t)\n")
            sys.exit(2)
    if not os.path.isfile(expected_path):
        sys.stderr.write(f"ERROR: expected.yaml not found: {expected_path}\n")
        sys.exit(2)

    # ISS-373: refuse on an active writer, then hash what we read at both ends.
    guard = writer_guard.start_guard(
        args, [tools["llvm_mc"], tools["llvm_objcopy"], tools["qemu"],
               tools["bootrom"]], label="run_m5_e2e")

    os.makedirs(work_dir, exist_ok=True)

    programs = load_programs(expected_path)
    if args.only:
        programs = [p for p in programs if p["name"] == args.only]
        if not programs:
            sys.stderr.write(f"ERROR: no case named {args.only!r}\n")
            sys.exit(2)

    sys.stdout.write(
        f"run_m5_e2e: profile={prof.name} {len(programs)} programs, "
        f"bootrom {tools['bootrom']}, work dir {work_dir}\n")
    results = run_suite(programs, tools, work_dir, args.timeout, args.verbose)

    if args.json_out:
        try:
            write_json(args.json_out, prof.name, results)
        except OSError as exc:
            sys.stderr.write(f"ERROR: cannot write --json-out {args.json_out}: "
                             f"{exc}\n")
            return 2

    failed = [r for r in results if not r.passed]
    sys.stdout.write(
        f"\nResults: {len(results) - len(failed)}/{len(results)} passed, "
        f"{len(failed)} failed\n")

    # ---- counter-example self-test --------------------------------------
    if args.inject:
        passing = [r for r in results if r.passed]
        if not passing:
            sys.stderr.write("INJECT: FAIL -- no baseline-PASSing case to inject into\n")
            return 2
        target = passing[0]
        prog = next(p for p in programs if p["name"] == target.name)
        original = prog["expected"]
        prog["expected"] = (original + 1) % 256
        sys.stdout.write(
            f"\nINJECT: case={target.name} expected {original} -> {prog['expected']}\n")
        inject_res = build_and_run(prog, tools, work_dir, args.timeout, args.verbose)
        sys.stdout.write(
            f"  {'FAIL' if not inject_res.passed else 'PASS'}  {inject_res.name}  "
            f"expected={inject_res.expected} actual={inject_res.actual} "
            f"exit={inject_res.actual}  ({inject_res.reason})\n")
        if inject_res.passed:
            sys.stderr.write(
                "INJECT: FAIL -- gate did NOT detect the wrong expected value "
                "(comparison is not live)\n")
            return 1
        prog["expected"] = original
        sys.stdout.write(
            f"RESTORE: case={target.name} expected back to {original}; "
            f"re-running whole suite\n")
        restored = run_suite(programs, tools, work_dir, args.timeout, args.verbose)
        if any(not r.passed for r in restored):
            sys.stderr.write(
                "INJECT: FAIL -- suite did not go green after restoring the "
                "expected value\n")
            return 1
        sys.stdout.write("INJECT: PASS -- gate reported FAIL on the wrong expected "
                         "value and went green again after restore\n")
        return 0 if writer_guard.finish_guard(guard) else 1

    guard_ok = writer_guard.finish_guard(guard)
    if failed:
        sys.stdout.write("run_m5_e2e: FAIL\n")
        return 1
    if not guard_ok:
        return 1
    sys.stdout.write("run_m5_e2e: PASS\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
