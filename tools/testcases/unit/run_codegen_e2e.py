#!/usr/bin/env python3
"""run_codegen_e2e.py -- M3 CodeGen end-to-end gate (INTEG-012t).

Runs every program in ``toolchain/tests/unit/llvm/codegen/expected.yaml`` through the frozen M3
single-TU pipeline and compares the **guest process exit code** against the
independently-derived expected value (it does NOT rely on lit exit codes):

    llc -march=dadao <prog.ll>                 -> <prog>.s
    cat crt0_user.s <prog>.s -> <prog>.s     (single TU; the stub is
                                                 re-targeted at `.text` so the
                                                 `call main` resolves without a
                                                 linker -- see _read_raw_crt0;
                                                 program globals are localized
                                                 -- see _localize_defined_globals)
    llvm-mc --triple=dadao -filetype=obj       -> <prog>.o
    llvm-objcopy -O binary --only-section=.text.start --only-section=.text
                                               -> <prog>.bin
    prepend profile.kernel_reserved zero bytes (Tiny M19: reserved = 0)
    timeout N qemu-system-dadao -M kaiwu-tiny \
            -bios <fixed 8 KiB BootROM firmware> -kernel <prog>.bin \
            -semihosting-config enable=on,target=native \
            -display none -nographic
                                               -> process exit code == guest exit code

The `-bios` image is the fixed Kaiwu-Tiny BootROM firmware built by
``make build-bootrom`` -- the only image the Tiny `-bios` option accepts
(spec/Kaiwu; m13-testcases-036 removed the legacy 56-byte flat
BootROM firmware).  The raw `-kernel` application path is unchanged.

The startup stub calls ``@main`` and reports the returned value (rd8) through
the semihosting ``SYS_EXIT`` service; the guest exit code is the low byte
(ADR-0003 D5 single TU; ADR-0020 D8: SYS_EXIT replaces the legacy MMIO halt device,
ADR-0004 D3 superseded).  ``-semihosting-config enable=on,target=native`` is
required so the SYS_EXIT status reaches the host ``$?`` (ADR-0020 D7: the
harness explicitly enables ``native``).

Judgement (fail-closed):
  * guest exit code == expected          -> PASS
  * guest exit code != expected          -> FAIL (mismatch / machine fault)
  * qemu timeout / build-step non-zero   -> FAIL

Exit status:
  0  all cases PASS
  1  at least one case FAIL
  2  setup error (missing tool/vector, zero cases executed, bad options)

``--inject`` runs a built-in counter-example self-test: it takes a baseline
PASSing case, flips its expected value in memory, and requires that the gate
then reports FAIL.  This proves the comparison is live (the gate can fail).
"""

from __future__ import annotations

import argparse
import os
import re
import struct
import subprocess
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("ERROR: PyYAML is required (used elsewhere in the repo)\n")
    sys.exit(2)

# 本文件在 `tools/testcases/unit/run_codegen_e2e.py`（TESTCASES-076t 从集成驱动目录迁入）⇒ 仓库根在 3 层之上。
REPO_ROOT = os.path.normpath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
)

# Install root (ADR-0016 D9): resolve the host toolchain bin from the single
# source of truth (D7, tools/infra/paths.py) instead of hardcoding .work/build.
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "infra"))
import paths as _dadao_paths  # noqa: E402
import writer_guard  # noqa: E402
sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "testcases", "lib"))
import machine_profile  # noqa: E402

_PROFILE = machine_profile.load()
RAW_PREFIX = _PROFILE.entry - _PROFILE.get("kernel_base", _PROFILE.entry)
_DEFSYMS = [
    "--defsym", "__stack_top=%#x" % _PROFILE.sp,
    "--defsym", "__exit_block=%#x" % _PROFILE.exit_block,
    "--defsym", "__bss_start=0",
    "--defsym", "__bss_end=0",
]

_TOOLCHAIN_BIN = str(_dadao_paths.host_toolchain_bin())

