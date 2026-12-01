// Semihosting dispatcher for DADAO device 0xFF (spec/Kaiwu §5, contract §3).
//
// Guest requests arrive through the tohost channel:
//   word0 = service number, word1..word7 = parameters (or a pointer for
//   WRITEC/WRITE0, per the m19-infra-003 口径).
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
