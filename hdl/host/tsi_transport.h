// Host-side TSI transports for the DADAO Tiny host tool.
//
// Two backends:
//   mock:<file>          -- 256 KiB flat file image (tests / no-board use)
//   uart:<tty>:<baud>    -- TSI over the testchipip UART byte stream
//
// The UART framing is the protocol used by chipyard testchipip
// (generators/testchipip/uart_tsi/testchip_uart_tsi.cc and
// generators/testchipip/src/main/resources/testchipip/csrc/testchip_tsi.cc):
// a 32-bit TSI word travels as two 16-bit little-endian halves; a request is
// [op, addr_lo, addr_hi, len_lo, len_hi, data...].  The upstream
// testchip_tsi_t classes are tied to fesvr's htif_t ucontext host/target loop
// and cannot be driven from our custom semihosting poll loop, so the framing
// and termios setup are adapted here with the original files as the reference.
#ifndef DADAO_HOST_TSI_TRANSPORT_H
#define DADAO_HOST_TSI_TRANSPORT_H

#include <cstddef>
#include <cstdint>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

#include <fesvr/memif.h>  // addr_t

namespace dadao {

// a transport-level failure (timeout, tty closed, EIO, a
// response with an unexpected tail).  The host never retries a half frame; it
// closes the link and exits with code 4 so the runner can classify the case as
// DESYNC and re-program the bitstream.
class desync_error : public std::runtime_error {
 public:
  explicit desync_error(const std::string& what) : std::runtime_error(what) {}
};

class tsi_transport_t {
 public:
  virtual ~tsi_transport_t() = default;
  virtual void read_chunk(addr_t taddr, size_t nbytes, void* dst) = 0;
  virtual void write_chunk(addr_t taddr, size_t nbytes, const void* src) = 0;
  virtual const std::string& describe() const = 0;
};

// One address window mapped into the flat mock file at `file_offset`.
struct mock_region_t {
  uint64_t base;
  uint64_t size;
  uint64_t file_offset;
};

struct transport_options {
  size_t mock_size = 0x4'0000;  // 256 KiB
  uint64_t mock_base = 0xffff'ff00'0000ULL;  // file offset = TSI addr - base
  // Optional multi-window mock map (empty = the single mock_base/mock_size
  // region at file offset 0).  Used for profiles whose windows are far apart
  // (Vast DDR PA + hmon SRAM).
  std::vector<mock_region_t> mock_regions;
  int uart_timeout_ms = 10000;  // per-word read timeout
};

// spec is "mock:<file>" or "uart:<tty>:<baud>".  Throws std::runtime_error
// with an explicit diagnostic on malformed input or open failure.
std::unique_ptr<tsi_transport_t> make_transport(
    const std::string& spec, const transport_options& options);

}  // namespace dadao

#endif  // DADAO_HOST_TSI_TRANSPORT_H
