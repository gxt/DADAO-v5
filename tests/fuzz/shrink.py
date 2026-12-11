#!/usr/bin/env python3
"""`swym 0` 槽替换 + 标准 delta-debugging 收缩（`m21-testcases-009`）。

收缩语义（调研 §5.2）：把第 *i* 条指令**替换为 `swym 0`**（不是删除）——
所有后续槽地址不变、绝对数据地址不变、分支相对位移不变，因此无需重链接。

判据由调用方注入：``still_fails(candidate_words) -> bool``，典型实现 =
「同一个镜像跑两方 producer，逐指令 trace 仍发散」。本模块只做搜索，不读
trace、不碰 QEMU/IDL。

算法 = 标准 ddmin（Zeller）：块粒度从 2 起、**自后向前**尝试删除块；删得掉
就降低粒度，删不掉就提高粒度，直到单条粒度仍删不掉 ⇒ 结果 1-minimal
（每条保留槽单独换成 `swym 0` 都会让判据消失）。

对外提供：``shrink`` / ``materialize`` / ``ShrinkResult``。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Sequence


@dataclass(frozen=True)
class ShrinkResult:
    original: int               # 原始槽数
    final: int                  # 保留的活槽数
    kept: tuple[int, ...]       # 保留槽号（原坐标，升序）
    removed: tuple[int, ...]    # 被替换为 nop 的槽号（原坐标）
    calls: int                  # 判据调用次数（= 重跑次数）
    one_minimal: bool           # 每条保留槽单独换 nop 都会让判据消失

    def report(self) -> str:
        return (f"shrink: {self.original} -> {self.final} 槽；"
                f"kept={list(self.kept)} removed={len(self.removed)} "
                f"calls={self.calls} 1-minimal={self.one_minimal}")


def materialize(body: Sequence[int], kept: Iterable[int], nop: int) -> list[int]:
    """把 ``kept`` 之外的槽全部替换为 ``nop``，长度与地址不变。"""
    out = [nop] * len(body)
    for index in kept:
        if not 0 <= index < len(body):
            raise IndexError(f"slot {index} 越界（0..{len(body) - 1}）")
        out[index] = int(body[index])
    return out


def _chunks(items: Sequence[int], count: int) -> list[tuple[int, ...]]:
    """把有序序列切成尽可能均匀的 ``count`` 块（保持顺序）。"""
    count = max(1, min(count, len(items)))
    size, rest = divmod(len(items), count)
    out = []
    start = 0
    for i in range(count):
        end = start + size + (1 if i < rest else 0)
        out.append(tuple(items[start:end]))
        start = end
    return out


def shrink(body: Sequence[int], still_fails: Callable[[list[int]], bool],
           nop: int) -> ShrinkResult:
    """把 ``body`` 中「与判据相关」的槽缩到 1-minimal。

    ``still_fails`` 收到的是**完整长度的候选字流**（非保留槽已是 ``nop``）。
    调用方必须保证初始程序真的触发判据，否则抛 ``ValueError``（fail-closed：
    不能把「没复现」误当成「已缩到最小」）。
    """
    body = list(body)
    if not body:
        raise ValueError("空程序无法收缩")
    live: tuple[int, ...] = tuple(range(len(body)))
    calls = 0

    def fails(candidate: tuple[int, ...]) -> bool:
        nonlocal calls
        calls += 1
        return bool(still_fails(materialize(body, candidate, nop)))

    if not fails(live):
        raise ValueError("初始程序不满足判据（无可收缩的发散）")

    granularity = 2
    while len(live) >= 2:
        chunks = _chunks(live, granularity)
        reduced = False
        # 自后向前：先尝试删掉尾部块（收缩报告里「最小槽」应尽量靠前保留）。
        for index in range(len(chunks) - 1, -1, -1):
            candidate = tuple(
                slot for ci, chunk in enumerate(chunks) if ci != index
                for slot in chunk)
            if fails(candidate):
                live = candidate
                granularity = max(granularity - 1, 2)
                reduced = True
                break
        if reduced:
            continue
        if len(chunks) >= len(live):
            break
        granularity = min(2 * len(chunks), len(live))

    # 1-minimal 复核（ddmin 的理论性质；这里实测，不假定）。
    one_minimal = True
    for index in live:
        rest = tuple(slot for slot in live if slot != index)
        if fails(rest):
            one_minimal = False
            break

    live_set = set(live)
    return ShrinkResult(
        original=len(body), final=len(live), kept=live,
        removed=tuple(i for i in range(len(body)) if i not in live_set),
        calls=calls, one_minimal=one_minimal)
