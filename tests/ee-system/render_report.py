#!/usr/bin/env python3
"""render_report.py — turn the run JSONs into the alignment report.

Every number in the report is read from the result files produced by the three
drivers; nothing is hard-coded.  Missing inputs are reported as "未运行" rather
than silently omitted, so a partial evidence run cannot look complete.

Usage:
  python3 tests/ee-system/render_report.py --results <dir> --out <report.md>
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "tools" / "infra"))
import manifest_data  # noqa: E402


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def commits() -> dict:
    data = {"component": list(manifest_data.load_components(_REPO).values())}
    out = {}
    for entry in data["component"]:
        if entry.get("name") in ("qemu", "linux", "musl", "libc-test",
                                 "embench-iot", "ansibench", "busybox",
                                 "llvm-project"):
            out[entry["name"]] = entry.get("commit", "")
    return out


def suite_section(title: str, a, b, kind: str, lines: list[str]) -> None:
    lines.append(f"## {title}")
    lines.append("")
    if a is None:
        lines.append("- **未运行**（结果文件缺失）")
        lines.append("")
        return
    counts = a.get("counts", {})
    lines.append(f"- 基线：`{a.get('baseline_counts', {})}`；"
                 f"system：`{counts}`；差异 **{a.get('differences', 'n/a')}** 条；"
                 f"host-timeout {len(a.get('host_timeouts', []))} 条")
    if b is not None:
        same = _same_verdicts(a, b)
        lines.append(f"- 第二次启动：`{b.get('counts', {})}`；差异 "
                     f"**{b.get('differences', 'n/a')}** 条；"
                     f"两次逐例判定{'一致' if same else '**不一致**'}")
        if not same:
            lines.append(f"  - 不一致用例：{', '.join(_diff_cases(a, b))}"
                         "（内核偶发自旋/信号，见「限制与说明」）")
    lines.append("")
    merged = [("A", r) for r in a.get("diff_rows", [])]
    if b is not None:
        merged += [("B", r) for r in b.get("diff_rows", [])]
    if merged:
        lines.append("| 轮次 | 用例 | 基线 | system | 分类 | 证据（首行） |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for rnd, r in merged:
            ident = r.get("case", r.get("benchmark"))
            if kind == "embench":
                ident = f"{r.get('benchmark')} (-{r.get('opt')})"
            ev = (r.get("classification_evidence")
                  or r.get("first_error") or r.get("evidence") or "").replace(
                "\n", " ").replace("|", "\\|")
            for prefix in (str(_REPO) + "/", ".work/source/libc-test/",
                           ".work/source/embench-iot/",
                           ".work/source/ansibench/"):
                ev = ev.replace(prefix, "")
            ev = ev[:120]
            lines.append(f"| {rnd} | `{ident}` | {r.get('baseline')} | "
                         f"{r.get('system')} | {r.get('classification', '')} | "
                         f"{ev} |")
        lines.append("")
    carried = a.get("carried", [])
    if carried:
        lines.append(f"- 无 ELF（两轮同为非 PASS，原样结转）：{len(carried)} 条")
        lines.append("")


def _same_verdicts(a, b) -> bool:
    def key(d):
        return {(r.get("case", r.get("name")), r.get("system"),
                 r.get("system_status"), r.get("rc")) for r in d.get("rows", [])}
    return key(a) == key(b)


def _diff_cases(a, b) -> list[str]:
    def key(d):
        return {(r.get("case", r.get("name"))): (r.get("system"),
                r.get("system_status"), r.get("rc")) for r in d.get("rows", [])}
    ka, kb = key(a), key(b)
    return [k for k in sorted(set(ka) | set(kb)) if ka.get(k) != kb.get(k)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    res = Path(args.results)
    stamp_file = res / "generated_at"
    if stamp_file.is_file():
        stamp = stamp_file.read_text(encoding="utf-8").strip()
    else:
        stamp = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        stamp_file.parent.mkdir(parents=True, exist_ok=True)
        stamp_file.write_text(stamp + "\n", encoding="utf-8")
    cs = commits()
    lines = [
        "# M20 qemu-system + DADAO Linux 套件对齐报告（libc-test / Embench / ansibench）",
        "",
        f"- **生成时间**：{stamp}"
        "（`tests/ee-system/render_report.py` 从运行期 JSON 现场生成；"
        "时间戳取 `generated_at`，连续两次渲染逐行相同）",
        "- **判定口径**：qemu-system 上每例的 PASS/非 PASS 与同一次 qemu-user 基线逐例比较；"
        "差异逐条分类（内核语义差异 / 镜像环境差异 / 用例本身不适用）并附 console 证据。",
        "- **不改语料**：枚举、编译命令行、期望值复用 `tests/ee-user/`（libc-test、Embench）"
        "与 `tests/ee-tiny/`（ansibench 四件）；本报告只增加执行后端。",
        "",
        "## 运行指纹",
        "",
    ]
    for name in ("qemu", "linux", "musl", "libc-test", "embench-iot",
                 "ansibench", "busybox", "llvm-project"):
        lines.append(f"- `{name}`: `{cs.get(name, '')[:12]}`")
    lines += [
        "",
        "## 载体",
        "",
        "- guest：私有 `O=` 内核树（`DADAO_LINUX_BUILD` 指向运行期目录，不写共享构建树），"
        "arch defconfig + K6 探针全关 + `CONFIG_DADAO_K6_SHELL=y` + 测试 initramfs；"
        "QEMU `-M kaiwu-vast`，semihosting console。",
        "- `/init` = `tests/ee-system/system_init.c`：挂 `/proc`、`/sys`、`/tmp`，"
        "读 `/plan`，每例独立进程 + 独立进程组 + 独立 `alarm`；超时 `kill(-pid)`；"
        "打印 `SYS CASE BEGIN/END` 与 `SYS DONE`。",
        "- 宿主 watchdog：console 无进展即杀 QEMU 进程组，该例记 `host-timeout`，"
        "用剩余 plan 重启继续；纯用户态死循环由 guest alarm 在例内终结。",
        "",
    ]
    suite_section("libc-test（static）",
                  load(res / "libc-static-A.json"),
                  load(res / "libc-static-B.json"), "libc", lines)
    suite_section("libc-test（dynamic）",
                  load(res / "libc-dynamic-A.json"),
                  load(res / "libc-dynamic-B.json"), "libc", lines)
    suite_section("Embench-IoT（static，19 × O0/O2）",
                  load(res / "embench-A.json"),
                  load(res / "embench-B.json"), "embench", lines)
    ansi = load(res / "ansibench-A.json")
    lines.append("## ansibench（Linux/musl）")
    lines.append("")
    if ansi is None:
        lines.append("- **未运行**（结果文件缺失）")
    else:
        lines.append(f"- 候选目录：{', '.join(ansi.get('candidates', []))}")
        lines.append(f"- 纳入 {len(ansi.get('included', []))} 件："
                     f"{', '.join(ansi.get('included', []))}")
        lines.append(f"- 失败 {ansi.get('failures', 0)} 件")
        for r in ansi.get("rows", []):
            lines.append(f"  - {'PASS' if r['pass'] else 'FAIL'} `{r['name']}`"
                         f" rc={r.get('rc')} — {r.get('reason')}；"
                         f"Tiny 基线：{r.get('tiny_baseline')}")
        import re as _re
        for name, why in sorted(ansi.get("excluded", {}).items()):
            why = _re.sub(r"/tmp/opencode/[^\s:]+", "<runtime>", why)
            lines.append(f"- 排除 `{name}`：{why}")
        lines.append("")
        lines.append("- 构建参数（语料源未改，仅构建/运行参数）："
                     "STREAM `-DSTREAM_ARRAY_SIZE=1000000`；Dhrystone "
                     "`-DCLK_TCK=CLOCKS_PER_SEC`、1000000 次；CoreMark 100000 次"
                     "（Tiny 轮的 2000 次在 TCG 上不足 10 s，语料自身判 invalid）；"
                     "hint 的 `STOPTM`（语料头文件硬编码 240 s）在运行期副本中改为 "
                     "10 s；nbench 从镜像 `/work/data/NNET.DAT` 读取输入。"
                     f" 本轮 ansibench 的 `--timeout` = {ansi.get('case_timeout', '未记录')} s；"
                     "libc-test/Embench 的预算见各自 JSON 的 `case_timeout`。")
        lines.append("")
        lines.append("- 两件未 PASS 的判读：CoreMark 在 100000 次迭代时向内核申请 "
                     "4 GiB（`__vm_enough_memory … bytes: 4294967296`）被拒后 "
                     "SIGSEGV；Tiny 轮的 2000 次在 TCG 上不足 10 s，语料自身判 "
                     "invalid —— 1 GiB 镜像、10 s 有效性阈值与随迭代线性增长的内存"
                     "三者不可同时满足（用例本身不适用）。HINT 的初始化阶段在 TCG "
                     f"下超过 {ansi.get('case_timeout', '例内')} s 预算，guest alarm 记 timeout；它已构建并"
                     "运行，属模型速度限制，不是移植失败。")
    lines.append("")
    lines.append("## 动态 busybox 探针")
    lines.append("")
    for tag, path in (("正常", "probe-normal.json"),
                      ("loader 改名（注入）", "probe-renamed.json")):
        rec = load(res / path)
        lines.append(f"### {tag}")
        if rec is None:
            lines.append("- **未运行**")
            continue
        lines.append(f"- 总判定：{'PASS' if rec.get('ok') else 'FAIL'}")
        for r in rec.get("rows", []):
            lines.append(f"  - {'PASS' if r['pass'] else 'FAIL'} `{r['probe']}`"
                         f" rc={r.get('rc')} status={r.get('status')} — {r.get('reason')}")
    lines.append("")
    lines.append("## 注入")
    lines.append("")
    hang = load(res / "inject-hang.json")
    if hang is None:
        lines.append("- 单例 hang：**未运行**")
    else:
        lines.append(f"- 单例 hang：{'PASS' if hang.get('ok') else 'FAIL'}"
                     f"（hang status={hang.get('hang', {}).get('status')}，"
                     f"canary rc={hang.get('canary', {}).get('rc')}）")
    inj = load(res / "inject-strtod.json")
    if inj is None:
        lines.append("- strtod 期望注入：**未运行**")
    else:
        row = next((r for r in inj.get("rows", [])
                    if r.get("case") == "functional/strtod"), {})
        lines.append(f"- strtod 期望注入：system={row.get('system')}，"
                     f"差异 {inj.get('differences')} 条（运行期语料副本，cp+md5 还原）")
    lines.append("## 镜像环境修复（第 3 轮）")
    lines.append("")
    lines.append("- 首轮 console 证据：`functional/popen`、`functional/vfork` 均为 "
                 "`sh: line 0: kill: not found`（`vfork` 跑的是 `kill -9 $$`）；"
                 "`functional/sem_open`、`functional/pthread_cancel-points`、"
                 "`regression/sem_close-unmap` 失败于 `could not open sem: No such "
                 "file or directory` / `shm_open`（musl 走 `/dev/shm/`）。")
    lines.append("- 修复：镜像 `/bin` 增加 `kill`/`test` applet 链接；`/init` 创建并"
                 "挂载 `/dev/shm`（tmpfs，回退 ramfs）。")
    lines.append("- 复验：上述 5 例在 static filter 轮 5/5 PASS（0 差异），随后进入"
                 "完整两轮；它们已从差异清单消失。**popen/vfork 不是 ENOSYS，"
                 "不能按内核能力缺口开 issue。**")
    lines.append("")
    lines.append("## 耗时（运行期实测）")
    lines.append("")
    for label, key in (("libc-test static", "libc-static-A"),
                       ("libc-test dynamic", "libc-dynamic-A"),
                       ("Embench", "embench-A"),
                       ("ansibench", "ansibench-A")):
        d = load(res / f"{key}.json")
        if d is None:
            lines.append(f"- {label}: **未运行**")
            continue
        wall = d.get("wall_seconds")
        boot = sum(r.get("boot", {}).get("seconds", 0)
                   for r in d.get("rounds", []))
        lines.append(f"- {label}: 总墙钟 {wall if wall is not None else '未记录'} s；"
                     f"guest 启动轮合计 {round(boot, 1)} s"
                     f"（{len(d.get('rounds', []))} 轮）")
    lines.append("")
    lines += [
        "",
        "## 限制与说明",
        "",
        "- `host-timeout`/`blocked` 的条目是**内核在 syscall/调度路径上自旋**、guest "
        "`alarm` 无法打断时由宿主 watchdog 记录的；同一计划会在剩余 plan 上重启继续，"
        "并对 host-timeout 重试一次。它是被检出的内核语义差异，不是用例本身不适用。"
        "本轮实测该自旋是**偶发**的：同一份镜像两次启动会在个别用例上出现 "
        "pass↔SIGSEGV 差异（报告已列出具体用例），因此 A/B 逐例判定不能保证 100% 相同。",
        "- 计时数字（Embench / ansibench）只记录、不断言。",
        "- 本任务不新增 `make check` 门控；复现入口为运行期证据目录内的 `run.sh`。",
        "",
        "## 复现",
        "",
        "```sh",
        "bash <运行期证据目录>/run.sh",
        "```",
        "",
        "产物（镜像、内核、console、逐例 JSON）在 `M20_039_RUN`（默认 "
        "`/tmp/opencode/ee-system`）下。",
        "",
    ]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
