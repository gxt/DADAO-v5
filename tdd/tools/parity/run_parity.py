#!/usr/bin/env python3
"""run_parity.py -- QEMU system <-> gem5 FS same-mode parity matrix.

Scope (ADR-0048 D1/D2/D5; task book):

  * pairing is **QEMU system profile X <-> gem5 FS profile X** (tiny/vast);
  * a case is the same frozen ``case_id`` on both engines; the comparison is
    ``status`` (PASS/FAIL/...), the host exit code and the architecture-visible
    result.  Timing, performance and host log formatting are never compared;
  * hard gate: ``QEMU PASS => gem5 PASS`` with the same exit/visible result
    (``GEM5_ONLY_FAIL == 0``); ``QEMU_ONLY_FAIL`` is listed for a separate QEMU
    debug task but does not make this gate red;
  * case-level ``BLOCKED`` (a real gem5 capability gap) is reported explicitly
    with a reason and never counted as PASS.  Probes are expected to run on
    both engines with the same input (no engine-specific timing override), so
    an option that has no gem5 equivalent is a setup/ERROR on the gem5 side,
    not a silent N/A.

The driver reuses the existing engines instead of re-implementing them:

  inst **已退役**：YAML 载体全删；inst 的三平台逐字节
            改由 `tdd/ee-tiny/run_inst_tiny.py --platforms chipyard,qemu,gem5`
            （`.S` 载体，Tiny）承担，不再从本驱动派生
  arch      tdd/tools/arch/run_m5_e2e.py --json-out  (10 smoke) plus the
            13 ``ARCH_CFX_PROBES`` + ``min_rom_probe_046t`` run per check
  embench   tdd/ee-tiny/run_embench_tiny.py --json-out
  picolibc  tdd/ee-tiny/run_picolibc_tests_tiny.py --stage fast (Tiny only; the
            produced ELF is re-run on gem5 with the same argv)

Usage:

  python3 tdd/tools/parity/run_parity.py --profiles tiny,vast \\
      --scopes arch,embench,picolibc \\
      --qemu .dadao/cross-toolchain/bin/qemu-system-dadao \\
      --gem5 .work/source/gem5/build/DADAO/gem5.opt \\
      --gem5-config .work/source/gem5/configs/dadao/fs.py \\
      --work-dir /tmp/opencode/qemu-gem5-parity/run \\
      --json /tmp/opencode/qemu-gem5-parity/matrix.json \\
      --markdown /tmp/opencode/qemu-gem5-parity/matrix.md

Exit codes: 0 green (no red row); 1 parity red (subset violation / gem5-only
fail / unattributed DIFF / coverage gap); 2 setup error (missing engine,
BootROM, tool, zero cases, unknown option) or empty matrix.

The committed human-readable snapshot lives in
``docs/TestReports/<M>-<主题>.md`` (directory rules:
``docs/TestReports/README.md``): the task evidence script copies the live
Markdown there, and the snapshot is never hand-edited.  The generator itself
writes only to runtime locations and renders identity paths as basenames, so a
committed snapshot carries no runtime absolute path.
"""

from __future__ import annotations

