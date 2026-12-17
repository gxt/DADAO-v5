"""Test corpora whose **source trees** evaluation nodes must have correct.

The node is a pure executor: qemu/gem5/chipyard/linux/musl/busybox are built by
the controller's ``.longrace`` private trees and only their products are synced.
What a node does need is a correct copy of every test corpus it runs.  A stale
``.work/source/embench-iot`` (old board shim ``trap cfx_umon`` instead of
``cfx_hmon``) made the guest reboot forever and was recorded as a timeout
(2026-12-07), so gates the corpora source trees by content.

``longrace_sched.preflight_nodes_source_state`` (fail-closed gate) and
``sdd/flow/sync_node_repo.sh`` (default alignment) share this one list, so a
new corpus cannot be added to one and forgotten by the other.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Corpus:
    """One corpus source tree on a node.

    * ``label`` -- the suite name used by longrace/reports (e.g. ``llvm-ts``);
    * ``component`` -- the manifest component whose patch set defines it;
    * ``source_root`` -- repo-relative source root (``.work/source`` shared, or
      ``.longrace/source`` for the controller-built linux/kselftest tree);
    * ``probe`` -- an extra directory relative to the component's source-tree
      root inside ``<root>/<component>`` that must exist (kselftest lives
      inside the linux tree); not a repo-root path, excluded by
      ``check_dead_refs.py`` (``SOURCE_TREE_RELATIVE_FIELDS``);
    * ``replay`` -- whether ``replay_source.sh <component>`` may reset/replay
      it.  Patchless trees (llvm-test-suite) and private trees (linux) cannot
      be replayed by the shared-tree merge tool.
    """

    label: str
    component: str
    source_root: str
    probe: str = ""
    replay: bool = True

    @property
    def source_rel(self) -> str:
        return "%s/%s" % (self.source_root, self.component)


CORPORA: tuple[Corpus, ...] = (
    Corpus("embench-iot", "embench-iot", ".work/source"),
    Corpus("libc-test", "libc-test", ".work/source"),
    # llvm-test-suite is patchless: there is no content to compare, so the gate
    # only proves the tree exists (and says "patchless" instead of faking OK).
    Corpus("llvm-ts", "llvm-test-suite", ".work/source", replay=False),
    Corpus("picolibc", "picolibc", ".work/source"),
    Corpus("ltp", "ltp", ".work/source"),
    # kselftest is a subdirectory of the linux tree; longrace runs it from the
    # private ``.longrace/source/linux`` copy (DADAO_LINUX_SOURCE), not .work.
    Corpus("kselftest", "linux", ".longrace/source",
           probe="tools/testing/selftests", replay=False),
)


def shared_replayable() -> tuple[str, ...]:
    """Components ``sync_node_repo.sh`` may replay by default (shared trees)."""
    return tuple(c.component for c in CORPORA
                 if c.source_root == ".work/source" and c.replay)
