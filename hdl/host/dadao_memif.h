// DADAO host-side memory interface.
//
// Wraps a TSI transport in fesvr's chunked_memif_t, forces the target to
// **big endian**, and enforces the *profile's* writable-window whitelist:
//
//   tiny : main SRAM [0xffff_ff00_0000, 0xffff_ff04_0000)        (256 KiB)
//   vast : smon SRAM [0x0bff_0000_0000, +64 KiB)
//          hmon SRAM [0x0fff_0000_0000, +64 KiB)
//          PA RAM (DDR) [0, 0x4000_0000)                         (1 GiB)
//
// `sdd/spec/Kaiwu-测试机运行环境.md` §6.2.1: host TSI may only touch the
// profile windows below (mode SRAMs; the Vast PA RAM window is the Linux
// loader target, `contract-linux-boot`); the BootROM and every other
// cfx-internal window are rejected.  The per-window fixed offsets (VERSION /
// EXIT_BLOCK / MAILBOX / tohost / fromhost / params) are the same on both
// profiles; only the base and size differ.  The first page-table page
// [0, 0x10000) is smon-owned and host writes to it are rejected.
#ifndef DADAO_HOST_DADAO_MEMIF_H
#define DADAO_HOST_DADAO_MEMIF_H

#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

#include <fesvr/byteorder.h>
#include <fesvr/memif.h>

#include "tsi_transport.h"

namespace dadao {

// Kaiwu-Tiny main SRAM (kept for the Tiny profile and the tests that pin it).
constexpr addr_t kSramBase = 0xffff'ff00'0000ULL;
constexpr size_t kSramSize = 0x4'0000;  // 256 KiB

// Fixed offsets inside the load window (spec). Identical for
// Tiny's main SRAM and the Vast smon/hmon 64 KiB mode SRAMs (sdd/spec/Kaiwu §1.1).
constexpr addr_t kVersionOff = 0x0000;    // 8 B
constexpr addr_t kExitBlockOff = 0x0030;  // 16 B: +0x30 reason, +0x38 code
constexpr addr_t kMailboxOff = 0x0100;    // 8 B magic
constexpr addr_t kToHostOff = 0x0110;     // 8 B
constexpr addr_t kFromHostOff = 0x0118;   // 8 B
constexpr addr_t kParamBlockOff = 0x0140; // 8 x 64-bit
constexpr addr_t kSignatureOff = 0x1000;  // 0x800 (tdd/inst result buffer)

constexpr uint64_t kMailboxMagic = 0xDADA'0000'0000'ADADULL;

struct memory_window_t {
  std::string name;
  addr_t base;
  uint64_t size;
};

// One machine profile: the writable windows and the window used by
// `--load` / `--read` / `--write` and the release handshake.
struct machine_profile_t {
  std::string name;
  std::vector<memory_window_t> windows;
  size_t default_window = 0;
  // Largest guest buffer the semihosting services may read/write.  Kept
  // separate from the bulk loader window so adding the Vast DDR window does
  // not widen the semihosting bounds of the pre-existing profiles.
  uint64_t semihost_max = 0;

  const memory_window_t& window() const { return windows.at(default_window); }
  addr_t base() const { return window().base; }
  uint64_t size() const { return window().size; }
  uint64_t max_window_size() const;
  uint64_t semihost_max_size() const {
    return semihost_max ? semihost_max : max_window_size();
  }

  addr_t version_addr() const { return base() + kVersionOff; }
  addr_t exit_block_addr() const { return base() + kExitBlockOff; }
  addr_t mailbox_addr() const { return base() + kMailboxOff; }
  addr_t tohost_addr() const { return base() + kToHostOff; }
  addr_t fromhost_addr() const { return base() + kFromHostOff; }
  addr_t param_block_addr() const { return base() + kParamBlockOff; }
  addr_t signature_addr() const { return base() + kSignatureOff; }

  bool contains(addr_t addr, size_t len) const;
  std::string windows_text() const;
};

// Throws std::runtime_error on an unknown profile name.
const machine_profile_t& profile_by_name(const std::string& name);
const std::vector<std::string>& profile_names();

// A copy of `profile` whose default window is `window_name` (for Vast reads of
// either smon or hmon).  Throws when the window does not exist.
machine_profile_t with_window(const machine_profile_t& profile,
                              const std::string& window_name);

class address_error : public std::runtime_error {
 public:
  explicit address_error(const std::string& what) : std::runtime_error(what) {}
};

class dadao_memif_t : public chunked_memif_t {
 public:
  explicit dadao_memif_t(tsi_transport_t& transport,
                         machine_profile_t profile = profile_by_name("tiny"));

  // chunked_memif_t
  void read_chunk(addr_t taddr, size_t len, void* dst) override;
  void write_chunk(addr_t taddr, size_t len, const void* src) override;
  void clear_chunk(addr_t taddr, size_t len) override;
  size_t chunk_align() override { return 4; }
  size_t chunk_max_size() override { return 1024; }
  // The only place endianness is selected. injection point:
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

  const machine_profile_t& profile() const { return profile_; }
  addr_t window_base() const { return profile_.base(); }
  uint64_t window_size() const { return profile_.size(); }
  uint64_t max_window_size() const { return profile_.max_window_size(); }
  uint64_t semihost_max_size() const { return profile_.semihost_max_size(); }
  addr_t version_addr() const { return profile_.version_addr(); }
  addr_t exit_block_addr() const { return profile_.exit_block_addr(); }
  addr_t mailbox_addr() const { return profile_.mailbox_addr(); }
  addr_t tohost_addr() const { return profile_.tohost_addr(); }
  addr_t fromhost_addr() const { return profile_.fromhost_addr(); }
  addr_t param_block_addr() const { return profile_.param_block_addr(); }

  bool in_sram(addr_t addr, size_t len) const {
    return profile_.contains(addr, len);
  }
  void require_sram(addr_t addr, size_t len, const char* what) const;

  // Optional write/read trace (`--trace=<file>`), used by the acceptance test
  // to prove ordering of the VERSION/MAILBOX handshake writes.
  void set_trace(FILE* trace) { trace_ = trace; }

 private:
  void trace(char op, addr_t addr, size_t len);

  tsi_transport_t& transport_;
  machine_profile_t profile_;
  memif_t mem_;
  FILE* trace_ = nullptr;
};

}  // namespace dadao

#endif  // DADAO_HOST_DADAO_MEMIF_H
