#!/usr/bin/env python3
"""check-manifests-guard: 目录清单门控（`.manifests.toml`）。

**目的**：目录/文件没有「只能放什么」的机械约束 ⇒ 新增逃逸、删除无声。本门控把
「目录里允许什么」落为**清单数据**并**双向**断言（多一个、少一个都红）。

**必需清单注册表**

读仓库根 `.manifests.toml` 的 `[gate].dir_guard_roots`：

    schema = 2
    [gate]
    dir_guard_roots   = ["spec", ".tao", "hdl"]
    repo_root_allow   = [{ name = ".work", reason = "..." }]

门控**按注册表逐个校验**（不是「扫到什么管什么」）——删某份清单不再等于关闭对该目录的
约束：注册表登记的目录缺清单 ⇒ FAIL。注册表自身缺失/不可解析 ⇒ FAIL（否则删注册表即关闭）。
**游离清单**（磁盘上有 `.manifests.toml` 但所在目录未登记，根清单除外）⇒ **FAIL**：只提示
的话，新增清单会被静默忽略（门控不生效）＝ 另一个 fail-open，故按红处理，登记一行即可。

**清单 Schema v1**

    schema    = 1                 必填
    owner     = "<name>"          可选，**声明性**：值只打印；键悬空判红
    subdirs   = ["a", "b"]        允许的**直接**子目录；空 = 禁止建子目录
    recursive = false             可选；true ⇒ 对每个 `subdirs` 子目录**递归**套用本清单的
                                  `files`/`subdirs` 规则（第一批无使用者；`--self-test` 覆盖）
    ignore    = ["__pycache__"]   可选；**只忽略直接子项**（按名字精确匹配，不按路径/通配），
                                  且条目必须被 `git check-ignore` 判为忽略（生成物），
                                  不得与 `files`/`subdirs` 同名、不得重复（`ISS-480`）

    [files."<name>"]
    sha256 = "<64 hex>"           可选；有则逐字节校验
    owner  = "<name>"             可选；只打印

    [subdir_owners]               可选，**声明性**映射：`子目录名 = "模块"`；门控只打印，
                                  不判红；但**键必须属于 `subdirs`**（悬空 ⇒ FAIL，见 A8）。
                                  未填合法（向后兼容：`sdd/spec/`、`.tao/`、`.tao/knowledge/`）。

**清单 Schema v2（新增段；含 v2 段的清单须 `schema = 2`）**

    [[component]]                 `name` 必填且在本清单内唯一；`enabled` 布尔、
    [[reference]]                 `repository`/`commit`/`patch_dir`... 只做类型形状校验，
                                  `reference.id` 必填且唯一；不解析业务语义
    [gate]                        `dir_guard_roots`（相对目录列表）/
                                  `repo_root_allow`（`name` + `reason` 每项必填）
    [install_dirs]                安装目录键值表（值为非空字符串；可带 `format`）
    [[subtree]]                   二层清单合并：`path`（清单目录内相对路径，禁绝对/`..`）
                                  + `owner` + `files` + `subdirs` + `recursive` + `ignore`
                                  + `subdir_owners`，逐子树按 A2/A4/A5/A6/A8/A9 校验；
                                  **子树内不得再放 `.manifests.toml`**（二层回潮 ⇒ FAIL）
    [submodules]                  组件检出里的子模块快照：`[[submodules.submodule]]`
                                  每项 `path`/`url`/`commit` 必填、`commit` 为 40 位小写
                                  十六进制、`path` 唯一；`lite`/`dadao_extra` 为布尔
    work_root / captured_on / policy / format
                                  清单元数据：`work_root` 为工作区根（默认 `.work`），
                                  其余只做类型校验

**元数据-only**：无 `files`/`subdirs` 但有上述任一段的清单合法，不触发 A7，也不做目录
双向集合校验（数据消费由 `tools/infra/manifest_data.py` 负责）。

**断言（任一不满足 ⇒ 非零退出）**

  A0 **注册表 fail-closed**：注册表缺失 / 不可解析 / `roots` 空 ⇒ FAIL；登记目录不存在、
     或该目录缺 `.manifests.toml` ⇒ FAIL（点名目录）；游离清单 ⇒ FAIL；
  A1 清单可解析、`schema ∈ {1, 2}`、未知键 ⇒ FAIL（拼写错误不得静默通过）；
  A2 **双向文件集合**：目录的**直接子文件**（**清单自身不计**、`ignore` 中的名字不计）
     == `files` 的键；子树同理（子树目录，双向）；
  A3 **双向子目录集合**：直接子目录（`ignore` 中的名字不计）== `subdirs`；
  A4 `files` 的键必须是**直接子文件名**（不含 `/`），且**不得**为 `.manifests.toml`；
  A5 带 `sha256` 的条目逐字节校验（不符 ⇒ 打印期望/实际）；
  A6 `recursive = true` ⇒ 对每个子目录递归套用 A2/A4/A5（**单向 ⊆**：只禁多出，
     不要求每个声明名在每层都出现）；
  A7 **fail-closed**：某清单既无 `files`/`subdirs` 又无 v2 段 ⇒ FAIL；子树
     `files`/`subdirs` 皆空 ⇒ FAIL；
  A8 `[subdir_owners]`（可选）：值须为非空字符串；**键必须属于 `subdirs`**——
     悬空 owner（拼错/子目录已删）⇒ FAIL，防止声明性与实际脱钩后静默失效。
  A9 `ignore`（可选，数据面声明）：条目只能是**直接子项名**（无 `/`/`\\`、非 `.`/`..`、
     非空、无重复）；不得与 `files`/`subdirs` 同名（不得借 ignore 藏内容项）；且必须被
     `git check-ignore` 判为忽略（只放行生成物；`git` 不可用 / 不在 git 树 ⇒ FAIL，
     **不静默跳过**）。

**实际集合**：目录内容一律取**磁盘**（遍历时剪掉 `.git`、`.work`、`.cache` 三个目录）——
新增册即使未提交也红（`sdd/spec/` 新增逃逸正是要堵的缺口）。

Usage:
    python3 tools/infra/check_manifests_guard.py [--root DIR]
    python3 tools/infra/check_manifests_guard.py --self-test

Exit code: 0 = 全部通过；1 = 有违例（或自检有未达预期项）。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ".manifests.toml"
META_SECTIONS = ("component", "reference", "gate", "install_dirs", "subtree", "submodules")
ALLOWED_TOP = frozenset({"schema", "owner", "subdirs", "recursive", "ignore", "files",
                         "subdir_owners", "work_root", "captured_on", "policy", "format",
                         *META_SECTIONS})
ALLOWED_GATE = frozenset({"dir_guard_roots", "repo_root_allow"})
ALLOWED_SUBTREE = frozenset({"path", "owner", "files", "subdirs", "recursive", "ignore",
                             "subdir_owners"})
ALLOWED_ENTRY = frozenset({"sha256", "owner"})
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
PRUNE = {".git", ".work", ".cache"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def discover(root: Path) -> list[Path]:
    """Return every manifest path under `root` (sorted).

    一律**遍历磁盘**（剪掉 `.git`、`.work`、`.cache` 三个目录）：未提交的清单也纳入校验，
    避免「新增目录 + 清单未提交」被静默放过（fail-closed）。
    """
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in PRUNE)
        if MANIFEST in filenames:
            found.append(Path(dirpath) / MANIFEST)
    return sorted(found)


def _rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _valid_roots(where: str, roots, errors: list[str]) -> list[str] | None:
    if not isinstance(roots, list) or not roots:
        errors.append(f"{where}: roots 须为非空目录列表（实际 {roots!r}）")
        return []
    bad = [r for r in roots if not isinstance(r, str) or not r
           or r.startswith("/") or any(part in ("", ".", "..") for part in Path(r).parts)]
    if bad:
        errors.append(f"{where}: roots 须为仓库内相对目录（非法项 {bad}）")
        return [r for r in roots if isinstance(r, str) and r not in bad]
    dup = sorted({r for r in roots if roots.count(r) > 1})
    if dup:
        errors.append(f"{where}: roots 有重复项 {dup}")
    return [str(Path(r)) for r in roots]


def load_registry(root: Path, errors: list[str]) -> list[str] | None:
    """Read the required-manifest registry from the root manifest; fail-closed."""
    root_manifest = root / MANIFEST
    if not root_manifest.is_file():
        errors.append(f"{MANIFEST}: 根清单缺失（`[gate].dir_guard_roots` 的唯一真源；"
                      f"删它等于关闭本门控）")
        return None
    try:
        doc = tomllib.loads(root_manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        errors.append(f"{MANIFEST}: 无法解析 TOML：{exc}")
        return None
    gate = doc.get("gate")
    if not isinstance(gate, dict) or "dir_guard_roots" not in gate:
        errors.append(f"{MANIFEST}: 缺 [gate].dir_guard_roots（必需清单目录的唯一真源）")
        return None
    return _valid_roots(f"{MANIFEST}[gate].dir_guard_roots", gate["dir_guard_roots"], errors)


def required_manifests(root: Path, roots: list[str], errors: list[str]) -> list[Path]:
    """Map registry roots → manifest paths; missing dir/manifest ⇒ FAIL."""
    out: list[Path] = []
    root_manifest = root / MANIFEST
    if root_manifest.is_file():
        out.append(root_manifest)
    for rel in roots:
        directory = root / rel
        if not directory.is_dir():
            errors.append(f"{rel}: 注册表登记的目录不存在（{MANIFEST} 的 [gate].dir_guard_roots 要求它带清单）")
            continue
        manifest = directory / MANIFEST
        if not manifest.is_file():
            errors.append(f"{rel}: 缺少清单 {MANIFEST}（该目录已登记在 {MANIFEST} 的 [gate].dir_guard_roots，删清单不放行）")
            continue
        out.append(manifest)

    registered_dirs = {(root / rel).resolve() for rel in roots}
    registered_dirs.add(root.resolve())
    for path in discover(root):
        if path.parent.resolve() not in registered_dirs:
            errors.append(
                f"{_rel(root, path)}: 游离清单（所在目录未登记在注册表）"
                f"⇒ 该清单一律不生效；如需启用请在注册表加一行")
    return out


def _check_subdirs(where: str, subdirs, errors: list[str]) -> list[str]:
    if not isinstance(subdirs, list) or any(not isinstance(s, str) or not s for s in subdirs):
        errors.append(f"{where}: subdirs 须为非空字符串列表（实际 {subdirs!r}）")
        return []
    dup = sorted({s for s in subdirs if subdirs.count(s) > 1})
    if dup:
        errors.append(f"{where}: subdirs 有重复项 {dup}")
    bad = sorted(s for s in subdirs if "/" in s or "\\" in s or s in (".", ".."))
    if bad:
        errors.append(f"{where}: subdirs 只允许直接子目录名（非法项 {bad}）")
    return subdirs


def _check_files(where: str, files, errors: list[str]) -> dict:
    if not isinstance(files, dict):
        errors.append(f"{where}: files 须为表（实际 {type(files).__name__}）")
        return {}
    for name, entry in sorted(files.items()):
        if not isinstance(name, str) or not name:
            errors.append(f"{where}: files 键须为非空字符串（实际 {name!r}）")
            continue
        if name == MANIFEST:
            errors.append(f"{where}: files 不得列入清单自身 `{MANIFEST}`（自身不计入集合）")
        if "/" in name or "\\" in name or name in (".", ".."):
            errors.append(f"{where}: files 键 {name!r} 须为直接子文件名（不含路径分隔符）")
        if not isinstance(entry, dict):
            errors.append(f"{where}: files[{name!r}] 须为表（实际 {type(entry).__name__}）")
            continue
        extra = sorted(set(entry) - ALLOWED_ENTRY)
        if extra:
            errors.append(f"{where}: files[{name!r}] 未知键 {extra}（允许 {sorted(ALLOWED_ENTRY)}）")
        sha = entry.get("sha256")
        if sha is not None and (not isinstance(sha, str) or not SHA_RE.match(sha)):
            errors.append(f"{where}: files[{name!r}].sha256 须为 64 位小写十六进制")
    return files


def _check_ignore(where: str, ignore, files: dict, subdirs: list[str],
                  errors: list[str]) -> list[str]:
    if not isinstance(ignore, list) or any(not isinstance(s, str) or not s for s in ignore):
        errors.append(f"{where}: ignore 须为非空字符串列表（实际 {ignore!r}）")
        return []
    dup = sorted({s for s in ignore if ignore.count(s) > 1})
    if dup:
        errors.append(f"{where}: ignore 有重复项 {dup}")
    bad = sorted(s for s in ignore if "/" in s or "\\" in s or s in (".", ".."))
    if bad:
        errors.append(f"{where}: ignore 只允许直接子项名（非法项 {bad}）")
    clash = sorted(set(ignore) & (set(files) | set(subdirs)))
    if clash:
        errors.append(
            f"{where}: ignore 不得与 files/subdirs 同名（{clash}）"
            f"——否则会遮蔽已登记内容项")
    return ignore


def _check_subdir_owners(where: str, owners, subdirs: list[str], errors: list[str]) -> dict:
    if not isinstance(owners, dict):
        errors.append(f"{where}: subdir_owners 须为表（实际 {type(owners).__name__}）")
        return {}
    for name, owner in sorted(owners.items()):
        if not isinstance(owner, str) or not owner:
            errors.append(f"{where}: subdir_owners[{name!r}] 须为非空字符串（实际 {owner!r}）")
            continue
        if name not in subdirs:
            errors.append(
                f"{where}: subdir_owners[{name!r}] 悬空 owner（不在 subdirs 中；"
                f"子目录名须与 subdirs 一致，实际 subdirs={subdirs}）")
    return owners


def _check_component(where: str, items, errors: list[str]) -> list[dict]:
    if not isinstance(items, list) or any(not isinstance(c, dict) for c in items):
        errors.append(f"{where}: component 须为数组表（实际 {items!r}）")
        return []
    seen: set[str] = set()
    for index, comp in enumerate(items):
        name = comp.get("name")
        if not isinstance(name, str) or not name:
            errors.append(f"{where}: component[{index}] 缺非空 name")
            continue
        if name in seen:
            errors.append(f"{where}: component 重名 {name!r}（同一清单内 name 须唯一）")
        seen.add(name)
        enabled = comp.get("enabled")
        if enabled is not None and not isinstance(enabled, bool):
            errors.append(f"{where}: component {name!r}.enabled 须为布尔（实际 {enabled!r}）")
        for key in ("repository", "patch_dir", "patch_series", "role", "shallow_ref",
                    "submodule_lock", "work_root"):
            value = comp.get(key)
            if value is not None and not isinstance(value, str):
                errors.append(f"{where}: component {name!r}.{key} 须为字符串（实际 {value!r}）")
        commit = comp.get("commit")
        if commit is not None and (not isinstance(commit, str)
                                   or (commit and not SHA1_RE.match(commit))):
            errors.append(f"{where}: component {name!r}.commit 须为 40 位小写十六进制或空")
    return items


def _check_reference(where: str, items, errors: list[str]) -> list[dict]:
    if not isinstance(items, list) or any(not isinstance(r, dict) for r in items):
        errors.append(f"{where}: reference 须为数组表（实际 {items!r}）")
        return []
    seen: set[str] = set()
    for index, ref in enumerate(items):
        ref_id = ref.get("id")
        if not isinstance(ref_id, str) or not ref_id:
            errors.append(f"{where}: reference[{index}] 缺非空 id")
            continue
        if ref_id in seen:
            errors.append(f"{where}: reference 重名 id {ref_id!r}（同一清单内 id 须唯一）")
        seen.add(ref_id)
        for key, value in sorted(ref.items()):
            if key != "id" and not isinstance(value, (str, list)):
                errors.append(f"{where}: reference {ref_id!r}.{key} 须为字符串或列表")
    return items


def _check_install_dirs(where: str, table, errors: list[str]) -> dict:
    if not isinstance(table, dict):
        errors.append(f"{where}: install_dirs 须为表（实际 {type(table).__name__}）")
        return {}
    for key, value in sorted(table.items()):
        if key == "format":
            if not isinstance(value, int):
                errors.append(f"{where}: install_dirs.format 须为整数（实际 {value!r}）")
            continue
        if not isinstance(value, str) or not value:
            errors.append(f"{where}: install_dirs[{key!r}] 须为非空字符串（实际 {value!r}）")
    return table


def _check_submodules(where: str, table, errors: list[str]) -> dict:
    if not isinstance(table, dict):
        errors.append(f"{where}: submodules 须为表（实际 {type(table).__name__}）")
        return {}
    fmt = table.get("format")
    if fmt is not None and not isinstance(fmt, int):
        errors.append(f"{where}: submodules.format 须为整数（实际 {fmt!r}）")
    entries = table.get("submodule", [])
    if not isinstance(entries, list) or any(not isinstance(e, dict) for e in entries):
        errors.append(f"{where}: submodules.submodule 须为数组表（实际 {entries!r}）")
        return table
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        path = entry.get("path")
        if not isinstance(path, str) or not path or path.startswith("/") \
                or any(part in ("", ".", "..") for part in Path(path).parts):
            errors.append(f"{where}: submodules.submodule[{index}] 缺合法 path（实际 {path!r}）")
            continue
        if path in seen:
            errors.append(f"{where}: submodules.submodule 重名 path {path!r}")
        seen.add(path)
        for key in ("url", "commit"):
            if not isinstance(entry.get(key), str) or not entry.get(key):
                errors.append(f"{where}: submodules.submodule {path!r} 缺非空 {key}")
        commit = entry.get("commit")
        if isinstance(commit, str) and commit and not SHA1_RE.match(commit):
            errors.append(f"{where}: submodules.submodule {path!r}.commit 须为 40 位小写十六进制")
        for flag in ("lite", "dadao_extra"):
            value = entry.get(flag)
            if value is not None and not isinstance(value, bool):
                errors.append(f"{where}: submodules.submodule {path!r}.{flag} 须为布尔")
    return table


def _check_gate(where: str, table, errors: list[str]) -> dict:
    if not isinstance(table, dict):
        errors.append(f"{where}: gate 须为表（实际 {type(table).__name__}）")
        return {}
    unknown = sorted(set(table) - ALLOWED_GATE)
    if unknown:
        errors.append(f"{where}: gate 未知键 {unknown}（允许 {sorted(ALLOWED_GATE)}）")
    if "dir_guard_roots" in table:
        _valid_roots(f"{where}.gate.dir_guard_roots", table["dir_guard_roots"], errors)
    allow = table.get("repo_root_allow")
    if allow is None:
        return table
    if not isinstance(allow, list) or any(not isinstance(a, dict) for a in allow):
        errors.append(f"{where}: gate.repo_root_allow 须为数组表（实际 {allow!r}）")
        return table
    seen: set[str] = set()
    for index, entry in enumerate(allow):
        name = entry.get("name")
        if not isinstance(name, str) or not name:
            errors.append(f"{where}: gate.repo_root_allow[{index}] 缺非空 name")
            continue
        if name in seen:
            errors.append(f"{where}: gate.repo_root_allow 重名 {name!r}")
        seen.add(name)
        if ":" in name or "/" in name or "\\" in name:
            errors.append(f"{where}: gate.repo_root_allow 名 {name!r} 不得含 ':' 或路径分隔符")
        reason = entry.get("reason")
        if not isinstance(reason, str) or not reason:
            errors.append(f"{where}: gate.repo_root_allow {name!r} 缺非空 reason")
    return table


def _check_subtree_path(where: str, value, errors: list[str]) -> str | None:
    if not isinstance(value, str) or not value:
        errors.append(f"{where}: path 须为非空字符串（实际 {value!r}）")
        return None
    if value.startswith("/") or Path(value).is_absolute() \
            or any(part in ("", ".", "..") for part in Path(value).parts):
        errors.append(f"{where}: path 须为清单目录内相对路径（禁止绝对路径与 `..`；"
                      f"实际 {value!r}）")
        return None
    return str(Path(value))


def _check_subtree(where: str, item, errors: list[str]) -> dict | None:
    if not isinstance(item, dict):
        errors.append(f"{where}: subtree 项须为表（实际 {type(item).__name__}）")
        return None
    unknown = sorted(set(item) - ALLOWED_SUBTREE)
    if unknown:
        errors.append(f"{where}: subtree 未知键 {unknown}（允许 {sorted(ALLOWED_SUBTREE)}）")
    path = _check_subtree_path(where, item.get("path"), errors)
    owner = item.get("owner")
    if owner is not None and (not isinstance(owner, str) or not owner):
        errors.append(f"{where}: owner 须为非空字符串（实际 {owner!r}）")
    subdirs = _check_subdirs(where, item.get("subdirs", []), errors)
    files = _check_files(where, item.get("files", {}), errors)
    recursive = item.get("recursive", False)
    if not isinstance(recursive, bool):
        errors.append(f"{where}: recursive 须为布尔（实际 {recursive!r}）")
    ignore = _check_ignore(where, item.get("ignore", []), files, subdirs, errors)
    owners = _check_subdir_owners(where, item.get("subdir_owners", {}), subdirs, errors)
    if not files and not subdirs:
        errors.append(f"{where}: 子树为空（files 与 subdirs 皆空）⇒ vacuous")
    if path is None:
        return None
    return {"path": path, "owner": owner, "subdirs": subdirs, "files": files,
            "recursive": recursive, "ignore": ignore, "subdir_owners": owners}


def load_manifest(path: Path, errors: list[str]) -> dict | None:
    """Parse + structural validation. Returns the doc when structurally usable."""
    where = str(path)
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        errors.append(f"{where}: 无法解析 TOML：{exc}")
        return None

    unknown = sorted(set(doc) - ALLOWED_TOP)
    if unknown:
        errors.append(f"{where}: 未知顶层键 {unknown}（允许 {sorted(ALLOWED_TOP)}）")
    schema = doc.get("schema")
    if schema not in (1, 2):
        errors.append(f"{where}: schema 须为 1 或 2（实际 {schema!r}）")
    present_meta = [key for key in META_SECTIONS if key in doc]
    if present_meta and schema != 2:
        errors.append(f"{where}: 含 v2 段 {present_meta} 的清单须 schema = 2"
                      f"（实际 {schema!r}）")

    subdirs = _check_subdirs(where, doc.get("subdirs", []), errors)
    recursive = doc.get("recursive", False)
    if not isinstance(recursive, bool):
        errors.append(f"{where}: recursive 须为布尔（实际 {recursive!r}）")
    files = _check_files(where, doc.get("files", {}), errors)
    ignore = _check_ignore(where, doc.get("ignore", []), files, subdirs, errors)
    subdir_owners = _check_subdir_owners(where, doc.get("subdir_owners", {}), subdirs, errors)

    components = _check_component(where, doc["component"], errors) \
        if "component" in doc else []
    references = _check_reference(where, doc["reference"], errors) \
        if "reference" in doc else []
    gates = _check_gate(where, doc["gate"], errors) if "gate" in doc else {}
    install_dirs = _check_install_dirs(where, doc["install_dirs"], errors) \
        if "install_dirs" in doc else {}
    submodules = _check_submodules(where, doc["submodules"], errors) \
        if "submodules" in doc else {}
    for key in ("work_root", "captured_on", "policy"):
        value = doc.get(key)
        if value is not None and (not isinstance(value, str) or not value):
            errors.append(f"{where}: {key} 须为非空字符串（实际 {value!r}）")
    if "format" in doc and not isinstance(doc["format"], int):
        errors.append(f"{where}: format 须为整数（实际 {doc['format']!r}）")
    subtrees: list[dict] = []
    if "subtree" in doc:
        raw = doc["subtree"]
        if not isinstance(raw, list) or any(not isinstance(s, dict) for s in raw):
            errors.append(f"{where}: subtree 须为数组表（实际 {raw!r}）")
        else:
            for index, item in enumerate(raw):
                checked = _check_subtree(f"{where}: subtree[{index}]", item, errors)
                if checked is not None:
                    subtrees.append(checked)
            dup = sorted({s["path"] for s in subtrees
                          if [t["path"] for t in subtrees].count(s["path"]) > 1})
            if dup:
                errors.append(f"{where}: subtree path 有重复项 {dup}")

    if not files and not subdirs and not present_meta:
        errors.append(f"{where}: 清单为空（files 与 subdirs 皆空）⇒ vacuous")

    return {"schema": schema, "owner": doc.get("owner"),
            "subdirs": subdirs, "recursive": recursive, "ignore": ignore,
            "files": files, "subdir_owners": subdir_owners,
            "component": components, "reference": references, "gate": gates,
            "install_dirs": install_dirs, "subtree": subtrees,
            "submodules": submodules}


def check_tree(manifest_dir: Path, doc: dict, rel_dir: str,
               errors: list[str], stats: dict, nested: bool = False,
               verbose: bool = True) -> None:
    """Assert one directory (top level, or a subdirectory when ``recursive``).

    顶层 = **双向**（多一个、少一个都红）；递归到的子目录 = **单向 ⊆**（只禁多出，
    不要求每个声明名都在每层出现——`subdirs`/`files` 是"允许集"，各层不必同形）。
    """
    files = doc["files"]
    subdirs = doc["subdirs"]
    ignored = set(doc.get("ignore") or [])

    entries = sorted(manifest_dir.iterdir(), key=lambda p: p.name)
    actual_files = ({p.name for p in entries if p.is_file() and p.name != MANIFEST}
                    - ignored)
    actual_dirs = {p.name for p in entries if p.is_dir()} - ignored

    stats["dirs_checked"] += 1
    stats["ignored_skipped"] += len({p.name for p in entries if p.name in ignored})
    for name in sorted(actual_files - set(files)):
        errors.append(f"{rel_dir}: 多出文件 {name}（未在 files 中登记）")
    for name in sorted(actual_dirs - set(subdirs)):
        errors.append(f"{rel_dir}: 多出子目录 {name}（未在 subdirs 中登记）")
    if not nested:
        for name in sorted(set(files) - actual_files):
            errors.append(f"{rel_dir}: 缺失文件 {name}（files 已登记但磁盘不存在）")
        for name in sorted(set(subdirs) - actual_dirs):
            errors.append(f"{rel_dir}: 缺失子目录 {name}（subdirs 已登记但磁盘不存在）")

    for name in sorted(files):
        entry = files[name]
        path = manifest_dir / name
        owner = entry.get("owner")
        if owner and verbose:
            print(f"    owner {rel_dir}/{name} = {owner}")
        if not path.is_file():
            continue
        stats["files_checked"] += 1
        sha = entry.get("sha256")
        if sha is None:
            continue
        actual = sha256_file(path)
        stats["hashes_checked"] += 1
        if actual != sha:
            errors.append(
                f"{rel_dir}/{name}: sha256 不符（期望 {sha} 实际 {actual}）")

    if doc["recursive"]:
        for name in subdirs:
            sub = manifest_dir / name
            if sub.is_dir():
                check_tree(sub, doc, f"{rel_dir}/{name}", errors, stats,
                           nested=True, verbose=verbose)


def _git_check_ignore(root: Path, spec: str) -> bool | None:
    """True = 被忽略；False = 未被忽略；None = git 不可用 / 非 git 树（调用方须判红）。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "check-ignore", "-q", "--", spec],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    return None


