// Verilator test bench for the m19-chipyard-043 entry-window injection.
//
// It drives the *generated* `GewuFile` of `WumingVastConfig` (the only profile
// that implements `cfx_hart` / the asynchronous model) directly, over the same
// cfx bus the core uses.  The bench is a small instruction-boundary model:
//
//   * configure the `cfx_hart` timer (cg16) and the hypv monitor's async source
//     mask (`cfx3 cg15 rc2`), with `asyncSwitch = hypv` so the delivery bound
//     admits the running mode;
//   * fire the timer in the same cycle as a synchronous exception entry.  The
//     source is pending at the first cycle of the entry's +1 commit window, and
//     the pre-entry monitor mask would still allow it -- so the window lock
//     (`entryWindow`, m21-chipyard-017) is the only thing that keeps
//     `intr.valid` low until the mask-first write lands;
//   * assert, on that window cycle, that `intr.valid` is 0, the frame is still
//     not committed (the registered +1 commit) and the source pending bit is
//     set (ADR-0064 D3: entry never consumes pending);
//   * after the commit assert the frame record (pre mode/cfx/ip/mask, cause,
//     info), the post-entry monitor mask = all ones (mask-first), the trap
//     counter = 1 and the async counter = 0 (no re-entry);
//   * unmask, assert the delivery (`intr.valid`, `intr.vector` = the configured
//     async vector), ack it and assert the `cfx_hart cg15` capture record
//     (source union = the timer bit) + async counter = 1 + the pending bit
//     still set (only the source ack clears it);
//   * W1C the source and assert it stays quiet.
//
// Every check prints `CHECK <name> PASS|FAIL (expected=.. actual=..)`; the
// process exits non-zero if any check fails.  The `no-lock` source injection
// (see `inject.sh`) removes the `& ~entryWindow` gate from the generated
// Verilog and makes `window_lock` fail -- the reachable-FAIL path.
//
// Build: tools/chipyard/gewu_entry/build.sh BUILDDIR <gen-collateral dir of
//        WumingVastConfig>.  Run: BUILDDIR/VGewuFile.

#include "VGewuFile.h"
#include "verilated.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>

namespace {

constexpr uint8_t HA_HMON = 3;   // cfx_hmon (hypv monitor)
constexpr uint8_t HA_HART = 15;  // cfx_hart (TIMER source, async entry target)
constexpr uint64_t ALL_ONES = ~0ULL;
constexpr uint64_t TIMER_CMP = 100;
constexpr uint64_t ASYNC_VECTOR = 0x8000;
constexpr uint64_t SYNC_CAUSE = 0x1;      // CFXTRAP (bit 0, one-hot low word)
constexpr uint64_t SYNC_CAUSE_IP = 0x4000;
constexpr uint64_t SYNC_INFO = 0xdead;
constexpr uint64_t ASYNC_CAUSE_IP = 0x5000;
constexpr uint64_t TIMER_SRC_BIT = 1ULL << HA_HART;  // cfx15 source bitmap bit

VGewuFile *top = nullptr;
int g_checks = 0;
int g_fails = 0;
uint64_t g_cycle = 0;

void eval() { top->eval(); }

void tick() {
  top->clock = 1;
  eval();
  top->clock = 0;
  eval();
  ++g_cycle;
}

void check(const char *name, bool ok, uint64_t expected, uint64_t actual) {
  ++g_checks;
  std::printf("CHECK %-30s %s (expected=0x%016llx actual=0x%016llx cycle=%llu)\n",
              name, ok ? "PASS" : "FAIL",
              (unsigned long long)expected, (unsigned long long)actual,
              (unsigned long long)g_cycle);
  if (!ok) ++g_fails;
  std::fflush(stdout);
}

void check_eq(const char *name, uint64_t expected, uint64_t actual) {
  check(name, expected == actual, expected, actual);
}

void write_reg(uint8_t ha, uint8_t cg, uint8_t rc, uint64_t data,
               const char *what) {
  top->io_addr_ha = ha;
  top->io_addr_cg = cg;
  top->io_addr_rc = rc;
  top->io_wEn = 1;
  top->io_wdata = data;
  eval();  // writeOk is combinational for the addressed row
  const bool ok = top->io_writeOk;
  std::printf("WRITE %-22s ha=%u cg=%u rc=%u data=0x%016llx writeOk=%d\n",
              what, ha, cg, rc, (unsigned long long)data, (int)ok);
  check(what, ok, 1, ok ? 1 : 0);
  tick();       // commit
  top->io_wEn = 0;
}

uint64_t read_reg(uint8_t ha, uint8_t cg, uint8_t rc) {
  top->io_addr_ha = ha;
  top->io_addr_cg = cg;
  top->io_addr_rc = rc;
  top->io_wEn = 0;
  eval();
  return top->io_rdata;
}

void clear_inputs() {
  top->io_excp_valid = 0;
  top->io_excp_targetSel = 0;
  top->io_excp_targetHa = 0;
  top->io_excp_cause = 0;
  top->io_excp_causeIp = 0;
  top->io_excp_info = 0;
  top->io_escape_valid = 0;
  top->io_escape_ha = 0;
  top->io_intr_ack = 0;
  top->io_intr_causeIp = 0;
  top->reset = 0;
  top->io_ptw_faultValid = 0;
  top->io_ptw_faultDetail = 0;
  top->io_pmem_busy = 0;
  top->io_pmem_done = 0;
  top->io_pmem_error = 0;
  top->io_hart_timeValue = 0;
  top->io_hart_retire = 0;
  top->io_time_timeValue = 0;
}

}  // namespace

