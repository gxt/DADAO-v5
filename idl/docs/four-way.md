# IDL 四方差分口径（`m17-idl-005`）

> **定位**：M17 四方差分（IDL / QEMU / gem5 / chipyard）的判据、平台集与用例清单
> 机制。驱动 = `idl/tools/idl_four_way.py`；门控 = `make check-idl`（L2）。
> **不做 ISA 语义**：语义仍以 `spec/SimRISC-*` + `idl/*.idl` 为准；本文只定义
> 「同一份 ELF 在四方之间比较什么、怎么比」。

## 1. 判据

一个镜像（`tests/inst/<册>/<id>.S` 编译成**同一份 ELF**）的四方判据：

1. **签名槽流逐槽全等**：每方把收尾结果缓冲按 8 字节/槽输出（`tests/shared/asm/signature.inc`），
   host 侧用 `tests/shared/signature.py`（`m16-testcases-005` 起的唯一一份；任务背景里
   的 `tools/testcases/lib/signature.py` 是迁移前旧路径）的 `parse(..., sentinel=False)`
   （inst 口径）切成「链例检查点数」个槽，四方逐槽相等；
2. **退出码全等**：IDL 的 guest `SYS_EXIT` 码（`idl_exec.py --state-out` 的
   `exit_code`）与三方进程退出码相等；
3. **每方对独立 oracle**：每方槽值再与 `tests/data/inst-signature/expected.tsv`
   （由 `.S` 内联常量 / `WDATA` 数据区派生）逐槽比对（`kind=value/table`）；
   `kind=relation` 无数值（运行期关系由 guest 断言），`kind=unwritten` 判红。
   四方一致但**全错**时仍红——**期望不从实测反推**。

逐指令 trace 不参与判据（红后归因用 `idl/tools/idl_check_trace.py`，
`idl/docs/trace-format.md`）。

## 2. 平台集

- IDL 是固定一方；`--platforms` 选另外三方：
  - **L2 / 主控机**：默认 `qemu` ⇒ **IDL + QEMU**，不依赖 gem5/Verilator 构建；
  - **节点 / 收口**：`--platforms qemu,gem5,chipyard` ⇒ 全四方。
- 任一选中平台缺可执行文件/固件 ⇒ **ERROR（rc=2）**，不静默跳过。
- 构建与三方启动**复用** `tests/ee-tiny/run_inst_tiny.py` 的既有路径（同一套
  LLVM 汇编/链接、QEMU `-bios/-kernel`、gem5 FS、chipyard `+loadmem`）；
  签名取流/解析复用 `tests/shared/signature.py`（`capture`/`parse`/`compare`），
  不新建第二套。

## 3. IDL 侧签名流：`SYS_WRITE` 不可用

`SIG_DUMP` 的收尾路径是「先 `SYS_WRITE`（handle 1）块写，未写完再 `SYS_WRITEC`
逐字节回退」（`tests/shared/asm/signature.inc`）。IDL 执行器**不提供块写通道**：

- `SYS_WRITE` 按「不可用」处理：读参数块 `{handle, buf, nbytes}`，
  `rd8 = nbytes`（`contract-semihosting §3` 的「未写字节数」= 全部未写），
  `rd8_defined = true`；
- guest 的 `SIG_DUMP` 据此走 `SYS_WRITEC` 逐字节回退，字节写进执行器既有的
  `output` 观测面（`--image-out` 落盘）；
- 因此 IDL 与 QEMU/gem5 的实测路径一致：本任务的 `tests/inst` 载体用 `SIG_DUMP`
  （先 `SYS_WRITE` 块写、未写完再 `SYS_WRITEC` 逐字节回退，见上）；IDL 因
  `SYS_WRITE` 不可用走逐字节回退，两条路径的字节流相同。

`tests/inst` 的镜像**不预填**哨兵，合法槽值本身可为 `0x00000000deadbeef`；
解析统一 `sentinel=False`，「漏跑」由 `expected.tsv` 的 `kind=unwritten` 静态判。

## 4. 用例清单机制

`idl/data/idl_exec_cases.toml`：

- `[[case]]` = **主清单**（进 `make check-idl`）：`image`（相对仓库根的 `.S`）+
  `category`；
- `[[pending]]` = 阶段一收口后**必须为空**（段缺失或空数组）——能力缺口另立任务，
  不得用 `pending` 静默降低覆盖（`m17-idl-010` 加硬断言）。

门控在 `check_four_way.py` 内**现场派生**并断言：

