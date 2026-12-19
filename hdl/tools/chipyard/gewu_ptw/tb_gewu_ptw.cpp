// Verilator bench for GewuPtwUnitHarness.
//
// Covers page-table physical access failures (L1/L2 PTE address outside the
// backed windows and a refused PTE read) through GewuPtw: the response must be
// fault with `PTWACCERR` detail and `info` = the failing PTE physical address.
// Also checks a valid leaf walk and a missing L1 entry as the non-error path.
#include <cstdio>
#include <cstdint>
#include <cinttypes>
#include "VGewuPtwUnitHarness.h"
#include "verilated.h"

static VGewuPtwUnitHarness* top;
static vluint64_t main_time = 0;
double sc_time_stamp() { return (double)main_time; }

static int g_fail = 0;
static void check(bool cond, const char* what) {
    if (!cond) {
        std::printf("FAIL %s\n", what);
        ++g_fail;
    }
}

static const uint64_t PA_RAM_SIZE = 0x40000000ULL;
static const uint64_t ROM_BASE = 0xFFFFFFFF0000ULL;
static const uint64_t ROM_SIZE = 0x10000ULL;
static const uint16_t PTWACCERR = uint16_t(1u << 15);

enum class ErrMode { NONE, L1_READ, L2_READ };

struct PteEntry {
    uint64_t addr;
    uint64_t value;
};

static PteEntry g_table[8];
static int g_table_n = 0;
static ErrMode g_err_mode = ErrMode::NONE;
static bool g_has_err_addr = false;
static uint64_t g_err_addr = 0;
static int g_mem_reads = 0;

static const uint64_t PPN_MASK = 0x00FFFFFFFFFF0000ULL;

static uint64_t pte_table(uint64_t pa) {
    return (pa & PPN_MASK) | 1ULL;
}

static uint64_t pte_leaf(uint64_t pa) {
    return (0xDULL << 60) | (pa & PPN_MASK) | (0xFFULL << 8) |
           0x40ULL | 0x80ULL | 0x20ULL | 0x08ULL | 0x01ULL;
}

static void table_clear() { g_table_n = 0; }
static void table_add(uint64_t addr, uint64_t value) {
    if (g_table_n < 8) {
        g_table[g_table_n].addr = addr;
        g_table[g_table_n].value = value;
        ++g_table_n;
    }
}

static uint64_t mem_lookup(uint64_t addr) {
    for (int i = 0; i < g_table_n; ++i) {
        if (g_table[i].addr == addr) return g_table[i].value;
    }
    return 0;
}

static bool mem_error(uint64_t addr) {
    if (g_has_err_addr && addr == g_err_addr) return true;
    if (g_err_mode == ErrMode::L1_READ && g_mem_reads == 0) return true;
    if (g_err_mode == ErrMode::L2_READ && g_mem_reads == 1) return true;
    return false;
}

static bool resp_valid_now = false;
static uint64_t resp_data_now = 0;
static bool resp_error_now = false;

static void eval_clock(bool rising) {
    top->clock = rising ? 1 : 0;
    top->eval();
    if (rising) main_time += 5;
}

static void cycle() {
    top->io_memRespValid = resp_valid_now ? 1 : 0;
    top->io_memRespData = resp_data_now;
    top->io_memRespError = resp_error_now ? 1 : 0;
    top->io_memReqReady = 1;
    eval_clock(false);
    const bool fire = top->io_memReqValid && top->io_memReqReady;
    const uint64_t addr = top->io_memReqAddr;
    const bool write = top->io_memReqWrite != 0;
    if (fire && write) {
        for (int i = 0; i < g_table_n; ++i) {
            if (g_table[i].addr == addr) g_table[i].value = top->io_memReqWdata;
        }
        resp_valid_now = true;
        resp_data_now = 0;
        resp_error_now = false;
    } else if (fire) {
        resp_valid_now = true;
        resp_data_now = mem_lookup(addr);
        resp_error_now = mem_error(addr);
        ++g_mem_reads;
    } else if (resp_valid_now) {
        resp_valid_now = false;
        resp_error_now = false;
    }
    eval_clock(true);
    eval_clock(false);
}

struct Response {
    bool valid = false;
    bool fault = false;
    uint16_t detail = 0;
    uint64_t info = 0;
    uint64_t pa = 0;
};

static void reset_dut() {
    top->reset = 1;
    top->io_ptbr = 0;
    top->io_runMode = 3;
    top->io_reqValid = 0;
    top->io_reqVa = 0;
    top->io_reqFetch = 0;
    top->io_reqWrite = 0;
    top->io_memReqReady = 1;
    top->io_memRespValid = 0;
    top->io_memRespData = 0;
    top->io_memRespError = 0;
    resp_valid_now = false;
    resp_data_now = 0;
    resp_error_now = false;
    for (int i = 0; i < 6; ++i) cycle();
    top->reset = 0;
    cycle();
}

