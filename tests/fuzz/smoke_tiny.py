#!/usr/bin/env python3
"""冒烟：10 个固定布局镜像在 QEMU 上跑完并给出**可复现**退出码
（`m21-testcases-009` 验收 1）。

每个例子的镜像 = `manifest.py` 从种子派生的 prologue + 主体 + epilogue：
prologue 置寄存器/预填数据区，主体是 256 个安全槽，epilogue 写结果缓冲 +
`SYS_EXIT(例号哈希)`。本脚本验证的是**布局可执行**（不比对 ISA 语义）：

* 镜像字节 == 清单字流（`.dd.t32` 逐字对照，证明槽位/地址无偏移）；
* QEMU 退出码 == 清单里的 ``exit_code``，且**连跑 `--repeat` 次完全一致**；
* 全部通过才 rc=0（任一失败 rc=1，setup 缺失 rc=2）。

生成物（清单 / `.S` / `.elf` / `.raw` / QEMU 日志与 semihosting 输出）只落
``--workdir``（运行期证据目录）；`tests/fuzz/` 只留代码。

用法：
    python3 tests/fuzz/smoke_tiny.py --seed 21000 --count 10 \
        --workdir ../.work/evidence/<任务>/smoke/run1
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for extra in ("tools/infra", "tools/testcases/lib", "tools/chipyard",
              "tests/shared"):
    sys.path.insert(0, str(ROOT / extra))
sys.path.insert(0, str(HERE))

import inst_sweep  # noqa: E402
import layout  # noqa: E402
import manifest  # noqa: E402
import paths  # noqa: E402
import rules  # noqa: E402
import signature  # noqa: E402


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def packed(words: list[int]) -> bytes:
    return b"".join((w & 0xFFFF_FFFF).to_bytes(4, "big") for w in words)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=21_000)
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--workdir", required=True,
                    help="运行期证据目录（清单/镜像/日志都落这里）")
    ap.add_argument("--repeat", type=int, default=2,
                    help="每个例子连跑次数（验证退出码可复现）")
    ap.add_argument("--timeout", type=int, default=120, help="单次 QEMU 超时秒")
    ap.add_argument("--qemu", default=None)
    ap.add_argument("--bootrom", default=None)
    args = ap.parse_args(argv)
    if args.repeat < 1:
        ap.error("--repeat 必须 >= 1（至少跑一次才能判退出码）")

    work = Path(args.workdir).resolve()
    work.mkdir(parents=True, exist_ok=True)

    tb = paths.host_toolchain_bin()
    qemu = Path(args.qemu) if args.qemu else tb / "qemu-system-dadao"
    bootrom = (Path(args.bootrom) if args.bootrom
               else paths.test_artifacts_dir() / "bootrom" / "tiny" /
               "bootrom_tiny.bin")
    needed = [("llvm-mc", tb / "llvm-mc"), ("ld.lld", tb / "ld.lld"),
              ("llvm-objcopy", tb / "llvm-objcopy"),
              ("qemu", qemu), ("bootrom", bootrom)]
    for what, path in needed:
        if not Path(path).exists():
            print(f"smoke: ERROR: {what} 不存在: {path}", file=sys.stderr)
            return 2

    cat = rules.load()
    lay = layout.load(catalog=cat)
    manifest_data = manifest.build(cat, lay, args.seed, args.count)
    problems = manifest.verify(manifest_data, cat)
    if problems:
        for problem in problems:
            print(f"smoke: manifest: {problem}", file=sys.stderr)
        return 1
    manifest_path = manifest.write(manifest_data, work / "manifest.json")
    print(f"smoke: manifest {manifest_path}")
    print(f"smoke: layout entry={lay.entry:#x} body={lay.body_base:#x} "
          f"epilogue={lay.epilogue_base:#x} data={lay.data_base:#x}"
          f"..{lay.data_end:#x}")

    failures = 0
    for ex in manifest_data["examples"]:
        index = ex["index"]
        stem = f"ex{index:03d}"
        outdir = work / stem
        outdir.mkdir(parents=True, exist_ok=True)
        elf, raw = inst_sweep.assemble(ex["words"], outdir, stem, tb)

        # 镜像字节 == 清单字流（大端 `.dd.t32`）：证明槽序/地址无偏移。
        want = packed(ex["words"])
        got = raw.read_bytes()
        if got != want:
            print(f"smoke: [FAIL] {stem} 镜像字节与清单字流不符 "
                  f"（{len(got)} B vs {len(want)} B）", file=sys.stderr)
            failures += 1
            continue

        rcs = []
        blobs = []
        for run_no in range(args.repeat):
            rc, blob, _log = signature.capture(
                "qemu", image=elf, bootrom=bootrom,
                out=outdir / f"{stem}.r{run_no}.out",
                log=outdir / f"{stem}.r{run_no}.log",
                timeout=args.timeout, qemu=qemu)
            rcs.append(rc)
            blobs.append(blob)
        # 结果缓冲 = RESULT_REGS 个 8 B 槽（epilogue 用 SYS_WRITE 整段输出）。
        want_bytes = 8 * len(layout.RESULT_REGS)
        ok = (all(rc == ex["exit_code"] for rc in rcs)
              and all(len(blob) == want_bytes for blob in blobs)
              and len(set(blobs)) == 1)
        reproducible = len(set(rcs)) == 1
        tag = "PASS" if ok and reproducible else "FAIL"
        print(f"smoke: [{tag}] {stem} rc={rcs} expected={ex['exit_code']} "
              f"result={[len(b) for b in blobs]}B image={_sha256_file(raw)[:16]}")
        if not (ok and reproducible):
            failures += 1

    total = len(manifest_data["examples"])
    print(f"smoke: {total - failures}/{total} 镜像通过"
          f"（seed={args.seed} repeat={args.repeat}）")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
