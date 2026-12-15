#include "tsi_transport.h"

#include <cerrno>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <vector>

#include <fcntl.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <termios.h>
#include <unistd.h>

namespace dadao {
namespace {

constexpr uint32_t kSaiCmdRead = 0;
constexpr uint32_t kSaiCmdWrite = 1;

void throw_errno(const std::string& what) {
  throw std::runtime_error(what + ": " + std::strerror(errno));
}

class mock_transport_t : public tsi_transport_t {
 public:
  mock_transport_t(const std::string& path, const transport_options& options)
      : path_(path), desc_("mock:" + path) {
    if (options.mock_regions.empty()) {
      regions_.push_back(mock_region_t{options.mock_base, options.mock_size, 0});
    } else {
      regions_ = options.mock_regions;
    }
    uint64_t required = 0;
    for (const auto& r : regions_) {
      if (r.size == 0 || r.file_offset > UINT64_MAX - r.size) {
        throw std::runtime_error("mock: invalid region size/offset");
      }
      required = std::max(required, r.file_offset + r.size);
    }
    fd_ = ::open(path.c_str(), O_RDWR | O_CREAT | O_CLOEXEC, 0644);
    if (fd_ < 0) throw_errno("mock: cannot open " + path);
    struct stat st {};
    if (::fstat(fd_, &st) != 0) {
      int saved = errno;
      ::close(fd_);
      fd_ = -1;
      errno = saved;
      throw_errno("mock: fstat " + path);
    }
    if (st.st_size == 0) {
      if (::ftruncate(fd_, static_cast<off_t>(required)) != 0)
        throw_errno("mock: ftruncate " + path);
    } else if (static_cast<uint64_t>(st.st_size) < required) {
      ::close(fd_);
      fd_ = -1;
      throw std::runtime_error("mock: " + path + " is smaller than the " +
                               std::to_string(required) +
                               "-byte mock window image");
    }
  }

  ~mock_transport_t() override {
    if (fd_ >= 0) ::close(fd_);
  }

  void read_chunk(addr_t taddr, size_t nbytes, void* dst) override {
    transfer(/*write=*/false, taddr, nbytes, dst);
  }
  void write_chunk(addr_t taddr, size_t nbytes, const void* src) override {
    transfer(/*write=*/true, taddr, nbytes, const_cast<void*>(src));
  }
  const std::string& describe() const override { return desc_; }

 private:
  void transfer(bool write, addr_t taddr, size_t nbytes, void* buf) {
    const mock_region_t* hit = nullptr;
    for (const auto& r : regions_) {
      if (taddr < r.base) continue;
      uint64_t off = taddr - r.base;
      if (off <= r.size && nbytes <= r.size - off) {
        hit = &r;
        break;
      }
    }
    if (!hit) {
      throw std::runtime_error("mock: address " + std::to_string(taddr) +
                               " outside the file image");
    }
    off_t file_off = static_cast<off_t>(hit->file_offset + (taddr - hit->base));
    uint8_t* p = static_cast<uint8_t*>(buf);
    size_t done = 0;
    while (done < nbytes) {
      ssize_t n = write ? ::pwrite(fd_, p + done, nbytes - done,
                                   file_off + static_cast<off_t>(done))
                        : ::pread(fd_, p + done, nbytes - done,
                                  file_off + static_cast<off_t>(done));
      if (n < 0) {
        if (errno == EINTR) continue;
        throw_errno(std::string("mock: ") + (write ? "write" : "read") +
                    " at " + std::to_string(taddr));
      }
      if (n == 0) {
        throw std::runtime_error("mock: short " +
                                 std::string(write ? "write" : "read") +
                                 " at " + std::to_string(taddr));
      }
      done += static_cast<size_t>(n);
    }
  }

