#!/usr/bin/env python3
"""`tests/fuzz/legs/qemu.py` 的自检（`m21-testcases-011`）。

运行：``python3 tests/fuzz/test_qemu_leg.py -v``

覆盖两块：
* **known-diff 判据**：semihosting 服务号解码、登记条目的正/负分支（其它寄存器、
  其它字段、其它服务、seq 错位、非 trap 指令都必须**不**命中——否则登记会变成
  静默豁免的垃圾桶）；
* **真实两方差分**（工具链/QEMU/BootROM 存在时）：同一随机镜像 QEMU 腿跑两遍，
  与 IDL 参考（种子入口态）逐字段比；改动一条 QEMU 记录的 `val` ⇒ 差分必须
  定位到该 `seq` 且被判为**未登记**差异。

真实执行用例在缺件时显式 skip（不静默假绿）。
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

import legs.idl as idl_leg  # noqa: E402
import legs.qemu as qemu_leg  # noqa: E402
import layout  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402


def _trap_word(service: int, cfxha: int = layout.HMON_CFXHA) -> str:
    cat = rules.load()
    word = cat.encode("trap_ciii_cfx",
                      {"cfxha": cfxha,
                       "immu18": layout.SEMIHOST_TAG + service})
    return "0x%08x" % word


def _record(seq=1, service=layout.SYS_WRITE, cfxha=layout.HMON_CFXHA,
            **overrides):
    rec = {
        "seq": seq,
        "pc": "0x0000ffffff002000",
        "insn": _trap_word(service, cfxha),
        "id": "trap_ciii_cfx",
        "mn": "trap",
        "dst": ["rd8"],
        "val": ["0x0000000000000018"],
        "exc": None,
    }
    rec.update(overrides)
    return rec


class SemihostServiceTest(unittest.TestCase):
    def test_01_sys_write(self):
        self.assertEqual(qemu_leg.semihost_service(_record()), layout.SYS_WRITE)

    def test_02_sys_exit(self):
        self.assertEqual(qemu_leg.semihost_service(_record(service=layout.SYS_EXIT)),
                         layout.SYS_EXIT)

    def test_03_non_trap_is_none(self):
        rec = _record(insn="0x4e400030", id="set.zw_rwii_rd", mn="set.zw")
        self.assertIsNone(qemu_leg.semihost_service(rec))

    def test_04_wrong_cfx_is_none(self):
        # 非 hmon 的 trap 是一般异常，不是 semihosting 调用。
        self.assertIsNone(qemu_leg.semihost_service(_record(cfxha=63)))


class KnownDiffTest(unittest.TestCase):
    def test_01_val_diff_matches(self):
        record = _record()
        diff = {"seq": 1, "field": "val",
                "left": ["0x0000000000000018"], "right": ["0x0000000000000000"]}
        hit = qemu_leg.classify_known_diff(diff, [record])
        self.assertIsNotNone(hit)
        self.assertEqual(hit["name"], "semihost-syswrite-rd8")
        self.assertEqual(hit["service"], layout.SYS_WRITE)

    def test_02_dst_diff_matches(self):
        record = _record()
        diff = {"seq": 1, "field": "dst", "left": ["rd8"], "right": []}
        self.assertIsNotNone(qemu_leg.classify_known_diff(diff, [record]))

    def test_03_other_register_does_not_match(self):
        # 只有 `rd8` 是 semihosting 返回值；其它寄存器差异必须判未登记。
        record = _record()
        diff = {"seq": 1, "field": "dst", "left": ["rd9"], "right": []}
        self.assertIsNone(qemu_leg.classify_known_diff(diff, [record]))

    def test_04_other_field_does_not_match(self):
        record = _record()
        diff = {"seq": 1, "field": "pc",
                "left": "0x0000ffffff002000", "right": "0x0000ffffff002004"}
        self.assertIsNone(qemu_leg.classify_known_diff(diff, [record]))

    def test_05_other_service_does_not_match(self):
        # SYS_EXIT 的返回值不是「未写字节数」语义 ⇒ 不允许被同一条登记豁免。
        record = _record(service=layout.SYS_EXIT)
        diff = {"seq": 1, "field": "val",
                "left": ["0x0000000000000000"], "right": ["0x0000000000000001"]}
        self.assertIsNone(qemu_leg.classify_known_diff(diff, [record]))

    def test_06_seq_mismatch_does_not_match(self):
        record = _record(seq=1)
        diff = {"seq": 2, "field": "val", "left": [], "right": []}
        self.assertIsNone(qemu_leg.classify_known_diff(diff, [record]))

    def test_07_empty_dst_does_not_match(self):
        record = _record(dst=[], val=[])
        diff = {"seq": 1, "field": "val", "left": [], "right": ["0x0"]}
        self.assertIsNone(qemu_leg.classify_known_diff(diff, [record]))


class ShrinkWiringTest(unittest.TestCase):
    """`_shrink` 接点：两方判据 + `swym 0` 槽替换（不跑真 QEMU，判据注入）。"""

    CULPRIT = 37

    @staticmethod
    def _rec(seq, marker):
        return {"seq": seq, "pc": "0x0000000000000000",
                "insn": "0x00000000", "id": marker, "mn": marker,
                "dst": [], "val": [], "exc": None}

    def test_01_shrink_to_culprit_slot(self):
        from unittest import mock

        cat = rules.load()
        lay = layout.load(catalog=cat)
        data = manifest.build(cat, lay, 21_011, 1)
        words = data["examples"][0]["words"]
        nop = layout.nop_word(cat)
        pro, body_slots = lay.prologue_slots, lay.body_slots
        culprit = self.CULPRIT
        assert culprit < body_slots

        seen = {"body": None}

        def fake_qemu(cand, outdir, stem, bootrom, toolchain,
                      expected_entry=None, max_records=None, init_state=None,
                      qemu=None, timeout=0):
            body = cand[pro:pro + body_slots]
            seen["body"] = body          # 同一候选喂给「参考」执行器
            return {"records": [self._rec(i + 1,
                                          "qemu" if i == culprit else "same")
                                for i, w in enumerate(body) if w != nop],
                    "entry": {}, "elf": "unused", "exit_code": 0,
                    "guest_out": b"", "duplicates": 0, "unresolved": 0,
                    "rd8_skips": 0}

        def fake_idl(elf, bootrom, init_state=None, max_records=None):
            body = seen["body"]
            assert elf == "unused" and body is not None
            return {"records": [self._rec(i + 1,
                                          "diverge" if i == culprit else "same")
                                for i, w in enumerate(body) if w != nop]}

        with tempfile.TemporaryDirectory(prefix="fuzz-qemu-shrink-") as td:
            with mock.patch.object(qemu_leg, "run_words", fake_qemu), \
                    mock.patch.object(qemu_leg.idl_exec_trace, "build_trace", fake_idl):
                result = qemu_leg._shrink(words, td, "bootrom", "tb",
                                          data["layout"]["entry"], "qemu", 1)
        self.assertEqual(result["final"], 1)
        self.assertEqual(tuple(result["kept"]), (culprit,))
        self.assertTrue(result["one_minimal"])
        self.assertEqual(result["original"], body_slots)


def _toolchain_ready() -> bool:
    tb = paths.host_toolchain_bin()
    bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
    return (all((tb / name).is_file() for name in
                ("llvm-mc", "ld.lld", "llvm-objcopy", "qemu-system-dadao"))
            and bootrom.is_file()
            and (bootrom.parent / (bootrom.stem + ".layout.json")).is_file())


@unittest.skipUnless(_toolchain_ready(), "工具链/QEMU/bootrom 不存在：跳过真实两方差分")
class RealTwoWayTest(unittest.TestCase):
    def test_01_two_way_and_injected_unknown_diff(self):
        cat = rules.load()
        lay = layout.load(catalog=cat)
        data = manifest.build(cat, lay, 21_011, 1)
        ex = data["examples"][0]
        tb = paths.host_toolchain_bin()
        bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
        with tempfile.TemporaryDirectory(prefix="fuzz-qemu-run-") as td:
            result = qemu_leg.run_case(
                index=ex["index"], words=ex["words"], exit_code=ex["exit_code"],
                entry=data["layout"]["entry"], workdir=td, bootrom=bootrom,
                toolchain=tb, repeat=2)
            self.assertTrue(result["ok"], result["detail"])
            self.assertEqual(len(result["runs"]), 2)
            self.assertEqual(result["runs"][0]["sha256"], result["runs"][1]["sha256"])
            self.assertEqual(result["records"], result["idl"]["records"])
            self.assertEqual(result["exit_code"], ex["exit_code"])
            self.assertEqual(result["idl"]["exit_code"], ex["exit_code"])
            self.assertEqual(len(result["known_diffs"]), 1)
            self.assertIsNone(result["diff"], "登记条目之外的差异不得出现")
            known_seq = result["known_diffs"][0]["seq"]

            qemu_records = idl_leg.read_trace(Path(td) / "ex000" / "trace.r0.jsonl")
            idl_records = idl_leg.read_trace(Path(td) / "ex000" / "trace.idl.jsonl")
            # 改一条**非** known-diff 记录的 val：必须定位到该 seq 且判未登记。
            target = next(i for i, rec in enumerate(qemu_records)
                          if rec["seq"] != known_seq and rec["val"])
            tampered = json.loads(json.dumps(qemu_records))
            tampered[target]["val"][0] = "0x%016x" % (
                int(tampered[target]["val"][0], 16) ^ 0x1)
            diffs = qemu_leg.compare_traces(idl_records, tampered)
            unknowns = [d for d in diffs
                        if qemu_leg.classify_known_diff(d, idl_records) is None]
            self.assertTrue(unknowns, "注入的差异没有被判为未登记")
            self.assertEqual(unknowns[0]["seq"], tampered[target]["seq"])
            self.assertEqual(unknowns[0]["field"], "val")
            self.assertEqual(qemu_leg.format_diff(unknowns[0]).count(
                "seq=%d" % tampered[target]["seq"]), 1)

    def test_02_wrong_exit_code_fails(self):
        cat = rules.load()
        lay = layout.load(catalog=cat)
        data = manifest.build(cat, lay, 21_011, 1)
        ex = data["examples"][0]
        tb = paths.host_toolchain_bin()
        bootrom = paths.test_artifacts_dir() / "bootrom" / "tiny" / "bootrom_tiny.bin"
        with tempfile.TemporaryDirectory(prefix="fuzz-qemu-rc-") as td:
            wrong = 1 + (ex["exit_code"] % 255)
            result = qemu_leg.run_case(
                index=ex["index"], words=ex["words"], exit_code=wrong,
                entry=data["layout"]["entry"], workdir=td, bootrom=bootrom,
                toolchain=tb, repeat=1)
            self.assertFalse(result["ok"])
            self.assertIn("退出码", result["detail"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
