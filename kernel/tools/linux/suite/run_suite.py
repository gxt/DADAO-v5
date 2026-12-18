#!/usr/bin/env python3
"""run_suite.py — one command: build → image → boot → collect → ledger.

What it does, in order:

1. ``build_suite.build_all()``  — cross-build every case in ``suite.yaml``
   (static musl, suite copy, adaptation patches applied to the copy);
2. ``make_image.build_image()`` — the suite initramfs (``/init`` supervisor,
   ``/cases``, test binaries, ``/dev`` entries, 1777 ``/tmp``);
3. kernel: pin every ``CONFIG_DADAO_*`` probe off, point
   ``CONFIG_INITRAMFS_SOURCE`` at the suite archive, ``make vmlinux`` through
   ``kernel/tools/linux/make_vmlinux.py`` (skipped when the archive and the built
   ``vmlinux`` are unchanged — the hash is the record);
4. boot the guest (``--platform qemu``: QEMU ``-M kaiwu-vast``;
   ``--platform gem5``: the gem5 FS atomic model, ``$SUITE_GEM5`` /
   ``$SUITE_GEM5_CONFIG``) and read the console until the guest prints
   ``SUITE DONE`` (the host kill is only liveness; a case that overruns is
   killed *in the guest* by ``suite_init``'s kernel-tick alarm).  A qemu whose
   ``VmRSS`` exceeds ``DADAO_QEMU_RSS_LIMIT_MB`` (default 16384 MiB) is killed
   with its ``smaps_rollup``/``status`` kept in the run dir and the cases
   labelled ``RSS_LIMIT``;
5. attribute every case by its ``SUITE CASE BEGIN/END`` markers, write
   ``results.json`` + ``summary.txt``, then run the suite checks
   (``suite_checks.py``): baseline verdicts, triage ledger, patch manifest,
   image manifest.

Exit status: 0 = the skeleton ran and every check passed; 1 = a check failed
(a case's verdict deviating from its recorded baseline is a check failure — the
*case* failing does not by itself decide the exit status); 2 = setup error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time as _time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from sdd.flow import heartbeat                    # noqa: E402
from sdd.flow import writer_guard                 # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig  # noqa: E402
from kernel.tools.linux import paths as linux_paths         # noqa: E402
from kernel.tools.linux.suite import build_ltp               # noqa: E402
from kernel.tools.linux.suite import build_suite             # noqa: E402
from kernel.tools.linux.suite import make_image              # noqa: E402
from kernel.tools.linux.suite import suite_cases             # noqa: E402
from kernel.tools.linux.suite import suite_checks            # noqa: E402
from kernel.tools.linux.suite import suite_config            # noqa: E402
from kernel.tools.linux.suite import suite_paths             # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0           # noqa: E402
from tdd.tools import rss_guard                # noqa: E402

JOBS = os.environ.get("JOBS", "32")
HOST_TIMEOUT_BASE = int(os.environ.get("SUITE_HOST_TIMEOUT", "600"))
#: No-progress net: a guest that prints nothing for this long is treated as
#: stalled (a case stuck in an uninterruptible syscall cannot honour its own
#: alarm, and the remaining cases are then reported missing).
IDLE_TIMEOUT = int(os.environ.get("SUITE_IDLE_TIMEOUT", "120"))

#: Set by ``_run_boots`` around one boot: the heartbeat writer, the case id
#: currently printed by the guest, and the live console file (whose mtime is
#: the suite's "semi.out mtime").  ``boot()`` owns the polling loop, so it
#: reads these instead of taking new parameters.
_ACTIVE = {"hb": None, "case": "-", "semiout": None, "semiout_stream": None}

BUILD = linux_paths.linux_build_dir()
VMLINUX = BUILD / "vmlinux"
KERNEL_RECORD = "kernel-image.json"

AUTO_MARKER = "SUITE START"
DONE_MARKER = "SUITE DONE"
BEGIN_RE = re.compile(r"^SUITE CASE BEGIN (\S+)\s*$")
END_RE = re.compile(r"^SUITE CASE END (\S+) rc=(-?\d+) status=(\w+)\s*$")


class SetupError(RuntimeError):
    """Missing prerequisite (exit 2)."""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


#: Build-driver files whose content defines the kernel build inputs.
_BUILD_INPUT_SCRIPTS = (
    "kernel/tools/linux/make_vmlinux.py",
    "kernel/tools/linux/make_defconfig.py",
    "kernel/tools/linux/paths.py",
    "kernel/tools/linux/config_pins.py",
    "kernel/tools/linux/suite/suite_config.py",
)

#: Installed toolchain tools whose state is a kernel build input.
_BUILD_INPUT_TOOLS = (
    "clang", "ld.lld", "llvm-ar", "llvm-nm", "llvm-objcopy",
    "llvm-readelf", "llvm-objdump",
)


def _git_capture(source: Path, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(source), "-c", "core.quotepath=false", *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise SetupError(
            f"git {' '.join(args)} failed in {source}: "
            f"{proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout


def _source_tree_fingerprint(source: Path) -> str:
    """Hash the kernel source tree state (HEAD, tracked and untracked changes)."""
    if not (source / ".git").exists():
        raise SetupError(f"kernel source is not a git worktree: {source}")
    digest = hashlib.sha256()
    digest.update(_git_capture(source, "rev-parse", "HEAD").strip())
    digest.update(b"\0")
    digest.update(_git_capture(source, "diff", "HEAD", "--binary",
                               "--no-ext-diff"))
    digest.update(b"\0")
    for raw in sorted(_git_capture(source, "ls-files", "--others",
                                   "--exclude-standard", "-z").split(b"\0")):
        if not raw:
            continue
        rel = raw.decode("utf-8", "surrogateescape")
        path = source / rel
        if path.is_file():
            digest.update(rel.encode("utf-8", "surrogateescape"))
            digest.update(b"\0")
            digest.update(_sha256_file(path).encode())
            digest.update(b"\0")
    return digest.hexdigest()


def build_inputs_fingerprint() -> dict:
    """Hash the build driver scripts, toolchain state and build locations."""
    scripts = {}
    for rel in _BUILD_INPUT_SCRIPTS:
        path = _REPO_ROOT / rel
        scripts[rel] = _sha256_file(path) if path.is_file() else "missing"
    tool_bin = linux_paths.toolchain_bin()
    tools = {}
    for name in _BUILD_INPUT_TOOLS:
        path = tool_bin / name
        try:
            st = path.stat()
        except OSError:
            tools[name] = None
            continue
        tools[name] = {
            "resolved": str(path.resolve()),
            "size": st.st_size,
            "mtime_ns": st.st_mtime_ns,
            "ctime_ns": st.st_ctime_ns,
        }
    return {
        "source_dir": str(linux_paths.linux_source_dir()),
        "build_dir": str(linux_paths.linux_build_dir()),
        "scripts": scripts,
        "toolchain": tools,
        "ccache": defconfig.resolve_ccache(),
        "target": defconfig.TARGET,
    }


def kernel_input_fingerprint() -> dict:
    """All inputs whose change must invalidate a recorded kernel build."""
    source = linux_paths.linux_source_dir()
    if not source.is_dir():
        raise SetupError(
            f"kernel source tree missing at {source}; run `make fetch`")
    config = linux_paths.linux_build_dir() / ".config"
    if not config.is_file():
        raise SetupError(
            f"kernel .config missing at {config}; run `make linux-defconfig`")
    return {
        "source_tree": _source_tree_fingerprint(source),
        "config_sha256": _sha256_file(config),
        "build_inputs": build_inputs_fingerprint(),
    }


# ---------------------------------------------------------------------------
# kernel image
# ---------------------------------------------------------------------------

def embedded_archive(initrd_mode: str = "embedded") -> Path:
    """The archive ``CONFIG_INITRAMFS_SOURCE`` links into the kernel.

    ``embedded``: this run's own archive — the one it is about to build, so the
    ``.config`` (shipped inside the image) names the image it
    will boot.

    ``external``: the delivered 049 landing archive, so a per-run archive never
    relinks the kernel (user ruling 2026-12-04).  A controller with no landing
    archive yet embeds its own — the only rootfs it has (the K6
    delivery archive is no longer part of the suite's boot path).
    """
    if initrd_mode == "external":
        landing = suite_paths.landing_image_cpio()
        if landing.is_file():
            return landing
    return suite_paths.image_cpio()


def suite_image() -> tuple[Path, Path, str]:
    """The boot archive ``(cpio, manifest, origin)``, fail-closed when absent.

    One resolver for every mode and every caller: this run's own
    image when it exists, otherwise the 049 landing image
    (``<test-artifacts>/linux-suite/image``) the controller builds and the nodes
    sync.  The K6 delivery tree (``linux_initramfs_dir()``) is no longer
    consulted: it is a different rootfs and the nodes do not carry it.
    """
    cpio, manifest, origin = suite_paths.boot_image()
    if not cpio.is_file():
        expected = suite_paths.landing_image_cpio()
        raise SetupError(
            f"suite boot image missing: expected the 049 landing archive at "
            f"{expected} (this run's own image would be {cpio}) — build it on "
            f"the controller with 'python3 kernel/tools/linux/suite/run_suite.py "
            f"--suite <suite> --only <case>', and sync it to a node with "
            f"'sdd/flow/sync_node_artifacts.sh <nodes>'")
    return cpio, manifest, origin


def kernel_image_config(initrd_mode: str = "embedded") -> int:
    """Land the suite image's config slice in the shared build tree.

    Called **before** the image is built: the image ships the converged
    ``.config`` as ``/boot/config`` (LTP parses it with ``fopen``; its
    ``/proc/config.gz`` path needs a shell to run ``zcat``, which this image
    does not carry), so the payload must be the exact configuration the kernel
    is then built with.

    ``embedded`` (the historical mode) points ``CONFIG_INITRAMFS_SOURCE`` at the
    suite archive, so every different archive relinks vmlinux.  ``external``
    keeps the delivered archive built in as the fallback rootfs and hands the
    run's archive to the boot as ``-initrd``: one kernel, one archive at a
    time, no relink when a per-run archive changes (user ruling 2026-12-04).
    """
    if not (BUILD / ".config").is_file():
        rc = subprocess.call([sys.executable,
                              str(_REPO_ROOT / "kernel" / "tools" / "linux" / "make_defconfig.py"),
                              "--jobs", JOBS])
        if rc != 0:
            return rc
    source = embedded_archive(initrd_mode)
    print(f"[INFO] kernel built-in initramfs: {source} "
          f"(initrd-mode={initrd_mode})", flush=True)
    return defconfig.apply_config_lines(suite_config.suite_config_lines(source))


def restore_default_initramfs() -> None:
    """Point the shared build tree's ``CONFIG_INITRAMFS_SOURCE`` back at the K6 image.

    The suite kernel is built in the *shared* out-of-tree kernel build directory
    (`kernel/tools/linux/paths.py`), and its image is selected through that one config
    line.  Leaving it at the suite archive would silently make every later image
    built from this tree (e.g. ``make check-linux-k6``) embed the suite rootfs:
    the gate would then boot ``suite_init`` and report 19 false failures.  The
    suite owns that mutation, so it also reverts it — always, success or not.

    This is the shared tree's *K6 default*, not the suite's boot image: the
    suite itself no longer reads this path, so a missing K6
    archive never blocks a suite run — it only leaves the tree at the suite
    archive until the K6 image is built again.
    """
    k6_cpio = linux_paths.linux_initramfs_dir() / "initramfs.cpio"
    if not k6_cpio.is_file():
        print("[WARN] no K6 delivery initramfs to restore the shared build tree "
              f"to ({k6_cpio}); the suite itself does not use it — build one "
              "with 'make linux-initramfs' if a later K6 gate needs it",
              flush=True)
        return
    rc = defconfig.apply_config_lines([f'CONFIG_INITRAMFS_SOURCE="{k6_cpio}"'])
    print(f"[INFO] shared build tree: CONFIG_INITRAMFS_SOURCE -> K6 image (rc={rc})",
          flush=True)


def build_kernel(cpio_sha: str, initrd_mode: str = "embedded") -> int:
    """Build vmlinux when the *embedded* archive or the image itself changed.

    ``cpio_sha`` is the archive linked into the kernel.  In both modes it is the
    delivered suite archive (049 landing image), so rebuilding a
    per-run archive in external mode never relinks vmlinux.
    """
    record = suite_paths.suite_root() / KERNEL_RECORD
    fingerprint = kernel_input_fingerprint()
    if record.is_file() and VMLINUX.is_file():
        saved = json.loads(record.read_text(encoding="utf-8"))
        if saved.get("cpio_sha256") == cpio_sha and \
                saved.get("initrd_mode") == initrd_mode and \
                saved.get("vmlinux_sha256") == _sha256_file(VMLINUX):
            saved_inputs = saved.get("input_fingerprint")
            if saved_inputs == fingerprint:
                print(f"[INFO] kernel: unchanged since the last suite image "
                      f"(embedded cpio sha256={cpio_sha[:12]}, "
                      f"initrd-mode={initrd_mode}) — skipped rebuild")
                return 0
            changed = sorted(
                key for key in (set(saved_inputs) if isinstance(saved_inputs, dict)
                                else set()) | set(fingerprint)
                if (saved_inputs or {}).get(key) != fingerprint.get(key))
            print(f"[INFO] kernel: build inputs changed "
                  f"({', '.join(changed) or 'no fingerprint in record'}) — "
                  f"rebuilding")
    rc = subprocess.call([sys.executable,
                          str(_REPO_ROOT / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
                          "--jobs", JOBS, "--skip-code-range"])
    if rc != 0:
        return rc
    record.write_text(json.dumps({
        "format": 2,
        "cpio_sha256": cpio_sha,
        "initrd_mode": initrd_mode,
        "vmlinux_sha256": _sha256_file(VMLINUX),
        "input_fingerprint": fingerprint,
        "jobs": JOBS,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


# ---------------------------------------------------------------------------
# boot + collect
# ---------------------------------------------------------------------------

def firmware() -> str:
    # A node that only executes QEMU has no kernel tree / assembler contract:
    # the bootrom built on the master is synced next to the image and named
    # here.  The override is explicit, never a silent fallback.
    override = os.environ.get("SUITE_BOOTROM")
    if override:
        path = Path(override)
        if not path.is_file():
            raise SetupError(f"SUITE_BOOTROM={path} not found")
        return str(path)
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract is empty — cannot build the bootrom")
    scratch = suite_paths.suite_root() / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    return k0.build_firmware(str(scratch / "bootrom"), name="bootrom_suite.bin")


def gem5_paths() -> tuple[Path, Path]:
    """``(gem5.opt, configs/dadao/fs.py)`` of the FS platform (``SUITE_GEM5``)."""
    if os.environ.get("SUITE_GEM5"):
        gem5 = Path(os.environ["SUITE_GEM5"])
    else:
        gem5 = linux_paths.component_source_dir("gem5") / "build" / "DADAO" / "gem5.opt"
    config = Path(os.environ["SUITE_GEM5_CONFIG"]) if os.environ.get(
        "SUITE_GEM5_CONFIG") else gem5.resolve().parents[2] / "configs" / "dadao" / "fs.py"
    return gem5, config


def validate_kernel_image() -> None:
    """Fail closed unless the build tree holds the K6 suite kernel image."""
    if not VMLINUX.is_file():
        raise SetupError(
            f"{VMLINUX} missing — build the kernel (`make linux-vmlinux`) or "
            f"run a node leg with --reuse-kernel against the synced kernel "
            f"(DADAO_LINUX_BUILD points at the tree it lives in)")
    config = BUILD / ".config"
    if not config.is_file():
        raise SetupError(
            f"{config} missing — cannot verify that {VMLINUX} is the K6 suite "
            f"image; rebuild it with the linux-vmlinux prebuild")
    problems = suite_config.k6_config_problems(
        config.read_text(encoding="utf-8"))
    if problems:
        raise SetupError(
            f"the kernel in {BUILD} is not the K6 suite image:\n  "
            + "\n  ".join(problems)
            + "\n  rebuild it with the linux-vmlinux prebuild (or "
              "`make linux-defconfig` with the suite K6 slice)")


def boot(host_timeout: int,
         initrd: Path | None = None,
         smaps_out: Path | None = None,
         platform: str = "qemu",
         outdir: Path | None = None) -> tuple[int, str, list[str], str, str]:
    # ``SUITE_QEMU`` names a different qemu-system-dadao on purpose: the
    # installed binary and the kernel in the shared build tree must implement
    # the same exception-cause model.  Master currently carries an ADR-0062
    # flat-bitmap qemu while the kernel still speaks ADR-0061 R2 (the generic decoder), so every boot dies in the K1 PTW probe with
    # ``cause=unknown(0x10000000000000)`` (bit 56, ADWBFAIL).  The override lets
    # a run pin the qemu its kernel was validated with, and the binary actually
    # used is recorded in ``results.json`` (``qemu_cmd``) — never silent.
    # Default stays the install root, so the day the kernel decodes the bitmap
    # this override can be dropped without touching the suite.
    validate_kernel_image()
    if platform == "gem5":
        # gem5 FS (atomic) boots the same firmware/kernel/initrd as qemu; its
        # semihosting console defaults to stdout, so the reader below sees the
        # guest bytes on the process pipe exactly like qemu's `-chardev stdio`.
        # ``--max-insts`` is the liveness cap: hitting it is not a guest exit
        # and the DONE marker still decides (a guest that parks after SUITE
        # DONE never reaches it).  The budget is instruction-counted because
        # the atomic CPU retires one instruction per cycle at the 1 GHz clock.
        gem5, config = gem5_paths()
        if not os.access(gem5, os.X_OK):
            raise SetupError(f"{gem5} missing — build the gem5 FS binary")
        if not config.is_file():
            raise SetupError(f"{config} missing — no gem5 FS config script")
        max_insts = int(os.environ.get("SUITE_GEM5_MAX_INSTS", "2000000000"))
        cmd = [str(gem5)]
        if outdir is not None:
            cmd += ["--outdir", str(outdir)]
        cmd += [str(config), "--profile", "vast", "--kernel", str(VMLINUX),
                "--bootrom", firmware(), "--semihost", "on",
                "--max-insts", str(max_insts), "--max-ticks", str(max_insts * 1000)]
        if initrd is not None:
            cmd += ["--initrd", str(initrd)]
    else:
        qemu = Path(os.environ["SUITE_QEMU"]) if os.environ.get("SUITE_QEMU") \
            else linux_paths.toolchain_bin() / "qemu-system-dadao"
        if not os.access(qemu, os.X_OK):
            raise SetupError(f"{qemu} missing — run 'make install-host'")
        cmd = [str(qemu), "-machine", f"kaiwu-vast,bootrom-image={firmware()}",
               "-display", "none", "-serial", "none",
               "-chardev", "stdio,id=semi",
               "-semihosting-config", "enable=on,target=native,chardev=semi",
               "-kernel", str(VMLINUX)]
        if initrd is not None:
            # External initramfs mode (user ruling 2026-12-04): the suite
            # archive is a runtime `-initrd`, the kernel keeps the embedded
            # fallback.
            cmd += ["-initrd", str(initrd)]

    # RSS guard: a runaway qemu can eat host memory before the
    # wall-clock deadline; the ceiling is the shared rss_guard mechanism.
    try:
        limit_mb = rss_guard.limit_mb()
    except rss_guard.RssGuardError as exc:
        raise SetupError(str(exc)) from exc
    guard = limit_mb is not None and rss_guard.matches_qemu(cmd)
    if limit_mb is None:
        print("[INFO] qemu rss guard: disabled "
              "(DADAO_QEMU_RSS_LIMIT_MB <= 0)", flush=True)
    elif guard:
        print(f"[INFO] qemu rss guard: limit {limit_mb} MB", flush=True)
    else:
        print("[INFO] qemu rss guard: not a qemu-system-dadao command "
              "(guard idle)", flush=True)

    # defence in depth: never hand the guest console an EOF
    # (``rss_guard.console_stdin`` keeps a pipe open for qemu, DEVNULL for
    # everything else).  The root fix is the dadao ``.cpu_exec_halt``.
    proc = subprocess.Popen(cmd, stdin=rss_guard.console_stdin(cmd),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    lines: list[str] = []
    done = threading.Event()
    panic = {"oom": False, "other": False, "case": "-"}

    def reader() -> None:
        assert proc.stdout is not None
        for raw in iter(proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace")
            lines.append(line)
            # Heartbeat case = the case the guest is inside now; the live
            # console file gives the "semi.out mtime".
            begin = BEGIN_RE.match(line)
            if begin:
                _ACTIVE["case"] = begin.group(1)
            stream = _ACTIVE["semiout_stream"]
            if stream is not None:
                try:
                    stream.write(line)
                    stream.flush()
                except (OSError, ValueError):
                    pass
            # A kernel panic is a boot-level stop, not a case verdict
            # remember which case was running so the rest of
            # the batch is labelled "OOM panic during <case>", not MISSING.
            if "Kernel panic" in line or "end Kernel panic" in line:
                panic["case"] = _ACTIVE["case"]
                panic["oom"] = ("deadlocked on memory" in line or
                                "Out of memory" in line)
                panic["other"] = not panic["oom"]
                done.set()
            if line.strip().startswith(DONE_MARKER):
                done.set()
        done.set()

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    start = _time.monotonic()
    seen = -1
    progress = start
    reason = "guest-done"
    while True:
        if done.wait(1.0):
            break
        if guard:
            # 1 Hz: a /proc status read; on a hit capture first, then stop the
            # boot below (the guest console is read from the pipe until it ends).
            rss_kb = rss_guard.read_rss_kb(proc.pid)
            if rss_kb is not None and rss_kb > limit_mb * 1024:
                if smaps_out is not None:
                    rss_guard.capture_smaps(proc.pid, smaps_out)
                reason = "rss-limit"
                break
        hb = _ACTIVE["hb"]
        if hb is not None:
            hb.maybe(case=_ACTIVE["case"], pid=proc.pid,
                     semiout=_ACTIVE["semiout"],
                     elapsed=_time.monotonic() - start)
        if len(lines) != seen:
            seen = len(lines)
            progress = _time.monotonic()
        if _time.monotonic() - progress > IDLE_TIMEOUT:
            reason = "idle"   # no console output: the guest is not progressing
            break
        if _time.monotonic() - start > host_timeout:
            reason = "total"  # liveness budget spent
            break
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    if proc.stdin is not None:
        try:
            proc.stdin.close()
        except (OSError, ValueError):
            pass  # the guest already closed its read end
    thread.join(timeout=5)
    if panic["oom"]:
        reason = "oom"
    elif panic["other"]:
        reason = "panic"
    rc = proc.returncode if reason == "guest-done" else 124
    return int(rc), "".join(lines), cmd, reason, panic["case"]


def parse_console(text: str, cases: list[suite_cases.Case]) -> list[dict]:
    """Attribute each case's lines to its BEGIN/END markers."""
    seen: dict[str, dict] = {}
    current: str | None = None
    body: list[str] = []
    for line in text.splitlines():
        begin = BEGIN_RE.match(line)
        if begin:
            current, body = begin.group(1), []
            seen.setdefault(current, {"id": current, "rc": None,
                                      "status": "not-finished", "output": ""})
            continue
        end = END_RE.match(line)
        if end and current == end.group(1):
            record = seen[current]
            record["rc"] = int(end.group(2))
            record["status"] = end.group(3)
            record["output"] = "\n".join(body)
            current = None
            continue
        if current:
            body.append(line)
            continue

    records = []
    for case in cases:
        record = seen.get(case.id)
        if record is None:
            records.append({"id": case.id, "rc": None, "status": "missing",
                            "output": ""})
        else:
            records.append(record)
    return records


#: kselftest's own exit codes (tools/testing/selftests/kselftest.h).
KSFT_SKIP_EXIT = 4

#: LTP's own result classes (include/tst_res_flags.h); tst_test.c ORs them into
#: the exit status: 1 = a sub-test failed, 2 = the test broke, 32 = everything
#: skipped (TCONF), 4 = warnings only.
LTP_TFAIL, LTP_TBROK, LTP_TWARN, LTP_TCONF = 1, 2, 4, 32


def skipped_only(output: str) -> bool:
    """True when a program printed sub-tests but every one of them skipped.

    Derived from the program's own TAP output (``# Totals: pass:0 ... skip:N``),
    never from a per-case list: a case that passes some sub-tests and skips
    others stays PASS.
    """
    totals = re.search(r"#\s*Totals:\s*pass:(\d+).*?skip:(\d+)", output)
    if not totals:
        return False
    return int(totals.group(1)) == 0 and int(totals.group(2)) > 0


def ltp_verdict(record: dict) -> str:
    """Map an LTP exit status to a suite verdict (LTP's own result classes).

    ``do_exit()`` in lib/tst_test.c ORs the classes into the exit status, so
    the bits -- not the number -- decide: a test that both failed and skipped
    (33) is FAIL, one that broke (2 or 34) is TBROK, and one whose every
    sub-test was skipped (32) is TCONF.  Warnings alone (4) stay a PASS: the
    test asserted nothing and warned.
    """
    rc = record.get("rc")
    if rc is None:
        return "FAIL"
    if rc & LTP_TBROK:
        return "TBROK"
    if rc & LTP_TFAIL:
        return "FAIL"
    if rc & LTP_TCONF:
        return "TCONF"
    if rc & LTP_TWARN:
        record["warning"] = True
        return "PASS"
    return "FAIL" if rc else "PASS"


def verdict_of(record: dict, kind: str = "kselftest",
               stop_reason: str = "guest-done") -> str:
    status = record["status"]
    if status == "missing":
        # A boot that ended in an OOM panic / rss-limit kill never reached the
        # case.  Reporting it as plain MISSING hides the boot-level cause and
        # lets it be counted with genuinely absent cases.
        if stop_reason == "oom":
            return "OOM_PANIC"
        return "RSS_LIMIT" if stop_reason == "rss-limit" else "MISSING"
    if status == "timeout":
        return "TIMEOUT"
    if status == "not-finished":
        return "RSS_LIMIT" if stop_reason == "rss-limit" else "HOST_TIMEOUT"
    if status == "signal":
        return "SIGNAL"
    if status != "exit":
        return "FAIL"
    if kind == "ltp":
        return ltp_verdict(record)
    if record["rc"] == KSFT_SKIP_EXIT:
        return "SKIP"
    if record["rc"] != 0:
        return "FAIL"
    return "SKIP" if skipped_only(record.get("output", "")) else "PASS"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def _run_boots(args, groups, run_dir: Path, guard=None) -> tuple[list[dict], list[dict]]:
    """Build + boot every group; return (case records, boot records)."""
    records: list[dict] = []
    boots: list[dict] = []
    reuse = bool(getattr(args, "reuse_kernel", False))
    if reuse:
        validate_kernel_image()
    for index, group in enumerate(groups, start=1):
        label = "+".join(case.id for case in group)
        kinds = {case.kind for case in group}
        if len(kinds) != 1:
            raise SetupError(f"boot group mixes builders: {sorted(kinds)}")
        kind = kinds.pop()
        print(f"[INFO] boot {index}/{len(groups)}: {label} ({kind})", flush=True)
        if not args.skip_build:
            if kind == "ltp":
                built = build_ltp.build_cases(group)
            else:
                built = build_suite.build_all(cases=group)
            if built["failed"]:
                raise SetupError(f"build failed for {built['failed']}")
        else:
            print("[INFO] build/image: skipped on request", flush=True)

        external = getattr(args, "initrd_mode", "embedded") == "external"
        if reuse:
            # Node leg: the master built the vmlinux and the delivered image;
            # touching the kernel build tree here would need the kernel source
            # tree (olddefconfig) and would re-embed the image.  The image
            # itself may still be (re)built here (e.g. `--only`); node runs
            # pass --skip-build and reuse the synced archive.
            if not args.skip_build:
                make_image.build_image(cases=group)
            print("[INFO] kernel: reused the synced vmlinux on request",
                  flush=True)
        else:
            # The config slice lands first: the image ships the converged
            # .config as /boot/config, so it must be final before make_image
            # packages it.
            rc = kernel_image_config(getattr(args, "initrd_mode", "embedded"))
            if rc != 0:
                raise SetupError(f"config slice did not apply (rc={rc})")
            if not args.skip_build:
                make_image.build_image(cases=group)
            embedded = embedded_archive(getattr(args, "initrd_mode", "embedded"))
            if not embedded.is_file():
                raise SetupError(
                    f"kernel initramfs {embedded} not found — build the suite "
                    f"image first (the suite no longer embeds "
                    f"the K6 delivery archive)")
            rc = build_kernel(_sha256_file(embedded),
                              getattr(args, "initrd_mode", "embedded"))
            if rc != 0:
                raise SetupError(f"kernel build failed (rc={rc})")
        # Resolve after the build: a run that built its own archive boots
        # *that* one; a --skip-build node leg boots the synced 049 landing
        # archive.  One resolver for both, fail-closed when neither exists.
        suite_cpio, _image_manifest, image_origin = suite_image()
        cpio_sha = _sha256_file(suite_cpio)
        print(f"[INFO] suite image: {suite_cpio} ({image_origin})", flush=True)
        if guard is not None and not reuse:
            # The kernel build above is this run's own write; make it the new
            # baseline so finish() only catches a *foreign* mid-run change.
            guard.refresh()

        host_timeout = HOST_TIMEOUT_BASE + sum(case.timeout for case in group)
        print(f"[INFO] boot: host liveness timeout {host_timeout} s", flush=True)
        live = run_dir / f"console-{index}.live.log"
        stream = None
        hb = None
        if not args.no_heartbeat and heartbeat.enabled():
            hb = heartbeat.Heartbeat(
                heartbeat.heartbeat_path(run_dir, args.task_id),
                task=args.task_id, interval=heartbeat.interval())
            live.parent.mkdir(parents=True, exist_ok=True)
            live.write_text("", encoding="utf-8")
            stream = live.open("a", encoding="utf-8")
        _ACTIVE.update(hb=hb, case=label, semiout=live if hb else None,
                       semiout_stream=stream)
        smaps_out = run_dir / f"{args.task_id}-rss-limit.smaps.txt"
        try:
            rc, console, cmd, stop_reason, panic_case = boot(
                host_timeout, suite_cpio if external else None,
                smaps_out=smaps_out,
                platform=getattr(args, "platform", "qemu"),
                outdir=run_dir / f"gem5-boot-{index}")
        finally:
            _ACTIVE.update(hb=None, semiout=None, semiout_stream=None)
            if stream is not None:
                stream.close()
        console_log = run_dir / f"console-{index}.log"
        console_log.write_text(console, encoding="utf-8")

        for case, record in zip(group, parse_console(console, group)):
            record["verdict"] = verdict_of(record, case.kind, stop_reason)
            record["kind"] = case.kind
            record["timeout"] = case.timeout
            record["console"] = str(console_log)
            record["stop_reason"] = stop_reason
            if record["verdict"] == "OOM_PANIC":
                record["oom_during"] = panic_case
            records.append(record)
        boots.append({"cases": [case.id for case in group],
                      "kind": kind,
                      "platform": getattr(args, "platform", "qemu"),
                      "kernel_reused": reuse,
                      "console": str(console_log),
                      "cpio_sha256": cpio_sha,
                      "initrd_mode": "external" if external else "embedded",
                      "qemu_rc": rc, "host_timeout": host_timeout,
                      "stop_reason": stop_reason,
                      "panic_case": panic_case,
                      "qemu_cmd": cmd})
        if stop_reason == "rss-limit":
            boots[-1]["rss_smaps"] = str(smaps_out)
    return records, boots


def main() -> int:
    parser = argparse.ArgumentParser(description="run a test suite once")
    # ISS-left-016: while a live writer owns the shared kernel build tree a
    # suite boot reads a half-rewritten kernel (false red). The
    # read guard refuses to start (rc 75); --allow-concurrent is the logged
    # escape hatch (sdd/process/Process-07).
    writer_guard.add_arguments(parser)
    parser.add_argument("--suite", default="kselftest",
                        choices=sorted(suite_cases.SUITES),
                        help="which suite definition to run (default: kselftest)")
    parser.add_argument("--platform", choices=("qemu", "gem5"), default="qemu",
                        help="which machine runs the guest: qemu-system-dadao "
                             "(default) or the gem5 FS atomic model "
                             "($SUITE_GEM5 / $SUITE_GEM5_CONFIG)")
    parser.add_argument("--only", action="append", default=[],
                        help="build/run only these case ids (evidence)")
    parser.add_argument("--list-cases", dest="list_cases", action="store_true",
                        help="print the suite definition's case ids (one per "
                             "line) and exit: reads the in-repo suite.yaml "
                             "only, nothing is built or run (longrace "
                             "scheduling)")
    parser.add_argument("--skip-build", action="store_true",
                        help="reuse built binaries and the current image "
                             "(single-boot debugging only)")
    parser.add_argument("--work-dir", default=None,
                        help="suite work root (image/scratch/runs/build); "
                             "default <test-artifacts>/linux-suite.  Concurrent "
                             "runs (e.g. longrace preflight groups) must each "
                             "pass their own, otherwise image/scratch collide")
    parser.add_argument("--reuse-kernel", action="store_true",
                        help="reuse the vmlinux already in the build tree (the "
                             "master synced it next to the image) and run the "
                             "QEMU leg only: no make_defconfig, no kernel build "
                             "(node execution; default: build the kernel here)")
    parser.add_argument("--skip-checks", action="store_true",
                        help="collect results but skip the suite checks")
    parser.add_argument("--initrd-mode", choices=("embedded", "external"),
                        default="embedded",
                        help="embedded: CONFIG_INITRAMFS_SOURCE points at the "
                             "suite archive (one relink per archive); "
                             "external: kernel keeps the K6 fallback embedded "
                             "and the suite archive is a runtime -initrd "
                             "(no relink when the archive changes)")
    parser.add_argument("--expect", default=None,
                        help="suite definition (default: the named suite's in-repo "
                             "suite.yaml)")
    parser.add_argument("--task-id",
                        default=os.environ.get("DADAO_TASK_ID", "suite"),
                        help="task prefix for the heartbeat JSONL file "
                             "(default $DADAO_TASK_ID or 'suite')")
    parser.add_argument("--json-out", default=None,
                        help="also write the per-case results JSON to this "
                             "path (longrace worker reads it for cases.tsv)")
    parser.add_argument("--no-heartbeat", action="store_true",
                        help="disable the 60 s heartbeat (slowdown comparison; "
                             "DADAO_HEARTBEAT=0 also disables it)")
    args = parser.parse_args()

    if args.work_dir:
        # One suite root per invocation (the layout functions read the env).
        os.environ["DADAO_SUITE_ROOT"] = str(Path(args.work_dir).resolve())

    if args.list_cases:
        # Discovery only: the suite definition is in-repo data, so listing it
        # needs no kernel build, image, or boot.
        try:
            suite_path = Path(args.expect) if args.expect else \
                suite_cases.suite_yaml(args.suite)
            cases = suite_cases.load_cases(suite_path)
        except (SetupError, suite_cases.SuiteError) as exc:
            print(f"run_suite: ERROR: {exc}", file=sys.stderr)
            return 2
        if args.only:
            wanted = set(args.only)
            unknown = wanted - {case.id for case in cases}
            if unknown:
                print(f"run_suite: ERROR: unknown case id(s) "
                      f"{sorted(unknown)}", file=sys.stderr)
                return 2
            cases = [case for case in cases if case.id in wanted]
        for case in cases:
            print(case.id)
        return 0

    guard = writer_guard.start_guard(args, [str(VMLINUX)], label="run_suite")
    rc = _run(args, guard)
    if not writer_guard.finish_guard(guard):
        print("run_suite: FAIL: the kernel image changed while the suite ran "
              "(writer-guard); re-run when no writer is active", file=sys.stderr)
        return 1
    return rc


def _run(args, guard=None) -> int:
    try:
        suite_path = Path(args.expect) if args.expect else \
            suite_cases.suite_yaml(args.suite)
        cases = suite_cases.load_cases(suite_path)
        if args.only:
            wanted = set(args.only)
            unknown = wanted - {case.id for case in cases}
            if unknown:
                raise SetupError(f"unknown case id(s) {sorted(unknown)}")
            cases = [case for case in cases if case.id in wanted]

        stamp = _dt.datetime.now().strftime("%Y%m%dT%H%M%S")
        run_dir = suite_paths.runs_dir() / stamp
        run_dir.mkdir(parents=True, exist_ok=True)

        # A `stall` case wedges the machine, so a boot can carry at most one of
        # them: the ordinary cases share one boot, every stall case gets its own.
        groups: list[list[suite_cases.Case]] = []
        ordinary = [case for case in cases if not case.stall]
        if ordinary:
            groups.append(ordinary)
        groups += [[case] for case in cases if case.stall]

        try:
            records, boots = _run_boots(args, groups, run_dir, guard)
        finally:
            # Never leave the shared build tree pointing at the suite image.
            # A reuse run never touched it (no config slice was applied).
            if not args.reuse_kernel:
                restore_default_initramfs()

        order = {case.id: index for index, case in enumerate(cases)}
        records.sort(key=lambda record: order[record["id"]])
        counts: dict[str, int] = {}
        for record in records:
            counts[record["verdict"]] = counts.get(record["verdict"], 0) + 1
        # The manifest of the archive this run actually booted (own image or the
        # synced 049 landing one) — never the per-run ``image/`` blindly, which
        # a node leg with a private --work-dir does not have.
        _image_cpio, image_manifest, image_origin = suite_image()
        results = {
            "format": 1,
            "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
            # The suite definition this run belongs to, repo-relative: the
            # checks reload *that* suite's case list and ledger, so a run of one
            # suite can never be judged against another suite's records.
            "suite": os.path.relpath(suite_path, _REPO_ROOT),
            "kernel": {"vmlinux": str(VMLINUX),
                       "sha256": _sha256_file(VMLINUX),
                       "reused": bool(args.reuse_kernel)},
            "image": {"cpio_sha256": boots[-1]["cpio_sha256"],
                      "origin": image_origin,
                      "path": str(_image_cpio),
                      "manifest_sha256": (_sha256_file(image_manifest)
                                          if image_manifest.is_file()
                                          else None)},
            "idle_timeout": IDLE_TIMEOUT,
            "boots": boots,
            "cases": records,
            "counts": counts,
        }
        results_path = run_dir / "results.json"
        # Snapshot the image manifest this run was checked against.  The live
        # ``image/manifest.json`` is rewritten by *every* later image build (the
        # ``--only`` fault-path runs rebuild a one-case image), so comparing a
        # stored run with the live file later turns a correct run red for a
        # reason that has nothing to do with it (F-R1).  ``suite_checks`` uses
        # this snapshot when it exists; the live file stays the fallback for
        # runs made before snapshots existed.
        if image_manifest.is_file():
            (run_dir / "image-manifest.json").write_text(
                image_manifest.read_text(encoding="utf-8"),
                encoding="utf-8")
        results_text = json.dumps(results, indent=2, sort_keys=True) + "\n"
        results_path.write_text(results_text, encoding="utf-8")
        if getattr(args, "json_out", None):
            extra = Path(args.json_out)
            extra.parent.mkdir(parents=True, exist_ok=True)
            extra.write_text(results_text, encoding="utf-8")

        summary = [f"suite run {stamp} ({results['suite']})",
                   f"boots: {len(boots)} ({', '.join(b['stop_reason'] for b in boots)})",
                   f"results: {results_path}",
                   "verdicts: " + ", ".join(f"{key}={value}"
                                            for key, value in sorted(counts.items()))]
        for record in records:
            detail = ""
            if record["verdict"] == "OOM_PANIC":
                detail = f"  (OOM panic during {record.get('oom_during', '?')})"
            elif record["verdict"] == "RSS_LIMIT":
                detail = "  (qemu killed by the rss guard; smaps in the run dir)"
            summary.append(f"  {record['verdict']:12s} {record['id']:28s} "
                           f"rc={record['rc']} status={record['status']}{detail}")
        summary_path = run_dir / "summary.txt"
        summary_path.write_text("\n".join(summary) + "\n", encoding="utf-8")
        print("\n".join(summary))
        print(f"[INFO] json: {results_path}")

        if args.skip_checks:
            print("run_suite: PASS (checks skipped on request)")
            return 0
        failures = suite_checks.run_checks(results, results_path,
                                           suite_path=suite_path)
        if failures:
            print(f"\nrun_suite: FAIL: {len(failures)} check(s) failed",
                  file=sys.stderr)
            return 1
        print("\nrun_suite: PASS")
        return 0
    except (SetupError, suite_cases.SuiteError, make_image.SetupError,
            build_ltp.SetupError) as exc:
        print(f"run_suite: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
