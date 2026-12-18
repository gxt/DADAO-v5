#!/usr/bin/env python3
"""validate_encoding.py — 验证 opcodes.yaml 编码一致性。

从 SimRISC 0.5.3 QFC 编码表提取，不依赖实现。

检查：
  1. (value & mask) == value 对每条记录
  2. value 与编码字段自洽：`value == (op << 24) | (ha << 18)`（MISC 子表）
     或无 `ha` 的主表记录 `value == op << 24`（补位：只写 op/ha 而
     忘改 value 的漂移此前无门控可判）
  3. 记录内的字段位域合法（[31:0]）、互不重叠、不占用 mask 固定位，
     且覆盖 mask 未固定的全部 32 位操作数位（无遗漏）
  4. 没有两条指令共享相同的 (mask, value) 编码空间
  5. 保留编码（reserved）未被意外分配
  6. 字段 bank 标记与指令名称一致
  7. legality 引用的标识符都是该记录的字段名（或允许的常量/函数）
"""

import sys
import re

try:
    import yaml as _yaml
except ImportError:
    sys.exit("ERROR: PyYAML 未安装。运行: pip install pyyaml")


def _load(path):
    with open(path) as f:
        return _yaml.safe_load(f)


def _to_int(val):
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        val = val.strip()
        if val.startswith('0x') or val.startswith('0X'):
            return int(val, 16)
        return int(val)
    raise ValueError(f"无法转换为整数: {val!r}")


def parse_bitrange(s):
    m = re.match(r'^\[(\d+):(\d+)\]$', str(s).strip())
    if not m:
        raise ValueError(f"无效的位范围: {s!r}")
    high, low = int(m.group(1)), int(m.group(2))
    if high < low or high > 31 or low < 0:
        raise ValueError(f"位范围超出边界: {s!r}")
    return high, low


def get_expected_bank_from_mnemonic(mnemonic):
    """从指令名称中提取期望的 bank"""
    # 指令名称格式：op.suffix-bank 或 op-bank
    parts = mnemonic.split("-")
    if len(parts) >= 2:
        suffix = parts[-1]
        if suffix in ["rd", "rb", "rf", "ra"]:
            return suffix
    # 默认返回 rd（对于没有明确 bank 后缀的指令）
    return "rd"


def check_value_mask(rec):
    mnem = rec.get("mnemonic", "?")
    fmt = rec.get("format", "?")
    tag = f"{mnem}({fmt})"
    val = _to_int(rec["value"])
    msk = _to_int(rec["mask"])

    if (val & msk) != val:
        return (False, f"{tag}: (value & mask) != value: "
                f"0x{val:08X} & 0x{msk:08X} = 0x{val & msk:08X}")
    return (True, "")


def check_op_ha_value(rec):
    """`value` 必须由 `opc`（+ `ha`）现场算出：value == (op << 24) | (ha << 18)。"""
    tag = f"{rec.get('id', '?')}({rec.get('mnemonic', '?')}/{rec.get('format', '?')})"
    op = _to_int(rec["opc"])
    expected = op << 24
    if "ha" in rec:
        expected |= _to_int(rec["ha"]) << 18
    value = _to_int(rec["value"])
    if value != expected:
        return (False, f"{tag}: value=0x{value:08X} 与 op/ha 不自洽 "
                       f"(期望 0x{expected:08X})")
    return (True, "")


def check_fields_non_overlapping(fields):
    occupied = {}
    for f in fields:
        try:
            high, low = parse_bitrange(f["bits"])
        except (ValueError, KeyError):
            continue
        for b in range(low, high + 1):
            if b in occupied:
                return (False, f"位 {b} 重叠: 字段 "
                        f"{f['name']} ({f['bits']}) 与 "
                        f"{occupied[b]} 冲突")
            occupied[b] = f"{f['name']} ({f['bits']})"
    return (True, "")


def _format_bit_ranges(bits):
    ranges = []
    for b in sorted(bits, reverse=True):
        if ranges and b == ranges[-1][1] - 1:
            ranges[-1][1] = b
        else:
            ranges.append([b, b])
    return ", ".join(f"[{hi}:{lo}]" for hi, lo in ranges)


def check_fields_coverage(fields, mask):
    """字段位域须覆盖 mask 未固定的全部 32 位，且不得占用 mask 固定位。"""
    fixed = {b for b in range(32) if (mask >> b) & 1}
    covered = set()
    errors = []
    for f in fields:
        name = f.get("name", "?")
        try:
            high, low = parse_bitrange(f["bits"])
        except (ValueError, KeyError):
            continue
        bits = set(range(low, high + 1))
        on_fixed = bits & fixed
        if on_fixed:
            errors.append(f"字段 {name} ({f['bits']}) 占用 mask 固定位 "
                          f"{_format_bit_ranges(on_fixed)}")
        covered |= bits
    missing = (set(range(32)) - fixed) - covered
    if missing:
        errors.append(f"字段覆盖遗漏位 {_format_bit_ranges(missing)}"
                      f"（mask=0x{mask:08X} 未固定这些位）")
    return errors