def _ignored_by_git(root: Path, target: Path) -> bool | None:
    """条目可能尚未创建；目录型规则（`__pycache__/`）只匹配目录形态。

    存在 ⇒ 只按真实类型判；不存在 ⇒ 先按文件、再按目录各判一次（否则声明在前、
    目录后建的情形会被误判为「未被忽略」）。
    """
    if target.exists():
        spec = str(target) + os.sep if target.is_dir() else str(target)
        return _git_check_ignore(root, spec)
    verdict = _git_check_ignore(root, str(target))
    if verdict is None or verdict:
        return verdict
    return _git_check_ignore(root, str(target) + os.sep)


def check_ignores(manifest_dir: Path, doc: dict, rel_dir: str, root: Path,
                  errors: list[str]) -> None:
    """A9 现实面：`ignore` 条目必须被 git 判为忽略（只放行生成物）。"""
    for name in doc.get("ignore") or []:
        verdict = _ignored_by_git(root, manifest_dir / name)
        if verdict is True:
            continue
        if verdict is None:
            errors.append(
                f"{rel_dir}: ignore 条目 {name!r} 无法判定——`git check-ignore` 不可用"
                f"（git 缺失或不在 git 仓库内）；本门控不静默跳过")
            continue
        errors.append(
            f"{rel_dir}: ignore 条目 {name!r} 未被 git 忽略"
            f"（{_rel(root, manifest_dir / name)}）——只有生成物可 ignore；"
            f"游离残留须登记或删除")


