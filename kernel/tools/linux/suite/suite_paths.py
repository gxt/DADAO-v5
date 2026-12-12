#!/usr/bin/env python3
"""Runtime paths of the kselftest suite (``kernel/tools/linux/suite/**``).

Every suite artefact is disposable and lives under the test-artifacts root
(``.dadao/tests/linux-suite``, resolved by ``tools/infra/paths.py`` from
``userland/.manifests.toml 的 [install_dirs]``); nothing here is a repo file and no host
path is written into a delivered document.  The *record* of a suite image is
its manifest (``manifest.json`` next to the archive), exactly like the K6 image
(``userland/images/minifs/make_initramfs.py``).

Layout (all under ``test_artifacts_dir() / "linux-suite"``):

  cc-static.sh        cross-CC wrapper: static musl link for guest programs
  hdrs/usr/include    kernel uapi headers (``make headers_install``)
  src/tree/           the *suite copy* of ``tools/testing/selftests`` that the
                      adaptation patches are applied to (upstream tree untouched)
  build/<dir>/        per-test build output (kselftest ``OUTPUT`` directory)
  image/              suite initramfs staging + ``initramfs.cpio`` + manifest
  runs/<stamp>/       one run: full console log, results JSON, build log
  log/                per-step build logs

The *delivered* image is the one under this fixed landing even when a run uses
its own ``DADAO_SUITE_ROOT`` (``--work-dir``): ``boot_image()`` resolves a run's
own archive first and falls back to the landing archive the controller builds
and the nodes sync (m20-infra-057).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.infra import paths as install_paths  # noqa: E402


def suite_root() -> Path:
    """Disposable suite work root: ``<test-artifacts>/linux-suite``.

    Test programs/artifacts live under ``.dadao/tests`` (user 2026-12-06 20:39);
    the kernel build tree itself stays under the component work root.
    ``DADAO_SUITE_ROOT`` overrides it: concurrent preflight groups (or a
    private replay) each need their own image/scratch directory, otherwise the
    ``image/`` and ``scratch/`` trees are rewritten under each other.
    """
    override = os.environ.get("DADAO_SUITE_ROOT")
    if override:
        return Path(override).resolve()
    return install_paths.test_artifacts_dir() / "linux-suite"


def landing_root() -> Path:
    """The 049 delivery root ``<test-artifacts>/linux-suite`` (never overridden).

    ``suite_root()`` is per invocation (``--work-dir``); the *delivered* suite
    image that the controller builds and every node syncs lives here (user
    2026-12-06 20:39 / m20-infra-049).  A node leg runs with a private
    ``--work-dir`` for image/scratch isolation, so it needs this fixed landing
    to find the archive it was shipped (m20-infra-057).
    """
    return install_paths.test_artifacts_dir() / "linux-suite"


def landing_image_dir() -> Path:
    return landing_root() / "image"


def landing_image_cpio() -> Path:
    return landing_image_dir() / "initramfs.cpio"


def boot_image() -> tuple[Path, Path, str]:
    """``(archive, manifest, origin)`` of the initramfs handed to the guest.

    Resolution order (m20-infra-057):

    1. ``DADAO_SUITE_IMAGE`` — explicit override; a miss is the caller's
       setup error naming that path (no silent fallback);
    2. this run's own ``<suite_root>/image/initramfs.cpio`` when it was built
       here (controller prebuild, ``--only`` evidence runs);
    3. the 049 landing archive (``<test-artifacts>/linux-suite/image``) — the
       node leg reuses the archive synced by
       ``tools/infra/sync_node_artifacts.sh``;
    4. this run's own path, so the caller's setup error names what to build.

    ``origin`` is ``DADAO_SUITE_IMAGE`` / ``run`` / ``landing`` / ``missing``.
    """
    override = os.environ.get("DADAO_SUITE_IMAGE")
    if override:
        archive = Path(override).resolve()
        return archive, archive.parent / "manifest.json", "DADAO_SUITE_IMAGE"
    own = image_cpio()
    if own.is_file():
        return own, own.parent / "manifest.json", "run"
    landing = landing_image_cpio()
    if landing.is_file():
        return landing, landing_image_manifest(), "landing"
    return own, own.parent / "manifest.json", "missing"


def cc_wrapper() -> Path:
    return suite_root() / "cc-static.sh"


def headers_dir() -> Path:
    """``--prefix`` of ``headers_install`` (headers land in ``include/``)."""
    return suite_root() / "hdrs"


def tree_dir() -> Path:
    """The ``linux`` stand-in whose ``tools/testing/selftests`` is the copy."""
    return suite_root() / "src" / "tree"


def selftests_copy() -> Path:
    return tree_dir() / "tools" / "testing" / "selftests"


def build_dir() -> Path:
    return suite_root() / "build"


def image_dir() -> Path:
    return suite_root() / "image"


def image_cpio() -> Path:
    return image_dir() / "initramfs.cpio"


def image_manifest() -> Path:
    return image_dir() / "manifest.json"


def landing_image_manifest() -> Path:
    """Manifest of the delivered (049 landing) archive."""
    return landing_image_dir() / "manifest.json"


def runs_dir() -> Path:
    return suite_root() / "runs"


def log_dir() -> Path:
    return suite_root() / "log"


def ltp_root() -> Path:
    """Work root of the LTP suite build (its own tree; no kselftest paths)."""
    return suite_root() / "ltp"


def ltp_build_dir() -> Path:
    """``top_builddir`` of LTP's own Makefile system (out-of-tree build)."""
    return ltp_root() / "build"


def ltp_cc_wrapper() -> Path:
    """Cross-CC wrapper for LTP programs (static musl, public headers only)."""
    return ltp_root() / "cc-ltp.sh"
