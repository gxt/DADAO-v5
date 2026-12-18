#!/usr/bin/env python3
"""L1 gate: shared build-tree / install-root writer guard (``ISS-373``).

Why: parallel tasks share ``.work/`` and the install root (task worktrees symlink
them into the main worktree), so one session's rebuild silently replaced the
binaries another session was reading => false FAIL, and the mirror image (a batch
that read the *old* binary) is a false PASS.  The mechanism and its boundary are
in sdd/process/Process-07 ; the registry/guard itself is
``sdd/flow/writer_guard.py``.

This gate proves, on a throw-away tree (never the real registry, never a real
build), that the four required behaviours are real and each has a reachable
FAIL path:
  W1  writer active  => reader entry refuses (rc 75) and does not execute the
                         binary; ``--allow-concurrent`` passes and is logged.
  W2  binary replaced while the batch runs => FAIL ("二进制在跑批期间被替换");
                         unchanged => green (the control that keeps W2 honest).
  W3  stale records (pid gone / pid recycled / garbled) are detected, ignored by
                         readers, removed by ``clean`` (idempotent) and auto-
                         purged by the next writer.
  W4  normal path not disturbed: a writer's record exists while it runs and is
                         cleared after; a reader nested inside its own writer
                         (same make tree: ``install-host -> check-install-tools``)
                         is *not* refused.
  W5  state-dir override is never silent: a non-default ``--state-dir`` /
                         ``DADAO_WRITER_STATE_DIR`` prints a WARNING on stderr
                         and logs it; the default path (implicit or explicit)
                         stays quiet.

Plus the wiring that keeps the above from rotting (mechanical, reachable FAIL):

  S1  every declared batch/evidence entry still calls
      ``writer_guard.start_guard`` *and* ``writer_guard.finish_guard``; the
      kernel suite also re-baselines *after* its own kernel build (:
      the snapshot must not predate the build); every listed entry file still
      exists (a removed file is a stale inventory row, not a pass);
  S2  ``Makefile``'s ``WRITER_TARGET_COMPONENTS`` covers every gate-locked
      target that writes the shared trees (``build-*`` / ``install-*``), names
      only known components, and every guarded target is gate-locked;
  S3  ``make`` really expands a guarded target into a ``writer_guard.py run``
      command (and an unguarded one without it); the default state dir is not
      exported or passed (only a non-default ``WRITER_STATE_DIR`` is);
  S4  ``check-writer-guards`` is wired into ``_locked-check`` (L1);
  S5  the linux build-tree entries (``make_defconfig.py`` / ``make_vmlinux.py``
      / ``make_initramfs.py``) still call ``writer_guard.register_writer`` and
      derive the component from the actual build root
      (``writer_guard.component_of(...)``), never a hardcoded ``"linux"`` --
      a direct call (probe/suite) bypasses the ``make`` wrapper, so the entry
      itself must be the writer.
  S6  the ``make``-side ``run`` path (``writer_guard.py cmd_run``) applies the
      same grain to the ``linux`` component: it derives the component from the
      actual build root before registering, so ``make linux-*`` with a private
      ``DADAO_LINUX_BUILD`` root registers nothing and runs in parallel with a
      shared writer/reader . Both branches are exercised live:
      private root => no extra record, shared root => an extra record.

Usage:  python3 sdd/flow/check_writer_guards.py [--keep] [--verbose]
Exit:   0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GUARD = REPO / "sdd" / "flow" / "writer_guard.py"
MAKEFILE = REPO / "Makefile"
ENV_STATE = "DADAO_WRITER_STATE_DIR"

# Declared batch / evidence entries (sdd/process/Process-07). Each one must keep
# the start/finish guard calls -- that is S1, so a silent regression goes red.
READER_ENTRIES = [
    "tdd/ee-tiny/run_inst_tiny.py",
    "tdd/tools/arch/run_m5_e2e.py",
    # run_{rnd,minmax,fma,clmul}_probe.py 已退役（入口文件删除）：前三者
    # clmul
    "tdd/tools/unit/run_codegen_e2e.py",
    "tdd/tools/unit/run_elf_e2e.py",
    "tdd/tools/diff_ir_lli.py",
    "tdd/ee-user/run_libc_test_user.py",
    "tdd/ee-user/run_llvm_ts_user.py",
    "tdd/ee-user/run_embench_user.py",
    "tdd/ee-tiny/run_embench_tiny.py",
    "tdd/tools/l3_run.py",
    "tdd/tools/longrace.py",
    "tdd/ee-user/run_ansibench_user.py",
    "sim/tests/unit/gem5/check_tiny_hmon.py",
    "tdd/ee-tiny/run_picolibc_tests_tiny.py",
    "sim/tools/qemu/user_mode_smoke.py",
    # (fd56e7ac9) retired the YAML execution path of
    # `sim/tools/qemu/semantics_gate.py`: it now only reaches `--form-check`
    # (static reads of `sim/qemu/patches` + `sdd/flow/**` text), never a
    # guarded binary, so it cannot be a read-guard entry any more.
    "sim/tools/qemu/k0_boot_probe.py",
    # ISS-left-016: the kernel suite reads the shared linux build tree.
    "kernel/tools/linux/suite/run_suite.py",
]

# ISS-462: entries that write the shared linux build tree and are reachable
# without the `make` wrapper (probes / suite drivers import them). Each must
# self-register and derive the component from the actual build root, or a
# direct call silently collides with a concurrent writer.
WRITER_ENTRIES = [
    "kernel/tools/linux/make_defconfig.py",
    "kernel/tools/linux/make_vmlinux.py",
    "userland/images/minifs/make_initramfs.py",
]


class Report:
    def __init__(self, verbose: bool = False):
        self.checks = 0
        self.failures = 0
        self.verbose = verbose

    def check(self, name: str, ok: bool, detail: str) -> bool:
        self.checks += 1
        print(f"  {'PASS' if ok else 'FAIL'}  {name}  ({detail})", flush=True)
        if not ok:
            self.failures += 1
        return ok

    def note(self, text: str) -> None:
        if self.verbose:
            print(f"        {text}", flush=True)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _makefile_var(text: str, name: str) -> str:
    """Value of a (possibly backslash-continued) make assignment."""
    pattern = re.compile(rf"^{re.escape(name)}\s*[?:]?=\s*(.*)$", re.MULTILINE)
    match = pattern.search(text)
    if not match:
        return ""
    value = match.group(1)
    lines = [value]
    tail = text[match.end():].splitlines()[1:]
    for line in tail:
        if lines[-1].rstrip().endswith("\\"):
            lines[-1] = lines[-1].rstrip()[:-1]
            lines.append(line)
        else:
            break
    return " ".join(part.strip() for part in lines if part.strip())


def _parse_writer_table(text: str) -> dict[str, list[str]]:
    raw = _makefile_var(text, "WRITER_TARGET_COMPONENTS")
    table: dict[str, list[str]] = {}
    for token in raw.split():
        if ":" not in token:
            table[token] = []
            continue
        target, comps = token.split(":", 1)
        table[target] = [c for c in comps.split(",") if c]
    return table


def _gate_locked_targets(text: str) -> list[str]:
    raw = _makefile_var(text, "GATE_LOCKED_TARGETS")
    return raw.split()


def _known_components() -> set[str]:
    sys.path.insert(0, str(REPO / "sdd" / "flow"))
    import writer_guard  # noqa: E402

    return set(writer_guard.COMPONENTS)


def _run(cmd: list[str], env: dict, timeout: float = 120.0) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(REPO), env=env, capture_output=True,
                          text=True, timeout=timeout)


def _spawn_writer(env: dict, component: str, seconds: float,
                  extra: list[str] | None = None) -> subprocess.Popen:
    """Start a live writer (``writer_guard.py run`` sleeping) and wait for its record."""
    args = [sys.executable, str(GUARD), "run", "--component", component,
            "--target", "gate-holder", "--"] + (extra or []) + [
        sys.executable, "-c", f"import time; time.sleep({seconds})"]
    proc = subprocess.Popen(args, cwd=str(REPO), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True)
    state = Path(env[ENV_STATE])
    deadline = time.monotonic() + 15.0
    while time.monotonic() < deadline:
        if any(p.name.startswith(component) for p in state.glob("*.json")):
            return proc
        if proc.poll() is not None:
            break
        time.sleep(0.05)
    proc.kill()
    raise RuntimeError("writer record never appeared")


def _stub_binary(path: Path, marker: Path) -> None:
    path.write_text("#!/bin/sh\n: > %r\nexit 2\n" % str(marker), encoding="utf-8")
    path.chmod(0o755)


def _function_body(text: str, name: str) -> str:
    """Source of one top-level ``def <name>`` (up to the next top-level block)."""
    match = re.search(rf"^def {re.escape(name)}\(", text, re.MULTILINE)
    if not match:
        return ""
    rest = text[match.end():]
    end = re.search(r"^(def |class |if __name__)", rest, re.MULTILINE)
    return rest[:end.start()] if end else rest


# ---------------------------------------------------------------------------
# static wiring (S1-S5)
# ---------------------------------------------------------------------------

def static_checks(rep: Report) -> None:
    print("S1 reader entries still call the guard", flush=True)
    missing = []
    for rel in READER_ENTRIES:
        text = _read(REPO / rel)
        if "writer_guard.start_guard(" not in text \
                or "writer_guard.finish_guard(" not in text:
            missing.append(rel)
    rep.check("S1 guarded-reader-wiring", not missing,
              f"entries={len(READER_ENTRIES)} (live count), missing={missing or 0}")

    # : the kernel suite builds its own vmlinux *after* start, so
    # the read-guard baseline must be refreshed between that build and the boot;
    # otherwise every rebuild round reports "binary replaced".
    suite = _read(REPO / "kernel/tools/linux/suite/run_suite.py").splitlines()
    # Match by call, not by an exact argument list: the kernel build and the
    # boot call both gained keyword/variadic arguments (external initrd,
    # OOM-panic tuple) and a literal single-line match would silently go stale.
    build = next((n for n, line in enumerate(suite)
                  if "build_kernel(" in line and "def " not in line), None)
    refresh = next((n for n, line in enumerate(suite)
                    if line.strip() == "guard.refresh()"), None)
    boot = next((n for n, line in enumerate(suite)
                 if "= boot(" in line), None)
    ordered = None not in (build, refresh, boot) and build < refresh < boot
    rep.check("S1b run_suite refresh after own build", ordered,
              f"build={build} refresh={refresh} boot={boot}")
    # Anti-drift (removed `semantics_gate.py`'s execution path
    # but the entry stayed listed => S1 red on master): a listed entry that no
    # longer exists is a stale inventory row, never a pass.
    gone = [rel for rel in READER_ENTRIES + WRITER_ENTRIES
            if not (REPO / rel).is_file()]
    rep.check("S1c listed-entry-files-exist", not gone,
              f"lists={len(READER_ENTRIES)}+{len(WRITER_ENTRIES)} (live count), "
              f"missing-files={gone or 0}")

    print("S2 Makefile writer table covers the shared-tree writers", flush=True)
    text = _read(MAKEFILE)
    table = _parse_writer_table(text)
    gate_locked = _gate_locked_targets(text)
    known = _known_components()
    derived = sorted(t for t in gate_locked
                     if t.startswith("build-") or t.startswith("install-"))
    uncovered = [t for t in derived if t not in table]
    not_locked = [t for t in table if t not in gate_locked]
    bad_comp = sorted({c for comps in table.values() for c in comps if c not in known})
    no_comp = sorted(t for t, comps in table.items() if not comps)
    rep.check("S2a every gate-locked build-/install- target registers",
              not uncovered,
              f"derived={len(derived)} live count, uncovered={uncovered or 0}")
    rep.check("S2b every registered target is gate-locked", not not_locked,
              f"registered={len(table)}, not-gate-locked={not_locked or 0}")
    rep.check("S2c every registered component exists in writer_guard.COMPONENTS",
              not bad_comp and not no_comp,
              f"known={sorted(known)}, unknown={bad_comp or 0}, "
              f"targets-without-component={no_comp or 0}")

    print("S3 make expands guarded targets through writer_guard", flush=True)
    cases = {"build-gem5": ["gem5"], "install-host": ["llvm", "qemu"]}
    probe = Path(tempfile.mkdtemp(prefix="writer-guard-make-"))
    try:
        mk = probe / "probe.mk"
        for target, comps in cases.items():
            mk.write_text(
                "include %s\n"
                "probe-writer:\n"
                "\t@echo '$(call writer-wrapped,%s)'\n"
                "probe-plain:\n"
                "\t@echo '$(call writer-wrapped,%s)'\n" % (MAKEFILE, target,
                                                           "check-inst-asm"),
                encoding="utf-8")
            out = _run(["make", "-f", str(mk), "--no-print-directory",
                        "probe-writer"], dict(os.environ))
            line = out.stdout.strip()
            expected = " ".join(f"--component {c}" for c in comps)
            rep.check(f"S3a make-wraps-{target}",
                      out.returncode == 0 and "writer_guard.py run" in line
                      and expected in line and f"--target {target}" in line,
                      f"rc={out.returncode}, has-components={expected in line}")
            rep.note(line)
        out = _run(["make", "-f", str(mk), "--no-print-directory", "probe-plain"],
                   dict(os.environ))
        line = out.stdout.strip()
        rep.check("S3b unguarded-target-not-wrapped",
                  out.returncode == 0 and "writer_guard.py run" not in line
                  and "_locked-check-inst-asm" in line,
                  f"rc={out.returncode}, wrapped={'writer_guard.py run' in line}")

        # Default state dir must stay implicit (neither exported nor passed);
        # a non-default WRITER_STATE_DIR must still reach both the wrapper and
        # the reader environment.
        probe_env = {k: v for k, v in os.environ.items()
                     if k not in (ENV_STATE, "WRITER_STATE_DIR")}
        mk.write_text(
            "include %s\n"
            "probe-state-env:\n"
            "\t@printf 'STATE_ENV=%%s\\n' \"$$DADAO_WRITER_STATE_DIR\"\n"
            "probe-wrapped:\n"
            "\t@echo '$(call writer-wrapped,install-host)'\n" % MAKEFILE,
            encoding="utf-8")
        d_env = _run(["make", "-f", str(mk), "--no-print-directory",
                      "probe-state-env"], probe_env)
        d_wrap = _run(["make", "-f", str(mk), "--no-print-directory",
                       "probe-wrapped"], probe_env)
        d_line = d_wrap.stdout.strip()
        default_quiet = (d_env.returncode == 0
                         and d_env.stdout.strip() == "STATE_ENV="
                         and d_wrap.returncode == 0
                         and "--component llvm" in d_line
                         and "--state-dir" not in d_line)
        override = probe / "override-writers"
        o_env = _run(["make", "-f", str(mk), "--no-print-directory",
                      "probe-state-env", f"WRITER_STATE_DIR={override}"],
                     probe_env)
        o_wrap = _run(["make", "-f", str(mk), "--no-print-directory",
                       "probe-wrapped", f"WRITER_STATE_DIR={override}"],
                      probe_env)
        o_line = o_wrap.stdout.strip()
        override_forwarded = (
            o_env.returncode == 0
            and o_env.stdout.strip() == f"STATE_ENV={override}"
            and o_wrap.returncode == 0
            and f'--state-dir "{override}"' in o_line)
        rep.check("S3c default-state-dir-not-exported-or-passed",
                  default_quiet,
                  f"env-rc={d_env.returncode}, env-out={d_env.stdout.strip()!r}, "
                  f"wrap-rc={d_wrap.returncode}, "
                  f"has-state-dir={'--state-dir' in d_line}")
        rep.check("S3d non-default-state-dir-forwarded",
                  override_forwarded,
                  f"env-rc={o_env.returncode}, "
                  f"env-out={o_env.stdout.strip()!r}, wrap-rc={o_wrap.returncode}, "
                  f"has-state-dir={'--state-dir' in o_line}")
    finally:
        shutil.rmtree(probe, ignore_errors=True)

    print("S4 gate is wired into L1", flush=True)
    match = re.search(r"^_locked-check:(.*)$", text, re.MULTILINE)
    prereqs = match.group(1).split() if match else []
    rep.check("S4 check-writer-guards-in-L1",
              "check-writer-guards" in prereqs,
              f"in _locked-check prerequisites="
              f"{'check-writer-guards' in prereqs}, prereqs={len(prereqs)}")

    print("S5 linux build-tree entries self-register from the build root",
          flush=True)
    missing = [rel for rel in WRITER_ENTRIES
               if "writer_guard.register_writer(" not in _read(REPO / rel)]
    rep.check("S5a entry-self-registration", not missing,
              f"entries={len(WRITER_ENTRIES)} (live count), "
              f"missing={missing or 0}")
    nonderived = [rel for rel in WRITER_ENTRIES
                  if "writer_guard.component_of(" not in _read(REPO / rel)]
    hardcoded = [rel for rel in WRITER_ENTRIES
                 if re.search(r"register_writer\(\s*[\"']linux[\"']",
                              _read(REPO / rel))]
    rep.check("S5b component-derived-from-build-root", not nonderived,
              f"entries={len(WRITER_ENTRIES)} (live count), "
              f"not-derived={nonderived or 0}")
    rep.check("S5c no-hardcoded-linux-component", not hardcoded,
              f"entries={len(WRITER_ENTRIES)} (live count), "
              f"hardcoded={hardcoded or 0}")


def check_s6(rep: Report, tmp: Path, env: dict) -> None:
    """S6: the ``run`` path narrows ``linux`` to the actual build root.

    ``make linux-*`` still hands ``--component linux`` down from
    ``WRITER_TARGET_COMPONENTS`` (that table is not changed); the registry must
    nevertheless follow the build root: private ``DADAO_LINUX_BUILD`` root =>
    nothing registered (parallel-safe), shared tree => registered.  Proven by
    running the real CLI twice with a live shared writer, each probe asserting
    from *inside* the run that its own record (non-``linux.json``) is
    absent/present -- so a regression to unconditional registration flips both.
    """
    print("S6 run path derives the linux component from the build root", flush=True)
    state = Path(env[ENV_STATE])
    code = "\n".join(line.split("#", 1)[0]
                     for line in _function_body(_read(GUARD), "cmd_run").splitlines())
    derivation = "component_of(" in code or "DADAO_LINUX_BUILD" in code
    rep.check("S6a run-path-derives-linux-from-build-root", derivation,
              f"cmd_run code lines={len([l for l in code.splitlines() if l.strip()])} "
              f"(live count), derivation={derivation}")

    for leftover in state.glob("linux*.json"):
        leftover.unlink()
    private = tmp / "private-linux-build"
    private.mkdir(parents=True, exist_ok=True)
    holder = _spawn_writer(env, "linux", 10.0)
    try:
        # inside the run: list the records *this* writer registered (the holder
        # owns the canonical `linux.json`, a second shared-root writer gets
        # `linux.<pid>.json`); exit 3 when the observed set is not the wanted one.
        probe_code = (
            "import glob, os, sys\n"
            "want, state = sys.argv[1], sys.argv[2]\n"
            "extra = sorted(os.path.basename(p) for p in "
            "glob.glob(os.path.join(state, 'linux*.json'))\n"
            "               if os.path.basename(p) != 'linux.json')\n"
            "print('registered-records', extra)\n"
            "sys.exit(0 if (extra if want == 'some' else not extra) else 3)\n")

        def probe(want: str, extra_env: dict) -> subprocess.CompletedProcess:
            return _run([sys.executable, str(GUARD), "run",
                         "--component", "linux", "--target", f"s6-{want}", "--",
                         sys.executable, "-c", probe_code, want, str(state)],
                        dict(env, **extra_env))

        p = probe("none", {"DADAO_LINUX_BUILD": str(private)})
        skipped = "not registering a writer for 'linux'" in p.stderr
        rep.check("S6b private-root-registers-nothing-and-runs",
                  p.returncode == 0 and skipped and "REFUSED" not in p.stderr,
                  f"rc={p.returncode} (want 0), skip-msg={skipped}, "
                  f"refused={'REFUSED' in p.stderr}")
        q = probe("some", {})
        rep.check("S6c shared-root-still-registers",
                  q.returncode == 0 and "REFUSED" not in q.stderr,
                  f"rc={q.returncode} (want 0), "
                  f"refused={'REFUSED' in q.stderr}")
    finally:
        holder.wait(timeout=30)


# ---------------------------------------------------------------------------
# functional classes (W1-W4)
# ---------------------------------------------------------------------------

def check_w1(rep: Report, tmp: Path, env: dict) -> None:
    print("W1 writer active => reader refuses", flush=True)
    state = Path(env[ENV_STATE])
    stub = tmp / "qemu-system-dadao"
    marker = tmp / "stub-ran"
    _stub_binary(stub, marker)
    bootrom = tmp / "bootrom.bin"
    bootrom.write_bytes(b"\x00\x01")

    def entry(*extra: str) -> subprocess.CompletedProcess:
        # `.S` 批量入口（YAML 代表集入口 `run_qemu_smoke.py` 已退役）。
        # 只跑 1 个载体（3 个故障镜像）⇒ stub qemu 下秒级。
        return _run([sys.executable, "tdd/ee-tiny/run_inst_tiny.py",
                     "--qemu", str(stub), "--bootrom", str(bootrom),
                     "--platforms", "qemu", "--vectors", "tdd/inst/00-isa-design",
                     "--id", "undi_reserved",
                     "--work-dir", str(tmp / "asm"),
                     "--log-dir", str(tmp / "asm-log")] + list(extra), env)

    # injection: a live writer for qemu => the real entry must refuse, and must
    # not have started a single binary.
    holder = _spawn_writer(env, "llvm", 6.0)
    try:
        marker.unlink(missing_ok=True)
        p = entry()
        refused = (p.returncode == 75 and "REFUSED" in p.stderr
                   and not marker.exists())
        rep.check("W1a real-entry-refused", refused,
                  f"rc={p.returncode} (want 75), "
                  f"refuse-msg={'REFUSED' in p.stderr}, "
                  f"binary-executed={marker.exists()}")

        marker.unlink(missing_ok=True)
        p2 = entry("--allow-concurrent")
        overrides = state / "overrides.log"
        allowed = (p2.returncode != 75 and "REFUSED" not in p2.stderr
                   and marker.exists() and overrides.is_file()
                   and "run_inst_tiny.py" in overrides.read_text())
        rep.check("W1b allow-concurrent-passes-and-logs", allowed,
                  f"rc={p2.returncode} (want != 75), "
                  f"binary-executed={marker.exists()}, "
                  f"override-logged={overrides.is_file()}")
    finally:
        holder.wait(timeout=30)

    # restore: no writer => the entry is not refused any more.
    marker.unlink(missing_ok=True)
    p3 = entry()
    rep.check("W1c green-after-writer-gone",
              p3.returncode != 75 and "REFUSED" not in p3.stderr and marker.exists(),
              f"rc={p3.returncode} (!= 75), binary-executed={marker.exists()}")


def check_w2(rep: Report, tmp: Path, env: dict) -> None:
    print("W2 binary replaced mid-batch => FAIL", flush=True)
    fake = tmp / "gem5.opt"
    fake.write_bytes(b"v1")
    green = _run([sys.executable, "sdd/flow/writer_guard.py", "read-run",
                  "--binary", str(fake), "--", sys.executable, "-c",
                  "print('batch-ran')"], env)
    rep.check("W2a control-unchanged-is-green",
              green.returncode == 0 and "batch-ran" in green.stdout,
              f"rc={green.returncode}, ran={'batch-ran' in green.stdout}")
    red = _run([sys.executable, "sdd/flow/writer_guard.py", "read-run",
                "--binary", str(fake), "--", sys.executable, "-c",
                "open(%r,'wb').write(b'v2')" % str(fake)], env)
    rep.check("W2b replaced-mid-run-fails",
              red.returncode == 1 and "二进制在跑批期间被替换" in red.stderr,
              f"rc={red.returncode} (want 1), "
              f"fail-msg={'二进制在跑批期间被替换' in red.stderr}")
    removed = _run([sys.executable, "sdd/flow/writer_guard.py", "read-run",
                    "--binary", str(tmp / "never-existed"), "--",
                    sys.executable, "-c", "print('ok')"], env)
    rep.check("W2c missing-binary-at-both-ends-is-green", removed.returncode == 0,
              f"rc={removed.returncode}")


def check_w3(rep: Report, tmp: Path, env: dict) -> None:
    print("W3 stale records are detected, ignored and cleaned", flush=True)
    state = Path(env[ENV_STATE])
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    expires = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600))
    stale = {"schema": "dadao-writer/1", "component": "gem5", "target": "crashed",
             "pid": dead.pid, "pid_start": 1, "host": os.uname().nodename,
             "started": now, "duration": 3600, "expires": expires,
             "git_head": "deadbeef", "cwd": str(tmp), "cmd": []}
    (state / "gem5.json").write_text(json.dumps(stale))
    reused = dict(stale, component="qemu", target="pid-reused", pid=os.getpid(),
                  pid_start=1)
    (state / "qemu.json").write_text(json.dumps(reused))

    p = _run([sys.executable, "sdd/flow/writer_guard.py", "status"], env)
    detected = (p.stdout.count("stale") >= 2)
    rep.check("W3a stale-detected", detected,
              f"rc={p.returncode}, stale-lines={p.stdout.count('stale')}")
    # a stale record must never block a reader
    q = _run([sys.executable, "sdd/flow/writer_guard.py", "check",
              "--component", "gem5", "--component", "qemu"], env)
    rep.check("W3b stale-does-not-block-readers", q.returncode == 0,
              f"rc={q.returncode} (want 0)")
    # a garbled record has no component: it must fail closed for every reader
    (state / "llvm.json").write_text("{garbled")
    g = _run([sys.executable, "sdd/flow/writer_guard.py", "check",
              "--component", "llvm"], env)
    rep.check("W3c garbled-record-fails-closed", g.returncode == 75,
              f"rc={g.returncode} (want 75)")
    c1 = _run([sys.executable, "sdd/flow/writer_guard.py", "clean"], env)
    c2 = _run([sys.executable, "sdd/flow/writer_guard.py", "clean"], env)
    rep.check("W3d clean-removes-then-idempotent",
              "removed 3 record" in c1.stdout and "removed 0 record" in c2.stdout,
              f"first={c1.stdout.strip()!r}, second={c2.stdout.strip()!r}")
    g2 = _run([sys.executable, "sdd/flow/writer_guard.py", "check",
               "--component", "llvm"], env)
    rep.check("W3e green-after-clean", g2.returncode == 0,
              f"rc={g2.returncode} (want 0)")

    # a stale record is also purged by the next writer start
    (state / "gem5.json").write_text(json.dumps(stale))
    r = _run([sys.executable, "sdd/flow/writer_guard.py", "run",
              "--component", "gem5", "--target", "next", "--",
              sys.executable, "-c", "pass"], env)
    rep.check("W3f next-writer-purges-stale",
              r.returncode == 0 and "cleaned 1 stale" in r.stderr
              and not (state / "gem5.json").exists(),
              f"rc={r.returncode}, purged={'cleaned 1 stale' in r.stderr}")


def check_w5(rep: Report, tmp: Path, env: dict) -> None:
    """W5: overriding the registry path must never be silent (main ruling ⑤)."""
    print("W5 state-dir override is never silent", flush=True)
    state = Path(env[ENV_STATE])
    over = state / "state-dir-override.log"
    over.unlink(missing_ok=True)
    p = _run([sys.executable, "sdd/flow/writer_guard.py", "status"], env)
    rep.check("W5a override-warning-on-stderr-and-log",
              p.returncode == 0
              and "WARNING: writer-state-dir overridden" in p.stderr
              and over.is_file()
              and "env DADAO_WRITER_STATE_DIR" in over.read_text(),
              f"rc={p.returncode}, "
              f"stderr-warning={'WARNING: writer-state-dir overridden' in p.stderr}, "
              f"logged={over.is_file()}")
    # a real batch entry warns too (it uses the same resolver)
    entry_env = dict(env)
    entry_env["DADAO_WRITER_STATE_DIR"] = str(state)
    stub = tmp / "qemu-sdd"
    _stub_binary(stub, tmp / "sdd-marker")
    bootrom = tmp / "bootrom2.bin"
    bootrom.write_bytes(b"\x00")
    q = _run([sys.executable, "tdd/ee-tiny/run_inst_tiny.py",
              "--qemu", str(stub), "--bootrom", str(bootrom),
              "--platforms", "qemu", "--vectors", "tdd/inst/00-isa-design",
              "--id", "undi_reserved",
              "--work-dir", str(tmp / "asm2"),
              "--log-dir", str(tmp / "asm2-log")], entry_env)
    rep.check("W5b real-entry-warns",
              "WARNING: writer-state-dir overridden" in q.stderr,
              f"rc={q.returncode}, "
              f"warning={'WARNING: writer-state-dir overridden' in q.stderr}")
    # control: the default registry path must not emit the warning
    plain_env = {k: v for k, v in os.environ.items() if k != ENV_STATE}
    r = _run([sys.executable, "sdd/flow/writer_guard.py", "status"], plain_env)
    rep.check("W5c default-path-no-warning",
              r.returncode == 0
              and "writer-state-dir overridden" not in r.stderr,
              f"rc={r.returncode}, "
              f"warning={'writer-state-dir overridden' in r.stderr}")

    # explicit default path (via either hook) is not an override: keep quiet
    probe = _run([sys.executable, "-c",
                  "import sys; sys.path.insert(0, 'sdd/flow'); import writer_guard; "
                  "print(writer_guard.state_dir_source()[0])"], plain_env)
    default_dir = probe.stdout.strip()
    d1 = _run([sys.executable, "sdd/flow/writer_guard.py", "status",
               "--state-dir", default_dir], plain_env)
    d2 = _run([sys.executable, "sdd/flow/writer_guard.py", "status"],
              dict(plain_env, **{ENV_STATE: default_dir}))
    quiet = (probe.returncode == 0 and bool(default_dir)
             and d1.returncode == 0 and d2.returncode == 0
             and "writer-state-dir overridden" not in d1.stderr
             and "writer-state-dir overridden" not in d2.stderr)
    rep.check("W5d explicit-default-state-dir-is-not-override", quiet,
              f"probe-rc={probe.returncode}, "
              f"arg-warning={'writer-state-dir overridden' in d1.stderr}, "
              f"env-warning={'writer-state-dir overridden' in d2.stderr}")


def check_w4(rep: Report, tmp: Path, env: dict) -> None:
    print("W4 normal path is not disturbed", flush=True)
    state = Path(env[ENV_STATE])
    fake = tmp / "gem5.opt"
    fake.write_bytes(b"v9")
    during = _run([sys.executable, "sdd/flow/writer_guard.py", "run",
                   "--component", "gem5", "--target", "lifecycle", "--",
                   sys.executable, "-c",
                   "import os,sys; sys.exit(0 if os.path.isfile(%r) else 3)"
                   % str(state / "gem5.json")], env)
    rep.check("W4a record-present-while-writer-runs", during.returncode == 0,
              f"rc={during.returncode} (want 0)")
    rep.check("W4b record-cleared-after-writer", not (state / "gem5.json").exists(),
              f"leftover={(state / 'gem5.json').exists()}")

    # a reader nested inside its own writer (same make tree) is not refused:
    # install-host writes the install root and then checks it in the same run.
    nested_code = (
        "import sys; sys.path.insert(0, %r); import writer_guard\n"
        "g = writer_guard.ReadGuard([%r])\n"
        "g.start()\n"
        "print('GUARD-OK')\n"
        "sys.exit(0 if g.finish() else 1)\n"
    ) % (str(REPO / "sdd" / "flow"), str(fake))
    nested = _run([sys.executable, "sdd/flow/writer_guard.py", "run",
                   "--component", "gem5", "--target", "outer", "--",
                   sys.executable, "-c", nested_code], env)
    rep.check("W4c nested-reader-not-refused",
              nested.returncode == 0 and "GUARD-OK" in nested.stdout,
              f"rc={nested.returncode}, guard-ok={'GUARD-OK' in nested.stdout}")

    # and a plain batch with no writer at all stays green
    plain = _run([sys.executable, "sdd/flow/writer_guard.py", "read-run",
                  "--binary", str(fake), "--", sys.executable, "-c",
                  "print('plain-ok')"], env)
    rep.check("W4d plain-batch-green",
              plain.returncode == 0 and "plain-ok" in plain.stdout,
              f"rc={plain.returncode}")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep", action="store_true", help="keep the temp tree")
    ap.add_argument("--verbose", "-v", action="store_true")
    args = ap.parse_args(argv)

    rep = Report(verbose=args.verbose)
    tmp = Path(tempfile.mkdtemp(prefix="writer-guard-gate-"))
    env = dict(os.environ)
    env[ENV_STATE] = str(tmp / "writers")
    Path(env[ENV_STATE]).mkdir(parents=True, exist_ok=True)
    try:
        static_checks(rep)
        check_w1(rep, tmp, env)
        check_w2(rep, tmp, env)
        check_w3(rep, tmp, env)
        check_w4(rep, tmp, env)
        check_w5(rep, tmp, env)
        check_s6(rep, tmp, env)
    finally:
        if args.keep:
            print(f"temp tree kept: {tmp}", flush=True)
        else:
            shutil.rmtree(tmp, ignore_errors=True)

    print(f"check-writer-guards: {rep.checks - rep.failures}/{rep.checks} PASS",
          flush=True)
    return 0 if rep.failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
