# m22-testcases-007: cfx32 pmem 的 RTL/FPGA 验证

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-fpga-002`（已验证：Vast PA/DDR + pmem DMA 基本路径）、`m22-testcases-006`（已验证：board_cfx_run 注册表/ptw）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（寄存器/SRAM/DMA/中断面 + 板上，复核 ≤60 min）
**状态**：已验证
**派发条件**：无（与 cfx0/2 的 U/S 链无关）

## 背景

- **板上频率（用户 2026-12-14）**：本轮三个 cfx testcases 统一用 **50 MHz**（012 实测 WNS +1.515、Fmax 54.1）；若出现时延/时序导致的失败，再商讨 40/20 MHz。

按 M22「逐个 cfx、每个在 FPGA 上验证」，cfx4 已闭环；`m22-fpga-002` 的 `arch-ddr-001` 只覆盖了 pmem DMA 双向 + 越界，**不是完整的 cfx32 验证**。

现状：
- `cfx_pmem`（cfxha 32）：8 KiB SRAM、`cg8 rc0 pmem_exist`、`cg12/13/14` start/size/attr、`cg15 rc0–4` DMA 控制/状态、`cg16` 中断面（源 bit0）、`PA_FAULT`/`ERR_CODE`。
- `tdd/arch/pmem/` 已有 `arch-pmem-*` 与 RTL driver；板级 `board_cfx_run` 已支持 pmem DMA（`m22-fpga-002` 的 ddr case 借用了部分）。
- 已知坑：pmem SRAM 仅 8 KiB（偏移 `0x2000` 即 `CFXMEM`）；DMA 完成只能等 `DONE/ERROR`（粘滞）；DMA 与 D-cache 不保证一致（软件 `clean/invalidate`）。

## 目标

1. **cfx32 对账**：按 `DADAO-12 §4.8` 与 `Kaiwu §1.1` 核对寄存器面、8 KiB SRAM、DMA 控制/状态、`PA_FAULT`/`ERR_CODE`、`cg16` 中断面（mask/pending/ack）。
2. **RTL 验证**：`run_arch --cfx 32 --platforms qemu,chipyard` 逐槽一致（现有 `arch-pmem-*`）；补齐缺失槽（若发现缺口，按 spec 修）。
3. **板级**：`board_cfx_run.py` 注册表加 pmem case（独立于 ddr case）；板上验证：
   - SRAM 读写、越界 `CFXMEM`；
   - CFX→PA / PA→CFX DMA 双向逐字节；
   - `DONE`/`ERROR`、`PA_FAULT`/`ERR_CODE`；
   - `cg16` mask/pending/ack（至少 pending 置位/ack 清除的寄存器行为；不要求板上中断进入，若可做则加）；
   - 8 KiB 边界。
4. **可达 FAIL ≥2 路**：① DMA size 越界/SRAM 越界 ⇒ 红；② `cg16` pending/ack 语义改错 ⇒ 红；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr/ptw 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 32 --platforms qemu,chipyard` rc=0；两平台签名逐字节；关键槽（exist/start/size/attr/DMA status/中断面）贴值。
2. 板上：`board_cfx_run.py --case arch-pmem-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、签名/关系判据、DMA 逐字节。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-007`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-007-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认。
- 不改 `sdd/spec`/ADR；不依赖 `+loadmem`（板上 DMA/核 store 播种）。
- 完成区不写具体运行期路径。

## 待裁定

- `cg16` 中断：板上是否做「异步进入 cfx_hart」还是只验寄存器 pending/ack；默认只验寄存器，若时间允许加中断。
- DMA 与 D-cache 一致性：若 cfx5 已启用 D-cache，DMA 前后是否强制 `clean/invalidate`（默认按 spec 软件负责）。

## 完成区

