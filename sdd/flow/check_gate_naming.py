#!/usr/bin/env python3
"""L1 gate: gate/test target naming rules (sdd/process/Process-07).

Specification: sdd/process/Process-07「门控与测试目标命名 / 脚本落点规范」.
Parses the repository Makefile (explicit target rules, literal .PHONY entries
and all GATE_LOCKED_TARGETS assignments merged in order with =, :=, +=, ?=);
no target inventory is hardcoded except the active test-* whitelist, the
retired names and the three normalized names defined by the spec.

Assertions:
  N1  _locked-check prerequisites are non-empty, duplicate-free and all match
      check-*;
  N2  no top-level target matches validate-* or *-check (no alias);
  N3  top-level test-* targets are a subset of ACTIVE_TEST_WHITELIST;
  N4  retired names manifest-check/validate-vectors/validate-encoding are not
      targets;
  N5  check-manifest/check-vectors/check-encoding exist as targets and are in
      the _locked-check prerequisites;
  N6  the effective GATE_LOCKED_TARGETS value has no duplicate entries;
  N7  every GATE_LOCKED_TARGETS target is in an allowed target class.

Usage:
    python3 sdd/flow/check_gate_naming.py [--makefile PATH] [--self-test]
Exit:
    0 = PASS, 1 = FAIL, 2 = input error.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MAKEFILE = REPO / "Makefile"

ACTIVE_TEST_WHITELIST = (
    "test-codegen",
    "test-elf",
    "test-m6",
    "test-picolibc-smoke",
    "test-repro",
)
RETIRED_TARGETS = ("manifest-check", "validate-vectors", "validate-encoding")
REQUIRED_L1_TARGETS = ("check-manifest", "check-vectors", "check-encoding")

_DIRECTIVE_PREFIXES = (
    "include ", "-include ", "sinclude ", "ifneq ", "ifeq ", "ifdef ",
    "ifndef ", "else", "endif", "vpath ", "unexport ",
)
_ASSIGN_RE = re.compile(
    r"^(?:override\s+|export\s+)?[A-Za-z0-9_./-]+\s*(?::=|\?=|\+=|!=|=)"
)
_RULE_RE = re.compile(r"^([^:=]+?)\s*:(?!:=)(.*)$")


def _logical_lines(text: str) -> list[str]:
    """Join backslash-continued non-recipe lines; skip recipes and macro bodies."""
    out: list[str] = []
    buf: str | None = None
    in_define = False
    for raw in text.splitlines():
        stripped = raw.strip()
        if buf is None:
            if raw.startswith("\t"):
                continue
            if stripped.startswith("define ") or stripped == "define":
                in_define = True
                continue
            if in_define:
                if stripped == "endef":
                    in_define = False
                continue
            if raw.rstrip().endswith("\\"):
                buf = raw.rstrip()[:-1]
            else:
                out.append(raw)
        else:
            piece = raw.rstrip()
            if piece.endswith("\\"):
                buf += " " + piece[:-1].strip()
            else:
                buf += " " + piece.strip()
                out.append(buf)
                buf = None
    if buf is not None:
        out.append(buf)
    return out


def _literal_target_token(token: str) -> bool:
    return bool(token) and not any(ch in token for ch in "$%=|;")


def _gate_locked_value(logicals: list[str]) -> list[str]:
    """Apply GATE_LOCKED_TARGETS assignments in order; return the effective tokens."""
    value: list[str] = []
    defined = False
    for line in logicals:
        clean = line.split("#", 1)[0].strip()
        match = re.match(r"^GATE_LOCKED_TARGETS\s*(\+=|:=|\?=|=)\s*(.*)$", clean)
        if not match:
            continue
        op, rhs = match.group(1), match.group(2)
        tokens = rhs.split()
        if op == "+=":
            if defined:
                value.extend(tokens)
            else:
                value = tokens
                defined = True
        elif op == "?=":
            if not defined:
                value = tokens
                defined = True
        else:
            value = tokens
            defined = True
    return value


def _parse_targets(
    text: str,
) -> tuple[set[str], set[str], set[str], list[str], list[str]]:
    """Return (explicit targets, gate wrappers, .PHONY names, L1 deps, gate dups)."""
    explicit: set[str] = set()
    phony_names: set[str] = set()
    l1_deps: list[str] = []
    logicals = _logical_lines(text)
    for line in logicals:
        clean = line.split("#", 1)[0].strip()
        if not clean:
            continue
        if clean.startswith(_DIRECTIVE_PREFIXES) or clean == "export":
            continue
        if _ASSIGN_RE.match(clean):
            continue
        phony = re.match(r"^\.PHONY\s*:\s*(.*)$", clean)
        if phony:
            for token in phony.group(1).split():
                if _literal_target_token(token) and not token.startswith("_"):
                    phony_names.add(token)
            continue
        rule = _RULE_RE.match(clean)
        if not rule:
            continue
        head, tail = rule.group(1).strip(), rule.group(2).split(";", 1)[0]
        deps = [t for t in tail.split() if _literal_target_token(t)]
        for token in head.split():
            if token == "_locked-check":
                l1_deps.extend(deps)
            if not _literal_target_token(token):
                continue
            if token.startswith("_") or token.startswith("."):
                continue
            explicit.add(token)

    # Targets generated by `$(eval $(call gate-locked-rule,$(t)))`.
    gate_value = _gate_locked_value(logicals)
    seen: set[str] = set()
    gate_duplicates: list[str] = []
    for token in gate_value:
        if token in seen and token not in gate_duplicates:
            gate_duplicates.append(token)
        seen.add(token)
    gate_targets = {
        token for token in gate_value
        if _literal_target_token(token) and not token.startswith("_")
    }
    return explicit, gate_targets, phony_names, l1_deps, gate_duplicates


def evaluate(text: str) -> tuple[set[str], list[str], list[str]]:
    """Evaluate Makefile text; return (top-level targets, L1 deps, failures)."""
    explicit, gate_targets, phony_names, l1_deps, gate_duplicates = _parse_targets(text)
    targets = explicit | gate_targets
    declared = targets | phony_names
    failures: list[str] = []

    if not l1_deps:
        failures.append("N1: _locked-check has no prerequisites")
    seen: set[str] = set()
    duplicates: list[str] = []
    for dep in l1_deps:
        if dep in seen and dep not in duplicates:
            duplicates.append(dep)
        seen.add(dep)
    if duplicates:
        failures.append(
            "N1: duplicate _locked-check prerequisites: " + " ".join(duplicates)
        )
    non_check = sorted(
        {d for d in l1_deps if not (d.startswith("check-") and len(d) > len("check-"))}
    )
    if non_check:
        failures.append(
            "N1: _locked-check prerequisites not check-*: " + " ".join(non_check)
        )

    forbidden = sorted(
        t for t in declared if t.startswith("validate-") or t.endswith("-check")
    )
    if forbidden:
        failures.append(
            "N2: forbidden top-level target names (validate-* / *-check): "
            + " ".join(forbidden)
        )

    extra_tests = sorted(
        t for t in declared if t.startswith("test-") and t not in ACTIVE_TEST_WHITELIST
    )
    if extra_tests:
        failures.append(
            "N3: top-level test-* targets outside whitelist: " + " ".join(extra_tests)
        )

    retired = [name for name in RETIRED_TARGETS if name in declared]
    if retired:
        failures.append(
            "N4: retired target names still present: " + " ".join(retired)
        )

    missing = [name for name in REQUIRED_L1_TARGETS if name not in explicit]
    if missing:
        failures.append(
            "N5: required new target missing: " + " ".join(missing)
        )
    not_l1 = [name for name in REQUIRED_L1_TARGETS if name not in l1_deps]
    if not_l1:
        failures.append(
            "N5: required new target not in _locked-check: " + " ".join(not_l1)
        )
    if gate_duplicates:
        failures.append(
            "N6: duplicate GATE_LOCKED_TARGETS entries: " + " ".join(gate_duplicates)
        )
    unsupported_gate = sorted(
        t for t in gate_targets
        if not (
            t == "check"
            or t.startswith(("check-", "build-", "install-", "linux-", "clean-"))
            or (t.startswith("test-") and t in ACTIVE_TEST_WHITELIST)
        )
    )
    if unsupported_gate:
        failures.append(
            "N7: GATE_LOCKED_TARGETS target in unsupported target class: "
            + " ".join(unsupported_gate)
        )
    return targets, l1_deps, failures


def run_check(makefile: Path) -> int:
    try:
        text = makefile.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"check-gate-naming: ERROR cannot read {makefile}: {exc}", file=sys.stderr)
        return 2
    targets, l1_deps, failures = evaluate(text)
    print(
        f"check-gate-naming: {len(targets)} top-level targets, "
        f"{len(l1_deps)} L1 prerequisites"
    )
    if failures:
        for item in failures:
            print(f"FAIL  {item}")
        return 1
    print("PASS  gate target naming rules")
    return 0


def _fixture_good() -> str:
    return """\
