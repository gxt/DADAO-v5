#!/usr/bin/env python3
"""`.manifests.toml` 数据加载器（schema v2）。

清单位置：仓库根 `.manifests.toml` + 每个**一级**目录 `<dir>/.manifests.toml`
（只扫一层；二层内容由一级清单的 `[[subtree]]` 描述）。本模块只读 schema v2 段：

    [[component]]    组件：name（唯一）/ enabled / repository / commit / patch_dir ...
    [[reference]]    参考材料：id（唯一）/ path / repository / head ...
    [gate]           门控注册表：dir_guard_roots = [...]、repo_root_allow = [{name, reason}]
    [install_dirs]   安装/产物目录根（键值表）

数据迁移完成前，各 loader 在 v2 段缺失时**回退**旧文件：
`manifests/components.lock.toml`、`manifests/references.lock.toml` +
`manifests/reference-snapshots.toml`、`manifests/dir-guard-roots.toml` +
`manifests/repo-root-allow.toml`、`manifests/install-dirs.lock.toml`。

**fail-closed**：清单不可解析、组件 0 份、name/id/安装键重复、必填项缺失或类型不符
均抛 `ManifestError`，不静默返回空集。

Usage:
    python3 tools/infra/manifest_data.py components [--root DIR]
    python3 tools/infra/manifest_data.py references|gates|install_dirs [--root DIR]

Exit code: 0 = 成功；1 = 数据错误。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from pathlib import Path

MANIFEST = ".manifests.toml"
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")


class ManifestError(RuntimeError):
    """清单位置/形状/唯一性错误；调用方不得吞掉后按空集继续。"""


def _root(path) -> Path:
    root = Path(path).resolve()
    if not root.is_dir():
        raise ManifestError(f"仓库根不存在：{root}")
    return root


def find_manifests(root) -> list[Path]:
    """返回根与一级目录的清单路径（只一层，按路径排序）。"""
    root = _root(root)
    found: list[Path] = []
    candidate = root / MANIFEST
    if candidate.is_file():
        found.append(candidate)
    for name in sorted(os.listdir(root)):
        child = root / name / MANIFEST
        if child.is_file():
            found.append(child)
    return found


def _load(path: Path, root: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ManifestError(f"{path.relative_to(root)}: 无法解析 TOML：{exc}") from exc


def _section(root: Path, key: str) -> list[tuple[Path, dict]]:
    items: list[tuple[Path, dict]] = []
    for path in find_manifests(root):
        doc = _load(path, root)
        section = doc.get(key)
        if section is None:
            continue
        if not isinstance(section, list) or any(not isinstance(s, dict) for s in section):
            raise ManifestError(f"{path.relative_to(root)}: {key} 须为数组表")
        items.extend((path, item) for item in section)
    return items


def _unique_name(kind: str, key: str, path: Path, root: Path, value) -> str:
    if not isinstance(value, str) or not value:
        raise ManifestError(f"{path.relative_to(root)}: {kind} 缺非空 {key}")
    return value


def load_components(root) -> dict[str, dict]:
    root = _root(root)
    sections = _section(root, "component")
    if not sections:
        legacy = root / "manifests" / "components.lock.toml"
        if legacy.is_file():
            items = _load(legacy, root).get("component", [])
            if not isinstance(items, list) or any(not isinstance(i, dict) for i in items):
                raise ManifestError("manifests/components.lock.toml: component 须为数组表")
            sections = [(legacy, item) for item in items]
    merged: dict[str, dict] = {}
    for path, comp in sections:
        name = _unique_name("component", "name", path, root, comp.get("name"))
        if name in merged:
            raise ManifestError(f"{path.relative_to(root)}: component 重名 {name!r}")
        enabled = comp.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ManifestError(
                f"{path.relative_to(root)}: component {name!r}.enabled 须为布尔")
        repository = comp.get("repository")
        if not isinstance(repository, str) or not repository:
            raise ManifestError(
                f"{path.relative_to(root)}: component {name!r} 缺 repository")
        commit = comp.get("commit", "")
        if not isinstance(commit, str):
            raise ManifestError(
                f"{path.relative_to(root)}: component {name!r}.commit 须为字符串")
        if enabled and not SHA1_RE.match(commit):
            raise ManifestError(
                f"{path.relative_to(root)}: component {name!r} 启用时 commit 须为 40 位小写十六进制")
        merged[name] = comp
    if not merged:
        raise ManifestError("component 0 份（fail-closed：组件清单缺失或全未声明）")
    return merged


def load_references(root) -> dict[str, dict]:
    root = _root(root)
    merged: dict[str, dict] = {}
    for path, ref in _section(root, "reference"):
        ref_id = _unique_name("reference", "id", path, root, ref.get("id"))
        if ref_id in merged:
            raise ManifestError(f"{path.relative_to(root)}: reference 重名 id {ref_id!r}")
        merged[ref_id] = ref
    if merged:
        return merged

    legacy = root / "manifests"
    sources = [(legacy / "references.lock.toml", "reference"),
               (legacy / "reference-snapshots.toml", "snapshot")]
    for path, key in sources:
        if not path.is_file():
            continue
        for ref in _load(path, root).get(key, []):
            ref_id = _unique_name("reference", "id", path, root, ref.get("id"))
            if ref_id in merged:
                raise ManifestError(f"{path.relative_to(root)}: reference 重名 id {ref_id!r}")
            merged[ref_id] = ref
    if not merged:
        raise ManifestError("reference 0 份（fail-closed：清单缺失或全未声明）")
    return merged


def _legacy_gate(root: Path) -> dict:
    gate: dict = {}
    registry = root / "manifests" / "dir-guard-roots.toml"
    if registry.is_file():
        gate["dir_guard_roots"] = _load(registry, root).get("roots")
    allow = root / "manifests" / "repo-root-allow.toml"
    if allow.is_file():
        gate["repo_root_allow"] = _load(allow, root).get("allow")
    return gate


def load_gates(root) -> dict:
    root = _root(root)
    manifest = root / MANIFEST
    gate = _load(manifest, root).get("gate") if manifest.is_file() else None
    if not isinstance(gate, dict):
        gate = {}
    legacy = _legacy_gate(root)
    dirs = gate.get("dir_guard_roots", legacy.get("dir_guard_roots"))
    allow = gate.get("repo_root_allow", legacy.get("repo_root_allow"))

    if dirs is None:
        raise ManifestError("gate.dir_guard_roots 缺失（根清单与旧注册表均无）")
    if not isinstance(dirs, list) or any(not isinstance(d, str) or not d for d in dirs):
        raise ManifestError("gate.dir_guard_roots 须为非空字符串列表")
    if allow is None:
        raise ManifestError("gate.repo_root_allow 缺失（根清单与旧白名单均无）")
    if not isinstance(allow, list) or any(not isinstance(a, dict) for a in allow):
        raise ManifestError("gate.repo_root_allow 须为数组表")
    seen: set[str] = set()
    for entry in allow:
        name = entry.get("name")
        reason = entry.get("reason")
        if not isinstance(name, str) or not name:
            raise ManifestError("gate.repo_root_allow 条目缺非空 name")
        if name in seen:
            raise ManifestError(f"gate.repo_root_allow 重名 {name!r}")
        seen.add(name)
        if not isinstance(reason, str) or not reason:
            raise ManifestError(f"gate.repo_root_allow {name!r} 缺非空 reason")
    return {"dir_guard_roots": list(dirs), "repo_root_allow": list(allow)}


def load_install_dirs(root) -> dict[str, str]:
    root = _root(root)
    merged: dict[str, str] = {}
    for path in find_manifests(root):
        table = _load(path, root).get("install_dirs")
        if table is None:
            continue
        if not isinstance(table, dict):
            raise ManifestError(f"{path.relative_to(root)}: install_dirs 须为表")
        for key, value in table.items():
            if key == "format":
                continue
            if not isinstance(value, str) or not value:
                raise ManifestError(
                    f"{path.relative_to(root)}: install_dirs[{key!r}] 须为非空字符串")
            if key in merged:
                raise ManifestError(f"install_dirs 键重复 {key!r}")
            merged[key] = value
    if merged:
        return merged

    legacy = root / "manifests" / "install-dirs.lock.toml"
    if legacy.is_file():
        for key, value in _load(legacy, root).items():
            if key == "format":
                continue
            if not isinstance(value, str) or not value:
                raise ManifestError(f"manifests/install-dirs.lock.toml: {key!r} 须为非空字符串")
            merged[key] = value
    if not merged:
        raise ManifestError("install_dirs 0 项（fail-closed：清单缺失或全未声明）")
    return merged


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="`.manifests.toml` schema v2 数据加载器")
    ap.add_argument("section", choices=["components", "references", "gates", "install_dirs"])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    args = ap.parse_args(argv)
    loaders = {"components": load_components, "references": load_references,
               "gates": load_gates, "install_dirs": load_install_dirs}
    try:
        data = loaders[args.section](args.root)
    except ManifestError as exc:
        print(f"manifest_data: ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