static Response xlate(uint64_t ptbr_base, uint64_t va, bool is_fetch,
                      bool is_write) {
    Response out;
    top->io_ptbr = ptbr_base >> 16;
    top->io_reqVa = va;
    top->io_reqFetch = is_fetch ? 1 : 0;
    top->io_reqWrite = is_write ? 1 : 0;
    top->io_reqValid = 1;
    cycle();
    top->io_reqValid = 0;
    for (int guard = 0; guard < 10000; ++guard) {
        eval_clock(false);
        if (top->io_respValid) {
            out.valid = true;
            out.fault = top->io_respFault != 0;
            out.detail = top->io_respDetail;
            out.info = top->io_respInfo;
            out.pa = top->io_respPa;
            cycle();
            return out;
        }
        cycle();
    }
    return out;
}

static void check_fault(const char* name, const Response& r,
                        uint16_t detail, uint64_t info) {
    char buf[160];
    if (!r.valid) {
        std::snprintf(buf, sizeof(buf), "%s response", name);
        check(false, buf);
        return;
    }
    std::snprintf(buf, sizeof(buf), "%s fault=%d detail=0x%04x info=0x%016" PRIx64,
                  name, r.fault ? 1 : 0, r.detail, r.info);
    check(r.fault && r.detail == detail && r.info == info, buf);
    if (!(r.fault && r.detail == detail && r.info == info)) {
        std::printf("  want fault=1 detail=0x%04x info=0x%016" PRIx64 "\n",
                    detail, info);
    }
}

int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    top = new VGewuPtwUnitHarness;
    top->clock = 0;

    const uint64_t L1_BASE = 0x3FF00000ULL;
    const uint64_t L2_BASE = 0x3FF20000ULL;
    const uint64_t L1_VA_INDEX3 = 0x60000000ULL;
    const uint64_t OOB_PTBR = 0x40000000ULL;
    const uint64_t OOB_L1_PTE_PA = OOB_PTBR + (L1_VA_INDEX3 >> 29) * 8;
    const uint64_t OOB_L2_BASE = 0x50000000ULL;
    const uint64_t OOB_L2_VA = 0x20000ULL;
    const uint64_t OOB_L2_PTE_PA = OOB_L2_BASE + (OOB_L2_VA >> 16) * 8;

    // 1. Valid leaf walk: L1 -> L2 -> leaf.
    table_clear();
    table_add(L1_BASE, pte_table(L2_BASE));
    table_add(L2_BASE, pte_leaf(0x20000000ULL));
    g_err_mode = ErrMode::NONE;
    g_has_err_addr = false;
    reset_dut();
    Response r = xlate(L1_BASE, 0, false, false);
    check(r.valid && !r.fault, "valid leaf not faulted");
    check(r.valid && r.pa == 0x20000000ULL, "valid leaf pa");

    // 2. L1 PTE physical address outside the backed windows.
    table_clear();
    g_err_mode = ErrMode::NONE;
    g_has_err_addr = false;
    reset_dut();
    g_mem_reads = 0;
    r = xlate(OOB_PTBR, L1_VA_INDEX3, false, false);
    check_fault("l1-oob", r, PTWACCERR, OOB_L1_PTE_PA);
    check(g_mem_reads == 0, "l1-oob no memory read");

    // 3. L2 PTE physical address outside the backed windows.
    table_clear();
    table_add(L1_BASE, pte_table(OOB_L2_BASE));
    g_err_mode = ErrMode::NONE;
    g_has_err_addr = false;
    reset_dut();
    g_mem_reads = 0;
    r = xlate(L1_BASE, OOB_L2_VA, false, false);
    check_fault("l2-oob", r, PTWACCERR, OOB_L2_PTE_PA);
    check(g_mem_reads == 1, "l2-oob read only L1");

    // 4. L1 PTE read refused by memory.
    table_clear();
    g_err_mode = ErrMode::NONE;
    g_has_err_addr = true;
    g_err_addr = L1_BASE + (L1_VA_INDEX3 >> 29) * 8;
    reset_dut();
    r = xlate(L1_BASE, L1_VA_INDEX3, false, false);
    check_fault("l1-read-error", r, PTWACCERR, g_err_addr);

    // 5. L2 PTE read refused by memory.
    table_clear();
    table_add(L1_BASE, pte_table(L2_BASE));
    g_err_mode = ErrMode::NONE;
    g_has_err_addr = true;
    g_err_addr = L2_BASE + (OOB_L2_VA >> 16) * 8;
    reset_dut();
    r = xlate(L1_BASE, OOB_L2_VA, false, false);
    check_fault("l2-read-error", r, PTWACCERR, g_err_addr);

    // 6. L1 P=0 (missing page) stays MISSDGP with info = access VA.
    table_clear();
    g_err_mode = ErrMode::NONE;
    g_has_err_addr = false;
    reset_dut();
    r = xlate(L1_BASE, 0x30000ULL, false, false);
    check_fault("miss-l1", r, uint16_t(1u << 4), 0x30000ULL);

    if (g_fail != 0) {
        std::printf("RESULT ptw_fault FAIL count=%d\n", g_fail);
    } else {
        std::printf("RESULT ptw_fault PASS "
                    "l1_oob=1 l2_oob=1 l1_err=1 l2_err=1 miss=1 valid=1\n");
    }
    top->final();
    delete top;
    return g_fail == 0 ? 0 : 1;
}
