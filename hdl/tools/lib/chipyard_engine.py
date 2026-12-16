#!/usr/bin/env python3
"""chipyard_engine.py -- Kaiwu-Tiny Verilator-harness run path.

The tset / picolibc drivers own their corpus enumeration, build lines and
oracles.  This module only swaps the *engine* that runs an already-built ELF:

    qemu     : ``qemu-system-dadao -M kaiwu-tiny,bootrom-image=... -kernel <elf>``
    chipyard : ``simulator-chipyard.harness-WumingTinyConfig +loadmem=<elf> ...``

Invocation (the pattern ``tdd/inst`` has used)::

    simulator-chipyard.harness-WumingTinyConfig +permissive \
        +loadmem=<elf> +semiout=<out> +max-cycles=<N> [+semicmdline=<line>] \
        +permissive-off none

Verbose traces are opt-in: ``run(..., verbose=True)`` -- or
``DADAO_CHIPYARD_VERBOSE=1`` in the environment -- inserts ``+verbose`` right
after ``+permissive`` and before ``+permissive-off``.  The harness gates its
Chisel ``printf`` output on ``PRINTF_COND=+verbose``, so ``WumingPtw: ad-wb`` /
``tlb-evict`` events and the ``WumingCore: exec`` trace exist only then; the
PTW checkers' log face (``check_ptw_walk.py --log`` / ``check_ptw_tlb.py
--log``) is the consumer that opts in.  Default is off: the command line is
byte-identical to before and no trace appears.

What the driver reads back
--------------------------
* **guest exit status**: the harness's semihosting responder prints
  ``[WumingSemi] SYS_EXIT(0x18) ... cycle=<N> -> host exit status <S>`` on
  stderr and then calls ``exit(<S>)``.  Only that line makes the process
  status a *guest* status -- a simulator that dies for another reason (a
  ``$fatal``, a missing service, a crash) never produces it.
* **cycle count**: the same line carries the core's simulation cycle counter at
  the ``SYS_EXIT`` trap, i.e. the cycles the guest actually executed.
* **console output / markers**: ``+semiout=<file>`` receives every byte the
  guest writes through ``SYS_WRITEC``/``SYS_WRITE0``/``SYS_WRITE`` (handle 1),
  isolated from the simulator's own stdout.
* **argv for ``SYS_GET_CMDLINE``**: ``+semicmdline=<line>`` -- the same
  space-joined command line QEMU builds from ``-semihosting-config arg=...``.

Fail-closed rules (anti-false-green)
------------------------------------
1. ``+max-cycles`` exhaustion is a **FAIL**, never a pass: the TestDriver prints
   ``*** FAILED *** (timeout) after N simulation cycles`` and ``$fatal``s.
2. The simulator binary's md5 must be the same before and after the run: a
   batch that runs against a binary replaced mid-flight is a **FAIL**.
3. A run whose guest exit status cannot be read from the ``SYS_EXIT`` line is
   **BLOCKED** (platform-side stop), never the case's own verdict.
4. A semihosting service the harness does not implement is **BLOCKED** with the
   service number, never a silent ``0``.
5. The BootROM the harness **embeds** must equal the canonical firmware image
   over the ROM's **effective window** (``ISS-429``): ``evaluate()`` asks
   ``bootrom_guard`` and reports **FAIL** with both md5s/window/paths when the
   simulator was elaborated before the firmware changed (a stale simulator
   compares an old bootrom against the QEMU/gem5 legs' new one and yields false
   reds).  Bytes **outside** the window are sparse-ROM fill the hardware never
   returns; they are ignored but their count is printed once.  ``run()`` stays a
   raw observation; callers that want the guard call
   ``bootrom_guard.verify()`` themselves.

Nothing here decides a case's expected value -- that stays with the corpus.
"""

from __future__ import annotations

import hashlib
import os
import re
import struct
import subprocess
import sys
import time