```
{[[case]].image} == {tests/inst/*/*.S} − {[[pending]].image}
```

即「主清单集合 == 现场派生集合减去 pending」；`pending` 非空 ⇒ rc=2（文案「pending
必须为空」），不再接受「一致地把一条移进 pending」。集合按 glob 现场统计，不写死
镜像数；FP 册（`07-floating-point`）自 `m17-idl-013` 起已整册（50 例）纳入主清单；
cfx 权限轴的 2 个拒绝路径载体（`11-cfx/cfxreg_deny_cfxperm.S`、
`cfxtrap_deny_cfxperm.S`，`m17-idl-020`）同步纳入 ⇒ 主清单 274。

## 5. 用法与退出码

```
python3 idl/tools/idl_four_way.py                                   # IDL + QEMU（L2）
python3 idl/tools/idl_four_way.py --platforms qemu,gem5,chipyard    # 全四方
python3 idl/tools/idl_four_way.py --only ld.o_rrii_rd               # 单例诊断
make check-idl                                                         # L2 门控
```

退出码：`0` = 全部一致；`1` = 有 FAIL；`2` = setup/清单/输入错误；
`75` = 共享构建树有活跃写者（`writer-guard` 拒绝，见 `docs/Process-07 §2.1`）。

## 6. 平台分叉的处置（不静默跳过）

某例只在个别平台红时，**不得**移入 `pending`、不得放宽断言或加「分歧即放过」的
兼容桩：保留现场（日志/槽值/rc）→ 逐条归因到 issue/分歧登记 → 在任务书「遗留问题」
写清「哪一例、哪一方、哪一位、归属 issue」，其余例照常收口。

实例（`m17-idl-020` 的 `cfxreg`/`cfxtrap` 拒绝例）：`CFXPERM` 的 `cause_info` 给
指令编码而非触发地址曾在 QEMU/gem5 上成立（`ISS-469`），两平台据 ADR-0062 修后
`make check-idl` 与 gem5 全绿；**chipyard 仍红**，归 `tests/arch/expected-divergences.yaml`
的 `DIV-07`（hypv 下不强制 cfx 来源掩码判权，等 `m17-chipyard-001` 关闭）。

## 7. `expected-divergences.yaml` 的逐槽例外

`tests/arch/expected-divergences.yaml` 的条目可选 `slots`（0 基 `slot` + 平台期望
值）。`idl_four_way.py` **只采用与本用例镜像匹配**的条目；匹配口径比 `tests/arch`
的 `load_divergence_slots`（仅按用例 id 精确匹配）更宽：`case` 写 `.S` 相对路径、
文件名或用例 id（如 `escape_ciii_cfx`）均可；
条目 `scope` 必须含被声明平台，且必须有 `close_when`（例外须可关闭）。文件缺失、
YAML 解析失败、`slots` 结构错、同一（`case`, 平台, 槽）重复登记 ⇒ **rc=2**，
不静默忽略。

对每个「用例 × 声明平台」的槽：

- **生效**：声明值 = 该平台实测值，且实测值 ≠ 其它方一致值（确有差异）⇒ 该槽
  **不参与**四方逐槽全等，改判「实测 = 声明值」；应用项在输出
  `DIV <id> 槽 N（0 基）...` 与 JSON `records[].divergences`（`id`/`slot`/
  `platform`/`declared`/`spec`）中标注。
- **未生效（无差异）**：实测值 = 其它方一致值 ⇒ 判红「条目应删除」。差异已修好
  还留着例外，会让后续回归失去判据。
- **未生效（声明值不符）**：实测值 ≠ 声明值 ⇒ 判红「条目值需更新」，**不**按
  声明值放过。
- `case` 写错/未匹配同理不生效，该例按原判据红，失败行提示「该槽无生效的 DIV
  逐槽例外」。

例外只作用于声明平台的那一个槽：其它平台（含 `expected.tsv` 逐槽 oracle）与
其余槽位判据完全不变，不得因例外放宽。例外关闭后必须删除条目（`tests/arch` 与
四方共用同一份登记）。

## 8. M20 基准快照

- 2026-11-30：`make check-idl-full` **274/274**、`make check-idl` 274/274；各引擎 md5 与已知 GAP 的完整清单见 `docs/TestReports/M20-四方差分与longrace基准.md`。
- 该报告同时是longrace（`make longrace`）成员与预算的书面化基准；成员真源仍是 `tools/testcases/longrace.py::DEFAULT_MEMBERS`。
