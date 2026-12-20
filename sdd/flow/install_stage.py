#!/usr/bin/env python3
"""install_stage.py -- content-aware staging into the shared install root.

``make install-host`` stages build-tree products into the install root via
atomic rename.  Rewriting a destination whose bytes and mode already match is
a no-op in content but changes inode/ctime metadata; downstream build stamps
that include ctime (picolibc) then wipe and rebuild, and the kernel build tree
recompiles, although the toolchain did not change.

File equality uses the ELF GNU build-id when present (reading a few KB from the
multi-GB compiler binaries), else sha256 of the bytes.  mtime/ctime/size alone
are never accepted as identity.

Usage:
  install_stage.py file <src> <dst>
  install_stage.py dir <src> <dst>
  install_stage.py stdin <dst> [--mode 644]
  install_stage.py --self-test

Exit status: 0 staged/unchanged; 1 check failure; 2 usage/IO error.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain_id  # noqa: E402

SELFTEST_ROOT = Path("/tmp/opencode")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _content_id(path: Path) -> tuple[str, str]:
    kind, value = toolchain_id.content_id(path, warn=False)
    return kind, value


def _same_content(a: Path, b: Path) -> bool:
    try:
        if a.stat().st_size != b.stat().st_size:
            return False
        ka, va = _content_id(a)
        kb, vb = _content_id(b)
    except OSError:
        return False
    if ka == kb and va == vb:
        return True
    if ka == kb:
        return False
    return _sha256(a) == _sha256(b)


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def install_file(src: str | Path, dst: str | Path) -> int:
    src, dst = Path(src), Path(dst)
    if not src.exists():
        sys.stderr.write(f"install_stage: ERROR: source missing: {src}\n")
        return 2
    if (dst.is_file() and not dst.is_symlink()
            and _mode(src) == _mode(dst) and _same_content(src, dst)):
        print(f"install_stage: unchanged {dst}")
        return 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.tmp.", dir=str(dst.parent))
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        shutil.copy2(src, tmp)
        os.chmod(tmp, _mode(src))
        os.replace(tmp, dst)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    print(f"install_stage: installed {dst}")
    return 0


def _tree_files(root: Path) -> dict[Path, Path]:
    out = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if "__pycache__" in rel.parts:
            continue
        if path.is_dir():
            continue
        out[rel] = path
    return out


def _same_dir(src: Path, dst: Path) -> bool:
    if dst.is_symlink() or not dst.is_dir():
        return False
    a, b = _tree_files(src), _tree_files(dst)
    if a.keys() != b.keys():
        return False
    for rel, pa in a.items():
        pb = b[rel]
        if pb.is_symlink() or not pb.is_file():
            return False
        if _mode(pa) != _mode(pb) or not _same_content(pa, pb):
            return False
    return True


def install_dir(src: str | Path, dst: str | Path) -> int:
    src, dst = Path(src), Path(dst)
    if not src.is_dir():
        sys.stderr.write(f"install_stage: ERROR: source dir missing: {src}\n")
        return 2
    if _same_dir(src, dst):
        print(f"install_stage: unchanged {dst}")
        return 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=f".{dst.name}.tmp.", dir=str(dst.parent)))
    try:
        tmp.rmdir()
        shutil.copytree(src, tmp, symlinks=False,
                        ignore=shutil.ignore_patterns("__pycache__"))
        if dst.is_symlink() or dst.is_file():
            dst.unlink()
        elif dst.is_dir():
            shutil.rmtree(dst)
        os.replace(tmp, dst)
    except OSError:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    print(f"install_stage: installed {dst}")
    return 0


def install_stdin(dst: str | Path, mode: int = 0o644) -> int:
    dst = Path(dst)
    data = sys.stdin.buffer.read()
    try:
        if (dst.is_file() and not dst.is_symlink()
                and (stat.S_IMODE(dst.stat().st_mode) & 0o111)
                == (mode & 0o111)
                and dst.read_bytes() == data):
            print(f"install_stage: unchanged {dst}")
            return 0
    except OSError:
        pass
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{dst.name}.tmp.", dir=str(dst.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.chmod(tmp, mode)
        os.replace(tmp, dst)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    print(f"install_stage: installed {dst}")
    return 0


def self_test() -> int:
    bad = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal bad
        bad += 0 if ok else 1
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}"
              + (f" ({detail})" if detail else ""))

    def snap(path: Path):
        st = path.stat()
        return (st.st_ino, st.st_mtime_ns, st.st_ctime_ns, st.st_mode)

    SELFTEST_ROOT.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="install-stage-selftest-",
                                 dir=str(SELFTEST_ROOT)))
    try:
        src = root / "bin" / "tool"
        src.parent.mkdir(parents=True)
        src_elf = toolchain_id.test_elf_with_build_id(b"stage-id-1")
        src.write_bytes(src_elf)
        src.chmod(0o755)
        dst = root / "install" / "tool"
        rc = install_file(src, dst)
        check("new file installed", rc == 0 and dst.read_bytes() == src_elf, dst.read_bytes()[:4].hex())

        before = snap(dst)
        os.utime(src, ns=(src.stat().st_atime_ns, src.stat().st_mtime_ns + 5_000_000_000))
        rc = install_file(src, dst)
        check("identical content + new src mtime keeps dst inode/ctime",
              rc == 0 and snap(dst) == before, f"before={before} after={snap(dst)}")

        src.write_bytes(toolchain_id.test_elf_with_build_id(b"stage-id-2"))
        src.chmod(0o755)
        rc = install_file(src, dst)
        check("changed content replaces dst", rc == 0 and snap(dst) != before
              and dst.read_bytes() == src.read_bytes(), f"inode={snap(dst)[0]}")

        before = snap(dst)
        src.chmod(0o700)
        rc = install_file(src, dst)
        check("mode change replaces dst", rc == 0 and stat.S_IMODE(dst.stat().st_mode) == 0o700
              and dst.stat().st_ino != before[0], oct(stat.S_IMODE(dst.stat().st_mode)))

        dsrc = root / "share" / "pkg"
        dsrc.mkdir(parents=True)
        (dsrc / "a.txt").write_text("alpha\n")
        (dsrc / "__pycache__").mkdir()
        (dsrc / "__pycache__" / "x.pyc").write_bytes(b"pyc")
        ddst = root / "install" / "pkg"
        rc = install_dir(dsrc, ddst)
        check("new dir installed excluding __pycache__",
              rc == 0 and (ddst / "a.txt").is_file()
              and not (ddst / "__pycache__").exists(),
              str(sorted(p.name for p in ddst.iterdir())))

        dbefore = snap(ddst)
        os.utime(dsrc / "a.txt", ns=(0, 1_000_000_000))
        rc = install_dir(dsrc, ddst)
        check("identical dir keeps dst dir inode/ctime",
              rc == 0 and snap(ddst) == dbefore, f"before={dbefore} after={snap(ddst)}")

        (dsrc / "b.txt").write_text("beta\n")
        rc = install_dir(dsrc, ddst)
        check("changed dir replaces dst", rc == 0 and (ddst / "b.txt").is_file()
              and ddst.stat().st_ino != dbefore[0], str(ddst.stat().st_ino))

        txt = root / "install" / "launcher"
        data = b"#!/usr/bin/env python3\nprint('ok')\n"
        import io
        old_stdin = sys.stdin
        try:
            sys.stdin = io.TextIOWrapper(io.BytesIO(data))
            rc = install_stdin(txt, 0o755)
        finally:
            sys.stdin = old_stdin
        tbefore = snap(txt)
        try:
            sys.stdin = io.TextIOWrapper(io.BytesIO(data))
            rc2 = install_stdin(txt, 0o755)
        finally:
            sys.stdin = old_stdin
        check("stdin identical keeps inode/ctime",
              rc == 0 and rc2 == 0 and txt.read_bytes() == data
              and snap(txt) == tbefore and stat.S_IMODE(txt.stat().st_mode) == 0o755,
              f"before={tbefore} after={snap(txt)}")
        try:
            sys.stdin = io.TextIOWrapper(io.BytesIO(data + b"# changed\n"))
            rc3 = install_stdin(txt, 0o755)
        finally:
            sys.stdin = old_stdin
        check("stdin changed replaces dst", rc3 == 0
              and txt.read_bytes() == data + b"# changed\n"
              and snap(txt) != tbefore, "changed")
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print(f"install_stage --self-test: {'PASS' if bad == 0 else 'FAIL'}")
    return 0 if bad == 0 else 1


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--self-test" in argv:
        return self_test()
    ap = argparse.ArgumentParser(description="content-aware install staging")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pf = sub.add_parser("file")
    pf.add_argument("src")
    pf.add_argument("dst")
    pd = sub.add_parser("dir")
    pd.add_argument("src")
    pd.add_argument("dst")
    ps = sub.add_parser("stdin")
    ps.add_argument("dst")
    ps.add_argument("--mode", default="644")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "file":
            return install_file(args.src, args.dst)
        if args.cmd == "dir":
            return install_dir(args.src, args.dst)
        mode = int(args.mode, 8)
        return install_stdin(args.dst, mode)
    except OSError as exc:
        sys.stderr.write(f"install_stage: ERROR: {exc}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
