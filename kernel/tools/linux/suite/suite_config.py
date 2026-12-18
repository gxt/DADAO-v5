#!/usr/bin/env python3
"""Shared kernel config slice and K6-image check for the Linux test suites.

The suite kernel must reach the suite initramfs ``/init`` and carry tmpfs
(``memfd_create``), with every ``CONFIG_DADAO_*`` milestone probe pinned off.
One slice definition serves the suite runner and the longrace prebuild, so the
two paths cannot drift.

Usage:
  python3 kernel/tools/linux/suite/suite_config.py --self-test
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from kernel.tools.linux import config_pins  # noqa: E402

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` pinned off for a
#: production suite boot; the key set equals the Kconfig set.
CONFIG_PINS = {
    "CONFIG_DADAO_MEMRAS_SELFTEST": "n",
    "CONFIG_DADAO_K1_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_TIME_STOP": "n",
    "CONFIG_DADAO_K2_TIME_CASE": "n",
    "CONFIG_DADAO_K2_IRQ_TEST": "n",
    "CONFIG_DADAO_K2_TRAP_SELFTEST": "n",
    "CONFIG_DADAO_K2_SELFTEST_REENTRY": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXTRAP": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXESC": "n",
    "CONFIG_DADAO_K2_SELFTEST_UNKNOWN": "n",
    "CONFIG_DADAO_K4_STACK_SELFTEST": "0",
    "CONFIG_DADAO_K4_COW_SELFTEST": "0",
    "CONFIG_DADAO_K4_SELFTEST": "n",
    "CONFIG_DADAO_K4_SWITCH_SELFTEST": "n",
    "CONFIG_DADAO_K4_KTHREAD_SELFTEST": "n",
    "CONFIG_DADAO_K5_SYSCALL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLONE_SELFTEST": "n",
    "CONFIG_DADAO_K5_FUTEX_SELFTEST": "n",
    "CONFIG_DADAO_M45_ENTRY_SELFTEST": "n",
    "CONFIG_DADAO_K5_SIGNAL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLOCK_SELFTEST": "n",
    "CONFIG_DADAO_K5_PAGESZ_SELFTEST": "n",
}

#: The K6 continuation symbol lives in ``arch/dadao/Kconfig`` (not
#: ``Kconfig.debug``), so it is kept as a name rather than a pin entry; it is
#: what lets the boot reach ``/init``.
SUITE_SHELL_LINE = "CONFIG_DADAO_K6_SHELL=y"

#: shmem/tmpfs backs ``memfd_create``; the kselftest mm/mremap
#: ``MREMAP_DONTUNMAP`` shmem arm needs it.
SUITE_TMPFS_LINE = "CONFIG_TMPFS=y"


def suite_config_lines(initramfs_cpio: Path | str | None = None) -> list[str]:
    """``CONFIG_SYM=VALUE`` lines of the K6 suite image slice.

    @initramfs_cpio, when given, is also pointed at by
    ``CONFIG_INITRAMFS_SOURCE``.
    """
    lines = config_pins.config_lines(CONFIG_PINS)
    lines += [SUITE_SHELL_LINE, SUITE_TMPFS_LINE]
    if initramfs_cpio is not None:
        lines.append(f'CONFIG_INITRAMFS_SOURCE="{initramfs_cpio}"')
    return lines


def _config_values(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        if line.startswith("CONFIG_") and "=" in line:
            symbol, _, value = line.partition("=")
            values[symbol.strip()] = value.strip()
    return values


def k6_config_problems(text: str,
                       expected_initramfs: Path | str | None = None) -> list[str]:
    """Every way the ``.config`` text is not a K6 suite image (empty = OK).

    Requires ``CONFIG_DADAO_K6_SHELL=y``, ``CONFIG_TMPFS=y``, the pinned probe
    set off/value, and an initramfs cpio source (@expected_initramfs compares
    the exact path; without it the source must name ``initramfs.cpio``).
    """
    values = _config_values(text)
    problems: list[str] = []
    if values.get("CONFIG_DADAO_K6_SHELL") != "y":
        problems.append(
            "CONFIG_DADAO_K6_SHELL is not y (this kernel stops at the K4 "
            "boundary and never runs /init)")
    if values.get("CONFIG_TMPFS") != "y":
        problems.append(f"CONFIG_TMPFS is {values.get('CONFIG_TMPFS')!r}, want 'y'")
    for symbol, want in CONFIG_PINS.items():
        got = values.get(symbol)
        if want == "n":
            if got is not None and got != "n":
                problems.append(f"{symbol}={got}, want off")
        elif got != want:
            problems.append(f"{symbol}={got!r}, want {want!r}")
    source = values.get("CONFIG_INITRAMFS_SOURCE")
    if source is None:
        problems.append("CONFIG_INITRAMFS_SOURCE is not set")
    else:
        raw = source.strip()
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ('"', "'"):
            raw = raw[1:-1]
        if not raw:
            problems.append("CONFIG_INITRAMFS_SOURCE is empty")
        elif expected_initramfs is not None:
            if Path(raw).resolve() != Path(expected_initramfs).resolve():
                problems.append(
                    f"CONFIG_INITRAMFS_SOURCE={raw!r}, want "
                    f"{str(Path(expected_initramfs).resolve())!r}")
        elif Path(raw).name != "initramfs.cpio":
            problems.append(
                f"CONFIG_INITRAMFS_SOURCE={raw!r} does not name initramfs.cpio")
    return problems


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _render_config() -> str:
    """Synthetic ``.config`` in Kconfig's own spelling for this slice."""
    lines = []
    for symbol, value in CONFIG_PINS.items():
        if value == "n":
            lines.append(f"# {symbol} is not set")
        else:
            lines.append(f"{symbol}={value}")
    lines += [SUITE_SHELL_LINE, SUITE_TMPFS_LINE,
              'CONFIG_INITRAMFS_SOURCE="/tmp/suite/initramfs.cpio"']
    return "\n".join(lines) + "\n"