  std::string path_;
  std::string desc_;
  std::vector<mock_region_t> regions_;
  int fd_ = -1;
};

class uart_transport_t : public tsi_transport_t {
 public:
  uart_transport_t(const std::string& tty, uint64_t baud,
                   const transport_options& options)
      : desc_("uart:" + tty + ":" + std::to_string(baud)),
        tty_(tty), timeout_ms_(options.uart_timeout_ms) {
    speed_t speed = baud_constant(baud);
    fd_ = ::open(tty.c_str(), O_RDWR | O_NOCTTY | O_CLOEXEC);
    if (fd_ < 0) throw_errno("uart: cannot open " + tty);
    configure(tty, speed);
    // start from a clean tty. Bytes left over from the
    // previous process / previous bitstream would otherwise be read as the
    // first response (seen as a spurious DESYNC right after programming).
    if (::tcflush(fd_, TCIOFLUSH) != 0) throw_errno("uart: tcflush " + tty);
  }

  ~uart_transport_t() override {
    if (fd_ >= 0) {
      ::tcdrain(fd_);
      ::close(fd_);
    }
    // frame-gap statistics. TSI has no in-frame resync, so
    // a gap inside a frame is not recoverable at the target; print the
    // observed inter-frame gaps so a run can show that frames are written
    // atomically and the link is idle between them.
    if (!gaps_ms_.empty()) {
      std::sort(gaps_ms_.begin(), gaps_ms_.end());
      size_t lt1 = 0;
      for (double g : gaps_ms_) if (g < 1.0) lt1++;
      std::fprintf(stderr,
                   "uart: frames=%zu frame_gap_ms min=%.3f p50=%.3f max=%.3f "
                   "lt_1ms=%zu\n",
                   frames_, gaps_ms_.front(),
                   gaps_ms_[gaps_ms_.size() / 2], gaps_ms_.back(), lt1);
    }
  }

  void read_chunk(addr_t taddr, size_t nbytes, void* dst) override {
    check_word_aligned(taddr, nbytes, "read");
    if (nbytes == 0) return;
    // one frame = one write + one tcdrain. TSI assumes a
    // continuous, error-free byte stream; splitting a frame into per-word
    // writes lets a USB/tty hiccup open a gap in the middle of a frame, which
    // the FPGA receive path cannot tell from a new frame.
    std::vector<uint8_t> header;
    header.reserve(20);
    append_word(header, kSaiCmdRead);
    append_addr_len(header, taddr, nbytes);
    write_frame(header);
    uint8_t* out = static_cast<uint8_t*>(dst);
    read_exact(out, nbytes, "uart: receive");
    check_no_extra("read");
  }

  void write_chunk(addr_t taddr, size_t nbytes, const void* src) override {
    check_word_aligned(taddr, nbytes, "write");
    if (nbytes == 0) return;
    // header + payload in one buffer, one write, one
    // tcdrain at the frame end.
    std::vector<uint8_t> buf;
    buf.reserve(20 + nbytes);
    append_word(buf, kSaiCmdWrite);
    append_addr_len(buf, taddr, nbytes);
    const uint8_t* in = static_cast<const uint8_t*>(src);
    for (size_t i = 0; i < nbytes / 4; i++) {
      uint32_t word;
      std::memcpy(&word, in + i * 4, sizeof(word));
      append_word(buf, word);
    }
    write_frame(buf);
  }

  const std::string& describe() const override { return desc_; }

 private:
  static void check_word_aligned(addr_t taddr, size_t nbytes,
                                 const char* what) {
    if ((taddr % 4) != 0 || (nbytes % 4) != 0) {
      throw std::runtime_error(std::string("uart: ") + what +
                               " is not 4-byte aligned");
    }
  }

  static void append_word(std::vector<uint8_t>& out, uint32_t word) {
    out.push_back(static_cast<uint8_t>(word & 0xff));
    out.push_back(static_cast<uint8_t>((word >> 8) & 0xff));
    out.push_back(static_cast<uint8_t>((word >> 16) & 0xff));
    out.push_back(static_cast<uint8_t>((word >> 24) & 0xff));
  }

