#!/usr/bin/env python3
"""build_ltp.py — cross-build the LTP subset (m18-linux-006).

LTP is a *locked component* (``manifests/components.lock.toml``): the source
tree under ``.work/source/ltp`` is read-only input, and every DADAO adaptation
is a reviewable patch of ``kernel/ltp/patches`` applied by
``tools/infra/apply_series.py``.  This module never edits the source tree; it
builds the subset out of tree, the way upstream's own build system supports:

    <suite root>/ltp/build            # top_builddir (this module writes it)
      include/mk/config.mk            # generated: CC wrapper, flags, prefixes
      include/mk/features.mk          # no optional tool/feature suite
      include/config.h                # copied from the in-repo data file
      include/lapi/syscalls.h         # upstream generator, run here
      lib/libltp.a                    # the test library
      testcases/.../<prog>            # the programs

Why not ``./configure``: LTP's Autotools ``configure`` is not shipped generated
(only ``configure.ac``) and the machine has no autoconf/automake; it also probes
features by *running* programs, which a cross target cannot do.  So the two
files configure would write are produced here instead, and every feature macro
they carry is asserted by a compile probe (``--check-config``) before it is
trusted -- a macro the target's headers no longer satisfy fails the build
instead of silently selecting a fallback shim.

Link model: static musl, exactly like the kselftest pilot, but with *public*
musl headers only (``include``, ``arch/<arch>``, ``obj/include``).  The internal
include dirs the kselftest wrapper adds (``src/internal``) define ``weak`` as a
macro and break ordinary identifiers; LTP programs are ordinary consumers, so
they get the public set.

Usage:
  python3 kernel/tools/linux/suite/build_ltp.py [--only ID ...] [--check-config]

Exit status: 0 = every requested case built; 1 = at least one case failed to
build (each failure is also in the report); 2 = setup error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.infra import paths as infra_paths       # noqa: E402
from kernel.tools.linux import paths as linux_paths        # noqa: E402
from kernel.tools.linux.suite import suite_cases           # noqa: E402
from kernel.tools.linux.suite import suite_paths           # noqa: E402

COMPONENT = "ltp"
TARGET = "dadao-unknown-elf"
#: In-repo data: the ``config.h`` Autotools would have written for this target.
CONFIG_H = suite_cases.SUITE_DIR / "ltp" / "config.h"
#: Legacy LIO wrapper: needs LTP's old ``test.h`` line discipline only, and no
#: subset case uses it (the modern ``tst_test`` layer calls the syscalls
#: directly).  Filtered explicitly, never silently: the filter is part of the
#: library stamp, so dropping it forces a rebuild.
FILTER_OUT_LIBSRCS = "tlibio.c"

#: Build-time shim for LTP's ``ioctl(fd, LOOP_SET_FD, file_fd)`` (m20-linux-021).
#:
#: GNU/Linux ``ioctl`` is variadic and LTP passes the *integer* fd as the third
#: argument.  DADAO routes variadic arguments by their expression type (ADR-0031
#: D1/D3): the int lands in the data bank while musl's ``ioctl`` (and the kernel's
#: ioctl argmask, bit 2 = address) reads the address bank -- so the loop driver
#: receives garbage and ``fget()`` answers EBADF.  The shim takes the value as an
#: integer (data bank, whatever the caller wrote) and re-issues it through
#: ``syscall(SYS_ioctl, fd, req, (void *)arg)``, whose pointer-typed expression
#: travels in the address bank the kernel expects.  Pointer-taking ioctls are
#: unchanged: the integer round-trip preserves the pointer value.  This is a
#: test-corpus UB workaround, not a kernel semantics change.  It is applied to
#: ``libltp.a`` only (see ``build_library``): the required call site is the
#: library's own ``tst_attach_device()``; test programs keep the plain CFLAGS.
IOCTL_SHIM = """\
#ifndef LTP_IOCTL_SHIM_H
#define LTP_IOCTL_SHIM_H
#include <sys/ioctl.h>
#include <stropts.h>
#include <sys/syscall.h>
extern long syscall(long, ...);
static inline int __ltp_ioctl_abi(int fd, unsigned long req, unsigned long arg)
{
\treturn (int)syscall(SYS_ioctl, fd, req, (void *)arg);
}
#define __LTP_IOCTL2(fd, req) \\
\t__ltp_ioctl_abi((fd), (unsigned long)(req), 0UL)
#define __LTP_IOCTL3(fd, req, arg) \\
\t__ltp_ioctl_abi((fd), (unsigned long)(req), (unsigned long)(arg))
#define __LTP_IOCTL_PICK(_1, _2, _3, NAME, ...) NAME
#define ioctl(...) \\
\t__LTP_IOCTL_PICK(__VA_ARGS__, __LTP_IOCTL3, __LTP_IOCTL2)(__VA_ARGS__)
#endif
"""


#: Compile probes behind the ``HAVE_*`` macros this build depends on.  A macro
#: that claims a capability the target headers do not have is a setup error.
PROBES = {
    "HAVE_ATOMIC_MEMORY_MODEL":
        "#include <stdint.h>\nint32_t f(int32_t *v){return __atomic_add_fetch(v,1,5);}\n",
    "HAVE_STRUCT_FILE_HANDLE":
        "#include <fcntl.h>\nstruct file_handle *p; int main(void){return p != 0;}\n",
    "HAVE_SYS_TIMERFD_H":
        "#include <sys/timerfd.h>\nint main(void){return TFD_CLOEXEC;}\n",
    "HAVE_TIMERFD_CREATE":
        "#include <sys/timerfd.h>\nint main(void){return timerfd_create(0,0);}\n",
    "HAVE_TIMERFD_SETTIME":
        "#include <sys/timerfd.h>\nint main(void){return (long)timerfd_settime;}\n",
    "HAVE_TIMERFD_GETTIME":
        "#include <sys/timerfd.h>\nint main(void){return (long)timerfd_gettime;}\n",
    "HAVE_FALLOCATE":
        "#define _GNU_SOURCE\n#include <fcntl.h>\nint main(void){return fallocate(0,0,0,0);}\n",
    "HAVE_SETNS":
        "#define _GNU_SOURCE\n#include <sched.h>\nint main(void){return setns(0,0);}\n",
    "HAVE_STRUCT_LOOP_CONFIG":
        "#include <linux/loop.h>\nstruct loop_config *p; int main(void){return p != 0;}\n",
    "HAVE_PREADV":
        "#include <sys/uio.h>\nint main(void){return preadv(0,0,0,0);}\n",
    "HAVE_PWRITEV":
        "#include <sys/uio.h>\nint main(void){return pwritev(0,0,0,0);}\n",
    "HAVE_PREADV2":
        "#define _GNU_SOURCE\n#include <sys/uio.h>\nint main(void){return preadv2(0,0,0,0,0);}\n",
    "HAVE_PWRITEV2":
        "#define _GNU_SOURCE\n#include <sys/uio.h>\nint main(void){return pwritev2(0,0,0,0,0);}\n",
}

FEATURES_MK = """\
# Generated by kernel/tools/linux/suite/build_ltp.py (runtime artefact).
# No optional tool or sub-suite is used by the DADAO subset.
WITH_EXPECT := 0
WITH_PERL := 0
WITH_PYTHON := 0
METADATA_GENERATOR := 0
WITH_METADATA := 0
WITH_METADATA_HTML := 0
WITH_METADATA_PDF := 0
WITH_OPEN_POSIX_TESTSUITE := 0
WITH_KVM_TESTSUITE := 0
"""


class SetupError(RuntimeError):
    """Missing prerequisite / unusable input (exit 2)."""


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------
# source tree
# ---------------------------------------------------------------------------

def ltp_source() -> Path:
    source = linux_paths.component_source_dir(COMPONENT)
    if not (source / "lib" / "tst_test.c").is_file():
        raise SetupError(f"{source} is not the LTP tree — run 'make fetch' first")
    return source


def _git(source: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(source), *args],
                          capture_output=True, text=True)


def locked_component() -> dict:
    import tomllib
    lock = _REPO_ROOT / "manifests" / "components.lock.toml"
    with lock.open("rb") as stream:
        data = tomllib.load(stream)
    for component in data.get("component", []):
        if component.get("name") == COMPONENT:
            return component
    raise SetupError(f"{lock.name} has no {COMPONENT} component")


def series_entries() -> list[str]:
    """Non-comment lines of ``kernel/ltp/series`` (the expected commit count)."""
    lock = locked_component()
    series = _REPO_ROOT / lock["patch_series"]
    if not series.is_file():
        raise SetupError(f"{series} is missing (docs/Process-01 §2)")
    return [line.strip() for line in series.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")]


def source_state(source: Path) -> dict:
    """``(head, base, ahead, dirty)`` + the E1 judgement for the locked tree.

    The build consumes exactly ``base + patch series``; anything else (a dirty
    tree, a manually checked-out commit, a different patch count) would make the
    recorded binaries unattributable, so it is a setup error.
    """
    lock = locked_component()
    base = lock["commit"]
    head = _git(source, "rev-parse", "HEAD").stdout.strip()
    count = _git(source, "rev-list", "--count", f"{base}..HEAD").stdout.strip()
    dirty = _git(source, "status", "--porcelain=v1").stdout.strip()
    expected = 1 if series_entries() else 0
    problems = []
    if dirty:
        raise SetupError(
            f"{source} is dirty (uncommitted changes); the suite must build the "
            f"locked+patched tree — see docs/Process-01 §6.1")
    if not count.isdigit():
        problems.append(f"cannot count {base[:12]}..HEAD")
    elif int(count) != expected:
        problems.append(
            f"HEAD is base+{int(count)} but the series has {len(series_entries())} "
            f"patch(es) (expected base+{expected}); run `make fetch` + "
            f"`apply_series.py --component {COMPONENT}`")
    if problems:
        raise SetupError("; ".join(problems))
    return {"base": base, "head": head, "patches": expected}


# ---------------------------------------------------------------------------
# build tree: wrapper + configure files
# ---------------------------------------------------------------------------

def _tool(name: str) -> Path:
    path = linux_paths.toolchain_bin() / name
    if not path.is_file():
        raise SetupError(f"{path} not found — run 'make install-host' first")
    return path


def write_cc_wrapper() -> Path:
    """Static-musl cross CC for LTP programs (public musl headers only)."""
    clang = _tool("clang")
    # 045 新 sysroot（musl → .dadao/dadao-linux-musl）：生成脚本里不得再出现
    # `.work`；public 头（arch/<arch>、arch/generic、include）随 sysroot 安装。
    musl = infra_paths.target_sysroot_dir()
    for rel in ("lib/crt1.o", "lib/libc.a"):
        if not (musl / rel).is_file():
            raise SetupError(f"{musl / rel} not found — run 'make build-musl' first")
    builtins = subprocess.run(
        [str(clang), f"--target={TARGET}", "-rtlib=compiler-rt",
         "-print-libgcc-file-name"],
        capture_output=True, text=True)
    if builtins.returncode != 0 or not Path(builtins.stdout.strip()).is_file():
        raise SetupError("cannot resolve the target builtins archive — "
                         "run 'make install-host'")
    includes = " ".join(f'-I"{musl / d}"' for d in (
        "arch/dadao", "arch/generic", "include"))
    body = (
        "#!/bin/sh\n"
        "# Generated by kernel/tools/linux/suite/build_ltp.py (runtime artefact).\n"
        f'CLANG="{clang}"\n'
        f'MUSL="{musl}"\n'
        f'BUILTINS="{builtins.stdout.strip()}"\n'
        f'INC="{includes}"\n'
        'for a in "$@"; do\n'
        '  case "$a" in\n'
        '    -c|-E|-S) exec "$CLANG" --target=' + TARGET + ' -fintegrated-as '
        '$INC "$@";;\n'
        '  esac\n'
        'done\n'
        'exec "$CLANG" --target=' + TARGET + ' -fintegrated-as $INC '
        '-static -nostdlib "$MUSL/lib/crt1.o" "$@" '
        '-Wl,--start-group -L"$MUSL/lib" -lc "$BUILTINS" -Wl,--end-group\n'
    )
    path = suite_paths.ltp_cc_wrapper()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file() or path.read_text(encoding="utf-8") != body:
        path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def config_mk(wrapper: Path, source: Path) -> str:
    """The file Autotools would write as ``include/mk/config.mk``."""
    toolchain = linux_paths.toolchain_bin()
    build = suite_paths.ltp_build_dir()
    prefix = build / "install"
    return f"""\
