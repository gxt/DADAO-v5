#!/usr/bin/env python3
"""check_test_artifacts.py -- 测试程序/产物落点门控（m20-infra-049，L1）。

判据（用户 2026-12-06 20:39：测试程序统一落 `.dadao/tests`）
----------------------------------------------------------------
1. **驱动默认 work-dir 不在 `.work` 下**：以下 4 个默认值必须解析到
   ``<test-artifacts>/<name>``，且名字与下表一致；解析到组件工作根（`.work`）
   ⇒ FAIL 并指名文件与变量。
2. **登记**：这 4 个名字必须在 ``tools/testcases/manage_tests.py`` 的
   ``SCOPE_MAP`` 内（`clean-tests` / `repro` 覆盖），且 ``.dadao/tests`` 顶层
   没有未归属目录。
3. **longrace 用例 work-dir**：矩阵成员与 prebuild 用例命令里传给用例的
   ``--work-dir`` / ``--json[-out]`` 必须在 `.dadao/tests` 下（组件私有构建
   ``.longrace`` 不受影响；只查 ``PREBUILD_SUITES``，不查 ``PREBUILD_COMPONENTS``）。

每项失败都会指名文件/成员与实际值；注入「把默认值改回 `.work`」⇒ 红。
退出码：0 PASS / 1 FAIL / 2 用法错误。
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shlex
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tools" / "infra"))
sys.path.insert(0, str(REPO_ROOT / "tools" / "testcases"))

from tools.infra import paths as install_paths  # noqa: E402

TEST_ROOT = install_paths.test_artifacts_dir()
COMPONENT_WORK_ROOT = install_paths.repo_root() / ".work"

# (相对路径, 模块内属性名, 期望的目录名, 读值方式)
DRIVER_DEFAULTS = (
    ("tests/ee-tiny/run_picolibc_tests_tiny.py", "DEFAULT_WORK_DIR",
     "picolibc-tests"),
    ("tests/ee-tiny/run_ansibench_tiny.py", "DEFAULT_WORK_DIR",
     "ansibench-tiny"),
    ("tests/ee-user/run_ansibench_user.py", "DEFAULT_WORK",
     "ansibench-user"),
)

# m20-infra-050: suites whose public build goes through the shared cache.
CACHE_USERS = (
    "tests/ee-user/run_libc_test_user.py",
    "tests/ee-user/run_llvm_ts_user.py",
    "tests/ee-tiny/run_embench_tiny.py",
    "tests/ee-user/run_embench_user.py",
    "tests/ee-tiny/run_picolibc_tests_tiny.py",
    "tests/ee-tiny/run_ansibench_tiny.py",
)

# 用例命令里指向测试产物的参数（组件构建路径不在此列）。
CASE_PATH_FLAGS = ("--work-dir", "--json-out", "--json", "--jsonl-out", "--work")


def _load_module(rel: str):
    path = REPO_ROOT / rel
    name = "check_artifacts_" + path.stem
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {rel}")
    module = importlib.util.module_from_spec(spec)
    # dataclasses / typing need the module registered while it executes.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _absolute(value) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path.resolve()


def _under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def check_driver_defaults(problems: list[str]) -> list[str]:
    seen: list[str] = []
    for rel, attr, want_name in DRIVER_DEFAULTS:
        try:
            module = _load_module(rel)
        except Exception as exc:  # noqa: BLE001 - report, never crash
            problems.append(f"{rel}: 无法导入（{type(exc).__name__}: {exc}）")
            continue
        if not hasattr(module, attr):
            problems.append(f"{rel}: 缺 {attr}（默认 work-dir 不可检查）")
            continue
        value = getattr(module, attr)
        resolved = _absolute(value)
        seen.append(want_name)
        in_component_root = (_under(resolved, COMPONENT_WORK_ROOT)
                             or ".work" in resolved.parts)
        if in_component_root:
            problems.append(
                f"{rel}: {attr}={resolved} 在组件工作根 {COMPONENT_WORK_ROOT} 下"
                f"（测试产物必须落 {TEST_ROOT}/<name>）")
            continue
        if resolved != (TEST_ROOT / want_name).resolve():
            problems.append(
                f"{rel}: {attr}={resolved} != 期望 {TEST_ROOT / want_name}")
            continue
        print(f"  [PASS] {rel}: {attr} -> {resolved}")
    return seen


def check_build_cache(problems: list[str]) -> None:
    """m20-infra-050: the suite build cache lives under `.dadao/tests`.

    Mechanical assertions: (1) ``cache_root()`` resolves to
    ``<test-artifacts>/suite-build-cache``; (2) the cache module's key is
    content-based -- no mtime reads at all; (3) every suite driver that has a
    public build actually calls ``get_or_build`` (otherwise the cache silently
    stops covering a suite).
    """
    try:
        from tools.testcases.lib import suite_build_cache  # noqa: E402
    except Exception as exc:  # noqa: BLE001 - report, never crash
        problems.append(f"suite_build_cache 无法导入（{type(exc).__name__}: {exc}）")
        return
    want = (TEST_ROOT / "suite-build-cache").resolve()
    got = suite_build_cache.cache_root().resolve()
    if got != want:
        problems.append(f"suite_build_cache.cache_root()={got} != 期望 {want}")
    else:
        print(f"  [PASS] suite_build_cache.cache_root() -> {got}")

    module_path = REPO_ROOT / "tools/testcases/lib/suite_build_cache.py"
    text = module_path.read_text(encoding="utf-8")
    dirty = [token for token in ("st_mtime", "getmtime", "st_ctime")
             if token in text]
    if dirty:
        problems.append(f"{module_path}: 缓存键读了 mtime/ctime（{', '.join(dirty)}）")
    elif "md5_file" not in text:
        problems.append(f"{module_path}: 未见内容 md5（md5_file）")
    else:
        print("  [PASS] suite_build_cache key is content-only (no mtime reads)")

    for rel in CACHE_USERS:
        driver = REPO_ROOT / rel
        body = driver.read_text(encoding="utf-8")
        if "suite_build_cache" not in body or "get_or_build" not in body:
            problems.append(f"{rel}: 未接入 suite_build_cache.get_or_build")
        else:
            print(f"  [PASS] {rel}: uses the shared suite build cache")


def check_suite_root(problems: list[str]) -> None:
    from kernel.tools.linux.suite import suite_paths  # noqa: E402
    resolved = suite_paths.suite_root().resolve()
    want = (TEST_ROOT / "linux-suite").resolve()
    if resolved != want:
        problems.append(
            f"kernel/tools/linux/suite/suite_paths.py: suite_root()={resolved} !="
            f" 期望 {want}")
        return
    print(f"  [PASS] kernel/tools/linux/suite/suite_paths.py: suite_root() -> "
          f"{resolved}")


def check_registration(problems: list[str]) -> None:
    from tools.testcases import manage_tests  # noqa: E402
    owned = {name for names in manage_tests.SCOPE_MAP.values()
             for name in names}
    owned |= set(manage_tests.UNSCOPED)
    for name in ("picolibc-tests", "ansibench-tiny", "ansibench-user",
                 "linux-suite", "suite-build-cache"):
        if name not in owned:
            problems.append(
                f"tools/testcases/manage_tests.py: SCOPE_MAP 未登记 {name}")
            continue
        print(f"  [PASS] manage_tests.SCOPE_MAP covers {name}")
    if TEST_ROOT.is_dir():
        unowned = sorted(p.name for p in TEST_ROOT.iterdir()
                         if p.is_dir() and p.name not in owned)
        if unowned:
            problems.append(
                f"{TEST_ROOT} 顶层有未归属目录：{', '.join(unowned)}"
                f"（登记到 manage_tests.SCOPE_MAP 或 UNSCOPED）")
        else:
            print(f"  [PASS] {TEST_ROOT} 顶层目录全部已归属")


def _case_paths(cmd: str) -> list[tuple[str, str]]:
    """``(flag, value)`` pairs passed to a case command (shell text)."""
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        return []
    pairs = []
    for idx, token in enumerate(tokens[:-1]):
        if token in CASE_PATH_FLAGS:
            pairs.append((token, tokens[idx + 1]))
    return pairs


def check_longrace_case_paths(problems: list[str]) -> None:
    import longrace_matrix as matrix  # noqa: E402
    bad = 0
    for member in matrix.DEFAULT_MEMBERS:
        for flag, value in _case_paths(member.cmd) + _case_paths(
                member.singleton_cmd):
            if not value.startswith(".dadao/tests"):
                problems.append(
                    f"长期回归 matrix {member.scope}:{member.suite}: "
                    f"{flag} {value} 不在 .dadao/tests 下")
                bad += 1
    for row in matrix.PREBUILD_SUITES:
        for flag, value in _case_paths(row["cmd"]):
            if not value.startswith(".dadao/tests"):
                problems.append(
                    f"长期回归 prebuild {row['name']}: {flag} {value} 不在 "
                    f".dadao/tests 下")
                bad += 1
    for row in matrix.PREBUILD_COMPONENTS:
        if (row.get("private") or row.get("shared")) and \
                ".longrace" not in row.get("cmd", ""):
            # 组件私有构建仍在 .longrace（shared 行只做只读引用/说明）。
            if row.get("private"):
                problems.append(
                    f"长期回归 prebuild 组件 {row['name']}: 命令不再指向 "
                    f".longrace（组件构建应留在私有工作区）")
                bad += 1
    if not bad:
        print("  [PASS] longrace 用例 work-dir/json 全在 .dadao/tests，"
              "组件构建仍在 .longrace")


def check_preflight_lanes(problems: list[str]) -> None:
    """Preflight lanes: ``res`` per group, shared work dirs in one lane.

    Mechanical (deterministic) assertion: every group declares ``res``; groups
    sharing a ``work`` directory share the same ``res`` (otherwise the lane
    scheduler would run them concurrently and rewrite each other); default
    concurrency is the lane count.  A runtime guard in ``run_preflight`` also
    refuses two same-``work`` groups at the same time.
    """
    import longrace_sched  # noqa: E402
    groups = longrace_sched.PREFLIGHT_GROUPS
    local = longrace_sched.preflight_resource_problems(groups)
    saved = os.environ.pop("LONGRACE_PREFLIGHT_JOBS", None)
    try:
        lanes = longrace_sched.preflight_lanes(groups)
        default_jobs = longrace_sched.preflight_jobs(groups)
    finally:
        if saved is not None:
            os.environ["LONGRACE_PREFLIGHT_JOBS"] = saved
    if default_jobs != len(lanes):
        local.append(
            f"preflight 默认并发 {default_jobs} != lane 数 {len(lanes)}")
    if preflight_tsv_has_lane is False:
        local.append("preflight.tsv 缺 lane 列")
    problems.extend(local)
    if not local:
        table = ", ".join("%s:%s" % (lane, "+".join(
            g["group"] for g in members)) for lane, members in lanes.items())
        print(f"  [PASS] preflight lanes ({len(lanes)}, 默认并发={default_jobs}): "
              f"{table}")


def preflight_tsv_header() -> list[str]:
    """The preflight.tsv header the writer emits (single source: longrace.py)."""
    import longrace  # noqa: E402
    captured: list[str] = []
    original = longrace._write_tsv

    def _capture(path, header, rows):
        if str(path).endswith("preflight.tsv"):
            captured.extend(header)
        return original(path, header, rows)

    import tempfile
    longrace._write_tsv = _capture
    try:
        longrace._write_preflight_tsv(Path(tempfile.mkdtemp()), [])
    finally:
        longrace._write_tsv = original
    return captured


try:
    preflight_tsv_has_lane = "lane" in preflight_tsv_header()
except Exception:  # pragma: no cover - import-time guard only
    preflight_tsv_has_lane = False


def run() -> int:
    problems: list[str] = []
    print("check_test_artifacts: 测试程序/产物落点（.dadao/tests）")
    check_driver_defaults(problems)
    check_build_cache(problems)
    check_suite_root(problems)
    check_registration(problems)
    check_longrace_case_paths(problems)
    check_preflight_lanes(problems)
    if problems:
        print(f"check_test_artifacts: FAIL ({len(problems)} problem(s))")
        for problem in problems:
            print(f"  [FAIL] {problem}")
        return 1
    print("check_test_artifacts: PASS")
    return 0


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    return run()


if __name__ == "__main__":
    sys.exit(main())