  static void append_addr_len(std::vector<uint8_t>& out, addr_t taddr,
                              size_t nbytes) {
    uint64_t len_words_minus_one = nbytes / 4 - 1;
    append_word(out, static_cast<uint32_t>(taddr));
    append_word(out, static_cast<uint32_t>(taddr >> 32));
    append_word(out, static_cast<uint32_t>(len_words_minus_one));
    append_word(out, static_cast<uint32_t>(len_words_minus_one >> 32));
  }

  static speed_t baud_constant(uint64_t baud) {
    switch (baud) {
      case 1200: return B1200;
      case 1800: return B1800;
      case 2400: return B2400;
      case 4800: return B4800;
      case 9600: return B9600;
      case 19200: return B19200;
      case 38400: return B38400;
      case 57600: return B57600;
      case 115200: return B115200;
      case 230400: return B230400;
      case 460800: return B460800;
      case 500000: return B500000;
      case 576000: return B576000;
      case 921600: return B921600;
      case 1000000: return B1000000;
      case 1152000: return B1152000;
      case 1500000: return B1500000;
      case 2000000: return B2000000;
      case 2500000: return B2500000;
      case 3000000: return B3000000;
      case 4000000: return B4000000;
      default:
        throw std::runtime_error("uart: unsupported baud rate " +
                                 std::to_string(baud));
    }
  }

  void configure(const std::string& tty, speed_t speed) {
    struct termios tty_cfg {};
    if (::tcgetattr(fd_, &tty_cfg) != 0) {
      int saved = errno;
      ::close(fd_);
      fd_ = -1;
      errno = saved;
      throw_errno("uart: tcgetattr " + tty);
    }
    // Same settings as chipyard testchip_uart_tsi.cc.
    tty_cfg.c_cflag &= ~PARENB;
    tty_cfg.c_cflag &= ~CSTOPB;
    tty_cfg.c_cflag &= ~CSIZE;
    tty_cfg.c_cflag |= CS8;
    tty_cfg.c_cflag &= ~CRTSCTS;
    tty_cfg.c_cflag |= CREAD | CLOCAL;
    tty_cfg.c_lflag &= ~ICANON;
    tty_cfg.c_lflag &= ~ECHO;
    tty_cfg.c_lflag &= ~ECHOE;
    tty_cfg.c_lflag &= ~ECHONL;
    tty_cfg.c_lflag &= ~ISIG;
    tty_cfg.c_iflag &= ~(IXON | IXOFF | IXANY);
    tty_cfg.c_iflag &= ~(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR |
                         ICRNL);
    tty_cfg.c_oflag &= ~OPOST;
    tty_cfg.c_oflag &= ~ONLCR;
    tty_cfg.c_cc[VTIME] = 0;
    tty_cfg.c_cc[VMIN] = 0;
    ::cfsetispeed(&tty_cfg, speed);
    ::cfsetospeed(&tty_cfg, speed);
    if (::tcsetattr(fd_, TCSANOW, &tty_cfg) != 0) {
      int saved = errno;
      ::close(fd_);
      fd_ = -1;
      errno = saved;
      throw_errno("uart: tcsetattr " + tty);
    }
  }

  // the whole frame goes out in one write, then one
  // tcdrain.  A frame must never be split: TSI has no in-frame resync.
  void write_frame(const std::vector<uint8_t>& frame) {
    // Nothing may be appended to a frame after this point: the whole frame is
    // one buffer, one write, one tcdrain (TSI has no in-frame resync).
    auto start = std::chrono::steady_clock::now();
    if (frames_ > 0) {
      gaps_ms_.push_back(std::chrono::duration<double, std::milli>(
                             start - last_frame_end_).count());
    }
    size_t done = 0;
    while (done < frame.size()) {
      ssize_t w = ::write(fd_, frame.data() + done, frame.size() - done);
      if (w < 0) {
        if (errno == EINTR) continue;
        throw_desync("uart: send");
      }
      done += static_cast<size_t>(w);
    }
    if (::tcdrain(fd_) != 0 && errno != EINTR) throw_desync("uart: tcdrain");
    last_frame_end_ = std::chrono::steady_clock::now();
    frames_++;
  }

