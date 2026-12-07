#!/usr/bin/env python3
"""check_longrace_report.py -- 回归运行报告**存在性 + 结构**门控（TESTCASES-076t，P6）。

判据（`docs/Process-09 ` 的回归运行观测口径：只消费报告，**不内联跑长套件**；按需诊断，不阻断收口）
-------------------------------------------------------------------------------
报告根：``<test-artifacts>/longrace/<YYYY-MM-DD>/``

1. **存在性**：``longrace/`` 下至少一个本地日期 ``YYYY-MM-DD-HH`` 目录；``--date`` 指定时该目录
   必须存在。否则 ⇒ FAIL（提示「先跑 ``make longrace``」，**不是** SKIP）。
2. **三件套**：``manifest.tsv`` / ``meta.json`` / ``run.log`` 均存在且非空；
   ``meta.json`` 的 ``command`` / ``started_utc`` / ``finished_utc`` 非空。
3. **结构**：``manifest.tsv`` 表头 = ``scope\tsuite\trc\tlog\tcatalog\titems``
   （后两列 = 该成员 case catalog 大小与逐 case item 数，m20-infra-049），
   数据行 ≥1、六列、
   ``rc`` 为整数（计数现场统计）。
4. **覆盖**：必须含 :data:`REQUIRED_MEMBERS` 全集（与 ``longrace_matrix.DEFAULT_MEMBERS``
   对应；**成员条数与 scope 数一律现场统计、本文不写死**）——缺任一 ``scope:suite``
   ⇒ FAIL（防"只跑了半个回归运行"也绿）。``--members`` 仅供**单成员接入验证**显式
   收窄（默认全集）；历史报告不含新成员时默认口径会 FAIL，直到按当前成员集跑过一轮。
5. **结果**：任一 ``rc != 0`` 且非 124 ⇒ FAIL；``rc == 124``（超时）单列
   "TIMEOUT"，**不并 FAIL**（报告信息行，退出码仍 0）。回归运行红仅作观测
   记录，不阻断里程碑收口。

退出码：0 PASS / 1 FAIL / 2 用法错误。``--self-test`` 用临时树逐条注入。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-\d{2}$")
HEADER = ["scope", "suite", "rc", "log", "catalog", "items"]
CASES_HEADER = ["env", "engine", "suite", "case", "wall_s", "verdict"]
CASES_REQUIRED = ("env", "engine", "suite", "case")
QEMU_ENGINES = frozenset({"qemu-system", "qemu-user"})
#: A canonical embedded-benchmark case id (m20-infra-060): the drivers,
#: --list-cases, --only/--filter and cases.tsv all spell it this way.
EMBENCH_ID_RE = re.compile(r"^embench/.+-[A-Za-z0-9_.]+$")

# 成员全集真源 = tools/testcases/longrace_matrix.py（m20-infra-042 覆盖矩阵）。
# 从矩阵现场派生，不在此写死；PENDING_DEP 成员不要求出现在longrace 报告
# （依赖未完成时报告单列、不计失败）。长跑集合中的成员同样不要求。
sys.path.insert(0, str(Path(__file__).resolve().parent))
import longrace_matrix  # noqa: E402

REQUIRED_MEMBERS = [(m.scope, m.suite) for m in longrace_matrix.DEFAULT_MEMBERS
                    if not m.pending_dep]
TIMEOUT_RC = 124


class Report:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []
        self.errors: list[str] = []
        self.info: list[str] = []

    def fail(self, msg: str) -> None:
        self.errors.append(msg)

    def ok(self, msg: str) -> None:
        self.info.append(msg)


def latest_date_dir(longrace_root: Path) -> Path | None:
    if not longrace_root.is_dir():
        return None
    dirs = sorted(p for p in longrace_root.iterdir() if p.is_dir() and DATE_RE.match(p.name))
    return dirs[-1] if dirs else None


def engine_family(engine: str) -> str | None:
    """qemu / gem5 for the engines this assertion compares; None otherwise."""
    if engine in QEMU_ENGINES:
        return "qemu"
    if engine.startswith("gem5"):
        return "gem5"
    return None


def load_cases(path: Path, rep: "Report") -> list[dict[str, str]]:
    """Read cases.tsv and validate its shape; [] on a structural failure."""
    lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
    if not lines:
        rep.fail("cases.tsv 为空（vacuous）")
        return []
    header = lines[0].split("\t")
    missing = [c for c in CASES_REQUIRED if c not in header]
    if missing:
        rep.fail(f"cases.tsv 表头缺列 {missing}，实际 {header}")
        return []
    rows: list[dict[str, str]] = []
    for n, ln in enumerate(lines[1:], start=2):
        cols = ln.split("\t")
        if len(cols) != len(header):
            rep.fail(f"cases.tsv:{n} 列数 {len(cols)} != {len(header)}")
            continue
        rows.append(dict(zip(header, cols)))
    if not rows:
        rep.fail("cases.tsv 只有表头、没有数据行（vacuous）")
    return rows


def check_case_ids(rows: list[dict[str, str]], rep: "Report") -> None:
    """Case-id consistency assertions (m20-infra-060).

    * every embedded-benchmark row uses the canonical ``embench/<bench>-<opt>``
      spelling (the same id --list-cases prints and --only/--filter accept);
    * for a suite that ran on both a QEMU and a gem5 engine, the per-engine
      case-id sets are identical — a renamed/absent/extra id is a FAIL.
    """
    bad = sorted({r["case"] for r in rows
                  if r["suite"] == "embench"
                  and not EMBENCH_ID_RE.match(r["case"])})
    if bad:
        rep.fail("cases.tsv 有非规范 embench case id（应为 "
                 "embench/<bench>-<opt>）：" + ", ".join(bad[:8]))
    else:
        emb = {r["case"] for r in rows if r["suite"] == "embench"}
        if emb:
            rep.ok(f"embench case ids canonical (N={len(emb)})")

    by_suite: dict[tuple[str, str], dict[str, dict[str, set[str]]]] = {}
    for row in rows:
        fam = engine_family(row["engine"])
        if fam is None:
            continue
        key = (row["env"], row["suite"])
        by_suite.setdefault(key, {}).setdefault(fam, {}).setdefault(
            row["engine"], set()).add(row["case"])
    for (env, suite), fams in sorted(by_suite.items()):
        if "qemu" not in fams or "gem5" not in fams:
            continue
        qemu_ids = set().union(*fams["qemu"].values())
        for engine, ids in sorted(fams["gem5"].items()):
            if ids == qemu_ids:
                rep.ok(f"{env}:{suite} qemu/gem5 case ids identical "
                       f"(N={len(qemu_ids)})")
                continue
            missing = sorted(qemu_ids - ids)[:5]
            extra = sorted(ids - qemu_ids)[:5]
            rep.fail(f"{env}:{suite} qemu/gem5 case id 集合不一致："
                     f"{engine} 缺 {missing or '-'}，多 {extra or '-'} "
                     f"(qemu N={len(qemu_ids)}, {engine} N={len(ids)})")


def check(root: Path, date: str | None,
          required: list[tuple[str, str]] | None = None) -> Report:
    rep = Report()
    required = list(required or REQUIRED_MEMBERS)
    longrace_root = root / "longrace"
    if not longrace_root.is_dir():
        rep.fail(f"回归运行报告目录不存在：{longrace_root}（先跑 `make longrace`；"
                 "它由主会话 setsid nohup 启动）")
        return rep

    if date:
        target = longrace_root / date
        if not target.is_dir():
            rep.fail(f"指定日期的回归运行报告不存在：{target}")
            return rep
    else:
        target = latest_date_dir(longrace_root)
        if target is None:
            rep.fail(f"{longrace_root} 下没有 <YYYY-MM-DD> 报告目录（先跑 `make longrace`）")
            return rep
    rep.ok(f"report dir = {target}")
    # marathon 集合不进longrace 报告：这些成员不再要求出现。
    marathon_path = target / "marathon.tsv"
    if marathon_path.is_file():
        for ln in marathon_path.read_text().splitlines()[1:]:
            cols = ln.split("\t")
            if len(cols) >= 3:
                key = (f"{cols[0]}-{cols[1]}", cols[2])
                if key in required:
                    required.remove(key)

    # 2. 三件套
    for name in ("manifest.tsv", "meta.json", "run.log"):
        p = target / name
        if not p.is_file() or p.stat().st_size == 0:
            rep.fail(f"缺少/空的报告文件：{p}")

    meta_p = target / "meta.json"
    meta: dict = {}
    if meta_p.is_file() and meta_p.stat().st_size:
        try:
            meta = json.loads(meta_p.read_text())
        except json.JSONDecodeError as exc:
            rep.fail(f"meta.json 不是合法 JSON：{exc}")
            meta = {}
        if not isinstance(meta, dict):
            rep.fail("meta.json 顶层必须是对象")
            meta = {}
        for key in ("command", "started_utc", "finished_utc"):
            if not str(meta.get(key) or "").strip():
                rep.fail(f"meta.json 缺非空字段 {key!r}")

    # 3. 结构
    man_p = target / "manifest.tsv"
    if man_p.is_file() and man_p.stat().st_size:
        lines = [ln for ln in man_p.read_text().splitlines() if ln.strip()]
        if not lines:
            rep.fail("manifest.tsv 为空（vacuous）")
        else:
            header = lines[0].split("\t")
            if header != HEADER:
                rep.fail(f"manifest.tsv 表头应为 {HEADER}，实际 {header}")
            body = lines[1:]
            if not body:
                rep.fail("manifest.tsv 只有表头、没有数据行（vacuous）")
            for n, ln in enumerate(body, start=2):
                cols = ln.split("\t")
                if len(cols) != len(HEADER):
                    rep.fail(f"manifest.tsv:{n} 列数 {len(cols)} != {len(HEADER)}")
                    continue
                row = dict(zip(HEADER, cols))
                try:
                    int(row["rc"])
                except ValueError:
                    rep.fail(f"manifest.tsv:{n} rc 不是整数：{row['rc']!r}")
                    continue
                if not row["log"].strip():
                    rep.fail(f"manifest.tsv:{n} log 为空")
                else:
                    lp = Path(row["log"])
                    if not lp.is_absolute():
                        lp = REPO_ROOT / lp
                    if not lp.is_file() or lp.stat().st_size == 0:
                        rep.fail(f"manifest.tsv:{n} log 不存在/为空：{lp}")
                rep.rows.append(row)
            rep.ok(f"manifest rows = {len(rep.rows)}")

    # 3b. per-case id consistency (m20-infra-060): canonical embench ids and
    #     identical qemu/gem5 case-id sets for the same suite.
    cases_p = target / "cases.tsv"
    if not cases_p.is_file() or cases_p.stat().st_size == 0:
        rep.fail(f"缺少/空的报告文件：{cases_p}")
    else:
        case_rows = load_cases(cases_p, rep)
        if case_rows:
            check_case_ids(case_rows, rep)

    # 4. 覆盖（按 scope:suite 逐成员判，缺任一即 FAIL）
    if rep.rows:
        present = {(r["scope"], r["suite"]) for r in rep.rows}
        missing = [f"{s}:{u}" for s, u in required if (s, u) not in present]
        if missing:
            rep.fail("manifest 缺成员行：" + ", ".join(missing) +
                     "（回归运行成员全集 = REQUIRED_MEMBERS，见 longrace_matrix.DEFAULT_MEMBERS）")

    # 5. 结果（超时单列，不并成普通失败）
    timeouts = [(r["scope"], r["suite"]) for r in rep.rows
                if int(r["rc"]) == TIMEOUT_RC]
    red = [(r["scope"], r["suite"], r["rc"]) for r in rep.rows
           if int(r["rc"]) != 0 and int(r["rc"]) != TIMEOUT_RC]
    if timeouts:
        rep.ok("manifest TIMEOUT（rc=124，不并 FAIL）：" +
               ", ".join(f"{s}/{u}" for s, u in timeouts))
    if red:
        rep.fail("manifest 有非零 rc 行：" + ", ".join(f"{s}/{u} rc={rc}" for s, u, rc in red))
    elif rep.rows and not timeouts:
        rep.ok("all manifest rows rc == 0")
    return rep


# ---------------------------------------------------------------------------
# self-test
# ---------------------------------------------------------------------------

def _default_cases(rows: list[tuple[str, str, int]]) -> list[tuple[str, str, str, str]]:
    """One synthetic canonical case set per member, identical across engines."""
    out = []
    for scope, suite, _rc in rows:
        env, _, engine = scope.partition("-")
        ids = (["embench/selftest-a-O2", "embench/selftest-b-O2"]
               if suite == "embench" else ["selftest-1", "selftest-2"])
        for cid in ids:
            out.append((env, engine or "engine", suite, cid))
    return out


def _write_report(dirp: Path, rows: list[tuple[str, str, int]], *, meta: bool = True,
                  empty_log_for: str | None = None,
                  cases: list[tuple[str, str, str, str]] | None = None) -> None:
    dirp.mkdir(parents=True, exist_ok=True)
    logs = dirp / "logs"
    logs.mkdir(exist_ok=True)
    lines = ["\t".join(HEADER)]
    for scope, suite, rc in rows:
        log = logs / f"check-longrace-{suite}.log"
        log.write_text("" if suite == empty_log_for else f"{suite} rc={rc}\n")
        lines.append(f"{scope}\t{suite}\t{rc}\t{log}\t1\t1")
    (dirp / "manifest.tsv").write_text("\n".join(lines) + "\n")
    case_lines = ["\t".join(CASES_HEADER)]
    for env, engine, suite, cid in (cases if cases is not None
                                    else _default_cases(rows)):
        case_lines.append("\t".join([env, engine, suite, cid, "0.1", "PASS"]))
    (dirp / "cases.tsv").write_text("\n".join(case_lines) + "\n")
    (dirp / "run.log").write_text("longrace summary\n")
    if meta:
        (dirp / "meta.json").write_text(json.dumps({
            "command": "make longrace",
            "started_utc": "2026-10-27-00T00:00:00Z",
            "finished_utc": "2026-10-27-00T02:00:00Z",
            "members": [{"scope": s, "suite": u} for s, u, _ in rows],
        }) + "\n")


GREEN_ROWS = [(scope, suite, 0) for scope, suite in REQUIRED_MEMBERS]


def cmd_selftest(args: argparse.Namespace) -> int:
    base = Path(tempfile.mkdtemp(prefix="longrace-report-selftest-",
                                 dir=args.tmp_root or "/tmp/opencode"))
    checks: list[tuple[str, bool, str]] = []

    def expect(name: str, root: Path, want_ok: bool, date: str | None = None,
               required: list[tuple[str, str]] | None = None) -> None:
        rep = check(root, date, required)
        ok = (not rep.errors) == want_ok
        detail = "errors=" + ("; ".join(rep.errors)[:120] if rep.errors else "-")
        checks.append((name, ok, detail))

    r1 = base / "a"                                  # 无 longrace 目录
    r1.mkdir()
    expect("missing longrace/ => FAIL", r1, False)

    r2 = base / "b"
    (r2 / "longrace").mkdir(parents=True)               # longrace 下无日期目录
    expect("empty longrace/ => FAIL", r2, False)

    r3 = base / "c"
    (r3 / "longrace" / "2026-10-27-00").mkdir(parents=True)  # 日期目录但无三件套
    expect("date dir without files => FAIL", r3, False)

    r4 = base / "d"
    _write_report(r4 / "longrace" / "2026-10-27-00",
                  [("tset", "libc-test", 0), ("arch", "cfx", 0)])   # 缺两套件
    expect("missing tset suites => FAIL", r4, False)

    r4b = base / "d2"
    _write_report(r4b / "longrace" / "2026-10-27-00", GREEN_ROWS[1:])
    expect("missing one matrix member => FAIL", r4b, False)

    r4d = base / "d4"
    _write_report(r4d / "longrace" / "2026-10-27-00", GREEN_ROWS[:-1])
    expect("missing last matrix member => FAIL", r4d, False)

    r4c = base / "d3"
    _write_report(r4c / "longrace" / "2026-10-27-00", GREEN_ROWS,
                  empty_log_for=GREEN_ROWS[-1][1])
    expect("empty gem5 FS result log => FAIL", r4c, False)

    r5 = base / "e"
    _write_report(r5 / "longrace" / "2026-10-27-00",
                  [(s, u, (1 if u == GREEN_ROWS[0][1] else 0))
                   for s, u, _ in GREEN_ROWS])
    expect("non-zero rc row => FAIL", r5, False)

    r5b = base / "e2"
    _write_report(r5b / "longrace" / "2026-10-27-00",
                  [(s, u, (124 if u == GREEN_ROWS[1][1] else 0))
                   for s, u, _ in GREEN_ROWS])
    rep = check(r5b, "2026-10-27-00")
    ok = (not rep.errors) and any("TIMEOUT" in i for i in rep.info) \
        and any(GREEN_ROWS[1][1] in i for i in rep.info)
    checks.append(("timeout rc=124 => info, not FAIL", ok,
                   "info=" + ("; ".join(rep.info)[-120:] if rep.info else "-")))

    r6 = base / "f"
    _write_report(r6 / "longrace" / "2026-10-27-00", GREEN_ROWS)
    expect("green report => PASS", r6, True)

    r6c = base / "f3"
    _write_report(
        r6c / "longrace" / "2026-10-27-00", GREEN_ROWS,
        cases=[(e, g, s, ("embench/selftest-b-O3"
                          if (e, g, s, c) == ("user", "gem5-se-atomic",
                                              "embench",
                                              "embench/selftest-b-O2") else c))
               for e, g, s, c in _default_cases(GREEN_ROWS)])
    expect("qemu/gem5 embench case renamed => FAIL", r6c, False)

    r6d = base / "f4"
    _write_report(
        r6d / "longrace" / "2026-10-27-00", GREEN_ROWS,
        cases=[(e, g, s, (c[len("embench/"):].rsplit("-", 1)[0]
                          if s == "embench" else c))
               for e, g, s, c in _default_cases(GREEN_ROWS)])
    expect("legacy bare embench id => FAIL", r6d, False)

    r6b = base / "f2"
    _write_report(r6b / "longrace" / "2026-10-27-00", GREEN_ROWS[:1])
    expect("single-member report => PASS with --members", r6b, True,
           required=[(GREEN_ROWS[0][0], GREEN_ROWS[0][1])])

    r7 = base / "g"
    _write_report(r7 / "longrace" / "2026-10-27-00", GREEN_ROWS, meta=False)
    expect("missing meta.json => FAIL", r7, False)

    r7b = base / "g2"
    _write_report(r7b / "longrace" / "2026-10-27-00", GREEN_ROWS)
    (r7b / "longrace" / "2026-10-27-00" / "meta.json").write_text("[]\n")
    expect("meta.json not an object => FAIL", r7b, False)

    r8 = base / "h"
    _write_report(r8 / "longrace" / "2026-10-26-00", GREEN_ROWS)
    expect("--date points to absent dir => FAIL", r8, False, date="2026-10-27-00")

    fails = sum(0 if ok else 1 for _, ok, _ in checks)
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({detail})")
    print(f"check_longrace_report --self-test: {'PASS' if fails == 0 else 'FAIL'} "
          f"({len(checks) - fails}/{len(checks)})")
    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    else:
        print(f"  kept: {base}")
    return 0 if fails == 0 else 1


def parse_members(spec: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            scope, suite = item.split(":", 1)
        except ValueError:
            sys.stderr.write(f"ERROR: --members 需形如 scope:suite，得到 {item!r}\n")
            raise SystemExit(2)
        if (scope, suite) not in REQUIRED_MEMBERS:
            sys.stderr.write(f"ERROR: --members 未知成员 {item!r}"
                             "（默认成员集见 longrace.py）\n")
            raise SystemExit(2)
        out.append((scope, suite))
    if not out:
        sys.stderr.write("ERROR: --members 为空\n")
        raise SystemExit(2)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="回归运行报告存在性/结构门控")
    ap.add_argument("--root", default=str(REPO_ROOT / ".dadao" / "tests"),
                    help="test-artifacts 根（.dadao/tests）")
    ap.add_argument("--date", default=None, help="指定报告日期 YYYY-MM-DD（默认最新）")
    ap.add_argument("--members", default=None,
                    help="仅供单成员接入验证：逗号分隔 scope:suite 子集（默认默认成员全集）")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--tmp-root", default=None)
    args = ap.parse_args(argv)

    if args.self_test:
        return cmd_selftest(args)
    if args.date and not DATE_RE.match(args.date):
        sys.stderr.write(f"ERROR: --date 必须是 YYYY-MM-DD，得到 {args.date!r}\n")
        return 2

    required = parse_members(args.members) if args.members else None
    rep = check(Path(args.root), args.date, required)
    for line in rep.info:
        print(f"check-longrace-report: {line}")
    if rep.errors:
        for err in rep.errors:
            print(f"check-longrace-report: FAIL — {err}")
        print("check-longrace-report: FAIL")
        return 1
    print("check-longrace-report: PASS (see docs/Process-09 §8)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