**测试结果**：默认段 37/37 PASS（运行期证据目录内 `run.sh`；`--inject` 10/10 PASS）。RTL：`run_arch --cfx 32 --platforms qemu,chipyard` hmon/smon/umon 三模式 rc=0，4 case 两平台逐字节（001 48 槽 md5 `cb299a59…`、002 10 槽 `29972786…`、003 26 槽 `828d4eff…`、RTL 寄存器面 `arch-pmem-004` 69 槽 `c471d796…`）；cfx4/cfx5 smoke 不回退。板上（`fire`，新 attempt `m22-testcases-007-3-2026-12-15`）：`arch-pmem-vast-001` PASS（69 槽与仿真逐字节；DMA 双向、四类 setup 错误、BUSY、DONE/ERROR W1C、cg16 pending/ack、asynchronous entry）+ `arch-ddr-001` PASS（修 clean/invalidate 后槽 8=0x44）；两者 `EXITBLOCK 00000000000200260000000000000000`、PROGRAM OK 2/2、settle 14/9 ms、payload md5 `f98a499d…`。可达 FAIL：I1 越界仍启动 → 槽 39 红；I2 DONE 未置位 → 槽 25 红；`cp`+md5 还原后均绿。
**修改文件**：`hdl/chipyard/patches/generators/dadao-gewu/src/main/scala/gewu/GewuFile.scala.patch`、`hdl/chipyard/changelog.md`、`tdd/arch/pmem/{pmem.S,check_pmem.py,check_pmem_rtl.py,expected.yaml,README.md}`、`tdd/unit/host/board_cfx_run.py`、`tdd/ee-vast/ddr_vast.S`、新增 `tdd/ee-vast/check_pmem_vast.py`
**验收结果**：对账结论——RTL `dma_src`/`dma_dst` 原按 56 位截断写，与 `DADAO-12 §4.8`「64 位源地址」及 QEMU/gem5 不一致 ⇒ 已修为 64 位（使用时取低 42/56 位）；其余 cg0–cg16 逐条一致。50 MHz bit：运行期证据目录内 `vivado/50/out/top_genesys2_vast_50mhz.bit`，md5 `e6f8e1f7f5f91da297ed636da58d5c6a`（8,974,192 B，rc=0，来源 = 本任务私有树重新生成：master + 本任务 `GewuFile` 修复；008/009 可复用）；最终 STA WNS −4.145 ns / TNS −11897.037 ns / 失败端点 14705/377369、WHS +0.057；资源 LUT 145667（71.48%）/FF 123585（30.32%）/BRAM 257（57.75%）/DSP 38（4.52%）；用户 2026-12-14/15 裁定「板上通过即接受 50 MHz，WNS 只作记录」。门控：9 项 + `check-patch-tree`（私有源）+ `--source-state content=OK` 全 rc=0。
**新发现/坑**：① 50 MHz Vast 位流 Explore/Default 两次路由卡在 64–170 overlap 数小时，改 `--route-dir RuntimeOptimized` 后约 9 h 收敛出 bit（WNS −4.145，板上用例全过）；② `pmem.S` 多处随契约漂移（64 KiB SRAM→8 KiB、异步向量 `cg15 rc5`→`rc15`、`cg4 rc4`→`cg7 rc4`、故障现场 `rc3/rc4`→`rc4/rc5`、deleg 缺 cg16/cg7/cg15、`escape imms18=2` 已作废、monitor-first 的 multi/覆盖段已删，由 `arch-pmem-001` 覆盖）；③ `arch-ddr-001` 在带 D-cache 的 FPGA 配置下失败：`ddr_vast.S` 未按 `DADAO-12 §4.8` 做 D 侧 `clean`/`invalidate`（旧 bit 无 D-cache 时侥幸 PASS；槽 8 的 0 是 payload 在槽 7 mismatch 提前退出、未执行到槽 8），已修并复验槽 8=0x44。
**遗留问题**：无（50 MHz 时序不满足已按用户裁定接受；`pmem.S` 仍为 RTL-only 载体，未登记 `run_arch` 索引——qemu/gem5 交付态已开 PTW，直接按 PA 访问不适用）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| RTL `dma_src`/`dma_dst` 写入截到 56 位（spec 64 位寄存器、QEMU/gem5 64 位） | ✅已修 | `GewuFile.scala` 寄存器宽度 64、写入取全 `wdata`，补丁经 `make_patch` 重导出；changelog 增 M22 条目 | 私有树重建 rc=0；`run_arch --cfx 32` 三模式 PASS；寄存器面 69 槽 PASS |
| `pmem.S` 过期：64 KiB SRAM、旧 cg15/cg4 字段、deleg 缺位、作废的 `escape imms18=2` 与 monitor-first 多源段 | ✅已修 | 改 8 KiB 边界/偏移、`cg15 rc15`、`cg7 rc4`、`cg4 rc4/rc5`、deleg 三处、删过期段；`check_pmem.py`/`expected.yaml`/`README` 同步 | `check_pmem_rtl --only arch-pmem-004` 69 槽 PASS；`--selfcheck` PASS |
| 板上 `arch-ddr-001` 在带 D-cache 配置下 PA→CFX DMA 读到旧 DDR（槽 7 前 mismatch，槽 8 未执行） | ✅已修 | `ddr_vast.S` 增加 `cfx_cache` D 侧 clean（PA→CFX 源）/invalidate（CPU 读 DMA 目标前），`perm_mon` 开 `cfx_cache` | 同 bit 板上重跑：`arch-ddr-001` PASS、槽 8=0x44、槽 9=2、槽 10=0x40000000 |
| `run.sh` 板级 settle 浮点解析失败、板级用例口径混入 ddr | ✅已修 | `int(...)` 取整；板级同时跑 pmem+ddr（修后均可过） | `default` 37/37 PASS、`--inject` 10/10 PASS |
| 注释/任务号合规（AGENTS §9）：新增注释只用契约指针/事实，代码无任务号 | ✅已修 | 自审逐条复查改动注释 | `check-task-number-refs` PASS；`check-knowledge-refs` PASS |