import argparse
import copy
import datetime as _dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))
for _sub in (("tdd", "tools", "lib"), ("tdd", "tools"),
             ("sim", "tools", "qemu"), ("tdd", "tools", "arch"),
             ("sdd", "flow"), ("tdd", "ee-tiny")):
    _p = os.path.join(_REPO_ROOT, *_sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import machine_profile  # noqa: E402
import paths as _paths  # noqa: E402
import run_group  # noqa: E402

SHIM = os.path.join(_HERE, "qemu_gem5_shim.py")
SEMANTICS_GATE = os.path.join(_REPO_ROOT, "tools", "qemu", "semantics_gate.py")
RUN_M5 = os.path.join(_REPO_ROOT, "tdd", "tools", "arch", "run_m5_e2e.py")
RUN_EMBENCH = os.path.join(_REPO_ROOT, "tdd", "ee-tiny", "run_embench_tiny.py")
PICOLIBC_TESTS = os.path.join(_REPO_ROOT, "tdd", "ee-tiny", "run_picolibc_tests_tiny.py")
ARCH_DIR = os.path.join(_REPO_ROOT, "tdd", "tools", "arch")

SCOPES = ("inst", "arch", "embench", "picolibc")
PROFILES = ("tiny", "vast")
STATUSES = ("PASS", "FAIL", "DEFERRED", "SKIP_PROFILE", "BLOCKED", "ERROR",
            "TIMEOUT", "N/A")
VERDICTS = ("AGREE_PASS", "AGREE_FAIL", "GEM5_ONLY_FAIL", "QEMU_ONLY_FAIL",
            "DIFF", "BLOCKED_SIDE", "N/A")
# Machine-fault exit codes (sdd/spec/Kaiwu): other cfx 0x80-0xBF and
# monitor 0xC0-0xFF.  Guest PASS is 0x00 only and guest FAIL 0x01-0x7F, so a
# process status is a machine fault iff it is >= 0x80.
def _is_machine_fault(rc):
    return 0x80 <= rc <= 0xFF

# gem5-side defects found by parity runs (QEMU passes, gem5 does not).  The fix
# belongs to sim/gem5; register BLOCKED with a root cause and a separate
# gem5 task, never count as PASS.  `raw_status` keeps the raw gem5 verdict for
# audit. The list is empty now that fixed the semihosting defects;
# the mechanism is kept for future gem5-side defects (a registry entry whose
# gem5 side later PASSes is reported stale and must be removed).
KNOWN_GEM5_BLOCKED = {}


class SetupError(Exception):
    """Missing engine / tool / zero cases (exit 2)."""


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _now():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _abspath(path):
    return path if os.path.isabs(path) else os.path.join(_REPO_ROOT, path)


def _require_file(path, what):
    if not os.path.isfile(path):
        raise SetupError(f"{what} not found: {path}")


def _require_exec(path, what):
    if not os.path.isfile(path) or not os.access(path, os.X_OK):
        raise SetupError(f"{what} not found / not executable: {path}")


def _run_logged(cmd, log_path, env=None, timeout=None):
    """Run ``cmd`` with combined output in ``log_path``; return rc (124 timeout)."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    timeout_s = float("inf") if timeout is None else float(timeout)
    tmp_log = log_path + ".run_group.tmp"
    res = None
    error = None
    try:
        res = run_group.run(cmd, timeout=timeout_s, log=tmp_log, env=env,
                            require_debug_window=False)
    except OSError as exc:
        error = exc
    try:
        with open(log_path, "w", encoding="utf-8") as log:
            log.write("$ " + " ".join(cmd) + "\n")
            if os.path.isfile(tmp_log):
                with open(tmp_log, "rb") as src:
                    while True:
                        chunk = src.read(1 << 20)
                        if not chunk:
                            break
                        log.write(chunk.decode("utf-8", "replace"))
            if error is not None:
                log.write(f"\n[PARITY] OSError: {error}\n")
                rc = 127
            else:
                rc = 124 if res.timed_out else res.rc
                if res.survivors and rc == 0:
                    rc = 1
                if res.timed_out:
                    log.write(f"\n[PARITY] TIMEOUT after {timeout}s\n")
                if res.survivors:
                    log.write(f"\n[PARITY] LEAK leftover pid(s) "
                              f"{res.survivors}\n")
            log.write(f"\n[PARITY_EXIT] rc={rc}\n")
    finally:
        try:
            os.remove(tmp_log)
        except OSError:
            pass
    return rc


def _prepare_json(path):
    """Remove a previous result file before running; return its freshness mark."""
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    return time.time_ns()


def _fresh_json(path, since_ns):
    """True only for a result file written during this run."""
    if not os.path.isfile(path):
        return False
    try:
        st = os.stat(path)
    except OSError:
        return False
    return st.st_mtime_ns >= since_ns - 1_000_000


def _cache_by_case(path, scope):
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    rows = doc.get("cases")
    if not isinstance(rows, list):
        raise SetupError(f"{path}: missing 'cases' list")
    out = {}
    for row in rows:
        cid = row.get("case_id")
        if cid in out:
            raise SetupError(f"{path}: duplicate case_id {cid}")
        out[cid] = row
    return out


def _engine_env(args, profile, gem5=False):
    env = dict(os.environ)
    env["DADAO_TEST_PROFILE"] = profile
    env["PARITY_GEM5"] = args.gem5
    env["PARITY_GEM5_CONFIG"] = args.gem5_config
    env["PARITY_GEM5_PROFILE"] = profile
    if profile == "vast":
        # Vast needs the 4 MiB BootROM; Tiny ELF runs carry their own crt and
        # must NOT get a --bootrom (fs.py rejects bootrom + ELF).
        env["PARITY_GEM5_BOOTROM"] = args.bootrom_vast
    env["PARITY_WORK_ROOT"] = os.path.join(args.work_dir, "shim")
    # One heartbeat JSONL per batch run directory; the gem5 FS
    # shim appends one line per live case every 60 s.
    env["PARITY_HEARTBEAT_DIR"] = args.work_dir
    if not gem5:
        env.pop("PARITY_GEM5", None)
    return env


# ---------------------------------------------------------------------------
# identity
# ---------------------------------------------------------------------------

def _tool(name):
    return str(_paths.host_toolchain_bin() / name)


def engine_identity(args):
    ident = {"generated_at": _now(), "engines": {}, "toolchain": {},
             "bootrom": {}, "paths": {}}
    _require_exec(args.qemu, "qemu-system-dadao")
    _require_file(args.gem5, "gem5.opt")
    _require_file(args.gem5_config, "gem5 fs.py")
    if "vast" in args.profiles:
        _require_file(args.bootrom_vast, "Vast BootROM")
        if "inst" in args.scopes:
            _require_file(args.bootrom_vast_inst, "Vast inst BootROM")
    qver = subprocess.run([args.qemu, "--version"], capture_output=True,
                          text=True)
    ident["engines"]["qemu"] = {
        "path": os.path.abspath(args.qemu),
        "md5": _md5(args.qemu),
        "version": (qver.stdout or qver.stderr).strip().splitlines()[0]
                   if (qver.stdout or qver.stderr).strip() else "",
    }
    source_root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(args.gem5_config))))
    commit = subprocess.run(["git", "-C", source_root, "rev-parse", "HEAD"],
                            capture_output=True, text=True)
    ident["engines"]["gem5"] = {
        "path": os.path.abspath(args.gem5),
        "md5": _md5(args.gem5),
        "config": os.path.abspath(args.gem5_config),
        "config_md5": _md5(args.gem5_config),
        "source": source_root,
        "source_commit": commit.stdout.strip() if commit.returncode == 0 else "",
    }
    for key, path in (("tiny", args.bootrom_tiny), ("vast", args.bootrom_vast),
                      ("vast_inst", args.bootrom_vast_inst)):
        if os.path.isfile(path):
            ident["bootrom"][key] = {"path": os.path.abspath(path),
                                     "md5": _md5(path),
                                     "size": os.path.getsize(path)}
        else:
            ident["bootrom"][key] = {"path": os.path.abspath(path),
                                     "md5": None, "size": None}
    for name in ("clang", "llc", "llvm-mc", "llvm-objcopy", "ld.lld"):
        path = _tool(name)
        ident["toolchain"][name] = {
            "path": path,
            "md5": _md5(path) if os.path.isfile(path) else None,
        }
    ident["paths"]["work_dir"] = os.path.abspath(args.work_dir)
    ident["paths"]["json"] = os.path.abspath(args.json) if args.json else None
    return ident


# ---------------------------------------------------------------------------
# live case enumeration (coverage truth, never hardcoded)
# ---------------------------------------------------------------------------

def enumerate_inst(profile):
    """inst scope **已退役**：显式失败，不静默给空集。"""
    raise SetupError(
        "inst scope retired: tdd/inst/**/*.yaml 已全删；"
        "inst 三平台逐字节改用 tdd/ee-tiny/run_inst_tiny.py "
        "--platforms chipyard,qemu,gem5（.S 载体）")


def enumerate_picolibc():
    names, _mod = _picolibc_inventory()
    return [{"case_id": "picolibc/" + name, "profile": "tiny",
             "scope": "picolibc", "name": name} for name in names]


def enumerate_all(args):
    live = {}
    for profile in args.profiles:
        for scope in args.scopes:
            key = (profile, scope)
            if scope == "inst":
                live[key] = enumerate_inst(profile)
            elif scope == "arch":
                # Tiny arch is N/A by the tests matrix; the same IDs are
                # enumerated so the matrix has no silent gap.
                if profile == "tiny" and not machine_profile.suite_enabled(
                        "tiny", "arch"):
                    live[key] = enumerate_arch("vast")
                    for row in live[key]:
                        row["profile"] = "tiny"
                        row["expected_status"] = "N/A"
                else:
                    live[key] = enumerate_arch(profile)
            elif scope == "embench":
                live[key] = enumerate_embench(args, profile)
            elif scope == "picolibc":
                if not machine_profile.suite_enabled(profile, "unit/picolibc"):
                    live[key] = []  # not in sdd/data/tests-matrix.yaml
                else:
                    live[key] = enumerate_picolibc()
    return live


# ---------------------------------------------------------------------------
# engine runs
# ---------------------------------------------------------------------------

def _qemu_cmd(args):
    return os.path.abspath(args.qemu)


def _gem5_cmd(args):
    return SHIM


def _semantics_run(args, profile, engine, out_json, log_path):
    env = _engine_env(args, profile, gem5=(engine == "gem5"))
    bootrom = (args.bootrom_vast_inst if profile == "vast"
               else args.bootrom_tiny)
    cmd = [sys.executable, SEMANTICS_GATE, "--profile", profile,
           "--gate-dir", os.path.join(args.work_dir,
                                      "gate-%s-%s" % (profile, engine)),
           "--qemu", _gem5_cmd(args) if engine == "gem5" else _qemu_cmd(args),
           "--bootrom", bootrom,
           "--jobs", str(args.jobs), "--json-out", out_json]
    since = _prepare_json(out_json)
    rc = _run_logged(cmd, log_path, env=env, timeout=args.scope_timeout)
    if not _fresh_json(out_json, since):
        raise SetupError(f"inst {profile}/{engine}: no fresh JSON (rc={rc}); "
                         f"log {log_path}")
    return rc, _cache_by_case(out_json, "inst")


def _arch_smoke_run(args, profile, engine, out_json, log_path):
    env = _engine_env(args, profile, gem5=(engine == "gem5"))
    cmd = [sys.executable, RUN_M5, "--profile", profile,
           "--qemu", _gem5_cmd(args) if engine == "gem5" else _qemu_cmd(args),
           "--bootrom", args.bootrom_vast,
           "--work-dir", os.path.join(args.work_dir,
                                      "arch-%s-%s" % (profile, engine)),
           "--timeout", str(min(args.timeout, 120)),
           "--json-out", out_json]
    since = _prepare_json(out_json)
    rc = _run_logged(cmd, log_path, env=env, timeout=args.scope_timeout)
    if not _fresh_json(out_json, since):
        raise SetupError(f"arch {profile}/{engine}: no fresh JSON (rc={rc}); "
                         f"log {log_path}")
    return rc, _cache_by_case(out_json, "arch")


def _probe_run(args, profile, engine, probe, check, log_path):
    env = _engine_env(args, profile, gem5=(engine == "gem5"))
    env["DADAO_TEST_PROFILE"] = "vast"
    cmd = [sys.executable, probe["script"], "--only", check,
           "--qemu", _gem5_cmd(args) if engine == "gem5" else _qemu_cmd(args)]
    rc = _run_logged(cmd, log_path, env=env, timeout=args.timeout + 30)
    passed = rc == 0
    status = "PASS" if passed else ("ERROR" if rc in (2, 124, 125, 127)
                                    else "FAIL")
    return {"status": status, "exit": rc,
            "arch_visible": {"check": check, "probe_rc": rc,
                             "probe": probe["probe"]},
            "note": f"probe {probe['probe']} --only {check} rc={rc}"}


def _embench_run(args, profile, engine, out_json, log_path, wrapper_log):
    env = _engine_env(args, profile, gem5=(engine == "gem5"))
    if engine == "gem5":
        qemu = _gem5_cmd(args)
    elif profile == "vast":
        qemu = os.path.join(args.work_dir, "wrappers", "qemu-vast-embench.py")
        env["PARITY_QEMU_REAL"] = _qemu_cmd(args)
        env["PARITY_QEMU_BOOTROM"] = os.path.abspath(args.bootrom_vast)
        env["PARITY_WRAPPER_LOG"] = wrapper_log
    else:
        qemu = _qemu_cmd(args)
    cmd = [sys.executable, RUN_EMBENCH, "--profile", profile,
           "--qemu", qemu, "--opt", "O0,O2",
           "--work-dir", os.path.join(args.work_dir,
                                      "emb-%s-%s" % (profile, engine)),
           "--timeout", str(args.timeout), "--json-out", out_json]
    since = _prepare_json(out_json)
    rc = _run_logged(cmd, log_path, env=env, timeout=args.scope_timeout)
    if not _fresh_json(out_json, since):
        raise SetupError(f"embench {profile}/{engine}: no fresh JSON (rc={rc}); "
                         f"log {log_path}")
    return rc, _cache_by_case(out_json, "embench")


def _make_embench_wrapper(args):
    path = os.path.join(args.work_dir, "wrappers", "qemu-vast-embench.py")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("""#!/usr/bin/env python3
\"\"\"QEMU Vast embench wrapper (generated by run_parity.py).

The embench driver is Tiny-shaped: it always passes `-M kaiwu-tiny`.  For the
Vast matrix run the evidence layer rewrites that machine into
`kaiwu-vast,bootrom-image=...` and leaves every other argv item
untouched.  Each rewritten argv is logged as JSON for the parity matrix.
\"\"\"
import json, os, subprocess, sys
real = os.environ["PARITY_QEMU_REAL"]
rom = os.environ["PARITY_QEMU_BOOTROM"]
log = os.environ["PARITY_WRAPPER_LOG"]
args = sys.argv[1:]
out, i, replaced = [], 0, False
while i < len(args):
    a = args[i]
    if a in ("-M", "-machine") and i + 1 < len(args) \\
            and args[i + 1].split(",")[0] == "kaiwu-tiny":
        out += ["-machine", "kaiwu-vast,bootrom-image=" + rom]
        replaced = True
        i += 2
        continue
    out.append(a)
    i += 1
if not replaced:
    sys.stderr.write("qemu-vast-embench: ERROR: no -M/-machine kaiwu-tiny in argv\\n")
    sys.exit(2)
with open(log, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"argv": out}) + "\\n")
sys.exit(subprocess.call([real] + out))
""")
    os.chmod(path, 0o755)
    return path


def _last_wrapper_machine(wrapper_log):
    if not os.path.isfile(wrapper_log):
        return None
    last = None
    with open(wrapper_log, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                last = line
    if not last:
        return None
    try:
        argv = json.loads(last).get("argv", [])
    except ValueError:
        return None
    for i, tok in enumerate(argv):
        if tok in ("-M", "-machine") and i + 1 < len(argv):
            return argv[i + 1]
    return None


def _picolibc_run(args, log_path):
    qwork = os.path.join(args.work_dir, "picolibc-qemu")
    qjson = os.path.join(args.work_dir, "picolibc-qemu.json")
    env = _engine_env(args, "tiny")
    cmd = [sys.executable, PICOLIBC_TESTS, "--stage", "fast",
           "--profile", "tiny", "--work-dir", qwork, "--jobs",
           str(args.jobs), "--json", qjson]
    since = _prepare_json(qjson)
    rc = _run_logged(cmd, log_path, env=env, timeout=args.scope_timeout)
    if not _fresh_json(qjson, since):
        raise SetupError(f"picolibc QEMU: no fresh JSON (rc={rc}); "
                         f"log {log_path}")
    with open(qjson, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    results = doc.get("results")
    if not isinstance(results, list) or not results:
        raise SetupError(f"picolibc QEMU: empty results in {qjson}")
    return rc, doc, qwork, qjson


def _log_result_line(path):
    """Last ``Tested N functions, M errors`` line from a guest log (or None)."""
    if not os.path.isfile(path):
        return None
    last = None
    pattern = re.compile(r"Tested \d+ functions, \d+ errors[^\r\n]*")
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            hit = pattern.search(line)
            if hit:
                last = hit.group(0).strip()
    return last


def _classify_gem5_picolibc(rc):
    if rc == 0:
        return "PASS", "exit 0"
    if rc == 77:
        return "N/A", "picolibc self-skip (exit 77)"
    if _is_machine_fault(rc):
        return "BLOCKED", "machine fault 0x%02X" % rc
    return "FAIL", "exit %s" % rc


def _picolibc_gem5(args, qdoc, qwork, log_path):
    import run_picolibc_tiny as mod
    out = {}
    for entry in qdoc["results"]:
        name = entry["name"]
        if entry["status"] in ("excluded", "blocked"):
            continue  # no comparable ELF run
        elf = os.path.join(qwork, name + ".elf")
        if not os.path.isfile(elf):
            out[name] = {"status": "ERROR", "exit": None,
                         "arch_visible": {"elf": None},
                         "note": "ELF missing despite QEMU run"}
            continue
        argv = (mod.SEMIHOST_ARGV
                if name in getattr(mod, "SEMIHOST_ARGS_TESTS", set()) else None)
        cmd = [_gem5_cmd(args), "-M", "kaiwu-tiny", "-kernel", elf,
               "-display", "none", "-nographic", "-monitor", "none"]
        cfg = "enable=on,target=native"
        if argv:
            cfg += "".join(",arg=" + a for a in argv)
        cmd += ["-semihosting-config", cfg]
        env = _engine_env(args, "tiny", gem5=True)
        timeout = mod.SLOW_TESTS.get(name, mod.DEFAULT_TIMEOUT) \
            if hasattr(mod, "SLOW_TESTS") else args.timeout
        timeout = max(timeout, args.timeout)
        rc = _run_logged(cmd, os.path.join(log_path, name + ".log"), env=env,
                         timeout=timeout)
        summary = _log_result_line(os.path.join(log_path, name + ".log"))
        if rc == 124:
            status, why = "TIMEOUT", "gem5 timeout"
        else:
            status, why = _classify_gem5_picolibc(rc)
            if status == "PASS" and summary:
                why = "exit 0; " + summary
        out[name] = {"status": status, "exit": rc,
                     "arch_visible": {"elf": os.path.basename(elf),
                                      "elf_md5": _md5(elf),
                                      "argv": argv, "rc": rc},
                     "note": why}
    return out


# ---------------------------------------------------------------------------
# row assembly
# ---------------------------------------------------------------------------

def _rec(status, exit_code, visible, machine="", note="", wrapper=None):
    rec = {"status": status, "exit": exit_code,
           "arch_visible": visible or {}, "machine": machine, "note": note}
    if wrapper is not None:
        rec["wrapper"] = wrapper
    return rec


def build_rows(args, live):
    rows = []
    sources = {"runs": [], "picolibc_json": None}
    wrapper_log = os.path.join(args.work_dir, "wrapper-vast-embench.jsonl")
    if "embench" in args.scopes and "vast" in args.profiles:
        _make_embench_wrapper(args)
        if os.path.exists(wrapper_log):
            os.remove(wrapper_log)

    for profile in args.profiles:
        for scope in args.scopes:
            key = (profile, scope)
            templates = live[key]
            if not templates:
                continue
            if scope == "inst":
                qjson = os.path.join(args.work_dir, f"inst-{profile}-qemu.json")
                gjson = os.path.join(args.work_dir, f"inst-{profile}-gem5.json")
                qrc, qmap = _semantics_run(
                    args, profile, "qemu", qjson,
                    os.path.join(args.work_dir, "logs",
                                 f"inst-{profile}-qemu.log"))
                grc, gmap = _semantics_run(
                    args, profile, "gem5", gjson,
                    os.path.join(args.work_dir, "logs",
                                 f"inst-{profile}-gem5.log"))
                sources["runs"] += [
                    {"engine": "qemu", "profile": profile, "scope": "inst",
                     "rc": qrc, "json": qjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  f"inst-{profile}-qemu.log")},
                    {"engine": "gem5", "profile": profile, "scope": "inst",
                     "rc": grc, "json": gjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  f"inst-{profile}-gem5.log")},
                ]
                for t in templates:
                    q = qmap.get(t["case_id"])
                    g = gmap.get(t["case_id"])
                    machine = ("kaiwu-vast,bootrom-image=" +
                               os.path.abspath(args.bootrom_vast)
                               if profile == "vast" else
                               "kaiwu-tiny -bios " + os.path.abspath(
                                   args.bootrom_tiny))
                    qr = _rec(q["status"], q.get("exit"),
                              q.get("arch_visible"), machine,
                              q.get("note", "")) if q else _rec(
                        "ERROR", None, {}, machine,
                        "missing from QEMU semantics_gate JSON")
                    gr = _rec(g["status"], g.get("exit"),
                              g.get("arch_visible"),
                              "gem5 --profile " + profile, g.get("note", "")) \
                        if g else _rec(
                        "ERROR", None, {}, "gem5 --profile " + profile,
                        "missing from gem5 semantics_gate JSON")
                    rows.append(_row(t, qr, gr))
            elif scope == "arch":
                if profile == "tiny":
                    for t in templates:
                        rows.append(_row(
                            t, _rec("N/A", None, {"basis":
                                 "sdd/data/tests-matrix.yaml "
                                 "(tiny has no arch suite)"},
                                    ""),
                            _rec("N/A", None, {"basis":
                                 "sdd/data/tests-matrix.yaml "
                                 "(tiny has no arch suite)"}, ""),
                            note="arch is Vast-only (tests-matrix)"))
                    continue
                qjson = os.path.join(args.work_dir, f"arch-{profile}-qemu.json")
                gjson = os.path.join(args.work_dir, f"arch-{profile}-gem5.json")
                qrc, qmap = _arch_smoke_run(
                    args, profile, "qemu", qjson,
                    os.path.join(args.work_dir, "logs",
                                 f"arch-{profile}-qemu.log"))
                grc, gmap = _arch_smoke_run(
                    args, profile, "gem5", gjson,
                    os.path.join(args.work_dir, "logs",
                                 f"arch-{profile}-gem5.log"))
                sources["runs"] += [
                    {"engine": "qemu", "profile": profile, "scope": "arch",
                     "rc": qrc, "json": qjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  f"arch-{profile}-qemu.log")},
                    {"engine": "gem5", "profile": profile, "scope": "arch",
                     "rc": grc, "json": gjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  f"arch-{profile}-gem5.log")},
                ]
                machine = ("kaiwu-vast,bootrom-image=" +
                           os.path.abspath(args.bootrom_vast))
                for t in templates:
                    if t["kind"] == "smoke":
                        q = qmap.get(t["case_id"])
                        g = gmap.get(t["case_id"])
                        qr = _rec(q["status"], q.get("exit"),
                                  q.get("arch_visible"), machine,
                                  q.get("note", "")) if q else _rec(
                            "ERROR", None, {}, machine,
                            "missing from QEMU run_m5_e2e JSON")
                        gr = _rec(g["status"], g.get("exit"),
                                  g.get("arch_visible"),
                                  "gem5 --profile vast", g.get("note", "")) \
                            if g else _rec(
                            "ERROR", None, {}, "gem5 --profile vast",
                            "missing from gem5 run_m5_e2e JSON")
                    else:
                        qr = _probe_run(
                            args, profile, "qemu", t, t["check"],
                            os.path.join(args.work_dir, "logs",
                                         f"probe-{t['probe']}-{t['check']}"
                                         "-qemu.log"))
                        gr = _probe_run(
                            args, profile, "gem5", t, t["check"],
                            os.path.join(args.work_dir, "logs",
                                         f"probe-{t['probe']}-{t['check']}"
                                         "-gem5.log"))
                        qr.setdefault("machine", machine)
                        gr.setdefault("machine", "gem5 --profile vast")
                    rows.append(_row(t, qr, gr))
            elif scope == "embench":
                qjson = os.path.join(args.work_dir,
                                     f"emb-{profile}-qemu.json")
                gjson = os.path.join(args.work_dir,
                                     f"emb-{profile}-gem5.json")
                qrc, qmap = _embench_run(
                    args, profile, "qemu", qjson,
                    os.path.join(args.work_dir, "logs",
                                 f"emb-{profile}-qemu.log"), wrapper_log)
                grc, gmap = _embench_run(
                    args, profile, "gem5", gjson,
                    os.path.join(args.work_dir, "logs",
                                 f"emb-{profile}-gem5.log"), wrapper_log)
                sources["runs"] += [
                    {"engine": "qemu", "profile": profile, "scope": "embench",
                     "rc": qrc, "json": qjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  f"emb-{profile}-qemu.log")},
                    {"engine": "gem5", "profile": profile, "scope": "embench",
                     "rc": grc, "json": gjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  f"emb-{profile}-gem5.log")},
                ]
                qmachine = "kaiwu-tiny"
                gmachine = "gem5 --profile " + profile
                qwrap = None
                if profile == "vast":
                    qmachine = _last_wrapper_machine(wrapper_log) or ""
                    qwrap = "qemu-vast-embench.py"
                    gmachine += " (PARITY_GEM5_PROFILE=vast)"
                for t in templates:
                    q = qmap.get(t["case_id"])
                    g = gmap.get(t["case_id"])
                    qr = _rec(q["status"], q.get("exit"),
                              q.get("arch_visible"), qmachine,
                              q.get("note", ""), qwrap) if q else _rec(
                        "ERROR", None, {}, qmachine,
                        "missing from QEMU embench JSON", qwrap)
                    gr = _rec(g["status"], g.get("exit"),
                              g.get("arch_visible"), gmachine,
                              g.get("note", "")) if g else _rec(
                        "ERROR", None, {}, gmachine,
                        "missing from gem5 embench JSON")
                    rows.append(_row(t, qr, gr))
            elif scope == "picolibc":
                qrc, qdoc, qwork, qjson = _picolibc_run(
                    args, os.path.join(args.work_dir, "logs",
                                       "picolibc-qemu.log"))
                sources["picolibc_json"] = qjson
                sources["runs"].append(
                    {"engine": "qemu", "profile": profile, "scope": "picolibc",
                     "rc": qrc, "json": qjson, "log":
                     os.path.join(args.work_dir, "logs",
                                  "picolibc-qemu.log")})
                gmap = _picolibc_gem5(
                    args, qdoc, qwork,
                    os.path.join(args.work_dir, "picolibc-gem5-logs"))
                sources["runs"].append(
                    {"engine": "gem5", "profile": profile,
                     "scope": "picolibc", "rc": None,
                     "json": None, "log": os.path.join(
                         args.work_dir, "picolibc-gem5-logs")})
                qmap = {c["case_id"]: c for c in
                        [{"case_id": "picolibc/" + r["name"],
                          "status": {"pass": "PASS", "fail": "FAIL",
                                     "excluded": "N/A",
                                     "blocked": "BLOCKED"}[r["status"]],
                          "exit": (0 if r["status"] == "pass" else
                                   (77 if r["status"] == "excluded" else None)),
                          "arch_visible": {"qemu_class": r["status"],
                                           "reason": r["reason"]},
                          "note": r["reason"]} for r in qdoc["results"]]}
                for t in templates:
                    name = t["name"]
                    q = qmap.get(t["case_id"])
                    g = gmap.get(name)
                    if q is None:
                        qr = _rec("ERROR", None, {}, "",
                                  "missing from picolibc QEMU JSON")
                    else:
                        qr = _rec(q["status"], q.get("exit"),
                                  q.get("arch_visible"), "kaiwu-tiny",
                                  q.get("note", ""))
                    if g is None:
                        if q and q["status"] in ("N/A", "PASS", "BLOCKED"):
                            gr = _rec(
                                "N/A", None, {"basis":
                                              "QEMU result has no comparable "
                                              "ELF (excluded/blocked)"}, "",
                                "not compared")
                        else:
                            gr = _rec("ERROR", None, {}, "",
                                      "missing gem5 picolibc result")
                    else:
                        gr = _rec(g["status"], g.get("exit"),
                                  g.get("arch_visible"),
                                  "gem5 --profile tiny", g.get("note", ""))
                    rows.append(_row(t, qr, gr,
                                     note="picolibc side evidence (not in the "
                                          "hard subset)"))
    return rows, sources


def _row(template, qrec, grec, note=""):
    return {"case_id": template["case_id"], "profile": template["profile"],
            "scope": template["scope"], "qemu": qrec, "gem5": grec,
            "verdict": "", "attribution": "", "note": note}


# ---------------------------------------------------------------------------
# verdict / judging
# ---------------------------------------------------------------------------

def _norm_visible(scope, rec):
    """Architecture-visible result used for equality (no timings/logs)."""
    av = rec.get("arch_visible") or {}
    if scope == "inst":
        return {"expected_fault": av.get("expected_fault")}
    if scope == "arch":
        return {"console_expected": av.get("console_expected"),
                "console_actual": av.get("console_actual"),
                "console_ok": av.get("console_ok"),
                "bootrom_ok": av.get("bootrom_ok"),
                "probe_rc": av.get("probe_rc")}
    if scope == "embench":
        return {"guest_exit": av.get("guest_exit")}
    return {}


def _verdict(scope, q, g):
    qs, gs = q["status"], g["status"]
    if qs == "N/A" and gs == "N/A":
        return "N/A"
    if qs == "N/A" or gs == "N/A":
        return "BLOCKED_SIDE" if (qs == "N/A" or gs == "N/A") else "DIFF"
    if qs == "DEFERRED" and gs == "DEFERRED":
        return "N/A"
    if qs == "SKIP_PROFILE" and gs == "SKIP_PROFILE":
        return "N/A"
    if qs == "BLOCKED" or gs == "BLOCKED":
        return "BLOCKED_SIDE"
    if qs == "PASS" and gs == "PASS":
        if q.get("exit") != g.get("exit"):
            return "DIFF"
        return "AGREE_PASS" if _norm_visible(scope, q) == _norm_visible(
            scope, g) else "DIFF"
    if qs == "PASS" and gs != "PASS":
        return "GEM5_ONLY_FAIL"
    if gs == "PASS" and qs != "PASS":
        return "QEMU_ONLY_FAIL"
    # both non-PASS: agreement when exit and visible result match
    if q.get("exit") == g.get("exit") and _norm_visible(
            scope, q) == _norm_visible(scope, g):
        return "AGREE_FAIL"
    return "DIFF"


def _assign_confidence(row):
    q = row["qemu"]
    g = row["gem5"]
    if row.get("attribution"):
        return
    if g.get("status") == "BLOCKED" and g.get("note"):
        row["attribution"] = "gem5-capability: " + g["note"]
    elif g.get("status") == "N/A" and g.get("note"):
        row["attribution"] = "N/A: " + g["note"]


def counts_for(rows):
    keys = ("total", "agree_pass", "agree_fail", "gem5_only_fail",
            "qemu_only_fail", "diff", "deferred", "skip_profile", "blocked",
            "n_a")
    out = {}
    for row in rows:
        key = (row["profile"], row["scope"])
        c = out.setdefault(key, {k: 0 for k in keys})
        c["total"] += 1
        v = row["verdict"]
        if v == "AGREE_PASS":
            c["agree_pass"] += 1
        elif v == "AGREE_FAIL":
            c["agree_fail"] += 1
        elif v == "GEM5_ONLY_FAIL":
            c["gem5_only_fail"] += 1
        elif v == "QEMU_ONLY_FAIL":
            c["qemu_only_fail"] += 1
        elif v == "DIFF":
            c["diff"] += 1
        elif v == "BLOCKED_SIDE":
            c["blocked"] += 1
        elif v == "N/A":
            if row["qemu"]["status"] not in ("DEFERRED", "SKIP_PROFILE"):
                c["n_a"] += 1
        qs = row["qemu"]["status"]
        if qs == "DEFERRED":
            c["deferred"] += 1
        if qs == "SKIP_PROFILE":
            c["skip_profile"] += 1
    return out


def _check_coverage(rows, live):
    errs = []
    seen = set()
    for row in rows:
        key = (row["case_id"], row["profile"])
        if key in seen:
            errs.append(f"duplicate row {row['profile']}/{row['case_id']}")
        seen.add(key)
        cid = row["case_id"]
        if not cid or "/" not in cid:
            errs.append(f"malformed case_id {cid!r}")
        if row["profile"] not in PROFILES or row["scope"] not in SCOPES:
            errs.append(f"bad row profile/scope {row['profile']}/{row['scope']}")
        if not isinstance(row.get("qemu"), dict) or not isinstance(
                row.get("gem5"), dict):
            errs.append(f"{cid}: missing engine record")
        for side in ("qemu", "gem5"):
            st = row[side].get("status")
            if st not in STATUSES:
                errs.append(f"{cid}: bad {side}.status {st!r}")
    for key, templates in live.items():
        profile, scope = key
        want = [t["case_id"] for t in templates]
        if not want:
            continue
        want_map = {cid: i for i, cid in enumerate(want)}
        got = [r["case_id"] for r in rows
               if r["profile"] == profile and r["scope"] == scope]
        missing = sorted(set(want) - set(got))
        extra = sorted(set(got) - set(want))
        if missing:
            errs.append(f"{profile}/{scope}: {len(missing)} missing case(s), "
                        f"e.g. {missing[:3]}")
        if extra:
            errs.append(f"{profile}/{scope}: {len(extra)} extra case(s), "
                        f"e.g. {extra[:3]}")
        if len(got) != len(set(got)):
            errs.append(f"{profile}/{scope}: duplicate case rows")
        if scope == "inst":
            for t in templates:
                matching = [r for r in rows
                            if r["profile"] == profile
                            and r["case_id"] == t["case_id"]]
                if not matching:
                    continue
                row = matching[0]
                exp = t.get("expected", "RUN")
                if exp == "SKIP_PROFILE" and row["qemu"]["status"] != \
                        "SKIP_PROFILE":
                    errs.append(f"{t['case_id']}: expected SKIP_PROFILE, got "
                                f"{row['qemu']['status']}")
                if exp == "DEFERRED" and row["qemu"]["status"] != "DEFERRED":
                    errs.append(f"{t['case_id']}: expected DEFERRED, got "
                                f"{row['qemu']['status']}")
                if exp == "RUN" and row["qemu"]["status"] in ("DEFERRED",
                                                              "SKIP_PROFILE"):
                    errs.append(f"{t['case_id']}: unexpectedly "
                                f"{row['qemu']['status']}")
        if scope == "arch":
            for t in templates:
                matching = [r for r in rows
                            if r["profile"] == profile
                            and r["case_id"] == t["case_id"]]
                if not matching:
                    continue
                row = matching[0]
                if profile == "tiny" and (
                        row["qemu"]["status"] != "N/A"
                        or row["gem5"]["status"] != "N/A"):
                    errs.append(f"{t['case_id']}: tiny/arch must be N/A, got "
                                f"QEMU {row['qemu']['status']} / gem5 "
                                f"{row['gem5']['status']}")
        if scope == "embench":
            benches = sorted({r["case_id"].rsplit("-O", 1)[0] for r in rows
                              if r["profile"] == profile
                              and r["scope"] == "embench"})
            # executed == discovered is enforced by the row count vs templates
            if len(got) != len(want):
                errs.append(f"{profile}/embench: executed {len(got)} != "
                            f"discovered {len(want)}")
        if scope == "picolibc":
            for row in rows:
                if row["profile"] != profile or row["scope"] != "picolibc":
                    continue
                name = row["case_id"].split("/", 1)[1]
                q, g = row["qemu"], row["gem5"]
                if q["status"] == "PASS" and g["status"] == "N/A":
                    errs.append(f"picolibc/{name}: gem5 not compared")
                elif q["status"] == "N/A" and g["status"] == "PASS":
                    errs.append(f"picolibc/{name}: gem5 PASS but QEMU "
                                f"excluded")
    return errs


def _check_machines(rows):
    errs = []
    for row in rows:
        profile, scope = row["profile"], row["scope"]
        qm = (row["qemu"].get("machine") or "")
        gm = (row["gem5"].get("machine") or "")
        if scope == "embench" and profile == "vast":
            if "kaiwu-vast" not in qm:
                errs.append(f"{row['case_id']}: Vast embench QEMU machine "
                            f"lacks kaiwu-vast (wrapper not applied): "
                            f"{qm!r}")
            if row["qemu"].get("wrapper") != "qemu-vast-embench.py":
                errs.append(f"{row['case_id']}: Vast embench wrapper not "
                            f"recorded")
            if "profile vast" not in gm and "profile=vast" not in gm:
                errs.append(f"{row['case_id']}: gem5 Vast embench run not "
                            f"recorded as vast: {gm!r}")
        if scope == "arch" and profile == "vast":
            if "kaiwu-vast" not in qm:
                errs.append(f"{row['case_id']}: Vast arch QEMU machine lacks "
                            f"kaiwu-vast")
    return errs


def _check_picolibc(rows):
    errs = []
    for row in rows:
        if row["scope"] != "picolibc":
            continue
        name = row["case_id"].split("/", 1)[1]
        q, g = row["qemu"], row["gem5"]
        if q["status"] == "PASS" and g["status"] == "N/A":
            errs.append(f"picolibc/{name}: gem5 not compared")
        elif q["status"] == "N/A" and g["status"] == "PASS":
            errs.append(f"picolibc/{name}: gem5 PASS but QEMU excluded")
    return errs


def _apply_known_blocked(row):
    """Reclassify registry-listed QEMU-PASS/gem5-fail rows as BLOCKED (gem5).

    The raw engine status is preserved in ``raw_status``; a registry entry that
    unexpectedly PASSes is a stale-registry error (see judge).
    """
    reason = KNOWN_GEM5_BLOCKED.get(row["case_id"])
    if not reason:
        return None
    g = row["gem5"]
    if row["qemu"]["status"] != "PASS":
        return None
    if g["status"] == "PASS":
        return "stale"
    if g["status"] == "BLOCKED":
        if not str(row.get("attribution", "")).startswith("gem5-defect"):
            row["attribution"] = ("gem5-defect (separate gem5 task): " +
                                  reason)
        return None
    g["raw_status"] = g["status"]
    g["status"] = "BLOCKED"
    g["note"] = reason
    row["attribution"] = "gem5-defect (separate gem5 task): " + reason
    return None


def judge(rows, live=None, strict_coverage=True):
    """Recompute verdicts and return (errors, counts).  Never trusts a stored
    verdict: a mismatch between stored and recomputed verdict is an error."""
    errs = []
    if not rows:
        return ["zero cases"], {}
    for row in rows:
        stale = _apply_known_blocked(row)
        if stale:
            errs.append(f"{row['case_id']}: KNOWN_GEM5_BLOCKED is stale "
                        f"(gem5 now PASS); remove the registry entry")
        _assign_confidence(row)
        want = _verdict(row["scope"], row["qemu"], row["gem5"])
        if row.get("verdict") and row["verdict"] != want:
            errs.append(f"{row['case_id']}: stored verdict {row['verdict']} != "
                        f"recomputed {want}")
        row["verdict"] = want
        if want == "GEM5_ONLY_FAIL":
            errs.append(f"GEM5_ONLY_FAIL {row['case_id']}: QEMU "
                        f"{row['qemu']['status']}/exit={row['qemu'].get('exit')}"
                        f" gem5 {row['gem5']['status']}/exit="
                        f"{row['gem5'].get('exit')} ({row['gem5'].get('note')})")
        elif want == "DIFF":
            if not row.get("attribution"):
                errs.append(f"DIFF (unattributed) {row['case_id']}: "
                            f"QEMU {row['qemu']['status']}/"
                            f"{row['qemu'].get('exit')} vs gem5 "
                            f"{row['gem5']['status']}/"
                            f"{row['gem5'].get('exit')}")
        elif want == "QEMU_ONLY_FAIL":
            row["note"] = (row.get("note") or "") + \
                " [handoff: separate QEMU debug task]"
    if strict_coverage and live is not None:
        errs += _check_coverage(rows, live)
    errs += _check_machines(rows)
    errs += _check_picolibc(rows)
    return errs, counts_for(rows)


# ---------------------------------------------------------------------------
# outputs
# ---------------------------------------------------------------------------

def _row_sort(rows):
    rows.sort(key=lambda r: (r["profile"], r["scope"], r["case_id"]))


def write_matrix_json(path, rows, ident, counts, sources):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    payload = {
        "schema": 1,
        "generated_at": ident.get("generated_at"),
        "engines": ident.get("engines", {}),
        "toolchain": ident.get("toolchain", {}),
        "bootrom": ident.get("bootrom", {}),
        "profiles": sorted({r["profile"] for r in rows}),
        "scopes": sorted({r["scope"] for r in rows}),
        "counts": {"%s/%s" % k: v for k, v in sorted(counts.items())},
        "sources": sources,
        "cases": rows,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, sort_keys=True)
        fh.write("\n")


def _non_agree(rows):
    return [r for r in rows if r["verdict"] != "AGREE_PASS"]


SNAPSHOT_MARKER = "<!-- 现场生成，勿手改 -->"


def _display_path(path):
    """Identity path for the committed snapshot: repo-relative or basename.

    ``docs/TestReports/`` snapshots must not carry runtime absolute paths
    (docs/TestReports/README.md); engine/BootROM identity stays anchored
    by md5/commit, so the path itself is rendered as a repo-relative path when
    it lives in the repo, otherwise as its basename.
    """
    if not path:
        return ""
    ap = os.path.abspath(path)
    repo = os.path.abspath(_REPO_ROOT)
    if ap == repo or ap.startswith(repo + os.sep):
        return os.path.relpath(ap, repo)
    return os.path.basename(ap)


def write_markdown(path, ident, rows, counts):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lines = [SNAPSHOT_MARKER, "",
             "# QEMU system <-> gem5 FS parity matrix", ""]
    lines.append("- **生成时间**：%s（UTC）" % ident.get("generated_at", ""))
    lines.append("- **数据来源**：`run_parity.py` 现场运行（本册行与计数由现场 "
                 "JSON 派生；JSON/日志落运行期目录，未入库）")
    lines.append("- **机器指纹**：见下「Engine / toolchain identity」（引擎 md5、"
                 "gem5 源码 commit、工具链与 BootROM md5）")
    lines.append("- **复现命令**：`python3 tdd/tools/parity/run_parity.py "
                 "…`（见 `tdd/tools/parity/README.md`「证据与快照」）")
    lines.append("")
    lines.append("> Generated by `tdd/tools/parity/run_parity.py`; "
                 "counts are derived from the rows, never typed by hand.")
    lines.append("> Pairing: QEMU system ↔ gem5 FS only (ADR-0048 D1/D2). "
                 "Timing/performance/log format are not compared.")
    lines.append("")
    lines.append("## Engine / toolchain identity")
    lines.append("")
    q = ident["engines"]["qemu"]
    g = ident["engines"]["gem5"]
    lines.append(f"- QEMU: `{_display_path(q['path'])}` md5 `{q['md5']}` "
                 f"version `{q.get('version','')}`")
    lines.append(f"- gem5: `{_display_path(g['path'])}` md5 `{g['md5']}`; "
                 f"config `{_display_path(g['config'])}` md5 "
                 f"`{g['config_md5']}`; source `{g.get('source_commit','')}`")
    for name, info in ident.get("bootrom", {}).items():
        lines.append(f"- BootROM `{name}`: `{_display_path(info['path'])}` md5 "
                     f"`{info['md5']}` size {info['size']}")
    tool = ", ".join(f"{k}=`{v['md5']}`" for k, v in
                     ident.get("toolchain", {}).items())
    lines.append(f"- Toolchain md5: {tool}")
    lines.append("")
    lines.append("## Counts per profile x scope")
    lines.append("")
    lines.append("| profile | scope | total | agree_pass | agree_fail | "
                 "gem5_only_fail | qemu_only_fail | diff | deferred | "
                 "skip_profile | blocked | N/A |")
    lines.append("| --- | --- | " + " | ".join(["---"] * 10) + " |")
    keys = ("total", "agree_pass", "agree_fail", "gem5_only_fail",
            "qemu_only_fail", "diff", "deferred", "skip_profile", "blocked",
            "n_a")
    for (profile, scope), c in sorted(counts.items()):
        lines.append("| %s | %s | %s |" % (
            profile, scope, " | ".join(str(c[k]) for k in keys)))
    lines.append("")
    lines.append("Cells not run by `sdd/data/tests-matrix.yaml`: `tiny/arch` "
                 "is N/A (tiny has no arch suite); `vast/picolibc` is not run "
                 "(vast has no picolibc suite).")
    lines.append("")
    lines.append("## Non-AGREE_PASS rows")
    lines.append("")
    bad = _non_agree(rows)
    if not bad:
        lines.append("None.")
    else:
        lines.append("| profile | scope | case_id | QEMU | gem5 | verdict | "
                     "attribution / note |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for r in bad:
            note = (r.get("attribution") or r.get("note") or "").replace(
                "|", "/")
            lines.append("| %s | %s | `%s` | %s/%s | %s/%s | %s | %s |" % (
                r["profile"], r["scope"], r["case_id"],
                r["qemu"]["status"], r["qemu"].get("exit"),
                r["gem5"]["status"], r["gem5"].get("exit"),
                r["verdict"], note))
    lines.append("")
    lines.append("## N/A / BLOCKED basis")
    lines.append("")
    if any(r["profile"] == "tiny" and r["scope"] == "arch" for r in rows):
        lines.append("- `tiny/arch`: `sdd/data/tests-matrix.yaml` (tiny has "
                     "no arch suite; Tiny has no cfx/monitor).")
    if any(r["case_id"].endswith("/math_test") and
           r["gem5"]["status"] == "PASS" for r in rows):
        lines.append("- `picolibc/math_test`: PASS (no B7 difference; fixed, "
                     "located and deregistered).")
    gem5_defects = [r for r in rows
                    if r["case_id"] in KNOWN_GEM5_BLOCKED
                    and r["gem5"]["status"] == "BLOCKED"]
    if gem5_defects:
        lines.append("- %d gem5 defect row(s) (%s): QEMU PASS / gem5 non-PASS, "
                     "registered BLOCKED with `raw_status` kept for audit and "
                     "handed to a separate gem5 task." % (
                         len(gem5_defects),
                         ", ".join("`%s`" % r["case_id"].rsplit("/", 1)[-1]
                                   for r in gem5_defects)))
    lines.append("")
    lines.append("## Evidence pointers")
    lines.append("")
    lines.append("- JSON: `%s`（运行期证据，未入库）"
                 % _display_path(ident.get("paths", {}).get("json")))
    lines.append("- Work dir: `%s`（运行期目录，未入库）"
                 % _display_path(ident.get("paths", {}).get("work_dir")))
    lines.append("- Evidence script: see `tdd/tools/parity/README.md`「证据与快照」")
    lines.append("")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
        fh.write("\n")


def _strip_time(doc):
    doc = copy.deepcopy(doc)
    doc.pop("generated_at", None)
    if isinstance(doc.get("engines"), dict):
        for v in doc["engines"].values():
            if isinstance(v, dict):
                v.pop("started", None)
    return json.dumps(doc, sort_keys=True)


# ---------------------------------------------------------------------------
# self-test / inject / matrix-only
# ---------------------------------------------------------------------------

def _synth_rows():
    good = []
    good.append(_row({"case_id": "inst/base/x.yaml#1:add", "profile": "tiny",
                      "scope": "inst"},
                     _rec("PASS", 0, {"expected_fault": None},
                          "kaiwu-tiny -bios t", ""),
                     _rec("PASS", 0, {"expected_fault": None},
                          "gem5 tiny", "")))
    good.append(_row({"case_id": "arch/umon/m5_semi_writec",
                      "profile": "vast", "scope": "arch"},
                     _rec("PASS", 64, {"console_expected": "41",
                                       "console_actual": "41",
                                       "console_ok": True,
                                       "bootrom_ok": True,
                                       "machine": "kaiwu-vast"},
                          "kaiwu-vast", ""),
                     _rec("PASS", 64, {"console_expected": "41",
                                       "console_actual": "41",
                                       "console_ok": True,
                                       "bootrom_ok": True},
                          "gem5 vast", "")))
    good.append(_row({"case_id": "embench/crc32-O0", "profile": "vast",
                      "scope": "embench"},
                     _rec("PASS", 0, {"guest_exit": 0},
                          "kaiwu-vast", "",
                          "qemu-vast-embench.py"),
                     _rec("PASS", 0, {"guest_exit": 0},
                          "gem5 --profile vast", "")))
    good.append(_row({"case_id": "picolibc/math_test", "profile": "tiny",
                      "scope": "picolibc"},
                     _rec("PASS", 0, {"qemu_class": "pass"}, "", ""),
                     _rec("PASS", 0, {}, "", "exit 0; Tested 4 functions, "
                                              "0 errors detected")))
    good.append(_row({"case_id": "inst/base/x.yaml#2:qonly",
                      "profile": "tiny", "scope": "inst"},
                     _rec("FAIL", 1, {"expected_fault": None}, "", ""),
                     _rec("PASS", 0, {"expected_fault": None}, "", "")))
    return good


def _mutations(rows):
    """Return [(name, mutate_fn, expected_rc)] on a deep copy of real rows."""
    out = []

    def pick(pred):
        for r in rows:
            if pred(r):
                return r
        return None

    agree_pass = pick(lambda r: r["verdict"] == "AGREE_PASS")
    agree_arch = pick(lambda r: r["verdict"] == "AGREE_PASS"
                      and r["scope"] == "arch")
    vast_emb = pick(lambda r: r["verdict"] == "AGREE_PASS"
                    and r["scope"] == "embench" and r["profile"] == "vast")
    pico = pick(lambda r: r["case_id"].endswith("/math_test"))

    def subset(doc):
        doc["cases"][0]["gem5"]["status"] = "FAIL"
        doc["cases"][0]["gem5"]["exit"] = 1

    if agree_pass:
        def subset_target(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == agree_pass["case_id"]
                     and x["profile"] == agree_pass["profile"])
            r["gem5"]["status"] = "FAIL"
            r["gem5"]["exit"] = (r["gem5"].get("exit") or 0) + 1
        out.append(("subset_violation", subset_target))

        def exit_mismatch(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == agree_pass["case_id"]
                     and x["profile"] == agree_pass["profile"])
            r["gem5"]["exit"] = (r["gem5"].get("exit") or 0) + 1
        out.append(("exit_mismatch", exit_mismatch))

        def qonly_mislabel(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == agree_pass["case_id"]
                     and x["profile"] == agree_pass["profile"])
            r["qemu"]["status"] = "FAIL"
            r["qemu"]["exit"] = 1
            r["gem5"]["status"] = "PASS"
            r["gem5"]["exit"] = 0
            r["verdict"] = "AGREE_PASS"
            r["note"] = "injected qemu-only-fail mislabel"
        out.append(("qemu_only_fail_mislabel", qonly_mislabel))
    if agree_arch:
        def visible(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == agree_arch["case_id"]
                     and x["profile"] == agree_arch["profile"])
            av = r["gem5"]["arch_visible"]
            av["console_actual"] = "42"
        out.append(("arch_visible_mismatch", visible))

    def drop_row(doc):
        doc["cases"].pop(0)
    out.append(("coverage_drop_row", drop_row))

    def dup_row(doc):
        doc["cases"].append(copy.deepcopy(doc["cases"][0]))
    out.append(("coverage_duplicate_row", dup_row))

    if vast_emb:
        def profile_leak(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == vast_emb["case_id"]
                     and x["profile"] == "vast")
            r["qemu"].pop("wrapper", None)
            r["qemu"]["machine"] = "kaiwu-tiny"
        out.append(("vast_embench_no_wrapper", profile_leak))

    tiny_row = pick(lambda r: r["profile"] == "tiny" and r["scope"] != "arch")
    if tiny_row:
        def tiny_runs_vast(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == tiny_row["case_id"]
                     and x["profile"] == "tiny")
            r["profile"] = "vast"
        out.append(("tiny_profile_leak", tiny_runs_vast))

    if pico:
        def picolibc_gem5_fail(doc):
            r = next(x for x in doc["cases"]
                     if x["case_id"] == pico["case_id"])
            r["gem5"]["status"] = "FAIL"
            r["gem5"]["exit"] = 1
            r["verdict"] = ""
        out.append(("picolibc_gem5_fail", picolibc_gem5_fail))

    def empty(doc):
        doc["cases"] = []
    out.append(("empty_matrix", empty))
    return out


def run_inject(doc, live):
    """Mutate real matrix rows; each mutation must be detected; then restore."""
    base_errors, _ = judge(doc["cases"], live, strict_coverage=True)
    if base_errors:
        print("INJECT: FAIL -- baseline matrix is not green: "
              + "; ".join(base_errors[:3]))
        return 1
    failures = []
    for name, mutate in _mutations(doc["cases"]):
        broken = copy.deepcopy(doc)
        mutate(broken)
        errs, _ = judge(broken["cases"], live, strict_coverage=True)
        detected = bool(errs)
        print(f"INJECT {name}: {'PASS (detected)' if detected else 'FAIL (not detected)'}"
              + (f" -> {errs[0]}" if detected else ""))
        if not detected:
            failures.append(name)
    if failures:
        print("INJECT: FAIL -- undetected mutations: " + ", ".join(failures))
        return 1
    print("INJECT: PASS -- every injected counter-example was detected")
    return 0


def _selftest_stale_json() -> list[str]:
    """Isolated regression: a crashing sub-runner must not fall back to a
    pre-existing JSON from the previous round."""
    import argparse as _argparse
    import pathlib
    import tempfile

    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        crash = base / "crash.py"
        crash.write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
        writer = base / "writer.py"
        writer.write_text(
            "import json, sys\n"
            "out = sys.argv[sys.argv.index('--json-out') + 1]\n"
            "if 'picolibc' in sys.argv[0]:\n"
            "    doc = {'results': [{'name': 'x', 'status': 'pass'}]}\n"
            "else:\n"
            "    doc = {'cases': [{'case_id': 'x', 'status': 'PASS'}]}\n"
            "json.dump(doc, open(out, 'w'))\n", encoding="utf-8")
        (base / "results.json").write_text(json.dumps(
            {"cases": [{"case_id": "x", "status": "PASS"}],
             "results": [{"name": "x", "status": "pass"}]}))
        args = _argparse.Namespace(
            qemu=str(crash), gem5=str(crash), gem5_config=str(crash),
            bootrom_tiny=str(crash), bootrom_vast=str(crash),
            bootrom_vast_inst=str(crash), work_dir=str(base), jobs=1,
            scope_timeout=5)
        out_json = str(base / "stale-inst.json")
        open(out_json, "w").write(json.dumps(
            {"cases": [{"case_id": "x", "status": "PASS"}]}))
        saved = SEMANTICS_GATE
        try:
            globals()["SEMANTICS_GATE"] = str(crash)
            try:
                _semantics_run(args, "tiny", "qemu", out_json,
                               str(base / "crash.log"))
                raised = False
            except SetupError:
                raised = True
        finally:
            globals()["SEMANTICS_GATE"] = saved
        if not raised:
            problems.append("crashed inst runner still judged from stale JSON")
        open(out_json, "w").write(json.dumps(
            {"cases": [{"case_id": "x", "status": "PASS"}]}))
        saved = SEMANTICS_GATE
        try:
            globals()["SEMANTICS_GATE"] = str(writer)
            rc, rows = _semantics_run(args, "tiny", "qemu", out_json,
                                      str(base / "fresh.log"))
            ok = rc == 0 and "x" in rows
        except SetupError as exc:
            ok = False
            problems.append("fresh JSON rejected: %s" % exc)
        finally:
            globals()["SEMANTICS_GATE"] = saved
        if not ok and not problems:
            problems.append("fresh inst JSON not accepted")

        qjson = base / "picolibc-qemu.json"
        qjson.write_text(json.dumps({"results": [{"name": "x",
                                                   "status": "pass"}]}))
        saved = PICOLIBC_TESTS
        try:
            globals()["PICOLIBC_TESTS"] = str(crash)
            try:
                _picolibc_run(args, str(base / "picolibc-crash.log"))
                raised = False
            except SetupError:
                raised = True
        finally:
            globals()["PICOLIBC_TESTS"] = saved
        if not raised:
            problems.append("crashed picolibc runner still judged from stale JSON")
    return problems


def _selftest_timeout() -> list[str]:
    """Timeout must kill the whole tree (a setsid grandchild must not survive)."""
    import signal as _signal
    import tempfile

    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        base = pathlib.Path(tmp)
        stub = base / "stub_driver.py"
        pidfile = base / "grandchild.pid"
        stub.write_text(
            "import subprocess, sys, time\n"
            "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
            "open(sys.argv[1], 'w').write(str(child.pid))\n"
            "time.sleep(300)\n", encoding="utf-8")
        log_path = str(base / "timeout.log")
        rc = _run_logged([sys.executable, str(stub), str(pidfile)],
                         log_path, timeout=1)
        child_pid = 0
        if pidfile.is_file():
            try:
                child_pid = int(pidfile.read_text().strip())
            except ValueError:
                child_pid = 0
        alive = False
        if child_pid:
            try:
                os.kill(child_pid, 0)
                alive = True
            except (ProcessLookupError, PermissionError):
                alive = False
        if alive:
            try:
                os.kill(child_pid, _signal.SIGKILL)
            except ProcessLookupError:
                pass
        log_text = (pathlib.Path(log_path).read_text(encoding="utf-8",
                                                     errors="replace")
                    if os.path.isfile(log_path) else "")
        if rc != 124:
            problems.append("timeout rc=%r (want 124)" % rc)
        if child_pid <= 0 or alive:
            problems.append("setsid grandchild survived: pid=%d alive=%s"
                            % (child_pid, alive))
        if "[PARITY] TIMEOUT" not in log_text:
            problems.append("timeout note missing from log")
    return problems


def self_test():
    rows = _synth_rows()
    live = {}
    for row in rows:
        live.setdefault((row["profile"], row["scope"]), []).append(
            {"case_id": row["case_id"], "profile": row["profile"],
             "scope": row["scope"]})
    errs, _ = judge(copy.deepcopy(rows), live, strict_coverage=True)
    if errs:
        print("SELF-TEST: FAIL -- synthetic baseline red: " + "; ".join(errs))
        return 1
    doc = {"cases": rows}
    rc = run_inject(doc, live)
    stale = _selftest_stale_json()
    timeout_problems = _selftest_timeout()
    for problem in stale:
        print("SELF-TEST: FAIL -- %s" % problem)
    for problem in timeout_problems:
        print("SELF-TEST: FAIL -- %s" % problem)
    if rc == 0 and not stale and not timeout_problems:
        print("SELF-TEST: PASS")
    return rc or (1 if (stale or timeout_problems) else 0)


def matrix_only(args):
    _require_file(args.matrix_only, "matrix JSON")
    with open(args.matrix_only, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    rows = doc.get("cases")
    if not isinstance(rows, list) or not rows:
        print("run_parity: ERROR: matrix has zero cases", file=sys.stderr)
        return 2
    live = enumerate_all(args)
    errs, counts = judge(rows, live, strict_coverage=True)
    _row_sort(rows)
    if args.direct_check:
        derr = direct_check(args, rows)
        if derr:
            for e in derr:
                print("FAIL: " + e)
            print("matrix-only: direct-check FAIL")
            return 1
        print("direct-check: PASS")
    if args.inject:
        return run_inject(doc, live)
    if args.markdown:
        ident = {"generated_at": doc.get("generated_at"), "engines":
                 doc.get("engines", {}), "toolchain": doc.get("toolchain", {}),
                 "bootrom": doc.get("bootrom", {}),
                 "paths": doc.get("sources", {}).get("paths", {})}
        ident["paths"].setdefault("json", os.path.abspath(args.matrix_only))
        write_markdown(args.markdown, ident, rows, counts)
    if args.json:
        ident = {"generated_at": doc.get("generated_at"), "engines":
                 doc.get("engines", {}), "toolchain": doc.get("toolchain", {}),
                 "bootrom": doc.get("bootrom", {}),
                 "paths": doc.get("sources", {}).get("paths", {})}
        ident["paths"].setdefault("json", os.path.abspath(args.matrix_only))
        write_matrix_json(args.json, rows, ident, counts,
                          doc.get("sources", {}))
    if args.repro_check:
        if not args.json:
            print("run_parity: ERROR: --repro-check requires --json",
                  file=sys.stderr)
            return 2
        with open(args.json, "r", encoding="utf-8") as fh:
            first = _strip_time(json.load(fh))
        rows2 = copy.deepcopy(rows)
        _e2, counts2 = judge(rows2, live, strict_coverage=True)
        _row_sort(rows2)
        tmp = os.path.join(args.work_dir, "repro-matrix.json")
        ident2 = {"generated_at": doc.get("generated_at"), "engines":
                  doc.get("engines", {}), "toolchain": doc.get("toolchain", {}),
                  "bootrom": doc.get("bootrom", {}),
                  "paths": doc.get("sources", {}).get("paths", {})}
        write_matrix_json(tmp, rows2, ident2, counts2, doc.get("sources", {}))
        with open(tmp, "r", encoding="utf-8") as fh:
            second = _strip_time(json.load(fh))
        os.remove(tmp)
        if first != second:
            print("repro-check: FAIL")
            return 1
        print("repro-check: PASS (rejudge+reserialise byte-identical apart "
              "from generated_at)")
    for e in errs:
        print("FAIL: " + e)
    print(f"matrix-only: {len(rows)} rows, "
          f"{'FAIL' if errs else 'PASS'}")
    return 1 if errs else 0


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def parse_args(argv):
    ap = argparse.ArgumentParser(
        description="QEMU system <-> gem5 FS same-mode parity")
    ap.add_argument("--profiles", default="tiny,vast")
    ap.add_argument("--scopes", default="arch,embench,picolibc",
                    help="scope 列表（inst 已退役；传 inst ⇒ setup error）")
    ap.add_argument("--qemu", default=".dadao/cross-toolchain/bin/"
                                     "qemu-system-dadao")
    ap.add_argument("--gem5", default=".work/source/gem5/build/DADAO/gem5.opt")
    ap.add_argument("--gem5-config",
                    default=".work/source/gem5/configs/dadao/fs.py")
    ap.add_argument("--bootrom-tiny",
                    default=".dadao/tests/bootrom/tiny/bootrom_tiny.bin")
    ap.add_argument("--bootrom-vast",
                    default=".dadao/tests/bootrom/step5/"
                            "bootrom_step5.bin")
    ap.add_argument("--bootrom-vast-inst",
                    default=".dadao/tests/bootrom/step5/"
                            "bootrom_step5_inst.bin",
                    help="Vast inst matrix BootROM (Makefile VAST_BOOTROM_INST)")
    ap.add_argument("--embench-src", default=".work/source/embench-iot")
    ap.add_argument("--work-dir",
                    default="/tmp/opencode/qemu-gem5-parity/run")
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=600,
                    help="per-guest timeout (seconds)")
    ap.add_argument("--scope-timeout", type=int, default=14400,
                    help="whole-driver timeout (seconds)")
    ap.add_argument("--json", default=None)
    ap.add_argument("--markdown", default=None,
                    help="live Markdown snapshot (runtime location); the "
                         "committed copy lives in docs/TestReports/<M>-<主题>.md "
                         "and is written by the evidence script (cp), never "
                         "hand-edited")
    ap.add_argument("--only", default=None, help="filter to one case_id")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--inject", action="store_true")
    ap.add_argument("--matrix-only", default=None)
    ap.add_argument("--repro-check", action="store_true")
    ap.add_argument("--allow-repo-write", action="store_true")
    ap.add_argument("--direct-check", action="store_true")
    args = ap.parse_args(argv)

    args.profiles = [p.strip() for p in args.profiles.split(",") if p.strip()]
    args.scopes = [s.strip() for s in args.scopes.split(",") if s.strip()]
    bad = [p for p in args.profiles if p not in PROFILES]
    if bad:
        ap.error(f"unknown profile(s): {bad}")
    bad = [s for s in args.scopes if s not in SCOPES]
    if bad:
        ap.error(f"unknown scope(s): {bad}")
    if args.profiles == ["vast"] and "picolibc" in args.scopes:
        ap.error("picolibc is Tiny-only (sdd/data/tests-matrix.yaml: vast lacks unit/picolibc)")
    return args


def _guard_repo_write(args):
    repo = os.path.abspath(_REPO_ROOT)
    for value in (args.json, args.markdown):
        if not value:
            continue
        path = os.path.abspath(value)
        if path.startswith(repo + os.sep) and not args.allow_repo_write:
            raise SetupError(f"refusing to write inside the repo without "
                             f"--allow-repo-write: {value}")


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        _guard_repo_write(args)
        if args.self_test:
            return self_test()
        if args.matrix_only:
            return matrix_only(args)
        if args.inject:
            print("run_parity: ERROR: --inject requires --matrix-only "
                  "<matrix.json>", file=sys.stderr)
            return 2
        live = enumerate_all(args)
        if args.list:
            for (profile, scope), templates in sorted(live.items()):
                print(f"{profile}/{scope}: {len(templates)} case(s)")
                for t in templates:
                    extra = ""
                    if t.get("expected"):
                        extra = f" [{t['expected']}]"
                    print(f"  {t['case_id']}{extra}")
            return 0
        os.makedirs(args.work_dir, exist_ok=True)
        ident = engine_identity(args)
        rows, sources = build_rows(args, live)
        if args.only:
            rows = [r for r in rows if r["case_id"] == args.only]
            if not rows:
                raise SetupError(f"--only {args.only!r}: no such case_id")
        # baseline verdicts (so inject/consistency sees a normal matrix)
        errs, counts = judge(rows, live, strict_coverage=not args.only)
        _row_sort(rows)
        counts = counts_for(rows)
        sources["paths"] = {"work_dir": os.path.abspath(args.work_dir),
                            "json": os.path.abspath(args.json)
                            if args.json else None}
        if args.json:
            write_matrix_json(args.json, rows, ident, counts, sources)
        if args.markdown:
            write_markdown(args.markdown, ident, rows, counts)
        if args.direct_check:
            derr = direct_check(args, rows)
            if derr:
                print("direct-check: FAIL -- " + "; ".join(derr))
                return 1
            print("direct-check: PASS")
        if args.repro_check:
            if not args.json:
                raise SetupError("--repro-check requires --json")
            with open(args.json, "r", encoding="utf-8") as fh:
                first = _strip_time(json.load(fh))
            rows2 = copy.deepcopy(rows)
            _errs2, counts2 = judge(rows2, live,
                                    strict_coverage=not args.only)
            _row_sort(rows2)
            tmp = os.path.join(args.work_dir, "repro-matrix.json")
            write_matrix_json(tmp, rows2, ident, counts2, sources)
            with open(tmp, "r", encoding="utf-8") as fh:
                second = _strip_time(json.load(fh))
            os.remove(tmp)
            if first != second:
                print("repro-check: FAIL")
                return 1
            print("repro-check: PASS (rejudge+reserialise is byte-identical "
                  "apart from generated_at)")
        for e in errs:
            print("FAIL: " + e)
        if errs:
            print(f"run_parity: FAIL ({len(errs)} issue(s))")
            return 1
        print("run_parity: PASS")
        return 0
    except SetupError as exc:
        print(f"run_parity: BLOCKED/setup error: {exc}", file=sys.stderr)
        return 2


# ---------------------------------------------------------------------------
# direct gem5 runs (bypass the shim), proving the matrix is not mapping-only
# ---------------------------------------------------------------------------

def _run_gem5_direct(args, profile, extra, log_path, bootrom=None):
    env = _engine_env(args, profile, gem5=True)
    cmd = [os.path.abspath(args.gem5), "--outdir",
           os.path.join(args.work_dir, "direct-out", profile),
           os.path.abspath(args.gem5_config), "--profile", profile,
           "--semihost", "on"]
    if bootrom is None and profile == "vast":
        bootrom = os.path.abspath(args.bootrom_vast)
    if bootrom:
        cmd += ["--bootrom", os.path.abspath(bootrom)]
    cmd += extra
    return _run_logged(cmd, log_path, env=env, timeout=args.timeout)


def direct_check(args, rows):
    """Run at least one arch/embench case directly through gem5.opt.

    Uses the same artifacts the mapped run used (arch/embench artifacts persist
    in the driver work dirs), so a mismatch with the shim exit is a
    mapping-layer bug. `inst` 直跑随 YAML 载体退役删除：现载体
    是 `.S`，由 L2 `check-inst-asm` 覆盖。
    """
    errs = []
    picked = {}
    for row in rows:
        if row["scope"] not in ("arch", "embench"):
            continue
        if row["scope"] == "arch" and not row["case_id"].startswith(
                "arch/umon/"):
            continue  # direct-check uses an arch smoke case, not a probe check
        if row["scope"] == "arch" and not (
                row["gem5"].get("arch_visible") or {}).get("console_expected"):
            continue  # prefer a console-bearing smoke case so the evidence file
                      # proves console capture as well as exit propagation
        if row["gem5"]["status"] in ("PASS", "FAIL") \
                and row["scope"] not in picked:
            picked[row["scope"]] = row
    for scope in ("arch", "embench"):
        if scope not in picked:
            errs.append(f"direct-check: no comparable {scope} row found "
                        f"(cannot prove the scope bypasses the shim)")
    # arch smoke: reuse the bin produced by the mapped gem5 run
    row = picked.get("arch")
    if row and row["case_id"].startswith("arch/umon/"):
        name = row["case_id"].rsplit("/", 1)[1]
        bin_path = os.path.join(args.work_dir, "arch-vast-gem5", name + ".bin")
        if not os.path.isfile(bin_path):
            errs.append(f"arch direct: artifact missing {bin_path}")
        else:
            console = os.path.join(args.work_dir, "direct", name + ".console")
            trace = os.path.join(args.work_dir, "direct", name + ".cpu.log")
            rc = _run_gem5_direct(
                args, "vast",
                ["--kernel", bin_path, "--console-out", console,
                 "--trace-cpu", trace],
                os.path.join(args.work_dir, "direct", name + ".log"))
            for path, what in ((console, "console"), (trace, "trace")):
                if not os.path.isfile(path) or os.path.getsize(path) == 0:
                    errs.append(f"arch direct: {what} evidence missing/empty "
                                f"{path}")
            if rc != row["gem5"]["exit"]:
                errs.append(f"arch direct exit {rc} != matrix "
                            f"{row['gem5']['exit']} ({name})")
            else:
                print(f"direct-check arch {name}: exit {rc} == matrix "
                      f"(console={console}, trace={trace})")
    # embench: reuse the ELF produced by the mapped gem5 run
    row = picked.get("embench")
    if row:
        bench = row["case_id"].split("/", 1)[1].rsplit("-O", 1)[0]
        opt = row["case_id"].rsplit("-O", 1)[1]
        elf = os.path.join(args.work_dir, "emb-%s-gem5" % row["profile"],
                           "O" + opt, bench, bench + ".elf")
        if not os.path.isfile(elf):
            errs.append(f"embench direct: artifact missing {elf}")
        else:
            rc = _run_gem5_direct(
                args, row["profile"], ["--kernel", elf],
                os.path.join(args.work_dir, "direct",
                             f"{bench}-O{opt}.log"))
            if rc != row["gem5"]["exit"]:
                errs.append(f"embench direct exit {rc} != matrix "
                            f"{row['gem5']['exit']} ({row['case_id']})")
            else:
                print(f"direct-check embench {row['case_id']}: exit {rc} == "
                      f"matrix")
    return errs


if __name__ == "__main__":
    sys.exit(main())
