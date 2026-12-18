// dadao_tsi_host -- host-side TSI/semihosting tool for Kaiwu-Tiny .
//
// Flow (spec):
//   1. optional --load=<file>@<offset> payload writes (offset from SRAM base)
//   2. VERSION = 1
//   3. MAILBOX low half 0x0000ADAD, then high half 0xDADA0000 (last commit)
//   4. poll tohost; service device 0xFF / cmd 0 semihosting requests
//   5. SYS_EXIT / SYS_EXIT_EXTENDED decide the host process exit status
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cerrno>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include <unistd.h>

#include "dadao_memif.h"
#include "dadao_semi.h"
#include "tsi_transport.h"

namespace {

struct load_spec_t {
  std::string path;
  uint64_t offset;
};

struct read_spec_t {
  uint64_t offset;
  size_t len;
};

struct wait_word_spec_t {
  uint64_t offset;
  size_t len;
  int timeout_ms;
};

struct write_record_t {
  uint64_t addr;
  std::string path;
  uint64_t file_offset;
  uint64_t len;
  std::string label;
};

void usage(FILE* out) {
  std::fprintf(
      out,
      "usage: dadao_tsi_host --transport=<spec> [options]\n"
      "\n"
      "  --profile=<tiny|vast>        writable-window profile (default tiny)\n"
      "  --window=<name>              profile window used for load/read/write\n"
      "                               (vast: smon|hmon|ddr; default hmon)\n"
      "  --transport=mock:<file>      flat file image (tests; see --mock-base/-size)\n"
      "  --transport=uart:<tty>:<baud> TSI over testchipip UART\n"
      "  --load=<file>@<offset>       write payload at window base+offset and\n"
      "                               release (repeatable; 0x or decimal)\n"
      "  --rearm                      before --load, revoke the previous\n"
      "                               release (clear MAILBOX/VERSION,\n"
      "                               EXIT_BLOCK, tohost/fromhost) and wait for\n"
      "                               the clear to cross the link; then payload\n"
      "                               -> VERSION -> MAILBOX re-releases the hart\n"
      "  --settle-probe=<off>@<len>   poll one read until it succeeds; print\n"
      "                               'SETTLE <ms> <hex>' and continue\n"
      "  --settle-timeout-ms=<n>      settle probe deadline (default 120000)\n"
      "  --settle-interval-ms=<n>     sleep between settle attempts (default 20)\n"
      "  --wait-exit=<off>@<ms>       after release, poll 16 B at window+off\n"
      "                               until the first 8 B are non-zero; print\n"
      "                               'EXITBLOCK <reason> <code>' and exit 0\n"
      "                               (timeout exits 3)\n"
      "  --write=<file>@<offset>      raw window write at base+offset, no\n"
      "                               release (repeatable; 4-byte aligned)\n"
      "  --read=<offset>@<len>        read len bytes from window base+offset and\n"
      "                               print one READ line, then exit 0\n"
      "                               (4-byte aligned; repeatable)\n"
      "  --trace=<file>               log TSI reads/writes (R/W addr len)\n"
      "  --uart-timeout-ms=<n>        per-word UART timeout (default 10000)\n"
      "  --mock-base=<addr>           mock transport base (default Tiny SRAM)\n"
      "  --mock-size=<n>              mock transport size (default 256 KiB)\n"
      "  --mock-region=<base>:<size>:<file_off>  mock map region (repeatable;\n"
      "                               replaces the single --mock-base/-size map)\n"
      "  --linux-kernel=<file>        load a raw/ELF kernel to PA 0x100000 and\n"
      "                               write the 15-field boot info at PA 0x10000\n"
      "                               (implies release; requires --profile=vast)\n"
      "  --linux-initramfs=<file>     cpio newc archive at PA 0x4000000\n"
      "                               (requires --linux-kernel)\n"
      "  --linux-no-release           linux load without VERSION/MAILBOX release\n"
      "  --verify                     read back and compare every written region\n"
      "                               (prints VERIFY lines; mismatch exits non-zero)\n"
      "  --read-md5=<offset>@<len>    read and print 'MD5 <addr> <len> <md5>'\n"
      "                               (4-byte aligned; repeatable; exits after reads)\n"
      "  --wait-word=<off>@<len>@<ms> poll window+off until any byte is non-zero;\n"
      "                               print 'WORD <addr> <len> <hex>' (timeout 3)\n"
      "  --allow-system               enable SYS_SYSTEM (documented risk)\n"
      "  --semihost-vast              serve the Vast FPGA semihosting mailbox\n"
      "                               (hmon SRAM +0x1800) over TSI until exit\n"
      "  --semihost-input=<file>      fixed script mode: feed READC from <file>\n"
      "                               (set '--semihost-vast'; default is\n"
      "                               interactive terminal stdio)\n"
      "  --semihost-interactive       force interactive terminal stdio\n"
      "  --semihost-timeout-ms=<n>    idle-request timeout (0=off); timeout\n"
      "                               exits 5 with an explicit TIMEOUT line\n"
      "  --exit-after-release         load + VERSION + MAILBOX, then exit 0\n"
      "  -h, --help                   show this help\n"
      "\n"
      "Exit status: SYS_EXIT/SYS_EXIT_EXTENDED propagate the guest code;\n"
      "host-side protocol/address errors exit 1 or 2 with a message;\n"
      "a DESYNC (uart timeout / tty closed / response overrun) exits 4 --\n"
      "the frame is never retried; the runner must re-program the bitstream;\n"
      "a semihost idle timeout exits 5 (see --semihost-timeout-ms).\n");
}

uint64_t parse_number(const std::string& text, const char* what) {
  if (text.empty()) throw std::runtime_error(std::string(what) + ": empty value");
  char* end = nullptr;
  errno = 0;
  unsigned long long value = std::strtoull(text.c_str(), &end, 0);
  if (errno != 0 || end == text.c_str() || *end != '\0') {
    throw std::runtime_error(std::string(what) + ": not a number: " + text);
  }
  return value;
}

load_spec_t parse_load(const std::string& arg, const char* option) {
  size_t at = arg.rfind('@');
  if (at == std::string::npos || at == 0 || at + 1 == arg.size()) {
    throw std::runtime_error(std::string(option) + " wants <file>@<offset>: " + arg);
  }
  return load_spec_t{arg.substr(0, at),
                     parse_number(arg.substr(at + 1), option)};
}

read_spec_t parse_read(const std::string& arg) {
  size_t at = arg.find('@');
  if (at == std::string::npos || at == 0 || at + 1 == arg.size()) {
    throw std::runtime_error("--read wants <offset>@<len>: " + arg);
  }
  uint64_t offset = parse_number(arg.substr(0, at), "--read offset");
  uint64_t len = parse_number(arg.substr(at + 1), "--read length");
  if (len == 0 || len > SIZE_MAX) {
    throw std::runtime_error("--read length out of range: " + arg);
  }
  return read_spec_t{offset, static_cast<size_t>(len)};
}

void check_range(const dadao::machine_profile_t& profile, uint64_t offset,
                 size_t len, const char* option) {
  // Bounds-check the offset before adding the window base so a wrapping
  // offset can never land back inside a window.
  if (offset > profile.size() || len > profile.size() - offset) {
    throw dadao::address_error(std::string(option) + ": " +
                               std::to_string(len) + " bytes at offset " +
                               std::to_string(offset) + " is outside " +
                               (profile.name == "tiny"
                                    ? std::string("the Tiny SRAM (no transfer started)")
                                    : (profile.name + " writable window(s): " +
                                       profile.windows_text() +
                                       " (no transfer started)")));
  }
  if ((offset % 4) != 0 || (len % 4) != 0) {
    throw std::runtime_error(std::string(option) +
                             ": address/length must be 4-byte aligned");
  }
}

uint64_t file_size(const std::string& path) {
  std::ifstream in(path, std::ios::binary | std::ios::ate);
  if (!in) throw std::runtime_error("cannot open file " + path);
  std::streamoff end = in.tellg();
  if (end < 0) throw std::runtime_error("cannot size file " + path);
  return static_cast<uint64_t>(end);
}

// MD5 (RFC 1321) for the readback md5 lines.  No external dependency.
class md5_t {
 public:
  md5_t() { init(); }
  void update(const void* data, size_t len) {
    const uint8_t* p = static_cast<const uint8_t*>(data);
    bits_ += static_cast<uint64_t>(len) * 8;
    while (len > 0) {
      size_t n = std::min(len, sizeof(buf_) - used_);
      std::memcpy(buf_ + used_, p, n);
      used_ += n;
      p += n;
      len -= n;
      if (used_ == sizeof(buf_)) {
        transform(buf_);
        used_ = 0;
      }
    }
  }
  std::string hex() {
    uint64_t saved_bits = bits_;
    uint8_t pad[64] = {0x80};
    size_t padlen = used_ < 56 ? 56 - used_ : 120 - used_;
    update(pad, padlen);
    uint8_t lenbytes[8];
    for (int i = 0; i < 8; i++)
      lenbytes[i] = static_cast<uint8_t>(saved_bits >> (8 * i));
    update(lenbytes, 8);
    static const char* kHex = "0123456789abcdef";
    std::string out;
    out.reserve(32);
    for (uint32_t word : state_) {
      for (int i = 0; i < 4; i++) {
        uint8_t b = static_cast<uint8_t>(word >> (8 * i));
        out.push_back(kHex[b >> 4]);
        out.push_back(kHex[b & 0xf]);
      }
    }
    return out;
  }

