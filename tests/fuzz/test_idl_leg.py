#!/usr/bin/env python3
"""`tests/fuzz/legs/idl.py` 的自检（`m21-testcases-010`）。

运行：``python3 tests/fuzz/test_idl_leg.py -v``

覆盖三块**不依赖真实执行**的口径：
* trace 形状校验（字段/顺序/`seq` 连续/`rb0`/`rd0`/`dst` 排序/`val` 宽度/`exc`）；
* 按 `seq` 对齐的差分与失败定位（改 `val` / 删记录）；
* 分块 trace 的读入与内容哈希。

真实镜像执行（装配 + IDL 跑 + 两次 trace 逐字节一致）在工具链与 bootrom
存在时运行，否则显式 skip（不静默假绿）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import legs.idl as idl  # noqa: E402
import layout  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402


def _record(seq=1, **overrides):
    rec = {
        "seq": seq,
        "pc": "0x0000ffffff002000",
        "insn": "0x4e086000",
        "id": "set.zw_rwii_rb",
        "mn": "set.zw",
        "dst": ["rb2"],
        "val": ["0x0000000000006000"],
        "exc": None,
    }
    rec.update(overrides)
    return rec


class TraceShapeTest(unittest.TestCase):
    def test_01_valid_record(self):
        self.assertEqual(idl.check_trace([_record()]), [])

    def test_02_seq_must_be_continuous(self):
        problems = idl.check_trace([_record(1), _record(3)])
        self.assertTrue(problems)
        self.assertIn("不连续", problems[-1])

    def test_03_field_set_and_order(self):
        rec = _record()
        rec["extra"] = 1
        self.assertTrue(idl.check_trace([rec]))

    def test_04_zero_registers_forbidden(self):
        rb0 = _record(dst=["rb0"], val=["0x0000000000000001"])
        rd0 = _record(dst=["rd0"], val=["0x0000000000000001"])
        self.assertIn("rb0", " ".join(idl.check_trace([rb0])))
        self.assertIn("rd0", " ".join(idl.check_trace([rd0])))

    def test_05_dst_order(self):
        rec = _record(dst=["rb2", "rd1"],
                      val=["0x0000000000000001", "0x0000000000000002"])
        problems = idl.check_trace([rec])
        self.assertTrue(any("顺序" in p for p in problems), problems)
        dup = _record(dst=["rd1", "rd1"],
                      val=["0x0000000000000001", "0x0000000000000002"])
        self.assertTrue(any("顺序" in p for p in idl.check_trace([dup])))

    def test_06_value_width(self):
        rec = _record(val=["0xdeadbeef"])
        self.assertTrue(any("val" in p for p in idl.check_trace([rec])))

    def test_07_exception_structure(self):
        good = _record(exc={"cfx": 3, "cause": "0x0200000000000002",
                            "ip": "0x0000ffffff002100",
                            "info": "0x0000000000000000"})
        self.assertEqual(idl.check_trace([good]), [])
        bad = _record(exc={"cfx": 3, "cause": "0x1"})
        self.assertTrue(idl.check_trace([bad]))

    def test_08_insn_null_rejected(self):
        self.assertTrue(idl.check_trace([_record(insn=None)]))


class CompareTest(unittest.TestCase):
    def test_01_equal(self):
        left = [_record(1), _record(2, dst=["rd5"], val=["0x0000000000000007"])]
        right = [_record(1), _record(2, dst=["rd5"], val=["0x0000000000000007"])]
        self.assertEqual(idl.compare_traces(left, right), [])

    def test_02_val_change_locates_seq_and_field(self):
        left = [_record(1), _record(2), _record(3)]
        right = [_record(1), _record(2), _record(3)]
        right[1]["val"] = ["0x0000000000006001"]
        diffs = idl.compare_traces(left, right)
        self.assertEqual(len(diffs), 1)
        self.assertEqual(diffs[0]["seq"], 2)
        self.assertEqual(diffs[0]["field"], "val")
        self.assertIn("seq=2", idl.format_diff(diffs[0]))

    def test_03_deleted_record_locates_seq(self):
        left = [_record(1), _record(2), _record(3)]
        # 删中间一条：位置 2 的两侧 seq 不等 ⇒ 定位 seq=2 / field=seq。
        diffs = idl.compare_traces(left, [_record(1), _record(3)])
        self.assertEqual((diffs[0]["seq"], diffs[0]["field"]), (2, "seq"))
        # 删末尾一条：期望侧记录缺失 ⇒ 定位 seq=3 / field=record。
        diffs = idl.compare_traces(left, [_record(1), _record(2)])
        self.assertEqual((diffs[0]["seq"], diffs[0]["field"]), (3, "record"))

    def test_04_pc_change(self):
        left = [_record(1)]
        right = [_record(1, pc="0x0000ffffff002004")]
        diffs = idl.compare_traces(left, right)
        self.assertEqual((diffs[0]["seq"], diffs[0]["field"]), (1, "pc"))


class PartsTest(unittest.TestCase):
    def test_01_rolling_parts_roundtrip(self):
        records = [_record(i) for i in range(1, 8)]
        with tempfile.TemporaryDirectory(prefix="fuzz-idl-parts-") as td:
            path = Path(td) / "trace.jsonl"
            writer = idl.tc.TraceWriter(path, max_bytes=250)
            for rec in records:
                writer.write(rec)
            parts = writer.close()
            self.assertGreater(len(parts), 1, "未触发滚动，测试前提不成立")
            self.assertEqual(idl.read_trace(path), records)
            digest1 = idl.trace_sha256(parts)
            # 同内容写第二份：内容哈希必须相同（确定性口径）。
            path2 = Path(td) / "again.jsonl"
            writer2 = idl.tc.TraceWriter(path2, max_bytes=250)
            for rec in records:
                writer2.write(rec)
            digest2 = idl.trace_sha256(writer2.close())
            self.assertEqual(digest1, digest2)


def _toolchain_ready() -> bool:
    tb = paths.host_toolchain_bin()
    bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
    return all((tb / name).is_file()
               for name in ("llvm-mc", "ld.lld", "llvm-objcopy")) and bootrom.is_file()


@unittest.skipUnless(_toolchain_ready(), "工具链/bootrom 不存在：跳过真实执行用例")
class RealRunTest(unittest.TestCase):
    def test_01_trace_shape_determinism_and_reference(self):
        cat = rules.load()
        lay = layout.load(catalog=cat)
        data = manifest.build(cat, lay, 21_010, 1)
        ex = data["examples"][0]
        tb = paths.host_toolchain_bin()
        bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
        with tempfile.TemporaryDirectory(prefix="fuzz-idl-run-") as td:
            result = idl.run_case(
                index=ex["index"], words=ex["words"], exit_code=ex["exit_code"],
                entry=data["layout"]["entry"], workdir=td, bootrom=bootrom,
                toolchain=tb, repeat=2)
            self.assertTrue(result["ok"], result["detail"])
            self.assertEqual(result["records"], len(idl.read_trace(
                Path(td) / "ex000" / "trace.r0.jsonl")))
            self.assertEqual(result["runs"][0]["sha256"], result["runs"][1]["sha256"])
            # 拿第一份 trace 当基线再跑一次差分：必须逐条全等。
            again = idl.run_case(
                index=ex["index"], words=ex["words"], exit_code=ex["exit_code"],
                entry=data["layout"]["entry"], workdir=td, bootrom=bootrom,
                toolchain=tb, repeat=1,
                reference=Path(td) / "ex000" / "trace.r0.jsonl")
            self.assertTrue(again["ok"], again["detail"])
            self.assertIsNone(again["diff"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
