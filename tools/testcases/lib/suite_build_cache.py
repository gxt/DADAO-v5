#!/usr/bin/env python3
"""suite_build_cache.py -- 同节点共享的套件「公共构建」缓存（m20-infra-050）。

动的痛点
--------
``m20-infra-049`` 之后每个 item 是一个 case，驱动每次启动都会重建套件的**公共
构建**（libc-test 的 ``libtest.a`` + ``options.h``、llvm-ts 的 ``fpcmp``、embench
的 support/runtime/crt0 对象、picolibc/ansibench-tiny 的 crt0 prelude）。节点上
20 个并发 item 就编 20 份，CPU 被重复编译占满，worker 反而在等。

做法
----
* **缓存键 = 内容指纹**：源清单（逐文件 md5）+ 编译器 md5 + 编译选项的
  sha256；**只读文件内容，不读修改时间**（本模块不出现任何 mtime 访问）。
* 产物落 ``<test-artifacts>/suite-build-cache/<suite>/<key>/``；命中时逐文件
  md5 复核，只读复用。
* 未命中时用 ``flock(2)`` 串行化同 key 的构建：只有一个进程真正编译，其余进程
  等锁后复核命中，直接复用（不 ``rmtree`` 重建）。
* 构建在临时目录完成后原子 ``os.replace`` 到最终目录；失效目录只在持锁时删除。
* ``stamp.json`` 记录 suite/key/产物 md5/built_at/pid/build_seconds，供证据与
  排障（内容指纹本身只在缓存键里）。

编译器 md5 的取法（4.1 GiB 的 clang 不能每 item 全量哈希）
----------------------------------------------------------
ELF 工具链用 ``.note.gnu.build-id`` 作为**内容标识**（由链接器从内容派生、随内容
变化）；首次见到某 build-id 时才全量 md5 一次并写入
``suite-build-cache/compiler-md5/<build-id>.md5``，之后只读该 sidecar。非 ELF /
无 build-id 的编译器退回逐次全量 md5。sidecar 仍是内容寻址（build-id），不依赖
mtime。
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import struct
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "suite-build-cache/1"
CACHE_DIRNAME = "suite-build-cache"


# ---------------------------------------------------------------------------
# paths / hashing helpers
# ---------------------------------------------------------------------------
def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def cache_root() -> Path:
    """``<test-artifacts>/suite-build-cache`` (single source: install-dirs)."""
    root = str(repo_root())
    if root not in sys.path:
        sys.path.insert(0, root)
    from tools.infra import paths  # local import: keeps the module light

    return Path(paths.test_artifacts_dir()) / CACHE_DIRNAME


def md5_file(path: os.PathLike | str) -> str:
    digest = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _repo_relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root()))
    except ValueError:
        return str(path)


def files_under(*roots: os.PathLike | str) -> list[Path]:
    """Every regular file under ``roots`` (sorted, symlinks followed once)."""
    found: list[Path] = []
    for root in roots:
        path = Path(root)
        if path.is_file():
            found.append(path)
        elif path.is_dir():
            for dirpath, _dirs, names in os.walk(path):
                for name in names:
                    candidate = Path(dirpath) / name
                    if candidate.is_file():
                        found.append(candidate)
    return sorted(set(found))


def elf_build_id(path: os.PathLike | str) -> str | None:
    """The ELF ``.note.gnu.build-id`` (hex), or None when not an ELF/absent."""
    try:
        with open(path, "rb") as fh:
            ident = fh.read(64)
            if len(ident) < 64 or ident[:4] != b"\x7fELF":
                return None
            is64 = ident[4] == 2
            endian = "<" if ident[5] == 1 else ">"
            if is64:
                shoff = struct.unpack_from(endian + "Q", ident, 0x28)[0]
                shentsize, shnum, shstrndx = struct.unpack_from(
                    endian + "HHH", ident, 0x3A)
                sh_fmt = endian + "IIQQQQIIQQ"
            else:
                shoff = struct.unpack_from(endian + "I", ident, 0x20)[0]
                shentsize, shnum, shstrndx = struct.unpack_from(
                    endian + "HHH", ident, 0x2E)
                sh_fmt = endian + "IIIIIIIIII"
            if not shoff or not shnum or shstrndx >= shnum:
                return None
            fh.seek(shoff)
            headers = [struct.unpack(sh_fmt, fh.read(shentsize))
                       for _ in range(shnum)]
            strtab = headers[shstrndx]
            str_off, str_size = strtab[4], strtab[5]
            fh.seek(str_off)
            names = fh.read(str_size)
            for header in headers:
                name_off = header[0]
                end = names.find(b"\x00", name_off)
                if names[name_off:end] != b".note.gnu.build-id":
                    continue
                fh.seek(header[4])
                note = fh.read(header[5])
                if len(note) < 12:
                    return None
                namesz, descsz, _type = struct.unpack_from(endian + "III", note)
                name = note[12:12 + namesz].rstrip(b"\x00")
                desc_off = 12 + ((namesz + 3) & ~3)
                desc = note[desc_off:desc_off + descsz]
                if name == b"GNU" and desc:
                    return desc.hex()
                return None
    except (OSError, struct.error, ValueError):
        return None
    return None


@contextlib.contextmanager
def _locked(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def compiler_md5(path: os.PathLike | str | None) -> dict:
    """Content fingerprint of a compiler/driver binary.

    Returns ``{"path": <repo-relative>, "md5": ..., "build_id": ...}``.  The md5
    itself comes from a build-id-addressed sidecar when possible so a 4 GiB
    binary is hashed once, not once per item.
    """
    raw = str(path) if path else ""
    if not raw:
        return {"path": "", "md5": "missing", "build_id": None}
    binary = Path(raw)
    rel = _repo_relative(binary)
    if not binary.is_file():
        return {"path": rel, "md5": "missing", "build_id": None}
    build_id = elf_build_id(binary)
    if build_id is None:
        return {"path": rel, "md5": md5_file(binary), "build_id": None}
    sidecar = cache_root() / "compiler-md5" / (build_id + ".md5")
    if sidecar.is_file():
        value = sidecar.read_text(encoding="utf-8").strip()
        if value:
            return {"path": rel, "md5": value, "build_id": build_id}
    with _locked(sidecar.with_suffix(".lock")):
        if sidecar.is_file():
            value = sidecar.read_text(encoding="utf-8").strip()
            if value:
                return {"path": rel, "md5": value, "build_id": build_id}
        value = md5_file(binary)
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        tmp = sidecar.with_name(sidecar.name + ".tmp-%d" % os.getpid())
        tmp.write_text(value + "\n", encoding="utf-8")
        os.replace(tmp, sidecar)
    return {"path": rel, "md5": value, "build_id": build_id}


def fingerprint(*, sources=(), source_roots=(), compilers=(), options=(),
                extra=None) -> tuple[str, dict]:
    """Content-only cache key (sources md5 + compiler md5 + options).

    ``sources`` are individual files, ``source_roots`` directories whose files
    are all part of the input (headers/templates).  Nothing here reads mtime.
    """
    manifest: dict[str, str] = {}
    for path in files_under(*sources):
        manifest[_repo_relative(Path(path))] = md5_file(path)
    for path in files_under(*source_roots):
        manifest[_repo_relative(Path(path))] = md5_file(path)
    compiler_records = [compiler_md5(c) for c in compilers]
    payload = {
        "schema": SCHEMA,
        "sources": manifest,
        "compilers": compiler_records,
        "options": [str(o) for o in options],
        "extra": extra,
    }
    key = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return key, payload


# ---------------------------------------------------------------------------
# cache entries
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CacheEntry:
    path: Path
    suite: str
    key: str
    hit: bool
    build_id: str

    def file(self, name: str) -> Path:
        return self.path / name


def _stamp_ok(final: Path, key: str) -> bool:
    stamp_path = final / "stamp.json"
    if not stamp_path.is_file():
        return False
    try:
        stamp = json.loads(stamp_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if stamp.get("schema") != SCHEMA or stamp.get("key") != key:
        return False
    artifacts = stamp.get("artifacts") or {}
    if not artifacts:
        return False
    for rel, want in artifacts.items():
        target = final / rel
        if not target.is_file():
            return False
        try:
            if md5_file(target) != want:
                return False
        except OSError:
            return False
    return True


def _artifact_manifest(root: Path) -> dict[str, str]:
    out = {}
    for path in files_under(root):
        rel = path.relative_to(root).as_posix()
        if rel == "stamp.json":
            continue
        out[rel] = md5_file(path)
    return out


def get_or_build(suite: str, key: str, build, *, log=None) -> CacheEntry:
    """Return the cached build for ``(suite, key)``, building it at most once.

    ``build(tmpdir)`` must populate ``tmpdir`` with the artifacts.  Concurrent
    callers for the same key serialize on a ``flock``; the losers re-check the
    stamp and reuse the winner's build (no per-item rebuild, no ``rmtree`` of a
    valid cache).
    """
    root = cache_root() / suite
    final = root / key
    build_id = uuid.uuid4().hex
    if _stamp_ok(final, key):
        entry = CacheEntry(final, suite, key, True, build_id)
        _log(log, entry)
        return entry
    with _locked(root / (key + ".lock")):
        if _stamp_ok(final, key):
            entry = CacheEntry(final, suite, key, True, build_id)
            _log(log, entry)
            return entry
        tmp = root / (".tmp-%d-%s" % (os.getpid(), build_id))
        root.mkdir(parents=True, exist_ok=True)
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True)
        try:
            started = time.monotonic()
            build(tmp)
            build_seconds = round(time.monotonic() - started, 3)
            artifacts = _artifact_manifest(tmp)
            if not artifacts:
                raise RuntimeError(
                    "suite-build-cache: builder produced no artifacts for "
                    "%s/%s" % (suite, key[:12]))
            stamp = {
                "schema": SCHEMA,
                "suite": suite,
                "key": key,
                "artifacts": artifacts,
                "build_seconds": build_seconds,
                "built_at": datetime.now(timezone.utc).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"),
                "pid": os.getpid(),
                "host": os.uname().nodename,
            }
            (tmp / "stamp.json").write_text(
                json.dumps(stamp, indent=2, sort_keys=True) + "\n",
                encoding="utf-8")
            # Only an invalid/incomplete entry can exist here: a valid one was
            # returned above.  Removing it is safe and happens under the lock.
            if final.exists():
                shutil.rmtree(final)
            os.replace(tmp, final)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        entry = CacheEntry(final, suite, key, False, build_id)
        _log(log, entry)
        return entry


def _log(log, entry: CacheEntry) -> None:
    if log is None:
        return
    log("suite-build-cache: %s %s key=%s dir=%s"
        % (entry.suite, "HIT" if entry.hit else "BUILD", entry.key[:16],
           entry.path))


def describe() -> str:
    return "suite-build-cache: root=%s" % cache_root()
