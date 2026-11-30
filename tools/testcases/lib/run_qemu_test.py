#!/usr/bin/env python3
"""Run QEMU-based ISA semantic tests for the DADAO-v5 machines.

Usage (TESTCASES-072t 迁入本目录；TESTCASES-076t 删除旧薄 wrapper):
  python3 tools/testcases/lib/run_qemu_test.py tests/inst/base/reg-arith.yaml
  python3 tools/testcases/lib/run_qemu_test.py tests/inst/base/reg-arith.yaml --case 1
  python3 tools/testcases/lib/run_qemu_test.py tests/inst/base/reg-arith.yaml --dump
  python3 tools/testcases/lib/run_qemu_test.py tests/inst/base/ --batch

旧向量路径 `tests/vectors/isa|rol|atomics|clmul|rev|bitcnt/` 仍可传给本 CLI，由
`resolve_legacy_vector_path` 机械平移到 `tests/inst/<ext>/`（isa → base）；用例本体
只在 `tests/inst/`。

Exit code protocol (spec/Kaiwu §7.1; guest halt via SYS_EXIT, ADR-0020 D8):
  0x00       = PASS (the only PASS value)
  0x01-0x7F  = FAIL (value = failing check point index 1-127)
  0x80-0xBF  = Machine fault, other cfx  (bit5:0 = cfxHA)
  0xC0-0xFF  = Machine fault, monitor    (bit5:4 = run mode, bit3:0 = cause index)
"""

import argparse
import concurrent.futures
import json
import os
import signal
import socket
import subprocess
import sys
import time
import uuid
import yaml

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# D6/D7/D9 compliance: resolve the install-root toolchain bin via paths.py (the
# single source of truth for install dirs).  The default QEMU binary is taken
# from the install root (ADR-0016 D9) — the install path is never hardcoded (D7).
# repo/tools/testcases/lib/run_qemu_test.py -> 上溯 4 层 = 仓库根
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, _REPO_ROOT)
sys.path.insert(0, os.path.join(_REPO_ROOT, "tools", "infra"))
import paths as _paths
from tools.testcases import run_group  # noqa: E402  (ISS-465/ISS-m20-050)

# Default QEMU binary path: install root (ADR-0016 D9), resolved via paths.py.
DEFAULT_QEMU = str(_paths.host_toolchain_bin() / "qemu-system-dadao")

# Machine profile selection (TESTCASES-091t / QEMU-080t).  build_test_binary
# already derives BINARY_BASE/SP from the same table; here we only decide how
# the ROM/启动链 is supplied:
#   tiny: the fixed 8 KiB `-bios` BootROM firmware (reset window)
#   vast: the 4 MiB step5 BootROM via the `bootrom-image` property; its
#         power -> hmon -> hypv chain enables the PTW identity map that makes
#         the Vast PA-RAM test body reachable.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import machine_profile  # noqa: E402


def _selected_profile():
    return os.environ.get("DADAO_TEST_PROFILE") or "tiny"


def default_bootrom(profile_name=None):
    """固定 BootROM 固件默认路径（经 paths.py 解析产物根，不写死绝对路径）。

    Tiny = 8 KiB 固定固件（`spec/Kaiwu §6.2`，hmon/power 链）；
    Vast = step5 BootROM 的 `-bios`/`bootrom-image` 镜像。两者都由
    `make build-bootrom` 产出，位置见 `manifests/install-dirs.lock.toml`。
    """
    prof = profile_name or _selected_profile()
    root = _paths.test_artifacts_dir() / "bootrom"
    if prof == "vast":
        return str(root / "step5" / "bootrom_step5_inst.bin")
    return str(root / "tiny" / "bootrom_tiny.bin")


def case_profiles(case):
    """显式 ``profiles:`` 列表（无该字段 ⇒ None = 两个 profile 都适用）。"""
    profs = case.get("profiles")
    return profs if isinstance(profs, list) else None


def case_applies(case, profile_name):
    """case 是否适用于 ``profile_name``（TESTCASES-092t §1）。"""
    profs = case_profiles(case)
    return profs is None or profile_name in profs


def _machine_args(profile_name, bootrom_path):
    """QEMU machine arguments for the selected profile (M12: split machines)."""
    if profile_name == "vast":
        return ["-machine", "kaiwu-vast,bootrom-image=" + bootrom_path]
    return ["-machine", machine_profile.machine_name(profile_name),
            "-bios", bootrom_path]

# Default timeout (seconds) - ADR-0004 D3: 9s harness timeout
DEFAULT_TIMEOUT = 9

