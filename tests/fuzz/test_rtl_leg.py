#!/usr/bin/env python3
"""`tests/fuzz/legs/rtl.py` 的自检（`m21-testcases-015`）。

运行：``python3 tests/fuzz/test_rtl_leg.py -v``

覆盖三块：
* **known-diff 判据**：RTL 侧 semihosting 调用指令的 `exc`（CFXTRAP 对象）只允许
  精确命中一条窄登记；cause/ip/info/cfx/服务号/字段/序号任一不符都必须**不**命中
  （否则登记会变成静默豁免的垃圾桶）；`rd8` 差异继续复用 QEMU/gem5 登记。
* **025 producer 解释器**：`trace-wr`→`trace-retire` 归属、`exc` 对象、挂起写
  错配硬失败、无 retire 硬失败、`ldm/stm` 故障记录投影。
* **按应用窗口过滤/重编号**：BootROM 与 hmon handler 记录被筛掉、`seq` 连续。
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import os
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import legs.rtl as rtl_leg  # noqa: E402
import layout  # noqa: E402
import rules  # noqa: E402


def _trap_word(service: int, cfxha: int = layout.HMON_CFXHA) -> int:
    cat = rules.load()
    return cat.encode("trap_ciii_cfx",
                      {"cfxha": cfxha,
                       "immu18": layout.SEMIHOST_TAG + service})


def _record(seq=1, service=layout.SYS_WRITE, cfxha=layout.HMON_CFXHA,
            **overrides):
    rec = {
        "seq": seq,
        "pc": "0x0000ffffff002000",
        "insn": "0x%08x" % _trap_word(service, cfxha),
        "id": "trap_ciii_cfx",
        "mn": "trap",
        "dst": [],
        "val": [],
        "exc": None,
    }
    rec.update(overrides)
    return rec


def _exc():
    return {"cfx": layout.HMON_CFXHA,
            "cause": "0x0000000000000001",
            "ip": "0x0000ffffff002000",
            "info": "0x%016x" % _trap_word(layout.SYS_WRITE)}


class SemihostServiceTest(unittest.TestCase):
    def test_01_sys_write(self):
        self.assertEqual(rtl_leg.semihost_service(_record()), layout.SYS_WRITE)

    def test_02_non_trap_is_none(self):
        rec = _record(insn="0x4e400030", id="set.zw_rwii_rd", mn="set.zw")
        self.assertIsNone(rtl_leg.semihost_service(rec))

    def test_03_wrong_cfx_is_none(self):
        self.assertIsNone(rtl_leg.semihost_service(_record(cfxha=63)))


class KnownDiffTest(unittest.TestCase):
    def test_01_exc_diff_matches(self):
        record = _record()
        diff = {"seq": 1, "field": "exc", "left": None, "right": _exc()}
        hit = rtl_leg.classify_known_diff(diff, [record])
        self.assertIsNotNone(hit)
        self.assertEqual(hit["name"], "semihost-syswrite-cfxtrap")
        self.assertEqual(hit["service"], layout.SYS_WRITE)

    def test_02_rd8_diffs_still_match_qemu_entry(self):
        record = _record(dst=["rd8"], val=["0x0000000000000018"])
        for diff in ({"seq": 1, "field": "dst", "left": ["rd8"], "right": []},
                     {"seq": 1, "field": "val",
                      "left": ["0x0000000000000018"], "right": ["0x0"]}):
            hit = rtl_leg.classify_known_diff(diff, [record])
            self.assertIsNotNone(hit)
            self.assertEqual(hit["name"], "semihost-syswrite-rd8")

    def test_03_wrong_cause_does_not_match(self):
        record = _record()
        bad = dict(_exc(), cause="0x0000000000000002")
        self.assertIsNone(rtl_leg.classify_known_diff(
            {"seq": 1, "field": "exc", "left": None, "right": bad}, [record]))

    def test_04_wrong_ip_or_info_does_not_match(self):
        record = _record()
        for key, value in (("ip", "0x0000ffffff002004"),
                           ("info", "0x0000000000000000"),
                           ("cfx", 63)):
            bad = dict(_exc(), **{key: value})
            self.assertIsNone(rtl_leg.classify_known_diff(
                {"seq": 1, "field": "exc", "left": None, "right": bad},
                [record]), key)

    def test_05_other_service_does_not_match(self):
        record = _record(service=layout.SYS_EXIT)
        diff = {"seq": 1, "field": "exc", "left": None, "right": _exc()}
        self.assertIsNone(rtl_leg.classify_known_diff(diff, [record]))

    def test_06_other_field_or_seq_does_not_match(self):
        record = _record()
        self.assertIsNone(rtl_leg.classify_known_diff(
            {"seq": 1, "field": "pc", "left": None, "right": _exc()},
            [record]))
        self.assertIsNone(rtl_leg.classify_known_diff(
            {"seq": 2, "field": "exc", "left": None, "right": _exc()},
            [record]))

    def test_07_idl_side_exc_present_does_not_match(self):
        # 方向反了（RTL 侧应是 null）⇒ 不命中。
        record = _record()
        self.assertIsNone(rtl_leg.classify_known_diff(
            {"seq": 1, "field": "exc", "left": _exc(), "right": None},
            [record]))


_LOG = """\
WumingCore: boot hartid=0 reset_vector=0xffffffff0000 cycle=1
WumingCore: trace-retire pc=0xffffffff0000 insn=0x00000000 exc=0 cycle=9
WumingCore: trace-wr pc=0xffffff002004 insn=0x4e400005 bank=rd idx= 5 old=0x0000000000000000 val=0x0000000000000001 cycle=20
WumingCore: trace-wr pc=0xffffff002004 insn=0x4e400005 bank=ra idx= 3 old=0x0000000000000000 val=0x0000000000000009 cycle=20
WumingCore: trace-retire pc=0xffffff002004 insn=0x4e400005 exc=0 cycle=21
WumingCore: trace-retire pc=0xffffff002008 insn=0x7f0fff18 exc=1 cfx= 3 cause=0x0000000000000001 excip=0xffffff002008 info=0x7f0fff18 cycle=30
WumingCore: trace-retire pc=0x0fff00002000 insn=0x4e400025 exc=0 cycle=40
WumingCore: trace-retire pc=0xffffff00200c insn=0x4e400030 exc=0 cycle=50
"""


class ParseLogTest(unittest.TestCase):
    def _parse(self, text):
        with tempfile.TemporaryDirectory(prefix="fuzz-rtl-parse-") as td:
            path = Path(td) / "run.log"
            path.write_text(text, encoding="utf-8")
            return rtl_leg.parse_log(path)

    def test_01_writes_attach_to_retire(self):
        records = self._parse(_LOG)
        self.assertEqual(len(records), 5)
        rec = records[1]
        self.assertEqual(rec["pc"], "0x0000ffffff002004")
        self.assertEqual(rec["insn"], "0x4e400005")
        self.assertEqual(rec["dst"], ["rd5", "ra3"])
        self.assertEqual(rec["val"], ["0x0000000000000001",
                                      "0x0000000000000009"])
        self.assertIsNone(rec["exc"])
        self.assertEqual([r["seq"] for r in records], [1, 2, 3, 4, 5])

    def test_02_exc_object(self):
        records = self._parse(_LOG)
        exc = records[2]["exc"]
        self.assertEqual(exc, {"cfx": 3, "cause": "0x0000000000000001",
                               "ip": "0x0000ffffff002008",
                               "info": "0x000000007f0fff18"})

    def test_03_stale_write_is_hard_error(self):
        bad = _LOG.replace("pc=0xffffff002004 insn=0x4e400005 bank=rd",
                           "pc=0xffffff002000 insn=0x4e400005 bank=rd")
        with self.assertRaises(rtl_leg.TraceFormatError):
            self._parse(bad)

    def test_04_no_retire_is_hard_error(self):
        with self.assertRaises(rtl_leg.TraceFormatError):
            self._parse("WumingCore: boot hartid=0 cycle=1\n")

    def test_05_ldm_fault_projects_writes(self):
        cat = rules.load()
        ldm = cat.encode("ldm.o_rrri_rd",
                         {"rdha": 5, "rbhb": 2, "rdhc": 3, "immu6": 1})
        log = ("WumingCore: trace-wr pc=0xffffff002000 insn=0x%08x bank=rd "
               "idx= 5 old=0x0 val=0x1 cycle=10\n"
               "WumingCore: trace-retire pc=0xffffff002000 insn=0x%08x exc=1 "
               "cfx= 3 cause=0x0000000000001000 excip=0xffffff002000 "
               "info=0x%08x cycle=11\n" % (ldm, ldm, ldm))
        records = self._parse(log)
        self.assertEqual(records[0]["dst"], [])
        self.assertEqual(records[0]["val"], [])


class WindowTest(unittest.TestCase):
    def test_01_filter_and_renumber(self):
        lay = layout.load()
        lo, hi = lay.entry, lay.entry + lay.image_window
        recs = [
            {"seq": 1, "pc": "0x0000ffffffff0000"},
            {"seq": 2, "pc": "0x%016x" % lay.entry},
            {"seq": 3, "pc": "0x%016x" % (lay.entry + 4)},
            {"seq": 4, "pc": "0x%016x" % lay.data_base},
            {"seq": 5, "pc": "0x00000fff00002000"},
        ]
        kept = rtl_leg.window_records(recs, lo, hi)
        self.assertEqual([r["seq"] for r in kept], [1, 2])
        self.assertEqual([r["pc"] for r in kept],
                         ["0x%016x" % lay.entry, "0x%016x" % (lay.entry + 4)])


@unittest.skipUnless(os.environ.get("DADAO_RTL_SIM"),
                     "DADAO_RTL_SIM 未设置：跳过真实 RTL 两方差分")
class RealRTLTest(unittest.TestCase):
    def test_01_two_way_and_injected_unknown_diff(self):
        import json
        import manifest
        import paths

        cat = rules.load()
        lay = layout.load(catalog=cat)
        data = manifest.build(cat, lay, 21_015, 1)
        ex = data["examples"][0]
        tb = paths.host_toolchain_bin()
        bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
        sim = os.environ["DADAO_RTL_SIM"]
        with tempfile.TemporaryDirectory(prefix="fuzz-rtl-run-") as td:
            rtl_leg.build_entry_state(td, tb, sim)
            result = rtl_leg.run_case(
                index=ex["index"], words=ex["words"], exit_code=ex["exit_code"],
                entry=data["layout"]["entry"], workdir=td, bootrom=bootrom,
                toolchain=tb, repeat=2, rtl_sim=sim,
                entry_state=Path(td) / "entry-rtl.json")
            self.assertTrue(result["ok"], result["detail"])
            self.assertEqual(
                {(hit["name"], hit["field"]) for hit in result["known_diffs"]},
                {("semihost-syswrite-rd8", "dst"),
                 ("semihost-syswrite-rd8", "val"),
                 ("semihost-syswrite-cfxtrap", "exc")})
            self.assertIsNone(result["diff"], "登记条目之外的差异不得出现")
            rtl_records = rtl_leg.read_trace(Path(td) / "ex000" / "trace.r0.jsonl")
            idl_records = rtl_leg.read_trace(Path(td) / "ex000" / "trace.idl.jsonl")
            target = next(i for i, rec in enumerate(rtl_records) if rec["val"])
            tampered = json.loads(json.dumps(rtl_records))
            tampered[target]["val"][0] = "0x%016x" % (
                int(tampered[target]["val"][0], 16) ^ 0x1)
            unknowns = [d for d in rtl_leg.compare_all(idl_records, tampered)
                        if rtl_leg.classify_known_diff(d, idl_records) is None]
            self.assertTrue(unknowns, "注入的差异没有被判为未登记")
            self.assertEqual(unknowns[0]["seq"], tampered[target]["seq"])


if __name__ == "__main__":
    unittest.main()
