#!/usr/bin/env python3
"""`tdd/fuzz` board 目标的离线自检（不需要板/串口）。

覆盖三块：

* **布局/清单**：`target=board` 与 `sim` 共用同一组地址（entry / signature /
  exit / 数据区），board 链接脚本把入口与窗口写成链接期断言；`emit` 的 flat
  payload 字节数 = 字流字节数且不超过 `image_window`；
* **清单复核可失败**：篡改清单里的 `entry`/`result_base`/`exit_block`/窗口
  必须被 `manifest.verify` 判红（不是自比假绿）；
* **板上判据**：`legs.board.verdict` 的正/负分支（签名逐字节、控制台、
  退出码、`EXIT_BLOCK` reason/code、DESYNC、QEMU/IDL 退出码）。

真实上板由运行期证据脚本驱动（缺板时本文件不触碰 ssh/串口）。
"""
from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "infra"))

import layout  # noqa: E402
import legs.board as board_leg  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402


class BoardLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.sim = layout.load(catalog=cls.cat, target=layout.TARGET_SIM)
        cls.board = layout.load(catalog=cls.cat, target=layout.TARGET_BOARD)

    def test_01_same_addresses(self):
        for attr in ("entry", "image_window", "result_base", "exit_block",
                     "data_base", "data_end", "data_size"):
            self.assertEqual(getattr(self.board, attr), getattr(self.sim, attr),
                             attr)
        self.assertEqual(self.board.entry, 0xFFFF_FF00_2000)
        self.assertEqual(self.board.result_base, 0xFFFF_FF00_1000)
        self.assertEqual(self.board.exit_block, 0xFFFF_FF00_0030)
        self.assertEqual(self.board.data_size, 0x4000)
        self.assertEqual(self.board.ram_size, 0x4_0000)

    def test_02_linker_script_asserts(self):
        text = layout.linker_script(self.board)
        self.assertIn("ASSERT(_start == 0xffffff002000", text)
        self.assertIn("ASSERT(SIZEOF(.text) <= 0x32000", text)
        sim_text = layout.linker_script(self.sim)
        self.assertNotIn("ASSERT", sim_text)

    def test_03_board_offset_fails_closed(self):
        import dataclasses
        bad = dataclasses.replace(self.board, entry=self.board.entry + 4)
        with self.assertRaises(layout.LayoutError):
            bad.check()
        # sim 目标不施加板级装载偏移约束（同几何、8 B 对齐仍合法）。
        dataclasses.replace(self.sim, entry=self.sim.entry + 8).check()

    def test_04_board_epilogue_rearms(self):
        sim = layout.make_epilogue(self.cat, self.sim, 17)
        board = layout.make_epilogue(self.cat, self.board, 17)
        self.assertEqual(board[:len(sim)], sim)      # sim epilogue 逐字节不变
        tail = board[len(sim):]
        self.assertTrue(tail)
        self.assertEqual(self.cat.decode(tail[-1]), "jump_rrii_rb")
        self.assertIn(layout.POWER_REARM_MAGIC, self._imm_parts(tail))
        self.assertEqual(self.board.reset_pc, 0xFFFF_FFFF_0000)

    def _imm_parts(self, words):
        """把 rearm 段的 set.zw/or.w 立即数拼回（各 wp 16 位）。"""
        values = {}
        for word in words[:-1]:
            op = self.cat.decode(word)
            if op not in ("set.zw_rwii_rb", "or.w_rwii_rb"):
                continue
            reg = (word >> 18) & 0x3F
            wp = (word >> 16) & 0x3
            values[reg] = values.get(reg, 0) | ((word & 0xFFFF) << (16 * wp))
        return list(values.values())

    def test_05_emit_payload(self):
        toolchain = paths.host_toolchain_bin()
        if not (toolchain / "llvm-mc").is_file():
            self.skipTest("toolchain missing")
        data = manifest.build(self.cat, self.board, 21016, 1)
        words = data["examples"][0]["words"]
        with tempfile.TemporaryDirectory() as tmp:
            out = layout.emit(words, tmp, "ex000.board", toolchain, self.board)
            payload = Path(out["payload"]).read_bytes()
            self.assertEqual(len(payload), 4 * len(words))
            self.assertEqual(out["entry"], self.board.entry)
            self.assertLessEqual(len(payload), self.board.image_window)
            self.assertEqual(payload[0:4],
                             int(words[0]).to_bytes(4, "big"))


class ManifestTargetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.lay = layout.load(catalog=cls.cat, target=layout.TARGET_BOARD)
        cls.data = manifest.build(cls.cat, cls.lay, 21016, 2)

    def test_01_board_manifest_verifies(self):
        self.assertEqual(self.data["target"], "board")
        self.assertEqual(self.data["layout"]["image_window"],
                         self.lay.image_window)
        self.assertEqual(manifest.verify(self.data, self.cat), [])

    def test_02_address_drift_fails(self):
        for key, delta in (("entry", 4), ("result_base", 8),
                           ("exit_block", 8), ("image_window", 4)):
            bad = copy.deepcopy(self.data)
            bad["layout"][key] += delta
            self.assertTrue(manifest.verify(bad, self.cat),
                            f"{key} drift should fail")

    def test_03_unknown_target_fails(self):
        bad = copy.deepcopy(self.data)
        bad["target"] = "fpga"
        self.assertTrue(manifest.verify(bad, self.cat))

    def test_04_sim_manifest_still_verifies(self):
        sim_lay = layout.load(catalog=self.cat, target=layout.TARGET_SIM)
        data = manifest.build(self.cat, sim_lay, 21016, 1)
        self.assertEqual(data["target"], "sim")
        self.assertEqual(manifest.verify(data, self.cat), [])


class VerdictTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lay = layout.load(target=layout.TARGET_BOARD)
        cls.sig_off, cls.eb_off = board_leg._offsets(cls.lay)
        cls.want = bytes(range(24))
        cls.block = (layout.ADP_STOPPED_APP_EXIT.to_bytes(8, "big")
                     + (7).to_bytes(8, "big"))

    def _run(self, status="DONE", sig=None, console=None, exit_=7, reads=None,
             error=""):
        return SimpleNamespace(
            status=status,
            exit=exit_,
            sig=self.want if sig is None else sig,
            console=self.want if console is None else console,
            reads={self.eb_off: self.block} if reads is None else reads,
            error=error)

    def _verdict(self, **overrides):
        kwargs = dict(index=0, exit_code=7, want=self.want, qemu_rc=7, idl_rc=7,
                      idl_halted=True, idl_sig=self.want, run=self._run(),
                      sig_off=self.sig_off, exit_block_off=self.eb_off)
        kwargs.update(overrides)
        return board_leg.verdict(**kwargs)

    def test_01_pass(self):
        reasons, info, diff = self._verdict()
        self.assertEqual(reasons, [])
        self.assertIsNone(diff)
        self.assertEqual(info["exit_reason"], layout.ADP_STOPPED_APP_EXIT)
        self.assertEqual(info["exit_code_word"], 7)

    def test_02_signature_byte_flip(self):
        flipped = bytearray(self.want)
        flipped[5] ^= 0xFF
        reasons, _info, diff = self._verdict(run=self._run(sig=bytes(flipped)))
        self.assertTrue(reasons)
        self.assertEqual(diff["seq"], 6)
        self.assertEqual(diff["field"], "signature")

    def test_03_short_signature(self):
        reasons, _info, _diff = self._verdict(run=self._run(sig=self.want[:8]))
        self.assertTrue(any("签名" in reason for reason in reasons))

    def test_04_console_differs(self):
        reasons, _info, _diff = self._verdict(run=self._run(console=b""))
        self.assertTrue(any("控制台" in reason for reason in reasons))

    def test_05_exit_and_block(self):
        reasons, _info, _diff = self._verdict(run=self._run(exit_=9))
        self.assertTrue(any("退出码" in reason for reason in reasons))
        bad = (layout.ADP_STOPPED_APP_EXIT.to_bytes(8, "big")
               + (8).to_bytes(8, "big"))
        reasons, _info, _diff = self._verdict(run=self._run(reads={self.eb_off: bad}))
        self.assertTrue(any("EXIT_BLOCK code" in reason for reason in reasons))
        wrong_reason = (0x1234).to_bytes(8, "big") + (7).to_bytes(8, "big")
        reasons, _info, _diff = self._verdict(
            run=self._run(reads={self.eb_off: wrong_reason}))
        self.assertTrue(any("EXIT_BLOCK reason" in reason for reason in reasons))

    def test_06_transport_and_oracles(self):
        reasons, _info, _diff = self._verdict(
            run=self._run(status="DESYNC", error="uart timeout"))
        self.assertTrue(any("DESYNC" in reason for reason in reasons))
        reasons, _info, _diff = self._verdict(qemu_rc=8)
        self.assertTrue(any("QEMU" in reason for reason in reasons))
        reasons, _info, _diff = self._verdict(idl_rc=3)
        self.assertTrue(any("IDL 退出码" in reason for reason in reasons))
        reasons, _info, _diff = self._verdict(idl_halted=False)
        self.assertTrue(any("停机" in reason for reason in reasons))
        reasons, _info, _diff = self._verdict(idl_sig=bytes(24))
        self.assertTrue(any("IDL 签名" in reason for reason in reasons))
        reasons, _info, _diff = self._verdict(idl_sig=None)
        self.assertTrue(any("IDL trace" in reason for reason in reasons))

    def test_07_selftest(self):
        self.assertEqual(board_leg.selftest(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
