#!/usr/bin/env python3
"""Semihosting 时基判据门控 (m20-spec-004).

`ADR-0058 D1` / `contract-semihosting §3`：`SYS_ELAPSED` 的 tick **由实现定义**
（允许宿主时钟），`SYS_TICKFREQ` 只描述该 tick。semihosting 时间只可用于宿主侧
liveness、看门狗与日志时间戳；**不得**进入性能/超时判据（改用 `cfx_time` 或
指令数/周期）。

本门控扫描 `tests/` 与 `tools/testcases/` 的 `.c/.h/.S/.py` 源文件，找「同一条
逻辑语句（连续行按括号配平合并）同时出现 semihosting 时基 token + 比较运算 +
时间阈值」的写法。注释与字符串先被剥掉（Python 用 `tokenize`，C/S 用逐行状态
机），所以文档里的说明不会误报。

阈值口径（同一条逻辑语句还要出现其一）：
  * 带时间单位的数字：``10 s`` / ``500 ms`` / ``2.5 sec`` …；
  * 以时间单位收尾的标识符：``timeout_s`` / ``budget_ms`` …；
  * ``CLOCKS_PER_SEC``（clock tick → 秒的换算）；
  * ``1e9`` 或 ≥9 位数字常数（``1000000000``，ns-per-s 换算）。

**范围外的合法用途**（不在本门控范围，也无需白名单）：
  * 宿主侧 wall clock（``time.monotonic()``）的超时/预算判定；
  * semihosting 服务返回值/参数布局的功能断言（无时间阈值比较）；
  * `picolibc_clock_probe` 的 clock()↔gettimeofday 一致性检查（D5 ① 的
    同源一致性，不是跨时基性能阈值）。

已知盲区：把 tick 先存进无语义变量、隔几行再比较的写法抓不到（本门控是
grep 级代理，不是数据流分析）。白名单 `ALLOW` 只按「文件 + 行正则」逐条豁免，
每条必须写理由。

用法：
    python3 tools/testcases/check_semihosting_timebase.py [--root DIR] [--self-test]

退出码：0 = PASS，1 = 有违规，2 = 用法/自检错误。
"""

import argparse
import io
import os
import re
import shutil
import sys
import tempfile
import tokenize

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

SCAN_DIRS = ("tests", "tools/testcases")
SUFFIXES = (".c", ".h", ".S", ".py")

# semihosting 时基 token（大小写不敏感；`\b` 防止拼进更长的标识符）。
TOKEN_RE = re.compile(
    r"(?i)\b(?:sys_elapsed|sys_tickfreq|sys_semihost_elapsed"
    r"|sys_semihost_tickfreq|elapsed_ticks|tickfreq)\b")
CMP_RE = re.compile(r"(?:<=|>=|==|!=|<|>)")
TIME_RE = re.compile(
    r"(?:\b\d+(?:\.\d+)?\s*(?:ns|us|\u00b5s|ms|s|sec|secs|seconds?)\b"
    r"|\b\w*_(?:ns|us|\u00b5s|ms|s|sec|secs|seconds)\b"
    r"|\bCLOCKS_PER_SEC\b|\b1e9\b|\b\d[\d_]{8,}\b)")

# (相对路径, 行正则, 理由)：只豁免「确属功能断言/日志」的行。
ALLOW = (
    # 例：("tests/ee-tiny/foo.c", r"elapsed_ticks / 1e9 > timeout_s",
    #      "该行是功能断言：只验证……不是性能/超时判据"),
)


def strip_python(path):
    """用 tokenize 把注释/字符串的**字符区间**换成空格，保留行号与同行代码。"""
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8", "replace")
    try:
        toks = list(tokenize.tokenize(io.BytesIO(raw).readline))
    except (tokenize.TokenError, SyntaxError):
        # 解析失败按源码原样扫描（更严格，fail-closed）。
        return text.splitlines()
    lines = text.splitlines()
    mask = [[False] * len(line) for line in lines]
    drop_types = {tokenize.COMMENT, tokenize.STRING,
                  getattr(tokenize, "FSTRING_MIDDLE", tokenize.STRING)}
    for tok in toks:
        if tok.type not in drop_types:
            continue
        for ln in range(tok.start[0], tok.end[0] + 1):
            line = lines[ln - 1]
            a = tok.start[1] if ln == tok.start[0] else 0
            b = tok.end[1] if ln == tok.end[0] else len(line)
            for i in range(a, min(b, len(line))):
                mask[ln - 1][i] = True
    out = []
    for line, drop in zip(lines, mask):
        out.append("".join(" " if d else ch for ch, d in zip(line, drop)))
    return out


