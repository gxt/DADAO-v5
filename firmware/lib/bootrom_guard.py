#!/usr/bin/env python3
"""bootrom_guard.py -- chipyard 仿真器内嵌 BootROM 与 canonical 固件的一致性守卫.

背景（`ISS-429`）：chipyard 的 BootROM 在 **elaboration** 时被解码成常量数组
写进 `gen-collateral/TLROM.sv`（Tiny）或 `gen-collateral/SparseTLROM.sv`
（Vast），再由 Verilator 编进 `simulator-chipyard.harness-<Config>`。固件
（`bootrom_*.bin`）变更后若只重建 bootrom、不重跑 elab/Verilator，仿真器仍
**内嵌旧固件**：三平台跑批时 chipyard 用旧固件、QEMU/gem5 用新固件，于是
给出假红（`server207` 实测 `01-load-store` 37/235：chipyard 报点号、
qemu/gem5 报 `0xF1`）。

本模块把「内嵌镜像 == canonical `bootrom_*.bin`」做成**可执行判据**：

  1. 解析 `TLROM.sv` / `SparseTLROM.sv` 的 `_GEN` 常量数组。SV 的
     `'{a, b, …}` 把**第一个**元素放在**最高索引**，而 `_GEN[i]` 是地址
     `i*8` 处的 64 位小端字 ⇒ 镜像 = 反向遍历元素、每字 8 字节小端。
  2. 校验数组声明的长度与元素个数一致（缺一即 fail-closed，不猜布局）。
  3. 与 canonical 固件逐字节比较（md5 判据）。

**比较范围 = ROM 的有效窗口**（不是整张数组）。firtool 为稀疏 ROM 生成的
`_GEN` 在窗口外填的是**填充常数**（`SparseTLROM` 的默认值，实测
`0x0100044CFF3F054E`），而硬件在窗口外恒返回 0：

    assign auto_in_d_bits_data = auto_in_a_bits_address > 48'hFFFFFFFEFFFF &
                                 auto_in_a_bits_address < 48'hFFFFFFFFE048 ?
                                 _GEN[auto_in_a_bits_address[15:3]] : 64'h0;

⇒ 窗口外那些字**永远读不到**，把它们算进 md5 会让判据**结构性不可达**
（重建也不会变）。窗口从同一条 `assign auto_in_d_bits_data` 的地址上下界
解析（无上界 ⇒ 全长，如 Tiny 的 dense `TLROM`）；**解析不到这条赋值语句 ⇒
`GuardError`**（不猜）。判据三态：

  * **窗口内不等** ⇒ `ok=False`（真漂移：固件变了而仿真器没重建）；
  * **仅窗口外不等** ⇒ `ok=True` + `note`（结构性填充，忽略但打印差字节数）；
  * 窗口/长度不可判定 ⇒ `GuardError`（fail-closed）。

canonical 固件按配置名派生（`ConfigDefaultBootrom`）：

  * `*Tiny*` → `bootrom/tiny/bootrom_tiny.bin`
  * `*Vast*` → `bootrom/step5/bootrom_vast.bin`（`POWER_RTL_BODY=1` 的
    chipyard RTL 镜像，见 `tools/integ/cfx3/run_probe.py::bootrom`）

公开 API：

  verify(sim, bootrom=None, artifacts_root=None) -> dict
      返回 `{ok, config, sv, bootrom, md5_embedded, md5_bootrom, size,
      window_bytes, diff_in_window, diff_out_window, note, message}`；
      `md5_*` 是**有效窗口内**的 md5（判据口径）。**不抛异常、不静默**：
      任何一步不成立都体现在 `ok=False` 与 `message` 里（含两侧 md5 与路径），
      调用方据此 rc≠0 / 判 FAIL。

  embedded_image_of(sim) -> (bytes, Path)
  parse_embedded_image(sv) -> bytes
  rom_window(sv, size) -> (int, int)     有效窗口 [start, end)（字节偏移）

调用方（有意）：`tests/ee-tiny/run_inst_tiny.py`（跑批入口）与
`tools/testcases/lib/chipyard_engine.evaluate()`（各 tset/picolibc 驱动的
共用入口）。**只做观察**的 `chipyard_engine.run()` 不自动调用本模块——它
把原始观测交回调用方，需要守卫的调用方显式调 `verify()`。
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

__all__ = ["verify", "embedded_image_of", "parse_embedded_image",
           "rom_window", "config_of", "default_bootrom"]

# 仿真器文件名：`simulator-chipyard.harness-<Config>`
_SIM_PREFIX = "simulator-chipyard.harness-"
# 配置名 → (artifacts 相对路径)。匹配用**大小写敏感的子串**，不做模糊猜测。
CONFIG_BOOTROM = (
    ("Tiny", "bootrom/tiny/bootrom_tiny.bin"),
    ("Vast", "bootrom/step5/bootrom_vast.bin"),
)
# gen-collateral 里的 ROM 源（Tiny 用 BootROM、Vast 用 SparseBootROM）
SV_NAMES = ("TLROM.sv", "SparseTLROM.sv")

_ARRAY_RE = re.compile(
    r"wire\s*\[\s*(\d+)\s*:\s*0\s*\]\s*\[\s*63\s*:\s*0\s*\]\s*_GEN\s*=\s*"
    r"'\{([^}]*)\}\s*;", re.S)
_WORD_RE = re.compile(r"64'h([0-9A-Fa-f]+)")
# ROM 读数据赋值语句（窗口上下界都从它取；缺了就不猜）
_ASSIGN_RE = re.compile(r"assign\s+auto_in_d_bits_data\s*=\s*([^;]+);", re.S)
_BOUND_RE = re.compile(
    r"auto_in_a_bits_address\s*(>=|>|<=|<)\s*(?:48|64)?'h([0-9A-Fa-f]+)")

# (sv 路径, mtime_ns, size) -> 内嵌镜像；同批每个用例都会问一次，避免重复解析
_EMBEDDED_CACHE: dict = {}
# (sv 路径, mtime_ns, size, 镜像长度) -> ROM 有效窗口
_WINDOW_CACHE: dict = {}


class GuardError(Exception):
    """内嵌镜像不可判定（文件缺失 / 布局不认识 / 长度与声明不符）。"""


def _md5_bytes(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def parse_embedded_image(sv) -> bytes:
    """把 `TLROM.sv`/`SparseTLROM.sv` 的 `_GEN` 常量数组还原成 ROM 镜像字节.

    fail-closed：数组声明缺失/多于一处、元素个数 ≠ 声明长度、元素位宽超过
    64 位，都抛 `GuardError`（不猜布局、不按「能读多少读多少」）。
    """
    sv = Path(sv)
    try:
        text = sv.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise GuardError("读不到 %s: %s" % (sv, exc)) from exc
    matches = _ARRAY_RE.findall(text)
    if len(matches) != 1:
        raise GuardError("%s: 期望恰好一处 `_GEN` 常量数组，实得 %d 处"
                         % (sv, len(matches)))
    high, body = matches[0]
    count = int(high) + 1
    words = _WORD_RE.findall(body)
    if len(words) != count:
        raise GuardError("%s: 数组声明 %d 个元素，实际解析出 %d 个"
                         % (sv, count, len(words)))
    out = bytearray(count * 8)
    # `'{a, b, …}`：a 是最高索引（count-1）⇒ 反向遍历得到地址递增的镜像。
    for idx, word in enumerate(reversed(words)):
        value = int(word, 16)
        if value >> 64:
            raise GuardError("%s: 第 %d 个字面量 0x%s 超过 64 位，布局不认识"
                             % (sv, count - idx, word))
        out[idx * 8:(idx + 1) * 8] = value.to_bytes(8, "little")
    return bytes(out)


def rom_window(sv, size):
    """从 `assign auto_in_d_bits_data` 解析 ROM 的有效窗口 `[start, end)`（字节）。

    * 无上下界（dense ROM，如 Tiny 的 `TLROM`）⇒ `(0, size)`；
    * 有上界（稀疏 ROM，如 Vast 的 `SparseTLROM`）⇒ 按 `address >/>=` 与
      `address </<=` 换算成镜像偏移；窗口外硬件恒返回 0、永不读 ⇒ 不参与判据；
    * **找不到该赋值语句 / 窗口越界 / 上下界矛盾 ⇒ `GuardError`**（不猜）。
    """
    sv = Path(sv)
    try:
        st = sv.stat()
    except OSError as exc:
        raise GuardError("读不到 %s: %s" % (sv, exc)) from exc
    key = (str(sv), st.st_mtime_ns, st.st_size, size)
    cached = _WINDOW_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        text = sv.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise GuardError("读不到 %s: %s" % (sv, exc)) from exc
    m = _ASSIGN_RE.search(text)
    if m is None:
        raise GuardError("%s: 找不到 `assign auto_in_d_bits_data`，无法判定 "
                         "ROM 有效窗口（不猜）" % sv)
    lo = hi = None
    for op, literal in _BOUND_RE.findall(m.group(1)):
        value = int(literal, 16)
        if op in (">", ">="):
            lo = value + 1 if op == ">" else value      # base = 首字节地址
        else:
            hi = value if op == "<" else value + 1      # 末字节地址（开区间）
    if hi is None:
        start, end = 0, size            # dense ROM：整张数组都是有效数据
    else:
        start = 0                       # 镜像偏移 0 对应 base
        end = hi - (lo if lo is not None else 0)
    if end <= start or end > size:
        raise GuardError("%s: 解析出的 ROM 窗口 [%#x, %#x) 不在镜像长度 %d 内"
                         % (sv, start, end, size))
    _WINDOW_CACHE[key] = (start, end)
    return start, end


def config_of(sim) -> str:
    """从仿真器文件名取 `<Config>`（`simulator-chipyard.harness-<Config>`）。"""
    name = Path(sim).name
    if not name.startswith(_SIM_PREFIX):
        raise GuardError("%s: 文件名不是 `%s<Config>` 形状，无法判定配置"
                         % (sim, _SIM_PREFIX))
    return name[len(_SIM_PREFIX):]


def default_bootrom(config: str, artifacts_root) -> Path:
    """按配置名给出 canonical 固件路径（认不出配置 ⇒ `GuardError`）。"""
    for needle, rel in CONFIG_BOOTROM:
        if needle in config:
            return Path(artifacts_root) / rel
    raise GuardError("配置 %s 没有登记的 canonical 固件（已知：%s）"
                     % (config, ", ".join(n for n, _ in CONFIG_BOOTROM)))


def _gen_collateral(sim) -> Path:
    """仿真器同树的 `generated-src/chipyard.harness.TestHarness.<Config>/gen-collateral`."""
    sim = Path(sim)
    cfg = config_of(sim)
    return (sim.parent / "generated-src" /
            ("chipyard.harness.TestHarness.%s" % cfg) / "gen-collateral")


def embedded_image_of(sim):
    """返回 `(镜像字节, TLROM/SparseTLROM.sv 路径)`；找不到/不唯一 ⇒ `GuardError`."""
    sim = Path(sim)
    # 仿真器可能通过软链给出：按真实路径找同树生成物，找不到再退回原路径。
    dirs = []
    for d in (sim.parent, Path(sim).resolve().parent):
        if d not in dirs:
            dirs.append(d)
    found = []
    for d in dirs:
        coll = (d / "generated-src" /
                ("chipyard.harness.TestHarness.%s" % config_of(sim)) /
                "gen-collateral")
        for name in SV_NAMES:
            p = coll / name
            if p.is_file():
                found.append(p)
        if found:
            break
    if not found:
        raise GuardError(
            "%s: 找不到内嵌 ROM 源（期望 %s 下 %s）——仿真器与 generated-src "
            "必须成对存在" % (sim, _gen_collateral(sim),
                            "/".join(SV_NAMES)))
    if len(found) > 1:
        raise GuardError("%s: 同时存在 %s，无法判定用哪一个"
                         % (sim, ", ".join(str(p) for p in found)))
    sv = found[0]
    try:
        st = sv.stat()
        key = (str(sv), st.st_mtime_ns, st.st_size)
    except OSError as exc:
        raise GuardError("读不到 %s: %s" % (sv, exc)) from exc
    data = _EMBEDDED_CACHE.get(key)
    if data is None:
        data = parse_embedded_image(sv)
        _EMBEDDED_CACHE[key] = data
    return data, sv


def verify(sim, bootrom=None, artifacts_root=None) -> dict:
    """判定 `sim` 内嵌的 BootROM 是否等于 canonical 固件（按 ROM 有效窗口比较）.

    参数：
      sim             : `…/simulator-chipyard.harness-<Config>`
      bootrom         : 显式指定 canonical 固件（默认按配置名派生）
      artifacts_root  : 默认固件根（默认由 `tools/infra/paths.py` 解析）

    返回 dict：
      ok             : 窗口内逐字节相等
      config         : 从文件名取到的 `<Config>`
      sv             : 内嵌镜像来源（`TLROM.sv` / `SparseTLROM.sv`）
      bootrom        : canonical 固件路径
      md5_embedded   : **窗口内**内嵌字节的 md5（不可判定时为 None）
      md5_bootrom    : **窗口内** canonical 字节的 md5
      size           : 内嵌镜像字节数（整张数组）
      window_bytes   : 有效窗口字节数（[0, window)）
      diff_in_window : 窗口内不同字节数（0 = 通过）
      diff_out_window: 窗口外不同字节数（稀疏填充，仅统计、不参与判定）
      note           : 仅窗口外不等时的说明（结构性填充，调用方应打印）
      message        : 失败时的人读判词（含两侧 md5、窗口与路径）
    """
    rep = {"ok": False, "config": None, "sv": None, "bootrom": None,
           "md5_embedded": None, "md5_bootrom": None, "size": None,
           "window_bytes": None, "diff_in_window": None,
           "diff_out_window": None, "note": "", "message": ""}
    try:
        rep["config"] = config_of(sim)
    except GuardError as exc:
        rep["message"] = str(exc)
        return rep
    if artifacts_root is None and bootrom is None:
        import sys
        repo = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(repo / "tools" / "infra"))
        import paths  # noqa: E402  (tools/infra/paths.py：固件根的唯一真源)
        artifacts_root = paths.test_artifacts_dir()
    try:
        rep["bootrom"] = Path(bootrom) if bootrom else default_bootrom(
            rep["config"], artifacts_root)
        data, sv = embedded_image_of(sim)
        rep["size"] = len(data)
        start, end = rom_window(sv, len(data))
        ref = Path(rep["bootrom"]).read_bytes()
    except GuardError as exc:
        rep["message"] = str(exc)
        return rep
    except OSError as exc:
        rep["message"] = ("读不到 canonical 固件 %s: %s（先 `make build-bootrom`）"
                          % (rep["bootrom"], exc))
        return rep
    rep["sv"] = sv
    if len(ref) < end:
        rep["message"] = ("canonical 固件 %s 只有 %d B，短于 ROM 有效窗口 %#x；"
                          "镜像/固件不成对（先 `make build-bootrom`）"
                          % (rep["bootrom"], len(ref), end))
        return rep
    mine, theirs = data[start:end], ref[start:end]
    rep["window_bytes"] = end - start
    rep["md5_embedded"] = _md5_bytes(mine)
    rep["md5_bootrom"] = _md5_bytes(theirs)
    rep["diff_in_window"] = sum(1 for a, b in zip(mine, theirs) if a != b)
    tail_mine, tail_theirs = data[end:], ref[end:]
    rep["diff_out_window"] = sum(1 for a, b in zip(tail_mine, tail_theirs)
                                 if a != b)
    if rep["diff_in_window"]:
        rep["message"] = (
            "仿真器内嵌 BootROM 的**有效窗口内**与 canonical 固件不一致"
            "（ISS-429 真漂移）：\n"
            "  窗口 [0x0, %#x) = %d B（取自 SV 的 `auto_in_d_bits_data` 上界；"
            "窗口外硬件恒 0）\n"
            "  内嵌 %s  窗口内 md5=%s  与固件不同 %d B\n"
            "  固件 %s  窗口内 md5=%s\n"
            "  窗口外另有 %d B 差异（稀疏填充，硬件不读，不参与判定）\n"
            "  ⇒ 固件变更后未重跑 elab/Verilator。处置：`make verilog "
            "CONFIG=%s -j32` + `make CONFIG=%s -j32`（或同步主控机已验证"
            "的仿真器）"
            % (rep["window_bytes"], rep["window_bytes"],
               sv, rep["md5_embedded"], rep["diff_in_window"],
               rep["bootrom"], rep["md5_bootrom"], rep["diff_out_window"],
               rep["config"], rep["config"]))
        return rep
    if rep["diff_out_window"]:
        rep["note"] = ("窗口外 %d B 与 canonical 不同（稀疏填充 %#x，硬件不读该区，"
                       "已忽略）" % (rep["diff_out_window"],
                                   _fill_word(data, end)))
    rep["ok"] = True
    return rep


def _fill_word(data, offset):
    """窗口后的填充常数（供判词说明；取不到 ⇒ 0）。"""
    try:
        return int.from_bytes(data[offset:offset + 8], "little")
    except Exception:  # pragma: no cover - 纯展示用途
        return 0


def _main(argv=None):  # pragma: no cover - 手工排查用薄壳
    import argparse
    import json
    ap = argparse.ArgumentParser(description="chipyard 内嵌 BootROM 守卫（ISS-429）")
    ap.add_argument("--sim", required=True)
    ap.add_argument("--bootrom", default=None)
    args = ap.parse_args(argv)
    rep = verify(args.sim, args.bootrom)
    print(json.dumps({k: (str(v) if isinstance(v, Path) else v)
                      for k, v in rep.items()}, ensure_ascii=False, indent=1))
    return 0 if rep["ok"] else 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(_main())