# The module's own repo root (the harness libs are resolved relative to it, so a
# node run does not depend on the caller's cwd).
_REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

_LIB_DIR = os.path.dirname(os.path.abspath(__file__))
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)
_HARNESS_LIB = os.path.join(_REPO, "tdd", "tools", "lib")
if _HARNESS_LIB not in sys.path:
    sys.path.insert(0, _HARNESS_LIB)
_FW_LIB = os.path.join(_REPO, "firmware", "lib")
if _FW_LIB not in sys.path:
    sys.path.insert(0, _FW_LIB)
import bootrom_guard  # noqa: E402  (firmware/lib；ISS-429 内嵌 BootROM 守卫)
import machine_profile  # noqa: E402  (同目录；image_window/profile 真源)

# 「仅窗口外不同（稀疏填充，忽略）」的统计只打一次，避免每个用例刷屏。
_BOOTROM_NOTES = set()

# Single source of truth for the harness runtime library path:
# the controller layout and the node (conda-pack) layout both live there.
_SHARED = os.path.join(_REPO, "tdd", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)
import chipyard_libs  # noqa: E402

DEFAULT_SIM = ("sims/verilator/simulator-chipyard.harness-WumingTinyConfig")
DEFAULT_CHIPYARD_ROOT = ".work/source/chipyard"
DEFAULT_MAX_CYCLES = 2_000_000_000

ENGINES = ("qemu", "chipyard")

# Opt-in switch for the harness's `printf` traces . An explicit
# `verbose=True` wins; the environment variable lets an ad-hoc runner (e.g. the
# ptw_walk / ptw_tlb evidence drivers) turn the traces on without editing it.
VERBOSE_ENV = "DADAO_CHIPYARD_VERBOSE"
_VERBOSE_TRUTHY = ("1", "true", "yes", "on")

# `[WumingSemi] SYS_EXIT(0x18) reason=0x20026 code=0x0 cycle=12345 -> host exit status 0`
_SYS_EXIT_RE = re.compile(
    r"\[WumingSemi\] SYS_EXIT\(0x[0-9a-fA-F]+\) reason=0x([0-9a-fA-F]+) "
    r"code=0x([0-9a-fA-F]+) cycle=(\d+) -> host exit status (-?\d+)")
# The TestDriver pads the reason field: `*** FAILED ***      (timeout) after
#      200001 simulation cycles`.
_MAX_CYCLES_RE = re.compile(
    r"\*\*\* FAILED \*\*\*\s*\(timeout\)\s+after\s+(\d+)\s+"
    r"simulation cycles")
_UNIMPLEMENTED_RE = re.compile(
    r"\[WumingSemi\] ERROR: semihosting op 0x([0-9a-fA-F]+) is not implemented")
_VERILATOR_ERROR_RE = re.compile(r"^%Error", re.MULTILINE)
# The responder's `fail()` path ($fatal) and Verilator's own fatal lines: the
# last one is the precise reason the guest never reached SYS_EXIT.
_SEMI_FATAL_RE = re.compile(
    r"(?:\[WumingSemi\] ERROR: .*|%Error: .*|\$fatal.*)$", re.MULTILINE)


def _semi_fatal_line(sim_text):
    """Last fatal line the simulator printed when it stopped without SYS_EXIT."""
    hits = _SEMI_FATAL_RE.findall(sim_text or "")
    return hits[-1].strip()[:300] if hits else ""


def abspath(repo_root, path):
    return path if os.path.isabs(path) else os.path.join(str(repo_root), path)


def _abs(path):
    """Resolve a caller-relative path against the caller's current directory.

    ``run()`` starts the simulator with ``cwd=<case dir>``; any relative path on
    its command line (``+loadmem=`` / ``+semiout=``) would then be re-resolved
    against the case dir and fail to open (: a relative
    ``--work-dir`` made every chipyard picolibc case ``blocked`` with
    ``[WumingLoadMem] ERROR: +loadmem file cannot be opened``).  The simulator
    binary itself is resolved here too: it may also be handed in relative.
    """
    return os.path.abspath(str(path))