int main(int argc, char **argv) {
  Verilated::commandArgs(argc, argv);
  top = new VGewuFile;

  clear_inputs();

  // ---- reset -------------------------------------------------------------
  for (int i = 0; i < 4; ++i) {
    top->reset = 1;
    tick();
  }
  top->reset = 0;
  tick();

  check_eq("reset_run_mode", 3, top->io_runMode);
  check_eq("reset_cur_cfx", 63, top->io_curCfx);
  top->io_addr_ha = HA_HART;
  top->io_addr_cg = 8;
  top->io_addr_rc = 3;
  eval();
  check_eq("hart_implemented", 1, top->io_implemented);
  check_eq("hart_read_ok", 1, top->io_readOk);
  check_eq("hart_id", 0, top->io_rdata);

  // ---- configure the asynchronous TIMER entry ---------------------------
  // The running mode is hypv (3); `cg15 rc14` lifts the delivery bound to 3 so
  // the same-mode entry is admitted without an escape dance.
  write_reg(HA_HART, 15, 14, 3, "async_switch=hypv");
  // hypv's monitor is cfx_hmon; unmask its async sources (all 64 bits).
  write_reg(HA_HMON, 15, 2, 0, "hmon_async_mask=0");
  write_reg(HA_HART, 15, 15, ASYNC_VECTOR, "async_vector");
  write_reg(HA_HART, 16, 1, TIMER_CMP, "timer_cmp");
  write_reg(HA_HART, 16, 16, 0, "timer_src_mask=0");
  write_reg(HA_HART, 16, 0, 1, "timer_enable");
  tick();
  tick();

  const uint64_t hmon_vector = read_reg(HA_HMON, 3, 15);
  check_eq("timer_idle", 0, read_reg(HA_HART, 16, 17) & 1ULL);
  check_eq("async_capture_empty", 0, read_reg(HA_HART, 15, 4));
  check_eq("trap_counter_zero", 0, read_reg(HA_HMON, 7, 2));

  // ---- case A: timer fires in the synchronous-entry cycle ----------------
  // The timer compare becomes true in exactly the cycle the exception is
  // detected, so the source is pending at the first cycle of the +1 commit
  // window.  The pre-entry monitor mask (0) still allows it: only the window
  // lock keeps `intr.valid` low until the mask-first write commits.
  top->io_excp_valid = 1;
  top->io_excp_targetSel = 0;  // monitor of the exception-time run mode (hmon)
  top->io_excp_targetHa = HA_HMON;
  top->io_excp_cause = SYNC_CAUSE;
  top->io_excp_causeIp = SYNC_CAUSE_IP;
  top->io_excp_info = SYNC_INFO;
  top->io_hart_timeValue = TIMER_CMP;  // first cycle the compare holds
  eval();

  check_eq("detect_intr_valid", 0, top->io_intr_valid);  // pending not latched yet
  check_eq("detect_entry_vector", hmon_vector, top->io_entryVector);
  check("detect_entry_vector_is_not_async",
        top->io_entryVector != ASYNC_VECTOR, 1,
        top->io_entryVector != ASYNC_VECTOR ? 1 : 0);
  check_eq("detect_frame_deferred", 0, read_reg(HA_HMON, 4, 4));

  tick();                 // posedge: detection is latched (entryPulse, window)
  top->io_excp_valid = 0;  // one-cycle event
  eval();

  // This is the +1 commit window: entryPulse is high, the mask-first write and
  // the frame commit happen on the *next* posedge.  A source pending now would
  // re-enter here if the lock were absent.
  check_eq("window_lock_intr_valid", 0, top->io_intr_valid);
  check_eq("window_frame_deferred", 0, read_reg(HA_HMON, 4, 4));
  check_eq("window_pending_sticky", 1, read_reg(HA_HART, 16, 17) & 1ULL);
  check_eq("window_premask_still_old", 0, read_reg(HA_HMON, 15, 2));

  tick();  // posedge: registered frame + mask + counter commit

  check_eq("commit_frame_cause", SYNC_CAUSE, read_reg(HA_HMON, 4, 4));
  check_eq("commit_frame_prev_mode", 3, read_reg(HA_HMON, 4, 0));
  check_eq("commit_frame_prev_cfx", 63, read_reg(HA_HMON, 4, 1));
  check_eq("commit_frame_prev_ip", SYNC_CAUSE_IP, read_reg(HA_HMON, 4, 3));
  check_eq("commit_frame_prev_mask", 0, read_reg(HA_HMON, 4, 2));
  check_eq("commit_frame_info", SYNC_INFO, read_reg(HA_HMON, 4, 5));
  check_eq("commit_mask_first_hmon", ALL_ONES, read_reg(HA_HMON, 15, 2));
  check_eq("commit_trap_counter", 1, read_reg(HA_HMON, 7, 2));
  check_eq("commit_async_counter", 0, read_reg(HA_HART, 7, 4));
  check_eq("commit_pending_still_set", 1, read_reg(HA_HART, 16, 17) & 1ULL);
  check_eq("commit_run_mode", 3, top->io_runMode);
  check_eq("commit_cur_cfx", HA_HMON, top->io_curCfx);

  // Masked-by-the-entry: no delivery while the post-entry mask is all ones.
  tick();
  check_eq("masked_no_delivery", 0, top->io_intr_valid);

  // ---- the handler unmasks; the sticky pending source is delivered -------
  write_reg(HA_HMON, 15, 2, 0, "handler_unmask");
  eval();
  check_eq("async_valid", 1, top->io_intr_valid);
  check_eq("async_vector", ASYNC_VECTOR, top->io_intr_vector);
  // `intr.frame` is not a port of the generated module (the core does not read
  // it); the union is asserted through the cg15 rc4 capture record after ack.

  // Ack the asynchronous entry (core boundary: it takes the interrupt).
  top->io_intr_causeIp = ASYNC_CAUSE_IP;
  top->io_intr_ack = 1;
  eval();
  check_eq("ack_sees_valid", 1, top->io_intr_valid);
  tick();  // posedge: cfx_hart capture + run-mode/cfx switch
  top->io_intr_ack = 0;
  eval();

  check_eq("async_counter_one", 1, read_reg(HA_HART, 7, 4));
  check_eq("capture_prev_mode", 3, read_reg(HA_HART, 15, 0));
  check_eq("capture_prev_cfx", HA_HMON, read_reg(HA_HART, 15, 1));
  check_eq("capture_prev_mask", 0, read_reg(HA_HART, 15, 2));
  check_eq("capture_cause_ip", ASYNC_CAUSE_IP, read_reg(HA_HART, 15, 3));
  check_eq("capture_src_frame", TIMER_SRC_BIT, read_reg(HA_HART, 15, 4));
  check_eq("capture_src_pending", TIMER_SRC_BIT, read_reg(HA_HART, 15, 5));
  check_eq("async_run_mode", 3, top->io_runMode);
  check_eq("async_cur_cfx", HA_HART, top->io_curCfx);
  check_eq("async_post_mask", ALL_ONES, read_reg(HA_HMON, 15, 2));
  check_eq("async_pending_not_consumed", 1, read_reg(HA_HART, 16, 17) & 1ULL);

  // The lock covers the commit cycle after an async ack too.
  check_eq("window_after_async_ack", 0, top->io_intr_valid);

  // ---- the source ack (W1C) is the only clear; no further entry ----------
  write_reg(HA_HART, 16, 18, 1, "timer_ack");
  tick();
  check_eq("ack_clears_pending", 0, read_reg(HA_HART, 16, 17) & 1ULL);
  check_eq("no_reentry_after_ack", 0, top->io_intr_valid);
  check_eq("async_counter_stays_one", 1, read_reg(HA_HART, 7, 4));

  // ---- result ------------------------------------------------------------
  std::printf("TB RESULT: %s (%d checks, %d failed, %llu cycles)\n",
              g_fails == 0 ? "PASS" : "FAIL", g_checks, g_fails,
              (unsigned long long)g_cycle);
  delete top;
  return g_fails == 0 ? 0 : 1;
}
