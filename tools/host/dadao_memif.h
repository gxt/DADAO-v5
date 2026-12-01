// DADAO Tiny host-side memory interface.
//
// Wraps a TSI transport in fesvr's chunked_memif_t, forces the target to
// **big endian**, and enforces the Tiny SRAM address whitelist from
// spec/Kaiwu-测试机运行环境.md §6.2.1: host TSI may only touch
// [0xffff_ff00_0000, 0xffff_ff04_0000).
#ifndef DADAO_HOST_DADAO_MEMIF_H
#define DADAO_HOST_DADAO_MEMIF_H

#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>

#include <fesvr/byteorder.h>
#include <fesvr/memif.h>

#include "tsi_transport.h"

namespace dadao {

// Kaiwu-Tiny main SRAM (spec §1.1 / §6.2.1).
constexpr addr_t kSramBase = 0xffff'ff00'0000ULL;
constexpr size_t kSramSize = 0x4'0000;  // 256 KiB

// Fixed offsets inside the main SRAM (spec §6.2.1, m19-spec-005).
constexpr addr_t kVersionOff = 0x0000;    // 8 B
constexpr addr_t kExitBlockOff = 0x0030;  // 16 B: +0x30 reason, +0x38 code
constexpr addr_t kMailboxOff = 0x0100;    // 8 B magic
constexpr addr_t kToHostOff = 0x0110;     // 8 B
constexpr addr_t kFromHostOff = 0x0118;   // 8 B
constexpr addr_t kParamBlockOff = 0x0140; // 8 x 64-bit

constexpr uint64_t kMailboxMagic = 0xDADA'0000'0000'ADADULL;

class address_error : public std::runtime_error {
 public:
  explicit address_error(const std::string& what) : std::runtime_error(what) {}
};

class dadao_memif_t : public chunked_memif_t {
 public:
  explicit dadao_memif_t(tsi_transport_t& transport);

  // chunked_memif_t
  void read_chunk(addr_t taddr, size_t len, void* dst) override;
  void write_chunk(addr_t taddr, size_t len, const void* src) override;
  void clear_chunk(addr_t taddr, size_t len) override;
  size_t chunk_align() override { return 4; }
  size_t chunk_max_size() override { return 1024; }
  // The only place endianness is selected.  m19-infra-003 injection point:
  // changing this to endianness_little must flip every 64-bit decode below.
  endianness_t get_target_endianness() const override { return endianness_big; }

  // fesvr-style conversions; every multi-byte guest word must go through
  // these (never a raw memcpy of a host integer).
  template <typename T>
  T from_target(target_endian<T> n) const {
    return get_target_endianness() == endianness_big ? n.from_be() : n.from_le();
  }
  template <typename T>
  target_endian<T> to_target(T n) const {
    return get_target_endianness() == endianness_big ? target_endian<T>::to_be(n)
                                                     : target_endian<T>::to_le(n);
  }

  uint64_t read64(addr_t addr) { return from_target(mem_.read_uint64(addr)); }
  void write64(addr_t addr, uint64_t value) {
    mem_.write_uint64(addr, to_target(value));
  }
  uint32_t read32(addr_t addr) { return from_target(mem_.read_uint32(addr)); }
  void write32(addr_t addr, uint32_t value) {
    mem_.write_uint32(addr, to_target(value));
  }

  // Raw byte helpers (endianness does not apply to byte strings).
  void read_bytes(addr_t addr, size_t len, void* dst) {
    mem_.read(addr, len, dst);
  }
  void write_bytes(addr_t addr, size_t len, const void* src) {
    mem_.write(addr, len, src);
  }

  bool in_sram(addr_t addr, size_t len) const {
    if (addr < kSramBase) return false;
    uint64_t off = addr - kSramBase;
    return off <= kSramSize && len <= kSramSize - off;
  }
  void require_sram(addr_t addr, size_t len, const char* what) const;

  // Optional write/read trace (`--trace=<file>`), used by the acceptance test
  // to prove ordering of the VERSION/MAILBOX handshake writes.
  void set_trace(FILE* trace) { trace_ = trace; }

 private:
  void trace(char op, addr_t addr, size_t len);

  tsi_transport_t& transport_;
  memif_t mem_;
  FILE* trace_ = nullptr;
};

}  // namespace dadao

#endif  // DADAO_HOST_DADAO_MEMIF_H
