#!/usr/bin/env python3
"""Semihosting 时基判据门控.

`ADR-0058 D1` / `contract-semihosting `：`SYS_ELAPSED` 的 tick **由实现定义**
（允许宿主时钟），`SYS_TICKFREQ` 只描述该 tick。semihosting 时间只可用于宿主侧
liveness、看门狗与日志时间戳；**不得**进入性能/超时判据（改用 `cfx_time` 或
指令数/周期）。

本门控扫描 `tdd/` 与 `tdd/tools/` 的 `.c/.h/.S/.py` 源文件，找「同一条
逻辑语句（连续行按括号配平合并）同时出现 semihosting 时基 token + 比较运算 +
时间阈值」的写法。注释与字符串先被剥掉（Python 用 `tokenize`，C/S 用逐行状态
机），所以文档里的说明不会误报。

阈值口径（同一条逻辑语句还要出现其一）：
  * 带时间单位的数字：``10 s`` / ``500 ms`` / ``2.5 sec`` …；
  * 以时间单位收尾的标识符：``timeout_s`` / ``budget_ms`` …；
  * ``CLOCKS_PER_SEC``（clock tick → 秒的换算）；
  * ``1e9`` 或 ≥9 位数字常数（``1000000000``，ns-per-s 换算）。

另外做一条**跨平台分类**机械断言（ISS-545）：`run_ansibench_tiny.py` 必须声明
`TIMEBASE_CLASSES = {host-clock, sim-tick}` 两个显式标签；带语料时间门槛的
`coremark`/`dhrystone` 必须声明 `time_class`，且其硬判据 `expect` 不得含语料
自带的「valid」标记（valid 只能作为分类）；驱动必须有 `relative_reasons`
（同一运行内相对量自洽），Linux 驱动复用同一函数。

**范围外的合法用途**（不在本门控范围，也无需白名单）：
  * 宿主侧 wall clock（``time.monotonic()``）的超时/预算判定；
  * semihosting 服务返回值/参数布局的功能断言（无时间阈值比较）；
  * `picolibc_clock_probe` 的 clock()↔gettimeofday 一致性检查（D5 ① 的
    同源一致性，不是跨时基性能阈值）。

已知盲区：把 tick 先存进无语义变量、隔几行再比较的写法抓不到（本门控是
grep 级代理，不是数据流分析）。白名单 `ALLOW` 只按「文件 + 行正则」逐条豁免，
每条必须写理由。

用法：
    python3 tdd/tools/check_semihosting_timebase.py [--root DIR] [--self-test]

退出码：0 = PASS，1 = 有违规，2 = 用法/自检错误。
"""

import argparse
import ast
import io
import os
import re
import shutil
import sys
import tempfile
import tokenize

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

# `toolchain/tests` = 随 从 `tdd/` 迁出的同一批资产。
SCAN_DIRS = ("tdd", "tdd/tools", "toolchain/tests")

# 跨平台时基分类（ISS-545）：驱动必须声明 host-clock / sim-tick 两个标签，
# 且带语料时间门槛的用例只能把「time-valid / time-short」当分类，不能把
# 「valid」标记放进硬判据 expect（那等于跨平台按秒值判红）。
CLASSIFICATION_DRIVER = "tdd/ee-tiny/run_ansibench_tiny.py"
CLASSIFICATION_LINUX = "tdd/ee-system/run_ansibench_linux.py"
TIME_CLASS_CASES = ("coremark-10s", "dhrystone-2s")
CASE_NAMES = ("coremark", "dhrystone")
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
    # 例：("tdd/ee-tiny/foo.c", r"elapsed_ticks / 1e9 > timeout_s",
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


def _assign(tree, name):
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    return node.value
        if (isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == name):
            return node.value
    return None


def _dict_keys(node):
    keys = set()
    if isinstance(node, ast.Dict):
        for key in node.keys:
            if isinstance(key, ast.Constant) and isinstance(key.value, str):
                keys.add(key.value)
    return keys


