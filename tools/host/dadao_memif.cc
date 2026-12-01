#include "dadao_memif.h"

#include <vector>

namespace dadao {

dadao_memif_t::dadao_memif_t(tsi_transport_t& transport)
    : transport_(transport), mem_(this) {}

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
                        " len " + std::to_string(len) +
                        " is outside the Tiny SRAM [0xffff_ff00_0000, "
                        "0xffff_ff04_0000)");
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
