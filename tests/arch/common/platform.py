#!/usr/bin/env python3
"""`tests/arch/common/platform.py` — arch 载体适配接口（qemu / gem5 / chipyard）。

三个平台是同一 arch scope 的三种**承载**（`tests/arch/PLAN.md §1/§3`），不是三个
scope。本文件只定义统一入口与 fail-closed 约定：

  * `qemu`：已实现。`kind: driver` 调 scope 内驱动（`--only/--qemu/--work-dir/
    --signature-out`），`kind: asm` 转调既有 `tools/testcases/arch/run_m5_e2e.py`
    （迁移期保持门控不变）。
  * `gem5`：**已实现 driver 承载**（`m16-testcases-010`）。同一 scope 内驱动经
    `tools/testcases/parity/qemu_gem5_shim.py` 跑（`-machine kaiwu-vast`、
    `--profile vast`；shim 支持 `cache-model=on` → `--caches`，当前 ptw 载体不依赖
    cache）；`kind: asm` 仍未接，显式抛 `PlatformError`（不静默跳过）。
  * `chipyard`：**cfx4（`m16-chipyard-018`）、cfx34（`m16-chipyard-023`）、
    cfx15（`m16-testcases-013`）与 cfx32（`m16-testcases-014`）已接**：
    `kind: driver` 且本
    cfx 目录有 `check_<cfx>_rtl.py` 时调 RTL 承载（`--only/--sim/--work-dir/
    --signature-out`）；驱动返回 77 = `rtl-coverage.yaml` 里登记的 `gap`
    （记为 `GAP`，非 PASS、非 FAIL）。没有 RTL 承载的 cfx ⇒ `PlatformError`
    （fail-closed，不静默降级为「其余平台通过」）。

产物：每 case × 平台一份 `run.json`（进程命令、rc、日志路径、签名流路径）；
有签名流期望的 case 另有一份 `signature.bin`。
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path, PurePosixPath

BACKENDS = ("qemu", "gem5", "chipyard")

# fail-closed 开关：未实现的后端不得假绿。`--self-test` 会探测这两个开关，
# 若被改成 True 而实际没有载体，自检必须失败（证据脚本的注入点）。
# gem5 的 driver 承载由 `m16-testcases-010` 接入（qemu_gem5_shim）；asm 载体仍未接，
# 由 `_run_gem5` 显式抛 PlatformError。RTL 由 `m16-chipyard-018` 接入（cfx4）。
GEM5_IMPLEMENTED = True
CHIPYARD_IMPLEMENTED = True
GAP_RC = 77


class PlatformError(RuntimeError):
    """后端不可用/未实现；调用方据此记 SKIP 并非零退出。"""


def implemented(platform: str) -> bool:
    if platform == "qemu":
        return True
    if platform == "gem5":
        return GEM5_IMPLEMENTED
    if platform == "chipyard":
        return CHIPYARD_IMPLEMENTED
    raise PlatformError("未知载体 %r（允许 %s）" % (platform, list(BACKENDS)))


def ensure_implemented(platform: str) -> None:
    """未实现的后端在此**显式失败**；不返回、不回退。"""
    if platform == "qemu":
        return
    if platform == "gem5":
        if not GEM5_IMPLEMENTED:
            raise PlatformError(
                "gem5: Vast arch 载体未实现（缺 Vast FS 用例与 cfx 探针；"
                "m16-gem5-020 之后接入）。不得静默跳过或降级。")
        return
    if platform == "chipyard":
        if not CHIPYARD_IMPLEMENTED:
            raise PlatformError(
                "chipyard: Vast arch 载体未实现（RTL cfx4 PTW/TLB 由 "
                "m16-chipyard-018 接入；cfx5 只有阵列，由 m16-chipyard-016；"
                "cfx0/2/15/32/34 仍缺）。不得静默跳过或降级。")
        return
    raise PlatformError("未知载体 %r（允许 %s）" % (platform, list(BACKENDS)))


def self_test_fail_closed() -> list:
    """`--self-test` 用：后端接线与 fail-closed 探针。

    返回问题列表；空 = gem5 driver 承载已接、chipyard 仍以 `PlatformError` 拒绝。
    """
    problems = []
    if not implemented("gem5"):
        problems.append("gem5: GEM5_IMPLEMENTED=False，但 cfx4 driver 承载应由 "
                        "qemu_gem5_shim 提供（m16-testcases-010）")
    # chipyard：cfx4/cfx34 已接；没有 RTL 承载的 cfx 必须显式 PlatformError。
    if not implemented("chipyard"):
        problems.append("chipyard: CHIPYARD_IMPLEMENTED=False，但 cfx4 RTL 承载"
                        "应由 check_ptw_rtl.py 提供（m16-chipyard-018）")
    arch_root = str(Path(__file__).resolve().parents[1])
    ctx = type("Ctx", (), {"arch_root": arch_root})()
    for cid, cfx_dir in (("arch-ptw-002", "ptw"), ("arch-hart-001", "hart")):
        try:
            Path(_rtl_driver(ctx, {"id": cid, "cfx_dir": cfx_dir,
                                   "kind": "driver"}))
        except PlatformError as exc:
            problems.append("chipyard: %s 的 RTL 承载缺失（%s）"
                            % (cfx_dir, exc))
    try:
        _rtl_driver(ctx, {"id": "arch-none", "cfx_dir": "no_such_cfx",
                          "kind": "driver"})
    except PlatformError:
        pass
    except Exception as exc:  # 任何静默成功/其它异常都不是 fail-closed
        problems.append("chipyard: 缺 RTL 承载的 cfx 得到非 PlatformError 异常 "
                        "%s: %s" % (type(exc).__name__, exc))
    else:
        problems.append("chipyard: 缺 RTL 承载的 cfx 未 fail-closed（假绿）")
    return problems


def run(platform: str, cases, ctx):
    """跑一个平台的全部 case；返回结果列表。未实现后端抛 `PlatformError`。"""
    ensure_implemented(platform)
    if not cases:
        return []
    if platform == "qemu":
        return [_run_qemu(case, ctx) for case in cases]
    if platform == "gem5":
        _ensure_gem5_ready(ctx)
        return [_run_gem5(case, ctx) for case in cases]
    if platform == "chipyard":
        return [_run_chipyard(case, ctx) for case in cases]
    raise PlatformError("未知载体 %r" % platform)


def _ensure_gem5_ready(ctx) -> None:
    """gem5 承载前置（shim + gem5.opt + fs.py）；缺失时显式 fail-closed。"""
    for path, what in ((getattr(ctx, "gem5_shim", None), "qemu_gem5_shim.py"),
                       (getattr(ctx, "gem5", None), "gem5.opt"),
                       (getattr(ctx, "gem5_config", None), "configs/dadao/fs.py")):
        if path is None or not Path(path).is_file():
            raise PlatformError(
                "gem5: 缺件 %s = %r（driver 承载经 qemu_gem5_shim 跑；"
                "不得静默跳过或降级）" % (what, path))
    if not os.access(str(ctx.gem5), os.X_OK):
        raise PlatformError("gem5: gem5.opt 不可执行: %s" % ctx.gem5)


# ---------------------------------------------------------------------------
# 载体路径（qemu / gem5 共用）
# ---------------------------------------------------------------------------
def _carrier_path(ctx, case) -> Path:
    """`tests/arch.yaml` 的 `file` 相对 `tests/`：返回仓库内绝对路径。"""
    return Path(ctx.repo_root) / "tests" / case["file"]


def _expected_yaml(ctx, case) -> Path:
    # `common/` 下的跨 cfx 驱动由 `run_arch.load_index` 给出逻辑 cfx 目录
    # （`cfx_dir`）；缺省退回 `file` 的第二段（旧调用方）。
    cfx_dir = case.get("cfx_dir")
    if not cfx_dir:
        parts = PurePosixPath(case["file"]).parts
        cfx_dir = parts[1] if len(parts) > 1 else ""
    return Path(ctx.arch_root) / cfx_dir / "expected.yaml"


def _run_qemu(case, ctx) -> dict:
    if case.get("kind", "asm") == "driver":
        return _run_driver(case, ctx, "qemu", ctx.qemu)
    return _run_qemu_asm(case, ctx)


def _run_gem5(case, ctx) -> dict:
    """gem5 承载：同一 scope 内驱动经 qemu_gem5_shim（`-machine kaiwu-vast`）。"""
    if case.get("kind", "asm") != "driver":
        # 每个 cfx 的 gem5 asm 载体另行接入；这里显式失败，不静默漏跑。
        raise PlatformError(
            "gem5: kind=asm 载体未实现（cfx=%s case=%s）；driver 承载经 "
            "qemu_gem5_shim，asm 请另行接线。不得静默跳过或降级。"
            % (case.get("cfx"), case["id"]))
    return _run_driver(case, ctx, "gem5", ctx.gem5_shim,
                       _gem5_env(ctx, case["id"]))


def _gem5_env(ctx, case_id) -> dict:
    """shim 的环境（gem5.opt / fs.py / profile / 运行期目录）。"""
    return {
        "DADAO_TEST_PROFILE": "vast",
        "PARITY_GEM5": str(ctx.gem5),
        "PARITY_GEM5_CONFIG": str(ctx.gem5_config),
        "PARITY_GEM5_PROFILE": "vast",
        "PARITY_WORK_ROOT": str(Path(ctx.work) / case_id / "gem5" / "shim"),
    }


def _run_driver(case, ctx, platform, engine, extra_env=None) -> dict:
    """driver 型 case：调 scope 内驱动，产物与签名流按平台分目录。

    运行模式（m16-testcases-015）：只有**声明了多个允许模式**的 driver 才收
    `--mode`，这样既有单模式驱动（如 ptw 的 `check_tlb.py`）的命令行不变；
    单模式用例仍按 `hmon` 语义运行。

    env 载体（`m16-testcases-017`）另收三件，门槛 = **声明了 `cfx_access` 或
    多模式**（`m16-chipyard-023`：单模式的 `arch-time-002` 也要做权限准备）：
      * `--cfx-access <cfxha,...>`：`modes.yaml` 的 `cfx_access` 声明，驱动据此
        逐 cfx 传 `--defsym ENV_CFX_ACCESS_<cfxha>=1` 给环境做权限准备；
      * `--bootrom <path>`：本驱动用显式 BootROM（`run_arch --bootrom`），保证
        asm 与 driver 两条路径跑同一份固件；
      * `--cache-model on|off`。
    """
    case_dir = Path(ctx.work) / case["id"] / platform
    driver_dir = case_dir / "driver"
    case_dir.mkdir(parents=True, exist_ok=True)
    signature = case_dir / "signature.bin"
    cmd = [sys.executable, str(_carrier_path(ctx, case)),
           "--only", case["id"], "--qemu", str(engine),
           "--work-dir", str(driver_dir),
           "--signature-out", str(signature)]
    modes = case.get("modes") or ["hmon"]
    if len(modes) > 1:
        cmd += ["--mode", getattr(ctx, "mode", "hmon")]
    access = case.get("cfx_access") or []
    model = case.get("cache_model") or getattr(ctx, "cache_model", None)
    if access or len(modes) > 1 or case.get("cache_model"):
        if access:
            cmd += ["--cfx-access", ",".join(str(c) for c in access)]
        bootrom = getattr(ctx, "bootrom", None)
        if bootrom:
            cmd += ["--bootrom", str(bootrom)]
        if model:
            cmd += ["--cache-model", str(model)]
    return _finish(case, ctx, case_dir, cmd, signature,
                   "driver(%s): %s" % (platform, case["file"]),
                   platform=platform, extra_env=extra_env)


def _rtl_driver(ctx, case) -> Path:
    """cfx 目录内的 RTL 承载：`check_<cfx>_rtl.py`（缺 ⇒ 显式失败）。"""
    cfx_dir = case.get("cfx_dir") or ""
    driver = Path(ctx.arch_root) / cfx_dir / ("check_%s_rtl.py" % cfx_dir)
    if not cfx_dir or not driver.is_file():
        raise PlatformError(
            "chipyard: cfx=%r case=%s 没有 RTL 承载（缺 %s）；不得静默跳过或降级。"
            % (cfx_dir, case.get("id"), driver))
    return driver


def _run_chipyard(case, ctx) -> dict:
    """RTL 承载：同一 case id、同一签名流契约（`m16-chipyard-018`）。"""
    if case.get("kind", "asm") != "driver":
        raise PlatformError(
            "chipyard: kind=asm 载体未实现（case=%s）；cfx4 的 RTL 承载是 "
            "check_ptw_rtl.py（driver）。不得静默跳过或降级。" % case["id"])
    driver = _rtl_driver(ctx, case)
    sim = getattr(ctx, "chipyard_sim", None)
    if sim is None or not Path(sim).is_file():
        raise PlatformError("chipyard: 缺 RTL 仿真器 %r（--chipyard-sim 或 "
                            "chipyard Vast 构建）" % sim)
    case_dir = Path(ctx.work) / case["id"] / "chipyard"
    driver_dir = case_dir / "driver"
    case_dir.mkdir(parents=True, exist_ok=True)
    signature = case_dir / "signature.bin"
    cmd = [sys.executable, str(driver), "--only", case["id"],
           "--sim", str(Path(sim).resolve()),
           "--work-dir", str(driver_dir),
           "--signature-out", str(signature),
           "--timeout", str(ctx.timeout)]
    # 运行模式（与 qemu/gem5 同一门槛）：只有**声明了多个允许模式**的 driver 才收
    # `--mode`，单模式 RTL 承载的命令行因此不变。cfx4 的 RTL 承载收 `--mode` 但
    # 只出 hmon（`DIV-09` ⇒ smon/umon 记 GAP），见 `check_ptw_rtl.py`
    # （`m16-testcases-024`）。
    modes = case.get("modes") or ["hmon"]
    if len(modes) > 1:
        cmd += ["--mode", getattr(ctx, "mode", "hmon")]
    return _collect(case, ctx, case_dir, cmd, signature,
                    "rtl: %s" % driver.name, platform="chipyard")


def _run_qemu_asm(case, ctx) -> dict:
    mode = getattr(ctx, "mode", "hmon")
    if mode != "hmon":
        raise PlatformError(
            "qemu: kind=asm 载体尚未接运行模式环境（--mode %s，case=%s）；"
            "只有 kind=driver 且声明多模式的用例支持 --mode。不得静默按 hmon 跑。"
            % (mode, case["id"]))
    case_dir = Path(ctx.work) / case["id"] / "qemu"
    runner_dir = case_dir / "runner"
    case_dir.mkdir(parents=True, exist_ok=True)
    if not ctx.llvm_mc or not ctx.llvm_objcopy:
        raise PlatformError(
            "qemu asm 载体需要 llvm-mc/llvm-objcopy（--llvm-mc/--llvm-objcopy）")
    if not ctx.bootrom:
        raise PlatformError("qemu asm 载体需要 Vast step5 BootROM（--bootrom）")
    cfx_dir = _carrier_path(ctx, case).parent
    cmd = [sys.executable, str(ctx.m5_runner), "--only", PurePosixPath(
               case["file"]).stem,
           "--vectors-dir", str(cfx_dir),
           "--expected", str(cfx_dir / "expected.yaml"),
           "--work-dir", str(runner_dir),
           "--qemu", str(ctx.qemu),
           "--llvm-mc", str(ctx.llvm_mc),
           "--llvm-objcopy", str(ctx.llvm_objcopy),
           "--bootrom", str(ctx.bootrom)]
    signature = case_dir / "signature.bin"
    # asm 载体当前未登记签名流（umon 的判据是 exit code + console）；显式写
    # 0 槽空流，`run.json` 里记 signature_count=0，避免把 console 误当签名。
    signature.write_bytes(b"")
    return _finish(case, ctx, case_dir, cmd, signature,
                   "asm: %s" % case["file"], signature_count=0,
                   platform="qemu",
                   signature_note="asm 载体无签名流：判据 = exit code + console")


def _finish(case, ctx, case_dir, cmd, signature, note,
            signature_count=None, platform="qemu", extra_env=None,
            signature_note=None) -> dict:
    return _collect(case, ctx, case_dir, cmd, signature, note,
                    signature_count=signature_count, platform=platform,
                    extra_env=extra_env, signature_note=signature_note)


def _collect(case, ctx, case_dir, cmd, signature, note,
             signature_count=None, platform="qemu", extra_env=None,
             signature_note=None) -> dict:
    """跑一次载体并按 `expected.yaml`（+ 登记的逐槽差异）判签名流。"""
    log = case_dir / "run.log"
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    # The simulator runs in its own session so a per-case timeout cuts the
    # whole group; a bare subprocess.run() timeout used to leave the chipyard
    # binary alive after the gate moved on (m20-infra-018 measurement leaked
    # power-001/002 for 40+ minutes).
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, env=env,
                            start_new_session=True)
    try:
        output = proc.communicate(timeout=ctx.timeout)[0]
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        try:
            pgid = os.getpgid(proc.pid)
        except ProcessLookupError:
            pgid = None
        if pgid is not None:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(pgid, sig)
                except ProcessLookupError:
                    break
                try:
                    proc.communicate(timeout=5)
                    break
                except subprocess.TimeoutExpired:
                    continue
        rc, output = -2, b""
    log.write_bytes(output)
    result = {
        "case": case["id"],
        "platform": platform,
        "kind": case.get("kind", "asm"),
        "carrier": note,
        "command": cmd,
        "rc": rc,
        "log": str(log),
        "signature": str(signature),
        "signature_count": signature_count,
        # 有无「可断言的签名槽」：0 / None ⇒ 槽数无法断言（判据在载体 /
        # console），不得把空流当成已验证一致（`ISS-m20-005`）。
        "signature_applicable": bool(signature_count),
        "verdict": "PASS" if rc == 0 else "FAIL",
        "reason": "" if rc == 0 else "载体 rc=%d（见 run.log）" % rc,
    }
    if signature_note:
        result["signature_note"] = signature_note
    if rc == GAP_RC:
        # 已登记的 RTL 缺口（`rtl-coverage.yaml` 的 `gap`）：不是 PASS、不是
        # FAIL；`run_arch` 只在清单登记过时接受它。
        gap_reason = ""
        try:
            data = json.loads((Path(case_dir) / "driver" / "run.json").read_text(
                encoding="utf-8"))
            gap_reason = str(data.get("detail") or "")
        except (OSError, ValueError):
            pass
        result.update(verdict="GAP", reason=gap_reason or "登记的 RTL 缺口")
        if not signature.is_file():
            signature.write_bytes(b"")
        (case_dir / "run.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
    if signature_count is None:
        # driver：按 expected.yaml 的签名流期望解析并比对（RTL 另按登记差异判）。
        from . import signature as arch_sig

        want = arch_sig.load_expected_signature(_expected_yaml(ctx, case),
                                                case["id"])
        if want is None:
            # 未登记签名流期望（判据 = 载体 exit code / console）：槽数
            # **无法断言**。显式记录，不把「空流 == 空流」当成已验证一致，
            # 也不据此改判 PASS/FAIL（`ISS-m20-005` D 类边缘）。
            result["signature_count"] = None
            result["signature_applicable"] = False
            result["signature_note"] = (
                "expected.yaml 未登记签名流期望：槽数无法断言"
                "（判据 = 载体 exit code / console）")
            result["signature_bytes"] = (signature.stat().st_size
                                         if signature.is_file() else 0)
        else:
            # 预期槽数只来自期望文件（不从实测字节数反推）。
            result["signature_count"] = len(want)
            result["signature_applicable"] = True
            if rc == 0:
                try:
                    # 驱动 rc=0 却没产出签名流文件：显式判红，不靠未捕获异常。
                    if not signature.is_file():
                        raise arch_sig.SignatureError(
                            "缺文件 %s（驱动 rc=0 却未产出签名流）"
                            % signature)
                    got = arch_sig.parse(signature.read_bytes(), len(want))
                except (OSError, arch_sig.SignatureError) as exc:
                    result["verdict"] = "FAIL"
                    result["reason"] = "签名流: %s" % exc
                else:
                    try:
                        exceptions = {}
                        if platform == "chipyard":
                            exceptions = arch_sig.load_divergence_slots(
                                Path(ctx.arch_root)
                                / "expected-divergences.yaml",
                                case["id"], platform)
                    except ValueError as exc:
                        result["verdict"] = "FAIL"
                        result["reason"] = "差异登记: %s" % exc
                        exceptions = {}
                    problems = []
                    diverged = {}
                    for idx, (g, w) in enumerate(zip(got, want)):
                        if idx in exceptions:
                            div_id, declared = exceptions[idx]
                            if g is None:
                                problems.append("槽 %d 未写（登记差异 %s）"
                                                % (idx, div_id))
                            elif g != declared:
                                problems.append(
                                    "槽 %d 实测 %#x ≠ 登记差异 %s 的值 %#x"
                                    "（差异已变：或已修好，需更新/删除登记）"
                                    % (idx, g, div_id, declared))
                            else:
                                diverged[idx] = {"id": div_id, "value": g,
                                                 "spec": w}
                            continue
                        if g is None:
                            problems.append("槽 %d 未写（期望 0x%016x）" % (idx, w))
                        elif g != w:
                            problems.append("槽 %d 期望 0x%016x 实际 0x%016x"
                                            % (idx, w, g))
                    if problems:
                        result["verdict"] = "FAIL"
                        result["reason"] = "签名流: " + "; ".join(problems)
                    else:
                        result["signature_actual"] = got
                        if diverged:
                            result["diverged_slots"] = diverged
    (case_dir / "run.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
