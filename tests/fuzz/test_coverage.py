#!/usr/bin/env python3
"""`tests/fuzz/coverage.py` 的自检（`m21-testcases-013`）。

运行：``python3 tests/fuzz/test_coverage.py -v``

期望值**独立派生**：op/规则宇宙现场取 `contracts/*.yaml`（不写死 263/18），
计数期望由本文件自己从合成 trace/清单重算；异常归因的正例直接用契约编码
（`swym` 的 SBZ 非零、`ld.o` 错位、全零保留字、`jump` 到 `pc+2`）。

本文件不跑 IDL/QEMU：只验证**投影与统计口径**，真实 trace 由批跑目录提供
（`--trace-dir`），cli/`run.py --report` 的集成由运行期证据脚本覆盖。
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))

import coverage as cov  # noqa: E402
import rules  # noqa: E402

CAUSE = {"ILLI": 1 << 8, "UNDI": 1 << 9, "RASOF": 1 << 10,
         "RASUF": 1 << 11, "MALIGN": 1 << 12, "IALIGN": 1 << 13}


def _cause(kind: str) -> str:
    return "0x%016x" % CAUSE[kind]


def _record(seq=1, pc="0x0000ffffff002000", id="", insn=None, exc=None):
    return {"seq": seq, "pc": pc, "insn": insn, "id": id, "mn": id or "",
            "dst": [], "val": [], "exc": exc}


def _write_trace(directory, name, records) -> Path:
    path = Path(directory) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n"
                            for r in records), encoding="utf-8")
    return path


class CoverageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = rules.load()
        cls.op_ids = sorted(cls.cat.ops)
        cls.rule_ids = sorted(cls.cat.rules)
        # 两个有规则引用的 op（用于构造/执行计数），以及一个完全不出现的 op。
        cls.op_a = next(op for op in cls.op_ids
                        if "dst_rd0" in cls.cat.ops[op].rule_refs)
        cls.op_b = next(op for op in cls.op_ids if op != cls.op_a)
        cls.op_absent = next(op for op in cls.op_ids
                             if op not in (cls.op_a, cls.op_b))

    def _legal_word(self, op_id) -> int:
        op = self.cat.ops[op_id]
        values = {f.name: self.cat.legal_values(op_id, f.name)[0]
                  for f in op.fields}
        return self.cat.encode(op_id, values)

    def _build(self, **kwargs):
        kwargs.setdefault("trace_paths", [])
        return cov.build(self.cat, **kwargs)

    # -- 宇宙 --------------------------------------------------------------
    def test_01_universe_from_contracts(self):
        report = self._build()
        self.assertEqual(report["schema"], cov.SCHEMA)
        self.assertEqual(report["ops"]["universe"], len(self.cat.ops))
        self.assertEqual(report["rules"]["universe"], len(self.cat.rules))
        self.assertEqual(set(report["ops"]["counts"]), set(self.cat.ops))
        self.assertEqual(set(report["rules"]["counts"]), set(self.cat.rules))
        # 没有 trace 时执行次数全 0、缺口即全宇宙（不静默回退成清单）。
        self.assertEqual(report["ops"]["covered"], 0)
        self.assertEqual(report["rules"]["covered"], 0)
        self.assertEqual(len(report["gaps"]["ops"]), len(self.cat.ops))
        self.assertEqual(len(report["gaps"]["rules"]), len(self.cat.rules))

    # -- 执行计数 ----------------------------------------------------------
    def test_02_op_counts_and_zero_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [
                _record(1, id=self.op_a), _record(2, id=self.op_a),
                _record(3, id=self.op_b)])
            report = self._build(trace_paths=[path])
        self.assertEqual(report["ops"]["counts"][self.op_a], 2)
        self.assertEqual(report["ops"]["counts"][self.op_b], 1)
        self.assertEqual(report["ops"]["counts"][self.op_absent], 0)
        self.assertIn(self.op_absent, report["ops"]["zero"])
        self.assertNotIn(self.op_a, report["ops"]["zero"])
        self.assertEqual(report["ops"]["covered"], 2)
        self.assertEqual(report["ops"]["min"], 0)
        self.assertEqual(report["ops"]["min_covered"], 1)
        self.assertEqual(report["sources"]["records"], 3)

    def test_03_body_split_uses_manifest_layout(self):
        layout = {"body_base": 0x1000, "body_slots": 4}
        manifest = {"schema": "fuzz-manifest/1", "layout": layout,
                    "examples": []}
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [
                _record(1, pc="0x0000000000001000", id=self.op_a),
                _record(2, pc="0x0000000000002000", id=self.op_a)])
            report = self._build(manifest_data=manifest, trace_paths=[path])
        self.assertEqual(report["ops"]["counts"][self.op_a], 2)
        self.assertEqual(report["ops"]["body_counts"][self.op_a], 1)

    # -- 规则构造覆盖 ------------------------------------------------------
    def test_04_rule_constructed_from_rule_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl",
                                [_record(seq=i + 1, id=self.op_a)
                                 for i in range(3)])
            report = self._build(trace_paths=[path])
        # 期望值现场重算：op_a 的 rule_refs 每条规则各 +3。
        for rid in self.cat.ops[self.op_a].rule_refs:
            self.assertEqual(report["rules"]["counts"][rid]["constructed"], 3)
            self.assertEqual(report["rules"]["counts"][rid]["total"], 3)
        # 没被引用的孤儿规则构造计数必为 0（只能靠运行期异常覆盖）。
        for rid in self.rule_ids:
            if not self.cat.ops_for_rule(rid):
                self.assertTrue(report["rules"]["counts"][rid]["orphan"])
                self.assertEqual(report["rules"]["counts"][rid]["constructed"], 0)

    # -- 异常归因：编码违反通道 -------------------------------------------
    def test_05_illi_attributed_to_violated_rule(self):
        # encode_sbz：swym 的 immu18[17:12] 非零（调研 §4.3）。
        word = self.cat.encode("swym_oiii_imm", {"immu18": 1 << 12})
        self.assertTrue(self.cat.check("swym_oiii_imm",
                                       {"immu18": word & 0x3FFFF}))
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [
                _record(1, id="swym_oiii_imm", insn="0x%08x" % word,
                        exc={"cfx": 0, "cause": _cause("ILLI"),
                             "ip": "0x0000000000000000",
                             "info": "0x0000000000000000"})])
            report = self._build(trace_paths=[path])
        row = report["rules"]["counts"]["encode_sbz"]
        self.assertEqual(row["runtime"], 1)
        self.assertEqual(row["total"], row["constructed"] + 1)
        # 其它 ILLI 规则不得被这条异常“蹭”到运行期计数。
        others = [rid for rid in self.rule_ids
                  if self.cat.rules[rid].fault == "ILLI" and rid != "encode_sbz"]
        self.assertTrue(others)
        for rid in others:
            self.assertEqual(report["rules"]["counts"][rid]["runtime"], 0)
        self.assertEqual(report["exceptions"]["by_kind"]["ILLI"], 1)
        self.assertFalse(report["exceptions"]["unattributed"])

    # -- 异常归因：fault 位通道（动态/无法静态判定的规则） -----------------
    def test_06_fault_channel_rules(self):
        ld_word = self._legal_word("ld.o_rrii_rd")
        jump_word = self._legal_word("jump_rrii_rb")
        undi = {"cfx": 0, "cause": _cause("UNDI"),
                "ip": "0x0000000000000000", "info": "0x0000000000000000"}
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [
                _record(1, id="ld.o_rrii_rd", insn="0x%08x" % ld_word,
                        exc={"cfx": 0, "cause": _cause("MALIGN"),
                             "ip": "0x0000000000000000",
                             "info": "0x0000000000000000"}),
                _record(2, id="jump_rrii_rb", insn="0x%08x" % jump_word,
                        exc={"cfx": 0, "cause": _cause("IALIGN"),
                             "ip": "0x0000000000000002",
                             "info": "0x0000000000000000"}),
                _record(3, id=None, insn="0x00000000", exc=undi)])
            report = self._build(trace_paths=[path])
        self.assertEqual(report["rules"]["counts"]["excp_malign"]["runtime"], 1)
        self.assertEqual(report["rules"]["counts"]["excp_ialign"]["runtime"], 1)
        self.assertEqual(report["rules"]["counts"]["excp_undi"]["runtime"], 1)
        self.assertEqual(report["sources"]["undecoded_records"], 1)
        self.assertEqual(report["exceptions"]["by_kind"]["MALIGN"], 1)
        self.assertEqual(report["exceptions"]["by_kind"]["IALIGN"], 1)
        self.assertEqual(report["exceptions"]["by_kind"]["UNDI"], 1)
        self.assertFalse(report["exceptions"]["unattributed"])

    def test_07_unknown_cause_is_not_silent(self):
        word = self._legal_word(self.op_a)
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [
                _record(1, id=self.op_a, insn="0x%08x" % word,
                        exc={"cfx": 0, "cause": "0x0000000000000000",
                             "ip": "0x0000000000000000",
                             "info": "0x0000000000000000"})])
            report = self._build(trace_paths=[path])
        self.assertEqual(report["exceptions"]["by_kind"]["unknown"], 1)
        self.assertEqual(len(report["exceptions"]["unattributed"]), 1)
        self.assertEqual(report["exceptions"]["unattributed"][0]["channel"],
                         "unattributed")

    def test_07b_ambiguous_fault_is_not_guessed(self):
        # 保留字（不可解码）+ ILLI：同一 fault 有 13 条规则 ⇒ 既不归因也不丢。
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [
                _record(1, id=None, insn="0x00000000",
                        exc={"cfx": 0, "cause": _cause("ILLI"),
                             "ip": "0x0000000000000000",
                             "info": "0x0000000000000000"})])
            report = self._build(trace_paths=[path])
        self.assertEqual(report["exceptions"]["by_kind"]["ILLI"], 1)
        self.assertEqual(len(report["exceptions"]["unattributed"]), 1)
        self.assertEqual(report["exceptions"]["unattributed"][0]["channel"],
                         "ambiguous-fault")
        for rid in self.rule_ids:
            if self.cat.rules[rid].fault == "ILLI":
                self.assertEqual(report["rules"]["counts"][rid]["runtime"], 0)

    # -- 生成侧 ------------------------------------------------------------
    def test_08_generated_counts_from_manifest(self):
        manifest = {"schema": "fuzz-manifest/1", "layout": {},
                    "examples": [{"index": 0, "ids": [self.op_a, self.op_a, None]},
                                 {"index": 1, "ids": [self.op_b]}]}
        report = self._build(manifest_data=manifest)
        self.assertTrue(report["ops"]["generated_available"])
        self.assertEqual(report["ops"]["generated"][self.op_a], 2)
        self.assertEqual(report["ops"]["generated"][self.op_b], 1)
        self.assertEqual(report["ops"]["generated_undecoded"], 1)
        self.assertEqual(report["ops"]["generated_but_not_executed"],
                         [op for op in self.op_ids
                          if op in (self.op_a, self.op_b)])
        # 没有 manifest 时不报「生成了没执行」（避免无源数据）。
        self.assertFalse(self._build()["ops"]["generated_available"])

    # -- 直方图 ------------------------------------------------------------
    def test_09_shrink_histogram(self):
        shrink = [{"final": 4}, {"final": 4}, {"final": 2}, None]
        hist = cov.shrink_histogram(shrink)
        self.assertEqual(hist["source"], "shrink")
        self.assertEqual(hist["cases"], 3)
        self.assertEqual(hist["bins"], {"2": 1, "4": 2})
        manifest = {"layout": {}, "examples": [{"body_slots": 7},
                                               {"body_slots": 7}]}
        hist = cov.shrink_histogram([], manifest)
        self.assertEqual(hist["source"], "manifest")
        self.assertEqual(hist["bins"], {"7": 2})
        self.assertEqual(cov.shrink_histogram([])["source"], "none")

    # -- 目录发现 / require / CLI ------------------------------------------
    def test_10_discover_prefers_golden_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_trace(tmp, "ex000/trace.idl.jsonl", [_record(1, id=self.op_a)])
            _write_trace(tmp, "ex000/trace.r0.jsonl", [_record(1, id=self.op_b)])
            _write_trace(tmp, "ex001/trace.r0.jsonl", [_record(1, id=self.op_b)])
            (Path(tmp) / "notes").mkdir()
            found = cov.discover_traces(tmp)
        self.assertEqual([p.name for p in found],
                         ["trace.idl.jsonl", "trace.r0.jsonl"])
        self.assertEqual([p.parent.name for p in found], ["ex000", "ex001"])

    def test_11_requirements(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [_record(1, id=self.op_a)])
            report = self._build(trace_paths=[path])
        problems, unknown = cov.check_requirements(
            report, [self.op_a], self.cat.ops[self.op_a].rule_refs[:1])
        self.assertEqual((problems, unknown), ([], []))
        problems, unknown = cov.check_requirements(
            report, [self.op_absent], ["no_such_rule"])
        self.assertEqual(len(problems), 1)
        self.assertIn(self.op_absent, problems[0])
        self.assertEqual(len(unknown), 1)
        self.assertIn("no_such_rule", unknown[0])

    def test_12_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = _write_trace(tmp, "trace.jsonl", [_record(1, id=self.op_a)])
            out = Path(tmp) / "coverage.json"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cov.main(["--trace", str(path), "--json-out", str(out),
                               "--require-op", self.op_a])
            self.assertEqual(rc, 0)
            self.assertTrue(out.is_file())
            report = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(report["ops"]["counts"][self.op_a], 1)
            # 缺覆盖 ⇒ rc=1；未知 id ⇒ rc=2（拼错不能静默通过）。
            with contextlib.redirect_stdout(io.StringIO()):
                rc_missing = cov.main(["--trace", str(path),
                                       "--require-op", self.op_absent])
                rc_unknown = cov.main(["--trace", str(path),
                                       "--require-op", "no.such_op"])
                rc_no_trace = cov.main([])
            self.assertEqual(rc_missing, 1)
            self.assertEqual(rc_unknown, 2)
            self.assertEqual(rc_no_trace, 2)

    def test_13_text_summary_lists_rules_and_gaps(self):
        report = self._build()
        lines = cov.format_text(report)
        text = "\n".join(lines)
        self.assertIn(f"ops {report['ops']['universe']}", text)
        for rid in self.rule_ids:
            self.assertIn(rid, text)
        self.assertIn("ops缺口", text)
        self.assertIn("shrink 直方图", text)


if __name__ == "__main__":
    unittest.main()
