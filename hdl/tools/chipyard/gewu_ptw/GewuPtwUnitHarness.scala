// Standalone Verilator harness for GewuPtw (walker PTE access failures).
//
// The page-table memory port is driven by the bench, which can return a
// refused read (`error`) for a chosen PTE physical address.
package gewu

import chisel3._
import chisel3.util._

class GewuPtwUnitHarness extends Module {
  val io = IO(new Bundle {
    val ptbr = Input(UInt(40.W))
    val runMode = Input(UInt(2.W))
    val reqValid = Input(Bool())
    val reqVa = Input(UInt(64.W))
    val reqFetch = Input(Bool())
    val reqWrite = Input(Bool())
    val respValid = Output(Bool())
    val respFault = Output(Bool())
    val respDetail = Output(UInt(16.W))
    val respInfo = Output(UInt(64.W))
    val respPa = Output(UInt(64.W))
    val memReqValid = Output(Bool())
    val memReqAddr = Output(UInt(64.W))
    val memReqWrite = Output(Bool())
    val memReqWdata = Output(UInt(64.W))
    val memReqWmask = Output(UInt(8.W))
    val memReqReady = Input(Bool())
    val memRespValid = Input(Bool())
    val memRespData = Input(UInt(64.W))
    val memRespError = Input(Bool())
  })

  private val params = GewuPtwParams(
    cfxId = 4,
    nSets = 2,
    nWays = 8,
    nSuperEntries = 4,
    nRequesters = 1,
    maxOutstandingWalks = 1,
    pteCacheEntries = 16,
    paRamBase = 0,
    paRamSize = BigInt(1) << 30,
    romBase = BigInt("ffffffff0000", 16),
    romSize = 0x10000)

  private val ptw = Module(new GewuPtw(params))
  ptw.io.runMode := io.runMode
  ptw.io.ptbr := io.ptbr
  ptw.io.asid := 0.U
  ptw.io.req.valid := io.reqValid
  ptw.io.req.bits.va := io.reqVa
  ptw.io.req.bits.isFetch := io.reqFetch
  ptw.io.req.bits.isWrite := io.reqWrite
  ptw.io.cmd.valid := false.B
  ptw.io.cmd.bits := 0.U.asTypeOf(new GewuPtwCommand)
  ptw.io.mem.req.ready := io.memReqReady
  ptw.io.mem.resp.valid := io.memRespValid
  ptw.io.mem.resp.bits.data := io.memRespData
  ptw.io.mem.resp.bits.error := io.memRespError

  io.respValid := ptw.io.resp.valid
  io.respFault := ptw.io.resp.bits.fault
  io.respDetail := ptw.io.resp.bits.detail
  io.respInfo := ptw.io.resp.bits.info
  io.respPa := ptw.io.resp.bits.pa
  io.memReqValid := ptw.io.mem.req.valid
  io.memReqAddr := ptw.io.mem.req.bits.addr
  io.memReqWrite := ptw.io.mem.req.bits.write
  io.memReqWdata := ptw.io.mem.req.bits.wdata
  io.memReqWmask := ptw.io.mem.req.bits.wmask
}

object GewuPtwUnitEmit extends App {
  val outDir = if (args.nonEmpty) args(0) else "."
  _root_.circt.stage.ChiselStage.emitSystemVerilog(
    new GewuPtwUnitHarness,
    Array(),
    Array("-o", s"$outDir/GewuPtwUnitHarness.sv"))
}