def strip_c(lines):
    """逐行去掉 C/S 注释与字符串内容（块注释跨行跟踪）。"""
    out = []
    in_block = False
    for line in lines:
        buf = []
        i = 0
        quote = None
        while i < len(line):
            ch = line[i]
            nxt = line[i + 1] if i + 1 < len(line) else ""
            if in_block:
                if ch == "*" and nxt == "/":
                    in_block = False
                    i += 2
                else:
                    i += 1
                continue
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
            if ch == "/" and nxt == "*":
                in_block = True
                i += 2
                continue
            if ch == "/" and nxt == "/":
                break
            if ch in ("'", '"'):
                quote = ch
                i += 1
                continue
            buf.append(ch)
            i += 1
        out.append("".join(buf))
    return out


def logical_lines(plain, max_join=30):
    """按括号配平把跨行语句并成一条（返回首行号 + 合并文本）。

    注释/字符串已剥掉，这里只做括号深度合并，覆盖 ``if (…)\n    > x`` 的写法；
    连续 ``max_join`` 行仍未配平（多半是宏/语法残缺）就截断，避免把整段文件并成
    一条而产生假阳性。盲区仍是「先存变量、隔语句再比较」，见模块 docstring。
    """
    out = []
    buf = ""
    first = None
    depth = 0
    for lineno, text in enumerate(plain, 1):
        if first is None and text.strip():
            first = lineno
        buf += " " + text
        depth += text.count("(") - text.count(")")
        if depth < 0:
            depth = 0
        if depth == 0 or (first is not None and lineno - first + 1 >= max_join):
            if first is not None:
                out.append((first, buf))
            buf, first, depth = "", None, 0
    if first is not None:
        out.append((first, buf))
    return out


def scan_file(path):
    """返回 [(lineno, 合并后的代码文本)]（注释/字符串已剥掉）。"""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.read().splitlines()
    if path.endswith(".py"):
        plain = strip_python(path)
    else:
        plain = strip_c(lines)
        plain = ["" if ln.lstrip().startswith("#") else ln for ln in plain]
    hits = []
    for lineno, text in logical_lines(plain):
        if not text.strip():
            continue
        if TOKEN_RE.search(text) and CMP_RE.search(text) and TIME_RE.search(text):
            hits.append((lineno, " ".join(text.split())[:160]))
    return hits


def walk(root):
    files = []
    for d in SCAN_DIRS:
        base = os.path.join(root, d)
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames.sort()
            for name in sorted(filenames):
                if name.endswith(SUFFIXES):
                    files.append(os.path.join(dirpath, name))
    return files


def allowed(root, path, line, allow):
    rel = os.path.relpath(path, root)
    for apath, pat, _why in allow:
        if rel == apath and re.search(pat, line):
            return True
    return False


def check(root, stream=sys.stdout, allow=None):
    """扫 ``root``；``allow`` 缺省用模块级 ``ALLOW``（自检会传临时白名单）。"""
    allow = ALLOW if allow is None else allow
    problems = []
    files = walk(root)
    for path in files:
        for lineno, line in scan_file(path):
            if allowed(root, path, line, allow):
                continue
            problems.append("%s:%d: %s" % (os.path.relpath(path, root),
                                           lineno, line))
    if problems:
        for p in problems:
            stream.write("[FAIL] %s\n" % p)
        stream.write("semihosting 时基不得进入性能/超时判据（ADR-0058 D1；"
                     "改用 cfx_time 或指令数）：%d 处\n" % len(problems))
        return 1
    stream.write("semihosting-timebase: PASS（%d 文件，0 处把 "
                 "SYS_ELAPSED/TICKFREQ 当秒/超时阈值）\n" % len(files))
    return 0