# Machine fault exit codes (spec/Kaiwu): monitor 0xC0-0xFF
# (bit5:4 = run mode, bit3:0 = cause index) and other cfx 0x80-0xBF
# (bit5:0 = cfxHA).  Only the cfx resources the SEE defines get a CFX<..>
# name (spec/DADAO-12 section 1: cfxha 0-5, 15, 32, 33, 61-63); 6-14/16-31/
# 34-60 are reserved -- a 128+signo guest-death status such as 141 must not
# become CFX13.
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
#: engine never prints this line, so there it is simply "no evidence".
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
    """(passed, reason) for the guest exit-status channel.

    A machine fault is classified *before* the expected-value comparison, so
    a faulting guest can never be a PASS even if an expected value were wrong
    (``load_programs`` also rejects such values).
    """
    signal = guest_signal_death(sim_log, rc)
    if signal is not None:
        return False, f"guest died from signal {signal}"
    if rc in FAULT_NAMES:
        return False, f"machine fault {FAULT_NAMES[rc]} (0x{rc:02X})"
    if rc > 128:
        sig = rc - 128
        if sig <= 64:
            return False, f"guest died from signal {sig}"
        return False, (f"guest exit 0x{rc:02X} (unrecognised "
                       "machine-fault code)")
    if rc == expected:
        return True, "match"
    return False, "exit code mismatch"


DEFAULT_LLC = os.path.join(_TOOLCHAIN_BIN, "llc")
DEFAULT_LLVM_MC = os.path.join(_TOOLCHAIN_BIN, "llvm-mc")
DEFAULT_LLVM_OBJCOPY = os.path.join(_TOOLCHAIN_BIN, "llvm-objcopy")
DEFAULT_QEMU = os.path.join(_TOOLCHAIN_BIN, "qemu-system-dadao")
# Fixed Kaiwu-Tiny BootROM firmware (`make build-bootrom`; the same image
# `bootrom-image` takes, spec/Kaiwu). Resolved through the single
# source of truth for test artifacts (ADR-0016 D6/D7, tools/infra/paths.py), the
# same way toolchain/tests/unit/llvm/e2e/lit/lit.cfg.py's `%bootrom` is.  m13-testcases-036:
# the legacy 56-byte `-bios` blob is no longer used by this gate.
DEFAULT_BOOTROM = str(_dadao_paths.test_artifacts_dir() / "bootrom" / "tiny"
                      / "bootrom_tiny.bin")
DEFAULT_CRT0 = "tests/ee-user/crt0_user.s"
DEFAULT_VECTORS_DIR = "toolchain/tests/unit/llvm/codegen"
DEFAULT_EXPECTED = "toolchain/tests/unit/llvm/codegen/expected.yaml"
# Work dir under the SDK test-artifacts root (ADR-0016 D6), resolved through
# the single source of truth (D7, tools/infra/paths.py); never hardcoded.
DEFAULT_WORK_DIR = str(_dadao_paths.test_artifacts_dir() / "codegen-e2e")
DEFAULT_TIMEOUT = 30


class CaseResult:
    __slots__ = ("name", "category", "expected", "actual", "passed", "reason")

    def __init__(self, name, category, expected):
        self.name = name
        self.category = category
        self.expected = expected
        self.actual = None
        self.passed = False
        self.reason = ""


def _abspath(path: str) -> str:
    return path if os.path.isabs(path) else os.path.join(REPO_ROOT, path)


def _run(cmd, timeout=None):
    """Run cmd; return (rc, stdout, stderr, timed_out).

    rc is None when the command timed out.  The command's own exit code is
    captured directly (no shell pipe, so nothing can swallow it).
    """
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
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


# ``crt0_user.s`` places ``_start`` in ``.text.start`` so the linked-ELF
# pipelines can pin the stub at the profile's ROM base.  The raw pipeline has no
# linker: it assembles crt0+program as ONE translation unit and extracts bytes
# with objcopy, which does not apply relocations.  A cross-section
# ``call [rb0, main]`` would therefore stay unrelocated (imm 0 => the guest
# calls itself forever, surfacing as the RASOF monitor fault 0xFA).
_CRT0_TEXT_START_RE = re.compile(
    r'^(?P<indent>[ \t]*)\.section[ \t]+\.text\.start\b', re.MULTILINE)