# ── 旧向量路径兼容层（TESTCASES-072t）────────────────────────────────────
# `tests/vectors/<dir>/` 已迁至 `tests/inst/<ext>/`（`isa` → `base`）。旧命令行
# 里的**旧路径**按此表机械平移；路径本身存在时**不**做映射（新路径优先）。
LEGACY_VECTOR_DIRS = {
    "isa": "base",
    "rol": "rol",
    "atomics": "atomics",
    "clmul": "clmul",
    "rev": "rev",
    "bitcnt": "bitcnt",
}


def resolve_legacy_vector_path(path: str) -> str:
    """旧 `tests/vectors/<dir>/...` → 新 `tests/inst/<ext>/...`；未命中则原样返回。

    只做**已登记**目录的平移（不猜其它位置）；不存在的路径保持原样，由调用方
    的 `not found` 分支显式失败。
    """
    if os.path.exists(path):
        return path
    parts = os.path.normpath(path).split(os.sep)
    try:
        i = parts.index("vectors")
    except ValueError:
        return path
    if i + 1 >= len(parts):
        return path
    sub = parts[i + 1]
    if sub not in LEGACY_VECTOR_DIRS:
        return path
    cand = os.sep.join(parts[:i] + ["inst", LEGACY_VECTOR_DIRS[sub]] + parts[i + 2:])
    return cand if os.path.exists(cand) else path

# Exit code ranges (spec/Kaiwu §7.1)
EXIT_PASS = 0x00
EXIT_FAIL_MIN = 0x01
EXIT_FAIL_MAX = 0x7F
EXIT_FAULT_MIN = 0x80
EXIT_FAULT_MAX = 0xFF
EXIT_MONITOR_MIN = 0xC0

# Monitor segment: bit3:0 is the DADAO exception bit index; bit5:4 is the
# current run mode.  The same cause therefore has four possible codes.
MONITOR_FAULT_NAMES = {
    0: "CFXTRAP",
    1: "CFXMEM",
    2: "CFXREG",
    3: "CFXESC",
    7: "CFXPERM",
    8: "ILLI",
    9: "UNDI",
    10: "RASOF",
    11: "RASUF",
    12: "MALIGN",
    13: "IALIGN",
}


def fault_name(code):
    """DADAO cause name for a machine-fault exit code (spec/Kaiwu §7.1).

    Monitor codes decode by cause index; other-cfx codes only identify the
    target cfxha (the cause itself is not part of that segment).
    """
    if EXIT_MONITOR_MIN <= code <= EXIT_FAULT_MAX:
        return MONITOR_FAULT_NAMES.get(code & 0xF,
                                       "MONITOR(%d)" % (code & 0xF))
    if EXIT_FAULT_MIN <= code < EXIT_MONITOR_MIN:
        return "CFX%d" % (code & 0x3F)
    return None

# State-dump region (ADR-0009 D7, single source of truth in build_test_binary.py)
_script_dir = os.path.dirname(os.path.abspath(__file__))
if _script_dir not in sys.path:
    sys.path.insert(0, _script_dir)
from build_test_binary import DUMP_BASE, DUMP_SIZE


def _resolve_artifact_dir(subdir: str = "harness") -> str:
    """Return absolute path to test artifacts subdirectory, creating it if needed."""
    d = str(_paths.test_artifacts_dir() / subdir)
    os.makedirs(d, exist_ok=True)
    return d


def find_qemu():
    """Find QEMU binary."""
    # Check environment variable
    qemu = os.environ.get("QEMU_SYSTEM_DADAO")
    if qemu and os.path.isfile(qemu):
        return qemu

    # Check the install-root default (ADR-0016 D9; absolute, resolved via paths.py)
    if os.path.isfile(DEFAULT_QEMU):
        return DEFAULT_QEMU

    # Try PATH
    import shutil
    qemu = shutil.which("qemu-system-dadao")
    if qemu:
        return qemu

    return None


