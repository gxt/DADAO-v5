# `tdd/shared/` — 共享测试基础设施（非用例）

> `sdd/process/Process-09/`：本目录只放**非用例**的共享件（被 ≥2 个 scope/套件复用，或基础
> harness 的固定数据）。判据与三类 glue 的定义见 `Process-09`。

| 子目录 / 文件 | 内容 | 谁用 |
|---|---|---|
| `asm/` | `machine-{tiny,vast}.inc`（由 `sdd/data/machine.yaml` + `tdd/ee-<env>/runtime.yaml` 生成的几何符号）+ `signature.inc` | bootrom / crt0 / arch 向量 |
| `asm/signature.inc` | 签名流机制：`SIG_BEGIN buf,count`（预填 `0xdeadbeef`）/ `SIGUPD reg`（8 字节槽 + 前进）/ `SIG_DUMP buf,count`（`SYS_WRITE` handle 1 块写，失败回退 `SYS_WRITEC`）/ `SIG_DUMP_CHARS`（逐字节，仅作 `SIG_DUMP` 回退；无直接调用点） | `tdd/inst/macros/inst_test.inc`（`__REC`/收尾）；`tdd/arch/common/env-*.S`（整段 dump）；host 侧解析 `tdd/shared/signature.py`（arch 探针的 word-builder 发射器也在同一个 `.py` 里，机制只此一份） |
| `signature.py` | 签名流机制 **host 侧（唯一实现）**（由 `tdd/tools/lib/` 迁入）：`parse`/`compare`/`unwritten`（8 字节槽、大端、`0xdeadbeef` = 未写）+ `capture`（qemu / gem5 / chipyard / qemu-bootrom 取流）+ `Emitter`（arch word-builder 探针的 `SIG_BEGIN`/`SIGUPD`/`SIG_DUMP` 等价指令）+ 退出分类 `guest_signal_death`/`fault_name`/`classify_exit`/`classify_guest_exit`（128+signo / 机器故障 / 实有 cfxHA 唯一实现） | `tdd/ee-tiny/run_inst_tiny.py`、`tdd/tools/arch/node_probe_prelude.py`、`tdd/arch/ptw/carrier_tlb.py`、`tdd/tools/inst/check_inst_sig.py`、`idl/tools/idl_qemu_state.py`（仅按 `_capture_qemu` 参数口径取流）；退出分类：`tdd/ee-tiny/run_picolibc_tests_tiny.py`、`tdd/ee-tiny/run_embench_tiny.py`、`tdd/ee-tiny/run_ansibench_tiny.py`、`tdd/ee-tiny/run_picolibc_clock_probe.py`、`tdd/ee-user/run_embench_user.py`、`tdd/ee-user/run_llvm_ts_user.py`、`tdd/ee-user/run_ansibench_user.py`、`tdd/ee-user/run_libc_test_user.py`（`guest_signal_death(case, rc)` 适配器转调共享）、`tdd/tools/arch/run_m5_e2e.py`、`tdd/tools/unit/run_codegen_e2e.py`、`tdd/tools/unit/run_elf_e2e.py` |

> **平台差异（复核实测；更新）**：chipyard 预置 handle 1；QEMU 自
> 把**未打开**的 handle 1/2 直接映射 semihosting console（`-semihosting-config
> chardev=` 的 sink），两者块写直接生效；gem5 仍需宿主先 `SYS_OPEN(":tt")`，未打开时块写返回
> 「整段未写」⇒ 只有 gem5 走 `SIG_DUMP_CHARS` 式的 `SYS_WRITEC` 回退（逐字节）。两条路径**字节一致**
> （三平台 224 B 同 md5 已验）。大签名块（M17 四方差分）在 gem5 上仍要留意逐字节回退的开销。

> **机器几何真源已迁出本目录**：几何/能力在 `sdd/data/machine.yaml`，
> 执行环境在 `sdd/data/exec-envs.yaml`，套件开关在 `sdd/data/tests-matrix.yaml`，
> 测试侧运行布局在 `tdd/ee-{tiny,vast}/runtime.yaml`；读取统一走
> `tdd/tools/lib/machine_profile.py`。本目录不再有测试侧 profile 表。

> ****：Tiny 专属 bootrom 与
> `tests_freestanding_tiny.lds` 集中到 `tdd/ee-tiny/`；qemu-user / gem5 SE 的
> `crt0/minimal_crt0.s`、`runtime/*`、`linker/dadao-common.lds`、`linker/dadao-dyn.lds` 集中到
> `tdd/ee-user/`（均平铺）；本目录只留共用 BootROM 与 Vast 布局脚本。
> ****：Vast 的 step5 BootROM 固件与 `linker/kaiwu-vast.lds`
> 集中到 `tdd/ee-vast/`（平铺）；`linker/` 子目录随之消失。
> ****：`bootrom/` 下的 Tiny 残留（`bootrom.lds`、`tiny_crt.S`、
> `tiny_smoke.S`、`semihost_msg.inc`）→ `tdd/ee-tiny/`；K1 boot 链固件（原 `bootrom/k0/`，
> 实为 Kaiwu-Vast，以 `_k0_vast` 后缀与 step5 的 `hmon_vast.S`/`smon_vast.S` 区分）→ `tdd/ee-vast/`
> （均平铺）；`bootrom/` 子目录随之消失，本目录只剩 `asm/`、`init/`。
> ****：BootROM 固件源与构建器已迁至仓库根
> `firmware/`（`tiny/`、`vast/`、`build/`、`lib/`）；上文历史路径仅记录当时落点。

## 纪律

- **不放用例**：用例本体在 `tdd/{inst,arch,unit,tset}/`；驱动在 `tdd/tools/`。
- **不放套件独有 glue**：只被一个套件用的 glue 放 `tdd/tset/<suite>/`（如
  `embench_runtime.c` / `embench_include/`）。
- **不改上游**：本目录的文件都是我们自己的；要改上游组件源码 ⇒ `hdl/<name>/patches/`。
- 旧入口 `tdd/scripts/` 已于 （P6 收口）删除；迁移去向见
  `tdd/INVENTORY.md`。
