#!/usr/bin/env python3
"""sampling.py -- deterministic, reproducible corpus sampling for L2/L3.

Why a separate module
---------------------
``m20-infra-012`` turns L2 into four engine paths (qemu / gem5-SE / gem5-FS /
chipyard) and lets L3 sample gem5/chipyard while QEMU stays full.  Both need
the same three guarantees:

* **seed on disk** -- every plan is written as JSON with its seed and the
  exact selected ids, so a run can be replayed;
* **all selected ids printed** -- the caller prints the plan; nothing is
  silently dropped;
* **no hand-written exclusion list** -- exclusions come from the measured cost
  model's ``exclusion.threshold_s`` and a per-case measurement file, never
  from a hard-coded id list.  ``grep`` for a case id in this file must find
  nothing.

Enumeration is derived from the live tree (``tests/inst/**/*.S`` stems,
``tests/arch.yaml`` ids); counts are never written down here.

Usage::

    python3 tools/testcases/sampling.py --corpus inst --n 20 --seed 20261201
    python3 tools/testcases/sampling.py --corpus arch --n 8 --seed 20261201 \\
        --json-out .work/l2/plan.json
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
COST_MODEL = REPO_ROOT / "tests" / "data" / "cost-model.yaml"
CASE_COSTS = REPO_ROOT / "tests" / "data" / "cost-model-cases.yaml"
# Per-host-class table (``local64``/``ssh40``; m20-infra-020).  Preferred over
# the legacy single table when present because L3 runs arch cases one process
# at a time on a node, whose wall is not the controller's 8-way measurement.
CASE_COSTS_NODE = REPO_ROOT / "tests" / "data" / "cost-model-cases.node.yaml"
ARCH_INDEX = REPO_ROOT / "tests" / "arch.yaml"
ARCH_MODES = REPO_ROOT / "tests" / "arch" / "modes.yaml"
INST_ROOT = REPO_ROOT / "tests" / "inst"


class SamplingError(RuntimeError):
    pass


def enumerate_inst(root: Path | None = None) -> list[str]:
    """Every ``tests/inst/<book>/*.S`` stem, sorted (one image per ``.S``)."""
    root = Path(root) if root else INST_ROOT
    if not root.is_dir():
        raise SamplingError("inst corpus root missing: %s" % root)
    ids = sorted(p.stem for p in root.glob("*/*.S"))
    if not ids:
        raise SamplingError("inst corpus is empty under %s" % root)
    return ids


