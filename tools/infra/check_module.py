#!/usr/bin/env python3
"""Module-level gate runner: ``make check-module COMPONENT=<c> TASK_ID=<id>``.

One task tests one component against **its own** source/build/install trees
(m20-infra-004, user ruling 2026-11-28):

  * source  = ``<work_root>/private/<id>/source/<source_component>``
  * build   = ``<work_root>/private/<id>/build/<component>`` (LLVM_BUILD /
              QEMU_BUILD / GEM5_BUILD, see ``tools/infra/module_gates.toml``)
  * install = ``<work_root>/private/<id>/install`` (exported as
              ``DADAO_INSTALL_ROOT``; prepared by ``install-host-private``)
  * lock    = ``<work_root>/private/<id>/gate.lock`` — a module run serializes
              with itself, not with shared L2/L3 runs.

The component -> gate mapping is **data** (``tools/infra/module_gates.toml``).
Every target it names must exist in the Makefile; a typo is rc=2 (fail-closed),
never a silently empty run.

Safety checks (each has a reachable FAIL):
  1. the install root must not be the shared root (or inside it) — module gates
     may not read the shared install root;
  2. the component's own artifacts (llvm-mc for llvm, qemu-system-dadao for
     qemu, gem5.opt + dadao-decode-test for gem5) must be real files in the
     private root, not inherited symlinks;
  3. the shared root's binary md5s must be identical before and after the run.

gem5 verdict is **content-level**, never md5-based: the gates run the decode
assertion harness and the Tiny FS case, and this runner prints
``gem5.opt --build-info`` plus the ``dadao-decode-test`` summary.  A relink
changes gem5.opt's md5 without changing either result (m20-gem5-005).

chipyard has no private install and no module gates: it is refused (rc=2) with
the on-demand four-way command instead of a vacuous PASS.

Usage:
    python3 tools/infra/check_module.py validate
    python3 tools/infra/check_module.py run --component <c> --task-id <id>
Exit: 0 = all gates green, 2 = usage/mapping/install-root refusal, else gate rc.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MAKEFILE = REPO / "Makefile"
MODULE_GATES = REPO / "tools" / "infra" / "module_gates.toml"
COMPONENT_MANIFEST = REPO / "manifests" / "components.lock.toml"
INSTALL_MANIFEST = REPO / "manifests" / "install-dirs.lock.toml"

# Install-root-relative artifacts each component owns (real files in the
# private root; every other entry is inherited as a symlink by design).
# gem5's products live in its source/build trees; the private root keeps real
# copies as guards only (see private_install.install_gem5).
OWNED_ARTIFACTS = {
    "llvm": ("cross-toolchain/bin/llvm-mc",),
    "qemu": ("cross-toolchain/bin/qemu-system-dadao",),
    "gem5": ("host-tools/bin/gem5.opt", "host-tools/bin/dadao-decode-test"),
}
# The cross-toolchain tools every private root must expose to a gate (gem5 runs
# its Tiny FS case with this toolchain; the other two own one of them).
ALL_TOOLS = ("llvm-mc", "qemu-system-dadao")
SHARED_MD5_FILES = (
    "cross-toolchain/bin/llvm-mc",
    "cross-toolchain/bin/qemu-system-dadao",
    "cross-toolchain/bin/ld.lld",
    "cross-toolchain/bin/llvm-nm",
    "cross-toolchain/bin/llvm-objcopy",
    "host-tools/bin/lli",
    "cross-toolchain/share/dadao/cfx-aliases.txt",
)
CHIPYARD_REFUSAL = (
    "COMPONENT=chipyard is not supported: its Verilator products are built "
    "inside the source tree and the drivers hardcode the shared source path "
    "(no install-root consumer, no build_var); there is no private install. "
    "Run the chipyard platform leg on demand: "
    "python3 idl/tools/idl_four_way.py --platforms chipyard"
)


def load_mapping() -> dict:
    with MODULE_GATES.open("rb") as stream:
        return tomllib.load(stream)


def work_root() -> str:
    with COMPONENT_MANIFEST.open("rb") as stream:
        return tomllib.load(stream).get("work_root", ".work")


def shared_root() -> Path:
    with INSTALL_MANIFEST.open("rb") as stream:
        sdk = tomllib.load(stream)["sdk_dir"]
    return (REPO / sdk).resolve()


def makefile_targets() -> set[str]:
    """Target names really defined by the Makefile (literal + .PHONY + gate-locked).

    ``GATE_LOCKED_TARGETS`` members only get a generated rule via ``$(eval)``, so
    they are collected from the variable (and from ``.PHONY``) rather than from a
    literal ``name:`` line.
    """
    # Join backslash-continued lines first: .PHONY and GATE_LOCKED_TARGETS are
    # spread over several physical lines.
    text = MAKEFILE.read_text(encoding="utf-8").replace("\\\n", " ")
    names: set[str] = set()
    for line in text.splitlines():
        if line.startswith((" ", "\t", "#")):
            continue
        match = re.match(r"^([A-Za-z0-9_./%+-]+)\s*:(?!=)", line)
        if match:
            names.add(match.group(1))
    for match in re.finditer(r"^\.PHONY:(.*)$", text, re.MULTILINE):
        names.update(match.group(1).split())
    for match in re.finditer(r"^GATE_LOCKED_TARGETS\s*=\s*(.*)$", text, re.MULTILINE):
        names.update(match.group(1).split())
    names.update(f"_locked-{n}" for n in list(names))
    return names


def validate(mapping: dict) -> list[str]:
    problems: list[str] = []
    if mapping.get("format") != 1:
        problems.append(f"module_gates.toml: format must be 1, got {mapping.get('format')!r}")
    components = mapping.get("component")
    if not isinstance(components, dict) or not components:
        return problems + ["module_gates.toml: no [component.<name>] sections"]
    targets = makefile_targets()
    for name, section in sorted(components.items()):
        for key in ("gates", "prereqs"):
            for target in section.get(key, []):
                if target not in targets:
                    problems.append(
                        f"[component.{name}] {key}: target {target!r} is not defined in Makefile")
        if section.get("gates") and not section.get("build_var"):
            problems.append(f"[component.{name}] has gates but no build_var")
        if section.get("build_var") and not section.get("source_component"):
            problems.append(f"[component.{name}] has build_var but no source_component")
    return problems


def md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def shared_snapshot(shared: Path) -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for rel in SHARED_MD5_FILES:
        path = shared / rel
        snapshot[rel] = md5(path) if path.is_file() else "MISSING"
    return snapshot


def refuse(message: str) -> None:
    print(f"check-module: ERROR: {message}", file=sys.stderr)
    raise SystemExit(2)


def run_make(target: str, env: dict) -> int:
    cmd = ["make", "--no-print-directory", target]
    print(f"[check-module] $ {' '.join(cmd)}", flush=True)
    result = subprocess.run(cmd, cwd=str(REPO), env=env)
    print(f"[check-module] target={target} rc={result.returncode}", flush=True)
    return result.returncode


def gem5_content_probe(source_component: Path, build_dir: Path) -> list[str]:
    """Run gem5's content-level criteria (md5 is not a verdict).

    * ``<GEM5_SRC>/build/DADAO/gem5.opt --build-info`` — the binary really is
      a working gem5, regardless of the embedded build timestamp;
    * ``<GEM5_BUILD>/dadao-decode-test`` — the 264-row contract harness exits 0
      and its summary reports ``failures 0`` (positive/negative/legality counts
      are printed as delivered by the harness, never hardcoded here).

    Returns the failure descriptions (empty = green).
    """
    problems: list[str] = []
    gem5_opt = source_component / "build/DADAO/gem5.opt"
    decode = build_dir / "dadao-decode-test"
    print("  gem5 content criteria (md5 recorded, not the verdict):")
    if not gem5_opt.is_file():
        problems.append(f"gem5.opt missing at {gem5_opt}")
    else:
        try:
            out = subprocess.run([str(gem5_opt), "--build-info"],
                                 capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            problems.append(f"gem5.opt --build-info failed: {exc}")
        else:
            line = next((l for l in out.stdout.splitlines()
                         if l.startswith("gem5 version")), "")
            print(f"    gem5.opt --build-info: rc={out.returncode} {line}")
            if out.returncode != 0 or not line:
                problems.append(
                    f"gem5.opt --build-info rc={out.returncode} (no version line)")
    if not decode.is_file() or decode.is_symlink():
        problems.append(f"dadao-decode-test is not a real file at {decode}")
    else:
        try:
            out = subprocess.run([str(decode)], capture_output=True, text=True,
                                 timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            problems.append(f"dadao-decode-test failed: {exc}")
        else:
            summary = next((l for l in out.stdout.splitlines()
                            if l.startswith("summary:")), "")
            print(f"    dadao-decode-test: rc={out.returncode} {summary}")
            if out.returncode != 0 or "failures 0" not in summary:
                problems.append(
                    f"dadao-decode-test rc={out.returncode} (no 'failures 0' summary)")
    return problems


def cmd_validate() -> int:
    problems = validate(load_mapping())
    if problems:
        for problem in problems:
            print(f"check-module-gates: FAIL: {problem}", file=sys.stderr)
        return 2
    mapping = load_mapping()
    count = sum(len(s.get("gates", [])) for s in mapping["component"].values())
    print(f"check-module-gates: PASS — {len(mapping['component'])} components, "
          f"{count} gate targets, all defined in Makefile")
    return 0


def cmd_run(component: str, task_id: str) -> int:
    if not re.fullmatch(r"[A-Za-z0-9._-]+", task_id or ""):
        refuse(f"invalid TASK_ID {task_id!r} (use [A-Za-z0-9._-]+)")

    mapping = load_mapping()
    problems = validate(mapping)
    if problems:
        for problem in problems:
            print(f"check-module: FAIL: {problem}", file=sys.stderr)
        return 2
    section = mapping["component"].get(component)
    if section is None:
        refuse(f"unknown COMPONENT {component!r}; known: {', '.join(sorted(mapping['component']))}")
    if component == "chipyard":
        refuse(CHIPYARD_REFUSAL)
    gates = section.get("gates", [])
    if not gates:
        refuse(
            f"COMPONENT={component} has no module gates in tools/infra/module_gates.toml; "
            "run its platform leg on demand (see the task book's mapping section)")

    private_root = (REPO / work_root() / "private" / task_id).resolve()
    source_root = private_root / "source"
    source_component = private_root / "source" / section["source_component"]
    build_dir = private_root / "build" / component
    default_install = private_root / "install"
    shared = shared_root()

    if not source_component.is_dir():
        refuse(f"private source tree {source_component} missing — run "
               f"`tools/infra/private_source.sh {section['source_component']} {task_id}` first")
    if not build_dir.is_dir():
        refuse(f"private build tree {build_dir} missing — build the component into it first")
    if not default_install.is_dir():
        refuse(f"private install root {default_install} missing — run "
               f"`make install-host-private COMPONENT={component} TASK_ID={task_id}` first")

    env_install = os.environ.get("DADAO_INSTALL_ROOT")
    if env_install:
        if not Path(env_install).is_absolute():
            refuse(f"DADAO_INSTALL_ROOT={env_install!r} is not absolute")
        install = Path(env_install).resolve()
    else:
        install = default_install
    if install == shared or shared in install.parents:
        refuse(
            f"install root {install} is the shared root (or inside it): module gates "
            "must run against the task's private root; unset DADAO_INSTALL_ROOT or "
            f"point it at {default_install}")
    if install != default_install:
        print(f"[check-module] WARNING: using non-default install root {install}",
              file=sys.stderr)

    if component not in OWNED_ARTIFACTS:
        refuse(f"COMPONENT={component} has no owned-artifact mapping in "
               "tools/infra/check_module.py; add it before enabling module gates")
    owned_rels = OWNED_ARTIFACTS[component]
    for rel in owned_rels:
        owned = install / rel
        if not owned.is_file() or owned.is_symlink():
            refuse(f"{owned} is not a private regular file — run install-host-private again")
    for tool in ALL_TOOLS:
        if not (install / "cross-toolchain/bin" / tool).is_file():
            refuse(f"tool {tool} missing from the private install root {install}")

    before = shared_snapshot(shared)
    missing_shared = [rel for rel, value in before.items() if value == "MISSING"]
    if missing_shared:
        refuse(f"shared install root {shared} is incomplete: {', '.join(missing_shared)}")
    print(f"[check-module] component={component} task={task_id}")
    print(f"  source:  {source_root}")
    print(f"  build:   {build_dir}")
    print(f"  install: {install}")
    print(f"  gates:   {', '.join(gates)}")
    print(f"  prereqs: {', '.join(section.get('prereqs', [])) or '-'}")
    for rel in owned_rels:
        path = install / rel
        print(f"  owned {rel}: realpath={path.resolve()} md5={md5(path)}")
    for tool in ALL_TOOLS:
        path = install / "cross-toolchain/bin" / tool
        rel = f"cross-toolchain/bin/{tool}"
        owner = "owned" if rel in owned_rels else "inherited"
        print(f"  {tool}: {path} realpath={path.resolve()} md5={md5(path)} ({owner})")

    env = dict(os.environ)
    env["DADAO_INSTALL_ROOT"] = str(install)
    env["DADAO_MODULE_INSTALL_ROOT"] = str(install)
    env["DADAO_SOURCE_ROOT"] = str(source_root)
    env[section["build_var"]] = str(build_dir)
    env["GATE_LOCK"] = str(private_root / "gate.lock")
    # A nested make would otherwise try to reuse this make's jobserver fds.
    env.pop("MAKEFLAGS", None)
    env.pop("MFLAGS", None)

    failures: list[str] = []
    for target in section.get("prereqs", []):
        if run_make(target, env) != 0:
            failures.append(target)
            break
    if not failures:
        for target in gates:
            if run_make(target, env) != 0:
                failures.append(target)

    if component == "gem5":
        failures.extend(gem5_content_probe(source_component, build_dir))

    after = shared_snapshot(shared)
    print("[check-module] private tool paths after the run:")
    for rel in owned_rels:
        path = install / rel
        print(f"  owned {rel}: md5={md5(path)}")
    for tool in ALL_TOOLS:
        path = install / "cross-toolchain/bin" / tool
        print(f"  {tool}: {path} md5={md5(path)}")
    for rel, value in before.items():
        marker = "PASS" if after[rel] == value else "FAIL"
        print(f"  shared {rel}: before={value} after={after[rel]} [{marker}]")
        if after[rel] != value:
            failures.append(f"shared {rel} changed")

    if failures:
        print(f"check-module: FAIL — {', '.join(failures)}", file=sys.stderr)
        return 1
    print(f"check-module: PASS — {component} gates green against {install}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    run = sub.add_parser("run")
    run.add_argument("--component", required=True)
    run.add_argument("--task-id", required=True)
    args = ap.parse_args(argv)
    if args.command == "validate":
        return cmd_validate()
    return cmd_run(args.component, args.task_id)


if __name__ == "__main__":
    raise SystemExit(main())
