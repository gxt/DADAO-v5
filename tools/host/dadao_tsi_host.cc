// dadao_tsi_host -- host-side TSI/semihosting tool for Kaiwu-Tiny (M19).
//
// Flow (spec + m19-spec-005):
//   1. optional --load=<file>@<offset> payload writes (offset from SRAM base)
//   2. VERSION = 1
//   3. MAILBOX low half 0x0000ADAD, then high half 0xDADA0000 (last commit)
//   4. poll tohost; service device 0xFF / cmd 0 semihosting requests
//   5. SYS_EXIT / SYS_EXIT_EXTENDED decide the host process exit status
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

constexpr uint64_t kToHostAddr = dadao::kSramBase + dadao::kToHostOff;
constexpr uint64_t kFromHostAddr = dadao::kSramBase + dadao::kFromHostOff;

struct load_spec_t {
  std::string path;
  uint64_t offset;
};

struct read_spec_t {
  uint64_t offset;
  size_t len;
};

void usage(FILE* out) {
  std::fprintf(
      out,
      "usage: dadao_tsi_host --transport=<spec> [options]\n"
      "\n"
      "  --transport=mock:<file>      256 KiB flat file image (tests)\n"
      "  --transport=uart:<tty>:<baud> TSI over testchipip UART\n"
      "  --load=<file>@<offset>       write payload at SRAM_BASE+offset and\n"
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
      "  --write=<file>@<offset>      raw SRAM write at SRAM_BASE+offset, no\n"
      "                               release (repeatable; 4-byte aligned)\n"
      "  --read=<offset>@<len>        read len bytes from SRAM_BASE+offset and\n"
      "                               print one READ line, then exit 0\n"
      "                               (4-byte aligned; repeatable)\n"
      "  --trace=<file>               log TSI reads/writes (R/W addr len)\n"
      "  --uart-timeout-ms=<n>        per-word UART timeout (default 10000)\n"
      "  --allow-system               enable SYS_SYSTEM (documented risk)\n"
      "  --exit-after-release         load + VERSION + MAILBOX, then exit 0\n"
      "  -h, --help                   show this help\n"
      "\n"
      "Exit status: SYS_EXIT/SYS_EXIT_EXTENDED propagate the guest code;\n"
      "host-side protocol/address errors exit 1 or 2 with a message;\n"
      "a DESYNC (uart timeout / tty closed / response overrun) exits 4 --\n"
      "the frame is never retried; the runner must re-program the bitstream.\n");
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

void check_range(uint64_t offset, size_t len, const char* option) {
  // Bounds-check the offset before adding kSramBase so a wrapping offset can
  // never land back inside the SRAM.
  if (offset > dadao::kSramSize || len > dadao::kSramSize - offset) {
    throw dadao::address_error(std::string(option) + ": " +
                               std::to_string(len) + " bytes at offset " +
                               std::to_string(offset) +
                               " is outside the Tiny SRAM (no transfer started)");
  }
  if ((offset % 4) != 0 || (len % 4) != 0) {
    throw std::runtime_error(std::string(option) +
                             ": address/length must be 4-byte aligned");
  }
}

std::vector<uint8_t> read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) throw std::runtime_error("cannot open payload " + path);
  in.seekg(0, std::ios::end);
  std::streamoff size = in.tellg();
  if (size < 0) throw std::runtime_error("cannot size payload " + path);
  in.seekg(0, std::ios::beg);
  std::vector<uint8_t> data(static_cast<size_t>(size));
  if (size && !in.read(reinterpret_cast<char*>(data.data()), size))
    throw std::runtime_error("cannot read payload " + path);
  return data;
}

void release_hart(dadao::dadao_memif_t& mem) {
  // Spec write order: payload -> VERSION -> MAILBOX low -> high.
  // The magic 0xDADA_0000_0000_ADAD is big-endian bytes
  // DA DA 00 00 00 00 AD AD: high half 0xDADA0000 at +0x100, low half
  // 0x0000ADAD at +0x104.  Low half is committed first, high half last.
  mem.write64(dadao::kSramBase + dadao::kVersionOff, 1);
  mem.write32(dadao::kSramBase + dadao::kMailboxOff + 4, 0x0000ADADu);
  mem.write32(dadao::kSramBase + dadao::kMailboxOff, 0xDADA0000u);
}

// Multi-release (re-arm) state reset, spec/Kaiwu §5.5/§6.2.1: a session may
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
  mem.write64(dadao::kSramBase + dadao::kExitBlockOff, 0);
  mem.write64(dadao::kSramBase + dadao::kExitBlockOff + 8, 0);
  mem.write64(kToHostAddr, 0);
  mem.write64(kFromHostAddr, 0);
  mem.write64(dadao::kSramBase + dadao::kVersionOff, 0);
  mem.write64(dadao::kSramBase + dadao::kMailboxOff, 0);
  if (mem.read64(dadao::kSramBase + dadao::kMailboxOff) != 0) {
    throw std::runtime_error("--rearm: MAILBOX clear did not stick");
  }
}