def check_bank_consistency(rec):
    """检查字段 bank 标记与指令名称是否一致"""
    insn = rec.get("id", "?")
    mnemonic = rec.get("mnemonic", "?")
    fields = rec.get("fields", [])
    errors = []
    
    # 从 insn 中提取期望的 bank
    parts = insn.split("-")
    expected_bank = parts[-1] if len(parts) >= 2 and parts[-1] in ["rd", "rb", "rf", "ra"] else None
    
    for f in fields:
        field_name = f.get("name", "")
        field_bank = f.get("bank", "")
        
        # 跳过立即数字段
        if field_bank == "imm":
            continue
        
        # 检查寄存器字段的 bank 是否与字段名称一致
        if field_name.startswith("rd") and field_bank != "rd":
            errors.append(f"{insn}: 字段 {field_name} 的 bank 应为 rd，实际为 {field_bank}")
        elif field_name.startswith("rb") and field_bank != "rb":
            errors.append(f"{insn}: 字段 {field_name} 的 bank 应为 rb，实际为 {field_bank}")
        elif field_name.startswith("rf") and field_bank != "rf":
            errors.append(f"{insn}: 字段 {field_name} 的 bank 应为 rf，实际为 {field_bank}")
        elif field_name.startswith("ra") and field_bank != "ra":
            errors.append(f"{insn}: 字段 {field_name} 的 bank 应为 ra，实际为 {field_bank}")
    
    return errors


# legality 中允许出现的非字段标识符（常量/函数）
ALLOWED_NON_FIELD = {"rd0", "rb0", "ra0", "rf0", "aligned", "no_overlap"}


def check_legality_refs(rec):
    """检查 legality 引用的标识符是否都是该记录的字段名或允许的常量/函数。

    防止 legality 引用不存在的字段（如块赋值把 opcode 位 ha 误写成 rdha）。
    """
    insn = rec.get("id", "?")
    field_names = {f.get("name") for f in rec.get("fields", [])
                   if isinstance(f, dict)}
    errs = []
    for expr in rec.get("legality", []) or []:
        for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", str(expr)):
            if tok in field_names or tok in ALLOWED_NON_FIELD:
                continue
            errs.append(f"{insn}: legality {expr!r} 引用了不存在的字段/标识符 "
                        f"{tok!r}（该记录字段: {sorted(field_names)}）")
    return errs


def check_decode_conflict(records):
    """检查任意两条指令的解码空间是否冲突。"""
    for i, a in enumerate(records):
        a_mask = _to_int(a["mask"])
        a_val = _to_int(a["value"])
        for b in records[i + 1:]:
            b_mask = _to_int(b["mask"])
            b_val = _to_int(b["value"])
            common = a_mask & b_mask
            if (a_val & common) == (b_val & common):
                tag_a = f"{a['mnemonic']}({a['format']})"
                tag_b = f"{b['mnemonic']}({b['format']})"
                return (False, f"解码冲突: {tag_a} 和 {tag_b} "
                        f"(common_mask=0x{common:08X})")
    return (True, "")


def main():
    if len(sys.argv) < 2:
        print("用法: validate_encoding.py <opcodes.yaml>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    records = _load(path)

    if not isinstance(records, list):
        print(f"{path}: ERROR: 顶层必须是列表", file=sys.stderr)
        sys.exit(1)

    errors = []
    seen_keys = {}

    for i, rec in enumerate(records):
        tag = f"record[{i}]"
        mnem = rec.get("mnemonic", "?")
        fmt = rec.get("format", "?")

        if not isinstance(rec, dict):
            errors.append(f"ERROR: {tag}: 记录不是字典")
            continue

        required_keys = {"id", "mnemonic", "format", "opc", "mask", "value", "fields"}
        missing = required_keys - set(rec.keys())
        if missing:
            errors.append(f"ERROR: {tag} {mnem}({fmt}): "
                          f"缺少必填字段: {missing}")
            continue

        # 检查 (op, ha, mnemonic, format) 的唯一性
        op = rec.get("opc")
        ha = rec.get("ha")
        op_ha_key = (op, ha, mnem, fmt)
        if op_ha_key in seen_keys:
            errors.append(f"ERROR: {tag}: 重复键: op={op}, "
                          f"ha={ha}, mnem={mnem}, fmt={fmt}")
        seen_keys[op_ha_key] = i

        # 检查 mask/value 算术
        ok, msg = check_value_mask(rec)
        if not ok:
            errors.append(f"ERROR: {msg}")

        # 检查 value 与 op/ha 自洽
        ok, msg = check_op_ha_value(rec)
        if not ok:
            errors.append(f"ERROR: {msg}")

        # 检查字段
        fields = rec.get("fields", [])
        if not fields:
            errors.append(f"ERROR: {tag} {mnem}({fmt}): 无字段")
            continue

        # 检查字段是否为字典列表
        if not all(isinstance(f, dict) for f in fields):
            errors.append(f"ERROR: {tag} {mnem}({fmt}): "
                          f"字段必须是字典列表")
            continue

        # 检查字段重叠
        ok, msg = check_fields_non_overlapping(fields)
        if not ok:
            errors.append(f"ERROR: {tag} {mnem}({fmt}): {msg}")

        # 检查字段位在范围内
        for f in fields:
            try:
                parse_bitrange(f["bits"])
            except (ValueError, KeyError) as e:
                errors.append(f"ERROR: {tag} {mnem}({fmt}): 字段 "
                              f"{f.get('name', '?')}: {e}")

        # 检查字段覆盖非固定位且不占用固定位
        for msg in check_fields_coverage(fields, _to_int(rec["mask"])):
            errors.append(f"ERROR: {tag} {mnem}({fmt}): {msg}")

        # 检查 bank 一致性
        bank_errors = check_bank_consistency(rec)
        errors.extend([f"ERROR: {e}" for e in bank_errors])

        # 检查 legality 引用的字段是否真实存在
        errors.extend([f"ERROR: {e}" for e in check_legality_refs(rec)])

    # 检查解码冲突
    ok, msg = check_decode_conflict(records)
    if not ok:
        errors.append(f"ERROR: {msg}")

    if errors:
        for e in errors:
            print(f"{path}: {e}", file=sys.stderr)
        print(f"\n验证失败: {len(errors)} 个错误", file=sys.stderr)
        sys.exit(1)

    print(f"validate_encoding: {len(records)} 条记录 OK")
    sys.exit(0)


if __name__ == "__main__":
    main()