class QMPClient:
    """QEMU Machine Protocol (QMP) client for memory dump."""

    def __init__(self, socket_path):
        self.socket_path = socket_path
        self.sock = None

    def connect(self, timeout=10):
        """Connect to QMP socket and negotiate capabilities."""
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(timeout)

        # Wait for socket to become available
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                self.sock.connect(self.socket_path)
                break
            except (ConnectionRefusedError, FileNotFoundError):
                time.sleep(0.1)
        else:
            raise ConnectionError(f"Failed to connect to QMP socket {self.socket_path}")

        # Read QMP greeting
        greeting = self._recv_json()
        if "QMP" not in greeting:
            raise ValueError(f"Unexpected QMP greeting: {greeting}")

        # Send qmp_capabilities
        self._send_json({"execute": "qmp_capabilities"})
        response = self._recv_response()
        if "return" not in response:
            raise ValueError(f"qmp_capabilities failed: {response}")

        return True

    def pmemsave(self, addr, size, filename):
        """Save guest memory to file via pmemsave command.

        Note: filename must be quoted because HMP's size:i uses expression
        parser which treats unquoted leading '/' as division operator.
        """
        cmd = f'pmemsave {addr} {size} "{filename}"'
        self._send_json({
            "execute": "human-monitor-command",
            "arguments": {"command-line": cmd}
        })
        response = self._recv_response()
        ret_str = response["return"]
        # HMP may return error text in "return" field (e.g. "invalid char...")
        if ret_str and "invalid" in ret_str.lower():
            raise ValueError(f"pmemsave HMP error: {ret_str}")
        return ret_str

    def cont(self):
        """Resume guest execution (after -S freeze).

        QMP sends a RESUME event before the return value.
        """
        self._send_json({"execute": "cont"})
        # May receive event(s) before the actual return
        for _ in range(10):
            response = self._recv_json()
            if "return" in response:
                return True
            # Skip async events (e.g. RESUME)
            if "event" in response:
                continue
        raise ValueError(f"cont: no return received (last: {response})")

    def quit(self):
        """Send quit command to QEMU."""
        try:
            self._send_json({"execute": "quit"})
            # QEMU may close socket immediately, ignore errors
            try:
                self._recv_response()
            except Exception:
                pass
        except Exception:
            pass

    def _send_json(self, obj):
        """Send JSON object to QMP socket."""
        data = json.dumps(obj) + "\n"
        self.sock.sendall(data.encode("utf-8"))

    def _recv_response(self):
        """Receive a QMP response, skipping async events.

        Returns the first message with 'return' or 'error' key.
        """
        for _ in range(20):
            msg = self._recv_json()
            if "return" in msg or "error" in msg:
                return msg
            # Skip async events (RESUME, RESET, etc.)
        raise ConnectionError(f"No QMP response after 20 messages (last: {msg})")

    def _recv_json(self):
        """Receive JSON object from QMP socket."""
        data = b""
        while True:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            data += chunk
            # Try to parse complete JSON
            try:
                return json.loads(data.decode("utf-8"))
            except json.JSONDecodeError:
                continue
        if data:
            return json.loads(data.decode("utf-8"))
        raise ConnectionError("No data received from QMP socket")

    def close(self):
        """Close QMP socket."""
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None


# Cache of parsed vector YAML: (abspath, mtime_ns, size) -> case list.
# build_binary() is invoked once per case; without this cache the entire
# vector file is re-parsed for every case (O(cases) redundant, GIL-bound
# work that otherwise dominates runtime and defeats parallelism).
_VECTOR_CACHE = {}


def _load_cases(vector_file):
    """Return the parsed case list for a vector YAML file (memoized).

    The vectors are read-only during a run, so the parsed result is cached
    keyed by path + mtime + size. Returning the cached list is safe because
    build_test_binary() deep-copies any case it mutates.
    """
    abspath = os.path.abspath(vector_file)
    st = os.stat(abspath)
    key = (abspath, st.st_mtime_ns, st.st_size)
    cases = _VECTOR_CACHE.get(key)
    if cases is None:
        with open(abspath, "r") as f:
            cases = yaml.safe_load(f)
        # Plain assignment (dict ops are atomic under the GIL). Do NOT clear
        # the cache here: clearing on every miss causes thrashing when
        # multiple worker threads race on different files.
        _VECTOR_CACHE[key] = cases
    return cases


def build_binary(vector_file, case_idx, dump_mode=False):
    """Build test binary for a vector case.

    Returns (binary_path, case_dict) or raises on error.
    """
    # Import build function
    script_dir = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, script_dir)
    from build_test_binary import build_test_binary as build_blob

    cases = _load_cases(vector_file)

    if not isinstance(cases, list):
        raise ValueError(f"Vector file {vector_file} does not contain a list")

    if case_idx is not None:
        if case_idx >= len(cases):
            raise ValueError(f"Case index {case_idx} out of range (0-{len(cases)-1})")
        case = cases[case_idx]
    else:
        # Find first semantic/encoding/boundary case
        case = None
        for c in cases:
            if c.get("class") in ("semantic", "encoding", "boundary"):
                case = c
                break
        if case is None:
            raise ValueError(f"No semantic/encoding/boundary case found in {vector_file}")

    blob = build_blob(case, trusted_instrs=None, dump_mode=dump_mode)

    # Write to file in D6-compliant artifact directory (no tempfile)
    artifact_dir = _resolve_artifact_dir("harness")
    bin_path = os.path.join(artifact_dir, f"dadao-test-{uuid.uuid4().hex[:8]}.bin")
    with open(bin_path, "wb") as f:
        f.write(blob)

    return bin_path, case