SELF_TEST_GOOD = {
    "tests/probe/log.c": (
        "printf(\"elapsed ticks=%llu\\n\", t1 - t0);\n"
        "/* if (SYS_ELAPSED > 10 s) fail(); — 注释不算 */\n"
        "expect_tickfreq(1000000000ULL);\n"
        "if (sys_semihost_elapsed(&t) == 0) ok();  /* 功能断言，无时间阈值 */\n"),
    "tests/probe/log.py": (
        "print(\"elapsed_ticks=%d\" % ticks)\n"
        "exp = {\"rd8\": 1000000000}  # TICKFREQ 返回值断言\n"),
}
SELF_TEST_BAD = {
    "tests/probe/bad.c": (
        "if (sys_semihost_elapsed() / (double)sys_semihost_tickfreq()\n"
        "        > timeout_s)  // 尾注释不得吃掉上一行\n"
        "        fail();\n"),
    "tests/probe/bad.py": (
        "if elapsed_ticks / 1e9 >= 0.5:  # 尾注释不得吃掉这一行\n"
        "    fail(\"超时\")\n"),
}


def self_test():
    tmp = tempfile.mkdtemp(prefix="check-semihosting-timebase-")
    try:
        for rel, body in SELF_TEST_GOOD.items():
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(body)
        bad_paths = []
        for rel, body in SELF_TEST_BAD.items():
            p = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(body)
            bad_paths.append(p)

        buf = io.StringIO()
        rc = check(tmp, buf)
        n_expected = len(SELF_TEST_BAD)
        n_found = buf.getvalue().count("[FAIL] ")
        ok = (rc == 1 and n_found == n_expected)
        print("[%s] 自检：注入 %d 处禁用形 ⇒ 命中 %d 处"
              % ("PASS" if ok else "FAIL", n_expected, n_found))

        # 反例门控：删掉一个注入样本后必须仍红且少一处（证明命中是逐处统计的）。
        os.remove(bad_paths[0])
        buf = io.StringIO()
        rc_green = check(tmp, buf)
        n_after = buf.getvalue().count("[FAIL] ")
        ok_green = (rc_green == 1 and n_after == n_expected - 1)
        print("[%s] 自检：移除 1 处注入 ⇒ rc=%d，命中 %d 处（期望 1/%d）"
              % ("PASS" if ok_green else "FAIL", rc_green, n_after,
                 n_expected - 1))

        # 反例门控 2：把注入全删掉后必须 PASS（证明自检能区分全清与部分清）。
        for p in bad_paths[1:]:
            os.remove(p)
        rc_clean = check(tmp, io.StringIO())
        ok_clean = rc_clean == 0
        print("[%s] 自检：全清后 rc=%d（期望 0）"
              % ("PASS" if ok_clean else "FAIL", rc_clean))

        # 白名单机制：同一行默认红，登记后必须绿（两支结果不同 ⇒ 不是恒真）。
        allow_rel = "tests/probe/allowlisted.c"
        p = os.path.join(tmp, allow_rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("if (sys_semihost_elapsed() / sys_semihost_tickfreq()"
                     " > timeout_s) fail();\n")
        rc_white_red = check(tmp, io.StringIO())
        rc_white_ok = check(tmp, io.StringIO(),
                            allow=((allow_rel, r".*", "self-test 白名单"),))
        ok_white = rc_white_red == 1 and rc_white_ok == 0
        print("[%s] 自检：白名单前 rc=%d / 登记后 rc=%d（期望 1/0）"
              % ("PASS" if ok_white else "FAIL", rc_white_red, rc_white_ok))
        return 0 if (ok and ok_green and ok_clean and ok_white) else 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=REPO_ROOT, help="仓库根（默认按脚本位置）")
    ap.add_argument("--self-test", action="store_true",
                    help="用临时树做注入/回绿自检")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    root = os.path.abspath(args.root)
    if not os.path.isdir(os.path.join(root, "tests")):
        sys.stderr.write("check-semihosting-timebase: ERROR: %s 下没有 tests/\n"
                         % root)
        return 2
    return check(root)


if __name__ == "__main__":
    raise SystemExit(main())