# Generated by kernel/tools/linux/suite/build_ltp.py (runtime artefact).
# Values are this target's, not a host configure result: static musl, no
# optional libraries, prefix inside the disposable build tree.
AR := {toolchain / 'llvm-ar'}
CC := {wrapper}
RANLIB := {toolchain / 'llvm-ranlib'}
STRIP := {toolchain / 'llvm-strip'}
OBJCOPY := {toolchain / 'llvm-objcopy'}
HOSTCC := cc
build := x86_64-pc-linux-gnu
host := {TARGET}
prefix := {prefix}
datarootdir := $(prefix)/share
includedir := $(prefix)/include
exec_prefix := $(prefix)
bindir := $(prefix)/bin
libdir := $(prefix)/lib
mandir := $(prefix)/man
CPPFLAGS := -I{build}/include -isystem {suite_paths.headers_dir()}/include
CFLAGS := -O2 -fno-strict-aliasing -Wall -std=gnu99
LDLIBS :=
LDFLAGS :=
LINUX_VERSION := {_kernel_release(source)}
LINUX_DIR :=
LINUX_VERSION_MAJOR := 7
LINUX_VERSION_PATCH := 2
WITH_MODULES := 0
HOST_CPU := dadao
"""


def _kernel_release(source: Path) -> str:
    """Kernel version the uapi headers come from (kernel tree next to LTP)."""
    makefile = linux_paths.linux_source_dir() / "Makefile"
    version = {"VERSION": "0", "PATCHLEVEL": "0", "SUBLEVEL": "0"}
    try:
        text = makefile.read_text(encoding="utf-8")
    except OSError:
        return "0.0.0"
    for line in text.splitlines():
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if key in version and value.isdigit():
            version[key] = value
    return f"{version['VERSION']}.{version['PATCHLEVEL']}.{version['SUBLEVEL']}"


def prepare_build_tree(source: Path) -> dict:
    """Write the configure files, the uapi header list and the wrapper."""
    build = suite_paths.ltp_build_dir()
    (build / "include" / "mk").mkdir(parents=True, exist_ok=True)
    (build / "include" / "lapi").mkdir(parents=True, exist_ok=True)

    # The subset compiles against the kernel uapi headers.  The kselftest pilot
    # installs them into the same suite root; an LTP-only work root (e.g. a
    # private replay of the locked kernel tree) has none yet, so install them
    # here rather than depending on another suite having run first.
    if not (suite_paths.headers_dir() / "include" / "linux" / "futex.h").is_file():
        from kernel.tools.linux.suite import build_suite
        build_suite.install_headers()

    if not CONFIG_H.is_file():
        raise SetupError(f"{CONFIG_H} is missing (in-repo target config)")
    shutil.copy2(CONFIG_H, build / "include" / "config.h")
    (build / "include" / "ltp-ioctl-shim.h").write_text(IOCTL_SHIM,
                                                         encoding="utf-8")

    wrapper = write_cc_wrapper()
    (build / "include" / "mk" / "config.mk").write_text(
        config_mk(wrapper, source), encoding="utf-8")
    (build / "include" / "mk" / "features.mk").write_text(FEATURES_MK,
                                                          encoding="utf-8")

    syscalls = build / "include" / "lapi" / "syscalls.h"
    generator = source / "include" / "lapi" / "syscalls" / "generate_syscalls.sh"
    proc = subprocess.run(["sh", str(generator), str(syscalls)],
                          capture_output=True, text=True)
    if proc.returncode != 0 or not syscalls.is_file():
        raise SetupError(f"lapi/syscalls.h generation failed (rc={proc.returncode}): "
                         f"{proc.stderr.strip()}")
    return {"wrapper": wrapper, "build": build, "config_h": _sha256_file(CONFIG_H)}


def check_config(build: Path) -> list[str]:
    """Compile every probe behind a ``HAVE_*`` macro the config declares."""
    wrapper = suite_paths.ltp_cc_wrapper()
    scratch = build / "probe"
    scratch.mkdir(parents=True, exist_ok=True)
    declared = {line.split()[1] for line in
                (build / "include" / "config.h").read_text(encoding="utf-8").splitlines()
                if line.startswith("#define HAVE_")}
    problems = []
    # The probe table is the contract: a feature macro the build depends on must
    # be declared *and* compile.  A macro that silently disappears from config.h
    # is therefore red too (otherwise removing a line would shrink the check set
    # instead of failing).
    for macro in sorted(set(PROBES) - declared):
        problems.append(f"{macro}: declared feature macro is missing from config.h")
    for macro in sorted(declared - set(PROBES)):
        problems.append(f"{macro}: no probe (a feature macro without evidence)")
    for macro in sorted(declared & set(PROBES)):
        snippet = PROBES[macro]
        source = scratch / f"{macro}.c"
        source.write_text(snippet, encoding="utf-8")
        proc = subprocess.run(
            [str(wrapper), "-c", "-o", str(scratch / f"{macro}.o"),
             "-I", str(build / "include"),
             "-isystem", str(suite_paths.headers_dir() / "include"),
             str(source)],
            capture_output=True, text=True)
        if proc.returncode != 0:
            problems.append(f"{macro}: probe does not compile: "
                            f"{proc.stderr.strip().splitlines()[:2]}")
    return problems


# ---------------------------------------------------------------------------
# library
# ---------------------------------------------------------------------------

def library_stamp(state: dict, prepared: dict) -> dict:
    # The musl archive is linked into libltp.a and every case; it must be part
    # of the stamp, otherwise a rebuilt libc (e.g. an ABI change merged after
    # the LTP binaries were linked) leaves every case running the old libc.
    # m20-linux-018 hit exactly that: stale cases SIGSEGVed at exit while the
    # kernel was current.
    musl = linux_paths.component_source_dir("musl")
    return {
        "base": state["base"],
        "head": state["head"],
        "config_h": prepared["config_h"],
        "config_mk": _sha256_file(prepared["build"] / "include" / "mk" / "config.mk"),
        "features_mk": _sha256_file(prepared["build"] / "include" / "mk" / "features.mk"),
        "wrapper": _sha256_file(prepared["wrapper"]),
        "musl_libc": _sha256_file(musl / "lib" / "libc.a"),
        "filter_out": FILTER_OUT_LIBSRCS,
    }


def build_library(source: Path, prepared: dict, state: dict, jobs: int) -> dict:
    """Build ``lib/libltp.a`` (idempotent: skipped when the stamp matches)."""
    build = prepared["build"]
    stamp_path = suite_paths.ltp_root() / "lib-stamp.json"
    stamp = library_stamp(state, prepared)
    library = build / "lib" / "libltp.a"
    if stamp_path.is_file() and library.is_file():
        saved = json.loads(stamp_path.read_text(encoding="utf-8"))
        if saved == stamp:
            print(f"[INFO] libltp.a: unchanged (stamp {stamp['head'][:12]}) — skipped")
            return {"rc": 0, "log": None, "skipped": True}
    (build / "lib").mkdir(parents=True, exist_ok=True)
    # A changed config.mk (compiler flags, include path) does not appear in the
    # per-object dependency lists, so LTP's make would keep stale objects and
    # only re-archive them.  Wipe the out-of-tree lib output to force a real
    # rebuild (m20-linux-021: the ioctl ABI shim is a CFLAGS-level change).
    shutil.rmtree(build / "lib", ignore_errors=True)
    (build / "lib").mkdir(parents=True, exist_ok=True)
    log = suite_paths.ltp_root() / "logs" / "build-lib.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    # The ioctl ABI shim is scoped to libltp.a: its only required call site is
    # the library's own tst_attach_device() (m20-linux-021).  Test programs are
    # compiled with the plain CFLAGS, so this workaround cannot mask/alter an
    # unrelated case's ioctl behaviour.
    lib_cflags = ("-O2 -fno-strict-aliasing -Wall -std=gnu99 -I. -DLTPLIB "
                  f"-include {build / 'include' / 'ltp-ioctl-shim.h'}")
    cmd = ["make", "-C", str(build / "lib"),
           "-f", str(source / "lib" / "Makefile"),
           f"top_srcdir={source}", f"top_builddir={build}",
           f"FILTER_OUT_LIBSRCS={FILTER_OUT_LIBSRCS}", f"CFLAGS={lib_cflags}",
           f"-j{jobs}"]
    with log.open("wb") as stream:
        rc = subprocess.call(cmd, stdout=stream, stderr=subprocess.STDOUT,
                             env=_make_env())
    if rc == 0 and library.is_file():
        stamp_path.write_text(json.dumps(stamp, indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
        print(f"[PASS] build libltp.a: {library.stat().st_size} B "
              f"sha256={_sha256_file(library)[:12]}")
    else:
        print(f"[FAIL] build libltp.a: rc={rc} (log {log})")
    return {"rc": rc, "log": str(log), "skipped": False}


def _make_env() -> dict:
    env = dict(os.environ)
    env.pop("MAKEFLAGS", None)
    return env


# ---------------------------------------------------------------------------
# cases
# ---------------------------------------------------------------------------

def build_case(source: Path, build: Path, case: suite_cases.Case,
               jobs: int, relink: bool = False) -> dict:
    """Build one LTP program (+ helpers) and stage it for the image.

    ``relink`` drops the previous product first: LTP's per-directory Makefiles
    link ``-lltp`` from ``LDLIBS``, which GNU make does not track as a
    prerequisite, so a rebuilt ``libltp.a`` (a patch to the test library, a new
    libc) would otherwise leave every case binary stale -- the suite would then
    rerun the *old* library and a fixed harness would still show the old
    verdict.
    """
    srcdir = f"testcases/{case.dir}"
    if not (source / srcdir / "Makefile").is_file():
        raise SetupError(f"{source / srcdir} is not an LTP test directory")
    staged = suite_paths.build_dir() / case.dir
    if relink:
        # CFLAGS-level changes (e.g. the ioctl shim) are invisible to LTP's
        # per-object prerequisites; drop the whole out-of-tree output dir so
        # the binaries are genuinely rebuilt.
        shutil.rmtree(build / srcdir, ignore_errors=True)
    log = suite_paths.ltp_root() / "logs" / f"build-{case.id}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("wb") as stream:
        rc = 0
        for target in (case.prog, *case.helpers):
            stream.write(f"== make {srcdir} {target}\n".encode())
            stream.flush()
            cmd = ["make", "-C", str(build / srcdir),
                   "-f", str(source / srcdir / "Makefile"),
                   f"top_srcdir={source}", f"top_builddir={build}",
                   f"FILTER_OUT_LIBSRCS={FILTER_OUT_LIBSRCS}",
                   f"-j{jobs}", target]
            (build / srcdir).mkdir(parents=True, exist_ok=True)
            rc = subprocess.call(cmd, stdout=stream, stderr=subprocess.STDOUT,
                                 env=_make_env())
            if rc != 0:
                break

    staged.mkdir(parents=True, exist_ok=True)
    binary = build / srcdir / case.prog
    record = {"id": case.id, "rc": rc, "log": str(log),
              "binary": str(staged / case.prog), "sha256": None, "size": None,
              "helpers": []}
    if rc == 0 and binary.is_file():
        for name in (case.prog, *case.helpers):
            produced = build / srcdir / name
            if not produced.is_file():
                rc = 1
                break
            shutil.copy2(produced, staged / name)
            if name != case.prog:
                record["helpers"].append(
                    {"name": name, "sha256": _sha256_file(staged / name)})
        record["rc"] = rc
    if record["rc"] == 0:
        record["sha256"] = _sha256_file(staged / case.prog)
        record["size"] = (staged / case.prog).stat().st_size
        print(f"[PASS] build {case.id}: {record['size']} B "
              f"sha256={record['sha256'][:12]}")
    else:
        tail = log.read_text(encoding="utf-8", errors="replace").splitlines()[-12:]
        record["error"] = "\n".join(tail)
        print(f"[FAIL] build {case.id}: rc={record['rc']} (log {log.name})")
    return record


def _library_path() -> Path:
    return suite_paths.ltp_build_dir() / "lib" / "libltp.a"


def _case_stale(case: suite_cases.Case) -> bool:
    """A staged binary older than ``libltp.a`` must be relinked.

    A library rebuild in an earlier invocation is invisible to the next one
    (``lib["skipped"]`` is then True), but every case statically embeds the old
    archive; comparing mtimes catches that (m20-linux-021).
    """
    binary = suite_paths.build_dir() / case.dir / case.prog
    library = _library_path()
    return (not binary.is_file()
            or (library.is_file()
                and binary.stat().st_mtime < library.stat().st_mtime))


def build_cases(cases: list[suite_cases.Case], jobs: int | None = None) -> dict:
    """Build the given LTP cases; write the suite-wide ``build-report.json``."""
    jobs = jobs or int(os.environ.get("JOBS", "32"))
    ltp_cases = [case for case in cases if case.kind == "ltp"]
    if len(ltp_cases) != len(cases):
        raise SetupError("build_ltp only handles kind: ltp cases")
    source = ltp_source()
    state = source_state(source)
    prepared = prepare_build_tree(source)
    problems = check_config(prepared["build"])
    if problems:
        raise SetupError("config.h claims features this target lacks: "
                         + "; ".join(problems))
    lib = build_library(source, prepared, state, jobs)
    if lib["rc"] != 0:
        raise SetupError(f"libltp.a did not build (rc={lib['rc']}, log {lib['log']})")

    records = [build_case(source, prepared["build"], case, jobs,
                          relink=not lib["skipped"] or _case_stale(case))
               for case in ltp_cases]
    report = {
        "format": 1,
        "suite": "ltp",
        "upstream": {"component": COMPONENT, "commit": state["base"],
                     "head": state["head"], "patches": state["patches"]},
        "toolchain": {"cc": str(prepared["wrapper"]), "target": TARGET,
                      "arch": "ltp",
                      "link": "static musl (public headers, libc.a + crt1.o)"},
        "headers": str(suite_paths.headers_dir() / "include"),
        "patches": series_entries(),
        "cases": records,
    }
    path = suite_paths.suite_root() / "build-report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
    failed = [record["id"] for record in records if record["rc"] != 0]
    print(f"[INFO] build report: {path.name} "
          f"({len(records) - len(failed)}/{len(records)} built)")
    return {"report": report, "failed": failed}


def main() -> int:
    parser = argparse.ArgumentParser(description="cross-build the LTP subset")
    parser.add_argument("--only", action="append", default=[],
                        help="build only these case ids (repeatable; evidence)")
    parser.add_argument("--check-config", action="store_true",
                        help="only run the config.h compile probes")
    args = parser.parse_args()
    try:
        if args.check_config:
            source = ltp_source()
            prepared = prepare_build_tree(source)
            problems = check_config(prepared["build"])
            for problem in problems:
                print(f"[FAIL] {problem}")
            print(f"build_ltp: {'FAIL' if problems else 'PASS'} "
                  f"({len(PROBES) - len(problems)}/{len(PROBES)} probe(s))")
            return 1 if problems else 0
        cases = [case for case in suite_cases.load_cases(suite_cases.suite_yaml("ltp"))]
        if args.only:
            wanted = set(args.only)
            unknown = wanted - {case.id for case in cases}
            if unknown:
                raise SetupError(f"unknown case id(s) {sorted(unknown)}")
            cases = [case for case in cases if case.id in wanted]
        result = build_cases(cases)
    except (SetupError, suite_cases.SuiteError) as exc:
        print(f"build_ltp: SETUP ERROR: {exc}", file=sys.stderr)
        return 2
    if result["failed"]:
        print(f"build_ltp: FAIL: {len(result['failed'])} case(s) did not build: "
              f"{result['failed']}", file=sys.stderr)
        return 1
    print("build_ltp: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
