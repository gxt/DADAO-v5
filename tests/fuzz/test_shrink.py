#!/usr/bin/env python3
"""`tests/fuzz/shrink.py` 的自检 + 收缩验收演示（`m21-testcases-009`）。

运行：``python3 tests/fuzz/test_shrink.py -v``

人造发散用例（验收 2）：主体 256 槽，把槽 187 的**期望 trace** 改成
``word ^ 1``；判据 = 「两方 trace 逐条不同」。收缩必须只留下槽 187
（其余槽换成 `swym 0`），并给出收缩前后长度与槽号（含绝对槽号）。

本文件不读 QEMU/IDL：判据是进程内的 trace 模型，只验证**搜索算法与
`swym 0` 替换语义**；真实 trace 判据由调用方注入（见 `shrink()` 文档）。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import layout  # noqa: E402
import manifest  # noqa: E402
import rules  # noqa: E402
import shrink  # noqa: E402

CULPRIT = 187


class ShrinkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.lay = layout.load(catalog=cls.cat)
        cls.nop = layout.nop_word(cls.cat)
        cls.body = manifest.body_words(cls.cat, cls.lay, seed=21_000, index=0)
        assert len(cls.body) == cls.lay.body_slots

    # -- 判据模型 ----------------------------------------------------------
    def _trace(self, program):
        return [(i, w) for i, w in enumerate(program) if w != self.nop]

    def _expected(self, program):
        # 「改一条指令的期望 trace」：槽 CULPRIT 的记录值被改写 1 位。
        return [(i, (w ^ 1) if i == CULPRIT else w)
                for i, w in enumerate(program) if w != self.nop]

    def _diverges(self, candidate):
        return self._trace(candidate) != self._expected(candidate)

    # -- 验收 2：缩到最小槽 ------------------------------------------------
    def test_01_shrink_to_single_slot(self):
        seen: list[list[int]] = []

        def judge(candidate):
            seen.append([i for i, w in enumerate(candidate) if w != self.nop])
            return self._diverges(candidate)

        res = shrink.shrink(self.body, judge, self.nop)
        print("\n" + res.report())
        print(f"  kept body slot={res.kept} "
              f"absolute slot={[self.lay.body_slot_number(i) for i in res.kept]} "
              f"addr={[hex(self.lay.body_slot_addr(i)) for i in res.kept]}")
        print(f"  original={res.original} final={res.final} "
              f"calls={res.calls} 1-minimal={res.one_minimal}")

        self.assertEqual(res.original, self.lay.body_slots)
        self.assertEqual(res.final, 1)
        self.assertEqual(res.kept, (CULPRIT,))
        self.assertTrue(res.one_minimal)
        self.assertEqual(len(res.removed), res.original - 1)

        # 收缩结果可物化：长度/地址不变，被删槽恰为 `swym 0`，保留槽原字不变。
        out = shrink.materialize(self.body, res.kept, self.nop)
        self.assertEqual(len(out), self.lay.body_slots)
        for i, word in enumerate(out):
            if i == CULPRIT:
                self.assertEqual(word, self.body[i])
            else:
                self.assertEqual(word, self.nop)
        self.assertTrue(self._diverges(out))

        # 自后向前：第一个「少于全量」的候选删掉的是尾部块，不含 187。
        removals = [c for c in seen if len(c) < len(self.body)]
        self.assertTrue(removals)
        first = removals[0]
        self.assertNotIn(CULPRIT, first)
        self.assertLess(max(first), CULPRIT)
        self.assertLessEqual(max(first), len(self.body) - 2)

    def test_02_identity_judge_has_no_divergence(self):
        """未改期望 trace 时判据恒假 ⇒ `shrink` 必须拒绝（不得假装收缩成功）。"""
        with self.assertRaises(ValueError):
            shrink.shrink(self.body, lambda c: False, self.nop)

    def test_03_materialize_preserves_length_and_addresses(self):
        kept = (CULPRIT, 3, 5)
        out = shrink.materialize(self.body, kept, self.nop)
        self.assertEqual(len(out), len(self.body))
        self.assertEqual([out[i] for i in kept],
                         [self.body[i] for i in kept])
        self.assertEqual(out.count(self.nop), len(self.body) - len(kept))

    def test_04_deterministic(self):
        first = shrink.shrink(self.body, self._diverges, self.nop)
        second = shrink.shrink(self.body, self._diverges, self.nop)
        self.assertEqual(first, second)

    # -- `swym 0` 语义 ------------------------------------------------------
    def test_05_nop_is_swym_zero(self):
        self.assertEqual(self.cat.decode(self.nop), "swym_oiii_imm")
        field = self.cat.ops["swym_oiii_imm"].field("immu18")
        imm = (self.nop >> field.lo) & ((1 << field.width) - 1)
        self.assertEqual(imm, 0)
        # 主体池不含 swym（nop 只能由收缩产生，不能混进原始流）。
        self.assertNotIn(self.nop, self.body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
