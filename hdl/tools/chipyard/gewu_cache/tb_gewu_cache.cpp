// Verilator bench for GewuCacheUnitHarness.
//
// Covers failed-fill victim preservation (denied/corrupt), line fill through
// the single data-array write port, store-hit beat merge (full and partial
// mask), and dirty-victim write-back to memory.
#include <cstdio>
#include <cstdint>
#include <cinttypes>
#include "VGewuCacheUnitHarness.h"
#include "verilated.h"

static VGewuCacheUnitHarness* top;
static vluint64_t main_time = 0;
double sc_time_stamp() { return (double)main_time; }

static void settle() { top->eval(); }
static void tick() {
    top->clock = 0; settle();
    top->eval();
    main_time += 5;
    top->clock = 1; settle();
    main_time += 5;
}

struct Resp { uint64_t data; bool error; bool valid; };

static bool request(uint64_t addr, bool write, uint64_t wdata, uint8_t wmask,
                    Resp& out) {
    top->io_reqAddr = addr;
    top->io_reqWrite = write ? 1 : 0;
    top->io_reqWdata = wdata;
    top->io_reqWmask = wmask;
    top->io_reqValid = 1;
    int guard = 0;
    while (true) {
        settle();
        if (top->io_reqReady) break;
        tick();
        if (++guard > 10000) return false;
    }
    tick();
    top->io_reqValid = 0;
    guard = 0;
    while (true) {
        settle();
        if (top->io_respValid) {
            out.data = top->io_respData;
            out.error = top->io_respError != 0;
            out.valid = true;
            tick();
            return true;
        }
        tick();
        if (++guard > 400000) return false;
    }
}

static bool read_beat(uint64_t addr, Resp& r) {
    return request(addr, false, 0, 0, r);
}

static void do_reset() {
    top->reset = 1;
    top->io_reqValid = 0;
    top->io_reqAddr = 0;
    top->io_reqWrite = 0;
    top->io_reqWdata = 0;
    top->io_reqWmask = 0;
    top->io_errEnable = 0;
    top->io_errAddr = 0;
    top->io_errBeat = 0;
    top->io_errCorrupt = 0;
    for (int i = 0; i < 6; ++i) tick();
    top->reset = 0;
    tick();
}

static const uint64_t IDX = 3;
static uint64_t line_base(uint64_t tag) {
    return (tag << 13) | (IDX << 6);
}
static uint64_t mem_word(uint64_t tag, uint64_t beat) {
    uint64_t i = tag * 8 + beat;
    return 0xA5A5000000000000ULL | (i << 16) | i;
}

static int g_fail = 0;
static void check(bool cond, const char* what) {
    if (!cond) {
        std::printf("FAIL %s\n", what);
        ++g_fail;
    }
}

// Fill one line (read beat 0) and verify all eight beats come back from memory.
static bool fill_and_check(uint64_t tag) {
    Resp r;
    if (!read_beat(line_base(tag), r)) {
        std::printf("FAIL fill tag=%" PRIu64 " no response\n", tag);
        return false;
    }
    if (r.error || r.data != mem_word(tag, 0)) {
        std::printf("FAIL fill tag=%" PRIu64 " err=%d data=%016" PRIx64
                    " expected=%016" PRIx64 "\n", tag, r.error ? 1 : 0,
                    r.data, mem_word(tag, 0));
        return false;
    }
    for (uint64_t beat = 0; beat < 8; ++beat) {
        if (!read_beat(line_base(tag) | (beat << 3), r) || r.error ||
            r.data != mem_word(tag, beat)) {
            std::printf("FAIL fill tag=%" PRIu64 " beat=%" PRIu64
                        " err=%d data=%016" PRIx64 " expected=%016" PRIx64 "\n",
                        tag, beat, r.error ? 1 : 0, r.data,
                        mem_word(tag, beat));
            return false;
        }
    }
    return true;
}