def verbose_requested(verbose=False):
    """Whether this run should pass ``+verbose`` to the simulator.

    ``verbose=True`` is explicit; otherwise ``DADAO_CHIPYARD_VERBOSE`` in
    ``{1,true,yes,on}`` (case-insensitive) opts in.  Anything else -- including
    the default empty environment -- keeps the historical command line.
    """
    if verbose:
        return True
    return os.environ.get(VERBOSE_ENV, "").strip().lower() in _VERBOSE_TRUTHY


def default_sim(repo_root):
    return abspath(repo_root, os.path.join(DEFAULT_CHIPYARD_ROOT, DEFAULT_SIM))


_VAST_CONFIG_NAMES = ("WumingVast", "WuqingVast")


def loadmem_plusarg(sim):
    """Which plusarg the RTL `WumingLoadMem` must be fed through.

    Kaiwu-Vast's PA RAM is now an AXI4 `ExtMem` port backed by the harness
    `SimDRAM`, whose own fesvr loader listens on `+loadmem=`.  A Vast test ELF
    still carries core-internal mode-SRAM segments (hmon/smon) that fesvr
    cannot address, so the tile loader takes its image through
    `+wuming_loadmem=` (which the C++ model gives precedence over `+loadmem=`,
    ). Tiny has no `SimDRAM`, so its historical `+loadmem=`
    command line stays byte-identical.
    """
    name = os.path.basename(str(sim))
    return ("+wuming_loadmem=" if any(k in name for k in _VAST_CONFIG_NAMES)
            else "+loadmem=")


def default_env(repo_root):
    """``LD_LIBRARY_PATH`` the harness binary was linked against.

    The Verilator binary embeds the *build* machine's absolute RPATH, so a node
    that received it through ``sync_node_artifacts.sh`` must point the loader at
    its own checkout's conda libs (``tdd/shared/chipyard_libs.py``).
    """
    return chipyard_libs.env(repo_root)


def _shared_guard_available():
    """True when ``tools/infra/writer_guard.py`` provides the run-wide guard.

    adds a *read* guard (`start_guard`/`finish_guard`) that hashes
    every binary a batch reads at start and at end and fails when one changed --
    exactly the anti-false-green rule this module needs for the simulator.  When
    it is importable the runners call it themselves (that task wires both
    runners), so the per-run md5 check here stands down instead of duplicating
    the enforcement; on a tree without it (this task's base) the local check is
    the only one and stays active.
    """
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    return os.path.isfile(os.path.join(root, "infra", "writer_guard.py"))


def enforce_sim_md5():
    """Whether this module should hash the simulator binary per run."""
    return not _shared_guard_available()


def md5_of(path):
    """Full md5 of a file (``None`` when it cannot be read)."""
    h = hashlib.md5()
    try:
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return None
    return h.hexdigest()