def _self_test() -> int:
    good = _render_config()
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, ok, detail))

    base = k6_config_problems(good, "/tmp/suite/initramfs.cpio")
    check("complete config has no problems", base == [], str(base))

    no_shell = good.replace("CONFIG_DADAO_K6_SHELL=y",
                            "# CONFIG_DADAO_K6_SHELL is not set")
    problems = k6_config_problems(no_shell, "/tmp/suite/initramfs.cpio")
    check("missing K6_SHELL is refused",
          any("CONFIG_DADAO_K6_SHELL" in p for p in problems), str(problems))

    no_tmpfs = good.replace("CONFIG_TMPFS=y\n", "")
    problems = k6_config_problems(no_tmpfs, "/tmp/suite/initramfs.cpio")
    check("missing CONFIG_TMPFS is refused",
          any("CONFIG_TMPFS" in p for p in problems), str(problems))

    probe_on = good.replace("# CONFIG_DADAO_K1_EARLY_STOP is not set",
                            "CONFIG_DADAO_K1_EARLY_STOP=y")
    problems = k6_config_problems(probe_on, "/tmp/suite/initramfs.cpio")
    check("an enabled milestone probe is refused",
          any("CONFIG_DADAO_K1_EARLY_STOP" in p for p in problems),
          str(problems))

    wrong_cpio = k6_config_problems(good, "/tmp/other/initramfs.cpio")
    check("a mismatched initramfs path is refused",
          any("CONFIG_INITRAMFS_SOURCE" in p for p in wrong_cpio),
          str(wrong_cpio))

    restored = no_shell.replace("# CONFIG_DADAO_K6_SHELL is not set",
                                "CONFIG_DADAO_K6_SHELL=y")
    check("restored text is green again",
          k6_config_problems(restored, "/tmp/suite/initramfs.cpio") == [], "")

    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({detail})")
    failed = sum(1 for _, ok, _ in checks if not ok)
    print(f"suite_config --self-test: {'PASS' if failed == 0 else 'FAIL'} "
          f"({len(checks) - failed}/{len(checks)})")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    if "--self-test" in sys.argv[1:]:
        sys.exit(_self_test())
    print("usage: suite_config.py --self-test", file=sys.stderr)
    sys.exit(2)
