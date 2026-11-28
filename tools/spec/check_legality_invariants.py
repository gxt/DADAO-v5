#!/usr/bin/env python3
"""Legality invariants gate (SPEC-103t / ISS-079; SPEC-067t F4 coverage gap).

Covers the invariants that previously had no mechanical gate:

1. **``ftroot``/``foroot`` n=2 constraint** (``encode_fp_root_n``):
   every ``ftroot``/``foroot`` record in ``contracts/opcodes.yaml`` must carry
   the ``immu6 == 2`` legality expression and reference the
   ``encode_fp_root_n`` rule; that rule must exist, be ``active``, fault
   ``ILLI``, and its description must state ``n=2``.
   (``n != 2`` ⇒ ILLI lives in the ``immu6 == 2`` expression; the rule id ties
   the record to ``contracts/legality_rules.yaml``.)

2. **Rule rename registry**: the new id must be effective (present as a rule
   and referenced), the old id must have **0 hits** in the live contracts
   (``contracts/*.yaml``) — so a rename cannot silently regress.

3. **``encode_cfx_reserved`` coverage**: **every** record carrying a ``cfxha``
   field must reference ``encode_cfx_reserved`` and carry the reserved-number
   legality expression; the rule must exist, be ``active``, fault ``ILLI`` and
   declare exactly the reserved set derived from the normalized cfx contract
   (``.tao/contracts/contract-cfx-aliases.md`` §1, via
   ``tools/spec/cfx_allocation.py``).  This is the mechanical coverage test for
   "所有带 cfxha 的核芯功能扩展指令的保留编号 ⇒ ILLI" (SimRISC-11 §1).
   Neither the expression nor the reserved ranges are written literally here:
   changing the cfxha allocation re-derives both from the contract.

4. **Derived rule summary** (m20-infra-002 R1): ``gen_legality_list.RULE_SUMMARY``
   is only a fallback for chapters without a ``CHAPTER_RULE_SUMMARY`` override;
   its ``encode_cfx_reserved`` entry must equal the value derived from
   ``cfx_allocation``.  Re-hardcoding the old range there is a reachable FAIL.

Sources
-------
* ``contracts/opcodes.yaml``  (records: legality + rule_refs)
* ``contracts/legality_rules.yaml`` (rule ids / status / fault / description)
* ``.tao/contracts/contract-cfx-aliases.md`` §1 (cfxha allocation; via cfx_allocation)
* raw text scan of ``contracts/*.yaml`` for the old ids

Exit 0 = all invariants hold; exit 1 = violation.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.spec.cfx_allocation import (  # noqa: E402
    allocated_expr,
    codes_from_text,
    load_allocated,
    reserved_codes,
    reserved_text,
)

OPCODES = ROOT / "contracts" / "opcodes.yaml"
RULES = ROOT / "contracts" / "legality_rules.yaml"
CONTRACTS_DIR = ROOT / "contracts"

# cfx reserved-number coverage carrier。编号集合/表达式由归一化合约派生（不写死）：
# 保留 = 0..63 中未被 `.tao/contracts/contract-cfx-aliases.md` §1 分配的编号。
CFX_RESERVED_RULE = "encode_cfx_reserved"

# n=2 constraint carrier.
ROOT_N_MNEMONICS = ("ftroot", "foroot")
ROOT_N_EXPR = "immu6 == 2"
ROOT_N_RULE = "encode_fp_root_n"

# Historical rule renames (old id → new id).  Source: SPEC-067t / SPEC-070t.
# The old id must stay dead (0 hits) in the live contracts.
RULE_RENAMES = {
    "fp_root_invalid_n": "encode_fp_root_n",
}


def load_contracts() -> tuple[list[dict], list[dict], dict[str, str]]:
    opcodes = yaml.safe_load(OPCODES.read_text(encoding="utf-8"))
    rules_data = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    rules = rules_data["rules"] if isinstance(rules_data, dict) else rules_data
    raw = {p.name: p.read_text(encoding="utf-8") for p in sorted(CONTRACTS_DIR.glob("*.yaml"))}
    return opcodes, rules, raw


def main() -> int:
    opcodes, rules, raw = load_contracts()
    rules_by_id = {r["id"]: r for r in rules}
    errors: list[str] = []

    # cfxha 分配的单一真源 → 保留集合 + legality 谓词（都不在本文件写死）。
    try:
        cfx_allocated = load_allocated()
    except (OSError, ValueError) as exc:
        print(f"FAIL: 读不到 cfx 分配合约：{exc}", file=sys.stderr)
        return 1
    cfx_reserved_expr = allocated_expr(cfx_allocated.values())
    cfx_reserved_set = set(reserved_codes(cfx_allocated.values()))

    # ── 1. ftroot/foroot n=2 constraint ──────────────────────────────────
    for mnemonic in ROOT_N_MNEMONICS:
        entries = [e for e in opcodes if e.get("mnemonic") == mnemonic]
        if not entries:
            errors.append(f"opcodes.yaml: mnemonic '{mnemonic}' not found")
            continue
        for e in entries:
            legality = e.get("legality") or []
            if ROOT_N_EXPR not in legality:
                errors.append(
                    f"opcodes.yaml: '{e['id']}' legality 缺 '{ROOT_N_EXPR}' "
                    f"(实际 {legality})"
                )
            refs = e.get("rule_refs") or []
            if ROOT_N_RULE not in refs:
                errors.append(
                    f"opcodes.yaml: '{e['id']}' rule_refs 缺 '{ROOT_N_RULE}' "
                    f"(实际 {refs})"
                )

    rule = rules_by_id.get(ROOT_N_RULE)
    if rule is None:
        errors.append(f"legality_rules.yaml: 规则 '{ROOT_N_RULE}' 不存在")
    else:
        if rule.get("status") != "active":
            errors.append(
                f"legality_rules.yaml: '{ROOT_N_RULE}' status={rule.get('status')} ≠ active"
            )
        if rule.get("fault") != "ILLI":
            errors.append(
                f"legality_rules.yaml: '{ROOT_N_RULE}' fault={rule.get('fault')} ≠ ILLI"
            )
        if not re.search(r"n\s*=\s*2", rule.get("description") or ""):
            errors.append(
                f"legality_rules.yaml: '{ROOT_N_RULE}' description 未声明 n=2"
            )

    # ── 1b. encode_cfx_reserved coverage：所有带 cfxha 的记录 ─────────────
    cfx_records = [e for e in opcodes
                   if any((f or {}).get("name") == "cfxha"
                          for f in (e.get("fields") or []))]
    if not cfx_records:
        errors.append("opcodes.yaml: 未找到任何带 cfxha 字段的记录（覆盖测试失去意义）")
    for e in cfx_records:
        refs = e.get("rule_refs") or []
        if CFX_RESERVED_RULE not in refs:
            errors.append(
                f"opcodes.yaml: '{e['id']}' 带 cfxha 但 rule_refs 缺 "
                f"'{CFX_RESERVED_RULE}'（实际 {refs}）"
            )
        if cfx_reserved_expr not in (e.get("legality") or []):
            errors.append(
                f"opcodes.yaml: '{e['id']}' 带 cfxha 但 legality 缺保留编号表达式 "
                f"'{cfx_reserved_expr}'（实际 {e.get('legality')}）"
            )
    cfx_rule = rules_by_id.get(CFX_RESERVED_RULE)
    if cfx_rule is None:
        errors.append(f"legality_rules.yaml: 规则 '{CFX_RESERVED_RULE}' 不存在")
    else:
        if cfx_rule.get("status") != "active":
            errors.append(
                f"legality_rules.yaml: '{CFX_RESERVED_RULE}' "
                f"status={cfx_rule.get('status')} ≠ active"
            )
        if cfx_rule.get("fault") != "ILLI":
            errors.append(
                f"legality_rules.yaml: '{CFX_RESERVED_RULE}' "
                f"fault={cfx_rule.get('fault')} ≠ ILLI"
            )
        desc = cfx_rule.get("description") or ""
        m = re.search(r"保留[^（(]*[（(]([^）)]*)[)）]", desc)
        if not m:
            errors.append(
                f"legality_rules.yaml: '{CFX_RESERVED_RULE}' description "
                f"未给出「保留 cfxha（<区间>）」声明"
            )
        else:
            try:
                declared = codes_from_text(m.group(1))
            except ValueError as exc:
                errors.append(
                    f"legality_rules.yaml: '{CFX_RESERVED_RULE}' description "
                    f"保留区间不可解析：{exc}"
                )
            else:
                if declared != cfx_reserved_set:
                    missing = sorted(cfx_reserved_set - declared)
                    extra = sorted(declared - cfx_reserved_set)
                    errors.append(
                        f"legality_rules.yaml: '{CFX_RESERVED_RULE}' description "
                        f"保留编号与合约 deriv 不一致：缺 {missing} 多 {extra}"
                    )

    # ── 1c. gen_legality_list 的 cfx 摘要必须与合约派生值一致 ─────────────
    # `RULE_SUMMARY` 是规则在「非 cfx 章」的兜底摘要（cfx 章由
    # `CHAPTER_RULE_SUMMARY` 覆盖 ⇒ 今天不可见）。保留全局默认，但禁止写死：
    # 取值必须等于 cfx_allocation 的导出，否则说明有人把旧区间抄回了源码。
    try:
        from tools.spec.gen_legality_list import RULE_SUMMARY
    except Exception as exc:  # 导入失败同样按 FAIL 处理（fail-closed）
        errors.append(f"无法导入 gen_legality_list.RULE_SUMMARY：{exc}")
    else:
        expected_summary = f"保留 cfxha（{reserved_text(cfx_allocated.values())}）→ ILLI"
        actual_summary = RULE_SUMMARY.get(CFX_RESERVED_RULE, "")
        if actual_summary != expected_summary:
            errors.append(
                f"gen_legality_list.RULE_SUMMARY['{CFX_RESERVED_RULE}'] 未从合约派生："
                f"期望 {expected_summary!r} 实际 {actual_summary!r}"
            )

    # ── 2. Rule rename registry ──────────────────────────────────────────
    for old_id, new_id in RULE_RENAMES.items():
        if new_id not in rules_by_id:
            errors.append(f"legality_rules.yaml: 新 id '{new_id}' 缺失")
        if old_id in rules_by_id:
            errors.append(f"legality_rules.yaml: 旧 id '{old_id}' 复活（应已改名）")
        for e in opcodes:
            if old_id in (e.get("rule_refs") or []):
                errors.append(f"opcodes.yaml: '{e['id']}' 仍引用旧 id '{old_id}'")
        # 0 raw hits across live contracts (catches comments too).
        for name, text in raw.items():
            if old_id in text:
                errors.append(f"contracts/{name}: 旧 id '{old_id}' 仍有命中（应 0）")

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        print(f"check-legality-invariants: FAIL ({len(errors)} violation(s))",
              file=sys.stderr)
        return 1

    referenced = {rid: 0 for rid in rules_by_id}
    for e in opcodes:
        for ref in e.get("rule_refs") or []:
            if ref in referenced:
                referenced[ref] += 1
    print(
        f"check-legality-invariants: PASS "
        f"(root n=2: {len(ROOT_N_MNEMONICS)} mnemonics, rule '{ROOT_N_RULE}' "
        f"referenced {referenced.get(ROOT_N_RULE, 0)}×; "
        f"cfxha 记录 {len(cfx_records)} 条全部引用 '{CFX_RESERVED_RULE}' "
        f"({referenced.get(CFX_RESERVED_RULE, 0)}×); "
        f"renames {len(RULE_RENAMES)} 项旧 id 0 命中)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