// Settle probe: after programming the bitstream the TSI link answers only
// once the FPGA is configured.  Poll one read instead of sleeping a fixed
// interval; the transport is reopened after every failed attempt so a
// half-received word cannot wedge the next probe.
int settle_probe(const std::string& transport_spec,
                 const dadao::transport_options& options, uint64_t offset,
                 size_t len, int timeout_ms, int interval_ms) {
  check_range(offset, len, "--settle-probe");
  auto start = std::chrono::steady_clock::now();
  auto deadline = start + std::chrono::milliseconds(timeout_ms);
  std::vector<uint8_t> data(len);
  std::string last_error = "no attempt";
  for (;;) {
    try {
      // Reopen on every attempt: after a program/reset the tty may not have
      // re-enumerated yet, and a half-received word must never leak into the
      // next probe (m19-chipyard-022).
      std::unique_ptr<dadao::tsi_transport_t> transport =
          dadao::make_transport(transport_spec, options);
      dadao::dadao_memif_t memif(*transport);
      memif.read_bytes(dadao::kSramBase + offset, len, data.data());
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
  while (mem.read64(kFromHostAddr) != 0) {
    if (std::chrono::steady_clock::now() >= deadline) {
      std::fprintf(stderr,
                   "dadao_tsi_host: warning: fromhost still set 2 s after "
                   "SYS_EXIT reply\n");
      return;
    }
    ::usleep(200);
  }
}

int run(int argc, char** argv) {
  std::string transport_spec;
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
    } else if (arg.rfind("--trace=", 0) == 0) {
      trace_path = arg.substr(8);
    } else if (arg.rfind("--uart-timeout-ms=", 0) == 0) {
      options.uart_timeout_ms = static_cast<int>(
          parse_number(arg.substr(18), "--uart-timeout-ms"));
    } else if (arg == "--allow-system") {
      allow_system = true;
    } else if (arg == "--exit-after-release") {
      exit_after_release = true;
    } else if (arg == "--rearm") {
      rearm = true;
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

  if (have_settle_probe) {
    int rc = settle_probe(transport_spec, options, settle_probe_spec.offset,
                          settle_probe_spec.len, settle_timeout_ms,
                          settle_interval_ms);
    if (rc != 0) return rc;
    // A pure settle probe (no work after it) is a complete operation.
    if (loads.empty() && writes.empty() && reads.empty() && !exit_after_release)
      return 0;
  }

  std::unique_ptr<dadao::tsi_transport_t> transport =
      dadao::make_transport(transport_spec, options);
  dadao::dadao_memif_t memif(*transport);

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

  for (const auto& load : loads) {
    std::vector<uint8_t> payload = read_file(load.path);
    uint64_t addr = dadao::kSramBase + load.offset;
    if (!memif.in_sram(addr, payload.size())) {
      throw dadao::address_error("--load " + load.path + "@" +
                                 std::to_string(load.offset) +
                                 " does not fit in the Tiny SRAM");
    }
    if (!payload.empty()) memif.write_bytes(addr, payload.size(), payload.data());
    std::fprintf(stderr, "dadao_tsi_host: loaded %zu bytes at 0x%llx\n",
                 payload.size(), static_cast<unsigned long long>(addr));
  }
  for (const auto& write : writes) {
    std::vector<uint8_t> payload = read_file(write.path);
    check_range(write.offset, payload.size(), "--write");
    uint64_t addr = dadao::kSramBase + write.offset;
    if (!payload.empty()) memif.write_bytes(addr, payload.size(), payload.data());
    std::fprintf(stderr, "dadao_tsi_host: wrote %zu bytes at 0x%llx\n",
                 payload.size(), static_cast<unsigned long long>(addr));
  }
  if (!loads.empty() || exit_after_release) {
    release_hart(memif);
    std::fprintf(stderr,
                 "dadao_tsi_host: transport=%s, VERSION=1, MAILBOX=0x%016llx\n",
                 transport->describe().c_str(),
                 static_cast<unsigned long long>(dadao::kMailboxMagic));
  } else {
    std::fprintf(stderr, "dadao_tsi_host: transport=%s (no --load, target not released)\n",
                 transport->describe().c_str());
  }
  for (const auto& read : reads) {
    check_range(read.offset, read.len, "--read");
    uint64_t addr = dadao::kSramBase + read.offset;
    std::vector<uint8_t> data(read.len);
    memif.read_bytes(addr, read.len, data.data());
    std::printf("READ 0x%llx %zu ", static_cast<unsigned long long>(addr),
                read.len);
    for (uint8_t byte : data) std::printf("%02x", byte);
    std::printf("\n");
  }
  if (!reads.empty()) return 0;
  // A standalone raw write is a complete operation; do not fall into the
  // semihosting poll loop (only --load / --exit-after-release release).
  if (!writes.empty() && loads.empty()) return 0;
  // A pure revoke (--rearm without a new payload) just clears state.
  if (rearm && loads.empty()) return 0;
  if (exit_after_release) return 0;

  std::vector<std::string> cmdline(argv, argv + argc);
  dadao::semihosting_t semihosting(memif, allow_system, std::move(cmdline));
  while (true) {
    uint64_t tohost = memif.read64(kToHostAddr);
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
                   "aligned 8-word block inside the Tiny SRAM; no transfer "
                   "was started\n",
                   static_cast<unsigned long long>(payload));
      return 2;
    }
    // One 64-byte TSI read for the whole parameter block (the old path issued
    // eight separate 8-byte reads; per-word UART round trips dominated every
    // tohost request on the board, m19-chipyard-025).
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
    memif.write_bytes(kToHostAddr, reply.size(), reply.data());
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
