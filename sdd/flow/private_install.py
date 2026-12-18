#!/usr/bin/env python3
"""Install one component's artifacts into a task-private install root.

Why (user ruling 2026-11-28): a module gate must read the
binaries built from *that task's* source tree, not the shared install root.
The consumer side is a single absolute path per tool (``$(HOST_TOOLCHAIN_BIN)/
llvm-mc``), so the private root is a **full symlink mirror** of the shared root:
entries the component does not own are ``ln -s`` back to the shared root (they
are only read), the component's own artifacts are real files written here.

Components:

  * ``llvm`` / ``qemu`` — own installed binaries under
    ``cross-toolchain/bin``; the rest of the root is inherited by symlink.
  * ``gem5`` — the build products live in the gem5 *source tree*
    (``<GEM5_SRC>/build/DADAO/gem5.opt``) and its build tree
    (``<GEM5_BUILD>/dadao-decode-test``), not in an install root.  Its gates
    read those trees through ``DADAO_SOURCE_ROOT``/``GEM5_BUILD``; the private
    root only mirrors the shared llvm toolchain and keeps real copies of the
    two gem5 artifacts as guards (md5 is recorded, never used as the verdict:
    relinking embeds a fresh timestamp).
  * ``chipyard`` — explicitly refused (rc=2).  Its Verilator products are
    built inside the source tree and every driver hardcodes the shared source
    path: there is no install-root consumer and no private install to make.

The mirror deliberately does **not** inherit ``tdd/`` (test artifacts) or
``writers/`` (writer-guard state): gates must write those into the private root
(the Makefile derives both from ``$(SDK_DIR)``, i.e. ``DADAO_INSTALL_ROOT``).

Guards:
  * the target root is compared by resolved path with the shared root; writing
    the shared root is refused (rc=2) unless ``DADAO_SHARED_INSTALL_OWNER`` is a
    non-empty token (the caller's self-attestation "I am the only writer";
    merge action only). Same style as 's
    ``DADAO_SHARED_SOURCE_OWNER``.
  * ``--task-id`` is restricted to ``[A-Za-z0-9._-]+`` so it cannot escape
    ``<work_root>/private/``.

Owned artifacts are installed from the build tree named on the command line
(the Makefile passes its live ``HOST_LLVM_TOOLS``/``HOST_LLVM_TOOL_SYMLINKS``,
so the tool list has one source of truth).  Large files are hard-linked when
the filesystem allows it (a private directory entry, not a symlink; falls back
to a copy across devices).

Usage (the Makefile target passes all component inputs):
    make install-host-private COMPONENT=llvm|qemu|gem5 TASK_ID=<id>
Exit: 0 = installed, 2 = usage/guard refusal, 1 = install failure.
"""
from __future__ import annotations

import argparse
import contextlib
import errno
import io
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import manifest_data

REPO = Path(__file__).resolve().parents[2]
TOKEN_ENV = "DADAO_SHARED_INSTALL_OWNER"
PRIVATE_ONLY = ("tdd", "writers")  # never inherited from the shared root

LIT_LAUNCHER = """#!/usr/bin/env python3
# DADAO install-root lit launcher: the lit package is installed in ../share/lit
import os
import sys

_prefix = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_prefix, "share", "lit"))

from lit.main import main

if __name__ == "__main__":
    main()
"""


def fail(message: str, code: int = 1) -> None:
    print(f"install-host-private: {message}", file=sys.stderr)
    raise SystemExit(code)


def shared_install_root() -> Path:
    """The shared SDK root, from the manifest (never from ``DADAO_INSTALL_ROOT``)."""
    sdk = manifest_data.load_install_dirs(REPO)["sdk_dir"]
    return (REPO / sdk).resolve()


def work_root() -> str:
    return manifest_data.load_work_root(REPO)


def _remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():  # pragma: no cover - sockets/fifos are not expected here
        path.unlink()


def _symlink(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    _remove(dst)
    os.symlink(src, dst)


def _place_file(src: Path, dst: Path) -> None:
    """Install ``src`` at ``dst`` as a real directory entry (hardlink or copy).

    ``src`` may be a symlink in the build tree (``bin/clang -> clang-NN``);
    resolve it first so the private entry is a real executable, not a second
    symlink whose target does not exist under the private root (`cp -L`
    semantics in ``install-host``).
    """
    if not src.is_file():
        fail(f"missing build product {src}")
    src = src.resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    _remove(dst)
    tmp = dst.with_name(f"{dst.name}.tmp.{os.getpid()}")
    _remove(tmp)
    try:
        os.link(src, tmp)
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.EPERM, errno.EMLINK, errno.EACCES):
            raise
        shutil.copy2(src, tmp)
    os.replace(tmp, dst)


