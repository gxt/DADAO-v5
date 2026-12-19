// Standalone Verilator harness for GewuCache (unit-level evidence).
//
// The fake TileLink slave owns a 128-word backing store keyed by
// {PA[16:13], PA[5:3]} (tests keep the set index at 3 and tags in 0..15), so
// fills read real memory and dirty write-back Puts update it.

package gewu

import chisel3._
import chisel3.util._
import chisel3.experimental.{SourceInfo, UnlocatableSourceInfo}
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.{AddressSet, IdRange, TransferSizes}
import freechips.rocketchip.tilelink._

class GewuCacheUnitHarness extends Module {
  val io = IO(new Bundle {
    val reqValid = Input(Bool())
    val reqReady = Output(Bool())
    val reqAddr = Input(UInt(64.W))
    val reqWrite = Input(Bool())
    val reqWdata = Input(UInt(64.W))
    val reqWmask = Input(UInt(8.W))
    val respValid = Output(Bool())
    val respData = Output(UInt(64.W))
    val respError = Output(Bool())
    val errEnable = Input(Bool())
    val errAddr = Input(UInt(64.W))
    val errBeat = Input(UInt(3.W))
    val errCorrupt = Input(Bool())
    val getCount = Output(UInt(16.W))
    val putCount = Output(UInt(16.W))
  })

  implicit val params: Parameters = Parameters.empty
  private val client = TLMasterPortParameters.v1(Seq(TLMasterParameters.v1(
    name = "cache_unit",
    sourceId = IdRange(0, 1),
    supportsProbe = TransferSizes(1, 8),
    supportsGet = TransferSizes(1, 8),
    supportsPutFull = TransferSizes(1, 8),
    supportsPutPartial = TransferSizes(1, 8))))
  private val manager = TLSlavePortParameters.v1(
    Seq(TLSlaveParameters.v1(
      address = Seq(AddressSet(0, (BigInt(1) << 56) - 1)),
      supportsGet = TransferSizes(1, 8),
      supportsPutFull = TransferSizes(1, 8),
      supportsPutPartial = TransferSizes(1, 8),
      mayDenyGet = true,
      mayDenyPut = true)),
    beatBytes = 8)
  private val srcInfo: SourceInfo = UnlocatableSourceInfo
  private val edge = new TLEdgeOut(client, manager, params, srcInfo)

  private val cache = Module(new GewuCache(
    GewuCacheGeometry(sets = 128, ways = 8, lineBytes = 64,
      writeBack = true, withDirty = true, label = "unitbench"),
    edge, 1))

  cache.io.core.req.valid := io.reqValid
  cache.io.core.req.bits.addr := io.reqAddr
  cache.io.core.req.bits.vaddr := io.reqAddr
  cache.io.core.req.bits.write := io.reqWrite
  cache.io.core.req.bits.wdata := io.reqWdata
  cache.io.core.req.bits.wmask := io.reqWmask
  io.reqReady := cache.io.core.req.ready
  io.respValid := cache.io.core.resp.valid
  io.respData := cache.io.core.resp.bits.data
  io.respError := cache.io.core.resp.bits.error

  cache.io.ptw.req.valid := false.B
  cache.io.ptw.req.bits := 0.U.asTypeOf(new GewuCacheRequest)
  cache.io.maint.cmd.valid := false.B
  cache.io.maint.cmd.bits := 0.U.asTypeOf(new GewuCacheMaintCmd)

  // ---- backing store: initial word = 0xA5A5000000000000 | (key << 16) | key
  private val mem = RegInit(VecInit((0 until 128).map { i =>
    (BigInt("A5A5000000000000", 16) | (BigInt(i) << 16) | BigInt(i)).U(64.W)
  }))
  private def memKey(a: UInt): UInt = Cat(a(16, 13), a(5, 3))

  private val sIdle :: sResp :: Nil = Enum(2)
  private val state = RegInit(sIdle)
  private val dValid = RegInit(false.B)
  private val dOpcode = RegInit(0.U(3.W))
  private val dSize = RegInit(0.U(3.W))
  private val dSource = RegInit(0.U(2.W))
  private val dData = RegInit(0.U(64.W))
  private val dDenied = RegInit(false.B)
  private val dCorrupt = RegInit(false.B)
  private val getCountR = RegInit(0.U(16.W))
  private val putCountR = RegInit(0.U(16.W))
  io.getCount := getCountR
  io.putCount := putCountR

  private val aFire = cache.io.tl.a.valid && cache.io.tl.a.ready
  cache.io.tl.a.ready := state === sIdle
  cache.io.tl.d.valid := dValid
  cache.io.tl.d.bits.opcode := dOpcode
  cache.io.tl.d.bits.param := 0.U
  cache.io.tl.d.bits.size := dSize
  cache.io.tl.d.bits.source := dSource
  cache.io.tl.d.bits.sink := 0.U
  cache.io.tl.d.bits.denied := dDenied
  cache.io.tl.d.bits.corrupt := dCorrupt
  cache.io.tl.d.bits.data := dData

  private val addrNow = cache.io.tl.a.bits.address
  private val beatNow = addrNow(5, 3)
  private val keyNow = memKey(addrNow)
  private val errNow = io.errEnable && addrNow(55, 6) === io.errAddr(55, 6) &&
    beatNow === io.errBeat
  private val isGet = cache.io.tl.a.bits.opcode === TLMessages.Get

  when(aFire) {
    when(isGet) {
      dOpcode := TLMessages.AccessAckData
      dData := GewuCacheRules.laneOrder(mem(keyNow))
      dDenied := errNow && !io.errCorrupt
      dCorrupt := errNow && io.errCorrupt
      getCountR := getCountR + 1.U
    }.otherwise {
      mem(keyNow) := GewuCacheRules.addressOrder(cache.io.tl.a.bits.data)
      dOpcode := TLMessages.AccessAck
      dData := 0.U
      dDenied := false.B
      dCorrupt := false.B
      putCountR := putCountR + 1.U
    }
    dSize := cache.io.tl.a.bits.size
    dSource := cache.io.tl.a.bits.source
    dValid := true.B
    state := sResp
  }
  when(state === sResp && cache.io.tl.d.ready) {
    dValid := false.B
    state := sIdle
  }
}

object GewuCacheUnitEmit extends App {
  val outDir = if (args.nonEmpty) args(0) else "."
  _root_.circt.stage.ChiselStage.emitSystemVerilog(
    new GewuCacheUnitHarness,
    Array(),
    Array("-o", s"$outDir/GewuCacheUnitHarness.sv"))
}
