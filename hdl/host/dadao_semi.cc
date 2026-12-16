#include "dadao_semi.h"

#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <ctime>

#include <fcntl.h>
#include <sys/stat.h>
#include <termios.h>
#include <unistd.h>

namespace dadao {
namespace {

constexpr uint64_t kAdpStoppedApplicationExit = 0x20026;

uint64_t now_ns() {
  using namespace std::chrono;
  return static_cast<uint64_t>(
      duration_cast<nanoseconds>(steady_clock::now().time_since_epoch())
          .count());
}

}  // namespace

semihosting_t::semihosting_t(dadao_memif_t& memif, bool allow_system,
                             std::vector<std::string> cmdline)
    : mem_(memif),
      allow_system_(allow_system),
      cmdline_(std::move(cmdline)),
      start_ns_(now_ns()) {}

semi_result_t semihosting_t::dispatch(uint64_t service,
                                      const std::array<uint64_t, 8>& words,
                                      addr_t block) {
  (void)block;
  semi_result_t result;
  try {
    switch (service) {
      case 0x01: result.value = sys_open(words); break;
      case 0x02: result.value = sys_close(words); break;
      case 0x03: result.value = sys_writec(words); break;
      case 0x04: result.value = sys_write0(words); break;
      case 0x05: result.value = sys_write(words); break;
      case 0x06: result.value = sys_read(words); break;
      case 0x07: result.value = sys_readc(); break;
      case 0x08: result.value = sys_iserror(words); break;
      case 0x09: result.value = sys_istty(words); break;
      case 0x0a: result.value = sys_seek(words); break;
      case 0x0c: result.value = sys_flen(words); break;
      case 0x0d: result.value = sys_tmpnam(words); break;
      case 0x0e: result.value = sys_remove(words); break;
      case 0x0f: result.value = sys_rename(words); break;
      case 0x10: result.value = sys_clock(); break;
      case 0x11: result.value = sys_time(); break;
      case 0x12: result.value = sys_system(words); break;
      case 0x13: result.value = sys_errno(); break;
      case 0x15: result.value = sys_get_cmdline(words); break;
      case 0x16: result.value = sys_heapinfo(words, block); break;
      case 0x18: return sys_exit(words, /*extended=*/false);
      case 0x19: result.value = sys_synccache(); break;
      case 0x20: return sys_exit(words, /*extended=*/true);
      case 0x30: result.value = sys_elapsed(words, block); break;
      case 0x31: result.value = sys_tickfreq(); break;
      default:
        std::fprintf(stderr,
                     "dadao_tsi_host: undefined semihosting service 0x%llx\n",
                     static_cast<unsigned long long>(service));
        result.value = -1;
        result.fatal = true;
        break;
    }
  } catch (const std::exception& e) {
    std::fprintf(stderr, "dadao_tsi_host: semihosting 0x%llx failed: %s\n",
                 static_cast<unsigned long long>(service), e.what());
    result.value = -1;
    result.fatal = true;
  }
  return result;
}

int semihosting_t::fd_for(uint64_t handle) {
  if (handle == 0) return STDIN_FILENO;
  if (handle == 1) return STDOUT_FILENO;
  if (handle == 2) return STDERR_FILENO;
  auto it = files_.find(handle);
  return it == files_.end() ? -1 : it->second;
}

std::string semihosting_t::read_string(uint64_t addr, uint64_t len) {
  if (len > mem_.semihost_max_size()) throw address_error("semihosting: string too long");
  std::string out(static_cast<size_t>(len), '\0');
  if (len) mem_.read_bytes(static_cast<addr_t>(addr), static_cast<size_t>(len),
                           out.data());
  return out;
}

void semihosting_t::write_string(uint64_t addr, const std::string& text,
                                 size_t capacity) {
  if (text.size() + 1 > capacity) throw std::runtime_error("buffer too small");
  mem_.write_bytes(static_cast<addr_t>(addr), text.size(), text.data());
  const char nul = '\0';
  mem_.write_bytes(static_cast<addr_t>(addr + text.size()), 1, &nul);
}

int64_t semihosting_t::sys_open(const std::array<uint64_t, 8>& w) {
  std::string name = read_string(w[1], w[3]);
  int flags = -1;
  switch (w[2]) {
    case 0: case 1: flags = O_RDONLY; break;
    case 2: case 3: flags = O_RDWR; break;
    case 4: case 5: flags = O_WRONLY | O_CREAT | O_TRUNC; break;
    case 6: case 7: flags = O_RDWR | O_CREAT | O_TRUNC; break;
    case 8: case 9: flags = O_WRONLY | O_CREAT | O_APPEND; break;
    case 10: case 11: flags = O_RDWR | O_CREAT | O_APPEND; break;
    default:
      last_errno_ = EINVAL;
      return -1;
  }
  int fd = ::open(name.c_str(), flags, 0666);
  if (fd < 0) {
    last_errno_ = errno;
    return -1;
  }
  uint64_t handle = next_handle_++;
  files_[handle] = fd;
  return static_cast<int64_t>(handle);
}

int64_t semihosting_t::sys_close(const std::array<uint64_t, 8>& w) {
  // contract-semihosting.md §3: closing an unopened standard handle 1/2 is a
  // no-op (return 0, handle stays usable); opened handles still close.
  if (w[1] == STDOUT_FILENO || w[1] == STDERR_FILENO) return 0;
  auto it = files_.find(w[1]);
  if (it == files_.end()) {
    last_errno_ = EBADF;
    return -1;
  }
  int rc = ::close(it->second);
  files_.erase(it);
  if (rc != 0) {
    last_errno_ = errno;
    return -1;
  }
  return 0;
}

int64_t semihosting_t::sys_writec(const std::array<uint64_t, 8>& w) {
  char c = 0;
  mem_.read_bytes(static_cast<addr_t>(w[1]), 1, &c);
  if (::write(STDOUT_FILENO, &c, 1) != 1) {
    last_errno_ = errno;
    return -1;
  }
  return 0;
}

int64_t semihosting_t::sys_write0(const std::array<uint64_t, 8>& w) {
  uint64_t addr = w[1];
  while (true) {
    if (!mem_.in_sram(static_cast<addr_t>(addr), 1))
      throw address_error("SYS_WRITE0: string leaves the writable SRAM window");
    char c = 0;
    mem_.read_bytes(static_cast<addr_t>(addr), 1, &c);
    if (c == '\0') break;
    if (::write(STDOUT_FILENO, &c, 1) != 1) {
      last_errno_ = errno;
      return -1;
    }
    addr++;
  }
  return 0;
}

int64_t semihosting_t::sys_write(const std::array<uint64_t, 8>& w) {
  int fd = fd_for(w[1]);
  if (fd < 0) {
    last_errno_ = EBADF;
    return -1;
  }
  size_t len = static_cast<size_t>(w[3]);
  if (len > mem_.semihost_max_size()) throw address_error("SYS_WRITE: length outside SRAM");
  std::string buf(len, '\0');
  if (len) mem_.read_bytes(static_cast<addr_t>(w[2]), len, buf.data());
  size_t done = 0;
  while (done < len) {
    ssize_t n = ::write(fd, buf.data() + done, len - done);
    if (n < 0) {
      if (errno == EINTR) continue;
      last_errno_ = errno;
      return static_cast<int64_t>(len - done);
    }
    done += static_cast<size_t>(n);
  }
  return 0;
}

int64_t semihosting_t::sys_read(const std::array<uint64_t, 8>& w) {
  int fd = fd_for(w[1]);
  if (fd < 0) {
    last_errno_ = EBADF;
    return -1;
  }
  size_t len = static_cast<size_t>(w[3]);
  if (len > mem_.semihost_max_size()) throw address_error("SYS_READ: length outside SRAM");
  std::string buf(len, '\0');
  size_t done = 0;
  while (done < len) {
    ssize_t n = ::read(fd, buf.data() + done, len - done);
    if (n < 0) {
      if (errno == EINTR) continue;
      last_errno_ = errno;
      break;
    }
    if (n == 0) break;
    done += static_cast<size_t>(n);
  }
  if (done) mem_.write_bytes(static_cast<addr_t>(w[2]), done, buf.data());
  return static_cast<int64_t>(len - done);
}

int64_t semihosting_t::sys_readc() {
  unsigned char c = 0;
  ssize_t n = ::read(STDIN_FILENO, &c, 1);
  if (n != 1) {
    last_errno_ = n < 0 ? errno : 0;
    return -1;
  }
  return c;
}

int64_t semihosting_t::sys_iserror(const std::array<uint64_t, 8>& w) {
  return static_cast<int64_t>(w[1]) < 0 ? 1 : 0;
}

int64_t semihosting_t::sys_istty(const std::array<uint64_t, 8>& w) {
  int fd = fd_for(w[1]);
  if (fd < 0) {
    last_errno_ = EBADF;
    return 0;
  }
  return ::isatty(fd) ? 1 : 0;
}

int64_t semihosting_t::sys_seek(const std::array<uint64_t, 8>& w) {
  int fd = fd_for(w[1]);
  if (fd < 0) {
    last_errno_ = EBADF;
    return -1;
  }
  if (::lseek(fd, static_cast<off_t>(w[2]), SEEK_SET) < 0) {
    last_errno_ = errno;
    return -1;
  }
  return 0;
}

int64_t semihosting_t::sys_flen(const std::array<uint64_t, 8>& w) {
  int fd = fd_for(w[1]);
  if (fd < 0) {
    last_errno_ = EBADF;
    return -1;
  }
  struct stat st {};
  if (::fstat(fd, &st) != 0) {
    last_errno_ = errno;
    return -1;
  }
  return static_cast<int64_t>(st.st_size);
}

int64_t semihosting_t::sys_tmpnam(const std::array<uint64_t, 8>& w) {
  std::string name = "/tmp/dadao_semi_" + std::to_string(::getpid()) + "_" +
                     std::to_string(w[2]);
  if (name.size() + 1 > w[3]) {
    last_errno_ = ENAMETOOLONG;
    return -1;
  }
  write_string(w[1], name, static_cast<size_t>(w[3]));
  return 0;
}

int64_t semihosting_t::sys_remove(const std::array<uint64_t, 8>& w) {
  std::string name = read_string(w[1], w[2]);
  if (::unlink(name.c_str()) != 0) {
    last_errno_ = errno;
    return -1;
  }
  return 0;
}

int64_t semihosting_t::sys_rename(const std::array<uint64_t, 8>& w) {
  std::string old_name = read_string(w[1], w[2]);
  std::string new_name = read_string(w[3], w[4]);
  if (::rename(old_name.c_str(), new_name.c_str()) != 0) {
    last_errno_ = errno;
    return -1;
  }
  return 0;
}

int64_t semihosting_t::sys_clock() {
  return static_cast<int64_t>((now_ns() - start_ns_) / 10'000'000ULL);
}

int64_t semihosting_t::sys_time() {
  return static_cast<int64_t>(::time(nullptr));
}

int64_t semihosting_t::sys_system(const std::array<uint64_t, 8>& w) {
  if (!allow_system_) {
    std::fprintf(stderr,
                 "dadao_tsi_host: SYS_SYSTEM rejected (pass --allow-system to "
                 "enable this documented risk)\n");
    last_errno_ = EPERM;
    return -1;
  }
  std::string command = read_string(w[1], w[2]);
  int status = std::system(command.c_str());
  return status;
}

int64_t semihosting_t::sys_errno() { return last_errno_; }

int64_t semihosting_t::sys_get_cmdline(const std::array<uint64_t, 8>& w) {
  std::string line;
  for (size_t i = 0; i < cmdline_.size(); i++) {
    if (i) line.push_back(' ');
    line += cmdline_[i];
  }
  if (line.size() + 1 > w[2]) {
    last_errno_ = ENAMETOOLONG;
    return -1;
  }
  write_string(w[1], line, static_cast<size_t>(w[2]));
  return 0;
}

int64_t semihosting_t::sys_heapinfo(const std::array<uint64_t, 8>& w,
                                    addr_t block) {
  (void)block;
  // The ABI parameter is the address of the caller's 4-word output block
  // (contract-semihosting.md §3 SYS_HEAPINFO), not the host parameter block.
  for (int i = 0; i < 4; i++)
    mem_.write64(static_cast<addr_t>(w[1]) + i * 8, 0);
  return 0;
}

semi_result_t semihosting_t::sys_exit(const std::array<uint64_t, 8>& w,
                                      bool extended) {
  semi_result_t result;
  uint64_t reason = w[1];
  uint64_t status = w[2];
  int code;
  if (extended) {
    code = static_cast<int>(status);
    if (reason != kAdpStoppedApplicationExit) {
      std::fprintf(stderr,
                   "dadao_tsi_host: SYS_EXIT_EXTENDED with non-standard reason "
                   "0x%llx\n",
                   static_cast<unsigned long long>(reason));
    }
  } else if (reason == kAdpStoppedApplicationExit) {
    code = static_cast<int>(status);
  } else {
    std::fprintf(stderr,
                 "dadao_tsi_host: SYS_EXIT with non-standard reason 0x%llx "
                 "(exit status 1)\n",
                 static_cast<unsigned long long>(reason));
    code = 1;
  }
  // sdd/spec/Kaiwu §5.5/§6.2.1: EXIT_BLOCK (+0x30 reason / +0x38 code) is the
  // guest's result commit word and is normally written *before* the SYS_EXIT
  // trap (our crt0 `_exit` override).  A multi-release host judges the case by
  // it and clears it before the next release.  A direct `sys_semihost_exit`
  // (picolibc semihost-exit/-extended) bypasses that override, so the block is
  // still all-zero: accept the request itself and commit it.  The re-arm just
  // cleared the block, so 0/0 cannot be a stale previous result; a non-zero
  // but mismatched block stays fatal (stale/corrupt commit).
  uint64_t block_reason = mem_.read64(mem_.exit_block_addr());
  uint64_t block_code = mem_.read64(mem_.exit_block_addr() + 8);
  bool unwritten = (block_reason == 0 && block_code == 0);
  if (!unwritten && (block_reason != reason || block_code != status)) {
    std::fprintf(stderr,
                 "dadao_tsi_host: ERROR: SYS_EXIT before EXIT_BLOCK was written "
                 "(request reason 0x%llx code 0x%llx, EXIT_BLOCK reason 0x%llx "
                 "code 0x%llx)\n",
                 static_cast<unsigned long long>(reason),
                 static_cast<unsigned long long>(status),
                 static_cast<unsigned long long>(block_reason),
                 static_cast<unsigned long long>(block_code));
    result.fatal = true;
    return result;
  }
  mem_.write64(mem_.exit_block_addr(), reason);
  mem_.write64(mem_.exit_block_addr() + 8, static_cast<uint64_t>(code));
  result.exited = true;
  result.exit_code = code;
  return result;
}

int64_t semihosting_t::sys_synccache() { return 0; }

int64_t semihosting_t::sys_elapsed(const std::array<uint64_t, 8>& w,
                                   addr_t block) {
  (void)block;
  // The ABI parameter is the address of the caller's 64-bit tick cell
  // (contract-semihosting.md §3 SYS_ELAPSED); write it there.
  mem_.write64(static_cast<addr_t>(w[1]), now_ns() - start_ns_);
  return 0;
}

int64_t semihosting_t::sys_tickfreq() { return 1'000'000'000LL; }

namespace {

constexpr uint64_t kVastReqMagic = 0x5345'4d49ULL;  // "SEMI" in the high word
constexpr uint64_t kVastNoReturnMark = 0xdeadbeefULL;
constexpr uint64_t kVastAdpStoppedApplicationExit = 0x20026ULL;
constexpr size_t kVastStringLimit = 1u << 20;

uint64_t be64_load(const uint8_t* p) {
  uint64_t v = 0;
  for (int i = 0; i < 8; i++) v = (v << 8) | p[i];
  return v;
}

void be64_store(uint8_t* p, uint64_t v) {
  for (int i = 0; i < 8; i++)
    p[i] = static_cast<uint8_t>(v >> (56 - 8 * i));
}

class semi_input_t {
 public:
  explicit semi_input_t(const vast_semi_options_t& options)
      : interactive_(options.interactive) {
    if (!options.input_path.empty()) {
      fd_ = ::open(options.input_path.c_str(), O_RDONLY | O_CLOEXEC);
      if (fd_ < 0)
        throw std::runtime_error("semihost: cannot open input script " +
                                 options.input_path + ": " +
                                 std::strerror(errno));
      owns_fd_ = true;
      interactive_ = false;
      return;
    }
    fd_ = STDIN_FILENO;
    if (interactive_ && ::isatty(fd_) == 1) {
      if (::tcgetattr(fd_, &saved_) != 0)
        throw std::runtime_error(std::string("semihost: tcgetattr: ") +
                                 std::strerror(errno));
      struct termios raw = saved_;
      raw.c_lflag &= ~(ICANON | ECHO | ECHOE | ECHOK | ECHONL | ISIG | IEXTEN);
      raw.c_iflag &= ~(IXON | IXOFF | IXANY | ICRNL | INLCR | IGNCR | ISTRIP |
                       BRKINT | PARMRK);
      raw.c_cc[VMIN] = 1;
      raw.c_cc[VTIME] = 0;
      if (::tcsetattr(fd_, TCSANOW, &raw) != 0)
        throw std::runtime_error(std::string("semihost: tcsetattr: ") +
                                 std::strerror(errno));
      raw_active_ = true;
    }
  }

  ~semi_input_t() {
    if (raw_active_) ::tcsetattr(fd_, TCSANOW, &saved_);
    if (owns_fd_ && fd_ >= 0) ::close(fd_);
  }

  int next() {
    if (eof_) return -1;
    unsigned char c = 0;
    for (;;) {
      ssize_t n = ::read(fd_, &c, 1);
      if (n == 1) return c;
      if (n == 0) {
        eof_ = true;
        std::fprintf(stderr,
                     "dadao_tsi_host: semihost EOF: %s exhausted "
                     "(SYS_READC -> -1)\n",
                     interactive_ ? "stdin" : "input script");
        return -1;
      }
      if (errno == EINTR) continue;
      eof_ = true;
      std::fprintf(stderr,
                   "dadao_tsi_host: semihost EOF: input %s "
                   "(SYS_READC -> -1)\n",
                   std::strerror(errno));
      return -1;
    }
  }

 private:
  int fd_ = -1;
  bool owns_fd_ = false;
  bool interactive_ = false;
  bool eof_ = false;
  bool raw_active_ = false;
  struct termios saved_ {};
};

void write_console(FILE* sink, const void* data, size_t len) {
  const uint8_t* p = static_cast<const uint8_t*>(data);
  int fd = ::fileno(sink);
  size_t done = 0;
  while (done < len) {
    ssize_t w = ::write(fd, p + done, len - done);
    if (w < 0) {
      if (errno == EINTR) continue;
      throw std::runtime_error(std::string("semihost: console write: ") +
                               std::strerror(errno));
    }
    done += static_cast<size_t>(w);
  }
}

void read_guest_exact(dadao_memif_t& mem, uint64_t pa, size_t len, void* dst) {
  if (len == 0) return;
  mem.read_bytes(static_cast<addr_t>(pa), len, dst);
}

struct vast_service_outcome_t {
  uint64_t value = 0;
  bool exited = false;
  int exit_code = 0;
  bool fatal = false;
  std::string error;
};

vast_service_outcome_t serve_vast(dadao_memif_t& mem, uint64_t op,
                                  uint64_t arg, semi_input_t& input) {
  vast_service_outcome_t out;
  try {
    switch (op) {
      case 0x03: {  // SYS_WRITEC: arg = character pointer (PA)
        char c = 0;
        read_guest_exact(mem, arg, 1, &c);
        write_console(stdout, &c, 1);
        out.value = kVastNoReturnMark;
        break;
      }
      case 0x04: {  // SYS_WRITE0: arg = NUL-terminated string pointer (PA)
        const uint64_t base = arg;
        if (base == 0) throw address_error("SYS_WRITE0: null pointer");
        char chunk[4] = {};
        uint64_t cached_word = ~uint64_t(0);
        bool done = false;
        for (size_t produced = 0; produced < kVastStringLimit; produced++) {
          const uint64_t addr = base + produced;
          const uint64_t word = addr & ~uint64_t(3);
          if (word != cached_word) {
            read_guest_exact(mem, word, sizeof(chunk), chunk);
            cached_word = word;
          }
          const char c = chunk[addr & 3];
          if (c == '\0') {
            done = true;
            break;
          }
          write_console(stdout, &c, 1);
        }
        if (!done)
          throw std::runtime_error("SYS_WRITE0: string exceeds the host limit");
        out.value = kVastNoReturnMark;
        break;
      }
      case 0x07: {  // SYS_READC
        int c = input.next();
        out.value = (c < 0) ? ~uint64_t(0) : static_cast<uint64_t>(c);
        break;
      }
      case 0x18:
      case 0x20: {  // SYS_EXIT / SYS_EXIT_EXTENDED: block {reason, code}
        uint8_t block[16];
        read_guest_exact(mem, arg, sizeof(block), block);
        uint64_t reason = be64_load(block);
        uint64_t status = be64_load(block + 8);
        int code;
        if (op == 0x20) {
          code = static_cast<int>(status);
          if (reason != kVastAdpStoppedApplicationExit)
            std::fprintf(stderr,
                         "dadao_tsi_host: SYS_EXIT_EXTENDED with non-standard "
                         "reason 0x%llx\n",
                         static_cast<unsigned long long>(reason));
        } else if (reason == kVastAdpStoppedApplicationExit) {
          code = static_cast<int>(status);
        } else {
          std::fprintf(stderr,
                       "dadao_tsi_host: SYS_EXIT with non-standard reason "
                       "0x%llx (exit status 1)\n",
                       static_cast<unsigned long long>(reason));
          code = 1;
        }
        out.exited = true;
        out.exit_code = code & 0xff;
        out.value = 0;
        break;
      }
      default:
        out.fatal = true;
        out.value = ~uint64_t(0);
        {
          char buf[192];
          std::snprintf(buf, sizeof(buf),
                        "semihost service 0x%llx is not implemented on the "
                        "FPGA channel (fail-closed; supported: 0x03 WRITEC, "
                        "0x04 WRITE0, 0x07 READC, 0x18 EXIT, 0x20 "
                        "EXIT_EXTENDED)",
                        static_cast<unsigned long long>(op));
          out.error = buf;
        }
        break;
    }
  } catch (const std::exception& e) {
    out.fatal = true;
    out.value = ~uint64_t(0);
    char head[64];
    std::snprintf(head, sizeof(head), "semihost service 0x%llx failed: ",
                  static_cast<unsigned long long>(op));
    out.error = std::string(head) + e.what();
  }
  return out;
}

}  // namespace

int run_vast_semihost(dadao_memif_t& mem,
                      const vast_semi_options_t& options) {
  if (options.mailbox_addr == 0 || (options.mailbox_addr & 7) != 0)
    throw std::runtime_error("vast semihost: mailbox address is invalid");
  semi_input_t input(options);
  const uint64_t mailbox = options.mailbox_addr;
  uint64_t last_req = 0;
  auto last_progress = std::chrono::steady_clock::now();
  std::array<uint8_t, 24> poll_buf{};
  std::array<uint8_t, 16> reply_buf{};

  for (;;) {
    mem.read_bytes(static_cast<addr_t>(mailbox), poll_buf.size(),
                   poll_buf.data());
    uint64_t req = be64_load(poll_buf.data());
    uint64_t op = be64_load(poll_buf.data() + 8);
    uint64_t arg = be64_load(poll_buf.data() + 16);
    const bool valid = ((req >> 32) == kVastReqMagic) &&
                       ((req & 0xffff'ffffULL) != 0);
    if (!valid || req == last_req) {
      if (options.timeout_ms > 0) {
        auto now = std::chrono::steady_clock::now();
        auto idle = std::chrono::duration_cast<std::chrono::milliseconds>(
                        now - last_progress)
                        .count();
        if (idle >= options.timeout_ms) {
          std::fprintf(stderr,
                       "dadao_tsi_host: semihost TIMEOUT: no mailbox request "
                       "for %d ms (mailbox 0x%llx)\n",
                       options.timeout_ms,
                       static_cast<unsigned long long>(mailbox));
          return 5;
        }
      }
      ::usleep(500);
      continue;
    }
    last_req = req;
    vast_service_outcome_t outcome = serve_vast(mem, op, arg, input);
    be64_store(reply_buf.data(), outcome.value);
    be64_store(reply_buf.data() + 8, req);
    // RESULT at +0x18 and ACK at +0x20 in one 16-byte TSI write: the engine
    // reads ACK only, then reads RESULT; order inside the frame is RESULT
    // first, ACK second.
    mem.write_bytes(static_cast<addr_t>(mailbox + 0x18), reply_buf.size(),
                    reply_buf.data());
    last_progress = std::chrono::steady_clock::now();
    if (outcome.fatal) {
      std::fprintf(stderr, "dadao_tsi_host: %s\n", outcome.error.c_str());
      return 1;
    }
    if (outcome.exited) return outcome.exit_code;
  }
}

}  // namespace dadao
