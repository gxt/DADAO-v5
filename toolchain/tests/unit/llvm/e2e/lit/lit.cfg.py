# -*- Python -*-
#
# lit configuration for DADAO E2E tests.
#
# This config locates llvm-mc/llvm-objcopy/qemu-system-dadao (the install-root
# host toolchain bin by default) and the fixed 64 KiB BootROM firmware.
# When run via `llvm-lit`, config.llvm_tools_dir is set by the site config.
# When run standalone, set LLVM_TOOLS_DIR environment variable.

import os
import sys
import lit.util
import lit.formats

# name: The name of this test suite.
config.name = "DADAO-E2E"

# test_source_root: The root path where tests are located.
config.test_source_root = os.path.dirname(__file__)

# suffixes: A list of file extensions to treat as test files.
config.suffixes = [".test"]

# Use ShTest format (standard for .test files).
config.test_format = lit.formats.ShTest(False)

# Resolve the repo root (the dir holding the install-dirs manifest) and the
# single-source-of-truth path module, used both to locate the
# tools and to place lit's scratch output.
here = os.path.dirname(os.path.abspath(__file__))
root = here
while (root != os.path.dirname(root)
       and not os.path.isfile(os.path.join(root, 'manifests',
                                           'install-dirs.lock.toml'))):
    root = os.path.dirname(root)
sys.path.insert(0, os.path.join(root, 'tools', 'infra'))
import paths as dadao_paths

# Locate tools: prefer config.llvm_tools_dir (set by a site config) and the
# LLVM_TOOLS_DIR env override; otherwise default to the install root's host
# toolchain bin.
tools_dir = getattr(config, 'llvm_tools_dir', None)
if not tools_dir:
    tools_dir = os.environ.get('LLVM_TOOLS_DIR', '')
if not tools_dir:
    candidate = str(dadao_paths.host_toolchain_bin())
    if os.path.isdir(candidate):
        tools_dir = candidate

if not tools_dir:
    sys.exit("lit.cfg.py: could not locate LLVM tools directory; "
             "set LLVM_TOOLS_DIR to the directory containing llvm-mc, "
             "or run via llvm-lit from the build tree")

# Ensure absolute paths so lit's internal shell can find the tools.
tools_dir = os.path.abspath(tools_dir)
llvm_mc = os.path.join(tools_dir, "llvm-mc")
llvm_objcopy = os.path.join(tools_dir, "llvm-objcopy")
clang = os.path.join(tools_dir, "clang")
file_check = os.path.join(tools_dir, "FileCheck")
# %not inverts a command's exit code and %llvm_objdump lets a test assert on the
# linked encoding (used by the undefined-weak relocation tests, LLVM-085t).
# %llvm_readelf dumps the *dynamic* relocation table (`-r`), which is what the
# dynamic-relocation tests assert on (m23-llvm-006): llvm-objdump prints no
# dynamic relocation table for EM_DADAO.
not_tool = os.path.join(tools_dir, "not")
llvm_objdump = os.path.join(tools_dir, "llvm-objdump")
llvm_readelf = os.path.join(tools_dir, "llvm-readelf")

config.substitutions.append(("%llvm_mc", llvm_mc))
config.substitutions.append(("%llvm_objcopy", llvm_objcopy))
config.substitutions.append(("%clang", clang))
config.substitutions.append(("%FileCheck", file_check))
config.substitutions.append(("%not", not_tool))
config.substitutions.append(("%llvm_objdump", llvm_objdump))
config.substitutions.append(("%llvm_readelf", llvm_readelf))

# Locate qemu-system-dadao.  In the install root it sits in the same bin/ as the
# other host tools ; when tools_dir is an LLVM build tree's bin/ it
# is the sibling qemu build tree instead.
qemu_bin = os.path.join(tools_dir, "qemu-system-dadao")
if not os.path.isfile(qemu_bin):
    qemu_bin = os.path.join(os.path.dirname(tools_dir), "qemu",
                            "qemu-system-dadao")
config.substitutions.append(("%qemu", os.path.abspath(qemu_bin)))

# Locate the target linker (ld.lld) for the linked-ELF E2E pipeline
# (llvm-mc -> ld.lld -T tests_freestanding_tiny.lds -> qemu -kernel <elf>).  It sits in the same
# host toolchain bin as llvm-mc.
config.substitutions.append(("%ld", os.path.abspath(os.path.join(tools_dir, "ld.lld"))
                             + " -L " + os.path.join(root, "tests", "ee-tiny")))

# Locate the fixed 64 KiB Kaiwu-Tiny BootROM firmware produced by
# `make build-bootrom` (m13-qemu-002): the contract ELF tests boot through the
# real power -> hmon -> entry chain.  It is also the only image the Tiny `-bios`
# option accepts (spec/Kaiwu; the legacy flat trampoline window is gone,
# m13-testcases-036).
bootrom = str(dadao_paths.test_artifacts_dir() / "bootrom" / "tiny"
              / "bootrom_tiny.bin")
config.substitutions.append(("%bootrom", bootrom))

# Locate the freestanding crt0 + linker script used by the linked-ELF E2E
# pipeline.  The Tiny script is the contract layout (crt + program in SRAM,
# e_entry = 0xffff_ff00_2000, spec/Kaiwu); `tests_freestanding_tiny.lds`
# is that single layout for the Tiny profile.
# 资产归属（m15-testcases-011/012）：crt0 在 `tests/ee-user/`，Tiny lds 在
# `tests/ee-tiny/`；公共段已内联进 lds，`%ld` 只需带 ee-tiny 的 `-L`。
config.substitutions.append(("%crt0", os.path.join(root, "tests", "ee-user", "crt0_user.s")))
config.substitutions.append(("%linker_script", os.path.join(root, "tests", "ee-tiny", "tests_freestanding_tiny.lds")))

# Locate e2e source directory: <repo>/toolchain/tests/unit/llvm/e2e/ (this config lives
# in its lit/ subdirectory, so the source dir is its parent).
e2e_dir = os.path.normpath(os.path.join(here, '..'))
config.substitutions.append(("%e2e_dir", e2e_dir))

# test_exec_root: lit's scratch output goes under the SDK test-artifacts root
# (.dadao/tests/lit-output/<name>), resolved through
# tools/infra/paths.py, so tests never pollute the source tree.
config.test_exec_root = str(dadao_paths.test_artifacts_dir() / "lit-output" / config.name)
os.makedirs(config.test_exec_root, exist_ok=True)