GATE_LOCKED_TARGETS = test-codegen test-elf test-m6 \\
                      test-picolibc-smoke test-repro

.PHONY: help check-foo check-vectors check-manifest \\
        check-encoding check-gate-naming test-codegen test-elf \\
        test-m6 test-picolibc-smoke test-repro

_locked-check: check-foo check-vectors check-manifest check-encoding check-gate-naming
\t@true

check-foo:
\t@true

check-vectors:
\t@true

check-manifest:
\t@true

check-encoding:
\t@true

check-gate-naming:
\t@true

test-codegen:
\t@true
"""


def _fixture_cases() -> list[tuple[str, str, str]]:
    good = _fixture_good()
    l1_line = "_locked-check: check-foo check-vectors check-manifest check-encoding check-gate-naming"
    cases: list[tuple[str, str, str]] = [
        (
            "L1 non-check prerequisite",
            good.replace(l1_line, "_locked-check: validate-foo check-vectors check-manifest check-encoding check-gate-naming"),
            "N1:",
        ),
        (
            "L1 duplicate prerequisite",
            good.replace(l1_line, l1_line + " check-vectors"),
            "N1: duplicate",
        ),
        (
            "top-level test-foo",
            good + "\ntest-foo:\n\t@true\n",
            "N3:",
        ),
        (
            "top-level validate-foo",
            good + "\nvalidate-foo:\n\t@true\n",
            "N2:",
        ),
        (
            "top-level foo-check",
            good + "\nfoo-check:\n\t@true\n",
            "N2:",
        ),
        (
            "retired validate-vectors returns",
            good + "\nvalidate-vectors:\n\t@true\n",
            "N4:",
        ),
        (
            "retired manifest-check returns",
            good + "\nmanifest-check:\n\t@true\n",
            "N4:",
        ),
        (
            "retired validate-encoding returns",
            good + "\nvalidate-encoding:\n\t@true\n",
            "N4:",
        ),
        (
            "new target missing (check-vectors)",
            good.replace("check-vectors:\n\t@true\n", ""),
            "N5: required new target missing",
        ),
        (
            "new target not in L1 (check-encoding)",
            good.replace(l1_line, l1_line.replace(" check-encoding", "")),
            "N5: required new target not in _locked-check",
        ),
        (
            "GATE_LOCKED_TARGETS += retired target (continued)",
            good + "\nGATE_LOCKED_TARGETS += \\\n    validate-vectors\n",
            "N4: retired target names still present",
        ),
        (
            "GATE_LOCKED_TARGETS += forbidden *-check",
            good + "\nGATE_LOCKED_TARGETS += foo-check\n",
            "N2: forbidden top-level target names",
        ),
        (
            "GATE_LOCKED_TARGETS += non-whitelist test-*",
            good + "\nGATE_LOCKED_TARGETS += test-foo\n",
            "N3: top-level test-* targets outside whitelist",
        ),
        (
            "GATE_LOCKED_TARGETS += duplicate entry",
            good + "\nGATE_LOCKED_TARGETS += test-codegen\n",
            "N6: duplicate GATE_LOCKED_TARGETS entries",
        ),
        (
            "GATE_LOCKED_TARGETS := overrides value",
            good.replace(
                "GATE_LOCKED_TARGETS = test-codegen test-elf test-m6 \\\n"
                "                      test-picolibc-smoke test-repro",
                "GATE_LOCKED_TARGETS := validate-vectors",
            ),
            "N4: retired target names still present",
        ),
        (
            "GATE_LOCKED_TARGETS += plain non-check target",
            good + "\nGATE_LOCKED_TARGETS += foo\n",
            "N7: GATE_LOCKED_TARGETS target in unsupported target class",
        ),
    ]
    return cases


def self_test() -> int:
    total = 0
    failed = 0
    with tempfile.TemporaryDirectory(prefix="check-gate-naming-") as tmp:
        tmpdir = Path(tmp)
        good_path = tmpdir / "Makefile"
        good_path.write_text(_fixture_good(), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--makefile", str(good_path)],
            capture_output=True, text=True,
        )
        total += 1
        if proc.returncode != 0:
            failed += 1
            print(f"  FAIL  fixture good control rc={proc.returncode}")
        else:
            print("  PASS  fixture good control rc=0")
        for name, text, expected in _fixture_cases():
            case_path = tmpdir / "Makefile"
            case_path.write_text(text, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--makefile", str(case_path)],
                capture_output=True, text=True,
            )
            output = proc.stdout + proc.stderr
            ok = proc.returncode == 1 and expected in output
            total += 1
            if ok:
                print(f"  PASS  {name} (rc={proc.returncode}, {expected})")
            else:
                failed += 1
                print(
                    f"  FAIL  {name} (rc={proc.returncode}, expected {expected})"
                )
        legal_path = tmpdir / "Makefile"
        legal_path.write_text(
            _fixture_good() + "\nGATE_LOCKED_TARGETS += \\\n    check-extra\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--makefile", str(legal_path)],
            capture_output=True, text=True,
        )
        total += 1
        if proc.returncode == 0:
            print("  PASS  GATE_LOCKED_TARGETS += legal check-* append (rc=0)")
        else:
            failed += 1
            print(
                f"  FAIL  GATE_LOCKED_TARGETS += legal check-* append "
                f"(rc={proc.returncode})"
            )
    print(f"check-gate-naming self-test: {total - failed}/{total} passed")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--makefile", type=Path, default=DEFAULT_MAKEFILE)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    return run_check(args.makefile)


if __name__ == "__main__":
    raise SystemExit(main())