def _read(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return b""


# ---------------------------------------------------------------------------
# Loader window (sdd/spec/Kaiwu: the application image lives in
# [entry, entry + image_window), profile truth = tdd/ee-tiny/runtime.yaml)
# ---------------------------------------------------------------------------
_ELF_MAGIC = b"\x7fELF"
_ELFCLASS64, _ELFDATA2MSB = 2, 2
_PT_LOAD = 1


class ImageWindowError(ValueError):
    """The ELF would place bytes outside the Tiny application image window."""


def elf_entry(elf):
    """``e_entry`` of a DADAO ELF (big-endian ELF64)."""
    with open(elf, "rb") as fh:
        head = fh.read(64)
    if head[:4] != _ELF_MAGIC:
        raise ImageWindowError(f"{elf}: not an ELF file")
    if head[4] != _ELFCLASS64 or head[5] != _ELFDATA2MSB:
        raise ImageWindowError(
            f"{elf}: expected ELFCLASS64/ELFDATA2MSB, got "
            f"class={head[4]} data={head[5]}")
    (entry,) = struct.unpack_from(">Q", head, 24)
    return entry


def check_image_window(elf, *, profile=None):
    """Reject an ELF whose PT_LOAD segments leave [entry, entry+image_window).

    The RTL `+loadmem=` loader validates against the SoC window table (the whole
    SRAM), so it is the *driver* that states the spec-level application window
    before a simulation is started: an over-window image is never silently run.
    """
    prof = profile if profile is not None else machine_profile.load("tiny")
    entry = prof.entry
    limit = entry + prof.image_window
    with open(elf, "rb") as fh:
        data = fh.read()
    if data[:4] != _ELF_MAGIC:
        raise ImageWindowError(f"{elf}: not an ELF file")
    if data[4] != _ELFCLASS64 or data[5] != _ELFDATA2MSB:
        raise ImageWindowError(
            f"{elf}: expected ELFCLASS64/ELFDATA2MSB, got "
            f"class={data[4]} data={data[5]}")
    (e_phoff,) = struct.unpack_from(">Q", data, 32)
    (e_phentsize, e_phnum) = struct.unpack_from(">HH", data, 54)
    loadable = 0
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        (p_type, _flags, _p_offset, _p_vaddr, p_paddr, _p_filesz, p_memsz,
         _align) = struct.unpack_from(">IIQQQQQQ", data, off)
        if p_type != _PT_LOAD:
            continue
        loadable += 1
        start, end = p_paddr, p_paddr + p_memsz
        if start < entry or end > limit:
            raise ImageWindowError(
                f"{elf}: PT_LOAD [{start:#x}, {end:#x}) leaves the Tiny "
                f"application image window [{entry:#x}, {limit:#x})")
    if not loadable:
        raise ImageWindowError(f"{elf}: no PT_LOAD segment to load")
    return True


def run(elf, outdir, *, sim, timeout, max_cycles=DEFAULT_MAX_CYCLES,
        cmdline=None, env_extra=None, cwd=None, verbose=False,
        image_window_check=None):
    """Run one ELF on the chipyard Tiny harness; return the raw observation."""
    # Absolute before anything touches the filesystem: the simulator runs with
    # cwd=<case dir>, so a relative +loadmem/+semiout is resolved there and
    # cannot be opened.
    elf = _abs(elf)
    sim = _abs(sim)
    outdir = _abs(outdir)
    if cwd is not None:
        cwd = _abs(cwd)
    # Enforce the spec image window only for an ELF whose entry is the Tiny
    # application entry; the Vast harnesses load into mode SRAMs (hmon/smon)
    # and have no Tiny window.
    if image_window_check is None:
        image_window_check = (
            elf_entry(elf) == machine_profile.load("tiny").entry)
    if image_window_check:
        check_image_window(elf)
    os.makedirs(outdir, exist_ok=True)
    semiout = os.path.join(outdir, "semi.out")
    log_path = os.path.join(outdir, "sim.log")
    for path in (semiout, log_path):
        if os.path.exists(path):
            os.unlink(path)

    trace = verbose_requested(verbose)
    cmd = [str(sim), "+permissive"]
    if trace:
        # `+verbose` must sit after `+permissive` and before `+permissive-off`
        # (finding 3); any other position is dropped by the
        # harness's argument parser.
        cmd.append("+verbose")
    cmd += [loadmem_plusarg(sim) + "%s" % elf,
            "+semiout=%s" % semiout, "+max-cycles=%s" % max_cycles]
    if cmdline:
        cmd.append("+semicmdline=%s" % cmdline)
    cmd += ["+permissive-off", "none"]

    # The harness binary's DT_NEEDED (libriscv/libfesvr) come from the
    # component's conda env; the build also embeds an rpath to the *build*
    # machine, so a node run needs LD_LIBRARY_PATH or it dies with rc=127.
    env = dict(os.environ)
    env.update(default_env(_REPO))
    if env_extra:
        env.update(env_extra)

    md5_before = md5_of(sim)
    timed_out = False
    rc = None
    started = time.monotonic()
    with open(log_path, "wb") as log:
        try:
            proc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL, timeout=timeout,
                                  env=env, cwd=cwd)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    seconds = time.monotonic() - started
    md5_after = md5_of(sim)

    text = _read(log_path).decode("utf-8", "replace")
    m = _SYS_EXIT_RE.search(text)
    guest_exit = int(m.group(4)) if m else None
    guest_cycles = int(m.group(3)) if m else None
    m = _MAX_CYCLES_RE.search(text)
    tried_cycles = int(m.group(1)) if m else None
    m = _UNIMPLEMENTED_RE.search(text)
    unimplemented_op = int(m.group(1), 16) if m else None

    return {
        "elf": str(elf), "cmd": cmd, "rc": rc, "timed_out": timed_out,
        "seconds": round(seconds, 2), "verbose": trace,
        "semiout": _read(semiout), "log": log_path, "sim_text": text,
        "guest_exit": guest_exit, "guest_cycles": guest_cycles,
        "max_cycles": int(max_cycles),
        "cycles_exhausted": tried_cycles is not None,
        "tripped_cycles": tried_cycles,
        "unimplemented_op": unimplemented_op,
        "verilator_error": bool(_VERILATOR_ERROR_RE.search(text)),
        "sim_md5_before": md5_before, "sim_md5_after": md5_after,
        "sim_stable": (md5_before is not None and md5_before == md5_after),
    }