def enumerate_arch(index: Path | None = None, level: str = "all",
                  kind: str | None = None) -> list[str]:
    """Case ids from ``tests/arch.yaml`` filtered by ``level`` (``all`` = all)."""
    index = Path(index) if index else ARCH_INDEX
    try:
        data = yaml.safe_load(index.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise SamplingError("cannot read %s: %s" % (index, exc))
    if not isinstance(data, list):
        raise SamplingError("%s: top level must be a list" % index)
    ids = []
    for entry in data:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        if level != "all" and entry.get("level") != level:
            continue
        if kind is not None and entry.get("kind", "asm") != kind:
            continue
        ids.append(entry["id"])
    if not ids:
        raise SamplingError("arch corpus is empty for level=%r" % level)
    return sorted(ids)


def arch_modes(path: Path | None = None) -> dict[str, list[str]]:
    """Allowed run modes per arch case (``tests/arch/modes.yaml``).

    ``run_arch.py`` filters by ``--mode`` (hmon/smon/umon); a case is only
    reachable in a mode it declares.  L2/L3 per-case commands must therefore
    pass the case's own mode or the case is silently N/A -- which would make a
    "full" cell short (m20-infra-014 saw 43/45 with the default hmon).
    """
    path = Path(path) if path else ARCH_MODES
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SamplingError("cannot read %s: %s" % (path, exc))
    cases = data.get("cases") or {}
    out = {}
    for cid, meta in cases.items():
        modes = (meta or {}).get("modes") or []
        out[cid] = list(modes)
    missing = [cid for cid in enumerate_arch() if cid not in out]
    if missing:
        raise SamplingError("modes.yaml missing %d arch case(s): %s"
                            % (len(missing), " ".join(missing[:8])))
    return out


def arch_mode_for(cid: str) -> str:
    """Deterministic allowed mode for a case (hmon > smon > umon)."""
    modes = arch_modes().get(cid) or []
    for want in ("hmon", "smon", "umon"):
        if want in modes:
            return want
    raise SamplingError("arch case %s declares no usable mode: %r"
                        % (cid, modes))


def load_cost_model(path: Path | None = None) -> dict:
    path = Path(path) if path else COST_MODEL
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SamplingError("cannot read cost model %s: %s" % (path, exc))


def load_case_costs_by_class(path: Path | None = None) -> dict[str, dict]:
    """Per-case wall keyed by host class (``local64``/``ssh40``).

    Schema ``cost-model-cases/2`` carries ``host_classes.<class>.case_wall_s``;
    the legacy schema-1 file is returned as ``{"default": case_wall_s}`` so a
    caller can always fall back.  An absent file yields ``{}`` (cell medians).
    """
    if path is None:
        path = CASE_COSTS_NODE if CASE_COSTS_NODE.is_file() else CASE_COSTS
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SamplingError("cannot read case costs %s: %s" % (path, exc))
    if not isinstance(data, dict):
        return {}
    classes = data.get("host_classes")
    if not isinstance(classes, dict):
        return {"default": data.get("case_wall_s") or {}}
    out = {}
    for cls, block in classes.items():
        wall = (block or {}).get("case_wall_s") if isinstance(block, dict) else None
        if isinstance(wall, dict):
            out[str(cls)] = wall
    return out


def load_case_costs(path: Path | None = None) -> dict:
    """Legacy flat per-case wall (id level), ``{}`` when the file is absent.

    Prefers the ``default`` class of the host-class table; otherwise the first
    measured class.  Callers that place cases on heterogeneous hosts use
    :func:`load_case_costs_by_class` instead (m20-infra-020).
    """
    by_class = load_case_costs_by_class(path)
    if not by_class:
        return {}
    if "default" in by_class:
        return by_class["default"]
    return by_class[sorted(by_class)[0]]


def case_wall(case_costs: dict, corpus: str, engine: str, variant: str,
              cid: str) -> float | None:
    table = ((case_costs.get(corpus) or {}).get(engine) or {}).get(variant) or {}
    value = table.get(cid)
    return float(value) if isinstance(value, (int, float)) else None


def measured_exclusions(cost: dict, measure: dict | None) -> list[str]:
    """Ids whose measured single-case wall exceeded the model's threshold.

    The threshold and the measurement file are the *only* inputs; an empty or
    missing measurement yields an empty list (and a printed note), never a
    hard-coded fallback.
    """
    if not measure:
        return []
    threshold = float((cost.get("exclusion") or {}).get("threshold_s", 0) or 0)
    if threshold <= 0:
        return []
    per_case = ((measure.get("per_case") or {}).get("wall_s") or {})
    return sorted(cid for cid, wall in per_case.items()
                  if isinstance(wall, (int, float)) and wall > threshold)


def select_ids(ids: list[str], n: int, seed: str, corpus: str,
               exclude: list[str] | None = None) -> list[str]:
    """Seeded sample of ``n`` ids (sorted); raises when the pool is too small.

    ``random.Random(f"{seed}:{corpus}")`` keeps corpora independent: the same
    seed yields different (but reproducible) draws per corpus, which is the
    property the L2/L3 rotation relies on.
    """
    if n < 0:
        raise SamplingError("sample size must be >= 0, got %d" % n)
    blocked = set(exclude or ())
    pool = [cid for cid in ids if cid not in blocked]
    if not pool:
        raise SamplingError("sample pool is empty for corpus=%s" % corpus)
    if n > len(pool):
        raise SamplingError(
            "sample size %d exceeds pool %d for corpus=%s" % (n, len(pool), corpus))
    rng = random.Random("%s:%s" % (seed, corpus))
    return sorted(rng.sample(pool, n))


def plan(corpus: str, n: int, seed: str, *, level: str = "all",
         kind: str | None = None, cost: dict | None = None,
         measure: dict | None = None, root: Path | None = None) -> dict:
    """Build a replayable plan dict (seed + enumerated + selected + reason)."""
    if corpus == "inst":
        ids = enumerate_inst(root)
    elif corpus == "arch":
        ids = enumerate_arch(level=level, kind=kind)
    else:
        raise SamplingError("unknown corpus %r (inst|arch)" % corpus)
    cost = cost if cost is not None else load_cost_model()
    excluded = measured_exclusions(cost, measure)
    selected = select_ids(ids, n, seed, corpus, excluded)
    return {
        "schema": "sample-plan/1",
        "corpus": corpus,
        "level": level if corpus == "arch" else "all",
        "kind": kind,
        "seed": str(seed),
        "sample_size": n,
        "enumerated": len(ids),
        "excluded": excluded,
        "pool": len(ids) - len(excluded),
        "selected": selected,
    }


def print_plan(p: dict, stream=sys.stdout) -> None:
    stream.write("sample plan: corpus=%s level=%s seed=%s n=%d "
                 "enumerated=%d excluded=%d pool=%d\n"
                 % (p["corpus"], p["level"], p["seed"], p["sample_size"],
                    p["enumerated"], len(p["excluded"]), p["pool"]))
    if p["excluded"]:
        stream.write("  excluded (measured > threshold): %s\n"
                     % " ".join(p["excluded"]))
    for cid in p["selected"]:
        stream.write("  %s\n" % cid)


def write_plan(p: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n")


def read_measure(path: str | None) -> dict | None:
    if not path:
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="seeded corpus sampling (L2/L3)")
    ap.add_argument("--corpus", required=True, choices=("inst", "arch"))
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--seed", required=True)
    ap.add_argument("--level", default="all")
    ap.add_argument("--cost-model", default=None)
    ap.add_argument("--measure", default=None,
                    help="per-case measurement JSON used for exclusions")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    try:
        cost = load_cost_model(args.cost_model)
        measure = read_measure(args.measure)
        p = plan(args.corpus, args.n, args.seed, level=args.level,
                 cost=cost, measure=measure)
    except SamplingError as exc:
        sys.stderr.write("sampling: ERROR: %s\n" % exc)
        return 2
    print_plan(p)
    if args.json_out:
        write_plan(p, Path(args.json_out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