static int run_failed_fill(const char* name, bool corrupt) {
    do_reset();
    uint64_t baseline[8] = {0};
    Resp r;
    for (uint64_t tag = 0; tag < 8; ++tag) {
        if (!read_beat(line_base(tag), r) || r.error) {
            std::printf("FAIL %s fill tag=%" PRIu64 "\n", name, tag);
            return 1;
        }
        if (tag == 0) {
            for (uint64_t beat = 0; beat < 8; ++beat) {
                if (!read_beat(line_base(0) | (beat << 3), r) || r.error) {
                    std::printf("FAIL %s baseline beat=%" PRIu64 "\n", name, beat);
                    return 1;
                }
                baseline[beat] = r.data;
            }
        }
    }
    top->io_errAddr = line_base(8);
    top->io_errBeat = 2;
    top->io_errEnable = 1;
    top->io_errCorrupt = corrupt ? 1 : 0;
    if (!read_beat(line_base(8), r) || !r.error) {
        std::printf("FAIL %s error fill did not report error\n", name);
        return 1;
    }
    top->io_errEnable = 0;
    int mismatches = 0;
    for (uint64_t beat = 0; beat < 8; ++beat) {
        if (!read_beat(line_base(0) | (beat << 3), r) || r.error) {
            std::printf("FAIL %s victim beat=%" PRIu64 " no good response\n",
                        name, beat);
            return 1;
        }
        if (r.data != baseline[beat]) {
            std::printf("MISMATCH %s beat=%" PRIu64 " expected=%016" PRIx64
                        " got=%016" PRIx64 "\n", name, beat, baseline[beat],
                        r.data);
            ++mismatches;
        }
    }
    std::printf("RESULT %s error_fill=1 victim_mismatches=%d\n",
                name, mismatches);
    return mismatches == 0 ? 0 : 1;
}

static int run_writeback() {
    do_reset();
    Resp r;
    if (!fill_and_check(0)) return 1;

    const uint64_t full_data = 0x1122334455667788ULL;
    if (!request(line_base(0) | (2 << 3), true, full_data, 0xff, r) || r.error) {
        std::printf("FAIL wb store full beat2\n");
        return 1;
    }
    const uint64_t partial_wdata = 0x0011223344556677ULL;
    if (!request(line_base(0) | (5 << 3), true, partial_wdata, 0x0f, r) ||
        r.error) {
        std::printf("FAIL wb store partial beat5\n");
        return 1;
    }
    const uint64_t merged5 =
        (mem_word(0, 5) & 0x00000000FFFFFFFFULL) |
        (partial_wdata & 0xFFFFFFFF00000000ULL);

    for (uint64_t beat = 0; beat < 8; ++beat) {
        uint64_t want = mem_word(0, beat);
        if (beat == 2) want = full_data;
        if (beat == 5) want = merged5;
        if (!read_beat(line_base(0) | (beat << 3), r) || r.error ||
            r.data != want) {
            std::printf("FAIL wb hit beat=%" PRIu64 " err=%d data=%016" PRIx64
                        " expected=%016" PRIx64 "\n",
                        beat, r.error ? 1 : 0, r.data, want);
            return 1;
        }
    }

    // Fill the other ways so tag 0 is the LRU dirty victim.
    for (uint64_t tag = 1; tag < 8; ++tag) {
        if (!read_beat(line_base(tag), r) || r.error) {
            std::printf("FAIL wb fill tag=%" PRIu64 "\n", tag);
            return 1;
        }
    }
    uint16_t puts_before = top->io_putCount;
    if (!read_beat(line_base(8), r) || r.error ||
        r.data != mem_word(8, 0)) {
        std::printf("FAIL wb evict fill tag8 err=%d data=%016" PRIx64
                    "\n", r.error ? 1 : 0, r.data);
        return 1;
    }
    uint16_t puts_after = top->io_putCount;
    check((uint16_t)(puts_after - puts_before) == 8,
          "wb eviction issued eight Put beats");

    // Tag 0 was evicted after its dirty line went to memory; re-reading it
    // refills from memory and must see both merged stores.
    for (uint64_t beat = 0; beat < 8; ++beat) {
        uint64_t want = mem_word(0, beat);
        if (beat == 2) want = full_data;
        if (beat == 5) want = merged5;
        if (!read_beat(line_base(0) | (beat << 3), r) || r.error ||
            r.data != want) {
            std::printf("FAIL wb refill beat=%" PRIu64 " err=%d data=%016" PRIx64
                        " expected=%016" PRIx64 "\n",
                        beat, r.error ? 1 : 0, r.data, want);
            return 1;
        }
    }
    if (!fill_and_check(8)) return 1;
    std::printf("RESULT writeback put_beats=8 dirty_merge=1\n");
    return 0;
}

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    top = new VGewuCacheUnitHarness;
    top->clock = 0;
    int rc = 0;
    rc |= run_failed_fill("denied", false);
    rc |= run_failed_fill("corrupt", true);
    rc |= run_writeback();
    if (g_fail != 0) rc |= 1;
    top->final();
    delete top;
    return rc == 0 ? 0 : 1;
}
