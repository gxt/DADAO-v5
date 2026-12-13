#!/usr/bin/env python3
"""`tests/fuzz/rules.py` + `gen.py` 的自检（>=20 条断言，可现场失败）。

运行：`python3 tests/fuzz/test_rules.py -v`

覆盖：
* 契约覆盖：263 条 op / 18 条规则 / 每条规则的指令数（取自调研 §4.1 的
  独立表，不读被测实现的派生结果）；
* 编码闭环：263 条 op 的 `decode(encode(x)) == id`，1000 条随机字反查；
* 18 条规则各自「合法样例通过 + 反例失败」；
* one-hot / SBZ / cfxha / 对齐 / 窗口 / 双目的 / RAS / UNDI / IALIGN 的边界；
* 同种子同输出（库调用 + CLI 两种口径）。
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gen  # noqa: E402
import rules  # noqa: E402

# 调研 `m21-random-diff-research.md` §4.1 的独立表（不来自 rules.py）
EXPECTED_RULE_INSTRS = {
    "dst_rd0": 147,
    "dst_rd0_nonzero": 1,
    "dst_dual_same": 7,
    "dst_rb0": 11,
    "dst_rf0": 40,
    "mreg_zero": 30,
    "mreg_range_overflow": 30,
    "mreg_range_overlap": 3,
    "mreg_range_addr_overlap": 8,
    "excp_malign": 32,
    "excp_ialign": 0,
    "encode_sbz": 30,
    "encode_cfx_reserved": 5,
    "encode_onehot": 21,
    "excp_undi": 0,
    "encode_fp_root_n": 2,
    "excp_rasof": 0,
    "excp_rasuf": 0,
}
ORPHAN_RULES = {"excp_ialign", "excp_undi", "excp_rasof", "excp_rasuf"}


class FuzzRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.rng = random.Random(20261211)

    # ------------------------------------------------------------------ 覆盖
    def test_00_report_coverage(self):
        """现场打印 263/18 与逐规则计数（验收要求的覆盖报表）。"""
        print(f"ops={len(self.cat.ops)} rules={len(self.cat.rules)}")
        for rid in self.cat.rules:
            print(f"  {rid:28s} {len(self.cat.ops_for_rule(rid)):4d}")
        self.assertEqual(len(self.cat.ops), 263)
        self.assertEqual(len(self.cat.rules), 18)

    def test_01_rule_counts_match_research(self):
        counts = {rid: len(self.cat.ops_for_rule(rid)) for rid in self.cat.rules}
        self.assertEqual(counts, EXPECTED_RULE_INSTRS)
        self.assertEqual(sum(counts.values()), 367)
        with_refs = [op for op in self.cat.ops.values() if op.rule_refs]
        self.assertEqual(len(with_refs), 247)

    def test_02_rule_id_sets(self):
        self.assertEqual(set(self.cat.rules), set(EXPECTED_RULE_INSTRS))
        zero = {rid for rid in self.cat.rules
                if not self.cat.ops_for_rule(rid)}
        self.assertEqual(zero, ORPHAN_RULES)
        for op in self.cat.ops.values():
            self.assertTrue(set(op.rule_refs) <= set(self.cat.rules), op.id)

    def test_04_every_reference_has_constraint(self):
        for op in self.cat.ops.values():
            have = {c.rule_id for c in self.cat.constraints[op.id]}
            for rule_id in op.rule_refs:
                if rule_id in ORPHAN_RULES:
                    continue
                self.assertIn(rule_id, have, f"{op.id} / {rule_id}")

    def test_03_no_rule_ops(self):
        no_rule = {op.id for op in self.cat.ops.values() if not op.rule_refs}
        self.assertEqual(len(no_rule), 16)
        for op_id in ("st.b_rrii_rd", "set.w_rwii_rf", "jump_iiii_rb",
                      "call_iiii_ra", "br.n_riii_rd"):
            self.assertIn(op_id, no_rule)

    # ------------------------------------------------------------ 编码闭环
    def test_10_all_ops_roundtrip(self):
        for op_id in self.cat.ops:
            values = self.cat.sample(self.rng, op_id)
            word = self.cat.encode(op_id, values)
            self.assertEqual(self.cat.decode(word), op_id, op_id)
            self.assertEqual(self.cat.check(op_id, values), [], op_id)
            domains = self.cat.domains[op_id]
            for name, val in values.items():
                self.assertIn(val, domains[name], f"{op_id}.{name}")

    def test_11_thousand_words_decode(self):
        records = gen.generate(self.cat, seed=1234, count=1000)
        self.assertEqual(len(records), 1000)
        self.assertEqual(len({r["seq"] for r in records}), 1000)
        for rec in records:
            word = int(rec["word"], 16)
            self.assertEqual(self.cat.decode(word), rec["id"], rec["word"])

    def test_12_illegal_words_do_not_decode(self):
        for word in (0x00000000, 0xFFFFFFFF, 0xDEADBEEF, 0xFF000000):
            self.assertIsNone(self.cat.decode(word), f"0x{word:08x}")
        legal = int(gen.generate(self.cat, 7, 1)[0]["word"], 16)
        self.assertIsNotNone(self.cat.decode(legal))

    def test_13_illegal_legality_still_decodes_to_id(self):
        values = self.cat.sample(self.rng, "ld.o_rrii_rd")
        values["rdha"] = 0
        word = self.cat.encode("ld.o_rrii_rd", values)
        self.assertEqual(self.cat.decode(word), "ld.o_rrii_rd")
        bad = [v.rule_id for v in self.cat.check("ld.o_rrii_rd", values)]
        self.assertIn("dst_rd0", bad)

    def test_14_encode_rejects_overwide_or_missing(self):
        with self.assertRaises(ValueError):
            self.cat.encode("ld.o_rrii_rd",
                            {"rdha": 64, "rbhb": 0, "imms12": 0})
        with self.assertRaises(KeyError):
            self.cat.encode("ld.o_rrii_rd", {"rdha": 1, "rbhb": 0})

    # ------------------------------------------------------- 18 条规则自检
    def test_20_every_rule_has_witness_and_violation(self):
        for rule_id in self.cat.rules:
            kind, op_id, word, ctx = self.cat.witness(rule_id)
            if kind == "insn":
                self.assertEqual(self.cat.check(op_id, ctx), [], rule_id)
            else:
                self.assertEqual(self.cat.check_context(rule_id, ctx), [], rule_id)
            _, _, _, bad_ctx, bad = self.cat.violation_example(rule_id)
            self.assertIn(rule_id, {v.rule_id for v in bad}, rule_id)

    # ---------------------------------------------------- 单条规则的边界值
    def test_21_dst_rd0(self):
        values = self.cat.sample(self.rng, "ldm.ub_rrri_rd")
        values["rdha"] = 0
        self.assertIn("dst_rd0",
                      {v.rule_id for v in self.cat.check("ldm.ub_rrri_rd", values)})
        values["rdha"] = 1
        self.assertNotIn("dst_rd0",
                         {v.rule_id for v in self.cat.check("ldm.ub_rrri_rd", values)})

    def test_22_dst_rb0_rf0(self):
        values = self.cat.sample(self.rng, "ld.o_rrii_rb")
        values["rbha"] = 0
        self.assertIn("dst_rb0",
                      {v.rule_id for v in self.cat.check("ld.o_rrii_rb", values)})
        values = self.cat.sample(self.rng, "ftadd_orrr_rf")
        values["rfhb"] = 0
        self.assertIn("dst_rf0",
                      {v.rule_id for v in self.cat.check("ftadd_orrr_rf", values)})

    def test_23_dual_same(self):
        op = "add.uo_rrrr_rd"
        base = self.cat.sample(self.rng, op)
        for a, b, ok in ((5, 5, False), (0, 0, False), (0, 5, True), (5, 0, True)):
            values = dict(base, rdha=a, rdhb=b)
            bad = {v.rule_id for v in self.cat.check(op, values)}
            self.assertEqual("dst_dual_same" not in bad, ok, (a, b, bad))

    def test_24_ret_rd0_nonzero(self):
        base = self.cat.sample(self.rng, "ret_riii_ra")
        for dst, imm, ok in ((0, 1, False), (0, 0, True), (3, 1, True)):
            values = dict(base, rdha=dst, imms18=imm)
            bad = {v.rule_id for v in self.cat.check("ret_riii_ra", values)}
            self.assertEqual("dst_rd0_nonzero" not in bad, ok, (dst, imm, bad))

    def test_25_mreg_zero_and_overflow(self):
        base = self.cat.sample(self.rng, "ldm.ub_rrri_rd")
        bad = {v.rule_id for v in self.cat.check(
            "ldm.ub_rrri_rd", dict(base, immu6=0))}
        self.assertIn("mreg_zero", bad)
        bad = {v.rule_id for v in self.cat.check(
            "ldm.ub_rrri_rd", dict(base, rdha=63, immu6=2))}
        self.assertIn("mreg_range_overflow", bad)

    def test_26_mreg_overlap(self):
        base = self.cat.sample(self.rng, "rd2rd_orri_rd")
        bad = {v.rule_id for v in self.cat.check(
            "rd2rd_orri_rd", dict(base, rdhb=10, rdhc=12, immu6=4))}
        self.assertIn("mreg_range_overlap", bad)
        good = {v.rule_id for v in self.cat.check(
            "rd2rd_orri_rd", dict(base, rdhb=10, rdhc=20, immu6=4))}
        self.assertNotIn("mreg_range_overlap", good)

    def test_27_mreg_addr_overlap(self):
        base = self.cat.sample(self.rng, "ldm.o_rrri_rd")
        bad = {v.rule_id for v in self.cat.check(
            "ldm.o_rrri_rd", dict(base, rdha=10, rdhc=12, immu6=4))}
        self.assertIn("mreg_range_addr_overlap", bad)
        good = {v.rule_id for v in self.cat.check(
            "ldm.o_rrri_rd", dict(base, rdha=10, rdhc=20, immu6=4))}
        self.assertNotIn("mreg_range_addr_overlap", good)

    def test_28_onehot(self):
        self.assertEqual(self.cat.legal_values("rev.t_orri_rd", "immu6"),
                         (1, 2, 4, 8, 16))
        self.assertEqual(self.cat.legal_values("rev.o_orri_rd", "immu6"),
                         (1, 2, 4, 8, 16, 32))
        self.assertEqual(self.cat.legal_values("rev.w_orri_rd", "immu6"),
                         (1, 2, 4, 8))
        self.assertEqual(self.cat.legal_values("rev.b_orri_rd", "immu6"),
                         (1, 2, 4))
        self.assertEqual(self.cat.legal_values("ft2it_orri_rf", "immu6"),
                         rules.ONEHOT_K_VALUES)

        base = self.cat.sample(self.rng, "rev.t_orri_rd")
        self.assertIn("encode_onehot", {v.rule_id for v in self.cat.check(
            "rev.t_orri_rd", dict(base, immu6=32))})
        self.assertIn("encode_onehot", {v.rule_id for v in self.cat.check(
            "rev.t_orri_rd", dict(base, immu6=3))})
        self.assertNotIn("encode_onehot", {v.rule_id for v in self.cat.check(
            "rev.t_orri_rd", dict(base, immu6=16))})
        conv = self.cat.sample(self.rng, "ft2it_orri_rf")
        self.assertNotIn("encode_onehot", {v.rule_id for v in self.cat.check(
            "ft2it_orri_rf", dict(conv, immu6=32))})

    def test_29_sbz(self):
        self.assertEqual(self.cat.legal_values("shl.b_orri_rd", "immu6"),
                         tuple(range(8)))
        self.assertEqual(self.cat.legal_values("shr.uw_orri_rd", "immu6"),
                         tuple(range(16)))
        self.assertEqual(self.cat.legal_values("ft2fo_orri_rf", "immu6"), (0,))
        self.assertEqual(self.cat.legal_values("escape_ciii_cfx", "imms18"), (0,))
        self.assertEqual(self.cat.legal_values("lr.o.nn_orrr_rd", "rdhb"), (0,))
        self.assertEqual(max(self.cat.legal_values("fence_ciii_cfx", "immu18")),
                         0xFFF)
        self.assertEqual(max(self.cat.legal_values("swym_oiii_imm", "immu18")),
                         0xFFF)

        def sbz_violations(op_id, **patch):
            base = self.cat.sample(self.rng, op_id)
            return {v.rule_id for v in self.cat.check(op_id, dict(base, **patch))}

        self.assertIn("encode_sbz", sbz_violations("shl.b_orri_rd", immu6=8))
        self.assertIn("encode_sbz", sbz_violations("shl.t_orri_rd", immu6=32))
        self.assertNotIn("encode_sbz", sbz_violations("shl.b_orri_rd", immu6=7))
        self.assertIn("encode_sbz", sbz_violations("ft2fo_orri_rf", immu6=1))
        self.assertIn("encode_sbz", sbz_violations("escape_ciii_cfx", imms18=1))
        self.assertIn("encode_sbz", sbz_violations("lr.o.nn_orrr_rd", rdhb=1))

    def test_30_cfx_reserved(self):
        self.assertEqual(self.cat.legal_values("trap_ciii_cfx", "cfxha"),
                         self.cat.cfx_allowed)
        self.assertEqual(self.cat.cfx_allowed,
                         (0, 1, 2, 3, 4, 5, 15, 32, 33, 61, 62, 63))
        base = self.cat.sample(self.rng, "trap_ciii_cfx")
        for value, ok in ((6, False), (14, False), (16, False), (34, False),
                          (0, True), (1, True), (33, True), (63, True)):
            values = dict(base, cfxha=value)
            bad = {v.rule_id for v in self.cat.check("trap_ciii_cfx", values)}
            self.assertEqual("encode_cfx_reserved" not in bad, ok, (value, bad))

    def test_31_fp_root_n(self):
        self.assertEqual(self.cat.legal_values("ftroot_orri_rf", "immu6"), (2,))
        base = self.cat.sample(self.rng, "ftroot_orri_rf")
        self.assertIn("encode_fp_root_n", {v.rule_id for v in self.cat.check(
            "ftroot_orri_rf", dict(base, immu6=3))})
        self.assertNotIn("encode_fp_root_n", {v.rule_id for v in self.cat.check(
            "ftroot_orri_rf", dict(base, immu6=2))})

    def test_32_alignment(self):
        self.assertEqual(self.cat.alignment("ld.o_rrii_rd"), 8)
        self.assertEqual(self.cat.alignment("ld.ut_rrii_rd"), 4)
        self.assertEqual(self.cat.alignment("ld.st_rrii_rd"), 4)
        self.assertEqual(self.cat.alignment("ld.uw_rrii_rd"), 2)
        self.assertIsNone(self.cat.alignment("ld.sb_rrii_rd"))
        self.assertEqual(self.cat.alignment("stm.o_rrri_rd"), 8)
        aligned = self.cat.ram_base
        self.assertTrue(self.cat.check_address("ld.o_rrii_rd", aligned))
        self.assertFalse(self.cat.check_address("ld.o_rrii_rd", aligned + 1))
        self.assertFalse(self.cat.check_address("ld.o_rrii_rd", aligned + 4))

    def test_33_ialign_and_undi(self):
        self.assertEqual(self.cat.check_context(
            "excp_ialign", {"pc": self.cat.ram_base + 0x2000}), [])
        self.assertIn("excp_ialign", {v.rule_id for v in self.cat.check_context(
            "excp_ialign", {"pc": self.cat.ram_base + 0x2002})})
        self.assertIn("excp_undi", {v.rule_id for v in self.cat.check_context(
            "excp_undi", {"word": 0})})
        word = int(gen.generate(self.cat, 5, 1)[0]["word"], 16)
        self.assertEqual(self.cat.check_context("excp_undi", {"word": word}), [])

    def test_34_ras(self):
        full = 63 << 48
        self.assertIn("excp_rasof", {v.rule_id for v in self.cat.check_context(
            "excp_rasof", {"op": "push", "ra0": full, "ra63": 0})})
        self.assertEqual(self.cat.check_context(
            "excp_rasof", {"op": "push", "ra0": full | 1, "ra63": 0}), [])
        self.assertIn("excp_rasuf", {v.rule_id for v in self.cat.check_context(
            "excp_rasuf", {"op": "pop", "ra0": 0, "ra63": 0})})
        self.assertIn("excp_rasuf", {v.rule_id for v in self.cat.check_context(
            "excp_rasuf", {"op": "pop", "ra0": 1 << 48, "ra63": 0})})
        self.assertEqual(self.cat.check_context(
            "excp_rasuf", {"op": "pop", "ra0": 1 << 48, "ra63": 1 << 48}), [])

    # --------------------------------------------------------- 生成器稳定性
    def test_40_gen_library_determinism(self):
        a = gen.generate(self.cat, 42, 200)
        b = gen.generate(self.cat, 42, 200)
        c = gen.generate(self.cat, 43, 200)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertEqual([r["seq"] for r in a], list(range(1, 201)))

    def test_41_gen_cli_determinism(self):
        cmd = [sys.executable, str(HERE / "gen.py"),
               "--seed", "42", "--count", "80"]
        run = lambda: subprocess.run(
            cmd, cwd=rules.ROOT, capture_output=True, text=True,
            env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
            check=True)
        out1 = run().stdout
        out2 = run().stdout
        self.assertEqual(out1, out2)
        records = [json.loads(line) for line in out1.splitlines()]
        self.assertEqual(len(records), 80)
        self.assertEqual(records[0]["seq"], 1)
        for rec in records:
            self.assertEqual(self.cat.decode(int(rec["word"], 16)), rec["id"])

    def test_42_gen_rule_filter(self):
        records = gen.generate(self.cat, 9, 30, rule="encode_onehot")
        self.assertEqual(len(records), 30)
        for rec in records:
            self.assertIn("encode_onehot", self.cat.ops[rec["id"]].rule_refs)

    # --------------------------------------------------------- 机器几何约束
    def test_50_machine_ram_window(self):
        self.assertEqual(self.cat.ram_base, 0xFFFF_FF00_0000)
        self.assertEqual(self.cat.ram_size, 0x4_0000)
        self.assertTrue(self.cat.ram_base <= self.cat.ram_base + 0x2000
                        < self.cat.ram_base + self.cat.ram_size)

    def test_51_cfx_machine_subset(self):
        import yaml
        raw = yaml.safe_load(
            (rules.ROOT / "sdd" / "data" / "machine.yaml").read_text(encoding="utf-8"))
        seen = 0
        for profile in raw["profiles"].values():
            blocks = (profile.get("cfx_sram") or {}).get("blocks") or {}
            for block in blocks.values():
                seen += 1
                self.assertIn(block["cfxha"], self.cat.cfx_allowed)
        self.assertGreaterEqual(seen, 9)


if __name__ == "__main__":
    unittest.main(verbosity=2)
