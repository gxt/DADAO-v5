#!/usr/bin/env python3
"""blk_sector_probe.py — cfx_blk sector-boundary probe (QEMU Vast).

The K6 image runs a static musl program as PID 1 from the initramfs (same
``CONFIG_DADAO_K6_SHELL=y`` slice the K6 gate uses).  A raw 256-sector image is
attached to ``cfx_blk`` (``-machine kaiwu-vast,blk-drive=blk0``).  The program
drives ``/dev/dadao-blk0`` with ``O_DIRECT`` and proves:

  * ``/sys/block/dadao-blk0/queue/dma_alignment`` equals
    ``logical_block_size - 1`` (the queue contract the block layer relies on to
    only hand the driver sector-aligned bvecs);
  * legal single-sector and multi-sector writes/readbacks and reads match the
    image pattern on both the guest and the host side, including a 129-sector
    cross-page write (two aligned bvecs) and a two-iovec read;
  * boundary requests: zero-length read/write return 0, an overlong read is
    clamped to the device size with the full image hash, and a read at the end
    of the device returns 0;
  * requests whose length, offset, buffer address or iovec segments are not
    whole sectors are rejected (``EINVAL``) and leave the medium untouched;
  * writes past the end of the device fail.

The expectation on the host side is derived independently: the initial image
pattern is generated here and the guest-reported FNV-1a hashes are compared
against hashes computed from the same bytes in Python; after the boot the raw
image is re-read to check the written sectors and the untouched ranges.

Exit status: 0 = built and every check passed; 1 = a check or boot failed;
2 = a setup/derivation input is missing.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "toolchain" / "tools" / "infra"))

import build_musl as musl_elf                                         # noqa: E402
from kernel.tools.linux import config_pins as pins                    # noqa: E402
from kernel.tools.linux import make_defconfig as defconfig            # noqa: E402
from userland.images.minifs import make_initramfs as newc             # noqa: E402
from kernel.tools.linux import paths as linux_paths                   # noqa: E402
from sim.tools.qemu import k0_boot_probe as k0                         # noqa: E402

TARGET = "dadao-unknown-elf"
JOBS = os.environ.get("JOBS", "32")
TIMEOUT_BUILD = int(os.environ.get("BLKP_BUILD_TIMEOUT", "2400"))
TIMEOUT_QEMU = int(os.environ.get("BLKP_QEMU_TIMEOUT", "180"))

SECTOR = 512
NSECTORS = 256
IMAGE_BYTES = NSECTORS * SECTOR

#: Every ``CONFIG_DADAO_*`` symbol of ``Kconfig.debug`` (``check-config-pins``
#: C3 requires the key set to equal the Kconfig set).  The production boot the
#: K6 gate uses: every probe off, the K6 continuation on.
CONFIG_PINS = {
    "CONFIG_DADAO_MEMRAS_SELFTEST": "n",
    "CONFIG_DADAO_K1_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_EARLY_STOP": "n",
    "CONFIG_DADAO_K2_TIME_STOP": "n",
    "CONFIG_DADAO_K2_TIME_CASE": "n",
    "CONFIG_DADAO_K2_IRQ_TEST": "n",
    "CONFIG_DADAO_K2_TRAP_SELFTEST": "n",
    "CONFIG_DADAO_K2_SELFTEST_REENTRY": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXTRAP": "n",
    "CONFIG_DADAO_K2_SELFTEST_CFXESC": "n",
    "CONFIG_DADAO_K2_SELFTEST_UNKNOWN": "n",
    "CONFIG_DADAO_K4_STACK_SELFTEST": "0",
    "CONFIG_DADAO_K4_COW_SELFTEST": "0",
    "CONFIG_DADAO_K4_SELFTEST": "n",
    "CONFIG_DADAO_K4_SWITCH_SELFTEST": "n",
    "CONFIG_DADAO_K4_KTHREAD_SELFTEST": "n",
    "CONFIG_DADAO_K5_SYSCALL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLONE_SELFTEST": "n",
    "CONFIG_DADAO_K5_FUTEX_SELFTEST": "n",
    "CONFIG_DADAO_M45_ENTRY_SELFTEST": "n",
    "CONFIG_DADAO_K5_SIGNAL_SELFTEST": "n",
    "CONFIG_DADAO_K5_CLOCK_SELFTEST": "n",
    "CONFIG_DADAO_K5_PAGESZ_SELFTEST": "n",
}

#: The K6 continuation symbol lives in ``Kconfig`` (not ``Kconfig.debug``).
K6_SHELL_LINE = "CONFIG_DADAO_K6_SHELL=y"

PROBE_C = r"""
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/uio.h>
#include <sys/mman.h>
#include <unistd.h>

#define SECTOR 512UL
#define PAGE 65536UL
#define NSECTORS 256UL

static uint64_t fnv1a(const void *p, size_t n)
{
    const unsigned char *b = p;
    uint64_t h = 14695981039346656037ULL;
    size_t i;

    for (i = 0; i < n; i++) {
        h ^= b[i];
        h *= 1099511628211ULL;
    }
    return h;
}

