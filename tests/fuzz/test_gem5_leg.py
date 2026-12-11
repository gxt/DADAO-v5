#!/usr/bin/env python3
"""`tests/fuzz/legs/gem5.py` 的自检（`m21-testcases-014`）。

运行：``python3 tests/fuzz/test_gem5_leg.py -v``

覆盖三块：
* **探针构造**（不跑 gem5）：转储槽覆盖 `rd1–63`/`rb1–63`/`rf0–63`/`ra0–63`、
  排除作基址的寄存器、偏移不越出 dump 区、SYS_WRITE/SYS_EXIT 两个 trap 在位；
* **入口态观测**（gem5 存在时）：两次扫描合并 254 槽、公共槽逐槽一致、
  只有 SP/MRPTR/FCSR 三槽非零（SE 入口的 ABI 口径）；
* **真实两方差分**（gem5/toolchain/bootrom 存在时）：同一随机镜像跑两遍，
  IDL 参考（gem5 观测的入口态）与 gem5 trace 逐字段一致，唯一登记差异是
  semihosting `SYS_WRITE` 的 `rd8`；改一条 gem5 记录的 `val` ⇒ 被判未登记并
  定位到该 `seq`+字段；错的期望退出码 ⇒ FAIL。

缺件时显式 skip（不静默假绿）。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import legs.gem5 as gem5_leg  # noqa: E402
import legs.idl as idl_leg  # noqa: E402
import layout  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402


class ProbeShapeTest(unittest.TestCase):
    def test_01_slots_cover_all_but_one_base(self):
        cat = rules.load()
        lay = layout.load(catalog=cat)
        words, slots = gem5_leg._probe_words(cat, 63, lay.dump_base,
                                             lay.result_base)
        self.assertTrue(words)
        # 254 = rd1–63 + rb1–63 + rf0–63 + ra0–63，再少一个作基址的 rb63。
        self.assertEqual(len(slots), 253)
        banks = {bank: sorted(reg for b, reg in slots if b == bank)
                 for bank in ("rd", "rb", "rf", "ra")}
        self.assertEqual(banks["rd"], list(range(1, 64)))
        self.assertEqual(banks["rb"], list(range(1, 63)))
        self.assertEqual(banks["rf"], list(range(0, 64)))
        self.assertEqual(banks["ra"], list(range(0, 64)))
        self.assertNotIn(("rb", 63), slots)
        self.assertIn(("rf", 0), slots, "FCSR 必须被转储")
        self.assertIn(("ra", 0), slots, "RACNT/MRPTR 必须被转储")
        self.assertLess(8 * (len(slots) - 1) + 8, lay.dump_size,
                        "转储槽越出 dump 区")

    def test_02_probe_has_write_and_exit(self):
        cat = rules.load()
        lay = layout.load(catalog=cat)
        words, _slots = gem5_leg._probe_words(cat, 62, lay.dump_base,
                                              lay.result_base)
        traps = [w for w in words if cat.decode(w) == "trap_ciii_cfx"]
        self.assertEqual(len(traps), 2)
        services = sorted(gem5_leg.qemu_leg.semihost_service(
            {"insn": "0x%08x" % w}) for w in traps)
        self.assertEqual(services, sorted([layout.SYS_WRITE, layout.SYS_EXIT]))


class EntryStateShapeTest(unittest.TestCase):
    """不跑 gem5 的状态形状：构造与校验路径的错误必须显式抛出。"""

    def test_01_load_state_requires_entry_file(self):
        with tempfile.TemporaryDirectory(prefix="fuzz-gem5-entry-") as td:
            with self.assertRaises(FileNotFoundError):
                gem5_leg.load_entry_state(Path(td) / "missing.json")

    def test_02_cfx_register_ops_fail_closed(self):
        cat = rules.load()
        lay = layout.load(catalog=cat)
        data = manifest.build(cat, lay, 21_014, 1)
        ex = data["examples"][0]
        ids = list(ex["ids"])
        ids[5] = "cfx2rd_crrr_cfx"
        result = gem5_leg.run_case(
            index=ex["index"], words=ex["words"], exit_code=ex["exit_code"],
            entry=data["layout"]["entry"], workdir="/unused",
            bootrom="/unused", toolchain="/unused", ids=ids,
            entry_state="/unused/entry.json")
        self.assertFalse(result["ok"])
        self.assertIn("cfx", result["detail"])


def _gem5_ready() -> bool:
    tb = paths.host_toolchain_bin()
    bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
    root = HERE.parents[1]
    return (all((tb / name).is_file() for name in
                ("llvm-mc", "ld.lld", "llvm-objcopy"))
            and bootrom.is_file()
            and (root / gem5_leg.DEFAULT_GEM5).is_file()
            and (root / gem5_leg.DEFAULT_CONFIG).is_file()
            and gem5_leg.DEFAULT_CYCLE_TABLE.is_file())


@unittest.skipUnless(_gem5_ready(), "gem5/工具链/bootrom 不存在：跳过真实两方差分")
class RealTwoWayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.lay = layout.load(catalog=cls.cat)
        cls.data = manifest.build(cls.cat, cls.lay, 21_014, 1)
        cls.tb = paths.host_toolchain_bin()
        cls.bootrom = (paths.test_artifacts_dir() / "bootrom" / "tiny"
                       / "bootrom_tiny.bin")
        cls.tmp = tempfile.TemporaryDirectory(prefix="fuzz-gem5-run-")
        cls.workdir = Path(cls.tmp.name)
        cls.state = gem5_leg.build_entry_state(
            cls.workdir, cls.bootrom, cls.tb,
            HERE.parents[1] / gem5_leg.DEFAULT_GEM5,
            HERE.parents[1] / gem5_leg.DEFAULT_CONFIG,
            gem5_leg.DEFAULT_CYCLE_TABLE, timeout=300)
        cls.entry_file = cls.workdir / "entry.json"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_01_entry_state_only_sp_mrptr_fcsr(self):
        self.assertEqual(self.state["slots"], 254)
        nonzero = [(b, i) for b in ("rd", "rb", "rf", "ra")
                   for i, v in enumerate(self.state[b]) if v]
        self.assertEqual(sorted(nonzero), [("ra", 0), ("rb", 1), ("rf", 0)])
        self.assertEqual(self.state["ip"], self.lay.entry)
        self.assertEqual(self.state["ra"][0] >> 48, 0, "RACNT 入口为 0")
        self.assertEqual(self.state["ra"][0] % 8, 0, "MRPTR 8 B 对齐")
        self.assertGreater(self.state["ra"][0], 0)

    def test_02_two_way_and_injected_unknown_diff(self):
        ex = self.data["examples"][0]
        result = gem5_leg.run_case(
            index=ex["index"], words=ex["words"], exit_code=ex["exit_code"],
            entry=self.data["layout"]["entry"], workdir=self.workdir,
            bootrom=self.bootrom, toolchain=self.tb, repeat=2,
            ids=list(ex["ids"]), entry_state=self.entry_file,
            timeout=300)
        self.assertTrue(result["ok"], result["detail"])
        self.assertEqual(len(result["runs"]), 2)
        self.assertEqual(result["runs"][0]["sha256"], result["runs"][1]["sha256"])
        self.assertEqual(result["records"], result["idl"]["records"])
        self.assertEqual(result["exit_code"], ex["exit_code"])
        self.assertEqual(result["idl"]["exit_code"], ex["exit_code"])
        self.assertEqual([h["name"] for h in result["known_diffs"]],
                         ["semihost-syswrite-rd8"])
        self.assertIsNone(result["diff"], "登记条目之外的差异不得出现")

        gem5_records = idl_leg.read_trace(
            self.workdir / "ex000" / "trace.gem5.r0.jsonl")
        idl_records = idl_leg.read_trace(
            self.workdir / "ex000" / "trace.idl.jsonl")
        known_seq = result["known_diffs"][0]["seq"]
        target = next(i for i, rec in enumerate(gem5_records)
                      if rec["seq"] != known_seq and rec["val"])
        tampered = json.loads(json.dumps(gem5_records))
        seq = tampered[target]["seq"]
        tampered[target]["val"][0] = "0x%016x" % (
            int(tampered[target]["val"][0], 16) ^ 0x1)
        diffs = gem5_leg.compare_traces(gem5_records, tampered)
        self.assertEqual(len(diffs), 1)
        self.assertEqual((diffs[0]["seq"], diffs[0]["field"]), (seq, "val"))

        unknown = gem5_leg.compare_traces(idl_records, tampered)
        hits = [d for d in unknown
                if gem5_leg.classify_known_diff(d, idl_records) is None]
        self.assertTrue(hits, "注入的差异没有被判为未登记")
        self.assertEqual((hits[0]["seq"], hits[0]["field"]), (seq, "val"))

    def test_03_wrong_exit_code_fails(self):
        ex = self.data["examples"][0]
        wrong = 1 + (ex["exit_code"] % 255)
        result = gem5_leg.run_case(
            index=ex["index"], words=ex["words"], exit_code=wrong,
            entry=self.data["layout"]["entry"], workdir=self.workdir,
            bootrom=self.bootrom, toolchain=self.tb, repeat=1,
            ids=list(ex["ids"]), entry_state=self.entry_file,
            timeout=300)
        self.assertFalse(result["ok"])
        self.assertIn("退出码", result["detail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
