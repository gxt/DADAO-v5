#!/usr/bin/env python3
"""check-comment-code-equiv: code tokens must not change when comments are cleaned.

Compares a component's patch files against a base commit, line by line, after
stripping comments.  A change is allowed only when the code portion is identical
(comments/whitespace may differ).  Kconfig ``help`` text is exempt by design.
"""
from __future__ import annotations
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True,
                          text=True, capture_output=True).stdout


def strip_code(text: str, target: str, state: bool) -> tuple[str, bool]:
    """Return (code-without-comments, in_block_comment)."""
    if target.endswith((".S", ".s")):
        i = text.find("@@")
        if i >= 0:
            text = text[:i]
    if target.endswith(("Kconfig", "Kconfig.debug", "Makefile")) or target.endswith((".sh", ".py")) \
            or target.split("/")[-1] in (".config", "defconfig"):
        if text.lstrip().startswith("#"):
            return "", state
    out = []
    i = 0
    n = len(text)
    in_block = state
    while i < n:
        if in_block:
            end = text.find("*/", i)
            if end < 0:
                return "".join(out), True
            i = end + 2
            in_block = False
            continue
        if text.startswith("/*", i):
            in_block = True
            i += 2
            continue
        if text.startswith("//", i):
            break
        out.append(text[i])
        i += 1
    return "".join(out), in_block


def patch_target(lines: list[str]) -> str:
    for line in lines:
        if line.startswith("+++ b/"):
            return line[6:]
    return ""


def help_exempt(target: str, body: str) -> bool:
    return target.endswith(("Kconfig", "Kconfig.debug")) and bool(body) and body[0] in " \t" \
        and not body.lstrip().startswith(("#", "//", "/*", "*"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--component", default="linux")
    ap.add_argument("--base", default="master")
    args = ap.parse_args()

    patch_root = Path("components") / args.component / "patches"
    files = [p for p in git("diff", "--name-only", args.base, "--", str(patch_root)).splitlines()
             if p.endswith(".patch")]
    pairs = noncomment = 0
    details: list[str] = []
    for rel in files:
        try:
            base_text = git("show", f"{args.base}:{rel}")
        except subprocess.CalledProcessError:
            continue
        cur_text = (ROOT / rel).read_text(encoding="utf-8", errors="replace")
        if base_text == cur_text:
            continue
        b = base_text.splitlines()
        c = cur_text.splitlines()
        target = patch_target(c)
        if len(b) != len(c):
            noncomment += 1
            details.append(f"{rel}: line count changed {len(b)} -> {len(c)}")
            continue
        bstate = cstate = False
        for i, (x, y) in enumerate(zip(b, c), 1):
            if x == y:
                # keep comment state in sync
                if x.startswith("+"):
                    _, bstate = strip_code(x[1:], target, bstate)
                    cstate = bstate
                continue
            if x.startswith("index ") and y.startswith("index "):
                continue
            if not (x.startswith("+") and y.startswith("+")):
                noncomment += 1
                details.append(f"{rel}:{i}: non-'+' change")
                continue
            if help_exempt(target, x[1:]) and help_exempt(target, y[1:]):
                continue
            bx, bstate = strip_code(x[1:], target, bstate)
            cy, cstate = strip_code(y[1:], target, cstate)
            pairs += 1
            if re.sub(r"\s+", "", bx) != re.sub(r"\s+", "", cy):
                noncomment += 1
                details.append(f"{rel}:{i}: code differs: {bx.strip()!r} != {cy.strip()!r}")
    print(f"changed_patch_files={len(files)} changed_line_pairs={pairs} non_comment_diffs={noncomment}")
    for x in details[:20]:
        print("  " + x)
    return 1 if noncomment else 0


if __name__ == "__main__":
    raise SystemExit(main())