 private:
  void init() {
    state_[0] = 0x67452301u;
    state_[1] = 0xefcdab89u;
    state_[2] = 0x98badcfeu;
    state_[3] = 0x10325476u;
    bits_ = 0;
    used_ = 0;
  }
  static uint32_t rotl(uint32_t x, uint32_t n) {
    return (x << n) | (x >> (32 - n));
  }
  void transform(const uint8_t block[64]) {
    static const uint32_t kS[64] = {
        7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
        5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
        4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
        6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21};
    static const uint32_t kK[64] = {
        0xd76aa478u, 0xe8c7b756u, 0x242070dbu, 0xc1bdceeeu,
        0xf57c0fafu, 0x4787c62au, 0xa8304613u, 0xfd469501u,
        0x698098d8u, 0x8b44f7afu, 0xffff5bb1u, 0x895cd7beu,
        0x6b901122u, 0xfd987193u, 0xa679438eu, 0x49b40821u,
        0xf61e2562u, 0xc040b340u, 0x265e5a51u, 0xe9b6c7aau,
        0xd62f105du, 0x02441453u, 0xd8a1e681u, 0xe7d3fbc8u,
        0x21e1cde6u, 0xc33707d6u, 0xf4d50d87u, 0x455a14edu,
        0xa9e3e905u, 0xfcefa3f8u, 0x676f02d9u, 0x8d2a4c8au,
        0xfffa3942u, 0x8771f681u, 0x6d9d6122u, 0xfde5380cu,
        0xa4beea44u, 0x4bdecfa9u, 0xf6bb4b60u, 0xbebfbc70u,
        0x289b7ec6u, 0xeaa127fau, 0xd4ef3085u, 0x04881d05u,
        0xd9d4d039u, 0xe6db99e5u, 0x1fa27cf8u, 0xc4ac5665u,
        0xf4292244u, 0x432aff97u, 0xab9423a7u, 0xfc93a039u,
        0x655b59c3u, 0x8f0ccc92u, 0xffeff47du, 0x85845dd1u,
        0x6fa87e4fu, 0xfe2ce6e0u, 0xa3014314u, 0x4e0811a1u,
        0xf7537e82u, 0xbd3af235u, 0x2ad7d2bbu, 0xeb86d391u};
    uint32_t m[16];
    for (int i = 0; i < 16; i++) {
      m[i] = static_cast<uint32_t>(block[i * 4]) |
             (static_cast<uint32_t>(block[i * 4 + 1]) << 8) |
             (static_cast<uint32_t>(block[i * 4 + 2]) << 16) |
             (static_cast<uint32_t>(block[i * 4 + 3]) << 24);
    }
    uint32_t a = state_[0], b = state_[1], c = state_[2], d = state_[3];
    for (uint32_t i = 0; i < 64; i++) {
      uint32_t f, g;
      if (i < 16) {
        f = (b & c) | (~b & d);
        g = i;
      } else if (i < 32) {
        f = (d & b) | (~d & c);
        g = (5 * i + 1) % 16;
      } else if (i < 48) {
        f = b ^ c ^ d;
        g = (3 * i + 5) % 16;
      } else {
        f = c ^ (b | ~d);
        g = (7 * i) % 16;
      }
      uint32_t tmp = d;
      d = c;
      c = b;
      b = b + rotl(a + f + kK[i] + m[g], kS[i]);
      a = tmp;
    }
    state_[0] += a;
    state_[1] += b;
    state_[2] += c;
    state_[3] += d;
  }

