# m20-gem5-005: gem5 cfx 寄存器与异常迁移

**模块**：gem5
**项目里程碑**：M20
**依赖**：W1（`m20-spec-002`/`m20-idl-001`/`m20-llvm-004`）；M16/M17 收口后派发
**可并行分片**：否（gem5 组件写者）
**预估**：4–8 h
**档位**：大改（组件）
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径：新 cg4/5/6/7、scratch 2..16、PTWFAULT/PTWACCERR、cfx 编号、UART32/33（cfxha61 异步源）、中断删除、每 cfx 五种原因。

## 范围

- `components/gem5/patches/**` 的 `node_cfx`/`tiny_cfx`/`fs_machine`/PTW/TLB/cause/别名；
- UART32/33 异步源、`cfx_hart` 捕获；PTW `cfx_ptw cg8 rc4`；time/hart/power；
- 相关 gem5 unit/探针、changelog、补丁序列。

## 验收

1. 与 QEMU 同口径；旧 cg/旧名称/旧编号残留 0；不改 QEMU/RTL/Linux。
2. `check-gem5-decode`、`check-patch-tree` gem5 段 0 problem、代表集真 rc；安装根/构建树 md5 一致。
3. PTW 用例按既有 PTW 路径适配为 `PTWFAULT 1<<15` + `cfx_ptw cg8 rc4` ID；不新增专用 PTWFAULT/PTWACCERR 用例。
4. 至少一条可达 FAIL；证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-gem5-005`）；不提交 git；不改 `spec/`、契约、qemu/RTL/内核/LLVM；组件补丁按 `docs/Process-01` 重导。

## 完成区

**测试结果**：证据 `run.sh` **18/18 PASS（rc=0）**：私有 `build-gem5`；`check-gem5-decode`（263/263 正例、391/391 反例、30/30 legality、failures 0）；`check-wuming-cycles`；`check-component-changelog`；`check-patch-tree`（私有树 12 集/464 patch，gem5 段 **0 problem**）；`check-tiny-hmon`（**250 checks/50 records PASS**，见"坑"）；探针 `check_node_cfx_m20.py` **4/4**（layout/reserved/ptw/负控 0xE0）。注入旧编号（`kCfxhaMap` 62→34）⇒ 探针 rc=1（layout 在 `cfx_time` 处 0xF3）→ `cp`+md5 还原、重建 ⇒ rc=0、`--source-state gem5` 干净。已知红（非本任务引入）：`check-idl` 9/274（`m20-testcases-013` 前置）；`tests/arch` PTW 驱动 parse 红与干净 master **逐行同一行**（归 `m20-testcases-006`）。
**修改文件**：`components/gem5/patches/src/arch/dadao/{node_cfx.hh,node_cfx.cc,tiny_cfx.hh,tiny_cfx.cc,fs_machine.hh,fs_machine.cc,node_tlb.cc,isa.cc,exec/b6.cc,decode/decode_table.inc,decode/decode_assertions.inc}.patch`（11）、`components/gem5/{decode-assertions.tsv,README.md,changelog.md}`、`tests/unit/gem5/tiny_hmon/{tiny_hmon.S,expected.yaml,README.md}`、`tests/unit/gem5/check_tiny_hmon.py`、新增 `tools/gem5/check_node_cfx_m20.py`；运行期证据目录内 `run.sh`。
**验收结果**：私有源树（`tools/infra/private_source.sh` 建的运行期树）HEAD = base `c8222cc` + 1（clean，106 patch ↔ `series`）；`gem5.opt` md5 见证据末行（本次 `b6d47e…`；同一源码重复链接 md5 会变，见"坑"）；`check-patch-tree` 12 集/464 patch OK、0 problem；注入/还原 `node_cfx.cc` md5 `607ed138f73a5cd03ded9803a1a21bb1`（一致）；Tiny 固件 `47a7e620…` 原样还原。残留扫描：`cfx_llc`/`IPI`/`UART0`/`UART1`/`ADWBFAIL`/`cg5 rc8` 在 gem5 补丁+README 均 0 命中（gem5 本无 LLC/IPI/power 后三项条目，删除面为空）。
**新发现/坑**：① `make check-module COMPONENT=gem5` 不可用：`install-host-private` 只接受 llvm/qemu，`check_module.OWNED_TOOL` 无 gem5 ⇒ 先 rc=2 缺私有安装根、补装亦 TypeError/KeyError；本次按 `module_gates.toml` 的三项单独跑（同一 target 列表）；缺口登记为 `ISS-m20-013`。② `tests/arch` PTW 驱动解析 `contract-see §6.1/§6.1.1`，契约 0.8.1 改写后 parse 失败；master 与新引擎失败行逐字相同 ⇒ 归 006，本任务用探针覆盖同一 PTW 路径。③ `check-gem5-decode` 基线 drift 属实：契约 legality 已改而 gem5 解码表仍旧（master 同样 stale），按 `contracts/opcodes.yaml` 重生成 3 份生成物。④ 探针负控不能用 `cg4 rc0`（旧/新布局同为 3，恒真），改用 `cg6 rc1`（旧 scratch=0 vs 新 space_start）。⑤ Tiny 共享固件仍旧槽 ⇒ `check-tiny-hmon` 在 013 合入前红；证据脚本临时套用 013 文档映射并以 md5 还原。⑥ UART 本机无设备 ⇒ `cg16 rc17` 无硬件事件源，bit61 已接入仲裁但端到端异步进入不可测。⑦ `gem5.opt` 每次 relink 的 md5 **不可作内容判据**（内嵌构建时间戳；同源多次 relink 得 `b6d47e…`/`1d39b2…`/`a4e6065b…`/`8195be16…`）：内容级判据以 decode 263/263+391/391+30/30、探针 4/4、`check-tiny-hmon` 250 checks 为准，且这些用例都跑在被测二进制上。
**遗留问题**：UART 异步进入端到端（需设备模型或确认仅寄存器面）；`check-module` 的 gem5 支持（infra，`ISS-m20-013`）；`tests/arch`/`check-idl` 迁移（006/013）。

## 审阅记录

#### 第 1 轮 engineer 自审

**逐行审查范围**：`node_cfx.{hh,cc}`、`tiny_cfx.{hh,cc}`、`fs_machine.{hh,cc}`、`node_tlb.cc`、`isa.cc`、`exec/b6.cc`、单元固件与探针；对照 `spec/DADAO-12` §3.5–§3.8/§4.5/§4.7/§4.9–§4.11、§1 保留集与 `contract-see` §6.1/§6.1.1。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `tiny_hmon.S` 反向断言仍按旧布局读 `cg4 rc3`（新布局为 `prev_intr_mask`），check 43 得 0xf0f≠0xf | ✅已修 | 改读 `cg7 rc3`（excp_sync_num） | `check-tiny-hmon` 250 PASS |
| F2 探针负控用 `cg4 rc0`，新旧布局同为 3 ⇒ 恒真 | ✅已修 | 负控改 `cg6 rc1`（旧 scratch=0 vs 新 `space_start[0]`） | 负控 rc=0xE0；主体 rc=0 |
| F3 `cfxRegPtr` 引用不存在的 `s.uartExist` | ✅已修 | `NodeUartState::exist` 字段 + `s.uart.exist` | 编译/探针通过 |
| F4 单元固件 16 处槽位仍旧布局（含 scratch/空间/cause） | ✅已修 | 迁移到 cg4/5/6/7 + scratch `rc63`；md5 更新 | 250 checks PASS |
| F5 `b6.cc`/`node_tlb.cc` 注释仍写 `cg5 rc8-rc11`/`CFXMEM[56]` | ✅已修 | 注释改 `cg5 rc0-rc3` / PTWACCERR，重导出 2 份 patch | `check-patch-tree` 0 problem |
| F6 证据运行中改源码会污染注入/还原链 | ✅已修 | 终止运行→提交→重建→重跑（作废 1 次全量 run） | 末次 `run.sh` 18/18 |
| F7 scratch N 由 4 改 2（契约复位值），内核侧需自配更大 N | ⏸延后 | 按契约取 2；内核消费归 `m20-linux-001` | 探针检查 `cg7 rc6 == 2` |
| F8 `PTWACCERR`（`cg8 rc4` bit15）无用例 | ❌不修 | 按验收 3「不新增专用 PTWFAULT/PTWACCERR 用例」不阻断；写路径与已测 `cg4 rc0` 写、`cg5 rc4` 读同走 `cfxRegPtr(write)` → nullptr 分支 | 同一分支已由 reserved 用例覆盖 |

**判决**：F1–F6 已修并复验，F7/F8 有据延后/不修 ⇒ 可标「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录**（均在 worktree 根以相对路径执行；证据＝运行期证据目录内的 `run.sh`）：
- 证据脚本 `run.sh` 全量重跑 2 次：第 1 次 `SUMMARY checks=18 failures=0`；第 2 次 `RUN2_RC=0`、`SUMMARY checks=18 failures=0`（build-gem5 / check-gem5-decode / check-wuming-cycles / check-patch-tree 0 problem 且 gem5 段 0 / check-component-changelog / check-tiny-hmon 250 checks / 探针 layout+reserved+ptw+负控 0xE0 / 注入→红→还原→回绿 / source-state 全 PASS）。
- `check-gem5-decode` 日志：`positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`。
- 完成区数字逐项复现（18/18、263/263·391/391·30/30、250 checks、注入还原 md5 `607ed138…`、探针 4/4 与负控 224），与我方输出一致，无改写/美化。
- 自写独立探针（期望值取 `spec/DADAO-12` §1/§3.5–§3.8/§4.9–§4.11，不抄工程师探针）`rc=0`：`trap(6/16/34/35)⇒ILLI`、cg4 rc6 读与 rc3 写⇒CFXREG、cg5 rc4⇒CFXREG、cg6 rc60 写⇒CFXREG、cg7 rc7/rc47 读与 rc6/rc61 写⇒CFXREG、cg7 rc6=2、cg6 block15 exists=0、space_start[0]=`0x3ff_0000_0000`、cfx_time 读 1e9、uart_exist=1、power block0 start、scratch rc63 RW（每项同时断言未取异常）。
- 自注入（本人）：私有源树 `kCfxhaMap` 61→34（注入前 md5 `607ed138…`、mtime 00:58:38）⇒ `build-gem5 rc=0`、独立探针 `rc=149`（xh：`cfx2rd cfx_uart` 变 ILLI）⇒ 复查 md5 仍 `91f73656…` 再 `cp` 还原（md5 `607ed138…` 相等）⇒ `build-gem5 rc=0`、探针 `rc=0`，备份已删。
- `check-tiny-hmon` 直接绿：把 `tests/ee-tiny/cfx_hmon_tiny.S` 换成 master 013 正文（md5 `018eb8d3…`）⇒ `rc=0`、`PASS (250 checks, 50 records)`；`cp` 还原 `47a7e620…` 相等、`git status` 干净。`run.sh` 的临时映射仍会触发，因本分支基线早于 013 合入（落后 master 3 提交），且该映射与 013 正文**代码行逐字相同**（仅 4 行注释差）。
- `check-idl` 重跑：四方 `0/274`，QEMU 腿全 `rc {…,qemu:-2}`（安装根 0.8.0 qemu + 013 新 BootROM）⇒ 按口径**不计入本件**、待 m20-qemu-001 合入后由主会话复跑；**IDL 腿现场 262/274**，红 12 = 8 `stm.*` + `escape_ciii_cfx`(idl_exec rc=1) + `fence_ciii_cfx`(idl rc=21) + `cfx2rd_crrr_cfx`、`cfx2rc_crrr_cfx`(idl rc=0 但签名 0 字节)。
- `tests/arch` PTW：`run.sh` 现场对照 PASS，任务二进制与共享干净 master 二进制失败行**逐字相同**（`ptw_carrier_tlb: cannot parse … contract-see §6.1/§6.1.1`）⇒ 归 m20-testcases-006。
- `check-module`：`check-module-gates rc=0`（4 组件/9 target 均存在）；`check-module COMPONENT=gem5 rc=2`（缺私有安装根）、`install-host-private COMPONENT=gem5 rc=2`（`invalid choice: 'gem5'（可选 llvm,qemu）`）⇒ infra-004 缺口属实且 master 已登记 issue；`module_gates.toml` 的 gem5 三项（decode/wuming/tiny-hmon，prereqs 空）手跑与该组件 target 集**等价** ⇒ 可接受。

**约束核验**：
- 变更面 20 文件（11 补丁 + README/changelog/decode-assertions.tsv + tests/unit/gem5 4 + 探针 + 任务书），与完成区「修改文件」逐项对账；验收前后 `git status -uall` 快照与逐文件 md5 **完全相同**（SNAP_IDENTICAL / MD5_IDENTICAL）；共享源树 `git status` 0 行、`--source-state` 默认 root `count=1 clean=True`。
- 未动 spec/契约/qemu/RTL/内核/LLVM；未提交 git；无临时残留（`*.bak`、`*.preinject` 均不存在）。
- 任务书完成区 9 行（≤30）、全文无运行期路径；`run.sh` 每条断言有可达 FAIL（负控 0xE0、注入红）。
- 残留扫描（补丁+README）`ADWBFAIL/SubAdwbFail/cfx_llc/IPI/UART0/UART1/cg5 rc8-10` 均 0 命中；README 写明本平台不接 UART 设备（`spec/Kaiwu §5`）且 bit61 已入 async 源掩码/仲裁 ⇒ 合理约定、非漏实现。

**判决：Accepted。**

**遗留（不阻断，供 architect）**：① `gem5.opt` 每次 relink md5 必变，根因＝内嵌构建时间戳（现场 `strings` 见 `Nov 29 2026 01:41:14`；同源多次 relink 得 `b6d47e…`/`1d39b2…`/`a4e6065b…`/`8195be16…`）⇒ md5 不作内容判据，内容级以 decode 263/391/30、探针 4/4、tiny-hmon 250 checks（均跑在被测二进制上）为准，**已足**。② 完成区「（12）」实为 11 份补丁（笔误）。③ master 新登记的 check-module issue 与既有 `ISS-m20-011` **重号**，应改 013。④ `PTWACCERR`(bit15) 仅代码落实、无用例（验收 3 明确不新增专用用例）。
