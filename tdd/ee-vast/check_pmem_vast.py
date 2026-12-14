#!/usr/bin/env python3
"""`tdd/ee-vast/check_pmem_vast.py` — cfx32 board oracle adapter.

The board payload is the same `tdd/arch/pmem/pmem.S` probe the RTL leg runs
(`--defsym TBOARD=1` only changes the footer: `EXIT_BLOCK` + spin instead of
`SIG_DUMP` + `SYS_EXIT`).  Therefore the expected slot stream is the one
`tdd/arch/pmem/check_pmem.py` derives from `sdd/spec/DADAO-12`,
`sdd/spec/Kaiwu`, `contract-see` and `sdd/data/opcodes.yaml`; this module only

  * feeds the ELF symbol table in (slots such as `capture cause_ip` assert an
    address of the built payload), and
  * resolves the oracle's `("slot", N)` snapshot predicates to the concrete
    value of slot N (the board readback is compared byte for byte).

It is a **registry interface** for `tdd/unit/host/board_cfx_run.py`
(`expected(case, repo, elf)`), not a second judge: the values come from
`check_pmem.expected()`.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PMEM_DIR = REPO / "tdd" / "arch" / "pmem"


def _load_check_pmem():
    path = PMEM_DIR / "check_pmem.py"
    spec = importlib.util.spec_from_file_location("_pmem_vast_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expected(case, repo=None, elf=None):
    """Concrete expected slot values (ints) for the board/RTL probe.

    `case` is accepted for the registry interface; `pmem.S` has a single
    H-mode body.  `elf` is required because several slots assert the exact
    `cause_ip` (delivery-boundary) symbol address.
    """
    if elf is None:
        raise SystemExit(
            "%s: the expected stream needs the built ELF (cause_ip symbols)"
            % case)
    root = Path(repo) if repo else REPO
    check = _load_check_pmem()
    import paths
    nm = paths.host_toolchain_bin() / "llvm-nm"
    if not nm.is_file():
        raise SystemExit("missing %s (make install-host)" % nm)
    syms = check.elf_symbols(str(nm), str(elf))
    exp = check.expected(str(root), 3, syms)
    values = []
    for _, want in exp:
        if isinstance(want, tuple):
            kind = want[0]
            if kind != "slot":
                raise SystemExit("unknown predicate %r" % (want,))
            values.append(values[want[1]])
        else:
            values.append(want)
    return values
