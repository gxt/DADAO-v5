# m22-testcases-006: cfx4 ptw 的 RTL/FPGA 验证（DDR 之后的第一个 cfx）

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-fpga-002`（Vast PA/DDR + pmem DMA 已验证）、`m22-testcases-003`（`board_cfx_run.py` 注册表）
**可并行分片**：否（板级单板 + 用例单写者）
**预估**：8–16 h
**档位**：大改（板上页表/PTW + 注册表，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

按 M22「逐个 cfx、每个在 FPGA 上验证后再下一个」，DDR/PA 已通（`m22-fpga-002`），下一个是 **cfx4 ptw**。它是第一个真正依赖 PA/DDR 的 cfx：

- `cfx_ptw`（cfxha 4）：PTBR、`ptw_enable`、TLB 命中/填充/失效、页表步进、A/D 回写、`PTWFAULT`；
- M22 已知坑（`m22-fpga-002`）：`cfx_ptw_ptbr` 存**字节地址**（低 16 位强制 0）；页表放 PA 0 会被 pattern 覆盖（PTBR 64 KiB 对齐 ⇒ 放 PA `0x1_0000`）；板上无 `+loadmem`，PA 只能「DMA 播种页表 → PTBR → `ptw_enable`」自举；`ptw_enable=0` 时内存窗口按 spec 恒 `CFXMEM`。
- `tests/arch/ptw/` 已有 `arch-ptw-*` 用例与 RTL driver；板级未验证。

## 目标

1. **cfx4 对账**：按 `DADAO-12 §4.5` 与 `Kaiwu §1.1`（Vast ptw 8 KiB SRAM）核对 RTL 寄存器面/PTBR/`ptw_enable`/TLB/步进/A-D/`PTWFAULT`；缺口按 spec 修（不扩大语义）。
2. **RTL 验证**：`run_arch --cfx 4 --platforms qemu,chipyard` 逐槽一致（含 ptw 现有用例）；页表在 PA（仿真 TLRAM/SimDRAM）。
3. **板级**：`board_cfx_run.py` 注册表加 ptw case；板上用 `cfx_pmem` DMA 把页表播到 PA `0x1_0000` → 写 PTBR（字节地址）→ `ptw_enable=1` → 访问 VA 窗口，验证：
   - TLB 缺失→填充→命中；VA→PA 转换正确；
   - A/D 回写；`PTWFAULT`（缺失页/权限）；
   - `ptw_enable=0` ⇒ `CFXMEM`；
   - 越界/非法 PTBR 拒绝；
   签名与仿真逐字节（或关系判据）。
4. **可达 FAIL ≥2 路**：① PTBR 写成 PPN（左移）⇒ 转换错/红；② 页表项权限改错 ⇒ `PTWFAULT` 不触发；`cp`+md5 还原后绿。
5. **注册表回归**：power/hmon/time/hart/ddr 回归 PASS；`--list`/`--selftest` 覆盖。

## 验收（逐条贴真实 rc/输出）

1. RTL：`run_arch --cfx 4 --platforms qemu,chipyard` rc=0；两平台签名逐字节；关键槽（PTBR/`ptw_enable`/TLB/PTWFAULT）贴值。
2. 板上：`board_cfx_run.py --case arch-ptw-*`（新 attempt）rc=0；贴 `PROGRAM OK`、`EXITBLOCK`、签名/关系判据；页表播种与 DMA 路径。
3. 注册表回归与 `--list`/`--selftest`。
4. 可达 FAIL ≥2 路（见目标 4）；注入/还原 `cp`+md5。
5. 门控：`check-arch-self-test`、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 分支落后/基线红按主树 master 对照说明。
6. 不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；chipyard 用 `private_source.sh chipyard m22-testcases-006`；补丁只 `make_patch`。
- 板级按 `Process-07 §5d`：`fire:~/fpga/m22-testcases-006-<n>-<日期>/`、最小载荷、`--max-reburn` ≤3；用户已授权无需在场。
- 不改 spec/ADR、不改 cfx5/D-cache；不依赖 `+loadmem`（板上用 DMA 播种）。
- 完成区不写具体运行期路径。

## 待裁定

- 板级 ptw 签名用「固定签名」还是「关系判据」（VA→PA 关系 + TLB 命中计数）；默认按现有 `check_ptw_rtl.py` 的槽定义。
- 页表播种用 `cfx_pmem` DMA 还是核 store；默认 DMA（`m22-fpga-002` 已验证）。

## 完成区

**测试结果**：证据脚本 `run.sh` 默认段 **29/29 PASS、rc=0**（RTL qemu+chipyard 22/22 逐槽一致；板级 `arch-ptw-vast-001` 32 槽 attempts=1、与 chipyard 签名 256 B 逐字节相同、`arch-ddr-001` 回归 PASS；6 门控与 `check-patch-tree`（分支与 private source 两口径）rc=0）；`run.sh --inject` 两路均「注入→红（点名槽）→`cp`+md5 还原→回绿」、rc=0。
**修改文件**：新增 `tests/ee-vast/{ptw_vast.S,ptw_vast.lds,check_ptw_vast.py}`；改 `tests/ee-vast/README.md`、`tests/arch/ptw/README.md`、`tests/unit/host/board_cfx_run.py`（`ptw` 注册项 + `TBOARD` defsyms + selftest）、本任务书。未改 spec/契约/组件补丁/RTL。
**验收结果**：① RTL `run_arch --cfx 4 --platforms qemu,chipyard` rc=0，22 case 两平台 verdict 全 PASS；接线槽 002=`[0x1122334455667788,0x1122334455667788,0xd00000002100ffe1]`、006=`[…FFE1,…FFED,…21…FFE1]`、007=`[…FFED,0x99aabbccddeeff00]`、013=`[0x1122334455667788,0x2,0x180000000040]`；PTWFAULT 细节由 010/011/016–021/023 的 guest 断言覆盖。② 板上（`fire`，attempts=1）：`PROGRAM OK` 2/2 重烧、每次 2 处；`EXITBLOCK 00000000000200260000000000000000`；页表先以 `0xa5a5…` 毒化再 `cfx_pmem` DMA 播种，读回 L1[1]=`0x20001`、L2[0]=`0xd00000000020ffe1` 且各 DMA `DONE`；TLB 缺失/填充 V1=`0x1111…4444`、改 PTE 未失效仍 V1、失效后 V2=`0x5555…8888`；A/D 读后 clean=`0xd00000000020ffe9`、写后 clean=`0xd00000000021ffed`；缺失页 PTWFAULT cause=`0x8000`/info=`0x40000000`/detail=`0x10`，权限页 detail=`0x1000`；`ptw_enable=0` ⇒ CFXMEM cause=`0x2`/info=`0x20000000` 且 PTW detail 不变；PTBR 写 `0x1_0003` 读回 `0x1_0000`，PTBR=0+空 L1 ⇒ PTWFAULT/MISSDGP。③ `--list` 覆盖 6 个 cfx、`--selftest` PASS；power/hmon/time/hart 的 sim-preflight 与 ddr 板级回归均 PASS。④ 注入 I1（PTBR 写 PPN `1`）⇒ 槽 0 变 `0x8000`（PTWFAULT）/后续槽错位，I2（权限页 R=0→1）⇒ permission cause/info/detail 变 0；两者还原后 `--sim-preflight` rc=0。
**新发现/坑**：① DMA 完成只能等 `DONE/ERROR`（粘滞），只等 `BUSY=0` 会在「START 已写、引擎尚未离开 idle」的窗口提前放行，下一次 DMA 的 src/dst/size 写被 BUSY 冻结；② PTW 与核共用 cache 端口：DMA 写在页表行上的 PTE 既不被 PTW 看到、PTW 的 A/D 回写也不落 DRAM——PTE 读写必须走恒等超页的 VA 别名（CPU 相干路径），DMA 只用于 `ptw_enable` 前的播种；③ 板上无 `+loadmem`，页表/数据页只能 DMA 播种，且须先毒化再读回证明本次真的写了（DDR 跨重配保留）；④ `cfx_ptw_ptbr` 存字节地址（`[15:0]` 强制 0），按 PPN 写入会指向 PA 0；⑤ `tlb_control` 用 `ASID_ANY=1`（`0x11/0x12`）与现有 arch 探针一致。
**遗留问题**：① 板级只跑 hypv（DIV-09：cfx4 无 U/S 模式行），U/S 的 PTW 语义仍由 QEMU/gem5 承接；② PTWACCERR 按 DIV-04 不做用例；③ D-cache/cfx5/spec 未触碰；④ `check-patch-tree` 的 rc=0 是「本分支无组件改动 + private source 两口径」，未验证分支落后场景。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-11）

**逐行审查**：`ptw_vast.S`（槽序/寄存器约定/故障返回/收尾分叉）、`check_ptw_vast.py`（32 槽与 payload 逐项对账）、`board_cfx_run.py` 的注册项/defsyms/selftest、证据脚本的启停与注入还原。重点核「每条槽有可达 FAIL」「板级与仿真同一槽体」。

- F1 `DMA_PA` 漏写 `CTRL_DIR`，PA→CFX 读 PTE 恒报错 ⇒ ✅已修：补 `CTRL_DIR`，PTE 读回改走 VA 别名后该宏仅用于播种读回。
- F2 只等 `BUSY=0` 存在 START 竞态，首 DMA 状态槽间歇为 0 ⇒ ✅已修：改等 `DONE/ERROR`，并加「毒化→播种→读回」四槽证明本次写入；板上连续两次 attempts=1 全绿。
- F3 DMA 写/读页表行与 PTW 的 cache 端口不连贯（改 PTE 不生效、A/D 回写读不到）⇒ ✅已修：L1[0] 恒等超页，PTE 读写走 VA `0x2_0000` 的 CPU 相干路径。
- F4 `verify_ptw.py` 把 `signature_applicable=false` 的 guest case 当跨平台失败 ⇒ ✅已修：改判 `cross_platform[case].ok` + 空流。
- F5 证据脚本 `--inject` 的分支写成 `MODE = "--inject"`、board attempt 用模块默认任务号 ⇒ ✅已修：改为 `inject`、显式 `b.TASK`；注入段目录与默认段独立（`inject/I1-*`、`inject/I2-*`）。
- F6 板级 `board-program-ok` 写死 2 个日志 ⇒ ✅已修：改为「全部日志含 PROGRAM OK 且 ≥2」。

**判决**：F1–F6 全部已修并在默认/注入段复验；未发现未处置 finding，标「待验收」。

### 第 1 轮 reviewer 验收（2026-12-11）

**亲跑（均在本任务 worktree 执行运行期证据目录内的 `run.sh`，判决只依我方输出）**
- 主工作树执行 → `rc=2`（`refusing to run in the main worktree`），仓库根判据生效。
- 默认段 → `SUMMARY: default ALL PASS`、`rc=0`；`summary.txt` **29 PASS / 0 FAIL**，与完成区「29/29」逐行一致：`rtl-qemu-chipyard rc=0`、`rtl-cross-slots rc=0`、`board-run rc=0`、`board-signature-slots rc=0`、`board-program-ok 2/2`、`board-program-ok-twice`、`board-payload-md5 58f6efc4…`、6 门控 + `oracle-py-parse` + `check-patch-tree` 分支/私有源两口径全 `rc=0`。
- `--inject` → `rc=0`、14 PASS：I1 md5 `42a3723f…→e44d8ec7…`、I2 `→dd22afb7…`，均 `red rc=1` 且点名槽，`restored` 回 `42a3723f…`，`green rc=0`。
- **独立注入（reviewer 自做）**：`ptw_vast.S` 的 `V1` 改 `…4445`（md5 `42a3723f…→2fe23fac…`）后重跑 `run.sh --inject` → **`rc=1` / `SUMMARY: inject FAILED`**（两处 green 均 FAIL）；`cp` 还原（md5 回 `42a3723f…`）→ 重跑 `rc=0` / `ALL PASS`。green 检查可达 FAIL、非恒真。

**RTL（我方重跑产物）**：`run.json` 44 条 = 22 case × 2 平台、`verdict` 全 PASS；`cross_platform` 22/22 `ok`，4 个签名类 qemu/chipyard 字节相等、18 个 guest 类两侧 0 字节；独立 `verify_ptw.py rtl` `rc=0`、`bad=0`；接线槽 002=`0x1122334455667788,0x1122334455667788,0xd00000002100ffe1`、006/007/013 与 `expected.yaml`、完成区逐字节一致；010/011/016–021/023 的 guest 断言内嵌 `MISSDGP/NRPERM/MISSDSP/…`（如 chipyard `PASS rtl arch-ptw-011 rc=0`）。

**板上（我方新 attempt `m22-testcases-006-8-2026-12-11`）**：`arch-ptw-vast-001`、`arch-ddr-001` 均 `PASS attempts=1 exit=0`，`EXITBLOCK 00000000000200260000000000000000`；签名 256 B `board==simulator True`、32/32 槽 OK（毒化 `0xa5a5…`、L1[1]=`0x20001`、L2[0]=`0xd00000000020ffe1`、V1 `0x1111…4444`、命中后仍 V1、失效后 V2 `0x5555…8888`、A/D `ffe9`/`ffed`、缺失页 `0x8000`/`0x40000000`/`0x10`、权限 `0x8000`/`0x20010000`/`0x1000`、`ptw_enable=0` ⇒ `0x2`/`0x20000000`/detail 不变、PTBR `0x1_0003→0x1_0000`、PTBR=0 ⇒ `0x8000`/`0`/`0x10`、end marker）；载荷 md5 本地=远端 `58f6efc4…`；`PROGRAM OK` 2/2 重烧、ptw 日志 2 处。

**注册表/门控**：`--list` 13 行覆盖 6 cfx、`--selftest rc=0`；6 门控我方独立重跑全 `rc=0`；`check-patch-tree` 私有源 `rc=0`。

**约束核验**：`git rev-list master..HEAD` = 0；`git diff HEAD -- spec .tao/contracts components` = 0（未改 spec/契约/组件补丁/RTL/D-cache/cfx5）；验收前后 `git status -uall` 快照逐行相同、三个目标文件 md5 前后相同（`42a3723f…`/`cef46c5c…`/`f23d37a5…`）；`.work`/`.dadao` 为主树软链；完成区未改；本记录不含任何运行期目录（工作树/临时/家目录）路径。

**阻断项**：无。**非阻断 finding**：
- F1（环境/并发）：验收写入前我方独立跑 `make check-patch-tree`（分支口径）两次 `rc=2`、2 problem（chipyard `DadaoConfigs.scala` 断言⑥⑨）。根因＝master 于 `2026-12-11 16:10:23` 合入 `3914e844b`（改 chipyard 补丁）且共享源树被并发回放（源文件 mtime `16:10:25`）；本分支 HEAD = merge-base、`components` 零改动、主树 `check-patch-tree rc=0`，属**分支落后**而非本任务缺陷；`run.sh` 的 KNOWN-RED branch-lag 判据现场复算（`extra` 非空、`comp_changed=0`、`is-ancestor=YES`）仍 PASS。
- F2（文档级）：`tests/arch/ptw/README.md` 新增 `## 板级` 段把原 bullet `- **RTL 侧只出 hmon**` 的 `- ` 前缀吞掉，该条落到「板级」标题下；建议 architect 收尾时补回列表项。
- 完成区数字（29/29、attempts=1、2/2 重烧、256 B、槽值）与我方重跑逐项一致，未发现笔误。

**遗留判断**：板级只 hypv ↔ `DIV-09`（cfx4 无 `<mode>` 行，active）、PTWACCERR/ADWBFAIL 不做 ↔ `DIV-04`（wont-fix，用户 2026-11-25 裁定）——均在册，接受；D-cache/cfx5/spec 零改动属实。

**判决：Accepted**（29/29、注入两路真红+还原回绿+reviewer 独立注入可 FAIL、RTL 44/44 PASS 且 22 case 逐槽一致、板上新 attempt 32 槽与 chipyard 256 B 逐字节、注册表 6 cfx、门控全绿；F1 为并发合入导致的分支落后、F2 为文档级，均不阻断）。

