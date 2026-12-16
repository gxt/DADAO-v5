// Semihosting dispatcher for DADAO device 0xFF (sdd/spec/Kaiwu, contract).
//
// Guest requests arrive through the tohost channel:
//   word0 = service number, word1..word7 = parameters (or a pointer for
//   WRITEC/WRITE0, per the 口径).
// The dispatcher returns the value that must be written back to word0.
#ifndef DADAO_HOST_DADAO_SEMI_H
#define DADAO_HOST_DADAO_SEMI_H

#include <array>
#include <cstdint>
#include <map>
#include <string>
#include <vector>

#include "dadao_memif.h"

namespace dadao {

struct semi_result_t {
  int64_t value = 0;
  bool exited = false;   // SYS_EXIT / SYS_EXIT_EXTENDED seen
  bool fatal = false;    // host-side protocol/pointer error, stop the tool
  int exit_code = 0;     // propagation to the host process exit status
};

// Internal FPGA-side handshake between the board semihosting engine
// (`hdl/board-genesys2/dpi_stubs.sv`, WumingSemiBlackBox) and this host:
// a 5-word mailbox in the hmon mode SRAM (`hmon base + 0x1800`):
//   +0x00 REQ    {0x53454d49, seq} written last by the engine
//   +0x08 OP     service number (low 8 bits)
//   +0x10 ARG    service argument (PA pointer / scalar)
//   +0x18 RESULT scalar return value written by the host
//   +0x20 ACK    host echoes REQ after writing RESULT
// The mailbox is implementation-layer only: guests never see it and still use
// `trap cfx_hmon` (contract-semihosting).
constexpr uint64_t kVastSemiMailboxOff = 0x1800;

struct vast_semi_options_t {
  uint64_t mailbox_addr = 0;
  std::string input_path;  // empty: interactive stdio; else fixed script file
  bool interactive = true;
  int timeout_ms = 0;      // 0 disables the idle-request timeout
};

// Serve Vast FPGA semihosting requests over TSI until SYS_EXIT/EXIT_EXTENDED
// (returns the guest exit code), a host-side fatal service error (1), or an
// idle timeout (5).  Transport failures throw desync_error (handled by main).
int run_vast_semihost(dadao_memif_t& mem,
                      const vast_semi_options_t& options);

class semihosting_t {
 public:
  semihosting_t(dadao_memif_t& memif, bool allow_system,
                std::vector<std::string> cmdline);

  semi_result_t dispatch(uint64_t service,
                         const std::array<uint64_t, 8>& words,
                         addr_t block);

 private:
  int64_t sys_open(const std::array<uint64_t, 8>& w);
  int64_t sys_close(const std::array<uint64_t, 8>& w);
  int64_t sys_writec(const std::array<uint64_t, 8>& w);
  int64_t sys_write0(const std::array<uint64_t, 8>& w);
  int64_t sys_write(const std::array<uint64_t, 8>& w);
  int64_t sys_read(const std::array<uint64_t, 8>& w);
  int64_t sys_readc();
  int64_t sys_iserror(const std::array<uint64_t, 8>& w);
  int64_t sys_istty(const std::array<uint64_t, 8>& w);
  int64_t sys_seek(const std::array<uint64_t, 8>& w);
  int64_t sys_flen(const std::array<uint64_t, 8>& w);
  int64_t sys_tmpnam(const std::array<uint64_t, 8>& w);
  int64_t sys_remove(const std::array<uint64_t, 8>& w);
  int64_t sys_rename(const std::array<uint64_t, 8>& w);
  int64_t sys_clock();
  int64_t sys_time();
  int64_t sys_system(const std::array<uint64_t, 8>& w);
  int64_t sys_errno();
  int64_t sys_get_cmdline(const std::array<uint64_t, 8>& w);
  int64_t sys_heapinfo(const std::array<uint64_t, 8>& w, addr_t block);
  semi_result_t sys_exit(const std::array<uint64_t, 8>& w, bool extended);
  int64_t sys_synccache();
  int64_t sys_elapsed(const std::array<uint64_t, 8>& w, addr_t block);
  int64_t sys_tickfreq();

  std::string read_string(uint64_t addr, uint64_t len);
  void write_string(uint64_t addr, const std::string& text, size_t capacity);
  int fd_for(uint64_t handle);

  dadao_memif_t& mem_;
  bool allow_system_;
  std::vector<std::string> cmdline_;
  std::map<uint64_t, int> files_;  // guest handle -> host fd (>= 3)
  uint64_t next_handle_ = 3;
  int last_errno_ = 0;
  uint64_t start_ns_;
};

}  // namespace dadao

#endif  // DADAO_HOST_DADAO_SEMI_H
