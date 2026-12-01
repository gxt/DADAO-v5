// dadao_tsi_host -- host-side TSI/semihosting tool for Kaiwu-Tiny (M19).
//
// Flow (spec §6.2.1 + m19-spec-005):
//   1. optional --load=<file>@<offset> payload writes (offset from SRAM base)
//   2. VERSION = 1
//   3. MAILBOX low half 0x0000ADAD, then high half 0xDADA0000 (last commit)
//   4. poll tohost; service device 0xFF / cmd 0 semihosting requests
//   5. SYS_EXIT / SYS_EXIT_EXTENDED decide the host process exit status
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

void usage(FILE* out) {
  std::fprintf(
      out,
      "usage: dadao_tsi_host --transport=<spec> [options]\n"
      "\n"
      "  --transport=mock:<file>      256 KiB flat file image (tests)\n"
      "  --transport=uart:<tty>:<baud> TSI over testchipip UART\n"
      "  --load=<file>@<offset>       write payload at SRAM_BASE+offset\n"
      "                               (repeatable; 0x or decimal offset)\n"
      "  --trace=<file>               log TSI reads/writes (R/W addr len)\n"
      "  --uart-timeout-ms=<n>        per-word UART timeout (default 10000)\n"
      "  --allow-system               enable SYS_SYSTEM (documented risk)\n"
      "  --exit-after-release         load + VERSION + MAILBOX, then exit 0\n"
      "  -h, --help                   show this help\n"
      "\n"
      "Exit status: SYS_EXIT/SYS_EXIT_EXTENDED propagate the guest code;\n"
      "host-side protocol/address errors exit 1 or 2 with a message.\n");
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

load_spec_t parse_load(const std::string& arg) {
  size_t at = arg.rfind('@');
  if (at == std::string::npos || at == 0 || at + 1 == arg.size()) {
    throw std::runtime_error("--load wants <file>@<offset>: " + arg);
  }
  return load_spec_t{arg.substr(0, at), parse_number(arg.substr(at + 1), "--load offset")};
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
  // Spec §6.2.1 write order: payload -> VERSION -> MAILBOX low -> high.
  // The magic 0xDADA_0000_0000_ADAD is big-endian bytes
  // DA DA 00 00 00 00 AD AD: high half 0xDADA0000 at +0x100, low half
  // 0x0000ADAD at +0x104.  Low half is committed first, high half last.
  mem.write64(dadao::kSramBase + dadao::kVersionOff, 1);
  mem.write32(dadao::kSramBase + dadao::kMailboxOff + 4, 0x0000ADADu);
  mem.write32(dadao::kSramBase + dadao::kMailboxOff, 0xDADA0000u);
}

int run(int argc, char** argv) {
  std::string transport_spec;
  std::string trace_path;
  std::vector<load_spec_t> loads;
  dadao::transport_options options;
  bool allow_system = false;
  bool exit_after_release = false;

  for (int i = 1; i < argc; i++) {
    std::string arg = argv[i];
    if (arg == "-h" || arg == "--help") {
      usage(stdout);
      return 0;
    } else if (arg.rfind("--transport=", 0) == 0) {
      transport_spec = arg.substr(12);
    } else if (arg.rfind("--load=", 0) == 0) {
      loads.push_back(parse_load(arg.substr(7)));
    } else if (arg.rfind("--trace=", 0) == 0) {
      trace_path = arg.substr(8);
    } else if (arg.rfind("--uart-timeout-ms=", 0) == 0) {
      options.uart_timeout_ms = static_cast<int>(
          parse_number(arg.substr(18), "--uart-timeout-ms"));
    } else if (arg == "--allow-system") {
      allow_system = true;
    } else if (arg == "--exit-after-release") {
      exit_after_release = true;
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
    std::array<uint64_t, 8> words{};
    for (size_t i = 0; i < words.size(); i++)
      words[i] = memif.read64(payload + i * 8);

    dadao::semi_result_t result = semihosting.dispatch(words[0], words, payload);
    memif.write64(payload, static_cast<uint64_t>(result.value));
    memif.write64(kToHostAddr, 0);
    uint64_t fromhost = (static_cast<uint64_t>(device) << 56) |
                        (static_cast<uint64_t>(cmd) << 48) | 1ULL;
    memif.write64(kFromHostAddr, fromhost);
    if (result.exited) return result.exit_code & 0xff;
    if (result.fatal) return 1;
  }
}

}  // namespace

int main(int argc, char** argv) {
  try {
    return run(argc, argv);
  } catch (const std::exception& e) {
    std::fprintf(stderr, "dadao_tsi_host: ERROR: %s\n", e.what());
    return 2;
  }
}