def _place_dir(src: Path, dst: Path) -> None:
    if not src.is_dir():
        fail(f"missing build directory {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    _remove(dst)
    tmp = dst.with_name(f"{dst.name}.tmp.{os.getpid()}")
    _remove(tmp)
    shutil.copytree(src, tmp, symlinks=True)
    os.replace(tmp, dst)


def _place_symlink(target: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    _remove(dst)
    os.symlink(target, dst)


def mirror_shared(shared: Path, root: Path, owned: set[str]) -> int:
    """Mirror ``shared`` into ``root``: owned entries skipped, the rest symlinked."""

    def is_owned(rel: str) -> bool:
        return rel in owned

    def has_owned_below(rel: str) -> bool:
        prefix = f"{rel}/" if rel else ""
        return any(o != rel and o.startswith(prefix) for o in owned)

    count = 0

    def walk(rel: str) -> None:
        nonlocal count
        src = shared / rel if rel else shared
        dst = root / rel if rel else root
        if is_owned(rel):
            return  # the component writes this entry below
        if not src.is_dir() or src.is_symlink():
            _symlink(src, dst)
            count += 1
            return
        if has_owned_below(rel):
            dst.mkdir(parents=True, exist_ok=True)
            for child in sorted(src.iterdir()):
                if not rel and child.name in PRIVATE_ONLY:
                    continue
                walk(f"{rel}/{child.name}" if rel else child.name)
        else:
            _symlink(src, dst)
            count += 1

    walk("")
    return count


def owned_paths(args: argparse.Namespace) -> set[str]:
    """Install-root-relative paths this component owns (files and directories)."""
    owned: set[str] = set()
    if args.component == "qemu":
        owned.update({
            "cross-toolchain/bin/qemu-system-dadao",
            "cross-toolchain/bin/qemu-dadao",
        })
        return owned
    if args.component == "gem5":
        # host-only products; the install root never feeds them back to a gate.
        # They are staged as real files so "owned" stays checkable (md5 is only
        # recorded: a relink changes it without changing the behaviour).
        owned.update({
            "host-tools/bin/gem5.opt",
            "host-tools/bin/dadao-decode-test",
        })
        return owned

    # llvm: everything `install-host` stages from LLVM_BUILD/COMPILER_RT_BUILD
    # (see the HOST_LLVM_TOOLS / HOST_LLVM_TOOL_SYMLINKS variables in Makefile).
    for tool in args.llvm_tools:
        owned.add(f"cross-toolchain/bin/{tool}")
    owned.add("cross-toolchain/bin/lld")
    for pair in args.llvm_symlinks:
        owned.add(f"cross-toolchain/bin/{pair.split(':', 1)[0]}")
    owned.add("cross-toolchain/bin/llvm-lit")
    owned.add("cross-toolchain/share/lit")
    owned.add(f"cross-toolchain/lib/clang/{args.clang_ver}/include")
    owned.add(f"cross-toolchain/lib/clang/{args.builtins_rel}")
    owned.add("cross-toolchain/share/dadao/cfx-aliases.txt")
    owned.add("host-tools/bin/lli")
    return owned


def install_llvm(args: argparse.Namespace, root: Path) -> list[str]:
    steps: list[str] = []
    build = Path(args.llvm_build).resolve()
    for tool in args.llvm_tools:
        _place_file(build / "bin" / tool, root / "cross-toolchain/bin" / tool)
        steps.append(f"bin/{tool}")
    _place_file(build / "bin/lld", root / "cross-toolchain/bin/lld")
    steps.append("bin/lld")
    for pair in args.llvm_symlinks:
        link, target = pair.split(":", 1)
        _place_symlink(target, root / "cross-toolchain/bin" / link)
        steps.append(f"bin/{link} -> {target}")
    launcher = root / "cross-toolchain/bin/llvm-lit"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text(LIT_LAUNCHER, encoding="utf-8")
    launcher.chmod(0o755)
    steps.append("bin/llvm-lit")
    # Same shape and refresh as `install-host`: it wipes <prefix>/share/lit and
    # re-copies, so <prefix>/share/lit/lit is the package the launcher puts on
    # sys.path (a single `lit` level would not import).
    lit_dir = root / "cross-toolchain/share/lit"
    _remove(lit_dir)
    _place_dir(Path(args.lit_src).resolve(), lit_dir / "lit")
    steps.append("share/lit/lit")
    _place_dir(Path(args.clang_headers).resolve(),
               root / f"cross-toolchain/lib/clang/{args.clang_ver}/include")
    steps.append("lib/clang/<ver>/include")
    _place_file(Path(args.builtins_src).resolve(),
                root / f"cross-toolchain/lib/clang/{args.builtins_rel}")
    steps.append("lib/clang/<ver>/lib/.../builtins.a")
    _place_file(Path(args.cfx_src).resolve(),
                root / "cross-toolchain/share/dadao/cfx-aliases.txt")
    steps.append("share/dadao/cfx-aliases.txt")
    _place_file(build / "bin/lli", root / "host-tools/bin/lli")
    steps.append("host-tools/bin/lli")
    return steps


def install_qemu(args: argparse.Namespace, root: Path) -> list[str]:
    build = Path(args.qemu_build).resolve()
    steps = []
    for tool in ("qemu-system-dadao", "qemu-dadao"):
        _place_file(build / tool, root / "cross-toolchain/bin" / tool)
        steps.append(f"bin/{tool}")
    return steps


def install_gem5(args: argparse.Namespace, root: Path) -> list[str]:
    """Stage gem5's two source-tree build products as private guards.

    The paths are the true producers (``build_gem5.py`` / ``check_decode.py``);
    this function never guesses a build layout.  ``gem5.opt`` is the SCons
    product inside the worktree, ``dadao-decode-test`` is the standalone C++17
    harness written into ``GEM5_BUILD``.  Both must already exist: install only
    stages, it never builds (missing products are rc=2 with the command to run).
    """
    source = Path(args.gem5_src).resolve()
    build = Path(args.gem5_build).resolve()
    products = {
        "host-tools/bin/gem5.opt": source / "build/DADAO/gem5.opt",
        "host-tools/bin/dadao-decode-test": build / "dadao-decode-test",
    }
    missing = {rel: src for rel, src in products.items() if not src.is_file()}
    if missing:
        detail = ", ".join(f"{rel} <- {src}" for rel, src in missing.items())
        fail(
            f"gem5 build products missing ({detail}); run "
            f"`make build-gem5 GEM5_SRC={source} GEM5_BUILD={build}` and "
            f"`make check-gem5-decode GEM5_SRC={source} GEM5_BUILD={build}` "
            "first (install-host-private only stages, it does not build)",
            2,
        )
    steps = []
    for rel, src in products.items():
        _place_file(src, root / rel)
        steps.append(rel)
    return steps


def guard_install_root(
    root: Path, shared: Path, task_private: Path, *, sandbox: bool
) -> None:
    """Refuse dangerous install roots before any staging/removal happens."""
    repo = REPO.resolve()
    home = Path.home().resolve()
    if root.parent == root:
        fail(f"refusing dangerous install root {root} (filesystem root)", 2)
    if root == home:
        fail(f"refusing dangerous install root {root} (home directory)", 2)
    if root == repo or root in repo.parents:
        fail(
            f"refusing dangerous install root {root}: equals or is an ancestor "
            "of the repository",
            2,
        )
    if root == shared:
        return
    if shared in root.parents:
        # A root *inside* the shared root would mirror the shared tree into
        # itself; no token can make that meaningful.
        fail(f"private install root {root} must not be inside the shared root {shared}", 2)
    if root in shared.parents:
        # An ancestor target would be removed wholesale and take the shared
        # root (and possibly the repository) with it.
        fail(
            f"refusing install root {root}: it is an ancestor of the shared "
            f"root {shared}",
            2,
        )
    if sandbox:
        return
    if task_private not in root.parents:
        fail(
            f"refusing install root {root}: only paths inside the task-private "
            f"root {task_private} are allowed (or the shared root with {TOKEN_ENV})",
            2,
        )


def self_test() -> int:
    """Guard/install self-check on an isolated sandbox tree."""
    print("private_install --self-test")
    ok = True

    def case(name: str, good: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= good
        print(f"  {'PASS' if good else 'FAIL'}  {name}{(': ' + detail) if detail else ''}")

    def call(argv: list[str]) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            try:
                rc = main(argv)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
        return rc, err.getvalue()

    with tempfile.TemporaryDirectory(prefix="private-install-selftest-") as td:
        base = Path(td).resolve() / "work"
        base.mkdir()
        shared = base / "shared"
        shared.mkdir()
        (shared / "keep.txt").write_text("shared\n", encoding="utf-8")
        build = base / "qemu-build"
        build.mkdir()
        for tool in ("qemu-system-dadao", "qemu-dadao"):
            (build / tool).write_text("bin\n", encoding="utf-8")
            (build / tool).chmod(0o755)
        common = ["--component", "qemu", "--task-id", "selftest",
                  "--shared-root", str(shared), "--qemu-build", str(build)]

        rc, err = call([*common, "--install-root", str(base)])
        case("ancestor of shared root refused (rc=2, tree intact)",
             rc == 2 and (shared / "keep.txt").is_file() and "ancestor" in err,
             f"rc={rc} err={err.strip()!r}")
        rc, err = call([*common, "--install-root", str(shared / "inside")])
        case("inside shared root refused (rc=2)",
             rc == 2 and "inside the shared root" in err,
             f"rc={rc} err={err.strip()!r}")
        rc, err = call([*common, "--install-root", str(shared)])
        case("shared root without token refused (rc=2)",
             rc == 2 and "refusing to install into the shared install root" in err,
             f"rc={rc} err={err.strip()!r}")

        guard_errors = io.StringIO()
        with contextlib.redirect_stderr(guard_errors):
            for label, root in (
                ("repository", REPO.resolve()),
                ("repo ancestor", REPO.resolve().parent),
                ("filesystem root", Path("/")),
            ):
                try:
                    guard_install_root(root, shared, base / "task-private", sandbox=True)
                    case(f"dangerous root refused: {label}", False, f"root={root}")
                except SystemExit as exc:
                    case(f"dangerous root refused: {label}",
                         exc.code == 2, f"rc={exc.code}")

        task_private = base / "task-private"
        nonprivate_err = io.StringIO()
        with contextlib.redirect_stderr(nonprivate_err):
            try:
                guard_install_root(base / "other", shared, task_private, sandbox=False)
                case("non-task-private root refused outside sandbox", False)
            except SystemExit as exc:
                case("non-task-private root refused outside sandbox",
                     exc.code == 2, f"rc={exc.code}")
            try:
                guard_install_root(task_private, shared, task_private, sandbox=False)
                case("task-private root itself refused (strictly inside)", False)
            except SystemExit as exc:
                case("task-private root itself refused (strictly inside)",
                     exc.code == 2, f"rc={exc.code}")

        install_root = task_private / "install"
        rc, err = call([*common, "--install-root", str(install_root)])
        installed = install_root / "cross-toolchain" / "bin" / "qemu-system-dadao"
        inherited = install_root / "keep.txt"
        case("valid sandbox install succeeds",
             rc == 0 and installed.is_file() and inherited.is_symlink(),
             f"rc={rc} err={err.strip()!r}")

        old_env = os.environ.get(TOKEN_ENV)
        os.environ[TOKEN_ENV] = "self-test"
        try:
            rc, err = call([*common, "--install-root", str(shared)])
        finally:
            if old_env is None:
                os.environ.pop(TOKEN_ENV, None)
            else:
                os.environ[TOKEN_ENV] = old_env
        case("shared root with owner token still allowed",
             rc == 0 and (shared / "cross-toolchain" / "bin" / "qemu-system-dadao").is_file(),
             f"rc={rc} err={err.strip()!r}")

    print("private_install --self-test: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--component", choices=("llvm", "qemu", "gem5", "chipyard"),
                    help="required unless --print-root")
    ap.add_argument("--task-id", default="")
    ap.add_argument("--install-root", default=None,
                    help="default: <work_root>/private/<task-id>/install")
    ap.add_argument("--shared-root", default=None,
                    help="shared root to mirror (default: manifest sdk_dir); "
                         "test/sandbox knob only")
    ap.add_argument("--llvm-build", default=".work/build/llvm")
    ap.add_argument("--qemu-build", default=".work/build/qemu")
    # Empty means "the task's own private tree" (same layout as check-module:
    # <work_root>/private/<task-id>/{source/gem5,build/gem5}).  The Makefile
    # only passes them when the caller overrides GEM5_SRC/GEM5_BUILD, so a
    # plain `make install-host-private COMPONENT=gem5` can never silently stage
    # the shared tree's binaries as this task's "owned" guards.
    ap.add_argument("--gem5-src", default="")
    ap.add_argument("--gem5-build", default="")
    ap.add_argument("--llvm-tools", default="")
    ap.add_argument("--llvm-symlinks", default="")
    ap.add_argument("--clang-ver", default="")
    ap.add_argument("--clang-headers", default="")
    ap.add_argument("--builtins-src", default="")
    ap.add_argument("--builtins-rel", default="")
    ap.add_argument("--lit-src", default="")
    ap.add_argument("--cfx-src", default="")
    ap.add_argument("--print-root", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.task_id:
        ap.error("the following arguments are required: --task-id")
    args.llvm_tools = args.llvm_tools.split()
    args.llvm_symlinks = args.llvm_symlinks.split()

    if not re.fullmatch(r"[A-Za-z0-9._-]+", args.task_id):
        fail(f"invalid --task-id {args.task_id!r} (use [A-Za-z0-9._-]+)", 2)

    shared = (Path(args.shared_root).resolve() if args.shared_root
              else shared_install_root())
    root = (Path(args.install_root).resolve() if args.install_root
            else (REPO / work_root() / "private" / args.task_id / "install").resolve())

    if args.component == "gem5" and not args.print_root:
        task_root = REPO / work_root() / "private" / args.task_id
        if not args.gem5_src:
            args.gem5_src = str(task_root / "source" / "gem5")
        if not args.gem5_build:
            args.gem5_build = str(task_root / "build" / "gem5")

    if args.print_root:
        print(root)
        return 0
    if not args.component:
        fail("--component is required (llvm|qemu|gem5)", 2)
    if args.component == "chipyard":
        fail(
            "chipyard is not supported: its Verilator products are built inside "
            "the source tree and the drivers hardcode the shared source path "
            "(no install-root consumer, no build_var), so there is nothing to "
            "install privately. Run its platform leg on demand instead: "
            "python3 idl/tools/idl_four_way.py --platforms chipyard",
            2,
        )

    if not shared.is_dir():
        fail(f"shared install root {shared} does not exist", 2)

    task_private = (REPO / work_root() / "private" / args.task_id).resolve()
    guard_install_root(root, shared, task_private, sandbox=bool(args.shared_root))
    writes_shared = root == shared
    token = os.environ.get(TOKEN_ENV, "").strip()
    if writes_shared and not token:
        fail(
            f"refusing to install into the shared install root {root}: a task "
            "may not write it; set "
            f"{TOKEN_ENV}=<non-empty token> only if this process is the sole "
            "writer (merge action: main-session), or use the default private "
            "root (omit --install-root)", 2)

    if args.component == "llvm":
        missing = [name for name, value in {
            "--llvm-tools": args.llvm_tools,
            "--clang-ver": args.clang_ver,
            "--clang-headers": args.clang_headers,
            "--builtins-src": args.builtins_src,
            "--builtins-rel": args.builtins_rel,
            "--lit-src": args.lit_src,
            "--cfx-src": args.cfx_src,
        }.items() if not value or (isinstance(value, str) and not value.strip())]
        if missing:
            fail(f"llvm install needs {', '.join(missing)} (the Makefile target "
                 "passes them; run it via make, not directly)", 2)
        if not args.builtins_rel.startswith(f"{args.clang_ver}/lib/"):
            fail(f"--builtins-rel {args.builtins_rel!r} is not "
                 f"{args.clang_ver}/lib/... (probe the build-tree clang first)", 2)

    installers = {
        "llvm": install_llvm,
        "qemu": install_qemu,
        "gem5": install_gem5,
    }
    installer = installers[args.component]
    owned = owned_paths(args)
    parent = root.parent
    parent.mkdir(parents=True, exist_ok=True)

    if root == shared:
        # Token holder (merge action): install owned files in place, keep the
        # rest of the shared root untouched.
        steps = installer(args, root)
        mirrored = 0
    else:
        staging = parent / f"{root.name}.new.{os.getpid()}"
        _remove(staging)
        staging.mkdir(parents=True)
        try:
            mirrored = mirror_shared(shared, staging, owned)
            for name in PRIVATE_ONLY:
                (staging / name).mkdir(parents=True, exist_ok=True)
            steps = installer(args, staging)
        except BaseException:
            # A failed install (missing build product, interrupt) must not leave
            # a half-written staging tree behind; the old root is untouched.
            _remove(staging)
            raise
        _remove(root)
        os.replace(staging, root)

    print(f"install-host-private: component={args.component} task={args.task_id}")
    print(f"  shared root (read-only mirror source): {shared}")
    print(f"  private install root: {root}")
    print(f"  inherited symlinks: {mirrored}; owned artifacts: {len(steps)}")
    for step in steps:
        print(f"    + {step}")
    if args.component == "gem5":
        print("  NOTE: gem5 gates read the task's DADAO_SOURCE_ROOT/GEM5_BUILD "
              "trees; this root mirrors the llvm toolchain and keeps the two "
              "gem5 products as owned guards only")
    if writes_shared:
        print(f"  NOTE: wrote the shared root under {TOKEN_ENV} (merge action)")
    print("install-host-private: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