def _read_raw_crt0(path: str) -> str:
    """Return crt0 text re-targeted at ``.text`` for the raw single-TU build."""
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    # Only the section *name* is rewritten; the flags/type of the original
    # directive are kept verbatim.
    rewritten, count = _CRT0_TEXT_START_RE.subn(
        lambda m: m.group("indent") + ".section\t.text", text)
    if count != 1:
        raise ValueError(
            f"{path}: expected exactly one '.section .text.start' directive, "
            f"found {count} (raw pipeline needs the stub in .text)")
    return rewritten


# ``llc`` marks every externally visible program function ``.globl``: ``main``
# plus any helper the IR leaves at external linkage (``add3``, ``sum18`` ...).
# ``m14-llvm-007`` keeps emitting a relocation for a *global* symbol even when
# it is defined in the same section (the linked-ELF pipelines need that: the
# linker must be able to interpose, e.g. crt0's ``call [rb0, main]``).  The raw
# pipeline has no linker and ``objcopy`` does not apply relocations, so every
# program-defined global must become TU-local before crt0+program is assembled:
# a ``.local`` symbol in the same section is resolved by the assembler itself.
# Names that are *not* defined in the text stay ``.globl`` (externally
# declared); if one were referenced, the SHT_RELA check below still fails
# closed, so no unresolved relocation can slip through silently.
_GLOBL_DIRECTIVE_RE = re.compile(
    r'^(?P<indent>[ \t]*)\.globl(?P<sep>[ \t]+)'
    r'(?P<name>[A-Za-z_.$][A-Za-z0-9_.$]*)(?P<tail>[ \t]*(?:@@[^\n]*)?)$',
    re.MULTILINE)
_LABEL_DEFINITION_RE = re.compile(
    r'^[ \t]*(?P<name>[A-Za-z_.$][A-Za-z0-9_.$]*)[ \t]*:', re.MULTILINE)


def _localize_defined_globals(text: str) -> str:
    """Rewrite ``.globl`` of TU-defined symbols to ``.local`` (raw pipeline).

    Only names defined in ``text`` are rewritten; a ``.globl`` naming an
    undefined (external) symbol is left alone.  The rewrite is textual and
    per-symbol (``llc`` emits one name per directive), so an unexpected form is
    left untouched and the post-assembly SHT_RELA check reports it as an
    unresolved relocation instead of being silently "fixed".
    """
    defined = {m.group("name") for m in _LABEL_DEFINITION_RE.finditer(text)}

    def _repl(match):
        if match.group("name") not in defined:
            return match.group(0)
        return (match.group("indent") + ".local" + match.group("sep")
                + match.group("name") + match.group("tail"))

    return _GLOBL_DIRECTIVE_RE.sub(_repl, text)


def _elf_relocation_section_types(path: str):
    """Return the ELF section types of relocation sections (SHT_REL*/RELR).

    ``None`` means the file is not an ELF64 object.  An empty list means the
    object is fully resolved -- the invariant the raw pipeline needs.
    """
    with open(path, "rb") as fh:
        data = fh.read()
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2:
        return None
    endian = "<" if data[5] == 1 else ">"
    shoff = struct.unpack_from(endian + "Q", data, 0x28)[0]
    shentsize, shnum = struct.unpack_from(endian + "HH", data, 0x3A)
    types = []
    for i in range(shnum):
        sh_type = struct.unpack_from(endian + "I", data,
                                     shoff + i * shentsize + 4)[0]
        if sh_type == 4:       # SHT_RELA
            types.append("SHT_RELA")
        elif sh_type == 9:     # SHT_REL
            types.append("SHT_REL")
        elif sh_type == 19:    # SHT_RELR
            types.append("SHT_RELR")
    return types


