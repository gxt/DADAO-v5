#!/usr/bin/env python3
"""`tdd/arch/common/platform.py` — arch 载体适配接口（qemu / gem5 / chipyard）。

三个平台是同一 arch scope 的三种**承载**（`tdd/arch/PLAN.md`），不是三个
scope。本文件只定义统一入口与 fail-closed 约定：

  * `qemu`：已实现。`kind: driver` 调 scope 内驱动（`--only/--qemu/--work-dir/
    --signature-out`），`kind: asm` 转调既有 `tdd/tools/arch/run_m5_e2e.py`
    （迁移期保持门控不变）。
  * `gem5`：**已实现 driver 承载**。同一 scope 内驱动经
    `tdd/tools/parity/qemu_gem5_shim.py` 跑（`-machine kaiwu-vast`、
    `--profile vast`；shim 支持 `cache-model=on` → `--caches`，当前 ptw 载体不依赖
    cache）；`kind: asm` 仍未接，显式抛 `PlatformError`（不静默跳过）。
  * `chipyard`：**cfx4/cfx62/cfx15/cfx32 已接**：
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
import re
import shutil
import sys
import time
from pathlib import Path, PurePosixPath

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tdd.tools import run_group             # noqa: E402

BACKENDS = ("qemu", "gem5", "chipyard")

# fail-closed 开关：未实现的后端不得假绿。`--self-test` 会探测这两个开关，
# 若被改成 True 而实际没有载体，自检必须失败（证据脚本的注入点）。
# gem5 的 driver 承载接入（qemu_gem5_shim）；asm 载体仍未接，
# 由 `_run_gem5` 显式抛 PlatformError。RTL 接入（cfx4）。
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
                "尚未接入）。不得静默跳过或降级。")
        return
    if platform == "chipyard":
        if not CHIPYARD_IMPLEMENTED:
            raise PlatformError(
                "chipyard: Vast arch 载体未实现（RTL cfx4 PTW/TLB 由 "
                "cfx4 PTW/TLB 已接入；cfx5 只有阵列；"
                "cfx0/2 仍缺）。不得静默跳过或降级。")
        return
    raise PlatformError("未知载体 %r（允许 %s）" % (platform, list(BACKENDS)))


def self_test_fail_closed() -> list:
    """`--self-test` 用：后端接线与 fail-closed 探针。

    返回问题列表；空 = gem5 driver 承载已接、chipyard 仍以 `PlatformError` 拒绝。
    """
    problems = []
    if not implemented("gem5"):
        problems.append("gem5: GEM5_IMPLEMENTED=False，但 cfx4 driver 承载应由 "
                        "qemu_gem5_shim 提供")
    # chipyard：cfx4/cfx62 已接；没有 RTL 承载的 cfx 必须显式 PlatformError。
    if not implemented("chipyard"):
        problems.append("chipyard: CHIPYARD_IMPLEMENTED=False，但 cfx4 RTL 承载"
                        "应由 check_ptw_rtl.py 提供")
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


def _case_runner(platform: str):
    if platform == "qemu":
        return _run_qemu
    if platform == "gem5":
        return _run_gem5
    if platform == "chipyard":
        return _run_chipyard
    raise PlatformError("未知载体 %r（允许 %s）" % (platform, list(BACKENDS)))


def _not_carried_result(platform: str, case, exc) -> dict:
    """`kind=asm` 在 gem5/chipyard 未接线：该 case 记 GAP，不中止整平台。

    此前平台级 `PlatformError` 在首个 asm 处中止，35 个 driver
    用例被连带漏跑。这里只把「asm 载体未接」降级为**该例**的 not-carried GAP
    （`candidate divergence`：是否长期不适用由用户裁定，不写
    `expected-divergences.yaml`）；其它 `PlatformError`（缺 RTL 承载/缺仿真器）
    仍整平台 fail-closed。
    """
    return {
        "case": case["id"],
        "platform": platform,
        "kind": case.get("kind", "asm"),
        "carrier": "platform: %s" % platform,
        "command": [],
        "rc": None,
        "log": "",
        "signature": "",
        "signature_count": None,
        "signature_applicable": False,
        "verdict": "GAP",
        "not_carried": True,
        "reason": "平台未接线（候选 divergence，待用户认可）: %s" % exc,
    }


def run(platform: str, cases, ctx):
    """跑一个平台的全部 case；返回结果列表。未实现后端抛 `PlatformError`。

    **逐 case 隔离**：`kind=asm` 在 gem5/chipyard 未接线时只把
    该例记 `GAP`（`not_carried`），继续跑其余用例；不得整平台中止。整平台级
    前置（gem5 shim/二进制）仍在循环前检查，缺失即 fail-closed。
    """
    ensure_implemented(platform)
    if not cases:
        return []
    if platform == "gem5":
        _ensure_gem5_ready(ctx)
    if platform == "chipyard":
        _ensure_chipyard_ready(ctx)
    runner = _case_runner(platform)
    results = []
    for case in cases:
        try:
            results.append(runner(case, ctx))
        except PlatformError as exc:
            if platform in ("gem5", "chipyard") and \
                    case.get("kind", "asm") == "asm":
                results.append(_not_carried_result(platform, case, exc))
            else:
                raise
    return results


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


def _ensure_chipyard_ready(ctx) -> None:
    """chipyard 承载前置：仿真器内嵌 BootROM == canonical 固件（`ISS-429`）。

    在**逐 case 循环前只跑一次**（`bootrom_guard` 自带解析缓存，廉价），
    校验 `gen-collateral/TLROM.sv`（Tiny）/`SparseTLROM.sv`（Vast）的有效窗口
    镜像与 canonical 固件逐字节相等。不等即 fail-closed（不得静默按旧固件跑成
    假红/假绿）。

    canonical 固件必须由 `bootrom_guard.default_bootrom` 按配置名派生
    （Vast → `bootrom/step5/bootrom_vast.bin`），**不得**用 `ctx.bootrom`：
    后者是 `run_arch.py` 默认的 `bootrom/step5/bootrom_step5.bin`，属 QEMU/gem5
    侧镜像，md5 与 chipyard RTL 内嵌镜像不同。
    """
    lib = Path(__file__).resolve().parents[3] / "firmware" / "lib"
    if str(lib) not in sys.path:
        sys.path.insert(0, str(lib))
    import bootrom_guard  # noqa: E402  (firmware/lib/bootrom_guard.py)

    sim = getattr(ctx, "chipyard_sim", None)
    if sim is None or not Path(sim).is_file():
        raise PlatformError("chipyard: 缺 RTL 仿真器 %r（--chipyard-sim 或 "
                            "chipyard Vast 构建）" % sim)
    # bootrom=None ⇒ verify() 内部按 default_bootrom(config, artifacts_root) 派生；
    # 显式不用 ctx.bootrom（见 docstring）。
    rep = bootrom_guard.verify(sim)
    if not rep["ok"]:
        raise PlatformError(
            "chipyard: BootROM 一致性校验失败（配置 %s，仿真器 %s）：\n%s\n"
            "  ⇒ 节点请重新 `sdd/flow/sync_node_artifacts.sh <host>` 同步"
            "主控机已验证的仿真器（含成对 generated-src/.../gen-collateral）；"
            "不为跑批装 JDK、不自建/不 elab sim。"
            % (rep["config"], sim, rep["message"]))
    print("  chipyard bootrom guard OK（%s 窗口 [0, %#x) 内 md5 %s == %s）%s"
          % (rep["config"], rep["window_bytes"], rep["md5_embedded"],
             rep["bootrom"], ("；" + rep["note"]) if rep["note"] else ""))


# ---------------------------------------------------------------------------
# 载体路径（qemu / gem5 共用）
# ---------------------------------------------------------------------------
def _carrier_path(ctx, case) -> Path:
    """`tdd/arch.yaml` 的 `file` 相对 `tdd/`：返回仓库内绝对路径。"""
    return Path(ctx.repo_root) / "tdd" / case["file"]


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

    运行模式：只有**声明了多个允许模式**的 driver 才收
    `--mode`，这样既有单模式驱动（如 ptw 的 `check_tlb.py`）的命令行不变；
    单模式用例仍按 `hmon` 语义运行。

    env 载体另收两件，门槛 = **声明了 `cfx_access` 或
    多模式**（单模式的 `arch-time-002` 也要做权限准备）：
      * `--cfx-access <cfxha,...>`：`modes.yaml` 的 `cfx_access` 声明，驱动据此
        逐 cfx 传 `--defsym ENV_CFX_ACCESS_<cfxha>=1` 给环境做权限准备；
      * `--bootrom <path>`：本驱动用显式 BootROM（`run_arch --bootrom`），保证
        asm 与 driver 两条路径跑同一份固件。
    `--cache-model on|off` 总是透传：取值 = 用例 `cache_model` 覆盖，否则 ctx
    的全局 `--cache-model`（与报告打印一致）。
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
    if access or len(modes) > 1 or case.get("cache_model"):
        if access:
            cmd += ["--cfx-access", ",".join(str(c) for c in access)]
        bootrom = getattr(ctx, "bootrom", None)
        if bootrom:
            cmd += ["--bootrom", str(bootrom)]
    model = case.get("cache_model") or getattr(ctx, "cache_model", None)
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


def _chipyard_short_stream(result) -> bool:
    """chipyard 进程 rc==0 且签名流空/短（`< 期望槽数 × 8`）⇒ True。

    只用于**并发偶发空/短流**的有界重试（兜底）：
    `rc != 0`（含超时 -2）、无期望槽数、签名文件缺失、长流/槽值不符均不重试
    （后两者由既有判红路径处置）。
    """
    if result.get("rc") != 0 or not result.get("signature_count"):
        return False
    path = Path(result["signature"])
    if not path.is_file():
        return False
    from . import signature as arch_sig

    return arch_sig.is_short_or_empty(path.read_bytes(),
                                      result["signature_count"])


def _run_chipyard(case, ctx) -> dict:
    """RTL 承载：同一 case id、同一签名流契约。

    并发下 chipyard 偶发 rc==0 + 0/短签名流（根因由
     修）：这里只对该已知形态做至多 `SIG_RETRY_LIMIT` 次
    重试，每次尝试落独立 `attempt_N/`（`run.log` + `signature.bin`），采用
    的那次再落回 `case_dir` 规范路径。
    """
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
    case_dir.mkdir(parents=True, exist_ok=True)
    for stale in case_dir.glob("attempt_*"):
        shutil.rmtree(stale, ignore_errors=True)
    from . import signature as arch_sig

    attempts = []
    result = None
    for idx in range(arch_sig.SIG_RETRY_LIMIT + 1):
        attempt_dir = case_dir / ("attempt_%d" % idx)
        attempt_dir.mkdir(parents=True, exist_ok=True)
        signature = attempt_dir / "signature.bin"
        cmd = [sys.executable, str(driver), "--only", case["id"],
               "--sim", str(Path(sim).resolve()),
               "--work-dir", str(attempt_dir / "driver"),
               "--signature-out", str(signature),
               "--timeout", str(max(1, int(_inner_timeout(ctx.timeout))))]
        # 运行模式（与 qemu/gem5 同一门槛）：只有**声明了多个允许模式**的 driver 才收
        # `--mode`，单模式 RTL 承载的命令行因此不变。cfx4 的 RTL 承载收 `--mode` 但
        # 只出 hmon（`DIV-09` ⇒ smon/umon 记 GAP），见 `check_ptw_rtl.py`
        modes = case.get("modes") or ["hmon"]
        if len(modes) > 1:
            cmd += ["--mode", getattr(ctx, "mode", "hmon")]
        result = _collect(case, ctx, attempt_dir, cmd, signature,
                          "rtl: %s" % driver.name, platform="chipyard")
        attempts.append({
            "attempt": idx, "rc": result["rc"],
            "bytes": signature.stat().st_size if signature.is_file() else 0})
        if idx < arch_sig.SIG_RETRY_LIMIT and _chipyard_short_stream(result):
            continue
        break
    adopted = case_dir / ("attempt_%d" % (len(attempts) - 1))
    for name in ("run.log", "signature.bin"):
        src = adopted / name
        dst = case_dir / name
        if src.is_file():
            shutil.copyfile(src, dst)
        else:
            dst.unlink(missing_ok=True)
    result["log"] = str(case_dir / "run.log")
    result["signature"] = str(case_dir / "signature.bin")
    result["retry_count"] = len(attempts) - 1
    result["retry_bytes"] = [a["bytes"] for a in attempts]
    if len(attempts) > 1:
        if result.get("verdict") == "PASS":
            outcome = "命中第 %d 次" % (len(attempts) - 1)
        elif _chipyard_short_stream(result):
            outcome = "%d 次仍空/短" % len(attempts)
        else:
            outcome = "第 %d 次非空但判定 %s" % (len(attempts) - 1,
                                                result.get("verdict"))
        print("  重试 %-22s chipyard retry_count=%d 各次字节=%s %s"
              % (case["id"], len(attempts) - 1,
                 [a["bytes"] for a in attempts], outcome))
    (case_dir / "run.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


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


def _driver_slots(case_dir, not_before=None):
    """读 driver 承载的 `run_*.json`：返回 `(raw signature_slots, problems)`。

    RTL 承载在 **normalized** `signature.bin` 之外还把 raw 逐槽与 failures 写进
    `driver/run_<id>_<mode>.json`（即使 rc != 0 也写），平台判分层据此在 raw
    域套用 `expected-divergences.yaml` 的登记值。

    **只认本次调用的产物**：`not_before` 是 `Popen` 前的 `time.time()`，旧一轮
    残留的 `run_*.json` 不得参与判分（否则超时被杀也会被旧记录改判 PASS，
    复核 F1）。缺件/格式不符/无本次产物 ⇒ `(None, [])`，由调用方按原
    路径判红（不静默当成已命中）。
    """
    driver_dir = Path(case_dir) / "driver"
    files = sorted(driver_dir.glob("run_*.json")) if driver_dir.is_dir() else []
    if not_before is not None:
        fresh = []
        for path in files:
            try:
                if path.stat().st_mtime >= not_before:
                    fresh.append(path)
            except OSError:
                continue
        files = fresh
    if len(files) != 1:
        return None, []
    try:
        data = json.loads(files[0].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, []
    raw = data.get("signature_slots")
    return (raw if isinstance(raw, list) else None,
            [str(p) for p in (data.get("problems") or [])])


def _registered_slots_check(raw, problems, exceptions, rc):
    """登记差异按登记值判：返回 `(ok, hit, fail_lines)`。

    * 每个登记槽的 raw 值必须等于登记值；不等 ⇒ fail（差异已变，需删登记）。
    * `rc != 0` 时载体的 failures 必须**全部**落在已命中的登记槽上；出现任一条
      未登记/非槽 failure ⇒ `ok=False`（未登记差异不得被白名单放过）。
    """
    hit = {}
    fail = []
    for idx, (div_id, declared) in sorted(exceptions.items()):
        act = raw[idx] if idx < len(raw) else None
        if act is None:
            fail.append("槽 %d 未写（登记差异 %s）" % (idx, div_id))
        elif act != declared:
            fail.append(
                "槽 %d 实测 %#x ≠ 登记差异 %s 的值 %#x"
                "（差异已变：或已修好，需更新/删除登记）"
                % (idx, act, div_id, declared))
        else:
            hit[idx] = {"id": div_id, "value": act}
    ok = not fail
    if rc != 0:
        if not problems:
            # 载体判红却没有任何 failure 记录 ⇒ 不可能是「已登记差异」。
            ok = False
        for problem in problems:
            m = re.match(r"slot (\d+) ", problem)
            if not m or int(m.group(1)) not in hit:
                ok = False
    return ok, hit, fail


def _inner_timeout(outer: float) -> float:
    """Driver-side simulator deadline, strictly shorter than the outer one.

    The outer ``run_group`` deadline then only fires when the driver itself is
    stuck; a normal inner timeout lets the driver report FAIL and clean its own
    simulator tree before the outer kill.
    """
    outer = float(outer)
    return max(1.0, outer - max(1.0, min(10.0, outer * 0.2)))


def _collect(case, ctx, case_dir, cmd, signature, note,
             signature_count=None, platform="qemu", extra_env=None,
             signature_note=None) -> dict:
    """跑一次载体并按 `expected.yaml`（+ 登记的逐槽差异）判签名流。"""
    log = case_dir / "run.log"
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    env["DADAO_ARCH_TIMEOUT"] = str(max(1, int(_inner_timeout(ctx.timeout))))
    # The simulator runs in its own session so a per-case timeout cuts the
    # whole group (ISS-465). The mechanism -- setsid, SIGTERM ->
    # kill-after -> SIGKILL, `/proc` survivor re-scan -- lives in
    # `tdd/tools/run_group.py`; a bare subprocess.run() timeout used to
    # leave the chipyard binary alive after the gate moved on
    # measurement leaked power-001/002 for 40+ minutes).
    t0 = time.time()   # 本次调用的起点；承载 `run_*.json` 必须晚于它（复核 F1）
    res = run_group.run(cmd, timeout=ctx.timeout, log=log, env=env)
    rc = res.rc
    if res.survivors:
        print("platform: LEAK leftover pid(s) %s after %s"
              % (res.survivors, cmd[0]), file=sys.stderr)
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
        # console），不得把空流当成已验证一致。
        "signature_applicable": bool(signature_count),
        "verdict": "PASS" if rc == 0 else "FAIL",
        "reason": "" if rc == 0 else "载体 rc=%d（见 run.log）" % rc,
        "survivors": res.survivors,
    }
    if signature_note:
        result["signature_note"] = signature_note
    if rc == GAP_RC and not res.survivors:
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
            # 也不据此改判 PASS/FAIL（D 类边缘）。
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
            exceptions = {}
            wl_failed = False
            if platform == "chipyard":
                try:
                    exceptions = arch_sig.load_divergence_slots(
                        Path(ctx.arch_root) / "expected-divergences.yaml",
                        case["id"], platform)
                except ValueError as exc:
                    result["verdict"] = "FAIL"
                    result["reason"] = "差异登记: %s" % exc
                    wl_failed = True
            raw, raw_problems = ((None, []) if platform != "chipyard"
                                 else _driver_slots(case_dir, t0))
            normalized = bool(want) and all(v == 1 for v in want)
            if exceptions and raw is not None:
                ok, hit, fail = _registered_slots_check(
                    raw, raw_problems, exceptions, rc)
                if hit:
                    print("  白名单命中 %-22s %s（raw 层按登记值判）"
                          % (case["id"], ", ".join(
                              "%s@槽%d" % (v["id"], i)
                              for i, v in sorted(hit.items()))))
                if fail:
                    result["verdict"] = "FAIL"
                    result["reason"] = "签名流: " + "; ".join(fail)
                    wl_failed = True
                elif rc == 1 and ok:
                    # 载体**自判**红（rc=1）且失败全部是已登记的 raw 差异：
                    # 该 case 按登记值改判 PASS，并写归一化签名流供多平台逐槽
                    # 比较。rc=-2（超时被杀）/rc=2（setup）等一律不改判
                    # （复核 F1：非槽失败必须红）。
                    result.update(verdict="PASS", reason="",
                                  signature_actual=raw,
                                  diverged_slots=hit)
                    signature.write_bytes(b"".join(
                        (1).to_bytes(8, "big") for _ in want))
            if rc == 0 and not wl_failed:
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
                    problems = []
                    diverged = {}
                    # 归一化签名（每槽 1 = 该槽已过**本平台** oracle，
                    # 见 hart/check_hart_rtl.py）：登记差异已在 raw 域按登记
                    # 值判过，这里只要求归一化槽 == 期望（1）；不能再拿 raw
                    # 登记值（如 DIV-17 的 0x3f）去比归一化流，否则误报。
                    for idx, (g, w) in enumerate(zip(got, want)):
                        if idx in exceptions and not normalized:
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
                        elif idx in exceptions:
                            div_id, declared = exceptions[idx]
                            diverged[idx] = {"id": div_id, "value": g,
                                             "spec": w, "declared_raw": declared,
                                             "normalized": True}
                    if problems:
                        result["verdict"] = "FAIL"
                        result["reason"] = "签名流: " + "; ".join(problems)
                    else:
                        result["signature_actual"] = got
                        if diverged:
                            result["diverged_slots"] = diverged
            if exceptions and result["verdict"] != "PASS" and not wl_failed \
                    and rc != 0:
                print("  白名单未命中 %-22s 登记 %s 未覆盖载体失败"
                      % (case["id"], ", ".join(
                          "%s@槽%d" % (v[0], i)
                          for i, v in sorted(exceptions.items()))))
    if res.survivors:
        # A live leftover is a *tooling* failure, not a test failure; it must be
        # visible even when the carrier itself exited 0 (ISS-465).
        result["verdict"] = "FAIL"
        result["reason"] = ("工具链缺陷：进程组收尾后仍有子进程 %s"
                            "（收尾缺陷）" % res.survivors)
    if result["verdict"] == "FAIL":
        try:
            empty = not log.is_file() or log.stat().st_size == 0
        except OSError:
            empty = True
        if empty:
            with log.open("a", encoding="utf-8", errors="replace") as fh:
                fh.write("platform: %s rc=%s timed_out=%s survivors=%s "
                         "reason=%s\n" % (case["id"], rc, res.timed_out,
                                          res.survivors, result["reason"]))
    (case_dir / "run.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def self_test(work: str | os.PathLike | None = None) -> list[str]:
    """Isolated regression: outer timeout kills a setsid simulator tree and
    leaves a non-empty failure report.  Returns problem strings ([] = PASS)."""
    import tempfile

    problems: list[str] = []
    tmp_ctx = tempfile.TemporaryDirectory() if work is None else None
    base = Path(work) if work is not None else Path(tmp_ctx.name)
    try:
        case_dir = base / "case-timeout"
        case_dir.mkdir(parents=True, exist_ok=True)
        pidfile = case_dir / "sim.pid"
        driver = base / "fake_driver.py"
        driver.write_text(
            "import subprocess, sys, time\n"
            "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
            "open(sys.argv[1], 'w').write(str(child.pid))\n"
            "time.sleep(300)\n", encoding="utf-8")
        ctx = type("Ctx", (), {
            "timeout": 1.2,
            "work": str(base),
        })()
        case = {"id": "selftest-timeout", "kind": "driver"}
        signature = case_dir / "signature.bin"
        res = _collect(case, ctx, case_dir,
                       [sys.executable, str(driver), str(pidfile)],
                       signature, "selftest", signature_count=0,
                       platform="qemu")
        child_pid = 0
        if pidfile.is_file():
            try:
                child_pid = int(pidfile.read_text().strip())
            except ValueError:
                child_pid = 0
        alive = False
        if child_pid:
            try:
                os.kill(child_pid, 0)
                alive = True
            except (ProcessLookupError, PermissionError):
                alive = False
        if alive:
            try:
                os.kill(child_pid, 9)
            except ProcessLookupError:
                pass
        log = case_dir / "run.log"
        log_size = log.stat().st_size if log.is_file() else 0
        if not (res.get("rc") == -2 and res.get("verdict") == "FAIL"):
            problems.append("outer timeout verdict: rc=%r verdict=%r"
                            % (res.get("rc"), res.get("verdict")))
        if child_pid <= 0 or alive:
            problems.append("setsid grandchild survived: pid=%d alive=%s"
                            % (child_pid, alive))
        if log_size <= 0:
            problems.append("failure report log is empty")
        # A driver that exits first leaving its setsid simulator must be
        # reported as FAIL (leftover cleaned and named), not PASS.
        case_dir2 = base / "case-driver-exit"
        case_dir2.mkdir(parents=True, exist_ok=True)
        pidfile2 = case_dir2 / "sim.pid"
        driver2 = base / "early_exit_driver.py"
        driver2.write_text(
            "import subprocess, sys\n"
            "child = subprocess.Popen(['sleep', '300'], start_new_session=True)\n"
            "open(sys.argv[1], 'w').write(str(child.pid))\n"
            "sys.exit(0)\n", encoding="utf-8")
        res2 = _collect({"id": "selftest-early-exit", "kind": "driver"},
                        ctx, case_dir2,
                        [sys.executable, str(driver2), str(pidfile2)],
                        case_dir2 / "signature.bin", "selftest",
                        signature_count=0, platform="qemu")
        child2 = 0
        if pidfile2.is_file():
            try:
                child2 = int(pidfile2.read_text().strip())
            except ValueError:
                child2 = 0
        alive2 = False
        if child2:
            try:
                os.kill(child2, 0)
                alive2 = True
            except (ProcessLookupError, PermissionError):
                alive2 = False
        if alive2:
            try:
                os.kill(child2, 9)
            except ProcessLookupError:
                pass
        if res2.get("verdict") != "FAIL" or not res2.get("survivors"):
            problems.append(
                "driver exited first: verdict=%r survivors=%r"
                % (res2.get("verdict"), res2.get("survivors")))
        if child2 <= 0 or alive2:
            problems.append("driver exited first: simulator survived pid=%d "
                            "alive=%s" % (child2, alive2))
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()
    return problems


if __name__ == "__main__":
    issues = self_test()
    for issue in issues:
        print(f"[FAIL] {issue}")
    print("platform --self-test: %s" % ("FAIL" if issues else "PASS"))
    raise SystemExit(1 if issues else 0)
