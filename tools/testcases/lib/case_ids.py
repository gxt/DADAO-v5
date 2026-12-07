"""Canonical per-case id forms shared by the suite drivers and report readers.

Embedded benchmarks (`tests/ee-tiny/run_embench_tiny.py` and
`tests/ee-user/run_embench_user.py`) identify one case by *(benchmark,
optimisation level)*.  Both the tiny and the user driver, the longrace / L3
report readers and the engine-parity report use the same spelling::

    embench/<benchmark>-<opt>          e.g. embench/aha-mont64-O2

Keep this module the single source of that spelling (m20-infra-060: the
reports used to carry a mix of ``crc32``, ``crc32/O2``, ``aha-mont64(-O2)``
and ``embench/aha-mont64-O2`` for the same case, so cross-engine comparison
had to guess).
"""

from __future__ import annotations

EMBENCH_PREFIX = "embench/"


def embench_case_id(bench: str, opt: str) -> str:
    """Canonical case id for one (benchmark, optimisation level) pair."""
    return "%s%s-%s" % (EMBENCH_PREFIX, bench, opt)


def parse_embench_case_id(case: str) -> tuple[str, str | None]:
    """Split a canonical id (or a bare benchmark name) into *(bench, opt)*.

    ``embench/aha-mont64-O2`` -> ``("aha-mont64", "O2")``; a bare benchmark
    name (still accepted by the drivers' selectors) -> ``("aha-mont64", None)``.
    The benchmark names in the corpus may themselves contain ``-``, so the
    split is at the last dash only.
    """
    if not case.startswith(EMBENCH_PREFIX):
        return case, None
    bench, sep, opt = case[len(EMBENCH_PREFIX):].rpartition("-")
    if not sep or not bench or not opt:
        return case, None
    return bench, opt


def is_embench_case_id(case: str) -> bool:
    """True only for the canonical ``embench/<bench>-<opt>`` form."""
    bench, opt = parse_embench_case_id(case)
    return bool(opt) and case.startswith(EMBENCH_PREFIX) and bench != case