static int read_text(const char *path, char *out, size_t n)
{
    int fd = open(path, O_RDONLY);
    ssize_t got;

    if (fd < 0)
        return -1;
    got = read(fd, out, n - 1);
    close(fd);
    if (got <= 0)
        return -1;
    out[got] = '\0';
    return 0;
}

static int fails;

static void check(const char *name, int ok)
{
    printf("BLK check %s=%d\n", name, ok ? 1 : 0);
    if (!ok)
        fails++;
}

int main(void)
{
    unsigned char *map, *buf, *buf2;
    char txt[128];
    int fd = -1, i;
    int dma_align = -1, lbs = -1;
    unsigned long size = 0;
    ssize_t r;
    uint64_t h1, h2;

    mkdir("/dev", 0755);
    mkdir("/sys", 0755);
    mount("devtmpfs", "/dev", "devtmpfs", 0, NULL);
    mount("sysfs", "/sys", "sysfs", 0, NULL);

    for (i = 0; i < 200; i++) {
        fd = open("/dev/dadao-blk0", O_RDWR | O_DIRECT);
        if (fd >= 0)
            break;
        usleep(10000);
    }
    if (fd < 0) {
        printf("BLK FAIL open errno=%d\n", errno);
        return 1;
    }

    if (read_text("/sys/block/dadao-blk0/queue/dma_alignment", txt,
                  sizeof(txt)) == 0)
        dma_align = atoi(txt);
    if (read_text("/sys/block/dadao-blk0/queue/logical_block_size", txt,
                  sizeof(txt)) == 0)
        lbs = atoi(txt);
    if (read_text("/sys/block/dadao-blk0/size", txt, sizeof(txt)) == 0)
        size = strtoul(txt, NULL, 10);
    printf("BLK sysfs dma_alignment=%d logical_block_size=%d size=%lu\n",
           dma_align, lbs, size);
    check("dma-alignment-is-lbs-minus-1",
          dma_align == (lbs > 0 ? lbs - 1 : -2));
    check("size-sectors", size == NSECTORS);

    map = mmap(NULL, 6 * PAGE, PROT_READ | PROT_WRITE,
               MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (map == MAP_FAILED) {
        printf("BLK FAIL mmap errno=%d\n", errno);
        return 1;
    }
    buf = map;
    buf2 = map + PAGE;

    memset(buf, 0, PAGE);
    memset(buf2, 0, PAGE);
    r = pread(fd, buf, SECTOR, 0);
    h1 = fnv1a(buf, SECTOR);
    printf("BLK read1 ret=%zd hash=0x%016llx\n", r,
           (unsigned long long)h1);

    memset(buf, 0, PAGE);
    r = pread(fd, buf, 8 * SECTOR, 2 * SECTOR);
    h2 = fnv1a(buf, 8 * SECTOR);
    printf("BLK read8 ret=%zd hash=0x%016llx\n", r,
           (unsigned long long)h2);

    /* Zero-length read/write and an overlong read are VFS/device boundaries:
     * zero bytes move no data; a read past the end is clamped to capacity. */
    memset(buf, 0, PAGE);
    errno = 0;
    r = pread(fd, buf, 0, 4 * SECTOR);
    printf("BLK zero-read ret=%zd errno=%d\n", r, errno);
    check("zero-read-ok", r == 0 && errno == 0);

    memset(buf, 0xa5, 2 * SECTOR);
    errno = 0;
    r = pwrite(fd, buf, 0, 4 * SECTOR);
    printf("BLK zero-write ret=%zd errno=%d\n", r, errno);
    check("zero-write-ok", r == 0 && errno == 0);

    memset(buf, 0, 4 * PAGE);
    r = pread(fd, buf, (NSECTORS + 1) * SECTOR, 0);
    h1 = fnv1a(buf, NSECTORS * SECTOR);
    printf("BLK read-overlong ret=%zd hash=0x%016llx\n", r,
           (unsigned long long)h1);

    for (i = 0; i < (int)SECTOR; i++)
        buf[i] = (unsigned char)((i * 29 + 7) & 0xff);
    r = pwrite(fd, buf, SECTOR, 10 * SECTOR);
    memset(buf2, 0, PAGE);
    ssize_t rr = pread(fd, buf2, SECTOR, 10 * SECTOR);
    check("write1", r == (ssize_t)SECTOR && rr == (ssize_t)SECTOR &&
          memcmp(buf, buf2, SECTOR) == 0);

    for (i = 0; i < 4 * (int)SECTOR; i++)
        buf[i] = (unsigned char)((i * 53 + 11) & 0xff);
    r = pwrite(fd, buf, 4 * SECTOR, 12 * SECTOR);
    memset(buf2, 0, PAGE);
    rr = pread(fd, buf2, 4 * SECTOR, 12 * SECTOR);
    check("write4", r == (ssize_t)(4 * SECTOR) &&
          rr == (ssize_t)(4 * SECTOR) &&
          memcmp(buf, buf2, 4 * SECTOR) == 0);

    check("fsync", fsync(fd) == 0);

    /* 129 sectors from a page-aligned buffer: the first bvec ends at the 64 KiB
     * page boundary and the second is the remainder, both whole sectors. */
    for (i = 0; i < 129 * (int)SECTOR; i++)
        buf[i] = (unsigned char)((i * 71 + 23) & 0xff);
    r = pwrite(fd, buf, 129 * SECTOR, 64 * SECTOR);
    memset(buf2, 0, 3 * PAGE);
    rr = pread(fd, buf2, 129 * SECTOR, 64 * SECTOR);
    printf("BLK long-cross-write ret=%zd read=%zd match=%d\n", r, rr,
           (r == (ssize_t)(129 * SECTOR) && rr == (ssize_t)(129 * SECTOR) &&
            memcmp(buf, buf2, 129 * SECTOR) == 0) ? 1 : 0);
    check("long-cross-write",
          r == (ssize_t)(129 * SECTOR) && rr == (ssize_t)(129 * SECTOR) &&
          memcmp(buf, buf2, 129 * SECTOR) == 0);

    {
        struct iovec riov[2];
        memset(map + 4 * PAGE, 0, 2 * PAGE);
        riov[0].iov_base = map + 4 * PAGE;
        riov[0].iov_len = SECTOR;
        riov[1].iov_base = map + 5 * PAGE;
        riov[1].iov_len = 2 * SECTOR;
        r = preadv(fd, riov, 2, 64 * SECTOR);
        printf("BLK legal-preadv ret=%zd match=%d\n", r,
               (r == (ssize_t)(3 * SECTOR) &&
                memcmp(riov[0].iov_base, buf, SECTOR) == 0 &&
                memcmp(riov[1].iov_base, buf + SECTOR, 2 * SECTOR) == 0) ? 1 : 0);
        check("legal-preadv",
              r == (ssize_t)(3 * SECTOR) &&
              memcmp(riov[0].iov_base, buf, SECTOR) == 0 &&
              memcmp(riov[1].iov_base, buf + SECTOR, 2 * SECTOR) == 0);
    }

    memset(buf, 0xa5, 2 * SECTOR);
    errno = 0;
    r = pwrite(fd, buf, 256, 0);
    printf("BLK bad-len-write ret=%zd errno=%d\n", r, errno);
    check("bad-len-write-einval", r == -1 && errno == EINVAL);
    memset(buf2, 0, PAGE);
    rr = pread(fd, buf2, SECTOR, 0);
    h1 = fnv1a(buf2, SECTOR);
    printf("BLK after-bad-len-write hash=0x%016llx ret=%zd\n",
           (unsigned long long)h1, rr);

    errno = 0;
    r = pread(fd, buf, 520, 0);
    printf("BLK bad-len-read ret=%zd errno=%d\n", r, errno);
    check("bad-len-read-einval", r == -1 && errno == EINVAL);

    errno = 0;
    r = pread(fd, buf, SECTOR, 256);
    printf("BLK bad-pos-read ret=%zd errno=%d\n", r, errno);
    check("bad-pos-read-einval", r == -1 && errno == EINVAL);

    /* Unaligned write offset spanning sectors 4 and 5: rejected, unchanged. */
    {
        uint64_t b4 = 0, b5 = 0, a4 = 0, a5 = 0;
        int werr;

        memset(buf2, 0, PAGE);
        rr = pread(fd, buf2, SECTOR, 4 * SECTOR);
        if (rr == (ssize_t)SECTOR)
            b4 = fnv1a(buf2, SECTOR);
        memset(buf2, 0, PAGE);
        rr = pread(fd, buf2, SECTOR, 5 * SECTOR);
        if (rr == (ssize_t)SECTOR)
            b5 = fnv1a(buf2, SECTOR);
        memset(buf, 0xa5, SECTOR);
        errno = 0;
        r = pwrite(fd, buf, SECTOR, 4 * SECTOR + 256);
        werr = errno;
        memset(buf2, 0, PAGE);
        rr = pread(fd, buf2, SECTOR, 4 * SECTOR);
        if (rr == (ssize_t)SECTOR)
            a4 = fnv1a(buf2, SECTOR);
        memset(buf2, 0, PAGE);
        rr = pread(fd, buf2, SECTOR, 5 * SECTOR);
        if (rr == (ssize_t)SECTOR)
            a5 = fnv1a(buf2, SECTOR);
        printf("BLK bad-pos-write ret=%zd errno=%d unchanged=%d\n", r, werr,
               (b4 != 0 && b4 == a4 && b5 != 0 && b5 == a5) ? 1 : 0);
        check("bad-pos-write-einval", r == -1 && werr == EINVAL);
        check("bad-pos-write-untouched",
              b4 != 0 && b4 == a4 && b5 != 0 && b5 == a5);
    }

    /* Misaligned buffer (8-byte aligned, not sector aligned) spanning two
     * 64 KiB pages: 65528 bytes in the first bvec and 520 in the second,
     * total 129 sectors; the request must be rejected without touching the
     * medium. */
    {
        unsigned char *mis = map + 8;
        unsigned long len = 129 * SECTOR;
        unsigned long j;

        for (j = 0; j < len; j++)
            mis[j] = (unsigned char)((j * 97 + 15) & 0xff);

        memset(buf2, 0, PAGE);
        /* Snapshot the target in two reads via the aligned buffer. */
        uint64_t before_a = 0, before_b = 0, after_a = 0, after_b = 0;
        rr = pread(fd, buf, 8 * SECTOR, 20 * SECTOR);
        if (rr == (ssize_t)(8 * SECTOR))
            before_a = fnv1a(buf, 8 * SECTOR);
        rr = pread(fd, buf, (129 - 8) * SECTOR, 28 * SECTOR);
        if (rr == (ssize_t)(121 * SECTOR))
            before_b = fnv1a(buf, 121 * SECTOR);

        errno = 0;
        r = pwrite(fd, mis, len, 20 * SECTOR);
        int werr = errno;
        rr = pread(fd, buf, 8 * SECTOR, 20 * SECTOR);
        if (rr == (ssize_t)(8 * SECTOR))
            after_a = fnv1a(buf, 8 * SECTOR);
        rr = pread(fd, buf, (129 - 8) * SECTOR, 28 * SECTOR);
        if (rr == (ssize_t)(121 * SECTOR))
            after_b = fnv1a(buf, 121 * SECTOR);
        printf("BLK bad-buf-write ret=%zd errno=%d unchanged=%d\n",
               r, werr, (before_a == after_a && before_b == after_b) ? 1 : 0);
        check("bad-buf-write-einval", r == -1 && werr == EINVAL);
        check("bad-buf-write-untouched",
              before_a == after_a && before_b == after_b);
    }

    /* Two 256-byte iovec segments: total 512 bytes, each segment not a whole
     * sector. */
    {
        struct iovec iov[2];
        uint64_t before = 0, after = 0;

        memset(buf2, 0, PAGE);
        rr = pread(fd, buf2, SECTOR, 160 * SECTOR);
        if (rr == (ssize_t)SECTOR)
            before = fnv1a(buf2, SECTOR);
        memset(buf, 0x5c, 2 * SECTOR);
        memset(buf2, 0x5c, 2 * SECTOR);
        iov[0].iov_base = buf;
        iov[0].iov_len = 256;
        iov[1].iov_base = buf2;
        iov[1].iov_len = 256;
        errno = 0;
        r = pwritev(fd, iov, 2, 160 * SECTOR);
        int werr = errno;
        memset(buf2, 0, PAGE);
        rr = pread(fd, buf2, SECTOR, 160 * SECTOR);
        if (rr == (ssize_t)SECTOR)
            after = fnv1a(buf2, SECTOR);
        printf("BLK split-iov-write ret=%zd errno=%d\n", r, werr);
        check("split-iov-write-einval", r == -1 && werr == EINVAL);
        check("split-iov-write-untouched", before != 0 && before == after);
    }

    /* Out-of-range write must fail and a read at the end returns 0. */
    memset(buf, 0x3c, 4 * SECTOR);
    errno = 0;
    r = pwrite(fd, buf, 2 * SECTOR, NSECTORS * SECTOR);
    printf("BLK eod-write ret=%zd errno=%d\n", r, errno);
    check("eod-write-fails", r == -1);

    memset(buf, 0, PAGE);
    errno = 0;
    r = pread(fd, buf, SECTOR, NSECTORS * SECTOR);
    printf("BLK eod-read ret=%zd errno=%d\n", r, errno);
    check("eod-read-zero", r == 0);

    printf("BLK end fails=%d\n", fails);
    close(fd);
    return fails ? 1 : 0;
}
"""


class SetupError(RuntimeError):
    """Missing prerequisite (exit 2)."""


def image_root() -> Path:
    return linux_paths.linux_build_dir().parent / "blk-sector-image"


def build_root() -> Path:
    return image_root() / "build"


def image_dir() -> Path:
    return image_root() / "image"


def image_cpio() -> Path:
    return image_dir() / "initramfs.cpio"


def raw_image() -> Path:
    return image_dir() / "blk.img"


def tool(name: str) -> Path:
    path = linux_paths.toolchain_bin() / name
    if not path.is_file():
        raise SetupError(f"{path} not found — run 'make install-host' first")
    return path


def musl_dir() -> Path:
    musl = linux_paths.linux_source_dir().parent / "musl"
    for rel in ("lib/crt1.o", "lib/libc.a"):
        if not (musl / rel).is_file():
            raise SetupError(f"{musl / rel} not found — run 'make build-musl' first")
    return musl


def include_flags(musl: Path) -> list[str]:
    return [f"-I{musl / 'arch' / 'dadao'}", f"-I{musl / 'arch' / 'generic'}",
            f"-I{musl / 'obj' / 'include'}", f"-I{musl / 'include'}"]


def run(cmd: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run([str(c) for c in cmd], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True)
    if proc.returncode != 0:
        raise SetupError(f"command failed (rc={proc.returncode}): "
                         f"{' '.join(str(c) for c in cmd)}\n{proc.stdout}")
    return proc


def builtins_archive() -> Path:
    proc = subprocess.run([str(tool("clang")), f"--target={TARGET}",
                           "-rtlib=compiler-rt", "-print-libgcc-file-name"],
                          capture_output=True, text=True)
    path = Path(proc.stdout.strip())
    if proc.returncode != 0 or not path.is_file():
        raise SetupError("target builtins archive not found — run 'make install-host'")
    return path


def build_program(musl: Path) -> Path:
    build_root().mkdir(parents=True, exist_ok=True)
    src = build_root() / "blk_init.c"
    obj = build_root() / "blk_init.o"
    elf = build_root() / "blk_init"
    src.write_text(PROBE_C)
    run([tool("clang"), f"--target={TARGET}", "-O1", "-nostdinc",
         "-ffile-prefix-map=" + str(_REPO) + "=.",
         *include_flags(musl), "-c", str(src), "-o", str(obj)], cwd=_REPO)
    run([tool("ld.lld"), musl / "lib" / "crt1.o", obj,
         "--start-group", musl / "lib" / "libc.a", builtins_archive(),
         "--end-group", "-o", str(elf)], cwd=_REPO)
    elf.chmod(0o755)
    return elf


def check_static_elf(elf: Path, musl: Path) -> list[tuple[str, str, str, bool]]:
    info = musl_elf.parse_elf(elf)
    return [
        ("ELF class", "2", str(info["ei_class"]), info["ei_class"] == 2),
        ("ELF data (big endian)", "2", str(info["ei_data"]), info["ei_data"] == 2),
        ("ELF type (static ET_EXEC)", "2", str(info["e_type"]), info["e_type"] == 2),
        ("e_machine EM_DADAO", "0x0da0", f"0x{info['e_machine']:04x}",
         info["e_machine"] == musl_elf.EM_DADAO),
        ("no PT_INTERP", "absent",
         "present" if any(p["type"] == 3 for p in info["phdrs"]) else "absent",
         not any(p["type"] == 3 for p in info["phdrs"])),
        ("no PT_DYNAMIC", "absent",
         "present" if any(p["type"] == 2 for p in info["phdrs"]) else "absent",
         not any(p["type"] == 2 for p in info["phdrs"])),
        ("libc.a present", "lib/libc.a", str(musl / "lib" / "libc.a"),
         (musl / "lib" / "libc.a").is_file()),
    ]


def errno_value(musl: Path, name: str) -> int:
    for rel in ("obj/include/bits/errno.h", "arch/dadao/bits/errno.h",
                "arch/generic/bits/errno.h"):
        path = musl / rel
        if not path.is_file():
            continue
        m = re.search(rf"^#define\s+{name}\s+(\d+)",
                      path.read_text(encoding="utf-8"), re.M)
        if m:
            return int(m.group(1))
    raise SetupError(f"cannot derive {name} from the musl headers")


def build_cpio(elf_bytes: bytes) -> bytes:
    entries = [
        newc.Entry(".", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev", newc.MODE_DIR, "dir", b""),
        newc.Entry("dev/console", newc.MODE_CHARDEV, "chardev", b"", 240, 0),
        newc.Entry("sys", newc.MODE_DIR, "dir", b""),
        newc.Entry("init", newc.MODE_FILE, "file", elf_bytes),
    ]
    entries.sort(key=lambda entry: entry.name)
    encoded = [
        newc._newc_entry(entry.name, index + 1, entry.mode, entry.data,
                         nlink=(2 if entry.kind == "dir" else 1), mtime=0,
                         rdevmajor=entry.rdevmajor, rdevminor=entry.rdevminor)
        for index, entry in enumerate(entries)
    ]
    encoded.append(newc._newc_entry(newc.CPIO_TRAILER, 0, 0, b"", nlink=1, mtime=0))
    return b"".join(encoded)


def initial_pattern() -> bytes:
    return bytes((i * 131 + 17) & 0xff for i in range(IMAGE_BYTES))


def current_initramfs_source() -> str | None:
    config = linux_paths.linux_build_dir() / ".config"
    if not config.is_file():
        return None
    m = re.search(r'^CONFIG_INITRAMFS_SOURCE="([^"]*)"', config.read_text(encoding="utf-8"),
                  re.M)
    return m.group(1) if m else None


def build_image() -> dict:
    musl = musl_dir()
    elf = build_program(musl)
    checks = check_static_elf(elf, musl)
    failed = 0
    for name, expected, actual, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] static ELF: {name} | "
              f"期望={expected} 实际={actual}")
        failed += 0 if ok else 1
    if failed:
        raise SetupError(f"{failed}/{len(checks)} static ELF checks failed")

    image_dir().mkdir(parents=True, exist_ok=True)
    image_cpio().write_bytes(build_cpio(elf.read_bytes()))
    raw_image().write_bytes(initial_pattern())

    if not (linux_paths.linux_build_dir() / ".config").is_file():
        rc = subprocess.call([sys.executable,
                              str(_REPO / "kernel" / "tools" / "linux" / "make_defconfig.py"),
                              "--jobs", JOBS], cwd=str(_REPO))
        if rc != 0:
            raise SetupError(f"make_defconfig failed (rc={rc})")
    previous = current_initramfs_source()

    lines = list(pins.config_lines(CONFIG_PINS))
    lines += [K6_SHELL_LINE, f'CONFIG_INITRAMFS_SOURCE="{image_cpio()}"']
    rc = defconfig.apply_config_lines(lines)
    if rc != 0:
        raise SetupError(f"applying the image config slice failed (rc={rc})")
    try:
        build = subprocess.call(
            [sys.executable, str(_REPO / "kernel" / "tools" / "linux" / "make_vmlinux.py"),
             "--jobs", JOBS, "--skip-code-range"], cwd=str(_REPO))
    finally:
        restore = previous if previous else str(
            linux_paths.linux_initramfs_dir() / "initramfs.cpio")
        defconfig.apply_config_lines([f'CONFIG_INITRAMFS_SOURCE="{restore}"'])
    if build != 0:
        raise SetupError(f"kernel build failed (rc={build})")

    manifest = {
        "einval": errno_value(musl, "EINVAL"),
        "cpio_sha256": hashlib.sha256(image_cpio().read_bytes()).hexdigest(),
    }
    import json
    (image_dir() / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def firmware() -> str:
    k0.load_contract()
    if not k0.ABI:
        raise SetupError("the boot contract is empty — cannot build the bootrom")
    scratch = image_root() / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    return k0.build_firmware(str(scratch / "bootrom"), name="bootrom_blkp.bin")


def boot(tag: str) -> tuple[int, str]:
    vmlinux = linux_paths.linux_build_dir() / "vmlinux"
    if not vmlinux.is_file():
        raise SetupError(f"{vmlinux} missing — the kernel build did not produce it")
    qemu = linux_paths.toolchain_bin() / "qemu-system-dadao"
    if not os.access(qemu, os.X_OK):
        raise SetupError(f"{qemu} missing — run 'make install-host'")
    cmd = [str(qemu), "-machine",
           f"kaiwu-vast,bootrom-image={firmware()},blk-drive=blk0",
           "-drive", f"if=none,file={raw_image()},format=raw,id=blk0",
           "-display", "none", "-serial", "none",
           "-chardev", "stdio,id=semi",
           "-semihosting-config", "enable=on,target=native,chardev=semi",
           "-kernel", str(vmlinux)]
    try:
        proc = subprocess.run(cmd, cwd=str(_REPO), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=TIMEOUT_QEMU)
        rc = proc.returncode & 0xFF
        text = (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        rc = 124
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode(errors="replace")
        text = out
    log = image_root() / "log"
    log.mkdir(parents=True, exist_ok=True)
    (log / f"{tag}.log").write_text(text, encoding="utf-8")
    return rc, text


def fnv1a(data: bytes) -> int:
    h = 14695981039346656037 & 0xffffffffffffffff
    for b in data:
        h ^= b
        h = (h * 1099511628211) & 0xffffffffffffffff
    return h


def parse_fields(text: str, prefix: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith(prefix):
            for token in line[len(prefix):].split():
                if "=" in token:
                    key, _, val = token.partition("=")
                    try:
                        out[key] = int(val, 0)
                    except ValueError:
                        pass
    return out


def judge(tag: str, rc: int, text: str, manifest: dict) -> list[tuple[str, str, str, bool]]:
    checks: list[tuple[str, str, str, bool]] = []
    checks.append((f"{tag}: kernel ran /init as init", "present",
                   "present" if "Run /init as init process" in text else "absent",
                   "Run /init as init process" in text))
    checks.append((f"{tag}: PID 1 exit status is the program status", "0",
                   str(rc), rc == 0))

    sysfs = parse_fields(text, "BLK sysfs")
    checks.append((f"{tag}: sysfs dma_alignment", SECTOR - 1,
                   str(sysfs.get("dma_alignment", "missing")),
                   sysfs.get("dma_alignment") == SECTOR - 1))
    checks.append((f"{tag}: sysfs logical_block_size", SECTOR,
                   str(sysfs.get("logical_block_size", "missing")),
                   sysfs.get("logical_block_size") == SECTOR))
    checks.append((f"{tag}: sysfs size", NSECTORS,
                   str(sysfs.get("size", "missing")),
                   sysfs.get("size") == NSECTORS))

    pattern = initial_pattern()
    read1 = parse_fields(text, "BLK read1")
    checks.append((f"{tag}: read1 ret", SECTOR, str(read1.get("ret", "missing")),
                   read1.get("ret") == SECTOR))
    checks.append((f"{tag}: read1 hash matches image",
                   f"0x{fnv1a(pattern[0:SECTOR]):016x}",
                   f"0x{read1.get('hash', -1) & 0xffffffffffffffff:016x}",
                   read1.get("hash") == fnv1a(pattern[0:SECTOR])))
    read8 = parse_fields(text, "BLK read8")
    checks.append((f"{tag}: read8 ret", 8 * SECTOR,
                   str(read8.get("ret", "missing")),
                   read8.get("ret") == 8 * SECTOR))
    checks.append((f"{tag}: read8 hash matches image",
                   f"0x{fnv1a(pattern[2 * SECTOR:10 * SECTOR]):016x}",
                   f"0x{read8.get('hash', -1) & 0xffffffffffffffff:016x}",
                   read8.get("hash") == fnv1a(pattern[2 * SECTOR:10 * SECTOR])))

    zero_read = parse_fields(text, "BLK zero-read")
    checks.append((f"{tag}: zero-read ret=0 errno=0", "0/0",
                   f"{zero_read.get('ret', 'missing')}/"
                   f"{zero_read.get('errno', 'missing')}",
                   zero_read.get("ret") == 0 and zero_read.get("errno") == 0))
    zero_write = parse_fields(text, "BLK zero-write")
    checks.append((f"{tag}: zero-write ret=0 errno=0", "0/0",
                   f"{zero_write.get('ret', 'missing')}/"
                   f"{zero_write.get('errno', 'missing')}",
                   zero_write.get("ret") == 0 and zero_write.get("errno") == 0))
    overlong = parse_fields(text, "BLK read-overlong")
    checks.append((f"{tag}: overlong read clamped to capacity", NSECTORS * SECTOR,
                   str(overlong.get("ret", "missing")),
                   overlong.get("ret") == NSECTORS * SECTOR))
    checks.append((f"{tag}: overlong read full image hash",
                   f"0x{fnv1a(pattern):016x}",
                   f"0x{overlong.get('hash', -1) & 0xffffffffffffffff:016x}",
                   overlong.get("hash") == fnv1a(pattern)))

    check_map = parse_fields(text, "BLK check")
    for name in ("dma-alignment-is-lbs-minus-1", "size-sectors", "write1",
                 "write4", "fsync", "zero-read-ok", "zero-write-ok",
                 "long-cross-write", "legal-preadv",
                 "bad-len-write-einval", "bad-len-read-einval",
                 "bad-pos-read-einval", "bad-pos-write-einval",
                 "bad-pos-write-untouched",
                 "bad-buf-write-einval", "bad-buf-write-untouched",
                 "split-iov-write-einval", "split-iov-write-untouched",
                 "eod-write-fails", "eod-read-zero"):
        checks.append((f"{tag}: check {name}", 1,
                       str(check_map.get(name, "missing")),
                       check_map.get(name) == 1))

    long_write = parse_fields(text, "BLK long-cross-write")
    checks.append((f"{tag}: long-cross-write ret/read/match",
                   f"{129 * SECTOR}/{129 * SECTOR}/1",
                   f"{long_write.get('ret', 'missing')}/"
                   f"{long_write.get('read', 'missing')}/"
                   f"{long_write.get('match', 'missing')}",
                   long_write.get("ret") == 129 * SECTOR and
                   long_write.get("read") == 129 * SECTOR and
                   long_write.get("match") == 1))
    preadv = parse_fields(text, "BLK legal-preadv")
    checks.append((f"{tag}: legal-preadv ret/match", f"{3 * SECTOR}/1",
                   f"{preadv.get('ret', 'missing')}/"
                   f"{preadv.get('match', 'missing')}",
                   preadv.get("ret") == 3 * SECTOR and
                   preadv.get("match") == 1))

    einval = manifest["einval"]
    for line_name in ("bad-len-write", "bad-len-read", "bad-pos-read"):
        f = parse_fields(text, f"BLK {line_name}")
        checks.append((f"{tag}: {line_name} ret=-1 errno=EINVAL ({einval})",
                       f"-1/{einval}",
                       f"{f.get('ret', 'missing')}/{f.get('errno', 'missing')}",
                       f.get("ret") == -1 and f.get("errno") == einval))
    bad_pos_w = parse_fields(text, "BLK bad-pos-write")
    checks.append((f"{tag}: bad-pos-write ret=-1 errno=EINVAL/untouched",
                   f"-1/{einval}/1",
                   f"{bad_pos_w.get('ret', 'missing')}/"
                   f"{bad_pos_w.get('errno', 'missing')}/"
                   f"{bad_pos_w.get('unchanged', 'missing')}",
                   bad_pos_w.get("ret") == -1 and
                   bad_pos_w.get("errno") == einval and
                   bad_pos_w.get("unchanged") == 1))
    bad_buf = parse_fields(text, "BLK bad-buf-write")
    checks.append((f"{tag}: bad-buf-write ret=-1 errno=EINVAL and untouched",
                   f"-1/{einval}/1",
                   f"{bad_buf.get('ret', 'missing')}/"
                   f"{bad_buf.get('errno', 'missing')}/"
                   f"{bad_buf.get('unchanged', 'missing')}",
                   bad_buf.get("ret") == -1 and bad_buf.get("errno") == einval
                   and bad_buf.get("unchanged") == 1))
    split = parse_fields(text, "BLK split-iov-write")
    checks.append((f"{tag}: split-iov-write ret=-1 errno=EINVAL",
                   f"-1/{einval}",
                   f"{split.get('ret', 'missing')}/{split.get('errno', 'missing')}",
                   split.get("ret") == -1 and split.get("errno") == einval))
    eod = parse_fields(text, "BLK eod-write")
    checks.append((f"{tag}: eod-write rc=-1", -1, str(eod.get("ret", "missing")),
                   eod.get("ret") == -1))

    after = parse_fields(text, "BLK after-bad-len-write")
    checks.append((f"{tag}: sector 0 untouched after bad-len-write",
                   f"0x{fnv1a(pattern[0:SECTOR]):016x}",
                   f"0x{after.get('hash', -1) & 0xffffffffffffffff:016x}",
                   after.get("hash") == fnv1a(pattern[0:SECTOR])))

    compact = [line.strip() for line in text.splitlines()
               if line.strip() == "BLK end fails=0"]
    checks.append((f"{tag}: BLK end fails=0", 1, len(compact), len(compact) == 1))
    bad = [line.strip() for line in text.splitlines()
           if re.search(r"(panic|Kernel panic|Attempted to kill init|"
                        r"BUG:|Oops|Segmentation fault|Illegal instruction|"
                        r"BLK FAIL|BLK end fails=[1-9])", line)]
    checks.append((f"{tag}: no failure text", [], bad, not bad))

    # Host-side image checks: only the valid test writes changed the image.
    raw = raw_image().read_bytes()
    checks.append((f"{tag}: image size unchanged", len(pattern), len(raw),
                   len(raw) == len(pattern)))
    want10 = bytes((i * 29 + 7) & 0xff for i in range(SECTOR))
    checks.append((f"{tag}: host sector 10 written", "match",
                   "match" if raw[10 * SECTOR:11 * SECTOR] == want10 else "diff",
                   raw[10 * SECTOR:11 * SECTOR] == want10))
    want12 = bytes((i * 53 + 11) & 0xff for i in range(4 * SECTOR))
    checks.append((f"{tag}: host sectors 12..15 written", "match",
                   "match" if raw[12 * SECTOR:16 * SECTOR] == want12 else "diff",
                   raw[12 * SECTOR:16 * SECTOR] == want12))
    want_long = bytes((i * 71 + 23) & 0xff for i in range(129 * SECTOR))
    checks.append((f"{tag}: host sectors 64..192 written", "match",
                   "match" if raw[64 * SECTOR:193 * SECTOR] == want_long
                   else "diff",
                   raw[64 * SECTOR:193 * SECTOR] == want_long))
    keep = [(0, 10), (11, 12), (16, 64), (193, NSECTORS)]
    for start, end in keep:
        checks.append((f"{tag}: host sectors {start}..{end - 1} untouched",
                       "match",
                       "match" if raw[start * SECTOR:end * SECTOR] ==
                       pattern[start * SECTOR:end * SECTOR] else "diff",
                       raw[start * SECTOR:end * SECTOR] ==
                       pattern[start * SECTOR:end * SECTOR]))
    return checks


def report(checks: list[tuple[str, str, str, bool]]) -> int:
    failed = 0
    for name, expected, actual, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} | 期望={expected} 实际={actual}")
        failed += 0 if ok else 1
    return failed


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--boots", type=int, default=1,
                        help="consecutive boots of the same image (default 1)")
    parser.add_argument("--no-boot", action="store_true",
                        help="build the image and assert the ELF, do not boot")
    parser.add_argument("--tag", default="run",
                        help="log-name prefix (one log per boot: <tag>-<n>.log)")
    args = parser.parse_args()

    try:
        manifest = build_image()
        if args.no_boot:
            print("blk_sector_probe: PASS (image built; boots skipped)")
            return 0
        fails = 0
        for index in range(args.boots):
            tag = f"{args.tag}-{index + 1}"
            rc, text = boot(tag)
            checks = judge(tag, rc, text, manifest)
            bad = report(checks)
            print(f"[INFO] {tag}: qemu rc={rc}; "
                  f"{len(checks) - bad}/{len(checks)} checks passed; "
                  f"log {image_root() / 'log' / (tag + '.log')}")
            fails += bad
        if fails:
            print(f"blk_sector_probe: FAIL ({fails} check(s) across "
                  f"{args.boots} boot(s))")
            return 1
        print(f"blk_sector_probe: PASS ({args.boots}/{args.boots} boots)")
        return 0
    except SetupError as exc:
        print(f"blk_sector_probe: SETUP ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