def check_classification(root):
    """机械断言三平台共用的判据只依赖相对量/指令数（ISS-545）。

    * 驱动声明 ``TIMEBASE_CLASSES`` = {host-clock, sim-tick} 两个显式标签；
    * 带语料时间门槛的 case（coremark/dhrystone）声明 ``time_class``，且其
      硬判据 ``expect`` 里**不含** ``valid`` 标记（valid 只能出现在
      ``TIME_CLASSES`` 里做分类）；
    * 存在 ``relative_reasons``（同一运行内相对量自洽）；
    * Linux 驱动复用同一分类函数（``time_class_status`` / ``relative_reasons``），
      不另立秒值判据。
    """
    path = os.path.join(root, *CLASSIFICATION_DRIVER.split("/"))
    if not os.path.isfile(path):
        if os.path.realpath(root) == os.path.realpath(REPO_ROOT):
            return ["%s 缺失（时基分类门控 fail-closed）" % CLASSIFICATION_DRIVER]
        return []  # 自检临时树不含驱动
    problems = []
    tree = ast.parse(open(path, encoding="utf-8").read())
    labels = _dict_keys(_assign(tree, "TIMEBASE_CLASSES"))
    for label in ("host-clock", "sim-tick"):
        if label not in labels:
            problems.append("TIMEBASE_CLASSES 缺显式标签 %r" % label)

    time_classes = _assign(tree, "TIME_CLASSES")
    class_keys = _dict_keys(time_classes)
    valid_markers = set()
    if isinstance(time_classes, ast.Dict):
        for key, val in zip(time_classes.keys, time_classes.values):
            if not isinstance(val, ast.Dict):
                continue
            for subkey, subval in zip(val.keys, val.values):
                if (isinstance(subkey, ast.Constant) and subkey.value == "valid"
                        and isinstance(subval, ast.Tuple)):
                    for item in subval.elts:
                        if isinstance(item, ast.Constant):
                            valid_markers.add(item.value)
    for key in TIME_CLASS_CASES:
        if key not in class_keys:
            problems.append("TIME_CLASSES 缺分类 %r" % key)

    cases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "Case":
            kw = {k.arg: k.value for k in node.keywords if k.arg}
            name = kw.get("name")
            if isinstance(name, ast.Constant):
                cases[name.value] = kw
    for name in CASE_NAMES:
        kw = cases.get(name)
        if kw is None:
            problems.append("CASES 缺用例 %r" % name)
            continue
        tc = kw.get("time_class")
        if not (isinstance(tc, ast.Constant) and tc.value in class_keys):
            problems.append("Case %r 未声明 time_class" % name)
        expect = kw.get("expect")
        if isinstance(expect, ast.Tuple):
            for item in expect.elts:
                if isinstance(item, ast.Constant) and item.value in valid_markers:
                    problems.append(
                        "Case %r 的硬判据 expect 仍含时间门槛标记 %r（应改为分类）"
                        % (name, item.value))

    funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    if "relative_reasons" not in funcs:
        problems.append("缺 relative_reasons（同一运行内相对量判据）")

    linux = os.path.join(root, *CLASSIFICATION_LINUX.split("/"))
    if not os.path.isfile(linux):
        problems.append("%s 缺失（Linux 侧分类复用缺失）" % CLASSIFICATION_LINUX)
    else:
        text = open(linux, encoding="utf-8").read()
        for need in ("time_class_status", "relative_reasons"):
            if need not in text:
                problems.append("%s 未复用 Tiny 的 %s" % (CLASSIFICATION_LINUX,
                                                          need))
    return problems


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
    problems.extend(check_classification(root))
    if problems:
        for p in problems:
            stream.write("[FAIL] %s\n" % p)
        stream.write("semihosting 时基不得进入性能/超时判据（ADR-0058 D1；"
                     "改用 cfx_time 或指令数）：%d 处\n" % len(problems))
        return 1
    stream.write("semihosting-timebase: PASS（%d 文件，0 处把 "
                 "SYS_ELAPSED/TICKFREQ 当秒/超时阈值）\n" % len(files))
    return 0


# 夹具路径带临时树占位前缀，避免被 `check_dead_refs` 当作仓根路径常量。
SELF_TEST_TMP_PREFIX = "<tmp>/"
SELF_TEST_GOOD = {
    "<tmp>/tdd/probe/log.c": (
        "printf(\"elapsed ticks=%llu\\n\", t1 - t0);\n"
        "/* if (SYS_ELAPSED > 10 s) fail(); — 注释不算 */\n"
        "expect_tickfreq(1000000000ULL);\n"
        "if (sys_semihost_elapsed(&t) == 0) ok();  /* 功能断言，无时间阈值 */\n"),
    "<tmp>/tdd/probe/log.py": (
        "print(\"elapsed_ticks=%d\" % ticks)\n"
        "exp = {\"rd8\": 1000000000}  # TICKFREQ 返回值断言\n"),
}
SELF_TEST_BAD = {
    "<tmp>/tdd/probe/bad.c": (
        "if (sys_semihost_elapsed() / (double)sys_semihost_tickfreq()\n"
        "        > timeout_s)  // 尾注释不得吃掉上一行\n"
        "        fail();\n"),
    "<tmp>/tdd/probe/bad.py": (
        "if elapsed_ticks / 1e9 >= 0.5:  # 尾注释不得吃掉这一行\n"
        "    fail(\"超时\")\n"),
}


def self_test():
    tmp = tempfile.mkdtemp(prefix="check-semihosting-timebase-")
    try:
        for rel, body in SELF_TEST_GOOD.items():
            p = os.path.join(tmp, rel[len(SELF_TEST_TMP_PREFIX):])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(body)
        bad_paths = []
        for rel, body in SELF_TEST_BAD.items():
            p = os.path.join(tmp, rel[len(SELF_TEST_TMP_PREFIX):])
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
        allow_rel = "tdd/probe/allowlisted.c"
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
    if not os.path.isdir(os.path.join(root, "tdd")):
        sys.stderr.write("check-semihosting-timebase: ERROR: %s 下没有 tdd/\n"
                         % root)
        return 2
    return check(root)


if __name__ == "__main__":
    raise SystemExit(main())