def run_qemu(qemu_bin, bootrom_path, test_bin_path, timeout=DEFAULT_TIMEOUT, dump_mode=False):
    """Run QEMU with the test binary.

    Returns (exit_code, stderr_output, timed_out, dump_file).
    dump_file is path to state dump if dump_mode succeeded, else None.

    Uses Popen (not subprocess.run) so that on timeout, QEMU stays alive
    long enough for QMP dump + quit before being killed.
    """
    cmd = [
        qemu_bin,
        *_machine_args(_selected_profile(), bootrom_path),
        "-nographic",
        "-kernel", test_bin_path,
        # SYS_EXIT status reaches the host $? only when semihosting is enabled
        # (ADR-0020 D8; the harness explicitly enables 'native', ADR-0020 D7).
        "-semihosting-config", "enable=on,target=native",
    ]

    dump_file = None
    dump_error = None
    qmp_socket = None

    if dump_mode:
        # Use Unix socket for QMP (more reliable than TCP)
        # D6 compliance: socket in test artifacts directory
        artifact_dir = _resolve_artifact_dir("harness")
        qmp_socket = os.path.join(artifact_dir, f"dadao-qmp-{uuid.uuid4().hex[:8]}.sock")
        cmd.extend(["-qmp", f"unix:{qmp_socket},server=on,wait=off"])
        # Freeze CPU at start; harness will connect via QMP and send cont
        cmd.append("-S")

    proc = None
    try:
        # ISS-465/ISS-m20-050: own session (setsid) so a timeout can killpg the
        # whole emulator tree; `-d`-style dumps are refused without a window.
        proc = run_group.start(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        # In dump mode with -S, connect to QMP and resume guest immediately
        if dump_mode and qmp_socket:
            try:
                _qmp_connect_and_cont(qmp_socket, timeout=10)
            except Exception as e:
                print(f"  WARNING: QMP connect+cont failed: {e}", file=sys.stderr)
                # QEMU may have already exited; continue to proc.wait

        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # QEMU still alive — attempt QMP dump before killing
            if dump_mode and qmp_socket:
                try:
                    dump_file = _attempt_qmp_dump(qmp_socket, timeout=5)
                except Exception as e:
                    dump_error = str(e)
            # Kill the whole group (SIGTERM -> kill-after -> SIGKILL) and check
            # that nothing survived: an orphan keeps writing its dump (ISS-465).
            survivors = run_group.kill_group(proc)
            proc.wait()
            leak = ""
            if survivors:
                leak = "leftover pid(s) %s after timeout kill" % survivors
                print("  WARNING: %s" % leak, file=sys.stderr)
            return -1, leak, True, dump_file

        # QEMU exited on its own
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""

        # In dump mode, attempt QMP dump even on normal exit (guest may have
        # entered spin before fault, or exited normally with dump data available)
        if dump_mode and qmp_socket:
            if proc.returncode == 0:
                # Guest exited cleanly — might have been spinning; try dump
                try:
                    dump_file = _attempt_qmp_dump(qmp_socket, timeout=5)
                except Exception as e:
                    dump_error = str(e)

        if dump_error:
            print(f"  WARNING: QMP dump error: {dump_error}", file=sys.stderr)

        return proc.returncode, stderr, False, dump_file

    finally:
        # Ensure QEMU is dead -- the whole session, not just the carrier.
        if proc and proc.poll() is None:
            survivors = run_group.kill_group(proc)
            proc.wait()
            if survivors:
                print("  WARNING: leftover pid(s) %s after cleanup" % survivors,
                      file=sys.stderr)
        # Clean up QMP socket
        if qmp_socket and os.path.exists(qmp_socket):
            try:
                os.unlink(qmp_socket)
            except OSError:
                pass


def _attempt_qmp_dump(qmp_socket, timeout=5):
    """Attempt to connect to QMP and dump state.

    Returns path to dump file on success.
    Raises on failure (connection error, pmemsave error, file size mismatch).
    """
    qmp = QMPClient(qmp_socket)
    try:
        qmp.connect(timeout=timeout)
    except Exception as e:
        raise RuntimeError(f"QMP connect failed: {e}") from e

    # Create dump file in D6-compliant artifact directory
    dump_dir = os.path.join(_resolve_artifact_dir("harness"), "dumps")
    os.makedirs(dump_dir, exist_ok=True)
    dump_file = os.path.join(dump_dir, "state.bin")

    try:
        qmp.pmemsave(DUMP_BASE, DUMP_SIZE, dump_file)
    except Exception as e:
        qmp.quit()
        qmp.close()
        raise RuntimeError(f"QMP pmemsave failed: {e}") from e

    qmp.quit()
    qmp.close()

    if not os.path.exists(dump_file):
        raise RuntimeError(f"QMP dump file not created: {dump_file}")

    actual_size = os.path.getsize(dump_file)
    if actual_size != DUMP_SIZE:
        raise RuntimeError(f"QMP dump file size mismatch: expected {DUMP_SIZE}, got {actual_size}")

    return dump_file


def _qmp_connect_and_cont(qmp_socket, timeout=10):
    """Connect to QMP, negotiate capabilities, and send cont to resume guest.

    Used in dump mode where QEMU is started with -S (frozen CPU).
    """
    qmp = QMPClient(qmp_socket)
    qmp.connect(timeout=timeout)
    qmp.cont()
    qmp.close()


def format_exit_code(exit_code):
    """Readable exit-code rendering (ISS-319).

    A negative Python return code means QEMU was killed by a host signal (e.g.
    -6 = SIGABRT), not that the guest returned a negative value.  Printing it
    with ``%X`` used to produce the unreadable ``0x-6``; render the signal name
    and the two's-complement form instead.
    """
    if exit_code >= 0:
        return f"0x{exit_code:02X}"
    signum = -exit_code
    try:
        signame = signal.Signals(signum).name
    except ValueError:
        signame = "UNKNOWN"
    return f"host signal {signame} (rc={exit_code}, 2's-complement 0x{exit_code & 0xFFFFFFFF:08X})"


def interpret_exit_code(exit_code, expected_fault=None, dump_mode=False):
    """Interpret QEMU exit code.

    Returns (status, description).
    """
    if exit_code == -1:
        if dump_mode:
            return "INCONCLUSIVE", "Timeout (guest may be spinning in dump mode)"
        return "INCONCLUSIVE", "Timeout (harness error)"

    if exit_code < 0:
        # Host signal (SIGABRT/SIGSEGV/...), never a guest exit code.  This is
        # the dirty-failure path: the guest never reached SYS_EXIT.
        return "FAIL", (f"QEMU killed by {format_exit_code(exit_code)} — "
                        f"guest did not reach SYS_EXIT (dirty failure)")

    if exit_code == EXIT_PASS:
        if expected_fault:
            return "FAIL", (f"Expected fault {expected_fault} but got "
                            f"PASS (guest code 0x{exit_code:02X})")
        return "PASS", "Test passed"

    if EXIT_FAIL_MIN <= exit_code <= EXIT_FAIL_MAX:
        if expected_fault:
            return "FAIL", (f"Expected fault {expected_fault}, got guest "
                            f"FAIL(0x{exit_code:02X})")
        return "FAIL", (f"Test failed at check point {exit_code} "
                        f"(0x{exit_code:02X})")

    if EXIT_FAULT_MIN <= exit_code <= EXIT_FAULT_MAX:
        name = fault_name(exit_code)
        if expected_fault:
            if name == expected_fault:
                return "PASS", (f"Expected {expected_fault}, got {name} "
                                f"(0x{exit_code:02X})")
            return "FAIL", (f"Expected {expected_fault}, got {name} "
                            f"(0x{exit_code:02X})")
        return "FAIL", f"Unexpected fault: {name} (0x{exit_code:02X})"

    return "FAIL", f"Unknown exit code: {format_exit_code(exit_code)}"


def _emit(record_sink, **record):
    """Optional per-case collection hook (GEM5-017t).

    The default (``record_sink is None``) is a no-op, so every existing caller
    keeps the exact baseline stdout/exit behaviour.
    """
    if record_sink is not None:
        try:
            record_sink(record)
        except Exception:  # a collector must never change the gate verdict
            pass


def run_single_test(qemu_bin, bootrom_path, vector_file, case_idx=None,
                    timeout=DEFAULT_TIMEOUT, dump_mode=False, verbose=False,
                    record_sink=None):
    """Run a single test case.

    Returns (status, description, case_dict, dump_file).  A case that does not
    apply to the selected profile returns status ``SKIP`` (TESTCASES-092t §1:
    inapplicable is not a failure and must not be built).

    ``record_sink`` (GEM5-017t) receives one dict per case with the file,
    index, id, status and host exit code; it is unused unless requested.
    """
    # Build binary
    try:
        cases = _load_cases(vector_file)
        case = None
        if isinstance(cases, list):
            if case_idx is not None and 0 <= case_idx < len(cases):
                case = cases[case_idx]
            else:
                case = next((c for c in cases
                             if c.get("class") in ("semantic", "encoding",
                                                   "boundary")
                             and case_applies(c, _selected_profile())), None)
        if isinstance(case, dict) and not case_applies(case, _selected_profile()):
            profs = case_profiles(case) or []
            print(f"  SKIP(profile) {os.path.basename(vector_file)}"
                  f"[{case_idx}] {case.get('id')} "
                  f"profiles=[{', '.join(str(p) for p in profs)}] "
                  f"(running {_selected_profile()})")
            _emit(record_sink, file=os.path.basename(vector_file),
                  index=case_idx, id=(case or {}).get("id"),
                  status="SKIP", exit=None,
                  expected_fault=(case or {}).get("expected_fault"),
                  desc="case does not apply to this profile")
            return "SKIP", "case does not apply to this profile", case, None
        bin_path, case = build_binary(vector_file, case_idx, dump_mode)
    except Exception as e:
        _emit(record_sink, file=os.path.basename(vector_file),
              index=case_idx, id=None, status="ERROR", exit=None,
              expected_fault=None, desc=str(e))
        return "ERROR", str(e), None, None

    try:
        # Run QEMU
        exit_code, stderr, timed_out, dump_file = run_qemu(
            qemu_bin, bootrom_path, bin_path, timeout, dump_mode
        )

        # Interpret result
        expected_fault = case.get("expected_fault")
        status, desc = interpret_exit_code(exit_code, expected_fault, dump_mode)

        if timed_out:
            status = "INCONCLUSIVE"

        if verbose:
            case_class = case.get("class", "?")
            insn = case.get("id", "?")
            mnemonic = case.get("mnemonic", "?")
            print(f"  Case: {case_class} {mnemonic} ({insn})")
            print(f"  Exit code: TIMEOUT" if timed_out
                  else f"  Exit code: {format_exit_code(exit_code)}")
            print(f"  Status: {status} - {desc}")
            if stderr and status != "PASS":
                print(f"  Stderr: {stderr[:500]}")
            if dump_file:
                print(f"  Dump file: {dump_file}")

        _emit(record_sink, file=os.path.basename(vector_file),
              index=case_idx, id=case.get("id"), status=status,
              exit=None if timed_out else exit_code,
              expected_fault=case.get("expected_fault"), desc=desc)
        return status, desc, case, dump_file

    finally:
        # Clean up temp file
        try:
            os.unlink(bin_path)
        except OSError:
            pass


def run_batch(qemu_bin, bootrom_path, vector_dir, timeout=DEFAULT_TIMEOUT,
              dump_mode=False, verbose=False, jobs=1, profile=None,
              only_profile_cases=False, records=None):
    """Run all vector files in a directory.

    Profile applicability (TESTCASES-092t §1): a case whose ``profiles:`` list
    does not contain the selected profile is **skipped and counted**
    (``skipped_profile``), never built and never counted as FAIL.  ``total``
    is the number of cases the gate really owns (run + deferred);
    ``total + skipped_profile`` equals the on-disk case count.  With
    ``only_profile_cases`` the run is restricted to the cases that *explicitly*
    name the current profile (the Tiny sub-gate).

    Cases are executed serially when ``jobs <= 1``. With ``jobs > 1`` the
    runnable cases are dispatched to a ``ThreadPoolExecutor``: once the
    parsed-vector cache above removes the otherwise GIL-bound re-parse, the
    per-case work is dominated by the QEMU subprocess wait (during which the
    GIL is released), so threads parallelize effectively.

    Result aggregation is always deterministic and ordered by
    ``(file order, case order)`` — identical to the serial run — so the
    summary counts and ``fail_details`` are independent of ``jobs``.

    Returns (total, passed, failed, deferred, errors, fail_details,
    skipped_profile).

    ``records`` (optional list, GEM5-017t) is extended in deterministic plan
    order with one dict per case: file/index/id/status/exit/expected_fault/
    profile.  Default ``None`` leaves behaviour and output untouched.
    """
    profile_name = profile or _selected_profile()
    total = 0
    deferred = 0
    skipped = 0

    vector_files = sorted([
        os.path.join(vector_dir, f)
        for f in os.listdir(vector_dir)
        if f.endswith(".yaml")
    ])

    # Ordered plan: ("deferred"|"skip"|"run", vector_file, fname, case_idx, case).
    # Preserves (file order, case order) so results can be aggregated in
    # deterministic order regardless of completion order.
    plan = []
    for vf in vector_files:
        fname = os.path.basename(vf)
        cases = _load_cases(vf)

        if not isinstance(cases, list):
            print(f"  SKIP {fname}: not a list")
            continue

        for i, case in enumerate(cases):
            profs = case_profiles(case)
            applies = case_applies(case, profile_name)
            if only_profile_cases and profs is None:
                applies = False
            if not applies:
                skipped += 1
                plan.append(("skip", vf, fname, i, case))
                continue
            if case.get("status", "active") == "deferred":
                total += 1
                deferred += 1
                plan.append(("deferred", vf, fname, i, case))
                continue
            total += 1
            plan.append(("run", vf, fname, i, case))

    # Execute runnable cases (parallel when jobs > 1).
    workers = max(1, jobs)
    if dump_mode and workers > 1:
        # Batch dump mode writes diagnostics to a fixed shared path
        # (<artifact_dir>/harness/dumps/state.bin), which parallel workers
        # would clobber. Fall back to serial to keep dumps correct.
        print("  NOTE: dump mode is not parallel-safe; forcing serial execution",
              file=sys.stderr)
        workers = 1
    run_items = [p for p in plan if p[0] == "run"]
    results = {}
    run_records = {}
    if run_items:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            futures = []
            for idx, (_, vf, _fname, i, _case) in enumerate(run_items):
                futures.append(executor.submit(
                    run_single_test,
                    qemu_bin, bootrom_path, vf, i, timeout, dump_mode, False,
                    (lambda rec, slot=idx: run_records.__setitem__(slot, rec)),
                ))
            for idx, future in enumerate(futures):
                results[idx] = future.result()

    # Aggregate in plan order (deterministic).
    passed = 0
    failed = 0
    errors = 0
    fail_details = []
    run_cursor = 0
    for kind, vf, fname, i, case in plan:
        if kind == "deferred":
            if verbose:
                print(f"  DEFERRED {fname}[{i}]: {case.get('mnemonic', '?')}")
            if records is not None:
                records.append({
                    "file": fname, "index": i, "id": case.get("id"),
                    "status": "DEFERRED", "exit": None,
                    "expected_fault": case.get("expected_fault"),
                    "profile": profile_name, "desc": "deferred (registered)",
                })
            continue
        if kind == "skip":
            profs = case_profiles(case) or []
            print(f"  SKIP(profile) {fname}[{i}] {case.get('id')} "
                  f"profiles=[{', '.join(str(p) for p in profs)}] "
                  f"(running {profile_name})")
            if records is not None:
                records.append({
                    "file": fname, "index": i, "id": case.get("id"),
                    "status": "SKIP", "exit": None,
                    "expected_fault": case.get("expected_fault"),
                    "profile": profile_name,
                    "desc": "case does not apply to this profile",
                })
            continue

        status, desc, _, _dump_file = results[run_cursor]
        if records is not None:
            rec = dict(run_records.get(run_cursor, {}))
            rec.setdefault("file", fname)
            rec.setdefault("index", i)
            rec.setdefault("id", case.get("id"))
            rec.setdefault("status", status)
            rec.setdefault("exit", None)
            rec.setdefault("expected_fault", case.get("expected_fault"))
            rec["profile"] = profile_name
            rec.setdefault("desc", desc)
            records.append(rec)
        run_cursor += 1

        if verbose:
            # Ordered per-case status line (deterministic; enables
            # machine-readable --jobs equivalence diffs).
            print(f"  {status} {fname}[{i}]")

        if status == "PASS":
            passed += 1
        elif status in ("FAIL", "ERROR"):
            failed += 1
            fail_details.append(f"  FAIL {fname}[{i}]: {desc}")
        elif status == "INCONCLUSIVE":
            errors += 1
            fail_details.append(f"  INCONCLUSIVE {fname}[{i}]: {desc}")
        else:
            failed += 1
            fail_details.append(f"  {status} {fname}[{i}]: {desc}")

    return total, passed, failed, deferred, errors, fail_details, skipped


def main():
    parser = argparse.ArgumentParser(description="Run QEMU-based ISA semantic tests")
    parser.add_argument("target", help="Vector YAML file or directory")
    parser.add_argument("--case", type=int, default=None,
                        help="Case index (0-based) for single file mode")
    parser.add_argument("--batch", action="store_true",
                        help="Run all vector files in directory")
    parser.add_argument("--dump", action="store_true",
                        help="Dump mode: spin after dumper, use QMP for state dump")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT,
                        help=f"QEMU timeout in seconds (default: {DEFAULT_TIMEOUT})")
    parser.add_argument("--qemu", default=None,
                        help="Path to qemu-system-dadao binary")
    parser.add_argument("--bootrom", default=None,
                        help="Boot firmware image passed to QEMU as `-bios`/"
                             "`bootrom-image` (Tiny: the fixed 8 KiB firmware; "
                             "Vast: the exit-policy BootROM). Default: the "
                             "artifact built by `make build-bootrom`")
    parser.add_argument("--jobs", type=int, default=None,
                        help="Parallel worker count for batch mode "
                             "(default: $JOBS or 1)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Verbose output")
    parser.add_argument("--only-profile-cases", action="store_true",
                        help="Run only cases whose `profiles:` list names the "
                             "selected profile (the Tiny sub-gate; "
                             "TESTCASES-092t §1)")
    args = parser.parse_args()

    # Parallelism: explicit --jobs wins; else $JOBS; else 1 (serial semantics).
    jobs = args.jobs
    if jobs is None:
        env_jobs = os.environ.get("JOBS")
        if env_jobs:
            try:
                jobs = int(env_jobs)
            except ValueError:
                print(f"Error: invalid JOBS value {env_jobs!r}", file=sys.stderr)
                sys.exit(2)
        else:
            jobs = 1
    if jobs < 1:
        print(f"Error: --jobs must be >= 1 (got {jobs})", file=sys.stderr)
        sys.exit(2)

    # Find QEMU binary
    qemu_bin = args.qemu or find_qemu()
    if not qemu_bin:
        print("Error: qemu-system-dadao not found. Set QEMU_SYSTEM_DADAO or --qemu", file=sys.stderr)
        sys.exit(1)

    # 固定 BootROM 固件（Tiny 8 KiB / Vast step5；默认取 `make build-bootrom` 的产物）
    bootrom_path = args.bootrom or default_bootrom()
    if not os.path.isfile(bootrom_path):
        print(f"Error: BootROM firmware not found at {bootrom_path}", file=sys.stderr)
        print("Run: make build-bootrom  (or pass --bootrom <bin>)", file=sys.stderr)
        sys.exit(1)

    # 旧向量路径兼容层（TESTCASES-072t）：仅在实际发生平移时提示一次。
    target = resolve_legacy_vector_path(args.target)
    if target != args.target:
        print(f"（兼容层：旧路径 {args.target} → {target}）")

    if args.batch or os.path.isdir(target):
        # Batch mode
        vector_dir = target
        if not os.path.isdir(vector_dir):
            print(f"Error: {vector_dir} is not a directory", file=sys.stderr)
            sys.exit(1)

        print(f"Running batch tests from {vector_dir}...")
        total, passed, failed, deferred, errors, fail_details, skipped = run_batch(
            qemu_bin, bootrom_path, vector_dir, args.timeout, args.dump,
            args.verbose, jobs, only_profile_cases=args.only_profile_cases
        )

        print(f"\nResults: {total} total, {passed} passed, {failed} failed, "
              f"{deferred} deferred, {errors} errors, "
              f"skipped_profile={skipped}")

        if fail_details:
            print("\nFailed tests:")
            for detail in fail_details:
                print(detail)

        # CLI fail-closed (ADR-0009): 0 cases executed or all skipped → exit 2
        executed = total - deferred
        if executed == 0:
            print("ERROR: 0 cases executed (all deferred or no cases)")
            sys.exit(2)
        if failed > 0 or errors > 0:
            sys.exit(1)
        sys.exit(0)

    else:
        # Single file mode
        vector_file = target
        if not os.path.isfile(vector_file):
            print(f"Error: {vector_file} not found", file=sys.stderr)
            sys.exit(1)

        status, desc, case, dump_file = run_single_test(
            qemu_bin, bootrom_path, vector_file, args.case,
            args.timeout, args.dump, args.verbose or True
        )

        print(f"\nResult: {status}")
        if desc:
            print(f"  {desc}")
        if dump_file:
            print(f"  Dump file: {dump_file}")

        # SKIP (profile-inapplicable) is neither PASS nor FAIL: it reports 0 so
        # a driver loop can tell "not applicable" from "failed".
        sys.exit(0 if status in ("PASS", "SKIP") else 1)


if __name__ == "__main__":
    main()