  uint32_t state_[4];
  uint64_t bits_;
  uint8_t buf_[64];
  size_t used_;
};

struct progress_t {
  std::string label;
  uint64_t total;
  uint64_t done = 0;
  uint64_t next_mark = 1u << 20;
  bool enabled;
  progress_t(std::string l, uint64_t t)
      : label(std::move(l)), total(t), enabled(t >= (1u << 20)) {}
  void add(uint64_t n) {
    done += n;
    if (!enabled) return;
    if (done >= next_mark || done == total) {
      std::fprintf(stderr, "dadao_tsi_host: %s progress %llu/%llu bytes\n",
                   label.c_str(),
                   static_cast<unsigned long long>(done),
                   static_cast<unsigned long long>(total));
      while (next_mark <= done) next_mark += (1u << 20);
    }
  }
};

void stream_write(dadao::dadao_memif_t& memif, uint64_t addr,
                  const std::string& path, uint64_t file_offset, uint64_t len,
                  const std::string& label) {
  if (len == 0) return;
  uint64_t total_size = file_size(path);
  if (file_offset > total_size || len > total_size - file_offset) {
    throw std::runtime_error(label + ": truncated input " + path +
                             " (want [" + std::to_string(file_offset) + ", +" +
                             std::to_string(len) + "), file is " +
                             std::to_string(total_size) + " bytes)");
  }
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error(label + ": cannot open " + path);
  in.seekg(static_cast<std::streamoff>(file_offset));
  std::vector<uint8_t> buf(64 * 1024);
  progress_t prog(label, len);
  auto start = std::chrono::steady_clock::now();
  uint64_t done = 0;
  while (done < len) {
    size_t want = static_cast<size_t>(
        std::min<uint64_t>(buf.size(), len - done));
    in.read(reinterpret_cast<char*>(buf.data()),
            static_cast<std::streamsize>(want));
    if (in.gcount() != static_cast<std::streamsize>(want)) {
      throw std::runtime_error(label + ": short read / truncated input " +
                               path + " at offset " +
                               std::to_string(file_offset + done));
    }
    memif.write_bytes(static_cast<addr_t>(addr + done), want, buf.data());
    done += want;
    prog.add(want);
  }
  double sec = std::chrono::duration<double>(
                   std::chrono::steady_clock::now() - start)
                   .count();
  double kib_s = sec > 0 ? (static_cast<double>(len) / 1024.0) / sec : 0.0;
  std::fprintf(stderr,
               "dadao_tsi_host: %s wrote %llu bytes at 0x%llx in %.2f s "
               "(%.1f KiB/s)\n",
               label.c_str(), static_cast<unsigned long long>(len),
               static_cast<unsigned long long>(addr), sec, kib_s);
}

void stream_zero(dadao::dadao_memif_t& memif, uint64_t addr, uint64_t len,
                 const std::string& label) {
  if (len == 0) return;
  std::vector<uint8_t> zeros(64 * 1024, 0);
  progress_t prog(label + ".zero", len);
  auto start = std::chrono::steady_clock::now();
  uint64_t done = 0;
  while (done < len) {
    size_t want = static_cast<size_t>(
        std::min<uint64_t>(zeros.size(), len - done));
    memif.write_bytes(static_cast<addr_t>(addr + done), want, zeros.data());
    done += want;
    prog.add(want);
  }
  double sec = std::chrono::duration<double>(
                   std::chrono::steady_clock::now() - start)
                   .count();
  std::fprintf(stderr,
               "dadao_tsi_host: %s zeroed %llu bytes at 0x%llx in %.2f s\n",
               label.c_str(), static_cast<unsigned long long>(len),
               static_cast<unsigned long long>(addr), sec);
}

void verify_stream(dadao::dadao_memif_t& memif, uint64_t addr,
                   const std::string& path, uint64_t file_offset, uint64_t len,
                   const std::string& label) {
  if (len == 0) return;
  uint64_t total_size = file_size(path);
  if (file_offset > total_size || len > total_size - file_offset) {
    throw std::runtime_error(label + ": verify truncated input " + path);
  }
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error(label + ": verify cannot open " + path);
  in.seekg(static_cast<std::streamoff>(file_offset));
  std::vector<uint8_t> want_buf(64 * 1024), got_buf(64 * 1024);
  md5_t md5;
  auto start = std::chrono::steady_clock::now();
  uint64_t done = 0;
  while (done < len) {
    size_t n = static_cast<size_t>(std::min<uint64_t>(want_buf.size(), len - done));
    in.read(reinterpret_cast<char*>(want_buf.data()),
            static_cast<std::streamsize>(n));
    if (in.gcount() != static_cast<std::streamsize>(n))
      throw std::runtime_error(label + ": verify short read " + path);
    memif.read_bytes(static_cast<addr_t>(addr + done), n, got_buf.data());
    if (std::memcmp(want_buf.data(), got_buf.data(), n) != 0) {
      size_t i = 0;
      while (i < n && want_buf[i] == got_buf[i]) i++;
      throw std::runtime_error(
          label + ": VERIFY FAIL at address 0x" +
          [&] {
            char buf[32];
            std::snprintf(buf, sizeof(buf), "%llx",
                          static_cast<unsigned long long>(addr + done + i));
            return std::string(buf);
          }() +
          " got=0x" + [&] {
            char buf[8];
            std::snprintf(buf, sizeof(buf), "%02x", got_buf[i]);
            return std::string(buf);
          }() + " want=0x" + [&] {
            char buf[8];
            std::snprintf(buf, sizeof(buf), "%02x", want_buf[i]);
            return std::string(buf);
          }());
    }
    md5.update(got_buf.data(), n);
    done += n;
  }
  double sec = std::chrono::duration<double>(
                   std::chrono::steady_clock::now() - start)
                   .count();
  std::printf("VERIFY 0x%llx %llu %s OK md5=%s\n",
              static_cast<unsigned long long>(addr),
              static_cast<unsigned long long>(len), label.c_str(),
              md5.hex().c_str());
  std::fprintf(stderr,
               "dadao_tsi_host: verify %s %llu bytes at 0x%llx in %.2f s\n",
               label.c_str(), static_cast<unsigned long long>(len),
               static_cast<unsigned long long>(addr), sec);
}

void verify_zero(dadao::dadao_memif_t& memif, uint64_t addr, uint64_t len,
                 const std::string& label) {
  if (len == 0) return;
  std::vector<uint8_t> got(64 * 1024);
  std::vector<uint8_t> zeros(64 * 1024, 0);
  md5_t md5;
  uint64_t done = 0;
  while (done < len) {
    size_t n = static_cast<size_t>(std::min<uint64_t>(got.size(), len - done));
    memif.read_bytes(static_cast<addr_t>(addr + done), n, got.data());
    if (std::memcmp(got.data(), zeros.data(), n) != 0) {
      size_t i = 0;
      while (i < n && got[i] == 0) i++;
      throw std::runtime_error(
          label + ": VERIFY FAIL: expected zero at offset " +
          std::to_string(addr + done + i) + " got=0x" + [&] {
            char buf[8];
            std::snprintf(buf, sizeof(buf), "%02x", got[i]);
            return std::string(buf);
          }());
    }
    md5.update(got.data(), n);
    done += n;
  }
  std::printf("VERIFY 0x%llx %llu %s OK md5=%s\n",
              static_cast<unsigned long long>(addr),
              static_cast<unsigned long long>(len), label.c_str(),
              md5.hex().c_str());
}

void verify_bytes(dadao::dadao_memif_t& memif, uint64_t addr,
                  const uint8_t* expected, uint64_t len,
                  const std::string& label) {
  std::vector<uint8_t> got(static_cast<size_t>(len));
  if (len) memif.read_bytes(static_cast<addr_t>(addr), static_cast<size_t>(len),
                            got.data());
  if (std::memcmp(got.data(), expected, static_cast<size_t>(len)) != 0) {
    size_t i = 0;
    while (i < got.size() && got[i] == expected[i]) i++;
    throw std::runtime_error(label + ": VERIFY FAIL at byte " +
                             std::to_string(i));
  }
  md5_t md5;
  if (len) md5.update(got.data(), static_cast<size_t>(len));
  std::printf("VERIFY 0x%llx %llu %s OK md5=%s\n",
              static_cast<unsigned long long>(addr),
              static_cast<unsigned long long>(len), label.c_str(),
              md5.hex().c_str());
}

void read_md5_range(dadao::dadao_memif_t& memif, uint64_t addr, size_t len) {
  std::vector<uint8_t> buf(64 * 1024);
  md5_t md5;
  size_t done = 0;
  while (done < len) {
    size_t n = std::min(buf.size(), len - done);
    memif.read_bytes(static_cast<addr_t>(addr + done), n, buf.data());
    md5.update(buf.data(), n);
    done += n;
  }
  std::printf("MD5 0x%llx %zu %s\n", static_cast<unsigned long long>(addr),
              len, md5.hex().c_str());
}

uint16_t read_be16(const uint8_t* p) {
  return static_cast<uint16_t>((p[0] << 8) | p[1]);
}
uint32_t read_be32(const uint8_t* p) {
  return (static_cast<uint32_t>(p[0]) << 24) |
         (static_cast<uint32_t>(p[1]) << 16) |
         (static_cast<uint32_t>(p[2]) << 8) | static_cast<uint32_t>(p[3]);
}
uint64_t read_be64(const uint8_t* p) {
  return (static_cast<uint64_t>(read_be32(p)) << 32) | read_be32(p + 4);
}
void put_be16(uint8_t* p, uint16_t v) {
  p[0] = static_cast<uint8_t>(v >> 8);
  p[1] = static_cast<uint8_t>(v);
}
void put_be32(uint8_t* p, uint32_t v) {
  put_be16(p, static_cast<uint16_t>(v >> 16));
  put_be16(p + 2, static_cast<uint16_t>(v));
}
void put_be64(uint8_t* p, uint64_t v) {
  put_be32(p, static_cast<uint32_t>(v >> 32));
  put_be32(p + 4, static_cast<uint32_t>(v));
}

// contract-linux-boot fixed addresses (PA side is VA - 2 TiB).
constexpr uint64_t kLinuxVaOffset = 0x200'0000'0000ULL;
constexpr uint64_t kLinuxRamBase = 0x200'0000'0000ULL;
constexpr uint64_t kLinuxRamSize = 0x4000'0000ULL;
constexpr uint64_t kLinuxReservedEnd = 0x200'0002'0000ULL;
constexpr uint64_t kLinuxBootInfoVa = 0x200'0001'0000ULL;
constexpr uint64_t kLinuxBootInfoPa = 0x1'0000ULL;
constexpr uint64_t kLinuxBootInfoPageSize = 0x1'0000ULL;
constexpr uint64_t kLinuxBootInfoSize = 0x60;
constexpr uint64_t kLinuxKernelBase = 0x200'0010'0000ULL;
constexpr uint64_t kLinuxKernelEnd = 0x200'0400'0000ULL;
constexpr uint64_t kLinuxKernelPa = 0x10'0000ULL;
constexpr uint64_t kLinuxInitramfsBase = 0x200'0400'0000ULL;
constexpr uint64_t kLinuxInitramfsEnd = 0x200'0800'0000ULL;
constexpr uint64_t kLinuxInitramfsPa = 0x400'0000ULL;
constexpr uint64_t kLinuxBootRomBase = 0xffff'ffff'0000ULL;
constexpr uint64_t kLinuxBootRomSize = 0x1'0000ULL;
constexpr uint64_t kLinuxHmonBase = 0x0fff'0000'0000ULL;
constexpr uint64_t kLinuxSmonBase = 0x0bff'0000'0000ULL;

struct elf_segment_t {
  uint64_t vaddr;
  uint64_t offset;
  uint64_t filesz;
  uint64_t memsz;
};

struct kernel_plan_t {
  bool is_elf = false;
  uint64_t file_size = 0;
  uint64_t kernel_size = 0;
  std::vector<elf_segment_t> segs;
};

const char* forbidden_overlap(uint64_t base, uint64_t end) {
  if (base < kLinuxReservedEnd && end > kLinuxRamBase)
    return "the boot reservation (page table + boot info page)";
  if (base < kLinuxBootRomBase + kLinuxBootRomSize &&
      end > kLinuxBootRomBase)
    return "the BootROM";
  if (base < kLinuxHmonBase + 0x1'0000ULL && end > kLinuxHmonBase)
    return "the hmon SRAM";
  if (base < kLinuxSmonBase + 0x1'0000ULL && end > kLinuxSmonBase)
    return "the smon SRAM";
  return nullptr;
}

void read_exact_at(std::ifstream& in, uint64_t off, uint8_t* dst, uint64_t len,
                   const std::string& path, const char* rule) {
  in.clear();
  in.seekg(static_cast<std::streamoff>(off));
  if (!in) {
    throw std::runtime_error(std::string(rule) + ": " + path +
                             ": cannot seek to offset " + std::to_string(off));
  }
  in.read(reinterpret_cast<char*>(dst), static_cast<std::streamsize>(len));
  if (static_cast<uint64_t>(in.gcount()) != len) {
    throw std::runtime_error(std::string(rule) + ": " + path +
                             ": truncated input at offset " +
                             std::to_string(off));
  }
}

kernel_plan_t validate_kernel(const std::string& path) {
  kernel_plan_t plan;
  plan.file_size = file_size(path);
  if (plan.file_size == 0)
    throw std::runtime_error("RAW-BASE: empty kernel image " + path);
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error("cannot open kernel " + path);
  uint8_t magic[4] = {0};
  bool is_elf = false;
  if (plan.file_size >= 4) {
    read_exact_at(in, 0, magic, 4, path, "RAW-BASE");
    is_elf = (magic[0] == 0x7f && magic[1] == 'E' && magic[2] == 'L' &&
              magic[3] == 'F');
  }
  if (!is_elf) {
    uint64_t limit = kLinuxKernelEnd - kLinuxKernelBase;
    if (plan.file_size > limit) {
      throw std::runtime_error(
          "RAW-LENGTH: " + path + " is " + std::to_string(plan.file_size) +
          " bytes, exceeds the 63 MiB kernel image region");
    }
    plan.is_elf = false;
    plan.kernel_size = plan.file_size;
    return plan;
  }
  if (plan.file_size < 64) {
    throw std::runtime_error("ELF-FORMAT: " + path +
                             " is smaller than Elf64_Ehdr");
  }
  uint8_t ehdr[64];
  read_exact_at(in, 0, ehdr, sizeof(ehdr), path, "ELF-FORMAT");
  if (ehdr[4] != 2 || ehdr[5] != 2) {
    throw std::runtime_error(
        "ELF-FORMAT: " + path + ": expected ELFCLASS64/ELFDATA2MSB");
  }
  uint16_t e_type = read_be16(ehdr + 16);
  uint16_t e_machine = read_be16(ehdr + 18);
  uint32_t e_flags = read_be32(ehdr + 48);
  if (e_type != 2 || e_machine != 0x0DA0 || (e_flags & 0xFFu) != 1 ||
      (e_flags & ~0xFFu) != 0) {
    throw std::runtime_error(
        "ELF-FORMAT: " + path + ": e_type " + std::to_string(e_type) +
        " e_machine 0x" + [&] {
          char b[16];
          std::snprintf(b, sizeof(b), "%x", e_machine);
          return std::string(b);
        }() + " e_flags 0x" + [&] {
          char b[16];
          std::snprintf(b, sizeof(b), "%x", e_flags);
          return std::string(b);
        }() + " (want ET_EXEC / EM_DADAO / version 1, reserved 0)");
  }
  uint64_t e_entry = read_be64(ehdr + 24);
  uint64_t e_phoff = read_be64(ehdr + 32);
  uint16_t e_phentsize = read_be16(ehdr + 54);
  uint16_t e_phnum = read_be16(ehdr + 56);
  if (e_phentsize != 56 || e_phnum == 0) {
    throw std::runtime_error("ELF-FORMAT: " + path +
                             ": e_phentsize/e_phnum invalid");
  }
  if (e_phoff > plan.file_size ||
      static_cast<uint64_t>(e_phnum) * e_phentsize >
          plan.file_size - e_phoff) {
    throw std::runtime_error("ELF-PT-LOAD: " + path +
                             ": program header table is outside the file");
  }
  bool saw_load = false;
  uint64_t max_end = 0;
  for (uint16_t i = 0; i < e_phnum; i++) {
    uint8_t phdr[56];
    read_exact_at(in, e_phoff + static_cast<uint64_t>(i) * e_phentsize, phdr,
                  sizeof(phdr), path, "ELF-PT-LOAD");
    uint32_t p_type = read_be32(phdr + 0);
    if (p_type != 1) continue;  // ELF-PT-LOAD: only PT_LOAD is loaded.
    uint64_t p_vaddr = read_be64(phdr + 16);
    uint64_t p_filesz = read_be64(phdr + 32);
    uint64_t p_memsz = read_be64(phdr + 40);
    uint64_t p_align = read_be64(phdr + 48);
    if (p_filesz > p_memsz) {
      throw std::runtime_error(
          "ELF-PT-LOAD: " + path + ": PT_LOAD[" + std::to_string(i) +
          "] p_filesz > p_memsz");
    }
    if (p_memsz == 0) continue;
    saw_load = true;
    if (p_vaddr < kLinuxVaOffset) {
      throw std::runtime_error(
          "ELF-VA-TO-PA: " + path + ": PT_LOAD[" + std::to_string(i) +
          "] p_vaddr is outside the 2 TiB VA->PA mapped RAM window");
    }
    if ((p_vaddr % 0x1'0000ULL) != 0 || p_align < 0x1'0000ULL) {
      throw std::runtime_error(
          "ELF-ALIGN: " + path + ": PT_LOAD[" + std::to_string(i) +
          "] p_vaddr/p_align must be 64 KiB aligned");
    }
    if (p_memsz > UINT64_MAX - p_vaddr) {
      throw std::runtime_error("ELF-RANGE: " + path + ": PT_LOAD[" +
                               std::to_string(i) + "] interval overflows");
    }
    uint64_t end = p_vaddr + p_memsz;
    if (const char* what = forbidden_overlap(p_vaddr, end)) {
      throw std::runtime_error("ELF-NO-OVERLAP: " + path + ": PT_LOAD[" +
                               std::to_string(i) + "] overlaps " + what);
    }
    if (p_vaddr < kLinuxKernelBase || end > kLinuxKernelEnd) {
      throw std::runtime_error(
          "ELF-RANGE: " + path + ": PT_LOAD[" + std::to_string(i) +
          "] outside the kernel image region");
    }
    for (const auto& prev : plan.segs) {
      if (p_vaddr < prev.vaddr + prev.memsz && prev.vaddr < end) {
        throw std::runtime_error("ELF-NO-OVERLAP: " + path + ": PT_LOAD[" +
                                 std::to_string(i) +
                                 "] overlaps another PT_LOAD segment");
      }
    }
    uint64_t p_offset = read_be64(phdr + 8);
    if (p_offset > plan.file_size ||
        p_filesz > plan.file_size - p_offset) {
      throw std::runtime_error(
          "ELF-PT-LOAD: " + path + ": PT_LOAD[" + std::to_string(i) +
          "] file range is truncated");
    }
    plan.segs.push_back(elf_segment_t{p_vaddr, p_offset, p_filesz, p_memsz});
    if (end > max_end) max_end = end;
  }
  if (!saw_load) {
    throw std::runtime_error("ELF-PT-LOAD: " + path +
                             ": no non-empty PT_LOAD segment");
  }
  if (e_entry != kLinuxKernelBase) {
    throw std::runtime_error("ELF-ENTRY: " + path +
                             ": e_entry is not the kernel base VA");
  }
  plan.is_elf = true;
  plan.kernel_size = max_end - kLinuxKernelBase;
  return plan;
}


bool newc_hex8(const uint8_t* field, uint64_t* out) {
  uint64_t value = 0;
  for (int i = 0; i < 8; i++) {
    uint8_t c = field[i];
    uint64_t digit;
    if (c >= '0' && c <= '9')
      digit = c - '0';
    else if (c >= 'a' && c <= 'f')
      digit = c - 'a' + 10;
    else if (c >= 'A' && c <= 'F')
      digit = c - 'A' + 10;
    else
      return false;
    value = (value << 4) | digit;
  }
  *out = value;
  return true;
}

// cpio newc archive structure, matching the kernel's boot-info validation:
// every header, name, body and 4-byte alignment pad must fit inside [0, size),
// the archive ends at a TRAILER!!! entry and only zero padding may follow it.
uint64_t validate_initramfs(const std::string& path) {
  uint64_t size = file_size(path);
  uint64_t limit = kLinuxInitramfsEnd - kLinuxInitramfsBase;
  if (size > limit) {
    throw std::runtime_error(
        "INITRAMFS-LIMIT: " + path + " is " + std::to_string(size) +
        " bytes, exceeds the 64 MiB initramfs window");
  }
  if (size < 110) {
    throw std::runtime_error(
        "INITRAMFS-FORMAT: " + path + ": archive is shorter than one newc "
        "header");
  }
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error("INITRAMFS-FORMAT: cannot open " + path);
  uint64_t off = 0;
  for (;;) {
    if (off + 110 > size) {
      throw std::runtime_error(
          "INITRAMFS-FORMAT: " + path +
          ": truncated before TRAILER!!! at offset " + std::to_string(off));
    }
    uint8_t hdr[110];
    read_exact_at(in, off, hdr, sizeof(hdr), path, "INITRAMFS-FORMAT");
    if (std::memcmp(hdr, "070701", 6) != 0) {
      throw std::runtime_error(
          "INITRAMFS-FORMAT: " + path + ": header at offset " +
          std::to_string(off) + " is not the cpio newc magic 070701");
    }
    uint64_t filesize = 0, namesize = 0;
    if (!newc_hex8(hdr + 54, &filesize) || !newc_hex8(hdr + 94, &namesize)) {
      throw std::runtime_error(
          "INITRAMFS-FORMAT: " + path + ": non-hex newc field at offset " +
          std::to_string(off));
    }
    if (namesize == 0 || namesize > 256 || off + 110 + namesize > size) {
      throw std::runtime_error(
          "INITRAMFS-FORMAT: " + path + ": invalid name field at offset " +
          std::to_string(off));
    }
    std::string name(namesize, '\0');
    read_exact_at(in, off + 110, reinterpret_cast<uint8_t*>(&name[0]),
                  namesize, path, "INITRAMFS-FORMAT");
    uint64_t hdr_end = (off + 110 + namesize + 3) & ~uint64_t(3);
    if (hdr_end > size || filesize > size - hdr_end) {
      throw std::runtime_error(
          "INITRAMFS-FORMAT: " + path + ": entry '" +
          name.substr(0, namesize - 1) + "' at offset " + std::to_string(off) +
          " is truncated");
    }
    uint64_t data_end = (hdr_end + filesize + 3) & ~uint64_t(3);
    if (data_end > size) {
      throw std::runtime_error(
          "INITRAMFS-FORMAT: " + path + ": entry '" +
          name.substr(0, namesize - 1) + "' padding is truncated");
    }
    if (namesize == sizeof("TRAILER!!!") &&
        name.compare(0, sizeof("TRAILER!!!") - 1, "TRAILER!!!") == 0) {
      for (uint64_t tail = data_end; tail < size; tail++) {
        uint8_t byte = 0;
        read_exact_at(in, tail, &byte, 1, path, "INITRAMFS-FORMAT");
        if (byte != 0) {
          throw std::runtime_error(
              "INITRAMFS-FORMAT: " + path +
              ": non-zero byte after TRAILER!!! at offset " +
              std::to_string(tail));
        }
      }
      return size;
    }
    off = data_end;
  }
}

std::array<uint8_t, kLinuxBootInfoSize> build_boot_info(uint64_t kernel_size,
                                                        uint64_t initramfs_size) {
  std::array<uint8_t, kLinuxBootInfoSize> bi{};
  put_be32(bi.data() + 0x00, 0x4442'494eu);
  put_be16(bi.data() + 0x04, 1);
  put_be16(bi.data() + 0x06, static_cast<uint16_t>(kLinuxBootInfoSize));
  put_be64(bi.data() + 0x08, kLinuxRamBase);
  put_be64(bi.data() + 0x10, kLinuxRamSize);
  put_be64(bi.data() + 0x18, kLinuxKernelBase);
  put_be64(bi.data() + 0x20, kernel_size);
  put_be64(bi.data() + 0x28, kLinuxInitramfsBase);
  put_be64(bi.data() + 0x30, initramfs_size);
  put_be64(bi.data() + 0x38, 0);
  put_be64(bi.data() + 0x40, 0);
  put_be64(bi.data() + 0x48, 0);
  put_be32(bi.data() + 0x50, 16);
  put_be32(bi.data() + 0x54, 0);
  put_be64(bi.data() + 0x58, 0x1);
  return bi;
}

void linux_load(dadao::dadao_memif_t& memif,
                const dadao::machine_profile_t& profile,
                const std::string& kernel_path,
                const std::string& initramfs_path, bool verify) {
  dadao::machine_profile_t ddr = dadao::with_window(profile, "ddr");
  if (ddr.base() != 0) {
    throw std::runtime_error("linux load requires the DDR window at PA 0");
  }
  kernel_plan_t plan = validate_kernel(kernel_path);
  bool have_initrd = !initramfs_path.empty();
  uint64_t initrd_size = 0;
  if (have_initrd) initrd_size = validate_initramfs(initramfs_path);
  std::fprintf(stderr,
               "dadao_tsi_host: linux load kernel=%s (%s, %llu bytes) "
               "initramfs=%s (%llu bytes) bootinfo_pa=0x%llx\n",
               kernel_path.c_str(), plan.is_elf ? "elf" : "raw",
               static_cast<unsigned long long>(plan.kernel_size),
               have_initrd ? initramfs_path.c_str() : "-",
               static_cast<unsigned long long>(initrd_size),
               static_cast<unsigned long long>(kLinuxBootInfoPa));
  if (plan.is_elf) {
    for (size_t i = 0; i < plan.segs.size(); i++) {
      const auto& seg = plan.segs[i];
      uint64_t pa = seg.vaddr - kLinuxVaOffset;
      std::string label = "kernel[" + std::to_string(i) + "]";
      if (seg.filesz) {
        stream_write(memif, pa, kernel_path, seg.offset, seg.filesz, label);
        if (verify) verify_stream(memif, pa, kernel_path, seg.offset, seg.filesz, label);
      }
      if (seg.memsz > seg.filesz) {
        stream_zero(memif, pa + seg.filesz, seg.memsz - seg.filesz,
                    label + ".bss");
        if (verify)
          verify_zero(memif, pa + seg.filesz, seg.memsz - seg.filesz,
                      label + ".bss");
      }
    }
  } else {
    stream_write(memif, kLinuxKernelPa, kernel_path, 0, plan.kernel_size,
                 "kernel");
    if (verify)
      verify_stream(memif, kLinuxKernelPa, kernel_path, 0, plan.kernel_size,
                    "kernel");
  }
  if (have_initrd) {
    stream_write(memif, kLinuxInitramfsPa, initramfs_path, 0, initrd_size,
                 "initramfs");
    if (verify)
      verify_stream(memif, kLinuxInitramfsPa, initramfs_path, 0, initrd_size,
                    "initramfs");
  }
  stream_zero(memif, kLinuxBootInfoPa, kLinuxBootInfoPageSize, "bootinfo-page");
  auto bi = build_boot_info(plan.kernel_size, initrd_size);
  memif.write_bytes(static_cast<addr_t>(kLinuxBootInfoPa), bi.size(),
                    bi.data());
  if (verify) {
    verify_bytes(memif, kLinuxBootInfoPa, bi.data(), bi.size(), "bootinfo");
    verify_zero(memif, kLinuxBootInfoPa + bi.size(),
                kLinuxBootInfoPageSize - bi.size(), "bootinfo-page-tail");
  }
  std::fprintf(stderr,
               "dadao_tsi_host: linux load wrote kernel_size=%llu "
               "initramfs_size=%llu bootinfo at PA 0x%llx\n",
               static_cast<unsigned long long>(plan.kernel_size),
               static_cast<unsigned long long>(initrd_size),
               static_cast<unsigned long long>(kLinuxBootInfoPa));
}

void release_hart_at(dadao::dadao_memif_t& mem, uint64_t base) {
  // Spec write order: payload -> VERSION -> MAILBOX low -> high.
  // The magic 0xDADA_0000_0000_ADAD is big-endian bytes
  // DA DA 00 00 00 00 AD AD: high half 0xDADA0000 at +0x100, low half
  // 0x0000ADAD at +0x104.  Low half is committed first, high half last.
  mem.write64(static_cast<addr_t>(base + dadao::kVersionOff), 1);
  mem.write32(static_cast<addr_t>(base + dadao::kMailboxOff + 4),
              0x0000ADADu);
  mem.write32(static_cast<addr_t>(base + dadao::kMailboxOff),
              0xDADA0000u);
}

wait_word_spec_t parse_wait_word(const std::string& arg) {
  size_t a = arg.find('@');
  size_t b = a == std::string::npos ? std::string::npos : arg.find('@', a + 1);
  if (a == std::string::npos || b == std::string::npos || a == 0 ||
      b == a + 1 || b + 1 == arg.size()) {
    throw std::runtime_error("--wait-word wants <offset>@<len>@<timeout_ms>: " +
                             arg);
  }
  uint64_t offset = parse_number(arg.substr(0, a), "--wait-word offset");
  uint64_t len = parse_number(arg.substr(a + 1, b - a - 1), "--wait-word len");
  uint64_t ms = parse_number(arg.substr(b + 1), "--wait-word timeout");
  if (len == 0 || len > 4096 || (len % 4) != 0) {
    throw std::runtime_error("--wait-word len must be 1..4096 and 4-byte aligned");
  }
  if (ms > 86400000ULL) {
    throw std::runtime_error("--wait-word timeout out of range");
  }
  return wait_word_spec_t{offset, static_cast<size_t>(len),
                          static_cast<int>(ms)};
}

dadao::mock_region_t parse_mock_region(const std::string& arg) {
  size_t a = arg.find(':');
  size_t b = a == std::string::npos ? std::string::npos : arg.find(':', a + 1);
  if (a == std::string::npos || b == std::string::npos || a == 0 ||
      b == a + 1 || b + 1 == arg.size()) {
    throw std::runtime_error("--mock-region wants <base>:<size>:<file_offset>: " +
                             arg);
  }
  return dadao::mock_region_t{
      parse_number(arg.substr(0, a), "--mock-region base"),
      parse_number(arg.substr(a + 1, b - a - 1), "--mock-region size"),
      parse_number(arg.substr(b + 1), "--mock-region file_offset")};
}

int wait_word(dadao::dadao_memif_t& memif,
              const dadao::machine_profile_t& profile,
              const wait_word_spec_t& spec) {
  check_range(profile, spec.offset, spec.len, "--wait-word");
  uint64_t addr = profile.base() + spec.offset;
  auto deadline = std::chrono::steady_clock::now() +
                  std::chrono::milliseconds(spec.timeout_ms);
  std::vector<uint8_t> data(spec.len);
  for (;;) {
    memif.read_bytes(static_cast<addr_t>(addr), spec.len, data.data());
    bool any = false;
    for (uint8_t b : data)
      if (b != 0) any = true;
    if (any) {
      std::printf("WORD 0x%llx %zu ", static_cast<unsigned long long>(addr),
                  spec.len);
      for (uint8_t b : data) std::printf("%02x", b);
      std::printf("\n");
      return 0;
    }
    if (std::chrono::steady_clock::now() >= deadline) {
      std::fprintf(stderr,
                   "dadao_tsi_host: --wait-word: 0x%llx stayed zero after "
                   "%d ms\n",
                   static_cast<unsigned long long>(addr), spec.timeout_ms);
      return 3;
    }
    ::usleep(20000);
  }
}

// Multi-release (re-arm) state reset, sdd/spec/Kaiwu §5.5/§6.2.1: a session may
// release several payloads.  Before the next release the host revokes the
// previous one by clearing MAILBOX (power must observe the non-magic edge),
// clears the per-case result words (EXIT_BLOCK +0x30 is the validity commit
// word; tohost/fromhost must not carry a stale request), and clears VERSION.
// MAILBOX is cleared last and read back: the read is a full TSI round trip,
// so the clear has crossed the link long before the (much slower) payload
// write starts.  The guest's return path (SYS_EXIT -> reset -> power_wait)
// is only a handful of instructions, so it reaches the revoke-wait loop before
// the payload can overwrite the image it is still executing.
void clear_rearm_state(dadao::dadao_memif_t& mem) {
  mem.write64(mem.exit_block_addr(), 0);
  mem.write64(mem.exit_block_addr() + 8, 0);
  mem.write64(mem.tohost_addr(), 0);
  mem.write64(mem.fromhost_addr(), 0);
  mem.write64(mem.version_addr(), 0);
  mem.write64(mem.mailbox_addr(), 0);
  if (mem.read64(mem.mailbox_addr()) != 0) {
    throw std::runtime_error("--rearm: MAILBOX clear did not stick");
  }
}

// Settle probe: after programming the bitstream the TSI link answers only
// once the FPGA is configured.  Poll one read instead of sleeping a fixed
// interval; the transport is reopened after every failed attempt so a
// half-received word cannot wedge the next probe.
int settle_probe(const std::string& transport_spec,
                 const dadao::transport_options& options,
                 const dadao::machine_profile_t& profile, uint64_t offset,
                 size_t len, int timeout_ms, int interval_ms) {
  check_range(profile, offset, len, "--settle-probe");
  auto start = std::chrono::steady_clock::now();
  auto deadline = start + std::chrono::milliseconds(timeout_ms);
  std::vector<uint8_t> data(len);
  std::string last_error = "no attempt";
  for (;;) {
    try {
      // Reopen on every attempt: after a program/reset the tty may not have
      // re-enumerated yet, and a half-received word must never leak into the
      // next probe.
      std::unique_ptr<dadao::tsi_transport_t> transport =
          dadao::make_transport(transport_spec, options);
      dadao::dadao_memif_t memif(*transport, profile);
      memif.read_bytes(profile.base() + offset, len, data.data());
    } catch (const std::exception& e) {
      last_error = e.what();
      if (std::chrono::steady_clock::now() >= deadline) {
        std::fprintf(stderr,
                     "dadao_tsi_host: settle probe timed out after %d ms: %s\n",
                     timeout_ms, last_error.c_str());
        return 3;
      }
      ::usleep(static_cast<useconds_t>(interval_ms) * 1000);
      continue;
    }
    long long ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                       std::chrono::steady_clock::now() - start)
                       .count();
    std::printf("SETTLE %lld ", ms);
    for (uint8_t byte : data) std::printf("%02x", byte);
    std::printf("\n");
    return 0;
  }
}

// The guest clears fromhost after consuming a reply (semihost_tohost.inc).
// For SYS_EXIT this is the last observable guest action before it returns to
// the power-wait loop; waiting for it makes `--load` return only after the
// guest has consumed the exit reply, so a following --rearm write cannot race
// the returning guest.  Bounded, best effort: an older guest that halts
// without clearing still exits normally.
void wait_fromhost_cleared(dadao::dadao_memif_t& mem) {
  auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(2);
  while (mem.read64(mem.fromhost_addr()) != 0) {
    if (std::chrono::steady_clock::now() >= deadline) {
      std::fprintf(stderr,
                   "dadao_tsi_host: warning: fromhost still set 2 s after "
                   "SYS_EXIT reply\n");
      return;
    }
    ::usleep(200);
  }
}

// Vast board smoke. The guest commits EXIT_BLOCK (reason at
// window + off, code at +8; the first word is the validity commit) and then
// spins.  Poll it with reopen-per-attempt, like the settle probe: a tty that
// was re-enumerated or a half frame must not wedge the next attempt.
int wait_exit_block(const std::string& transport_spec,
                    const dadao::transport_options& options,
                    const dadao::machine_profile_t& profile, uint64_t offset,
                    int timeout_ms, int interval_ms) {
  check_range(profile, offset, 16, "--wait-exit");
  auto start = std::chrono::steady_clock::now();
  auto deadline = start + std::chrono::milliseconds(timeout_ms);
  std::string last_error = "no attempt";
  std::array<uint8_t, 16> block{};
  for (;;) {
    try {
      std::unique_ptr<dadao::tsi_transport_t> transport =
          dadao::make_transport(transport_spec, options);
      dadao::dadao_memif_t memif(*transport, profile);
      memif.read_bytes(profile.base() + offset, block.size(), block.data());
    } catch (const std::exception& e) {
      last_error = e.what();
      if (std::chrono::steady_clock::now() >= deadline) {
        std::fprintf(stderr,
                     "dadao_tsi_host: --wait-exit timed out after %d ms: %s\n",
                     timeout_ms, last_error.c_str());
        return 3;
      }
      ::usleep(static_cast<useconds_t>(interval_ms) * 1000);
      continue;
    }
    bool committed = false;
    for (size_t i = 0; i < 8; i++) {
      if (block[i] != 0) committed = true;
    }
    if (committed) {
      std::printf("EXITBLOCK ");
      for (uint8_t b : block) std::printf("%02x", b);
      std::printf("\n");
      return 0;
    }
    if (std::chrono::steady_clock::now() >= deadline) {
      std::fprintf(stderr,
                   "dadao_tsi_host: --wait-exit: EXIT_BLOCK still zero after "
                   "%d ms\n", timeout_ms);
      return 3;
    }
    ::usleep(static_cast<useconds_t>(interval_ms) * 1000);
  }
}

int run(int argc, char** argv) {
  std::string transport_spec;
  std::string profile_name = "tiny";
  std::string window_name;
  std::string trace_path;
  std::vector<load_spec_t> loads;
  std::vector<load_spec_t> writes;
  std::vector<read_spec_t> reads;
  dadao::transport_options options;
  bool allow_system = false;
  bool exit_after_release = false;
  bool rearm = false;
  bool have_settle_probe = false;
  read_spec_t settle_probe_spec{0, 0};
  bool have_wait_exit = false;
  read_spec_t wait_exit_spec{0, 0};
  std::vector<read_spec_t> read_md5s;
  std::vector<wait_word_spec_t> wait_words;
  std::string linux_kernel;
  std::string linux_initramfs;
  bool linux_no_release = false;
  bool verify_writes = false;
  bool semihost_vast = false;
  std::string semihost_input;
  bool semihost_interactive = false;
  int semihost_timeout_ms = 0;
  int settle_timeout_ms = 120000;
  int settle_interval_ms = 20;

  for (int i = 1; i < argc; i++) {
    std::string arg = argv[i];
    if (arg == "-h" || arg == "--help") {
      usage(stdout);
      return 0;
    } else if (arg.rfind("--transport=", 0) == 0) {
      transport_spec = arg.substr(12);
    } else if (arg.rfind("--load=", 0) == 0) {
      loads.push_back(parse_load(arg.substr(7), "--load offset"));
    } else if (arg.rfind("--write=", 0) == 0) {
      writes.push_back(parse_load(arg.substr(8), "--write offset"));
    } else if (arg.rfind("--read=", 0) == 0) {
      reads.push_back(parse_read(arg.substr(7)));
    } else if (arg.rfind("--read-md5=", 0) == 0) {
      read_md5s.push_back(parse_read(arg.substr(11)));
    } else if (arg.rfind("--wait-word=", 0) == 0) {
      wait_words.push_back(parse_wait_word(arg.substr(12)));
    } else if (arg.rfind("--linux-kernel=", 0) == 0) {
      linux_kernel = arg.substr(15);
      if (linux_kernel.empty())
        throw std::runtime_error("--linux-kernel: empty path");
    } else if (arg.rfind("--linux-initramfs=", 0) == 0) {
      linux_initramfs = arg.substr(18);
      if (linux_initramfs.empty())
        throw std::runtime_error("--linux-initramfs: empty path");
    } else if (arg == "--linux-no-release") {
      linux_no_release = true;
    } else if (arg == "--verify") {
      verify_writes = true;
    } else if (arg.rfind("--mock-region=", 0) == 0) {
      options.mock_regions.push_back(parse_mock_region(arg.substr(14)));
    } else if (arg.rfind("--trace=", 0) == 0) {
      trace_path = arg.substr(8);
    } else if (arg.rfind("--profile=", 0) == 0) {
      profile_name = arg.substr(10);
    } else if (arg.rfind("--window=", 0) == 0) {
      window_name = arg.substr(9);
    } else if (arg.rfind("--mock-base=", 0) == 0) {
      options.mock_base = parse_number(arg.substr(12), "--mock-base");
    } else if (arg.rfind("--mock-size=", 0) == 0) {
      options.mock_size = static_cast<size_t>(
          parse_number(arg.substr(12), "--mock-size"));
    } else if (arg.rfind("--uart-timeout-ms=", 0) == 0) {
      options.uart_timeout_ms = static_cast<int>(
          parse_number(arg.substr(18), "--uart-timeout-ms"));
    } else if (arg == "--allow-system") {
      allow_system = true;
    } else if (arg == "--semihost-vast") {
      semihost_vast = true;
    } else if (arg.rfind("--semihost-input=", 0) == 0) {
      semihost_input = arg.substr(17);
      if (semihost_input.empty())
        throw std::runtime_error("--semihost-input: empty path");
    } else if (arg == "--semihost-interactive") {
      semihost_interactive = true;
    } else if (arg.rfind("--semihost-timeout-ms=", 0) == 0) {
      uint64_t v = parse_number(arg.substr(22), "--semihost-timeout-ms");
      if (v > 86400000ULL)
        throw std::runtime_error("--semihost-timeout-ms out of range");
      semihost_timeout_ms = static_cast<int>(v);
    } else if (arg == "--exit-after-release") {
      exit_after_release = true;
    } else if (arg == "--rearm") {
      rearm = true;
    } else if (arg.rfind("--wait-exit=", 0) == 0) {
      wait_exit_spec = parse_read(arg.substr(12));
      have_wait_exit = true;
    } else if (arg.rfind("--settle-probe=", 0) == 0) {
      settle_probe_spec = parse_read(arg.substr(15));
      have_settle_probe = true;
    } else if (arg.rfind("--settle-timeout-ms=", 0) == 0) {
      settle_timeout_ms = static_cast<int>(
          parse_number(arg.substr(20), "--settle-timeout-ms"));
    } else if (arg.rfind("--settle-interval-ms=", 0) == 0) {
      settle_interval_ms = static_cast<int>(
          parse_number(arg.substr(21), "--settle-interval-ms"));
    } else {
      std::fprintf(stderr, "dadao_tsi_host: unknown option: %s\n",
                   arg.c_str());
      usage(stderr);
      return 2;
    }
  }

  if (transport_spec.empty()) {
    std::fprintf(stderr, "dadao_tsi_host: --transport=<spec> is required\n");
    usage(stderr);
    return 2;
  }

  dadao::machine_profile_t profile;
  try {
    profile = dadao::profile_by_name(profile_name);
    if (!window_name.empty()) profile = dadao::with_window(profile, window_name);
  } catch (const std::exception& e) {
    std::fprintf(stderr, "dadao_tsi_host: %s\n", e.what());
    return 2;
  }

  bool linux_mode = !linux_kernel.empty();
  if (!linux_initramfs.empty() && !linux_mode) {
    std::fprintf(stderr,
                 "dadao_tsi_host: --linux-initramfs requires --linux-kernel\n");
    return 2;
  }
  if (linux_mode && profile.name != "vast") {
    std::fprintf(stderr,
                 "dadao_tsi_host: --linux-kernel requires --profile=vast\n");
    return 2;
  }
  if (semihost_vast && profile.name != "vast") {
    std::fprintf(stderr,
                 "dadao_tsi_host: --semihost-vast requires --profile=vast\n");
    return 2;
  }
  if (semihost_interactive && !semihost_input.empty()) {
    std::fprintf(stderr,
                 "dadao_tsi_host: --semihost-interactive conflicts with "
                 "--semihost-input\n");
    return 2;
  }
  if (semihost_vast && exit_after_release) {
    std::fprintf(stderr,
                 "dadao_tsi_host: --semihost-vast conflicts with "
                 "--exit-after-release\n");
    return 2;
  }
  if (have_settle_probe) {
    int rc = settle_probe(transport_spec, options, profile,
                          settle_probe_spec.offset, settle_probe_spec.len,
                          settle_timeout_ms, settle_interval_ms);
    if (rc != 0) return rc;
    // A pure settle probe (no follow-up action) is a complete operation.
    bool has_followup_action =
        !loads.empty() || !writes.empty() || !reads.empty() ||
        !read_md5s.empty() || !wait_words.empty() || have_wait_exit ||
        linux_mode || exit_after_release || semihost_vast || rearm;
    if (!has_followup_action) return 0;
  }

  std::unique_ptr<dadao::tsi_transport_t> transport =
      dadao::make_transport(transport_spec, options);
  dadao::dadao_memif_t memif(*transport, profile);

  FILE* trace = nullptr;
  if (!trace_path.empty()) {
    trace = std::fopen(trace_path.c_str(), "w");
    if (!trace)
      throw std::runtime_error("cannot open trace file " + trace_path);
    memif.set_trace(trace);
  }

  if (rearm) {
    clear_rearm_state(memif);
    std::fprintf(stderr,
                 "dadao_tsi_host: rearm: MAILBOX/VERSION/EXIT_BLOCK/"
                 "tohost/fromhost cleared\n");
  }

  std::vector<write_record_t> verify_records;
  for (const auto& load : loads) {
    uint64_t len = file_size(load.path);
    if (load.offset > profile.size() ||
        len > profile.size() - load.offset) {
      throw dadao::address_error(
          "--load " + load.path + "@" + std::to_string(load.offset) +
          (profile.name == "tiny"
               ? " does not fit in the Tiny SRAM"
               : " does not fit in the " + profile.name +
                     " writable window"));
    }
    uint64_t addr = profile.base() + load.offset;
    if (!memif.in_sram(addr, len)) {
      throw dadao::address_error(
          "--load " + load.path + "@" + std::to_string(load.offset) +
          (profile.name == "tiny"
               ? " does not fit in the Tiny SRAM"
               : " does not fit in the " + profile.name +
                     " writable window"));
    }
    stream_write(memif, addr, load.path, 0, len, "load");
    std::fprintf(stderr, "dadao_tsi_host: loaded %llu bytes at 0x%llx\n",
                 static_cast<unsigned long long>(len),
                 static_cast<unsigned long long>(addr));
    if (verify_writes)
      verify_records.push_back(write_record_t{addr, load.path, 0, len, "load"});
  }
  for (const auto& write : writes) {
    uint64_t len = file_size(write.path);
    check_range(profile, write.offset, len, "--write");
    uint64_t addr = profile.base() + write.offset;
    stream_write(memif, addr, write.path, 0, len, "write");
    std::fprintf(stderr, "dadao_tsi_host: wrote %llu bytes at 0x%llx\n",
                 static_cast<unsigned long long>(len),
                 static_cast<unsigned long long>(addr));
    if (verify_writes)
      verify_records.push_back(write_record_t{addr, write.path, 0, len, "write"});
  }
  for (const auto& rec : verify_records) {
    verify_stream(memif, rec.addr, rec.path, rec.file_offset, rec.len,
                  rec.label);
  }
  if (linux_mode) {
    linux_load(memif, profile, linux_kernel, linux_initramfs, verify_writes);
  }
  bool release_needed =
      !loads.empty() || exit_after_release || (linux_mode && !linux_no_release);
  if (release_needed) {
    uint64_t release_base = profile.base();
    if (linux_mode || profile.window().name == "ddr") {
      release_base = dadao::with_window(profile, "hmon").base();
    }
    release_hart_at(memif, release_base);
    std::fprintf(stderr,
                 "dadao_tsi_host: transport=%s, VERSION=1, MAILBOX=0x%016llx\n",
                 transport->describe().c_str(),
                 static_cast<unsigned long long>(dadao::kMailboxMagic));
  } else {
    std::fprintf(stderr, "dadao_tsi_host: transport=%s (no --load, target not released)\n",
                 transport->describe().c_str());
  }
  for (const auto& read : reads) {
    check_range(profile, read.offset, read.len, "--read");
    uint64_t addr = profile.base() + read.offset;
    std::vector<uint8_t> data(read.len);
    memif.read_bytes(addr, read.len, data.data());
    std::printf("READ 0x%llx %zu ", static_cast<unsigned long long>(addr),
                read.len);
    for (uint8_t byte : data) std::printf("%02x", byte);
    std::printf("\n");
  }
  for (const auto& md5_read : read_md5s) {
    check_range(profile, md5_read.offset, md5_read.len, "--read-md5");
    uint64_t addr = profile.base() + md5_read.offset;
    read_md5_range(memif, addr, md5_read.len);
  }
  if (!reads.empty() || !read_md5s.empty()) return 0;
  // Vast board smoke: wait for the guest's EXIT_BLOCK commit instead of the
  // Tiny tohost loop.  Only valid after a release (a --load) or with
  // --exit-after-release; still allowed as a pure observer when the hart was
  // already released by an earlier invocation.
  if (have_wait_exit) {
    return wait_exit_block(transport_spec, options, profile,
                           wait_exit_spec.offset,
                           static_cast<int>(wait_exit_spec.len),
                           settle_interval_ms);
  }
  for (const auto& spec : wait_words) {
    int rc = wait_word(memif, profile, spec);
    if (rc != 0) return rc;
  }
  if (!wait_words.empty()) return 0;
  if (semihost_vast) {
    dadao::vast_semi_options_t sopt;
    sopt.mailbox_addr = dadao::with_window(profile, "hmon").base() +
                        dadao::kVastSemiMailboxOff;
    sopt.input_path = semihost_input;
    sopt.interactive = semihost_input.empty();
    sopt.timeout_ms = semihost_timeout_ms;
    std::fprintf(stderr,
                 "dadao_tsi_host: semihost-vast mailbox=0x%llx mode=%s%s\n",
                 static_cast<unsigned long long>(sopt.mailbox_addr),
                 sopt.interactive ? "interactive" : "script",
                 semihost_timeout_ms > 0 ? " (timeout armed)" : "");
    return dadao::run_vast_semihost(memif, sopt);
  }
  // A standalone raw write is a complete operation; do not fall into the
  // semihosting poll loop (only --load / --exit-after-release release).
  if (!writes.empty() && loads.empty() && !linux_mode) return 0;
  // A pure revoke (--rearm without a new payload) just clears state.
  if (rearm && loads.empty() && !linux_mode) return 0;
  if (exit_after_release) return 0;
  if (linux_mode) return 0;
  // The DDR window has no tohost result channel; after a release there is
  // nothing for the tohost poll loop to observe.
  if (profile.window().name == "ddr") return 0;

  std::vector<std::string> cmdline(argv, argv + argc);
  dadao::semihosting_t semihosting(memif, allow_system, std::move(cmdline));
  while (true) {
    uint64_t tohost = memif.read64(memif.tohost_addr());
    if (tohost == 0) {
      ::usleep(200);
      continue;
    }
    uint8_t device = static_cast<uint8_t>(tohost >> 56);
    uint8_t cmd = static_cast<uint8_t>((tohost >> 48) & 0xff);
    uint64_t payload = tohost & 0x0000ffffffffffffULL;
    if (device != 0xff || cmd != 0) {
      std::fprintf(stderr,
                   "dadao_tsi_host: unsupported target command device=0x%02x "
                   "cmd=0x%02x (only device 0xFF/cmd 0 is implemented)\n",
                   device, cmd);
      return 2;
    }
    if ((payload & 7) != 0 || !memif.in_sram(payload, 8 * 8)) {
      std::fprintf(stderr,
                   "dadao_tsi_host: tohost payload 0x%llx is not an 8-byte "
                   "aligned 8-word block inside the writable SRAM window; no transfer "
                   "was started\n",
                   static_cast<unsigned long long>(payload));
      return 2;
    }
    // One 64-byte TSI read for the whole parameter block (the old path issued
    // eight separate 8-byte reads; per-word UART round trips dominated every
    // tohost request on the board).
    std::array<uint8_t, 64> block{};
    memif.read_bytes(payload, block.size(), block.data());
    std::array<uint64_t, 8> words{};
    for (size_t i = 0; i < words.size(); i++) {
      uint64_t word = 0;
      for (size_t j = 0; j < 8; j++)
        word = (word << 8) | block[i * 8 + j];
      words[i] = word;
    }

    dadao::semi_result_t result = semihosting.dispatch(words[0], words, payload);
    memif.write64(payload, static_cast<uint64_t>(result.value));
    // tohost and fromhost are adjacent (`+0x110`/`+0x118`): clear the request
    // and publish the completion in one 16-byte TSI write.
    std::array<uint8_t, 16> reply{};  // tohost = 0
    uint64_t fromhost = (static_cast<uint64_t>(device) << 56) |
                        (static_cast<uint64_t>(cmd) << 48) | 1ULL;
    for (size_t j = 0; j < 8; j++)
      reply[8 + j] = static_cast<uint8_t>(fromhost >> (56 - 8 * j));
    memif.write_bytes(memif.tohost_addr(), reply.size(), reply.data());
    if (result.exited) {
      // Wait until the guest has consumed the exit reply (it clears fromhost
      // in the tohost client) before the caller may start --rearm.
      wait_fromhost_cleared(memif);
      return result.exit_code & 0xff;
    }
    if (result.fatal) return 1;
  }
}

}  // namespace

int main(int argc, char** argv) {
  try {
    return run(argc, argv);
  } catch (const dadao::desync_error& e) {
    std::fprintf(stderr, "dadao_tsi_host: DESYNC: %s\n", e.what());
    return 4;
  } catch (const std::exception& e) {
    std::fprintf(stderr, "dadao_tsi_host: ERROR: %s\n", e.what());
    return 2;
  }
}
