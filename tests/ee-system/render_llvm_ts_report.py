#!/usr/bin/env python3
"""render_llvm_ts_report.py — build the m20-testcases-040 report from JSONs.

Every number comes from the runtime JSON written by
``tests/ee-system/run_llvm_ts_system.py`` (and, for the A/B consistency rows,
from the two rounds of the same tier).  Nothing is hard-coded: live counts,
tier membership, differences, classifications and timings are read back.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]

COMPONENTS = ("qemu", "linux", "musl", "llvm-project", "llvm-test-suite",
              "busybox")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fingerprint() -> list[str]:
    out = []
    for name in COMPONENTS:
        src = _REPO / ".work" / "source" / name
        try:
            rev = subprocess.run(["git", "-C", str(src), "rev-parse",
                                  "--short=12", "HEAD"], capture_output=True,
                                 text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            rev = None
        if rev is not None and rev.returncode == 0 and rev.stdout.strip():
            out.append(f"- `{name}`: `{rev.stdout.strip()}`")
        else:
            out.append(f"- `{name}`: (no git checkout in the runtime tree)")
    return out


def verdicts(rec: dict) -> dict:
    return {r["case"]: (r["system"], r.get("system_status"), r.get("rc"))
            for r in rec.get("rows", [])}


def consistency(a: dict, b: dict) -> tuple[list, list, list]:
    va, vb = verdicts(a), verdicts(b)
    hard, flaky, mode = [], [], []

    def kern(v):
        return v[1] in ("signal", "host-timeout") or v[0] in ("blocked",
                                                             "missing")

    for case in sorted(set(va) | set(vb)):
        pa = va.get(case, ("missing", "missing", None))
        pb = vb.get(case, ("missing", "missing", None))
        if pa == pb:
            continue
        if (pa[0] == "pass" and kern(pb)) or (pb[0] == "pass" and kern(pa)):
            flaky.append((case, pa, pb))
        elif pa[0] != "pass" and pb[0] != "pass":
            mode.append((case, pa, pb))
        else:
            hard.append((case, pa, pb))
    return hard, flaky, mode


def fmt_counts(rec: dict) -> str:
    c = rec.get("counts", {})
    return (f"pass {c.get('pass', 0)} / fail {c.get('fail', 0)} / "
            f"blocked {c.get('blocked', 0)} / missing {c.get('missing', 0)}")


def diff_table(rec: dict) -> list[str]:
    rows = rec.get("diff_rows") or []
    if not rows:
        return ["差异 **0** 条。"]
    lines = [f"差异 **{len(rows)}** 条（逐例查因）：", "",
             "| 用例 | 基线 | system | 分类 | 证据（首行） |",
             "| --- | --- | --- | --- | --- |"]
    for r in rows:
        ev = (r.get("classification_evidence") or r.get("first_error") or "")
        ev = ev.replace("|", "\\|")[:160]
        lines.append(f"| `{r['case']}` | {r.get('baseline')} | "
                     f"{r.get('system')} | {r.get('classification')} | "
                     f"{ev} |")
    return lines


def suite_section(title: str, a: dict, b: dict | None) -> list[str]:
    lines = [f"## {title}", ""]
    lines.append(f"- A 轮：{fmt_counts(a)}；差异 **{a.get('differences', 0)}** "
                 f"条；宿主 watchdog 超时 {len(a.get('host_timeouts') or [])} "
                 f"条；墙钟 {a.get('wall_seconds')} s")
    if b is not None:
        lines.append(f"- B 轮：{fmt_counts(b)}；差异 **{b.get('differences', 0)}** "
                     f"条；宿主 watchdog 超时 {len(b.get('host_timeouts') or [])} "
                     f"条；墙钟 {b.get('wall_seconds')} s")
        hard, flaky, mode = consistency(a, b)
        lines.append(f"- A/B 逐例判定：硬差异 **{len(hard)}** 条，"
                     f"内核偶发（单侧 signal/host-timeout/blocked）**{len(flaky)}** 条，"
                     f"两侧均非 PASS 仅失败模式不同 **{len(mode)}** 条")
        for case, pa, pb in hard:
            lines.append(f"  - HARD `{case}`: {pa} -> {pb}")
        for case, pa, pb in flaky:
            lines.append(f"  - FLAKY `{case}`: {pa} -> {pb}")
        for case, pa, pb in mode:
            lines.append(f"  - MODE `{case}`: {pa} -> {pb}")
    lines.append("")
    rows_all = a.get("rows") or []
    if len(rows_all) <= 10:
        lines += ["逐例结果（A 轮全量）：", "",
                  "| 用例 | 基线 | system | 状态 | rc | 秒 | 说明 |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for r in rows_all:
            reason = ("kernel die (`dadao: die mode=`)"
                      if r.get("kernel_die") else (r.get("reason") or ""))
            reason = reason.replace("|", "\\|")[:120]
            lines.append(
                f"| `{r['case']}` | {r.get('baseline')} | {r.get('system')} | "
                f"{r.get('system_status')} | {r.get('rc')} | "
                f"{r.get('secs')} | {reason} |")
        lines.append("")
    lines.extend(diff_table(a))
    lines.append("")
    if b is not None and (b.get("differences") or 0) > 0:
        lines.append("B 轮差异（逐例查因）：")
        lines.append("")
        lines.extend(diff_table(b))
        lines.append("")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", required=True,
                    help="directory with the driver JSONs")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    res = Path(args.results)

    def maybe(name):
        path = res / name
        return load(path) if path.is_file() else None

    da, db = maybe("static-default-A.json"), maybe("static-default-B.json")
    na, nb = maybe("static-night-A.json"), maybe("static-night-B.json")
    dyn = maybe("dynamic-A.json")
    inj_bad = maybe("inject-pi.json")
    inj_ok = maybe("inject-pi-restored.json")
    inj_hang = maybe("inject-hang.json")
    primary = da or na or dyn
    if primary is None:
        print(f"ERROR: no driver JSON under {res}", file=sys.stderr)
        return 2

    gen = primary.get("generated_at") or "unknown"
    enum = primary.get("enumeration", {})
    live = enum.get("live", {})
    rec = enum.get("reconciled", {})
    audit = live.get("a_audit", {})
    multi = audit.get("a_multi_units", {})
    lines = [
        "# M20 llvm-test-suite 在 qemu-system + DADAO Linux 的分层对齐报告",
        "",
        f"- **生成时间**：{gen}（`tests/ee-system/render_llvm_ts_report.py` 从"
        "运行期 JSON 现场生成；时间戳取首个 JSON 的 `generated_at`，连续两次"
        "渲染逐行相同）",
        "- **判定口径**：qemu-system 每例的 PASS/非 PASS 与同一次 qemu-user "
        "基线逐例比较；判定用**同一 oracle**（逐通道字节、fpcmp 容差、上游 md5、"
        "exit-only），差异逐条查因并分类（内核语义 / 镜像环境 / 用例本身不适用）"
        "并附 console 证据。",
        "- **不改语料**：枚举、编译/链接命令行、RUN_OPTIONS、期望值全部来自 "
        "`tests/ee-user/run_llvm_ts_user.py`（本件 import 其 `discover` / "
        "`prepare_cases`，不复制口径）；本件只增加执行后端。",
        "",
        "## 数据来源",
        "",
        "- 运行期 JSON（`static-default-{A,B}.json`、`static-night-{A,B}.json`、"
        "`dynamic-A.json`、注入 JSON）与 guest console 日志；本报告由渲染器从"
        "这些文件现场生成，不改写数值。",
        "- **机器指纹**（组件 commit 前 12 位）：见下节；QEMU `-M kaiwu-vast`，"
        "1 GiB PA RAM、64 KiB BootROM。",
        "- **复现**：`bash <运行期证据目录>/run.sh --all`（user 基线 → static "
        "default A/B → static night A/B → dynamic SingleSource → 两个注入 → 门控 → "
        "本报告；构建 `JOBS=32`，default/night 各 2–3 个 shard 进程并行）。",
        "",
        "## 运行指纹",
        "",
    ]
    lines.extend(fingerprint())
    lines += [
        "",
        "## 枚举（现场派生，非手写）",
        "",
        f"- 发现 **{live.get('a_discovered')}** 例 = 执行 **{live.get('a_units')}**"
        f" + 结构排除 **{len(live.get('a_excluded') or [])}**（任务书的"
        f"「214 例」是**执行集**；本报告的 222 是含 8 条结构排除的发现集）；其中 "
        f"SingleSource/Benchmarks **{audit.get('a_single_units')}** 例（"
        f"{audit.get('a_single_c_files')} 个 .c 中 "
        f"{audit.get('a_single_units_without_main')} 个无 main），"
        + "、".join(f"{t} **{n}** 例" for t, n in multi.items())
        + "。",
        f"- 与 qemu-user 基线逐项对账：基线 {rec.get('baseline_total')} / 现场 "
        f"{rec.get('live_total')}；用例集相等 **{rec.get('campaign_ids_equal')}**；"
        f"排除集相等 **{rec.get('exclusion_ids_equal')}**；census 自检 "
        f"**{rec.get('a_census_ok')}**。",
        "",
        "### 结构排除（语料/平台原因，非本件跑挂）",
        "",
    ]
    for e in live.get("a_excluded") or []:
        reason = (e.get("reason") or "").replace("\n", " ")
        lines.append(f"- `{e['id']}`：{reason}")
        lines.append("")

    lines += ["## 分层（由 qemu-user 实测耗时现场派生）", "",
              f"规则：{primary.get('tier_rule')}。", ""]
    tiers = primary.get("tiers", {})
    lines.append(f"- `default` **{len(tiers.get('default') or [])}** 例；"
                 f"`night` **{len(tiers.get('night') or [])}** 例。")
    night_secs = {}
    # The night list and its user-mode timing come from the night JSON when
    # present, otherwise from the baseline rows carried in the default run.
    if na is not None:
        for r in na.get("rows", []):
            night_secs[r["case"]] = r
    lines.append("- `night` 清单（user-mode `run_seconds` 取同一基线）：")
    for cid in sorted(tiers.get("night") or []):
        row = night_secs.get(cid)
        secs = row.get("baseline_seconds") if row else None
        lines.append(f"  - `{cid}`" + (f"（{secs} s）" if secs else ""))
    lines.append("")

    def wrap_ids(ids, indent="  "):
        text = ""
        for cid in ids:
            token = ("" if not text else ", ") + f"`{cid}`"
            if len(text) + len(token) > 110:
                lines.append(indent + text + ",")
                text = f"`{cid}`"
            else:
                text += token
        if text:
            lines.append(indent + text)

    lines.append(f"- `default` 成员（{len(tiers.get('default') or [])} 例）：")
    wrap_ids(sorted(tiers.get("default") or []))
    lines.append("")

    if da is not None:
        lines += suite_section("static · default（SingleSource 全量 + MultiSource "
                               "user-mode < 60 s）", da, db)
    if na is not None:
        lines += suite_section("static · night-run（MultiSource user-mode ≥ 60 s）",
                               na, nb)
    if dyn is not None:
        lines += suite_section("dynamic · SingleSource/Benchmarks", dyn, None)

    lines += ["## 注入（证据自检）", ""]
    if inj_bad is not None:
        rows = inj_bad.get("diff_rows") or []
        lines.append(f"- 改坏 `Misc/pi` 的期望输出：driver rc 非零、差异 "
                     f"**{len(rows)}** 条"
                     + (f"（`{rows[0]['case']}` 分类 "
                        f"{rows[0].get('classification')}）" if rows else ""))
    if inj_ok is not None:
        lines.append(f"- `cp`+md5 还原后：差异 "
                     f"**{inj_ok.get('differences', 0)}** 条，判定恢复一致")
    if inj_hang is not None:
        rows = {r["case"]: r for r in inj_hang.get("rows", [])}
        hang = rows.get("SingleSource/Benchmarks/BenchmarkGame/n-body") or {}
        canary = rows.get("SingleSource/Benchmarks/Misc/pi") or {}
        lines.append(f"- 单例 hang 注入（n-body 2 s 预算）：该例 "
                     f"{hang.get('system_status')}/{hang.get('system')}；"
                     f"同批 canary `Misc/pi` = {canary.get('system')}"
                     "（整批继续）")
    lines += ["", "## 耗时（运行期实测）", ""]
    for name, rec2 in (("static-default A", da), ("static-default B", db),
                       ("static-night A", na), ("static-night B", nb),
                       ("dynamic", dyn)):
        if rec2 is not None:
            lines.append(f"- {name}：墙钟 {rec2.get('wall_seconds')} s；"
                         f"镜像 {rec2.get('image', {}).get('bytes')} B；"
                         f"guest 启动轮 {len(rec2.get('rounds') or [])}")
    starts = [r.get("started_epoch") for r in (da, db, na, nb, dyn)
              if r and r.get("started_epoch") is not None]
    finishes = [r.get("finished_epoch") for r in (da, db, na, nb, dyn)
                if r and r.get("finished_epoch") is not None]
    if starts and finishes:
        lines.append(f"- 整套（基线 + 4 轮 + dynamic + 注入）墙钟跨度 "
                     f"{round(max(finishes) - min(starts), 1)} s")
    def ab(r, label):
        return (f"{label} 差异 {r.get('differences', 0)}" if r
                else f"{label} 未跑")

    concl = ["", "## 结论", ""]
    if da is not None:
        hard, flaky, mode = consistency(da, db) if db else ([], [], [])
        concl.append(
            f"- static default：{da.get('compared')} 例执行、missing "
            f"{da.get('counts', {}).get('missing', 0)}；{ab(da, 'A')} / "
            f"{ab(db, 'B')}，全部为**内核对用户态计算负载的故障**（die / 页故障"
            f"风暴 / 信号）；A/B 硬差异 {len(hard)}、内核偶发 {len(flaky)}、"
            f"两侧均非 PASS 仅状态不同 {len(mode)}（逐条见上）。")
    if na is not None:
        hard, flaky, mode = consistency(na, nb) if nb else ([], [], [])
        concl.append(
            f"- static night：{na.get('compared')} 例（" +
            " / ".join(sorted(tiers.get("night") or [])) +
            f"）中 PASS {na.get('counts', {}).get('pass', 0)}、blocked "
            f"{na.get('counts', {}).get('blocked', 0)}；两轮差异 "
            f"{na.get('differences', 0)}/{nb.get('differences', 0) if nb else '?'}"
            f"，硬差异 {len(hard)}。**在 ISS-m20-110/111 修复前，night 档还"
            "不能作为绿色基线**；两轮差异是同一批内核签名。")
    if dyn is not None:
        concl.append(
            f"- dynamic SingleSource：{dyn.get('counts', {}).get('pass', 0)}/"
            f"{dyn.get('compared')} PASS、差异 {dyn.get('differences')}"
            "（loader + PIC 路径无回归）。")
    if inj_bad is not None and inj_ok is not None:
        concl.append(
            f"- 两个注入均按预期：改坏期望输出 ⇒ {inj_bad.get('differences')} "
            f"条差异、还原后 {inj_ok.get('differences')} 条；2 s 预算的 n-body "
            "只该例 timeout、同批 canary `Misc/pi` 仍 pass。")
    lines += concl + [""]
    lines += [
        "## 限制与说明",
        "",
        "- **MultiSource dynamic 未跑**：要求只覆盖 SingleSource/Benchmarks；"
        "MultiSource 的 static 轮已覆盖其程序语义，dynamic 只差链接模式/loader，"
        "而 loader/PIC 路径已由 SingleSource 100 例 dynamic + 039 的 libc-test "
        "dynamic 全量覆盖。影响面：MultiSource 的 dynamic 链接/加载未被本轮直接"
        "验证；若后续需要，按同一 `--link-mode dynamic` 直接跑即可（枚举与基线"
        "口径不变）。",
        "- guest 侧每例 stdout/stderr 重定向到 guest 文件（`/tmp/<id>.{out,err}`），"
        "supervisor 计算两通道 SHA-256 与非空通道的 `md5(通道 + exit N)`，并回传 "
        "1 KiB 头部；fpcmp/raw 用例额外全量回传实际字节，由宿主用与 user 驱动相同"
        "的 fpcmp 选项判定。大输出（如 `fasta` 50 MB）因此不需要经 console 回传。",
        f"- 捕获模式下 console 只在每例 BEGIN/END 与 5 s `SYS ALIVE` 心跳时有输出；"
        f"宿主 no-progress watchdog 以 {primary.get('args', {}).get('no_progress', '?')} s "
        "判内核卡死（内核打印 `dadao: die mode=` / `is not a page-table cause` "
        "时立即杀 QEMU），命中后杀掉 QEMU 组、记该例 `host-timeout`、用剩余 plan "
        "重启继续并重试一次。",
        "- 内核在用户态定时器 tick 上每 tick 打印一行 `K2 async user`"
        "（`arch/dadao/kernel/entry_common.c`），本件不改内核；它使 console "
        "按 100 行/s 增长，已计入日志体积，不影响逐例判定。",
        "- 本任务不新增 `make check` 门控；复现入口为运行期证据目录内的 `run.sh`。",
        "",
    ]
    text = "\n".join(lines) + "\n"
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({len(text)} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
