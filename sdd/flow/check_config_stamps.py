#!/usr/bin/env python3
"""check-config-stamps: LLVM/QEMU configure stamps must identify the real tree.

A task worktree links ``.work`` to the main tree, so the same build tree can
be reached through several path spellings (symlinked worktree vs real path).
``abspath`` keeps the spelling; the stamp then differs across spellings and
the shared build tree reconfigures on every switch.  ``realpath -m`` resolves
symlinks and tolerates a build/source leaf that does not exist yet.

Checks (each printed with expected/actual, isolated temp tree, no real build):
  1. QEMU: first configure writes the stamp; the same build + source reached
     through a symlink does not reconfigure; changing a configure argument
     reconfigures; a not-yet-created build directory still yields a canonical
     stamp path.
  2. LLVM: same three assertions via a stub ``cmake`` (records the ``-S``
     source argument and creates ``-B``).
  3. Static: the stamp definitions do not splice ``$(abspath $(<SRC>))`` into
     the config and the stamp path goes through ``canonical_path``.

``--self-test`` runs the same checks against a temp copy of the Makefile with
``canonical_path`` replaced by ``$(abspath $(1))`` and requires FAIL.

Usage:  python3 sdd/flow/check_config_stamps.py [--self-test]
Exit:   0 = PASS, 1 = FAIL, 2 = input error.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAKEFILE = REPO / "Makefile"


def _make(probe: Path, target: str, overrides: list[str], extra_env: dict | None = None):
    env = dict(os.environ)
    env.pop("MAKEFLAGS", None)
    env.pop("MFLAGS", None)
    if extra_env:
        env.update(extra_env)
    cmd = ["make", "-f", str(probe), "--no-print-directory", target, *overrides]
    return subprocess.run(cmd, cwd=str(REPO), env=env, capture_output=True,
                          text=True, timeout=120)


def _write_probe(path: Path, makefile: Path) -> Path:
    path.write_text(
        f"include {makefile}\n"
        "probe-qemu-configure:\n"
        "\t@$(QEMU_CONFIGURE)\n"
        "probe-llvm-configure:\n"
        "\t@$(LLVM_CONFIGURE)\n"
        "probe-print:\n"
        "\t@printf 'QEMU_CONFIG=%s\\nQEMU_STAMP=%s\\nLLVM_CONFIG=%s\\n"
        "LLVM_STAMP=%s\\n' '$(QEMU_BUILD_CONFIG)' '$(QEMU_STAMP)' "
        "'$(LLVM_BUILD_CONFIG)' '$(LLVM_STAMP)'\n",
        encoding="utf-8",
    )
    return path


def _static_problems(makefile: Path) -> list[str]:
    text = makefile.read_text(encoding="utf-8")
    problems: list[str] = []
    for needle in ("source=$(abspath $(LLVM_SRC))", "source=$(abspath $(QEMU_SRC))"):
        if needle in text:
            problems.append(f"static: stamp still uses {needle}")
    for var in ("LLVM_BUILD_CONFIG", "QEMU_BUILD_CONFIG", "LLVM_STAMP", "QEMU_STAMP"):
        line = next((l for l in text.splitlines()
                     if l.startswith(f"{var} ") or l.startswith(f"{var}=")),
                    "")
        if "canonical_path" not in line:
            problems.append(f"static: {var} does not use canonical_path")
    return problems


def check_makefile(makefile: Path) -> list[str]:
    problems: list[str] = _static_problems(makefile)
    tmp = Path(tempfile.mkdtemp(prefix="check-config-stamps-"))
    try:
        real = tmp / "real"
        (real / "src").mkdir(parents=True)
        (real / "lsrc").mkdir(parents=True)
        (tmp / "bin").mkdir()
        link = tmp / "link"
        os.symlink(real, link)

        configure = real / "src" / "configure"
        configure.write_text(
            "#!/bin/sh\necho \"configure $*\" >> \"${PROBE_MARKER:?}\"\nexit 0\n",
            encoding="utf-8",
        )
        configure.chmod(0o755)
        cmake = tmp / "bin" / "cmake"
        cmake.write_text(
            "#!/bin/sh\n"
            "echo \"$*\" >> \"${PROBE_CMAKE_LOG:?}\"\n"
            "prev=\"\"\n"
            "for a in \"$@\"; do\n"
            "  if [ \"$prev\" = \"-B\" ]; then mkdir -p \"$a\"; fi\n"
            "  prev=\"$a\"\n"
            "done\n"
            "exit 0\n",
            encoding="utf-8",
        )
        cmake.chmod(0o755)

        probe = _write_probe(tmp / "probe.mk", makefile)
        real_src = str((real / "src").resolve())
        real_lsrc = str((real / "lsrc").resolve())
        qbuild = real / "qbuild"
        qstamp = qbuild / ".dadao-qemu-config"
        lbuild = real / "lbuild"
        lstamp = lbuild / ".dadao-llvm-config"
        marker = tmp / "qemu.marker"

        # --- QEMU: real path then symlink spelling, same build tree ---
        r = _make(probe, "probe-qemu-configure",
                  [f"QEMU_SRC={real / 'src'}", f"QEMU_BUILD={qbuild}", "CCACHE="],
                  {"PROBE_MARKER": str(marker)})
        if r.returncode != 0 or not qstamp.is_file():
            problems.append(f"qemu: first configure rc={r.returncode} "
                            f"stamp={qstamp.is_file()} err={r.stderr.strip()[:120]}")
        else:
            stamp1 = qstamp.read_text(encoding="utf-8")
            if f"source={real_src} " not in stamp1:
                problems.append(f"qemu: stamp source is not canonical: {stamp1!r}")
            calls1 = marker.read_text(encoding="utf-8").count("configure ")
            r = _make(probe, "probe-qemu-configure",
                      [f"QEMU_SRC={link / 'src'}", f"QEMU_BUILD={link / 'qbuild'}",
                       "CCACHE="],
                      {"PROBE_MARKER": str(marker)})
            calls2 = marker.read_text(encoding="utf-8").count("configure ")
            if r.returncode != 0 or calls2 != calls1:
                problems.append(f"qemu: symlink spelling reconfigured "
                                f"(calls {calls1}->{calls2}, rc={r.returncode})")
            r = _make(probe, "probe-qemu-configure",
                      [f"QEMU_SRC={link / 'src'}", f"QEMU_BUILD={link / 'qbuild'}",
                       "QEMU_CONFIGURE_ARGS=--changed", "CCACHE="],
                      {"PROBE_MARKER": str(marker)})
            calls3 = marker.read_text(encoding="utf-8").count("configure ")
            stamp3 = qstamp.read_text(encoding="utf-8")
            if r.returncode != 0 or calls3 != calls2 + 1 or "args=--changed " not in stamp3:
                problems.append(f"qemu: config change did not reconfigure "
                                f"(calls {calls2}->{calls3}, rc={r.returncode})")

            # Not-yet-created build directory: stamp path stays a canonical value.
            newbuild = link / "notyet" / "deep" / "qbuild"
            expect_prefix = str((real / "notyet" / "deep" / "qbuild").resolve())
            r = _make(probe, "probe-print",
                      [f"QEMU_SRC={link / 'src'}", f"QEMU_BUILD={newbuild}",
                       f"LLVM_SRC={link / 'lsrc'}", f"LLVM_BUILD={link / 'notyet' / 'lbuild'}",
                       "CCACHE="])
            q_line = next((l for l in r.stdout.splitlines()
                           if l.startswith("QEMU_STAMP=")), "")
            l_line = next((l for l in r.stdout.splitlines()
                           if l.startswith("LLVM_STAMP=")), "")
            want_q = f"QEMU_STAMP={expect_prefix}/.dadao-qemu-config"
            want_l = (f"LLVM_STAMP={str((real / 'notyet' / 'lbuild').resolve())}"
                      "/.dadao-llvm-config")
            if r.returncode != 0 or q_line != want_q or l_line != want_l:
                problems.append(f"stamp path not canonical for missing dirs: "
                                f"qemu={q_line!r} want={want_q!r}; "
                                f"llvm={l_line!r} want={want_l!r}")
            r = _make(probe, "probe-qemu-configure",
                      [f"QEMU_SRC={link / 'src'}", f"QEMU_BUILD={newbuild}", "CCACHE="],
                      {"PROBE_MARKER": str(marker)})
            newstamp = Path(expect_prefix) / ".dadao-qemu-config"
            if r.returncode != 0 or not newstamp.is_file():
                problems.append(f"qemu: missing build dir configure failed "
                                f"rc={r.returncode} stamp={newstamp.is_file()}")

        # --- LLVM: real path then symlink spelling, same build tree ---
        c1 = tmp / "cmake1.log"
        env = {"PATH": f"{tmp / 'bin'}:{os.environ.get('PATH', '')}"}
        r = _make(probe, "probe-llvm-configure",
                  [f"LLVM_SRC={real / 'lsrc'}", f"LLVM_BUILD={lbuild}", "CCACHE="],
                  {**env, "PROBE_CMAKE_LOG": str(c1)})
        if r.returncode != 0 or not lstamp.is_file():
            problems.append(f"llvm: first configure rc={r.returncode} "
                            f"stamp={lstamp.is_file()} err={r.stderr.strip()[:120]}")
        else:
            stamp1 = lstamp.read_text(encoding="utf-8")
            args1 = c1.read_text(encoding="utf-8") if c1.is_file() else ""
            if f"source={real_lsrc} " not in stamp1:
                problems.append(f"llvm: stamp source is not canonical: {stamp1!r}")
            if f"-S {real_lsrc} " not in args1:
                problems.append(f"llvm: cmake -S is not canonical: {args1!r}")
            c2 = tmp / "cmake2.log"
            r = _make(probe, "probe-llvm-configure",
                      [f"LLVM_SRC={link / 'lsrc'}", f"LLVM_BUILD={link / 'lbuild'}",
                       "CCACHE="],
                      {**env, "PROBE_CMAKE_LOG": str(c2)})
            if r.returncode != 0 or c2.exists():
                problems.append(f"llvm: symlink spelling reconfigured "
                                f"(rc={r.returncode}, cmake_called={c2.exists()})")
            c3 = tmp / "cmake3.log"
            r = _make(probe, "probe-llvm-configure",
                      [f"LLVM_SRC={link / 'lsrc'}", f"LLVM_BUILD={link / 'lbuild'}",
                       "LLVM_TARGETS=DADAO", "CCACHE="],
                      {**env, "PROBE_CMAKE_LOG": str(c3)})
            stamp3 = lstamp.read_text(encoding="utf-8")
            if r.returncode != 0 or not c3.exists() or "targets=DADAO " not in stamp3:
                problems.append(f"llvm: config change did not reconfigure "
                                f"(rc={r.returncode}, cmake_called={c3.exists()})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return problems


def self_test() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="check-config-stamps-selftest-"))
    try:
        good = tmp / "Makefile.good"
        shutil.copyfile(MAKEFILE, good)
        bad = tmp / "Makefile.bad"
        src = MAKEFILE.read_text(encoding="utf-8")
        lines = src.splitlines(keepends=True)
        replaced = False
        for i, line in enumerate(lines):
            if line.startswith("canonical_path "):
                lines[i] = "canonical_path = $(abspath $(1))\n"
                replaced = True
                break
        if not replaced:
            print("check-config-stamps: self-test FAIL: canonical_path definition not found")
            return 1
        bad.write_text("".join(lines), encoding="utf-8")
        good_problems = check_makefile(good)
        bad_problems = check_makefile(bad)
        ok_good = not good_problems
        ok_bad = bool(bad_problems) and any("reconfigured" in p for p in bad_problems)
        print(f"self-test: good control problems={len(good_problems)} "
              f"(want 0); injected abspath problems={len(bad_problems)} (want >0, "
              f"reconfigure identified)")
        for p in good_problems:
            print(f"  good: {p}")
        for p in bad_problems:
            print(f"  bad:  {p}")
        if ok_good and ok_bad:
            print("check-config-stamps --self-test: PASS")
            return 0
        print("check-config-stamps --self-test: FAIL")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    if not MAKEFILE.is_file():
        print(f"check-config-stamps: ERROR Makefile missing at {MAKEFILE}",
              file=sys.stderr)
        return 2
    problems = check_makefile(MAKEFILE)
    for p in problems:
        print(f"[FAIL] {p}")
    if problems:
        print(f"check-config-stamps: FAIL ({len(problems)} problem(s))")
        return 1
    print("check-config-stamps: PASS (LLVM/QEMU stamps canonical across path spellings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