def load_programs(expected_path: str):
    with open(expected_path, "r", encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    if not isinstance(doc, dict) or not isinstance(doc.get("programs"), list):
        sys.stderr.write(f"ERROR: {expected_path}: missing 'programs' list\n")
        sys.exit(2)
    programs = []
    for entry in doc["programs"]:
        expected = int(entry["expected_exit_code"])
        # The guest value channel is the low byte of `@main`'s return, kept in
        # 0x00..0x7F (toolchain/tests/unit/llvm/codegen/README.md; ISS-147); 0x80..0xFF is
        # the machine-fault range (ADR-0004 D5.7/D5.8).  A fault must never be
        # spellable as an expected value, otherwise a faulting guest would PASS.
        if not 0 <= expected <= 0x7F:
            sys.stderr.write(
                f"ERROR: {expected_path}: {entry['name']}: "
                f"expected_exit_code {expected} is outside the guest range "
                f"0x00..0x7F; 0x80..0xFF is reserved for machine faults and "
                f"cannot be a PASS value\n")
            sys.exit(2)
        programs.append(
            {
                "name": entry["name"],
                "category": entry.get("category", "?"),
                "expected": expected,
            }
        )
    if not programs:
        sys.stderr.write(f"ERROR: {expected_path}: zero programs\n")
        sys.exit(2)
    return programs


def build_and_run(prog, tools, work_dir, timeout, verbose=False):
    """Build one program through the fixed pipeline and run it under QEMU.

    Returns a CaseResult (passed / reason filled in).
    """
    res = CaseResult(prog["name"], prog["category"], prog["expected"])
    name = prog["name"]
    ll_path = os.path.join(tools["vectors_dir"], name)
    if not os.path.isfile(ll_path):
        res.reason = f"source not found: {ll_path}"
        return res

    stem = os.path.splitext(name)[0]
    prog_s = os.path.join(work_dir, stem + ".prog.s")
    combined_s = os.path.join(work_dir, stem + ".s")
    obj_path = os.path.join(work_dir, stem + ".o")
    bin_path = os.path.join(work_dir, stem + ".bin")

    # 1. llc -march=dadao <prog.ll> -> <prog>.s
    rc, _out, err, timed = _run([tools["llc"], "-march=dadao", ll_path, "-o", prog_s])
    if timed or rc != 0:
        res.reason = f"llc failed (rc={rc})" + (f": {err.strip()[:200]}" if err.strip() else "")
        return res

    # 2. crt0 + prog -> combined single TU .s.  The stub is re-targeted at
    #    ``.text`` (see _read_raw_crt0) and the program's ``.globl`` symbols are
    #    localized (see _localize_defined_globals): the program lands in
    #    ``.text`` too, so ``call [rb0, main]`` and every intra-TU helper call
    #    are resolved by the assembler -- no linker exists in this pipeline.
    try:
        crt0_text = _read_raw_crt0(tools["crt0"])
        with open(prog_s, "r", encoding="utf-8") as fh:
            prog_text = fh.read()
        prog_text = _localize_defined_globals(prog_text)
        with open(combined_s, "w", encoding="utf-8") as fh:
            fh.write(crt0_text)
            if not crt0_text.endswith("\n"):
                fh.write("\n")
            fh.write(prog_text)
    except (OSError, ValueError) as exc:
        res.reason = f"concat failed: {exc}"
        return res

    # 3. llvm-mc --triple=dadao -filetype=obj -> .o
    rc, _out, err, timed = _run(
        [tools["llvm_mc"], "--triple=dadao", "-filetype=obj"]
        + _DEFSYMS + [combined_s, "-o", obj_path]
    )
    if timed or rc != 0:
        res.reason = f"llvm-mc failed (rc={rc})" + (f": {err.strip()[:200]}" if err.strip() else "")
        return res
    relocations = _elf_relocation_section_types(obj_path)
    if relocations is None:
        res.reason = f"llvm-mc output is not an ELF64 object: {obj_path}"
        return res
    if relocations:
        res.reason = ("raw single-TU object is not fully resolved: "
                      f"{', '.join(relocations)} present (crt0 and the "
                      "program must share one section)")
        return res

    # 4. llvm-objcopy: .text.start then .text, concatenated in execution order.
    #    Section order in the object is not guaranteed, so extract both and cat.
    start_bin = os.path.join(work_dir, stem + ".start.bin")
    text_bin = os.path.join(work_dir, stem + ".text.bin")
    for section, out in ((".text.start", start_bin), (".text", text_bin)):
        rc, _out, err, timed = _run(
            [tools["llvm_objcopy"], "-O", "binary", "--only-section=" + section,
             obj_path, out]
        )
        if timed or rc != 0:
            res.reason = f"llvm-objcopy({section}) failed (rc={rc})" + (
                f": {err.strip()[:200]}" if err.strip() else "")
            return res
    with open(start_bin, "rb") as fh:
        start_blob = fh.read()
    with open(text_bin, "rb") as fh:
        text_blob = fh.read()
    with open(bin_path, "wb") as fh:
        fh.write(b"\x00" * RAW_PREFIX + start_blob + text_blob)

    if tools.get("build_only"):
        res.passed = True
        res.reason = "build-only (no QEMU)"
        return res

    # 5. timeout N qemu-system-dadao ... -> process exit code == guest exit code
    rc, out, err, timed = _run(
        [
            tools["qemu"],
            "-M", "kaiwu-tiny",
            "-bios", tools["bootrom"],
            "-kernel", bin_path,
            "-semihosting-config", "enable=on,target=native",
            "-display", "none",
            "-nographic",
        ],
        timeout=timeout,
    )
    if timed:
        res.reason = f"qemu timeout after {timeout}s"
        return res
    res.actual = rc
    if rc is None:
        res.reason = "qemu did not return an exit code"
        return res
    # NOTE on fault detection: a machine fault (spec/Kaiwu: 0x80..0xFF
    # is the other-cfx/monitor segment) is classified *before* the expected-value
    # comparison, so a faulting guest can never be a PASS even if an expected
    # value were wrong (load_programs also rejects such values).  Guest SYS_EXIT
    # codes are 0x00 = PASS and 0x01..0x7F = FAIL (check point index).
    res.passed, res.reason = classify_rc(rc, prog["expected"], out + err)
    if verbose:
        sys.stdout.write(
            f"    [steps] llc=0 llvm-mc=0 llvm-objcopy=0 qemu={rc}\n"
        )
    return res


def run_suite(programs, tools, work_dir, timeout, verbose=False):
    results = []
    for prog in programs:
        res = build_and_run(prog, tools, work_dir, timeout, verbose)
        actual = "?" if res.actual is None else str(res.actual)
        status = "PASS" if res.passed else "FAIL"
        sys.stdout.write(
            f"  {status}  {res.name}  expected={res.expected} actual={actual} "
            f"exit={actual}  ({res.reason})\n"
        )
        sys.stdout.flush()
        results.append(res)
    return results


def main():
    ap = argparse.ArgumentParser(description="M3 CodeGen end-to-end gate (INTEG-012t)")
    ap.add_argument("--llc", default=os.environ.get("LLC", DEFAULT_LLC))
    ap.add_argument("--llvm-mc", dest="llvm_mc",
                    default=os.environ.get("LLVM_MC", DEFAULT_LLVM_MC))
    ap.add_argument("--llvm-objcopy", dest="llvm_objcopy",
                    default=os.environ.get("LLVM_OBJCOPY", DEFAULT_LLVM_OBJCOPY))
    ap.add_argument("--qemu", default=os.environ.get("QEMU_SYSTEM_DADAO", DEFAULT_QEMU))
    ap.add_argument("--bootrom", default=DEFAULT_BOOTROM,
                    help="fixed 8 KiB Kaiwu-Tiny BootROM firmware passed as "
                         "-bios (default: the test-artifacts "
                         "bootrom/tiny/bootrom_tiny.bin built by "
                         "'make build-bootrom')")
    # `m13-testcases-030`: the legacy 56-byte flat `-bios` blob was retired
    # (its generator + artifact are gone), so the deprecated switch that fed
    # it is gone too — only `--bootrom` (fixed 8 KiB firmware) remains.
    ap.add_argument("--crt0", default=DEFAULT_CRT0)
    ap.add_argument("--vectors-dir", default=DEFAULT_VECTORS_DIR)
    ap.add_argument("--expected", default=DEFAULT_EXPECTED)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--build-only", action="store_true",
                    help="run llc/llvm-mc/objcopy only; do not start QEMU")
    ap.add_argument("--inject", action="store_true",
                    help="counter-example self-test: flip a baseline-PASSing "
                         "expected value and require the gate to FAIL")
    writer_guard.add_arguments(ap)
    args = ap.parse_args()

    tools = {
        "llc": _abspath(args.llc),
        "llvm_mc": _abspath(args.llvm_mc),
        "llvm_objcopy": _abspath(args.llvm_objcopy),
        "qemu": _abspath(args.qemu),
        "bootrom": _abspath(args.bootrom),
        "crt0": _abspath(args.crt0),
        "vectors_dir": _abspath(args.vectors_dir),
        "build_only": args.build_only,
    }
    expected_path = _abspath(args.expected)
    work_dir = _abspath(args.work_dir)

    _require_exec(tools["llc"], "llc")
    _require_exec(tools["llvm_mc"], "llvm-mc")
    _require_exec(tools["llvm_objcopy"], "llvm-objcopy")
    if not args.build_only:
        _require_exec(tools["qemu"], "qemu-system-dadao")
        if not os.path.isfile(tools["bootrom"]):
            sys.stderr.write(
                f"ERROR: fixed BootROM firmware not found: {tools['bootrom']}\n"
                "       run 'make build-bootrom' first\n")
            sys.exit(2)
    if not os.path.isfile(tools["crt0"]):
        sys.stderr.write(f"ERROR: crt0 stub not found: {tools['crt0']}\n")
        sys.exit(2)
    if not os.path.isfile(expected_path):
        sys.stderr.write(f"ERROR: expected.yaml not found: {expected_path}\n")
        sys.exit(2)

    # ISS-373: refuse on an active writer, then hash what we read at both ends.
    # The fixed firmware is read by every case and is written by
    # `make build-bootrom` (writer component `bootrom`), so it is guarded too.
    guard = writer_guard.start_guard(
        args, [tools["llc"], tools["llvm_mc"], tools["llvm_objcopy"],
               tools["qemu"], tools["bootrom"]], label="run_codegen_e2e")

    os.makedirs(work_dir, exist_ok=True)

    programs = load_programs(expected_path)
    sys.stdout.write(
        f"run_codegen_e2e: {len(programs)} programs, work dir {work_dir}\n"
    )
    results = run_suite(programs, tools, work_dir, args.timeout, args.verbose)

    failed = [r for r in results if not r.passed]
    sys.stdout.write(
        f"\nResults: {len(results) - len(failed)}/{len(results)} passed, "
        f"{len(failed)} failed\n"
    )

    # ---- counter-example self-test --------------------------------------
    if args.inject:
        passing = [r for r in results if r.passed]
        if not passing:
            sys.stderr.write(
                "INJECT: FAIL -- no baseline-PASSing case to inject into\n"
            )
            return 2
        target = passing[0]
        # locate the source program dict and mutate it in memory only
        prog = next(p for p in programs if p["name"] == target.name)
        original = prog["expected"]
        prog["expected"] = (original + 1) % 256
        sys.stdout.write(
            f"\nINJECT: case={target.name} expected {original} -> {prog['expected']}\n"
        )
        inject_res = build_and_run(prog, tools, work_dir, args.timeout, args.verbose)
        sys.stdout.write(
            f"  {'FAIL' if not inject_res.passed else 'PASS'}  {inject_res.name}  "
            f"expected={inject_res.expected} actual={inject_res.actual} "
            f"exit={inject_res.actual}  ({inject_res.reason})\n"
        )
        if inject_res.passed:
            sys.stderr.write(
                "INJECT: FAIL -- gate did NOT detect the wrong expected value "
                "(comparison is not live)\n"
            )
            return 1
        sys.stdout.write("INJECT: PASS -- gate correctly reported FAIL on the "
                         "wrong expected value\n")
        # In inject mode the verdict is the self-test itself, not the baseline.
        return 0 if writer_guard.finish_guard(guard) else 1

    guard_ok = writer_guard.finish_guard(guard)
    if failed:
        sys.stdout.write("run_codegen_e2e: FAIL\n")
        return 1
    if not guard_ok:
        return 1
    sys.stdout.write("run_codegen_e2e: PASS\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
