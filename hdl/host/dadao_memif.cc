#include "dadao_memif.h"

#include <algorithm>
#include <vector>

namespace dadao {
namespace {

const std::vector<machine_profile_t>& profiles() {
  static const std::vector<machine_profile_t> kProfiles = {
      // sdd/spec/Kaiwu §6.2.1: Tiny's only host-visible memory is the main SRAM.
      {"tiny",
       {{"main", kSramBase, kSramSize}},
       0, kSramSize},
      // sdd/spec/Kaiwu §1.1: Vast's two 64 KiB mode SRAMs plus the 1 GiB PA
      // RAM (DDR) window used by the Linux loader (contract-linux-boot).
      // hmon stays the default (the board boot chain hands control to hmon
      // `base + 0x2000`).
      {"vast",
       {{"smon", 0x0bff'0000'0000ULL, 0x1'0000},
        {"hmon", 0x0fff'0000'0000ULL, 0x1'0000},
        {"ddr", 0x0, 0x4000'0000ULL}},
       1, 0x1'0000},
  };
  return kProfiles;
}

}  // namespace

uint64_t machine_profile_t::max_window_size() const {
  uint64_t max = 0;
  for (const auto& w : windows) max = std::max(max, w.size);
  return max;
}

bool machine_profile_t::contains(addr_t addr, size_t len) const {
  for (const auto& w : windows) {
    if (addr < w.base) continue;
    uint64_t off = addr - w.base;
    if (off <= w.size && len <= w.size - off) return true;
  }
  return false;
}

std::string machine_profile_t::windows_text() const {
  std::string out;
  for (size_t i = 0; i < windows.size(); i++) {
    if (i) out += " / ";
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%s [0x%016llx, +0x%llx)", windows[i].name.c_str(),
                  static_cast<unsigned long long>(windows[i].base),
                  static_cast<unsigned long long>(windows[i].size));
    out += buf;
  }
  return out;
}

const std::vector<std::string>& profile_names() {
  static const std::vector<std::string> names = {"tiny", "vast"};
  return names;
}

const machine_profile_t& profile_by_name(const std::string& name) {
  for (const auto& p : profiles()) {
    if (p.name == name) return p;
  }
  std::string known;
  for (const auto& p : profiles()) {
    if (!known.empty()) known += ", ";
    known += p.name;
  }
  throw std::runtime_error("unknown profile '" + name + "' (known: " + known + ")");
}

machine_profile_t with_window(const machine_profile_t& profile,
                              const std::string& window_name) {
  for (size_t i = 0; i < profile.windows.size(); i++) {
    if (profile.windows[i].name == window_name) {
      machine_profile_t copy = profile;
      copy.default_window = i;
      return copy;
    }
  }
  std::string known;
  for (const auto& w : profile.windows) {
    if (!known.empty()) known += ", ";
    known += w.name;
  }
  throw std::runtime_error("profile '" + profile.name + "' has no window '" +
                           window_name + "' (known: " + known + ")");
}

dadao_memif_t::dadao_memif_t(tsi_transport_t& transport,
                             machine_profile_t profile)
    : transport_(transport), profile_(std::move(profile)), mem_(this) {}

void dadao_memif_t::require_sram(addr_t addr, size_t len,
                                 const char* what) const {
  if (!in_sram(addr, len)) {
    throw address_error(std::string(what) + ": address 0x" +
                        [&] {
                          char buf[32];
                          std::snprintf(buf, sizeof(buf), "%016llx",
                                        static_cast<unsigned long long>(addr));
                          return std::string(buf);
                        }() +
                        " len " + std::to_string(len) + " is outside " +
                        (profile_.name == "tiny"
                             ? std::string("the Tiny SRAM [0xffff_ff00_0000, "
                                           "0xffff_ff04_0000)")
                             : (profile_.name + " writable window(s): " +
                                profile_.windows_text())));
  }
}

void dadao_memif_t::trace(char op, addr_t addr, size_t len) {
  if (!trace_) return;
  std::fprintf(trace_, "%c %016llx %zu\n", op,
               static_cast<unsigned long long>(addr), len);
  std::fflush(trace_);
}

void dadao_memif_t::read_chunk(addr_t taddr, size_t len, void* dst) {
  require_sram(taddr, len, "TSI read");
  trace('R', taddr, len);
  transport_.read_chunk(taddr, len, dst);
}

void dadao_memif_t::write_chunk(addr_t taddr, size_t len, const void* src) {
  require_sram(taddr, len, "TSI write");
  // contract-linux-boot: the first page-table page at PA [0, 0x10000) is
  // written only by smon; the host loader must not write it (reads stay legal
  // so the host can inspect it).
  if (profile_.name == "vast" && len > 0 && taddr < 0x1'0000) {
    char buf[32];
    std::snprintf(buf, sizeof(buf), "%016llx",
                  static_cast<unsigned long long>(taddr));
    throw address_error(std::string("TSI write: address 0x") + buf + " len " +
                        std::to_string(len) +
                        " overlaps the smon-owned page-table page PA [0, 0x10000)");
  }
  trace('W', taddr, len);
  transport_.write_chunk(taddr, len, src);
}

void dadao_memif_t::clear_chunk(addr_t taddr, size_t len) {
  static const std::vector<uint8_t> zeros(1024, 0);
  while (len > 0) {
    size_t n = len < zeros.size() ? len : zeros.size();
    write_chunk(taddr, n, zeros.data());
    taddr += n;
    len -= n;
  }
}

}  // namespace dadao
