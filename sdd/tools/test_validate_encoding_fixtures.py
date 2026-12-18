#!/usr/bin/env python3
"""validate_encoding.py 字段布局负例自测。

在临时目录构造合法/缺陷 opcodes.yaml fixture，逐例运行 validate_encoding.py：
  1. 合法记录通过
  2. 字段遗漏（缺失字段覆盖位）必须失败
  3. 字段重叠必须失败
  4. 字段位范围越界必须失败（报错而非 traceback）
  5. 字段占用 mask 固定位必须失败
  6. 真实 sdd/data/opcodes.yaml 必须通过

退出码 0 = 全部用例符合预期，非 0 = 有失败。
"""

import copy
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

TOOLS_DIR = Path(__file__).resolve().parent
VALIDATOR = TOOLS_DIR / "validate_encoding.py"
OPCODES = TOOLS_DIR.parent / "data" / "opcodes.yaml"

BASE_RECORD = {
    "id": "t_rrii_rd",
    "mnemonic": "t",
    "format": "rrii",
    "opc": "0x10",
    "mask": "0xFF000000",
    "value": "0x10000000",
    "fields": [
        {"name": "rdha", "bits": "[23:18]", "role": "dst", "bank": "rd"},
        {"name": "rbhb", "bits": "[17:12]", "role": "src", "bank": "rb"},
        {"name": "imms12", "bits": "[11:0]", "role": "imm", "bank": "imm",
         "signed": True},
    ],
    "legality": ["rdha != rd0"],
}


def _run_validator(path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(VALIDATOR), str(path)],
        capture_output=True, text=True)


def _record(**overrides):
    rec = copy.deepcopy(BASE_RECORD)
    rec.update(overrides)
    return rec


def build_cases(base: Path) -> list[tuple[str, Path, int, tuple[str, ...]]]:
    cases = []

    def add(name, rec_or_none, want_rc, want_substrings):
        if rec_or_none is None:
            path = OPCODES
        else:
            path = base / f"{name}.yaml"
            path.write_text(yaml.safe_dump([rec_or_none], sort_keys=False),
                            encoding="utf-8")
        cases.append((name, path, want_rc, want_substrings))

    add("valid_fixture", _record(), 0, ("1 条记录 OK",))

    missing_field = _record()
    missing_field["fields"] = [f for f in missing_field["fields"]
                               if f["name"] != "imms12"]
    add("missing_field", missing_field, 1, ("t(rrii)", "遗漏"))

    gap = _record()
    gap["fields"][1]["bits"] = "[17:13]"
    add("coverage_gap", gap, 1, ("t(rrii)", "遗漏", "[12:12]"))

    overlap = _record()
    overlap["fields"][1]["bits"] = "[17:10]"
    add("field_overlap", overlap, 1, ("t(rrii)", "重叠"))

    out_of_range = _record()
    out_of_range["fields"].append(
        {"name": "badfield", "bits": "[32:25]", "role": "imm", "bank": "imm"})
    add("out_of_range", out_of_range, 1,
        ("t(rrii)", "badfield", "位范围超出边界"))

    on_fixed = _record()
    on_fixed["fields"].append(
        {"name": "opbits", "bits": "[31:24]", "role": "imm", "bank": "imm"})
    add("field_on_mask_fixed", on_fixed, 1, ("t(rrii)", "opbits", "固定位"))

    add("real_opcodes", None, 0, ("条记录 OK",))
    return cases


def main() -> int:
    passed = 0
    failed = 0
    failures = []

    with tempfile.TemporaryDirectory(prefix="validate_encoding_fixtures_") as tmp:
        for name, path, want_rc, want_substrings in build_cases(Path(tmp)):
            proc = _run_validator(path)
            output = proc.stdout + proc.stderr
            ok = proc.returncode == want_rc
            missing = [s for s in want_substrings if s not in output]
            if ok and missing:
                ok = False
            if "Traceback (most recent call last)" in output:
                ok = False
                missing.append("unexpected traceback")

            if ok:
                print(f"  [PASS] {name}: exit={proc.returncode}")
                passed += 1
            else:
                detail = f"exit={proc.returncode} (want {want_rc})"
                if missing:
                    detail += f" missing={missing!r}"
                msg = f"  [FAIL] {name}: {detail}"
                print(msg)
                failures.append(msg)
                failed += 1

    total = passed + failed
    print(f"\n{'=' * 50}")
    print(f"结果: {passed}/{total} 通过")
    if failures:
        for f in failures:
            print(f"  {f}")
        return 1
    print("validate_encoding fixture tests: ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
