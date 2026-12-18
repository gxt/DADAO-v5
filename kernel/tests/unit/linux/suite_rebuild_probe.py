#!/usr/bin/env python3
"""suite_rebuild_probe.py — run_suite kernel-rebuild skip decision probe.

``run_suite.build_kernel()`` may skip ``make_vmlinux`` when its record matches.
The record must also cover the kernel build inputs (source tree, ``.config``
and build driver/toolchain state): changing any input has to force a rebuild,
never reuse the stale ``vmlinux``.

The probe drives the real ``build_kernel()`` with an isolated fake source git
worktree, build directory and suite root (environment overrides), and replaces
only the ``make_vmlinux.py`` subprocess with a recorder that writes a new
``vmlinux``.  It then verifies:

  * the first call builds and records the input fingerprint;
  * an unchanged second call skips;
  * a ``.config`` change rebuilds;
  * a tracked source change (worktree edit and a new commit) rebuilds;
  * an untracked source change rebuilds;
  * a build-input change (toolchain file state, source or build path)
    rebuilds;
  * changing the archive/initrd mode, the vmlinux bytes or removing the
    vmlinux still rebuilds;
  * a legacy record without an input fingerprint rebuilds.

Exit status: 0 = every check passed; 1 = a check failed; 2 = setup error.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


class SetupError(RuntimeError):
    """Missing prerequisite (exit 2)."""


class Report:
    def __init__(self) -> None:
        self.total = 0
        self.failed: list[str] = []

    def check(self, name: str, expected, actual) -> None:
        self.total += 1
        ok = expected == actual
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} | "
              f"expected={expected!r} actual={actual!r}", flush=True)
        if not ok:
            self.failed.append(name)


def probe_root() -> Path:
    override = os.environ.get("SUITERB_TMP")
    if override:
        base = Path(override)
    elif os.environ.get("DADAO_LINUX_BUILD"):
        base = Path(os.environ["DADAO_LINUX_BUILD"]).resolve().parent / \
            "suite-rebuild-probe"
    else:
        base = Path(tempfile.gettempdir()) / "opencode" / \
            "suite-rebuild-probe"
    base.mkdir(parents=True, exist_ok=True)
    return base


def init_fake_source(source: Path) -> None:
    (source / "kernel").mkdir(parents=True, exist_ok=True)
    (source / "kernel" / "probe.c").write_text(
        "int probe_source(void) { return 1; }\n", encoding="utf-8")
    env = {
        "GIT_AUTHOR_NAME": "probe",
        "GIT_AUTHOR_EMAIL": "probe@example.invalid",
        "GIT_COMMITTER_NAME": "probe",
        "GIT_COMMITTER_EMAIL": "probe@example.invalid",
    }
    for args in (["init", "-q"],
                 ["add", "kernel/probe.c"],
                 ["commit", "-q", "-m", "base"]):
        proc = subprocess.run(["git", "-C", str(source), *args], env=env,
                              capture_output=True, text=True)
        if proc.returncode != 0:
            raise SetupError(f"git {' '.join(args)} failed: {proc.stderr}")


def init_fake_toolchain(bin_dir: Path) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name in ("clang", "ld.lld", "llvm-ar", "llvm-nm",
                 "llvm-objcopy", "llvm-readelf", "llvm-objdump"):
        path = bin_dir / name
        path.write_text(f"#!/bin/sh\n# fake {name}\nexit 1\n",
                        encoding="utf-8")
        path.chmod(0o755)


def _git(source: Path, *args: str) -> None:
    env = {
        "GIT_AUTHOR_NAME": "probe",
        "GIT_AUTHOR_EMAIL": "probe@example.invalid",
        "GIT_COMMITTER_NAME": "probe",
        "GIT_COMMITTER_EMAIL": "probe@example.invalid",
    }
    proc = subprocess.run(["git", "-C", str(source), *args], env=env,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise SetupError(f"git {' '.join(args)} failed: {proc.stderr}")


def run() -> int:
    rep = Report()
    root = probe_root()
    with tempfile.TemporaryDirectory(prefix="run-", dir=str(root)) as tmp:
        base = Path(tmp)
        source = base / "source" / "linux"
        build_dir = base / "build" / "linux"
        suite = base / "suite"
        toolbin = base / "toolchain" / "bin"
        source.mkdir(parents=True)
        build_dir.mkdir(parents=True)
        suite.mkdir(parents=True)
        init_fake_source(source)
        init_fake_toolchain(toolbin)
        config = build_dir / ".config"
        config.write_text("CONFIG_PROBE=y\n", encoding="utf-8")

        os.environ["DADAO_LINUX_SOURCE"] = str(source)
        os.environ["DADAO_LINUX_BUILD"] = str(build_dir)
        os.environ["DADAO_SUITE_ROOT"] = str(suite)

        from kernel.tools.linux import paths as linux_paths
        from kernel.tools.linux.suite import run_suite

        linux_paths.toolchain_bin = lambda: toolbin
        calls: list[list[str]] = []
        orig_call = subprocess.call

        def fake_call(cmd, *args, **kwargs):
            if not any(str(c).endswith("make_vmlinux.py") for c in cmd):
                return orig_call(cmd, *args, **kwargs)
            calls.append([str(c) for c in cmd])
            run_suite.VMLINUX.write_bytes(
                f"vmlinux-build-{len(calls)}\n".encode())
            return 0

        run_suite.subprocess.call = fake_call

        def build(cpio: str = "a" * 64, mode: str = "embedded"):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = run_suite.build_kernel(cpio, mode)
            return rc, out.getvalue()

        def step(name: str, expect_build: bool,
                 cpio: str = "a" * 64, mode: str = "embedded") -> None:
            before = len(calls)
            rc, out = build(cpio, mode)
            delta = len(calls) - before
            rep.check(f"{name} rc", 0, rc)
            rep.check(f"{name} {'rebuilds' if expect_build else 'skips'}",
                      1 if expect_build else 0, delta)
            if not expect_build:
                rep.check(f"{name} reports skip", True,
                          "skipped rebuild" in out)

        step("first call", True)
        record = suite / run_suite.KERNEL_RECORD
        saved = json.loads(record.read_text(encoding="utf-8"))
        fp = saved.get("input_fingerprint")
        rep.check("record has input_fingerprint", True, isinstance(fp, dict))
        rep.check("fingerprint has source/config/build keys", True,
                  isinstance(fp, dict) and
                  {"source_tree", "config_sha256", "build_inputs"} <= set(fp))
        step("unchanged call", False)

        config.write_text("CONFIG_PROBE=y\n# config changed\n",
                          encoding="utf-8")
        step("config change", True)
        step("config change then unchanged", False)

        src_file = source / "kernel" / "probe.c"
        src_file.write_text(
            "int probe_source(void) { return 2; }\n", encoding="utf-8")
        step("tracked worktree change", True)
        step("tracked change then unchanged", False)

        _git(source, "add", "kernel/probe.c")
        _git(source, "commit", "-q", "-m", "change")
        step("new commit", True)
        step("commit then unchanged", False)

        untracked = source / "kernel" / "extra.c"
        untracked.write_text("int extra(void) { return 3; }\n",
                             encoding="utf-8")
        step("untracked source addition", True)
        untracked.unlink()
        step("untracked source removal", True)
        step("untracked removal then unchanged", False)

        fake_clang = toolbin / "clang"
        st = fake_clang.stat()
        os.utime(fake_clang, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
        step("toolchain input change", True)
        step("toolchain change then unchanged", False)

        step("cpio change", True, cpio="b" * 64)
        step("initrd mode change", True, cpio="b" * 64, mode="external")

        run_suite.VMLINUX.write_bytes(b"stale vmlinux\n")
        step("vmlinux byte change", True, cpio="b" * 64, mode="external")

        run_suite.VMLINUX.unlink()
        step("missing vmlinux", True, cpio="b" * 64, mode="external")

        saved = json.loads(record.read_text(encoding="utf-8"))
        saved.pop("input_fingerprint", None)
        record.write_text(
            json.dumps(saved, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
        step("legacy record", True, cpio="b" * 64, mode="external")

        saved = json.loads(record.read_text(encoding="utf-8"))
        saved_fp = saved.get("input_fingerprint")
        build_inputs = saved_fp.get("build_inputs") \
            if isinstance(saved_fp, dict) else None
        rep.check("fingerprint build_inputs has path fields", True,
                  isinstance(build_inputs, dict) and
                  {"source_dir", "build_dir"} <= set(build_inputs))
        rep.check("fingerprint source_dir value", str(source.resolve()),
                  build_inputs.get("source_dir")
                  if isinstance(build_inputs, dict) else None)
        rep.check("fingerprint build_dir value", str(build_dir.resolve()),
                  build_inputs.get("build_dir")
                  if isinstance(build_inputs, dict) else None)

        moved_source = base / "source" / "linux-moved"
        source.rename(moved_source)
        os.environ["DADAO_LINUX_SOURCE"] = str(moved_source)
        step("source path change", True, cpio="b" * 64, mode="external")
        step("source path unchanged", False, cpio="b" * 64, mode="external")

        moved_build = base / "build" / "linux-moved"
        build_dir.rename(moved_build)
        os.environ["DADAO_LINUX_BUILD"] = str(moved_build)
        run_suite.VMLINUX = moved_build / "vmlinux"
        step("build path change", True, cpio="b" * 64, mode="external")
        step("build path unchanged", False, cpio="b" * 64, mode="external")

        run_suite.subprocess.call = orig_call

    if rep.failed:
        print(f"suite_rebuild_probe: FAIL "
              f"({rep.total - len(rep.failed)}/{rep.total})")
        for name in rep.failed:
            print(f"  - {name}")
        return 1
    print(f"suite_rebuild_probe: PASS ({rep.total}/{rep.total})")
    return 0


def main() -> int:
    try:
        return run()
    except SetupError as exc:
        print(f"suite_rebuild_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