def find_nested_manifests(directory: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(directory):
        dirnames[:] = sorted(d for d in dirnames if d not in PRUNE)
        if MANIFEST in filenames:
            found.append(Path(dirpath) / MANIFEST)
    return sorted(found)


def check_subtrees(path: Path, doc: dict, root: Path, errors: list[str],
                   stats: dict, quiet: bool) -> None:
    rel_manifest = _rel(root, path)
    for item in doc["subtree"]:
        rel_dir = str(Path(rel_manifest).parent / item["path"])
        sub_dir = path.parent / item["path"]
        stats["subtrees_checked"] += 1
        if not sub_dir.is_dir():
            errors.append(f"{rel_dir}: subtree 路径不存在（{MANIFEST} 声明了 {item['path']!r}）")
            continue
        check_tree(sub_dir, item, rel_dir, errors, stats, verbose=not quiet)
        check_ignores(sub_dir, item, rel_dir, root, errors)
        for nested in find_nested_manifests(sub_dir):
            errors.append(
                f"{rel_dir}: 子树内不得再放清单 {_rel(root, nested)}"
                f"（二层回潮；内容并入 {rel_manifest} 的 [[subtree]]）")


def audit(root: Path, quiet: bool = False, collect: list[str] | None = None) -> int:
    errors: list[str] = []
    stats = {"manifests": 0, "files_checked": 0, "hashes_checked": 0, "dirs_checked": 0,
             "ignored_skipped": 0, "subtrees_checked": 0}

    if not quiet:
        print("=" * 78)
        print("check-manifests-guard — `.manifests.toml` 目录清单门控（双向集合 + sha256）")
        print("=" * 78)

    roots = load_registry(root, errors)
    manifests = required_manifests(root, roots, errors) if roots is not None else []
    stats["manifests"] = len(manifests)

    for path in manifests:
        rel = _rel(root, path)
        doc = load_manifest(path, errors)
        if doc is None:
            continue
        owner = doc.get("owner") or "-"
        if not quiet:
            print(f"清单 {rel}  owner={owner}  recursive={doc['recursive']}  "
                  f"ignore={doc['ignore']}")
        rel_dir = str(Path(rel).parent)
        if doc["files"] or doc["subdirs"]:
            check_tree(path.parent, doc, rel_dir, errors, stats, verbose=not quiet)
            check_ignores(path.parent, doc, rel_dir, root, errors)
        check_subtrees(path, doc, root, errors, stats, quiet)
        if not quiet:
            for name in sorted(doc["subdir_owners"]):
                print(f"    owner {rel_dir}/{name} = {doc['subdir_owners'][name]}")
            if doc["component"] or doc["reference"]:
                print(f"    component {len(doc['component'])} / "
                      f"reference {len(doc['reference'])} / subtree {len(doc['subtree'])}")
            print(f"  files 登记 {len(doc['files'])} / subdirs 登记 {len(doc['subdirs'])}")

    if not quiet:
        print("-" * 78)
        print(f"清单 {stats['manifests']}；受检目录 {stats['dirs_checked']}；"
              f"子树 {stats['subtrees_checked']}；文件 {stats['files_checked']}；"
              f"sha256 {stats['hashes_checked']}；ignore 跳过 {stats['ignored_skipped']}")
    if errors:
        if collect is not None:
            collect.extend(errors)
        if quiet:
            return 1
        print(f"结果: FAIL（{len(errors)} 项）")
        for err in errors:
            print(f"  ERROR: {err}")
        return 1
    if not quiet:
        print("结果: PASS（双向文件/子目录集合一致、sha256 全符）")
    return 0


# ── 自检：每类注入各自可达 FAIL ────────────────────────────────────────────────
BASE_A = """schema = 1
owner = "selftest"
subdirs = ["sub"]
recursive = false

[subdir_owners]
sub = "mod"

[files."x.txt"]
sha256 = "{sha_x}"

[files."y.txt"]
owner = "selftest"
"""

BASE_B = """schema = 1
subdirs = ["s"]
recursive = true

[files."f.txt"]
sha256 = "{sha_f}"
"""

# F1（reviewer）：`ignore` 在 `recursive` 模式下须每层生效
BASE_B_IGNORE = BASE_B.replace("recursive = true",
                               'recursive = true\nignore = ["__pycache__"]')

SELF_LISTED = """schema = 1
subdirs = ["sub"]
recursive = false

[files."x.txt"]
sha256 = "{sha_x}"

[files."y.txt"]

[files.".manifests.toml"]
"""

V2_ROOT = """schema = 2

[gate]
dir_guard_roots = ["a"]
repo_root_allow = [
  { name = ".work", reason = "runtime workspace" },
]

[[reference]]
id = "ref1"
path = ".cache/refs/ref1"
repository = "https://example.invalid/ref1.git"
head = "0123456789abcdef0123456789abcdef01234567"

[[component]]
name = "comp1"
enabled = true
repository = "https://example.invalid/comp1.git"
commit = "0123456789abcdef0123456789abcdef01234567"
patch_dir = "toolchain/comp1/patches"
"""

V2_ROOT_NO_GATE = """schema = 2

[[reference]]
id = "ref1"
path = ".cache/refs/ref1"
"""

V2_DIR_A = """schema = 2
owner = "a"

[[subtree]]
path = "sub"
owner = "sub"
files = { "x.txt" = {} }
subdirs = []
recursive = false
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _with_ignore(text: str, names: str = '["__pycache__"]') -> str:
    """在清单文本的 `recursive = false` 行后插一条 `ignore = ...`。"""
    return text.replace("recursive = false", f"recursive = false\nignore = {names}")


ROOT_GATE = """schema = 2

[gate]
dir_guard_roots = ["a", "b"]
repo_root_allow = []
"""


def _build_tree(root: Path, *, self_listed: bool = False) -> None:
    # A9 依赖 `git check-ignore`：自检树必须是**真 git 仓库**（不造假判定）
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _write(root / ".gitignore", "__pycache__/\n")
    _write(root / MANIFEST, ROOT_GATE)
    _write(root / "a" / "x.txt", "alpha\n")
    _write(root / "a" / "y.txt", "beta\n")
    _write(root / "a" / "sub" / "deep.txt", "deep\n")      # 非递归：子目录内容不限
    sha_x = hashlib.sha256(b"alpha\n").hexdigest()
    _write(root / "a" / MANIFEST, (SELF_LISTED if self_listed else BASE_A).format(sha_x=sha_x))
    # recursive=true：s 层套用同一 files/subdirs 规则（单向 ⊆）
    _write(root / "b" / "f.txt", "rec\n")
    _write(root / "b" / "s" / "f.txt", "rec\n")
    _write(root / "b" / MANIFEST, BASE_B.format(sha_f=hashlib.sha256(b"rec\n").hexdigest()))


def _build_v2_tree(root: Path) -> None:
    _write(root / MANIFEST, V2_ROOT)
    _write(root / "a" / MANIFEST, V2_DIR_A)
    _write(root / "a" / "sub" / "x.txt", "x\n")


def self_test() -> int:
    # (名称, 变更, 期望 rc, 期望错误子串) —— 不只判 rc，还判「红在预期原因上」
    cases = [
        ("基线（含 recursive 正例）", lambda r: None, 0, ""),
        ("新增文件", lambda r: _write(r / "a" / "new.txt", "new\n"), 1, "多出文件 new.txt"),
        ("删除文件", lambda r: (r / "a" / "y.txt").unlink(), 1, "缺失文件 y.txt"),
        ("改 sha256", lambda r: _write(r / "a" / "x.txt", "tampered\n"), 1, "sha256 不符"),
        ("多建子目录", lambda r: (r / "a" / "other").mkdir(), 1, "多出子目录 other"),
        ("清单自身被列入", lambda r: _build_tree(r, self_listed=True), 1, "不得列入清单自身"),
        ("清单不可解析（TOML 语法错）",
         lambda r: _write(r / "a" / MANIFEST, "schema = [\n"), 1, "无法解析 TOML"),
        ("recursive 分支（子目录内新增文件）",
         lambda r: _write(r / "b" / "s" / "extra.txt", "x\n"), 1, "b/s: 多出文件 extra.txt"),
        ("recursive 分支（子目录内多建目录）",
         lambda r: (r / "b" / "s" / "u").mkdir(), 1, "b/s: 多出子目录 u"),
        # ── 注册表（fail-closed）──
        ("删除某份清单（注册表仍要求它）",
         lambda r: (r / "a" / MANIFEST).unlink(), 1, "a: 缺少清单 .manifests.toml"),
        ("删除根清单",
         lambda r: (r / MANIFEST).unlink(), 1, "根清单缺失"),
        ("注册表登记不存在的目录",
         lambda r: _write(r / MANIFEST, ROOT_GATE.replace(
             '["a", "b"]', '["a", "b", "ghost"]')),
         1, "ghost: 注册表登记的目录不存在"),
        ("游离清单（目录未登记）",
         lambda r: _write(r / "c" / MANIFEST, 'schema = 1\nsubdirs = []\n'),
         1, "c/.manifests.toml: 游离清单"),
        # ── subdir_owners（A8，可选映射）──
        ("subdir_owners 悬空 key（不在 subdirs）",
         lambda r: _write(r / "a" / MANIFEST, BASE_A.format(
             sha_x=hashlib.sha256(b"alpha\n").hexdigest()).replace(
                 'sub = "mod"', 'sub = "mod"\nghost = "mod"')),
         1, "悬空 owner"),
        ("subdir_owners 值非字符串",
         lambda r: _write(r / "a" / MANIFEST, BASE_A.format(
             sha_x=hashlib.sha256(b"alpha\n").hexdigest()).replace(
                 'sub = "mod"', "sub = 1")),
         1, "subdir_owners['sub'] 须为非空字符串"),
        # ── ignore（A9：数据面声明，仅 git 忽略的生成物可跳过）──
        ("ignore 声明 + 建同名目录 ⇒ 跳过（PASS）",
         lambda r: (_write(r / "a" / "__pycache__" / "x.pyc", "pyc\n"),
                    _write(r / "a" / MANIFEST, _with_ignore(BASE_A).format(
                        sha_x=hashlib.sha256(b"alpha\n").hexdigest()))),
         0, ""),
        ("ignore 未声明 + 建同名目录 ⇒ FAIL",
         lambda r: _write(r / "a" / "__pycache__" / "x.pyc", "pyc\n"),
         1, "多出子目录 __pycache__"),
        ("ignore 与已登记子目录同名 ⇒ FAIL（配置错）",
         lambda r: _write(r / "a" / MANIFEST, _with_ignore(BASE_A, '["sub"]').format(
             sha_x=hashlib.sha256(b"alpha\n").hexdigest())),
         1, "ignore 不得与 files/subdirs 同名"),
        ("ignore 条目未被 git 忽略 ⇒ FAIL",
         lambda r: ((r / "a" / "keepme").mkdir(),
                    _write(r / "a" / MANIFEST, _with_ignore(BASE_A, '["keepme"]').format(
                        sha_x=hashlib.sha256(b"alpha\n").hexdigest()))),
         1, "未被 git 忽略"),
        # ── ignore × recursive：每层按名跳过（F1）──
        ("ignore 在 recursive 每层生效（根 + 子目录各一个 __pycache__）",
         lambda r: (_write(r / "b" / "__pycache__" / "r.pyc", "pyc\n"),
                    _write(r / "b" / "s" / "__pycache__" / "n.pyc", "pyc\n"),
                    _write(r / "b" / MANIFEST, BASE_B_IGNORE.format(
                        sha_f=hashlib.sha256(b"rec\n").hexdigest()))),
         0, ""),
        ("ignore 只按名精确匹配（__pycache__2 干扰项仍红）",
         lambda r: (_write(r / "b" / "__pycache__" / "r.pyc", "pyc\n"),
                    _write(r / "b" / "s" / "__pycache__" / "n.pyc", "pyc\n"),
                    _write(r / "b" / "s" / "__pycache__2" / "x.pyc", "pyc\n"),
                    _write(r / "b" / MANIFEST, BASE_B_IGNORE.format(
                        sha_f=hashlib.sha256(b"rec\n").hexdigest()))),
         1, "多出子目录 __pycache__2"),
    ]
    v2_cases = [
        ("v2 基线（元数据-only + [[subtree]] + 根 [gate] 注册表）",
         lambda r: None, 0, ""),
        ("[[subtree]] 双向：子树内新增文件",
         lambda r: _write(r / "a" / "sub" / "extra.txt", "x\n"),
         1, "a/sub: 多出文件 extra.txt"),
        ("[[subtree]] 双向：子树内删除文件",
         lambda r: (r / "a" / "sub" / "x.txt").unlink(), 1, "a/sub: 缺失文件 x.txt"),
        ("[[subtree]] 越界路径（`..`）",
         lambda r: _write(r / "a" / MANIFEST, V2_DIR_A.replace('path = "sub"',
                                                              'path = "../evil"')),
         1, "禁止绝对路径与 `..`"),
        ("[[subtree]] 绝对路径",
         lambda r: _write(r / "a" / MANIFEST, V2_DIR_A.replace('path = "sub"',
                                                              'path = "/tmp/evil"')),
         1, "禁止绝对路径与 `..`"),
        ("[[subtree]] 下二层清单回潮",
         lambda r: _write(r / "a" / "sub" / MANIFEST, 'schema = 2\nsubdirs = []\n'),
         1, "子树内不得再放清单"),
        ("[gate] 缺失",
         lambda r: _write(r / MANIFEST, V2_ROOT_NO_GATE), 1, "缺 [gate].dir_guard_roots"),
        ("[submodules] 合法",
         lambda r: _write(r / MANIFEST, V2_ROOT + """
[submodules]
format = 1
[[submodules.submodule]]
path = "generators/testchipip"
url = "https://example.invalid/testchipip.git"
commit = "0123456789abcdef0123456789abcdef01234567"
lite = true
"""), 0, ""),
        ("[submodules] path 重名",
         lambda r: _write(r / MANIFEST, V2_ROOT + """
[submodules]
[[submodules.submodule]]
path = "a"
url = "https://example.invalid/a.git"
commit = "0123456789abcdef0123456789abcdef01234567"
[[submodules.submodule]]
path = "a"
url = "https://example.invalid/b.git"
commit = "0123456789abcdef0123456789abcdef01234567"
"""), 1, "重名 path"),
        ("[[component]] 重名",
         lambda r: _write(r / MANIFEST, V2_ROOT + '\n[[component]]\nname = "comp1"\n'),
         1, "component 重名"),
        ("v2 段须 schema = 2",
         lambda r: _write(r / MANIFEST, V2_ROOT.replace("schema = 2", "schema = 1", 1)),
         1, "须 schema = 2"),
        ("[gate].repo_root_allow 缺 reason",
         lambda r: _write(r / MANIFEST, V2_ROOT.replace(
             '{ name = ".work", reason = "runtime workspace" }', '{ name = ".work" }')),
         1, "缺非空 reason"),
        ("[[subtree]] 空子树 ⇒ vacuous",
         lambda r: _write(r / "a" / MANIFEST,
                          V2_DIR_A.replace('files = { "x.txt" = {} }', "files = {}")),
         1, "子树为空"),
    ]
    print("=" * 78)
    print(f"check-manifests-guard --self-test（v1 {len(cases)} 例 + v2 {len(v2_cases)} 例）")
    print("=" * 78)
    bad = 0
    groups = [(cases, _build_tree), (v2_cases, _build_v2_tree)]
    for group, build in groups:
        for name, mutate, want_rc, needle in group:
            tmp = Path(tempfile.mkdtemp(prefix="manifests-guard-"))
            errs: list[str] = []
            try:
                build(tmp)
                mutate(tmp)
                rc = audit(tmp, quiet=True, collect=errs)
            except subprocess.CalledProcessError as exc:
                rc, errs = None, [f"自检树准备失败（{exc}）"]
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            if want_rc == 0:
                ok = rc == 0
                detail = f"rc={rc}"
            else:
                matched = needle and any(needle in e for e in errs)
                ok = rc != 0 and bool(matched)
                detail = f"rc={rc} 原因命中={bool(matched)}"
            print(f"  [{'PASS' if ok else 'FAIL'}] {name}: 期望 rc={'0' if want_rc == 0 else '≠0'} 实际 {detail}")
            if not ok:
                bad += 1
                for err in errs[:5]:
                    print(f"        {err}")
    print(f"--self-test: {len(cases) + len(v2_cases) - bad}/{len(cases) + len(v2_cases)} 符合预期")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="`.manifests.toml` 目录清单门控")
    ap.add_argument("--root", default=str(ROOT), help="仓库根（默认脚本所在仓库）")
    ap.add_argument("--self-test", action="store_true", help="用临时树跑各类注入自检")
    args = ap.parse_args()

    if args.self_test:
        return self_test()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"check-manifests-guard: ERROR: 目录不存在: {root}", file=sys.stderr)
        return 1
    return audit(root)


if __name__ == "__main__":
    sys.exit(main())