### 第 1 轮 reviewer 验收

**重跑记录（本人执行，真实 rc）**
- 仓库根执行运行期证据目录内的 `run.sh`（`SKIP_BOARD=1`）：`SUMMARY: default ALL PASS`，rc=0（32 条 `PASS` + 1 条板段 `SKIP board`）。
- 同一 `run.sh --inject`：`SUMMARY: inject ALL PASS`，rc=0；I1 红在槽 39、I2 红在槽 25，`cp` 还原后 `pmem.S` md5 `6bb7816b…` 与注入前相等。
- 在主工作树执行同一 `run.sh`：`run.sh: refusing to run in the main worktree`，rc=2（脚本仓库根判据成立）。
- 独立第 3 路注入：`pmem.S` 的 `PMEM_SRAM + 0x2000` 改 `0x1FF8` ⇒ `check_pmem_rtl --only arch-pmem-004` rc=1、红槽 05/06/07；`cp` 还原 md5 相等 ⇒ 重跑 rc=0（`PASS arch-pmem-004/hmon（69 槽）`）。
- `run_arch --cfx 4,5 --platforms qemu,chipyard --level smoke` rc=0（3 case × 2 平台 PASS，cfx4/5 不回退）；`check_pmem_rtl --selfcheck` rc=0（48/10/26/69 槽现场派生 == `expected.yaml`）。
- 门控：9 项 + `check-patch-tree`（私有源）+ `--source-state content=OK` 全 rc=0；`check_task_number_refs` rc=0。
- 签名 md5（本人重跑）：001 `cb299a59`、002 `29972786`、003 `828d4eff`、004 `c471d796`，每例 qemu/chipyard `cmp` 全同；槽数 48/10/26/69 与完成区一致。

