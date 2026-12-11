#!/usr/bin/env python3
"""trap-mode 生成/口径的自检（`m21-testcases-012`）。

运行：``python3 tests/fuzz/test_trap.py -v``

期望值**独立派生**自 `spec/`/`contracts/`（不是从生成器结果反推）：
ILLI 的 SBZ 位段、IALIGN 的 `pc+2`、RASOF 的 `RACNT=63/MRPTR=0`、RASUF 的
`RACNT=0/MRPTR=0`、UNDI 的全零保留字、MALIGN 的 8 B 对齐要求。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import gen  # noqa: E402
import layout  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import legs.qemu as qleg  # noqa: E402
import manifest  # noqa: E402
import rules  # noqa: E402


class TrapGenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.lay = layout.load(catalog=cls.cat)
        cls.slot = cls.lay.body_slot_base + cls.lay.body_slots // 2

    def _sequence(self, kind, slot=None):
        return gen.trap_trigger_sequence(
            self.cat, self.lay, kind, self.slot if slot is None else slot,
            manifest.machine_profile.HMON_DATA_BASE,
            manifest.machine_profile.HMON_FRAME["RETURN"])

    def test_01_cause_bits_from_spec(self):
        # spec/DADAO-12 §3.6：cfx0–cfx3 的同步 cause one-hot。
        self.assertEqual(gen.TRAP_CAUSE, {
            "ILLI": 1 << 8, "UNDI": 1 << 9, "RASOF": 1 << 10,
            "RASUF": 1 << 11, "MALIGN": 1 << 12, "IALIGN": 1 << 13})
        self.assertEqual(gen.trap_cause_kind("0x0000000000000100"), "ILLI")
        self.assertEqual(gen.trap_cause_kind("0x0000000000002000"), "IALIGN")
        self.assertIsNone(gen.trap_cause_kind("0x3"))

    def test_02_return_frame_points_to_next_slot(self):
        for kind in gen.TRAP_KINDS:
            words = self._sequence(kind)
            # 返回点 = 触发槽（全局 slot）的下一槽绝对地址。
            want = self.lay.slot_addr(self.slot + 1)
            value = self._imm_value(words, "rd", 59)
            self.assertEqual(value, want,
                             f"{kind}: 返回点 0x{value:x} != 0x{want:x}")

    def test_03_illi_is_sbz_violation(self):
        words = self._sequence("ILLI")
        word = words[-1]
        self.assertEqual(self.cat.decode(word), "swym_oiii_imm")
        self.assertNotEqual((word >> 12) & 0x3F, 0)  # immu18[17:12] 非零

    def test_04_undi_is_reserved_zero(self):
        words = self._sequence("UNDI")
        self.assertEqual(words[-1], 0)
        self.assertIsNone(self.cat.decode(0))

    def test_05_ialign_jumps_pc_plus_2(self):
        words = self._sequence("IALIGN")
        jump, setup = words[-1], words[-2]
        self.assertEqual(self.cat.decode(jump), "jump_rrii_rb")
        self.assertEqual(self.cat.decode(setup), "set.zw_rwii_rd")
        self.assertEqual(self._fields("set.zw_rwii_rd", setup)["immu16"], 2)
        f = self._fields("jump_rrii_rb", jump)
        self.assertEqual((f["rbha"], f["imms12"]), (0, 0))  # rb0 = 本指令 IP
        self.assertEqual(self._fields("set.zw_rwii_rd", setup)["rdha"], f["rdhb"])

    def test_06_malign_load_is_8b_misaligned(self):
        words = self._sequence("MALIGN")
        self.assertEqual(self.cat.decode(words[-1]), "ld.o_rrii_rd")
        base = self._imm_value(words, "rb", 57)
        self.assertEqual(base % 8, 4)      # ld.o 要求 8 B，错位 4
        self.assertEqual(base, self.lay.result_base + 4)

    def _ras_values(self, words):
        ra0 = self._imm_value(words, "rd", 58)
        return ra0

    def test_07_rasof_is_full_ras(self):
        words = self._sequence("RASOF")
        self.assertEqual(self.cat.decode(words[-1]), "call_iiii_ra")
        self.assertEqual(self.cat.decode(words[-2]), "rd2ra_orri_ra")
        ra0 = self._ras_values(words)
        self.assertEqual((ra0 >> 48) & 0x3F, 63)   # RACNT = 63
        self.assertEqual(ra0 & ((1 << 48) - 1), 0)  # MRPTR = 0

    def test_08_rasuf_is_empty_ras(self):
        words = self._sequence("RASUF")
        self.assertEqual(self.cat.decode(words[-1]), "ret_riii_ra")
        f = self._fields("ret_riii_ra", words[-1])
        self.assertEqual((f["rdha"], f["imms18"]), (0, 0))
        ra0 = self._ras_values(words)
        self.assertEqual(ra0, 0)                    # RACNT = 0, MRPTR = 0

    def test_09_build_trap_manifest_is_consistent(self):
        data = manifest.build_trap(self.cat, self.lay, 7, 3,
                                   kinds=("ILLI", "IALIGN", "UNDI"))
        self.assertEqual(data["count"], 9)
        self.assertEqual(manifest.verify_trap(data, self.cat), [])
        kinds = [ex["kind"] for ex in data["examples"]]
        self.assertEqual(kinds, ["ILLI"] * 3 + ["IALIGN"] * 3 + ["UNDI"] * 3)

    # -- helpers -----------------------------------------------------------
    def _fields(self, op_id, word):
        out = {}
        for f in self.cat.ops[op_id].fields:
            raw = (word >> f.lo) & ((1 << f.width) - 1)
            out[f.name] = raw
        return out

    def _imm_value(self, words, bank, reg):
        """从生成的装机序列重算 ``imm64`` 写入的 64 位值（独立于生成器）。"""
        suffix = "rd" if bank == "rd" else "rb"
        field = "rdha" if bank == "rd" else "rbha"
        value = None
        for word in words:
            op = self.cat.decode(word)
            if op == f"set.zw_rwii_{suffix}":
                f = self._fields(op, word)
                if f[field] == reg:
                    value = f["immu16"]
            elif op == f"or.w_rwii_{suffix}":
                f = self._fields(op, word)
                if f[field] == reg and value is not None:
                    value |= f["immu16"] << (16 * f["wpN"])
        return value


class TrapFormatTest(unittest.TestCase):
    def _record(self, *, id_, mn, exc):
        return {"seq": 1, "pc": "0x0000ffffff002000",
                "insn": "0x00000000", "id": id_, "mn": mn,
                "dst": [], "val": [], "exc": exc}

    def test_10_undi_null_id_allowed_only_with_undi_exc(self):
        exc = {"cfx": 3, "cause": "0x0000000000000200",   # UNDI = 1<<9
               "ip": "0x0000ffffff002000", "info": "0x0000000000000000"}
        ok = self._record(id_=None, mn=None, exc=exc)
        self.assertEqual(idl_leg.check_trace([ok]), [])
        bad = self._record(id_=None, mn=None, exc=None)
        self.assertTrue(idl_leg.check_trace([bad]))

    def test_11_fold_fetch_faults_drops_misaligned_pc(self):
        recs = [{"pc": "0x0000ffffff002280"},
                {"pc": "0x0000ffffff002282"},   # IALIGN 非法 IP
                {"pc": "0x00000fff00000000"}]
        kept, dropped = qleg.fold_fetch_faults(recs)
        self.assertEqual(dropped, 1)
        self.assertEqual([r["pc"] for r in kept],
                         ["0x0000ffffff002280", "0x00000fff00000000"])


if __name__ == "__main__":
    unittest.main()