def evaluate(elf, outdir, *, sim, timeout, sim_md5=None,
             max_cycles=DEFAULT_MAX_CYCLES, cmdline=None, env_extra=None,
             cwd=None, verbose=False, bootrom=None):
    """Run and normalise the outcome.

    Returned dict:

    * ``status`` ``None`` when the guest really exited (the caller applies its
      own oracle to ``exit``), else ``"FAIL"`` (anti-false-green: the platform
      ran the wrong binary, or the cycle budget was exhausted) or ``"BLOCKED"``
      (a platform gap stopped the case before its verdict);
    * ``exit`` the guest exit status when the guest really exited;
    * ``cycles`` the executed simulation cycles at the ``SYS_EXIT`` trap;
    * ``reason`` human-readable evidence for a non-``None`` status;
    * ``gap`` ``(kind, evidence)`` for a BLOCKED case;
    * ``semiout`` the guest console bytes (markers);
    * ``md5`` the simulator binary's md5 (same before and after);
    * ``bootrom`` the ``bootrom_guard.verify()`` report (``ISS-429``:
      window-internal md5s, ``diff_in_window`` / ``diff_out_window``);
    * ``seconds`` wall clock.

    ``verbose=True`` forwards `+verbose` to the simulator (module docstring);
    the returned ``cmd`` shows whether it was passed.  ``bootrom`` overrides the
    canonical firmware image the embedded one is compared against (default:
    derived from the configuration name).
    """
    result = {"status": None, "exit": None, "cycles": None, "reason": "",
              "gap": None, "semiout": b"", "md5": None, "seconds": 0.0,
              "cmd": [], "log": None, "max_cycles": int(max_cycles),
              "cycles_exhausted": False, "bootrom": None}
    # Same rule as run(): resolve caller-relative paths before the bootrom
    # guard reads the simulator.
    elf = _abs(elf)
    sim = _abs(sim)
    outdir = _abs(outdir)
    if cwd is not None:
        cwd = _abs(cwd)
    # ISS-429：先判「内嵌 BootROM == canonical 固件」（按 ROM 有效窗口），再做
    # 任何运行。旧 elab 的仿真器会把旧固件和 QEMU/gem5 的新固件一起比，产出假红
    # —— 属平台缺陷，判 FAIL 并把两侧 md5/窗口/路径写进 reason（不静默继续）。
    boot = bootrom_guard.verify(sim, bootrom)
    result["bootrom"] = boot
    if not boot["ok"]:
        result.update(status="FAIL", reason=boot["message"])
        return result
    if boot.get("note"):
        # 仅窗口外不同（稀疏填充，硬件不读）：通过，但统计必须能看见（只打一次）。
        key = (str(boot["sv"]), boot["window_bytes"], boot["diff_out_window"])
        if key not in _BOOTROM_NOTES:
            _BOOTROM_NOTES.add(key)
            print("chipyard_engine: bootrom_guard: %s" % boot["note"],
                  file=sys.stderr)
    if sim_md5 is not None and enforce_sim_md5() and md5_of(sim) != sim_md5:
        result.update(status="FAIL",
                      reason=("simulator binary changed before the run: md5 %s "
                              "!= suite baseline %s" % (md5_of(sim), sim_md5)),
                      md5=md5_of(sim))
        return result

    obs = run(elf, outdir, sim=sim, timeout=timeout, max_cycles=max_cycles,
              cmdline=cmdline, env_extra=env_extra, cwd=cwd, verbose=verbose)
    result.update(semiout=obs["semiout"], seconds=obs["seconds"],
                  cmd=obs["cmd"], log=obs["log"], md5=obs["sim_md5_after"],
                  cycles=obs["guest_cycles"],
                  cycles_exhausted=obs["cycles_exhausted"],
                  tripped_cycles=obs["tripped_cycles"])

    if enforce_sim_md5() and not obs["sim_stable"]:
        result.update(
            status="FAIL",
            reason=("simulator binary replaced during the run: md5 %s -> %s"
                    % (obs["sim_md5_before"], obs["sim_md5_after"])))
        return result
    if obs["timed_out"]:
        result.update(status="BLOCKED",
                      reason="host timeout after %ss (no guest verdict)"
                             % timeout,
                      gap=("time budget", "no SYS_EXIT within %ss" % timeout))
        return result
    if obs["cycles_exhausted"]:
        result.update(
            status="FAIL",
            reason=("+max-cycles=%s exhausted after %d simulation cycles "
                    "(the guest never reached SYS_EXIT)" %
                    (obs["max_cycles"], obs["sim_cycles"]
                     if "sim_cycles" in obs else obs["max_cycles"])),
            gap=("cycle budget", "+max-cycles exhausted"))
        return result
    if obs["unimplemented_op"] is not None:
        result.update(
            status="BLOCKED",
            reason=("chipyard harness: semihosting op 0x%02x is not implemented"
                    % obs["unimplemented_op"]),
            gap=("semihosting service",
                 "op 0x%02x not implemented by the harness responder"
                 % obs["unimplemented_op"]))
        return result
    if obs["guest_exit"] is None:
        why = ("simulator exited without a guest SYS_EXIT (rc=%s)" % obs["rc"])
        if obs["verilator_error"]:
            why += "; log contains a %Error line"
        # the responder's own fatal line ($fatal from
        # ``fail()``) is the precise reason a case never reached SYS_EXIT
        # (e.g. `[WumingSemi] ERROR: guest-memory read at 0x… is outside the
        # window`).  Keep it in the reason so a blocked case is classifiable
        # instead of only "simulator exited".
        fatal = _semi_fatal_line(obs.get("sim_text") or "")
        if fatal:
            why += "; responder: " + fatal
        result.update(status="BLOCKED", reason=why,
                      gap=("simulator/loader", why))
        return result
    if obs["rc"] != obs["guest_exit"]:
        result.update(
            status="BLOCKED",
            reason=("process status %s != the harness-reported guest status %d"
                    % (obs["rc"], obs["guest_exit"])),
            gap=("simulator/loader", "process status / guest status mismatch"))
        return result
    result.update(exit=obs["guest_exit"])
    return result
