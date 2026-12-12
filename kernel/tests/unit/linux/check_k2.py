#!/usr/bin/env python3
"""check_k2.py — M14 K2 closure gate (`make check-linux-k2`; `m14-linux-009`).

K2 delivered three things on Kaiwu-Vast: the supv synchronous-exception channel,
a clock/timer (cfx_time + the cfx_hart TIMER), and the software interrupt-enable
knob.  K0 asks "can the boot chain hand over at all", K1 "does the kernel run and
stop before any clock"; the criteria this gate still judges are:

  1. E  synchronous exception channel: a *pre-declared* CFXMEM is classified
        (name + ip + info) and resumed; an *undeclared* one of the same class
        stops with a named cause and does not re-enter.
  2. R  no regression: ``check-linux-k0`` and ``check-linux-k1`` still pass.

The clock/timer half (T tick series, M masked window) and the asynchronous
four-bank half (G13-G17, P4) used to run here, but they need a TIMER delivered
while the kernel runs; ADR-0066 D5 keeps `cfx_smon cg15 rc2` all ones, so that
delivery stays pending until a user task runs.  The test-only mask exception
that used to open it locally is gone (`m20-testcases-046`, user ruling
2026-12-02).  The clocksource itself is covered end-to-end by
`check-linux-k5`'s clock group (T1/T4) and user-mode timers by the kselftest
`timers` suite.

**B** asserts the image is the one the gate asked for and that its boot is
clean.  **X** keeps the A′ exit-code segmentation of the terminating run.
**G** (``m14-linux-022``) judges the *frame* the two stubs build: all four
register banks (rd/rb/ra/rf) are captured and restored on both entries, so a
handler's own ``call``/``ret`` cannot leak into the interrupted context's
``ra0-ra63`` and ``rf0-rf63`` (spec/SimRISC-00 §2.3/§2.4).

Expectations are derived live — this file restates none of them:

  * cause table / bit indices / exit-code segments -> ``spec/DADAO-12 §4.1`` and
    ``spec/Kaiwu §7.1`` (through the K2 exception gate's parsers);
  * ``probe_va`` -> boot info ``ram_base``/``ram_size`` + the contract superpage
    size (the first superpage past RAM, ``mm/k1_pt.c §2.2.1``);
  * the kernel text window -> the image's own program headers (``llvm-nm``);
  * the self-check code space -> every ``*FAIL*`` constant the kernel sources
    define;
  * the four-bank frame -> ``k2_selftest.c`` (tag bases, FCSR word, helper
    offsets), ``include/asm/ptrace.h`` (the layout assertions) and
    ``spec/SimRISC-00``'s ``ra0–ra63`` for the bank width.

The only image is

  trap  ``CONFIG_DADAO_K2_TRAP_SELFTEST=y``: P1 (registered CFXMEM, resumed) and
        P3 (unregistered CFXMEM, named termination)              -> rc = supv+CFXMEM

The gate runs the K0/K1 closure gates as subprocesses for R (their own counts are
parsed out of their output, never restated here).

``--selfcheck`` mutates the captured runs / the captured ``.config`` and shows
that *every* group flips.  ``--inject`` corrupts the kernel source, rebuilds,
asserts the named groups go red, restores with ``cp`` + md5 and proves the image
is green again — one path per capability, plus one path per way of breaking the
four-bank frame (missing capture on either entry, missing RA/RF restore,
off-by-one slot).

Exit status: 0 = every check passed; 1 = at least one FAIL; 2 = an input could
not be derived (spec / contract / image / build tree missing).
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import os
import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from kernel.tools.linux import config_pins                    # noqa: E402  (pins)
from kernel.tests.unit.linux import check_k1 as k1gate          # noqa: E402  (BootROM image)
from kernel.tests.unit.linux import k1_boot_probe as k1boot     # noqa: E402  (symbols/ELF)
from kernel.tests.unit.linux import k2_trap_probe as k2trap     # noqa: E402  (§7.1 parsers)
from kernel.tools.linux import make_defconfig as defconfig  # noqa: E402  (config slice)
from kernel.tools.linux import paths as linux_paths        # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0          # noqa: E402  (contract, ROM)

PROFILE = k1gate.PROFILE

TIMEOUT_QEMU = int(os.environ.get("K2G_QEMU_TIMEOUT", "180"))
TIMEOUT_BUILD = int(os.environ.get("K2G_BUILD_TIMEOUT", "3600"))
TIMEOUT_REGRESS = int(os.environ.get("K2G_REGRESS_TIMEOUT", "2400"))
JOBS = os.environ.get("JOBS", "32")

SCRATCH = (Path(os.environ.get("K2G_TMP")
                or os.environ.get("DADAO_TMP")
                or "/tmp/opencode/m14-linux-009") / "check-linux-k2")

#: Every image pins every milestone symbol, so the shared build tree cannot leak
#: one image's configuration into another.  The K2 image used to be "whatever
#: `make defconfig` says"; since m14-linux-016 the delivered default image is the
#: K4 one (no stop inside `setup_arch()`) and the K2 milestone image is the slice
#: below — same image, pinned instead of inherited.  `CONFIG_PINS` is the
#: complete set for the K2 image (enforced by `make check-config-pins`, ISS-470);
#: `IMAGE_PINS` holds the per-image overrides only.
CONFIG_PINS = {
    "CONFIG_DADAO_MEMRAS_SELFTEST": "n",
    "CONFIG_DADAO_K1_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_EARLY_STOP": "y",
    "CONFIG_DADAO_K2_TIME_STOP": "n",
    "CONFIG_DADAO_K2_TIME_CASE": "n",
    "CONFIG_DADAO_K2_IRQ_TEST": "n",
    "CONFIG_DADAO_K2_TRAP_SELFTEST": "y",
    "CONFIG_DADAO_K2_SELFTEST_REENTRY": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXTRAP": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXESC": "n",
    "CONFIG_DADAO_K2_SELFTEST_UNKNOWN": "n",
    # m14-linux-017/019: the stack-growth probe is an int too; pin it
    # so no image inherits another gate's case (F30 class, twice seen).
    "CONFIG_DADAO_K4_STACK_SELFTEST": "0",
    # m14-linux-018: the copy-on-write probe is an int with no `depends on`,
    # so it has no "unset" spelling: pin the concrete 0.
    "CONFIG_DADAO_K4_COW_SELFTEST": "0",
    "CONFIG_DADAO_K4_SELFTEST": "n",
    "CONFIG_DADAO_K4_SWITCH_SELFTEST": "n",
    # m14-linux-020: the kernel-thread probe is an image of its own; pin it
    # off so the shared build tree cannot hand this image that symbol.
    "CONFIG_DADAO_K4_KTHREAD_SELFTEST": "n",
    # m14-linux-023: the user-syscall probe image; pin it off so no other
    # image inherits it from the shared build tree.
    "CONFIG_DADAO_K5_SYSCALL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLONE_SELFTEST": "n",
    "CONFIG_DADAO_K5_FUTEX_SELFTEST": "n",
    "CONFIG_DADAO_M45_ENTRY_SELFTEST": "n",
    "CONFIG_DADAO_K5_SIGNAL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLOCK_SELFTEST": "n",
    "CONFIG_DADAO_K5_PAGESZ_SELFTEST": "n",
}

#: Per-image overrides (every key is also in CONFIG_PINS).  `k2` names the base
#: image for the expectation table below (an empty override = "no change");
#: `trap` stops at the early K2 boundary (no milestone probe may leak in from
#: whichever image configured the shared build tree last);
#: `irq` keeps the time boundary and adds the mask-knob self-test.
#: The single image uses the base slice; the empty override names it for the
#: expectation table below (C5).
IMAGE_PINS = {"trap": {}}

IMAGES = {name: config_pins.config_lines(CONFIG_PINS, IMAGE_PINS.get(name))
          for name in ("trap",)}

#: The boundary symbols each image must carry in its own ``.config``.
IMAGE_CONFIG = {
    "trap": {"CONFIG_DADAO_K2_EARLY_STOP": "y",
             "CONFIG_DADAO_K2_TRAP_SELFTEST": "y"},
}

#: Symbols that must be absent from an image's ``.config`` (the neighbouring
#: milestone boundaries), asserted as "no ``CONFIG_X=`` line at all".
IMAGE_UNSET = {
    "trap": ("CONFIG_DADAO_K1_EARLY_STOP", "CONFIG_DADAO_K5_SYSCALL_SELFTEST"),
}

KERNEL_BUILD = "vmlinux"


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def md5(path: Path) -> str:
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def num(text, default: int = -1) -> int:
    """A contract value (int) or a printed ``0x...``/decimal token; -1 if absent."""
    if isinstance(text, int):
        return text
    try:
        return int(str(text), 0)
    except (TypeError, ValueError):
        return default


def ints(groups) -> list[int]:
    return [int(value, 0) for value in groups]


class Report:
    """``[PASS]/[FAIL] <id> <name> | 期望=... 实际=...`` plus live ``[STAT]``.

    ``<id>`` starts with the group letter (``B``/``E``/``T``/``M``/``S``/``X``/
    ``R``); the live per-group tally is what the gate prints at the end.
    """

    def __init__(self, quiet: bool = False) -> None:
        self.total = 0
        self.fails: list[str] = []
        self.groups: dict[str, list[int]] = {}
        self.quiet = quiet

    def check(self, cid: str, name: str, expected, actual) -> bool:
        self.total += 1
        ok = expected == actual
        tally = self.groups.setdefault(cid[0], [0, 0])
        tally[0] += 1
        if not ok:
            tally[1] += 1
            self.fails.append(f"{cid} {name}: 期望={expected} 实际={actual}")
        if not self.quiet:
            print(f"  [{'PASS' if ok else 'FAIL'}] {cid} {name} | "
                  f"期望={expected} 实际={actual}", flush=True)
        return ok

    def stat(self, text: str) -> None:
        if not self.quiet:
            print(f"  [STAT] {text}", flush=True)

    def summary(self) -> str:
        parts = []
        for group in "BETMSXRG":
            if group in self.groups:
                total, failed = self.groups[group]
                parts.append(f"{group} {total - failed}/{total}")
        return "  ".join(parts)


# ---------------------------------------------------------------------------
# derived expectation context
# ---------------------------------------------------------------------------

CFX_ALIASES = _REPO / "contracts" / "cfx-aliases.txt"


def cfxha(name: str) -> int:
    """`scalar <name> <ha> canonical` from the cfx alias projection."""
    for line in CFX_ALIASES.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^scalar\s+(\w+)\s+(\d+)\s+canonical$", line.strip())
        if m and m.group(1) == name:
            return int(m.group(2))
    raise SystemExit(f"check_k2: {CFX_ALIASES.name} has no scalar {name}")


def monitor_code(specs: dict, mode: str, cause: str) -> int:
    """``0xC0 | (mode << 4) | bit index`` — straight from §7.1."""
    low, _high = specs["ranges"]["monitor"]
    return low | (specs["modes"][mode] << 4) | specs["indices"][cause]


def kernel_selfcheck_codes() -> dict[str, int]:
    """Every boot-verdict constant the kernel sources define.

    The guest segment (0x01-0x7f) is the kernel's own verdicts; scanning *all*
    of them keeps a new check point from silently landing in the monitor
    segment (where §7.1 would read it as an abnormal exception) or colliding
    with an existing one.
    """
    pat = re.compile(r"^#define\s+((?:FAIL|K2_FAIL|DADAO_TRAP_BAD_POLICY)\w*)\s+"
                     r"(0x[0-9a-fA-F]+|\d+)\s*(?:/\*|$)", re.MULTILINE)
    files = ("arch/dadao/kernel/head.S", "arch/dadao/kernel/setup.c",
             "arch/dadao/mm/k1_pt.c", "arch/dadao/kernel/traps.c",
             "arch/dadao/include/asm/trap.h", "arch/dadao/kernel/time.c",
             "arch/dadao/kernel/irq.c", "arch/dadao/kernel/k2_irq_test.c")
    codes: dict[str, int] = {}
    for rel in files:
        path = linux_paths.linux_source_dir() / rel
        if not path.is_file():
            raise SystemExit(f"check_k2: {path} missing; "
                             f"run `make fetch apply-series`")
        for name, value in pat.findall(path.read_text(encoding="utf-8")):
            codes[f"{rel}:{name}"] = int(value, 0)
    return codes


def contract() -> dict:
    """Boot ABI + boot info projection (the kernel window and the RAM window)."""
    k0.load_contract()
    if not k0.ABI or not k0.BOOT_INFO:
        raise SystemExit("check_k2: the boot contract projection is empty")
    return {"abi": k0.ABI, "boot_info": k0.BOOT_INFO}


def derivations(snap: dict) -> dict:
    """Everything the checks compare against, derived from @snap's own image."""
    ctx = contract()
    abi = ctx["abi"]
    bi = ctx["boot_info"]
    specs = k2trap.spec_exit_segments()
    superpage = abi["superpage_size"]
    ram_size = num(bi["ram_size"]["value"])
    ram_base_va = num(bi["ram_base"]["value"])
    mapped = -(-ram_size // superpage)
    return {
        "specs": specs,
        "table": k2trap.spec_cause_table(),
        "codes": kernel_selfcheck_codes(),
        "entry_va": abi["entry_va"],
        "kernel_size": snap["kernel_size"],
        #: The first VA past the superpages the kernel maps (mm/k1_pt.c §2.2.1).
        "probe_va": ram_base_va + mapped * superpage,
        "cfxha_smon": cfxha("cfx_smon"),
    }


# ---------------------------------------------------------------------------
# build + boot
# ---------------------------------------------------------------------------

def build_dir() -> Path:
    return Path(linux_paths.linux_build_dir())


def kernel_path() -> Path:
    return build_dir() / KERNEL_BUILD


def config_image(image: str) -> int:
    """Configure @image's symbols (``make defconfig`` for the K2 image)."""
    if IMAGES[image] is None:
        cmd = [sys.executable, str(_REPO / "kernel" / "tools" / "linux" /
                                   "make_defconfig.py"), f"--jobs={JOBS}"]
        print(f"[INFO] configure {image} image (`make defconfig`)", flush=True)
        proc = subprocess.run(cmd, cwd=str(_REPO), capture_output=True,
                              text=True, timeout=TIMEOUT_BUILD)
        if proc.returncode != 0:
            print((proc.stdout or "")[-2000:], file=sys.stderr)
            print((proc.stderr or "")[-2000:], file=sys.stderr)
        return proc.returncode
    rc = defconfig.apply_config_lines(IMAGES[image])
    if rc != 0:
        print(f"check-linux-k2: FAIL: config slice for the {image} image rc={rc}",
              file=sys.stderr)
    return rc


def build_image(image: str) -> tuple[int, dict | None]:
    """Configure and build @image; returns (rc, snapshot of *this* image)."""
    rc = config_image(image)
    if rc != 0:
        return rc, None
    # Kbuild does not always re-evaluate an int Kconfig symbol used in #if;
    # touch the two files whose compiled case changes with the image.
    for rel in ("arch/dadao/kernel/irq.c", "arch/dadao/kernel/time.c"):
        (linux_paths.linux_source_dir() / rel).touch()
    cmd = [sys.executable, str(_REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
           f"--jobs={JOBS}", "--skip-code-range"]
    print(f"[INFO] build {image} image (JOBS={JOBS})", flush=True)
    proc = subprocess.run(cmd, cwd=str(_REPO), capture_output=True, text=True,
                          timeout=TIMEOUT_BUILD)
    if proc.returncode != 0:
        print((proc.stdout or "")[-2000:], file=sys.stderr)
        print((proc.stderr or "")[-2000:], file=sys.stderr)
        return proc.returncode, None
    kernel = kernel_path()
    # The build tree is shared and every image overwrites it, so the .config, the
    # symbol table and the image size belong to *this* image: snapshot them here.
    ctx = contract()
    snap = {
        "config": (build_dir() / ".config").read_text(encoding="utf-8"),
        "syms": k1boot.symbols(kernel),
        "kernel": kernel,
        "kernel_size": k1boot.kernel_size_from_elf(kernel,
                                                   ctx["abi"]["entry_va"]),
    }
    return 0, snap


def firmware() -> str:
    """Assemble power + hmon + smon into one Vast BootROM (scratch)."""
    if not contract()["abi"]:
        raise SystemExit("check_k2: the boot contract projection is empty")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    return k0.build_firmware(str(SCRATCH / "bootrom"), name="bootrom_k0_k2.bin")


def boot(tag: str, rom: str, qemu: str) -> tuple[int, str, list[str]]:
    """Boot the current image under Vast; returns (guest rc, console, argv)."""
    kernel = kernel_path()
    if not kernel.is_file():
        raise SystemExit(f"check_k2: {kernel} missing; run `make linux-vmlinux`")
    log = SCRATCH / "log" / f"{tag}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [qemu,
           "-machine", f"kaiwu-vast,bootrom-image={rom}",
           "-nographic",
           "-semihosting-config", "enable=on,target=native",
           "-kernel", str(kernel)]
    proc = subprocess.Popen(cmd, cwd=str(_REPO), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    try:
        out, err = proc.communicate(timeout=TIMEOUT_QEMU)
        rc = proc.returncode & 0xFF
    except subprocess.TimeoutExpired:
        # A run that never returns is an observation: keep what it printed and
        # report 124, exactly like the other Linux gates.
        proc.kill()
        out, err = proc.communicate()
        rc = 124
    text = err or out
    log.write_text(text, encoding="utf-8")
    return rc, text, cmd


# ---------------------------------------------------------------------------
# B: the image under test is the K2 image the gate asked for
# ---------------------------------------------------------------------------

def check_build(rep: Report, image: str, rc_build: int, snap: dict,
                cmd: list[str], text: str, terminating: bool = False) -> None:
    cfg = snap["config"].splitlines()
    for symbol, value in IMAGE_CONFIG[image].items():
        line = f"{symbol}={value}"
        rep.check("B1", f"{image} 镜像配置：{line}", line,
                  next((ln for ln in cfg if ln.startswith(symbol + "=")),
                       "<unset>"))
    for symbol in IMAGE_UNSET[image]:
        rep.check("B1", f"{image} 镜像配置：{symbol} 未设", [],
                  [ln for ln in cfg if ln.startswith(symbol + "=")])
    rep.check("B2", f"{image} 增量构建 rc", 0, rc_build)
    rep.check("B3", "命令行无 -d/-D（不用逐指令日志）", True,
              "-d" not in cmd and "-D" not in cmd)
    rep.check("B4", "输出无 panic/oops/BUG/Call Trace", [],
              [ln for ln in text.splitlines()
               if re.search(r"(Kernel panic|\bpanic\b|\bOops\b|^BUG:|Call Trace)",
                            ln)])
    if not terminating:
        # The trap image is *supposed* to end in the named termination E judges;
        # the plain images must not take any exception at all.
        rep.check("B5", "输出无具名异常终止（dadao: 行）", [],
                  [ln for ln in text.splitlines() if ln.startswith("dadao: ")])
        rep.check("B6", "输出无自检失败行（K2 fail: 行）", [],
                  [ln for ln in text.splitlines() if ln.startswith("K2 fail: ")])
    rep.stat(f"{image}: kernel={snap['kernel'].name} "
             f"{snap['kernel'].stat().st_size} B kernel_size="
             f"{hex(snap['kernel_size'])}")


def check_ras_paths(rep: Report) -> None:
    """RASOF/RASUF: one supv die branch, both user-mode SIGSEGV/MAPERR.

    The two causes are fatal in kernel context (an overflow and an underflow
    both leave the kernel call chain unrecoverable) and both become
    SIGSEGV/SEGV_MAPERR in user context.  Tested statically because a second
    fatal runtime case cannot share the RA0 image's single RASOF end phase.
    """
    traps = _source("arch/dadao/kernel/traps.c")
    rep.check("RAS", "supv RASOF/RASUF 命名在同一 dadao_die 路径", True,
              re.search(r"Everything left is fatal.*?including RASOF/RASUF.*?"
                        r"dadao_die\(regs, raw_cause, info\);", traps, re.S)
              is not None
              and "if (cause == DADAO_CAUSE_RASOF" not in traps)
    rep.check("RAS", "用户态 RASOF 映射 SIGSEGV/SEGV_MAPERR", True,
              re.search(r"case DADAO_CAUSE_RASOF:[^}]*sig = SIGSEGV;"
                        r"[^}]*code = SEGV_MAPERR;", traps, re.S) is not None)
    rep.check("RAS", "用户态 RASUF 映射 SIGSEGV/SEGV_MAPERR", True,
              re.search(r"case DADAO_CAUSE_RASUF:[^}]*sig = SIGSEGV;"
                        r"[^}]*code = SEGV_MAPERR;", traps, re.S) is not None)


def check_exception(rep: Report, rc: int, text: str, d: dict) -> None:
    specs = d["specs"]
    # The fault at probe_va is a data read of a VA with L1 P = 0 / SP = 0:
    # sync cause PTWFAULT (1<<15) and detail MISSDGP in cfx_ptw cg8 rc4
    # (contract-see §6.1.1).
    bit = k2trap.contract_ptw_detail_bit("MISSDGP")
    cause_id = 1 << 15
    cause_name = "PTWFAULT"
    low, high = d["entry_va"], d["entry_va"] + d["kernel_size"]

    m = re.search(r"^K2 selftest: probe_va=(\S+) ", text, re.MULTILINE)
    probe_va = m.group(1) if m else None
    rep.check("E1", "自检报告 probe_va == 契约派生的首个 RAM 外超页",
              hex(d["probe_va"]), probe_va)

    rows = k2trap.hits(text, "probe")
    first = rows[0] if rows else None
    rep.check("E2", "预先声明的 PTWFAULT 命中 1 次", 1,
              first["hit"] if first else "<missing>")
    rep.check("E3", "命中行的原因名 == spec/DADAO-12 §4.1 的表名", cause_name,
              first["cause"] if first else "<missing>")
    rep.check("E4", "命中行的 info == probe_va", probe_va,
              first["info"] if first else "<missing>")
    ip = num(first["ip"]) if first else 0
    rep.check("E5", "命中行的 ip 在内核镜像内（[entry, entry+size)）", True,
              bool(first) and low <= ip < high)

    line = k2trap.probe_lines(text).get("P1", "")
    tokens = {tok.split("=")[0]: tok.split("=")[1]
              for tok in line.split() if "=" in tok}
    rep.check("E6", "P1 故障被分类后按 +4 续跑（resumed=yes）", "yes",
              tokens.get("resumed", "<missing>"))
    rep.check("E7", "P1 续跑后的代码确实执行（标记非 0）", True,
              num(tokens.get("marker"), 0) != 0)

    die = k2trap.die_line(text)
    want = k2trap.ptw_monitor_code(specs, "supv")
    rep.check("E8", "本镜像内（无 mm 子系统）未声明的页故障：退出码 == monitor 段 supv+0xF（PTWFAULT，§7.1）；替代判据 = check-linux-k5 S/G 组", hex(want),
              hex(rc))
    rep.check("E9", "未声明：终止行的原因名", cause_name,
              die["cause"] if die else "<missing>")
    rep.check("E10", "未声明：终止行的原因编号 == 1<<位号", hex(cause_id),
              die["id"] if die else "<missing>")
    rep.check("E11", "未声明：终止行的 info == probe_va", probe_va,
              die["info"] if die else "<missing>")
    die_ip = num(die["ip"]) if die else 0
    rep.check("E12", "未声明：终止行的 ip 在内核镜像内", True,
              bool(die) and low <= die_ip < high)

    fatal = k2trap.fatal_lines(text)
    rep.check("E13", "不递归：终止行总数 == 1", 1, len(fatal))
    rep.check("E14", "不递归：无 recursive supv exception 行", [],
              [ln for ln in fatal if "recursive" in ln])
    rep.check("E15", "未续跑：无 P3 FAIL 行", [],
              re.findall(r"^K2 probe P3: FAIL.*$", text, re.MULTILINE))


# ---------------------------------------------------------------------------
# G: the four-bank frame (rd/rb/ra/rf) on both entries (m14-linux-022)
# ---------------------------------------------------------------------------
# spec/SimRISC-00 §2.4 requires an exception entry *and* exit to leave
# ra0-ra63 unchanged while the handler is free to use call/ret — the handler's
# pushes overwrite the contents of the entries it pushes, so only a save+restore
# of the whole bank satisfies it.  §2.3 gives rf0 (FCSR) a write port that
# accepts [33:32] and [4:0] only.  The fact is measured from inside the
# kernel by its own cases: k2_selftest.c's P12 (synchronous, four passes
# A/B/A/B).  This group judges its prints.  Everything it compares against is parsed live: the tag bases,
# FCSR word and helper offsets out of those two sources, the per-bank register
# count out of spec/SimRISC-00's `ra0–ra63`, and the frame layout out of the
# entry banner the kernel itself prints.

SRC_SELFTEST = "arch/dadao/kernel/k2_selftest.c"
SRC_PTRACE = "arch/dadao/include/asm/ptrace.h"


def _source(rel: str) -> str:
    return (linux_paths.linux_source_dir() / rel).read_text(encoding="utf-8")


def _src_define(rel: str, name: str) -> int:
    m = re.search(rf"^#define\s+{name}\s+(0x[0-9a-fA-F]+|\d+)(?:ULL|UL|L|U)?\b",
                  _source(rel), re.MULTILINE)
    if not m:
        raise SystemExit(f"check_k2: {rel} has no #define {name}")
    return int(m.group(1), 0)


def _src_int(pattern: str, rel: str, what: str) -> int:
    m = re.search(pattern, _source(rel), re.MULTILINE)
    if not m:
        raise SystemExit(f"check_k2: {rel} has no {what}")
    return int(m.group(1), 0)


def bank_registers() -> int:
    """Registers per bank, from spec/SimRISC-00's `ra0–ra63` (0..63)."""
    text = (_REPO / "spec" / "SimRISC-00-指令系统设计.md").read_text(
        encoding="utf-8")
    m = re.search(r"全部 ra0[–-]ra(\d+) 寄存器", text)
    if not m:
        raise SystemExit("check_k2: spec/SimRISC-00 has no ra0–raN range")
    return int(m.group(1)) + 1


def _tokens(line: str) -> dict:
    return {tok.split("=")[0]: tok.split("=")[1]
            for tok in line.split() if "=" in tok}


def _p12_rows(text: str) -> tuple[list[dict], list[dict]]:
    """P12 pass rows and mismatch-detail rows, in print order."""
    rows, details = [], []
    for line in text.splitlines():
        m = re.match(r"^K2 probe P12: (.*)$", line, re.MULTILINE)
        if not m:
            continue
        row = _tokens(m.group(1))
        if "frame_first" in row or "after_first" in row:
            details.append(row)
        elif "pass" in row:
            rows.append(row)
    return rows, details


def _ra0_decode(word: int) -> tuple[int, int]:
    """(RACNT, MRPTR) out of the ra0 metadata word (spec/SimRISC-00 §2.4)."""
    return (word >> 48) & 0x3f, word & 0x0000FFFFFFFFFFFF


def check_four_banks_sync(rep: Report, text: str, d: dict) -> None:
    tags = _src_define(SRC_SELFTEST, "K2_P12_TAGS")
    passes = _src_define(SRC_SELFTEST, "K2_P12_PASSES")
    tag_base = _src_define(SRC_SELFTEST, "K2_P12_TAG_BASE")
    sentinel = _src_define(SRC_SELFTEST, "K2_P12_RF_SENTINEL")
    call_arg = _src_int(r"k2_p12_helper\((0x[0-9a-fA-F]+)\)", SRC_SELFTEST,
                        "k2_p12_helper(...) call")
    call_add = _src_int(r"return v \+ (0x[0-9a-fA-F]+);", SRC_SELFTEST,
                        "k2_p12_helper() body")
    regs = bank_registers()

    rows, details = _p12_rows(text)
    rep.check("G1", "同步：P12 轮数 == k2_selftest.c 的 K2_P12_PASSES",
              list(range(passes)), [int(r.get("pass", -1)) for r in rows])
    rep.check("G2", "同步：无任何帧差异明细行（入口/出口零 mismatch）", [],
              [f"{k}={v}" for row in details for k, v in row.items()
               if k.endswith("_first")])
    for row in rows:
        p = row.get("pass", "?")
        rep.check("G3", f"同步 pass={p}：入口捕获 RA/RF（frame_mm）", "0",
                  row.get("frame_mm", "<missing>"))
        rep.check("G4", f"同步 pass={p}：handler call/ret 后出口恢复（after_mm）",
                  "0", row.get("after_mm", "<missing>"))
        rep.check("G5", f"同步 pass={p}：自检自身还原驱动 RAS（restore_mm）", "0",
                  row.get("restore_mm", "<missing>"))
        racnt, mrptr = _ra0_decode(num(row.get("ra0"), 0))
        rep.check("G6", f"同步 pass={p}：特征值落在 RAS 未定义区"
                  f"（0 < RACNT <= {regs - tags}）", True,
                  0 < racnt <= regs - tags)
        rep.check("G7", f"同步 pass={p}：ra0 == RACNT<<48 | MRPTR(0)", 0, mrptr)
        rep.check("G7", f"同步 pass={p}：ra0 的 RACNT == 报告的 racnt",
                  int(row.get("racnt", -1)), racnt)
        want = tag_base + (int(row.get("pass", 0)) << 12)
        rep.check("G8", f"同步 pass={p}：特征值真的进了 RA 组（ra1 == tag0）",
                  hex(want), row.get("ra1", "<missing>"))
        rep.check("G8", f"同步 pass={p}：特征值真的进了 RF 组（rf1 == tag0）",
                  hex(want), row.get("rf1", "<missing>"))
        rep.check("G8", f"同步 pass={p}：tag0 == TAG_BASE + pass<<12",
                  hex(want), row.get("tag0", "<missing>"))
        rf0 = num(row.get("rf0"), 0)
        rep.check("G9", f"同步 pass={p}：rf0[33:32] == 写入的舍入模式"
                  "（spec §2.3 写口掩码）", int(row.get("pass", 0)) & 3,
                  (rf0 >> 32) & 3)
        rep.check("G10", f"同步 pass={p}：handler 内 call/ret 真的执行并有返回值",
                  hex(call_arg + call_add), row.get("call", "<missing>"))
        # The handler writes rf32: that write is what makes the "missing RF
        # restore" half reachable (a handler that never touched the FP bank
        # would leave nothing for the restore to undo).
        rep.check("G10", f"同步 pass={p}：handler 写过 FP 组（rf32 = 哨兵）",
                  hex(sentinel + int(row.get("pass", 0))),
                  row.get("sent", "<missing>"))

    # The frame the stub reports covers four banks; its size follows from the
    # bank count and the per-bank register count.  Since m14-linux-046 (user
    # ruling 2026-11-20) there is no word outside the banks: `status` owns the
    # rd[0] slot and `ip` the rb[0] slot, so the frame is exactly 4 x 64 x 8.
    m = re.search(r"^K2 trap: entry=\S+ frame=\S+ frame_bytes=(\d+) "
                  r"banks=(\S+) ", text, re.MULTILINE)
    fields = m.group(2).split(",") if m else []
    rep.check("G11", "帧覆盖四组寄存器（rd,rb,ra,rf）",
              ["rd", "rb", "ra", "rf"], fields)
    rep.check("G11", "frame_bytes == 组数×寄存器数×8（ip/status 在组内）",
              len(fields) * regs * 8, int(m.group(1)) if m else -1)

    # The layout assertions are compile-time (ptrace.h); a stub that cannot see
    # them must not pass this group either.
    asserts = re.findall(r"_Static_assert\((.*?),\s*\n?\s*\"", _source(SRC_PTRACE),
                         re.DOTALL)
    rep.check("G12", "ptrace.h 带编译期布局断言（>=4 条）", True, len(asserts) >= 4)
    # What those assertions have to pin is the ruling's layout: four 64-slot
    # banks with `status` at rd[0] (= 0) and `ip` at rb[0] (= 512), then ra at
    # 1024 and rf at 1536 -- the offsets the signal frame writes and the asm
    # offsets are derived from.
    pinned = ("status)==0", "ip)==512", "ra)==1024", "rf)==1536")
    squeezed = [a.replace(" ", "").replace("\n", "").replace("\t", "")
                for a in asserts]
    rep.check("G12", "ptrace.h 断言钉住裁定的帧偏移（status 0 / ip 512 / "
              "ra 1024 / rf 1536）", [],
              [needle for needle in pinned
               if not any(needle in a for a in squeezed)])


# ---------------------------------------------------------------------------
# S: the end-to-end stage order (reused assertion 原①)
# ---------------------------------------------------------------------------

#: One anchor per stage.  power/hmon/smon run before the kernel prints anything,
#: so they are evidenced by the firmware image (S1) and by the kernel's handover
def check_exit_trap(rep: Report, rc: int, text: str, d: dict) -> None:
    """The abnormal termination's code, and the four branches the kernel predicts."""
    specs = d["specs"]
    ranges = specs["ranges"]
    guest_low, guest_high = ranges["guest"]
    monitor_low, monitor_high = ranges["monitor"]
    other_low, _other_high = ranges["other"]

    # PTWFAULT has no row in §7.1's 11-item index table; its low nibble is 0xF
    # (spec/Kaiwu §7.1 "PTW 故障" note).
    want = k2trap.ptw_monitor_code(specs, "supv")
    rep.check("X6", "异常终止 rc == 0xC0|supv<<4|0xF（PTWFAULT）", hex(want),
              hex(rc))
    rep.check("X7", "异常终止 rc 落 monitor 段且不落 guest 段", True,
              monitor_low <= rc <= monitor_high
              and not (guest_low <= rc <= guest_high))

    m = re.search(r"^K2 probe P7: exit-code (.*)$", text, re.MULTILINE)
    predicted = {}
    if m:
        predicted = {tok.split("=")[0]: tok.split("=")[1]
                     for tok in m.group(1).split() if "=" in tok}
    other = hex(other_low | d["cfxha_smon"])          # 0x80 | cfxHA(cfx_smon)
    want_pred = {
        "trap": other,
        "esc": other,
        "cfxmem": hex(monitor_code(specs, "supv", "CFXMEM")),
        "illi": hex(monitor_code(specs, "supv", "ILLI")),
    }
    rep.check("X8", "内核自报的四段退出码 == spec 派生（trap/esc/CFXMEM/ILLI）",
              want_pred, predicted)
    rep.check("X9", "自报的 CFXMEM/ILLI 不落 guest 段（与自检点可区分）", True,
              bool(predicted) and all(num(predicted.get(key), 0) > guest_high
                                      for key in ("cfxmem", "illi")))


# ---------------------------------------------------------------------------
# R: no regression (K0 / K1 closure gates)
# ---------------------------------------------------------------------------

def run_closure_gate(script: str, tag: str) -> tuple[int, str]:
    """Run another Linux closure gate as a subprocess and return (rc, output)."""
    env = dict(os.environ, JOBS=str(JOBS),
               K0_TMP=str(SCRATCH / f"regress-k0-{tag}"),
               K1_TMP=str(SCRATCH / f"regress-k1-{tag}"))
    cmd = [sys.executable, str(_REPO / "kernel" / "tests" / "unit" / "linux" / script)]
    try:
        proc = subprocess.run(cmd, cwd=str(_REPO), capture_output=True,
                              text=True, timeout=TIMEOUT_REGRESS, env=env)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        return 124, (exc.stdout or "") + (exc.stderr or "")


def check_regression(rep: Report, k0_result=None, k1_result=None) -> None:
    """R: the two earlier closure gates still pass (their own counts, parsed)."""
    if k0_result is None:
        print("[INFO] R: 运行 check-linux-k0", flush=True)
        k0_result = run_closure_gate("check_k0.py", "k0")
    if k1_result is None:
        print("[INFO] R: 运行 check-linux-k1", flush=True)
        k1_result = run_closure_gate("check_k1.py", "k1")

    rc, out = k0_result
    m = re.search(r"^(\d+)/(\d+) 项通过", out, re.MULTILINE)
    rep.check("R1", "check-linux-k0 rc", 0, rc)
    rep.check("R2", "check-linux-k0 计数（现场解析：通过 == 总数）", True,
              bool(m) and int(m.group(1)) == int(m.group(2))
              and int(m.group(2)) > 0)
    rep.stat(f"check-linux-k0: rc={rc} {m.group(0) if m else '<无计数行>'}")

    rc, out = k1_result
    m = re.search(r"^check-linux-k1: PASS \((\d+)/(\d+)\)", out, re.MULTILINE)
    rep.check("R3", "check-linux-k1 rc", 0, rc)
    rep.check("R4", "check-linux-k1 计数（现场解析：通过 == 总数）", True,
              bool(m) and int(m.group(1)) == int(m.group(2))
              and int(m.group(2)) > 0)
    rep.stat(f"check-linux-k1: rc={rc} {m.group(0) if m else '<无计数行>'}")


# ---------------------------------------------------------------------------
# per-image check bundles
# ---------------------------------------------------------------------------

def check_trap_image(rep: Report, rc: int, text: str, cmd: list[str], snap: dict,
                     rc_build: int, d: dict) -> None:
    check_build(rep, "trap", rc_build, snap, cmd, text, terminating=True)
    check_exception(rep, rc, text, d)
    check_four_banks_sync(rep, text, d)
    check_ras_paths(rep)
    check_exit_trap(rep, rc, text, d)


BUNDLES = {"trap": check_trap_image}


def judge(rep: Report, result: dict) -> None:
    """Run every image's bundle on the captured runs (the judging half)."""
    for image in IMAGES:
        rc, text, cmd = result["runs"][image]
        BUNDLES[image](rep, rc, text, cmd, result["snaps"][image],
                       result["builds"][image], result["derivs"][image])


# ---------------------------------------------------------------------------
# the gate
# ---------------------------------------------------------------------------

def gate(rep: Report, qemu: str, regress: bool = True) -> dict:
    """Build and boot the trap image, judge it, then run the R sub-gates."""
    rom = firmware()
    print(f"k2 gate: bootrom={Path(rom).name} qemu={Path(qemu).name} "
          f"md5={md5(Path(qemu))[:8]}", flush=True)
    result = {"runs": {}, "snaps": {}, "builds": {}, "derivs": {}, "rom": rom}
    for image in IMAGES:
        rc_build, snap = build_image(image)
        result["builds"][image] = rc_build
        rep.check("B0", f"{image} 镜像可构建", 0, rc_build)
        if snap is None:
            raise SystemExit(f"check_k2: build {image} rc={rc_build}")
        result["snaps"][image] = snap
        result["derivs"][image] = derivations(snap)
        result["runs"][image] = boot(image, rom, qemu)
        rc, text, _cmd = result["runs"][image]
        print(f"---- guest output ({image}, rc={hex(rc)}) ----", flush=True)
        print(text.strip(), flush=True)
        print("-----------------------------------------------", flush=True)

    judge(rep, result)
    if regress:
        check_regression(rep)
    return result


# ---------------------------------------------------------------------------
# --selfcheck: every group must be able to fail
# ---------------------------------------------------------------------------

def run_selfcheck(qemu: str) -> int:
    """Mutate the captured trap run and show every remaining group flips."""
    result = gate(Report(quiet=True), qemu, regress=False)
    runs, snaps, derivs = result["runs"], result["snaps"], result["derivs"]
    trc, ttext, tcmd = runs["trap"]

    base = Report(quiet=True)
    with contextlib.redirect_stdout(io.StringIO()):
        judge(base, result)
    print(f"  [{'PASS' if not base.fails else 'FAIL'}] selfcheck 基准镜像全绿 | "
          f"期望=0 失败 实际={len(base.fails)} 失败", flush=True)

    flipped: dict[str, bool] = {}

    def flip(group: str, label: str, fn) -> None:
        rep = Report(quiet=True)
        with contextlib.redirect_stdout(io.StringIO()):
            fn(rep)
        red = [msg for msg in rep.fails if msg.startswith(group)]
        print(f"  [{'PASS' if red else 'FAIL'}] selfcheck {label} | "
              f"期望={group} FAIL 实际={red[0] if red else '未翻转'}",
              flush=True)
        flipped[group] = flipped.get(group, True) and bool(red)

    # B: the captured .config loses the early-stop boundary.
    broken_cfg = (snaps["trap"]["config"].replace(
        "CONFIG_DADAO_K2_EARLY_STOP=y",
        "# CONFIG_DADAO_K2_EARLY_STOP is not set")
        + "CONFIG_DADAO_K1_EARLY_STOP=y\n")
    flip("B", "B 配置被改", lambda rep: check_build(
        rep, "trap", 1, dict(snaps["trap"], config=broken_cfg), tcmd, ttext,
        terminating=True))

    # E: the resume disappears / the termination code moves into the guest segment.
    flip("E", "E 未续跑", lambda rep: check_exception(
        rep, trc, ttext.replace("hits=1 resumed=yes marker=0x5031",
                                "hits=1 resumed=no marker=0x0"), derivs["trap"]))
    flip("E", "E 终止码进 guest 段", lambda rep: check_exception(
        rep, 0x61, ttext, derivs["trap"]))

    # G: a frame mismatch in the synchronous stub (m14-linux-022).
    flip("G", "G 同步帧差异", lambda rep: check_four_banks_sync(
        rep, ttext.replace("frame_mm=0", "frame_mm=1", 1), derivs["trap"]))

    # X: the predicted monitor code lands in guest / a code enters monitor.
    flip("X", "X 自报码落 guest 段", lambda rep: check_exit_trap(
        rep, trc, ttext.replace("cfxmem=0xe1", "cfxmem=0x61"), derivs["trap"]))
    saved = kernel_selfcheck_codes
    try:
        kernel_selfcheck_codes = lambda: {
            **derivs["trap"]["codes"], "arch/dadao/kernel/head.S:FAIL_X": 0xE1}
        flip("X", "X 自检码进 monitor 段", lambda rep: check_exit_trap(
            rep, trc, ttext, {**derivs["trap"],
                              "codes": kernel_selfcheck_codes()}))
    finally:
        kernel_selfcheck_codes = saved

    # R: a synthetic failing sub-gate result.
    flip("R", "R k0 失败", lambda rep: check_regression(
        rep, k0_result=(1, "118/119 项通过\n"),
        k1_result=(0, "check-linux-k1: PASS (10/10)\n")))

    groups = [group for group in "BEXGR" if flipped.get(group)]
    missing = [group for group in "BEXGR" if not flipped.get(group)]
    print(f"check-k2 selfcheck: {'PASS' if not missing else 'FAIL'} "
          f"({len(groups)}/5 组可翻转；未翻转 {missing})")
    return 0 if not missing and not base.fails else 1


# ---------------------------------------------------------------------------
# --inject: real corruptions, rebuilt and restored (cp + md5)
# ---------------------------------------------------------------------------

TRAPS_C = "arch/dadao/kernel/traps.c"

def _ras_state(text: str) -> str:
    """What the injected RA corruption looked like, for the PASS/FAIL line."""
    m = re.search(r"cause=(RAS(U|O)F)\(0x[0-9a-f]+\)", text)
    if m:
        return f"{m.group(1)} 具名终止"
    if re.search(r"^K2 probe P12: pass=\d+ frame_first=", text, re.MULTILINE):
        return "P12 frame_first= 行"
    return "无（RA 损坏未被发现）"


def _in_guest(code: int, d: dict) -> str:
    low, high = d["specs"]["ranges"]["guest"]
    return hex(code) if low <= code <= high else f"{hex(code)} 越界"


#: name -> (image, relative source, exact text, replacement, groups that must go
#:          red, verdict(rc, text, derivs) -> [(label, ok, expected, actual)])
INJECTIONS = {
    # ④ The monitor segment's base moves into the guest segment: an unrecoverable
    #    CFXMEM becomes indistinguishable from a self-check point in `$?`.
    "die-code-guest": (
        "trap", TRAPS_C,
        "#define DADAO_EXIT_MONITOR(mode, index) \\\n"
        "\t(0xc0UL | (((mode) & 0x3) << 4) | ((index) & 0xf))\n",
        "#define DADAO_EXIT_MONITOR(mode, index) \\\n"
        "\t(0x40UL | (((mode) & 0x3) << 4) | ((index) & 0xf))\n",
        ("E", "X"),
        lambda rc, text, d: [
            ("终止码落 guest 段（不再是 monitor 段）",
             d["specs"]["ranges"]["guest"][0] <= rc
             <= d["specs"]["ranges"]["guest"][1],
             f"{hex(d['specs']['ranges']['guest'][0])}-"
             f"{hex(d['specs']['ranges']['guest'][1])}", _in_guest(rc, d)),
            ("P7 自报的 CFXMEM 码也进了 guest 段",
             bool(re.search(r"cfxmem=0x[0-7][0-9a-f]?\b", text)),
             "P7 cfxmem ∈ 0x00-0x7f",
             re.search(r"cfxmem=\S+", text).group(0)
             if re.search(r"cfxmem=\S+", text) else "<missing>"),
        ],
    ),
    # ⑤-⑧ m14-linux-022: the four-bank frame.  The RA/RF banks are what a
    #    handler's own call/ret corrupts, so each of the four ways to get them
    #    wrong (capture, restore, and the frame offset that addresses them) has
    #    to show up in the G group's print.  The injected text is the block
    #    transfer itself, not the test: the test keeps asking the same question.
    "no-ra-save": (
        "trap", "arch/dadao/include/asm/entry.h",
        "\tst.o\tra0, [rb3, PT_RA_BASE]\t\t/* ra0 = {RACNT, MRPTR} alone */\n"
        "\tset.rd\trd4, PT_RA_BASE + 8\t\t/* ra1..ra63: exactly 63 */\n"
        "\tstm.o\t{ra1:ra63}, [rb3, rd4]\n"
        "\trd2ra\tra0, rd0, 1\t\t\t/* kernel RAS empty: RACNT=MRPTR=0 */\n",
        "\t/* injected: the RA bank is not captured */\n"
        "\trd2ra\tra0, rd0, 1\t\t\t/* kernel RAS empty: RACNT=MRPTR=0 */\n",
        ("G",),
        lambda rc, text, d: [
            # Any exception before P12 already exposes it: the stale frame is
            # restored on the way out and the next `ret` underflows/overflows.
            ("入口漏存 ra：P12 报帧差异，或更早的异常即因 RAS 被破坏而具名终止",
             bool(re.search(r"^K2 probe P12: pass=\d+ frame_first=", text,
                            re.MULTILINE))
             or (rc != 0 and bool(re.search(r"cause=RAS(U|O)F\(", text))),
             "P12 frame_first= 行 或 RASUF/RASOF 具名终止",
             _ras_state(text)),
        ],
    ),
    "no-rf-save": (
        "trap", "arch/dadao/include/asm/entry.h",
        "\tset.rd\trd4, PT_RF_BASE\n"
        "\tstm.o\t{rf0:rf62}, [rb3, rd4]\n"
        "\tset.rd\trd4, PT_RF_LAST\n"
        "\tstm.o\t{rf63:rf63}, [rb3, rd4]\n",
        "\t/* injected: the RF bank is not captured */\n",
        ("G",),
        lambda rc, text, d: [
            ("入口漏存 rf：帧差异落在 RF 组（下标 >= 64）",
             bool(re.search(r"^K2 probe P12: pass=\d+ frame_first=(6[4-9]|[7-9]\d|1[0-2]\d)\b",
                            text, re.MULTILINE)),
             "frame_first >= 64（RF 组）",
             (re.search(r"frame_first=(\d+)", text).group(1)
              if re.search(r"frame_first=(\d+)", text) else "无")),
        ],
    ),
    # The reachable counter-example for the *RF* half of the restore: the P12
    # handler writes rf32, so a missing RF restore must leave that sentinel in
    # the interrupted context (a handler that never touched the FP bank would
    # give this injection nothing to observe).
    "no-rf-restore": (
        "trap", "arch/dadao/include/asm/entry.h",
        "\tset.rd\trd4, PT_RF_BASE\n"
        "\tldm.o\t{rf0:rf62}, [rb3, rd4]\n"
        "\tset.rd\trd4, PT_RF_LAST\n"
        "\tldm.o\t{rf63:rf63}, [rb3, rd4]\n",
        "\t/* injected: the RF bank is not restored */\n",
        ("G",),
        lambda rc, text, d: [
            ("出口漏恢复 rf：P12 报「出口后」差异且首差在 RF 组（handler 写过 rf32）",
             bool(re.search(r"^K2 probe P12: pass=\d+ after_first=(6[4-9]|[7-9]\d|1[01]\d)\b",
                            text, re.MULTILINE)),
             "after_first >= 64（RF 组）",
             (re.search(r"after_first=(\d+)", text).group(1)
              if re.search(r"after_first=(\d+)", text) else "无")),
        ],
    ),
    "no-ra-restore": (
        "trap", "arch/dadao/include/asm/entry.h",
        "\tld.o\tra0, [rb3, PT_RA_BASE]\t\t/* ra0 = {RACNT, MRPTR} */\n"
        "\tset.rd\trd4, PT_RA_BASE + 8\t\t/* ra1..ra63: exactly 63 */\n"
        "\tldm.o\t{ra1:ra63}, [rb3, rd4]\n",
        "\t/* injected: the RA bank is not restored */\n",
        ("G",),
        lambda rc, text, d: [
            # The stale RAS frame usually surfaces before P12: the next `ret`
            # after the escape underflows/overflows.  Either observation is the
            # same defect (the handler's RA bank reached the interrupted code).
            ("出口漏恢复 ra：P12 报「出口后」差异明细，或更早的异常即因 RAS 被破坏而具名终止",
             bool(re.search(r"^K2 probe P12: pass=\d+ after_first=", text,
                            re.MULTILINE))
             or (rc != 0 and bool(re.search(r"cause=RAS(U|O)F\(", text))),
             "P12 after_first= 行 或 RASUF/RASOF 具名终止", _ras_state(text)),
        ],
    ),
    "ra-last-slot-off-by-one": (
        "trap", "arch/dadao/include/asm/entry.h",
        "\tset.rd\trd4, PT_RA_BASE + 8\n"
        "\tstm.o\t{ra1:ra63}, [rb3, rd4]\n",
        "\tset.rd\trd4, PT_RA_BASE\n"
        "\tstm.o\t{ra1:ra63}, [rb3, rd4]\n",
        ("G",),
        lambda rc, text, d: [
            ("帧偏移错一位：P12 报帧差异，或更早的异常即因 RAS 被破坏而具名终止",
             bool(re.search(r"^K2 probe P12: pass=\d+ frame_first=", text,
                            re.MULTILINE))
             or (rc != 0 and bool(re.search(r"cause=RAS(U|O)F\(", text))),
             "P12 frame_first= 行 或 RASUF/RASOF 具名终止",
             _ras_state(text)),
        ],
    ),
}


def run_inject(name: str, qemu: str, rom: str, problems: list[str]) -> None:
    """One source injection: patch -> rebuild -> red -> restore -> rebuild -> green."""
    image, rel, old, new, groups, verdict = INJECTIONS[name]
    path = linux_paths.linux_source_dir() / rel
    before = md5(path)
    backup = path.read_bytes()
    text = backup.decode("utf-8")
    print(f"── inject:{name}（镜像 {image}，{rel}）──", flush=True)
    if text.count(old) != 1:
        problems.append(f"inject:{name}: 注入点不唯一（{text.count(old)} 处）")
        return
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    if md5(path) == before:
        problems.append(f"inject:{name}: 注入是空操作（md5 未变）")
        path.write_bytes(backup)
        return
    print(f"  [PASS] inject:{name} 已注入 | md5 {before[:8]} -> "
          f"{md5(path)[:8]}", flush=True)

    # Any failure still restores the source *and* rebuilds, so no later step can
    # run against a kernel built from the injected tree.
    try:
        rc_build, snap = build_image(image)
        checks: list[tuple[str, bool, str, str]] = []
        if snap is None:
            problems.append(f"inject:{name}: 注入后重建 rc={rc_build}")
        else:
            rc, out, cmd = boot(f"inject-{name}", rom, qemu)
            print(f"---- guest output ({name}, rc={hex(rc)}) ----", flush=True)
            print(out.strip(), flush=True)
            print("-----------------------------------------------", flush=True)
            rep = Report(quiet=True)
            d = derivations(snap)
            BUNDLES[image](rep, rc, out, cmd, snap, rc_build, d)
            for group in groups:
                red = [msg for msg in rep.fails if msg.startswith(group)]
                checks.append((f"断言组 {group} 变红", bool(red),
                               f"{group} 出现 FAIL", red[0] if red else "未变红"))
            checks.extend(verdict(rc, out, d))
        for label, ok, expected, actual in checks:
            print(f"  [{'PASS' if ok else 'FAIL'}] inject:{name} {label} | "
                  f"期望={expected} 实际={actual}", flush=True)
            if not ok:
                problems.append(f"inject:{name}: {label}（期望 {expected}，"
                                f"实际 {actual}）")
    except Exception as exc:                 # keep going; restore below
        problems.append(f"inject:{name}: {type(exc).__name__}: {exc}")
    finally:
        path.write_bytes(backup)             # cp + md5, never `git checkout`
        restored = md5(path)
        ok = restored == before
        print(f"  [{'PASS' if ok else 'FAIL'}] inject:{name} 还原 (cp) | "
              f"md5 期望={before[:8]} 实际={restored[:8]}", flush=True)
        if not ok:
            problems.append(f"inject:{name}: 还原后 md5 不一致")

    rc_build, snap = build_image(image)
    if snap is None:
        problems.append(f"inject:{name}: 还原后重建 rc={rc_build}")
        return
    rc, out, cmd = boot(f"restored-{name}", rom, qemu)
    rep = Report(quiet=True)
    d = derivations(snap)
    BUNDLES[image](rep, rc, out, cmd, snap, rc_build, d)
    green = not rep.fails
    print(f"  [{'PASS' if green else 'FAIL'}] inject:{name} 还原后回绿 | "
          f"期望=0 失败 实际={len(rep.fails)} 失败", flush=True)
    if not green:
        problems.append(f"inject:{name}: 还原后仍失败（{rep.fails[0]}）")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--qemu", default=os.environ.get("K2G_QEMU"),
                    help="qemu-system-dadao binary (default: install root)")
    ap.add_argument("--selfcheck", action="store_true",
                    help="mutate the captured runs / .config: every group must flip")
    ap.add_argument("--inject", action="store_true",
                    help="source injections: rebuild, assert FAIL, restore")
    ap.add_argument("--no-regress", action="store_true",
                    help="skip the R (K0/K1) sub-gates; iteration only, the make "
                         "target never passes this")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    if args.list:
        print("\n".join(["positive", "selfcheck"] +
                        [f"inject:{name}" for name in INJECTIONS]))
        return 0

    qemu = args.qemu or k0.DEFAULT_QEMU
    if not Path(qemu).is_file():
        print(f"check-linux-k2: FAIL: {qemu} missing; run `make install-host`",
              file=sys.stderr)
        return 1

    if args.selfcheck:
        try:
            return run_selfcheck(qemu)
        except SystemExit as exc:
            print(f"check-linux-k2: {exc}", file=sys.stderr)
            return 2

    rep = Report()
    try:
        result = gate(rep, qemu, regress=not args.no_regress)
        if args.inject:
            if rep.fails:
                print("check-linux-k2: 基线不绿，先修基线再做注入", flush=True)
            else:
                problems: list[str] = []
                for name in INJECTIONS:
                    run_inject(name, qemu, result["rom"], problems)
                total = len(INJECTIONS)
                if problems:
                    print(f"check-linux-k2 --inject: FAIL "
                          f"({len(problems)} 问题；{total} 路注入)", flush=True)
                    for problem in problems:
                        print("  - " + problem)
                    return 1
                print(f"check-linux-k2 --inject: PASS "
                      f"({total}/{total} 路注入按预期变红并还原)", flush=True)
    except SystemExit as exc:
        print(f"check-linux-k2: {exc}", file=sys.stderr)
        return 2

    print(f"\n[GROUP] {rep.summary()}")
    if not rep.fails:
        print(f"check-linux-k2: PASS ({rep.total}/{rep.total})")
    else:
        print(f"check-linux-k2: FAIL ({rep.total - len(rep.fails)}/{rep.total}); "
              f"{len(rep.fails)} 项失败")
        for failure in rep.fails:
            print("  - " + failure)
    return 0 if not rep.fails else 1


if __name__ == "__main__":
    sys.exit(main())