  // A TSI read response has no header: the requested length is the contract.
  // Bytes beyond it mean the stream is out of sync; report it as DESYNC
  // instead of letting the next request consume a stale tail.
  void check_no_extra(const char* what) {
    int pending = 0;
    if (::ioctl(fd_, FIONREAD, &pending) == 0 && pending > 0) {
      throw desync_error(std::string("uart: ") + what + " response overrun: " +
                         std::to_string(pending) + " unexpected byte(s) DESYNC");
    }
  }

  void write_all(const uint8_t* p, size_t n, const char* what) {
    size_t done = 0;
    while (done < n) {
      ssize_t w = ::write(fd_, p + done, n - done);
      if (w < 0) {
        if (errno == EINTR) continue;
        throw_errno(what);
      }
      done += static_cast<size_t>(w);
    }
  }

  void read_exact(uint8_t* p, size_t n, const char* what) {
    size_t done = 0;
    while (done < n) {
      struct pollfd pfd { fd_, POLLIN, 0 };
      int rc = ::poll(&pfd, 1, timeout_ms_);
      if (rc < 0) {
        if (errno == EINTR) continue;
        throw_desync(what);   // EIO / ENXIO: the tty went away
      }
      if (rc == 0) {
        throw desync_error(std::string(what) + " timed out after " +
                           std::to_string(timeout_ms_) + " ms DESYNC");
      }
      ssize_t r = ::read(fd_, p + done, n - done);
      if (r < 0) {
        if (errno == EINTR) continue;
        throw_desync(what);
      }
      if (r == 0) {
        throw desync_error(std::string(what) + ": tty closed DESYNC");
      }
      done += static_cast<size_t>(r);
    }
  }

  // A transport-level failure never retries the half-received frame: the
  // caller must close, let the tty re-enumerate, reopen, and treat the case as
  // DESYNC (runner re-programs).  Exit code 4 is reserved for this class.
  void throw_desync(const std::string& what) {
    throw desync_error(what + ": " + std::strerror(errno) + " DESYNC");
  }

  std::string desc_;
  std::string tty_;
  size_t frames_ = 0;
  std::chrono::steady_clock::time_point last_frame_end_{};
  std::vector<double> gaps_ms_;
  int timeout_ms_;
  int fd_ = -1;
};

uint64_t parse_baud(const std::string& text, const std::string& spec) {
  if (text.empty()) throw std::runtime_error("bad transport (no baud): " + spec);
  char* end = nullptr;
  errno = 0;
  unsigned long long baud = std::strtoull(text.c_str(), &end, 10);
  if (errno != 0 || end == text.c_str() || *end != '\0') {
    throw std::runtime_error("bad transport (baud not a number): " + spec);
  }
  return baud;
}

}  // namespace

std::unique_ptr<tsi_transport_t> make_transport(
    const std::string& spec, const transport_options& options) {
  if (spec.rfind("mock:", 0) == 0) {
    std::string path = spec.substr(5);
    if (path.empty()) throw std::runtime_error("bad transport (empty mock path): " + spec);
    return std::make_unique<mock_transport_t>(path, options);
  }
  if (spec.rfind("uart:", 0) == 0) {
    std::string rest = spec.substr(5);
    size_t colon = rest.rfind(':');
    if (colon == std::string::npos) {
      throw std::runtime_error("bad transport (want uart:<tty>:<baud>): " + spec);
    }
    std::string tty = rest.substr(0, colon);
    if (tty.empty()) throw std::runtime_error("bad transport (empty tty): " + spec);
    uint64_t baud = parse_baud(rest.substr(colon + 1), spec);
    return std::make_unique<uart_transport_t>(tty, baud, options);
  }
  throw std::runtime_error(
      "unknown transport (want mock:<file> or uart:<tty>:<baud>): " + spec);
}

}  // namespace dadao
