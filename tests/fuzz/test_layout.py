#!/usr/bin/env python3
"""`tests/fuzz/layout.py` 的自检（`m21-testcases-009`）。

运行：``python3 tests/fuzz/test_layout.py -v``

期望值**不取自 `layout.py` 的派生结果**：本文件直接读
``contracts/machine.yaml`` 与 ``tests/ee-tiny/runtime.yaml``，独立重算
「数据区上界」与槽位地址，再与被测模块对照（防止自比假绿）。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import layout  # noqa: E402
import rules  # noqa: E402


class LayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.lay = layout.load(catalog=cls.cat)
        root = HERE.parents[1]
        cls.machine = yaml.safe_load(
            (root / "contracts" / "machine.yaml").read_text(encoding="utf-8"))
        cls.runtime = yaml.safe_load(
            (root / "tests" / "ee-tiny" / "runtime.yaml").read_text(
                encoding="utf-8"))

    def test_01_slot_addresses_are_absolute_constants(self):
        entry = int(self.runtime["entry"])
        self.assertEqual(self.lay.entry, entry)
        for i in range(self.lay.slot_count):
            self.assertEqual(self.lay.slot_addr(i), entry + 4 * i)
        # 相邻槽严格相差 4 B（收缩换 `swym 0` 不移动任何槽）。
        self.assertEqual(self.lay.body_slot_addr(1) - self.lay.body_slot_addr(0), 4)
        last = self.lay.slot_addr(self.lay.slot_count - 1)
        self.assertLessEqual(last + 4, entry + int(self.runtime["image_window"]))

    def test_02_data_upper_bound(self):
        """数据区 = [镜像窗口末, 栈+guard 之下)，独立重算。"""
        entry = int(self.runtime["entry"])
        window = int(self.runtime["image_window"])
        sp = int(self.runtime["sp"])
        stack = int(self.runtime["stack_size"])
        guard = int(self.runtime["guard_size"])
        expect_base = entry + window
        expect_end = sp - stack - guard
        ram = self.machine["profiles"]["tiny"]["ram"]
        ram_base, ram_size = int(ram["base"]), int(ram["size"])

        self.assertEqual(self.lay.data_base, expect_base)
        self.assertEqual(self.lay.data_end, expect_end)
        self.assertEqual(self.lay.data_size, expect_end - expect_base)
        self.assertEqual(self.lay.data_size, 0x4000)      # Tiny：16 KiB 空闲区
        self.assertGreaterEqual(self.lay.data_base, ram_base)
        self.assertLessEqual(self.lay.data_end, ram_base + ram_size)
        self.assertEqual(self.lay.guard_base, expect_end)
        self.assertEqual(ram_size, 0x4_0000)              # 256 KiB RAM 窗口

    def test_03_result_and_exit_block_reuse_existing_layout(self):
        self.assertEqual(self.lay.result_base, int(self.runtime["signature_base"]))
        self.assertEqual(self.lay.result_size, int(self.runtime["dump_size"]))
        self.assertEqual(self.lay.exit_block, int(self.runtime["exit_block"]))
        # 结果缓冲与 dump 区、镜像、数据区互不重叠（self.lay.check() 已判，这里独立复核）。
        rb, rs = self.lay.result_base, self.lay.result_size
        self.assertFalse(rb < self.lay.dump_base + self.lay.dump_size
                         and self.lay.dump_base < rb + rs)
        self.assertFalse(rb < self.lay.data_end and self.lay.data_base < rb + rs)
        self.assertFalse(rb < self.lay.entry + 4 * self.lay.slot_count
                         and self.lay.entry < rb + rs)

    def test_04_prologue_and_epilogue_fit(self):
        pro = layout.make_prologue(self.cat, self.lay)
        self.assertEqual(len(pro), self.lay.prologue_slots)
        self.assertTrue(all(0 <= w <= 0xFFFF_FFFF for w in pro))
        self.assertTrue(all(self.cat.decode(w) is not None for w in pro))
        for code in (1, 42, 255):
            epi = layout.make_epilogue(self.cat, self.lay, code)
            self.assertLessEqual(len(epi), layout.EPILOGUE_SLOTS)
            self.assertTrue(all(self.cat.decode(w) is not None for w in epi))
        with self.assertRaises(layout.LayoutError):
            layout.make_epilogue(self.cat, self.lay, 0)
        with self.assertRaises(layout.LayoutError):
            layout.make_epilogue(self.cat, self.lay, 256)

    def test_05_bad_geometry_fails_closed(self):
        import dataclasses
        bad = dataclasses.replace(self.lay, sp=0xFFFF_FF00_2000)
        with self.assertRaises(layout.LayoutError):
            bad.check()


if __name__ == "__main__":
    unittest.main(verbosity=2)