**板上 / bit（输入绑定 + 独立断言重跑，未复烧）**
- bit md5 `e6f8e1f7f5f91da297ed636da58d5c6a`（8,974,192 B）在任务书、证据目录、板端 attempt 的 `README` 三处一致；该 payload 的 `GewuFile.sv` 为 `reg [63:0] dmaSrc` + `dmaSrc <= io_wdata`（引擎取 `[41:0]`/`[55:0]`），旧 payload 为 `reg [55:0] dmaSrc` ⇒ 新旧 bit 可区分，且新 bit 确含 dma 修复。
- 本人重跑 `verify_pmem.py board` rc=0：`2 case(s), signature 552 B byte-identical`；`expect` 重算与留存期望流 `cmp` 相同；`arch-ddr-001` 槽 8=0x44、槽 9=2、槽 10=0x40000000、END_MARKER 在位；`PROGRAM OK` 2/2、payload md5 `f98a499d…`（本地 == 板端）。
- 未复烧：单板正被并行任务占用且上下电须用户确认 ⇒ 该段为采信项（其余均为亲跑）。

**约束核验**
- dma 修复与 `DADAO-12 §4.8`「64 位、CFX 取低 42 / PA 取低 56、高位忽略」、`contract-see`、QEMU（`pmem_dma_src` 为 64 位 + 使用处掩码）一致；补丁相对基线只动 dma 两处声明、两处写入（+2 行注释），私有树与基线的 RTL 差异仅此一处。
- `pmem.S` 的 8 KiB/`0x2000` CFXMEM、异步向量 `cg15 rc15`、`cg7 rc4`、`cg4 rc4/rc5`、deleg（pmem 清 8/12–16、hart 清 4/5/7/15/16、smon 清 8/9/15，`bit3` 按规范固定 1）逐条对 `Kaiwu`/`DADAO-12` 核过；multi/覆盖段删除后由 `arch-pmem-001` 承接（`pmem_oracle.py` 含对应槽）。
- `ddr_vast.S` 的 `0x4009`/`0x400A` 符合 `contract-cache` CACHE-09（bit14=D、`[3:2]=10` PA 区间、`01` clean / `10` invalidate），clean 在 START 前、invalidate 在 DONE 后，未改槽位与期望；`board_cfx_run.py` 新增 pmem 项后 `--list`/`--selftest` rc=0，既有 cfx 用例仍在表内。
- 未改 `sdd/spec`、`sdd/contracts`；无新 commit（`BASE == HEAD`，全部未提交）。

**合并归并清单（`git merge-file` 三方实测）**
1. `GewuFile.scala.patch`：正文自动合并（007 的 64 位 dma 与 018 的寄存/Decoupled 不重叠，合后两者均在），仅文件头冲突（`index` / `@@ +1,N`）⇒ 取 master 头按合后行数重写，或合并后 `make_patch` 重导出。
2. `changelog.md`：1 处冲突（007 条目 vs 016 条目插入点）⇒ 两条都留。
3. `board_cfx_run.py`：与 master 无冲突；与 008/009 各 4 处冲突（常量块、`REGISTRY`、`_defsyms` 分派、selftest `registry covers` 集合）⇒ 四处取并集。
4. 合并后必做：018 证据脚本的 `gewu-file/dma-src-dst-untouched` 仍写死 `gp.paBits.W`，007 一合入即转红 ⇒ 同批改断言；再跑 `check-patch-tree`、`run_arch --cfx 32` 三模式，并按新 bit 复跑 008/009 的板级例。

**非阻断 finding**：① 完成区「修改文件」漏列本任务书（005/006 均列「本任务书」）⇒ 收尾提交补一行；② `pmem.S` 上方旧注释「deleg 放开 cg4/5/8/9」与新值（清 4/5/7/15/16）不符 ⇒ 改注释；③ 证据 helper 不带 `M22_TC007_ROOT` 时会落到主工作树（本次靠 `run.sh` 注入环境变量才正确）。

**判决**：Accepted（快检查全量亲跑 + 长跑/板上证据的输入绑定、抽样与注入全过；唯一采信项为未复烧的板上运行，已注明理由）。
