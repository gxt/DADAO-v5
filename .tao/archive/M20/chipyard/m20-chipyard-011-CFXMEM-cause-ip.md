# m20-chipyard-011: RTL `CFXMEM` 的 `excp_cause_ip` 必须是取指地址（ISS-544）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m21-chipyard-009`（同组件单写者；等其完成/合并）；`spec/contract` 现有语义
**可并行分片**：否
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 chipyard 树 + Verilator）

## 问题（ISS-544，P1）

`CFXMEM` 的 `excp_cause_ip` 三平台不一致：

- QEMU/gem5：记录**指令地址**（如 `0xffffff00201c`）；
- chipyard RTL：记录**出错的有效地址 EA**（`0x1000`）——`WumingCore.enterMemFault(addr) → enterHmonMem(addr, addr)`。

spec 的 `excp_cause_ip` 是“触发异常的指令地址”，不是 fault EA；三平台必须一致。

## 目标

1. RTL 的 `CFXMEM`（含非 PTW 来源）入口记录改为当前指令地址（`excp_cause_ip`），不再把 `addr` 写进 cause_ip；PTW 路径的 cause_ip 仍按 ADR-0062/契约。
2. 检查 `enterMemFault`/`enterHmonMem`/`enterHmon` 的调用点，避免把 EA 误传到 cause_ip；需要 EA 的地方用 `cause_info`。
3. 探针：构造函数让 `CFXMEM` 在已知 IP 触发，断言 `cg4 rc3`/hmon 帧 cause_ip = 指令地址（不是 EA）；QEMU/gem5 同例一致。
4. 注入：把 cause_ip 改回 EA ⇒ 探针红；`cp`+md5 还原 ⇒ 绿。
5. 与 `m20-chipyard-008` 的 power/架构探针不冲突；不改 `WumingFP`；不综合。

## 验收

- 三平台同例 cause_ip 一致（给 QEMU/gem5/RTL 三个值）；
- `check-patch-tree`（私有树）chipyard 段 0；探针/注入红绿；不改 spec/契约/版本；
- 私有树单 commit、`make_patch` 导出；不提交 git；证据 `run.sh`；完成区 ≤30 行。

## 约束

独立 worktree（分支 `m20-chipyard-011`）；等 018 释放后从 master 起；私有树；`cp`+md5；禁 `pkill -f`；号段 `ISS-m20-590`–`599`。

## 完成区

**测试结果**：`bash …/run.sh`（含重建）29/29 PASS；`SKIP_BUILD=1 bash …/run.sh` A/B/C 26/26；`bash …/run.sh --inject` D 14/14；均 rc=0。`run_arch --self-test`、`check-tests-index`（514）、`check-component-changelog`、`check-index-blobs`（362）、`check-knowledge-refs` rc=0；私有 `check-patch-tree` rc=0（12 set/474 patches，0 problem）。
**修改文件**：`components/chipyard/patches/.../WumingCore.scala.patch`（私有树 `WumingCore.scala` 同源）、`components/chipyard/changelog.md`、`tests/arch/ptw/{ptw_sig.S,ptw_carrier_tlb.py,README.md}`、本任务书。
**验收结果**：
- RTL 修复：`enterMemFault(addr) = enterHmonMem(ip, addr)`；全部 12 处 CFXMEM 调用点统一走它，EA 只进 `cause_info`；3 处 `enterPtwFault(ip,…)` 未动（PTW cause_ip 仍指令地址）。
- 同例 `arch-ptw-015`：QEMU/gem5 各 2/2 PASS（ADR-0065 `cg4 rc3`；CFXMEM cause_ip=`0xa0000008`、ILLI=`0xa0000000`，签名 0 B）；RTL guest exit 0，sim 帧 `CFXMEM cause_ip=0x2002e000004`（=VA_BASE+`stub_ld`）、`cause_info=0x180000000040`（RESERVED_CFX），非 EA。
- 注入：`enterHmonMem(addr, addr)` ⇒ guest exit 7（cause_ip 断言）红；`cp`+md5 `eca0ba17…` 还原、私有树 clean、重建 ⇒ 绿（sim md5 `6c898983…`）。
- 构建：Vast elab/Verilator rc=0、`%Error`=0；未综合/Vivado，未改 `WumingFP`。
**新发现/坑**：① 同例 QEMU/gem5 腿在当前 master 因 carrier 仍读 ADR-0065 前的 `cg4 rc2` 而基线红（ILLI 也红）；证据用只读包装把 `CAUSE_IP_RC` 改为 3，carrier 迁移属 `m20-testcases-027` B，未改仓库。② RTL `stub_ld` ELF 符号是 PA，`cause_ip` 是 VA，须 `VA_BASE + stub_ld` 归一后比较。③ 私有 BootROM hex 已是 rc3 布局，无需重出。
**遗留问题**：本件范围无未完成项；`m20-testcases-027` B 仍需把 `ptw_carrier_tlb.py` 的 rc2→rc3 落库（本件未越界）。可关闭 ISS-544。非阻断：`run.sh` 的 chipyard 段写死 `35 patch(es)`（fail-closed 计数），建议后续由 series 现场派生；本件不改脚本。
**复核**：第 1 轮 Accepted（2026-12-03；29/29、14/14、独立反例全过）

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `enterMemFault` 只改 helper 是否覆盖全部非 PTW 来源 | ✅已修 | 全部 12 处调用统一传 `ip,addr`；确认无 `enterHmonMem(addr, addr)` | A 静态 3 项；注入红/绿 |
| PTW 路径误改风险 | ✅已修 | 未动 `enterPtwFault`；3 处仍传 `ip` | `grep -c 'enterPtwFault(ip,'`=3；C 中 PTW/ILLI 用例不回归 |
| 探针恒真 / 无 FAIL 路径 | ✅已修 | 新增 `__VERIFY_RD 7` 断言 cause_ip；guest exit 7 可达 | 注入 ⇒ rc=7；还原 ⇒ rc=0 |
| QEMU/gem5 当前 carrier 旧布局导致基线红 | ⏸延后 | 证据内只读包装 rc3；仓库 carrier 归 testcases-027 B | 同例 2/2 PASS；未改仓库 carrier 字段 |
| README/注释仍称 ISS-544 未决 | ✅已修 | 更新 ptw README、ptw_sig.S、carrier 注释 | `git diff --check`、自检 rc=0 |

#### 第 1 轮 reviewer 验收（2026-12-03，判决：Accepted）

**重跑（reviewer 亲跑，命令与真实输出/退出码；证据一律指「运行期证据目录内的 `run.sh`」）**
- `bash 运行期证据目录内的 run.sh` ⇒ `run.sh: PASS (29 passed, 0 failed)`，rc=0；含 `rtl: CFXMEM cause_ip = VA_BASE + ELF stub_ld expected=2002e000004 actual=2002e000004`、`rtl: CFXMEM cause_info … expected=180000000040`、`model(qemu)/model(gem5): 2/2 checks expected=1 actual=1`、`QEMU/gem5 expected CFXMEM IP expected=0xa0000008`、`PTW path still passes ip expected=3 actual=3`。
- `bash 运行期证据目录内的 run.sh --inject` ⇒ `PASS (14 passed, 0 failed)`，rc=0；`inject: probe is red expected=non-zero actual=1`、`inject: guest exit 7 expected=7 actual=7`、`restore: md5 expected=eca0ba17… actual=eca0ba17…`、`restore: private tree clean`、`restore: probe green 0`、`restore: guest exit 0`。
- **独立反例（锚点非脚本原锚点）**：`cp` 备份后把 `enterHmonMem` 体内 cause_ip 改为 `info`（=EA）⇒ 重建 rc=0 ⇒ `ONLY=C` 跑同一脚本 ⇒ **rc=1**：`rtl: guest exit 0 expected=0 actual=7`、`rtl: CFXMEM cause_ip … expected=2002e000004 actual=180000000040`（cause_info 仍 PASS）⇒ `cp`+md5 还原、重建 ⇒ 全量 `run.sh` 再 `PASS (29 passed, 0 failed)` rc=0（回绿）。
- 主工作树执行 `run.sh --selfcheck` ⇒ `run.sh: refusing to run in the main worktree`，rc=2。
- 门控（reviewer 亲跑，均 rc=0）：`check-tests-index`（现场计数 total=514）、`check-index-blobs`（362 new-file OK）、`check-component-changelog` PASS、`check-knowledge-refs` PASS、`check-arch-self-test` PASS、私有树 `check-patch-tree`（`12 patch set(s), 474 patches OK`、`chipyard: 35 patch(es)`、0 problem）。
- `make_patch` 幂等：`0 written, 35 unchanged (skipped)`，补丁 md5 前后均 `a7df278c…`，导出后 `git status` 与验收前快照逐行相同、6 文件 md5 全 OK；私有树 clean、`HEAD~1..HEAD`=1。

**约束核验**：① `enterMemFault(addr) = enterHmonMem(ip, addr)`；CFXMEM 入口 12 处（10×`enterMemFault` + 2×`enterHmonMem(ip,…)`），全树无 `enterHmonMem(addr, addr)`；`enterPtwFault(ip,…)` 3 处未动；补丁内容与私有树源文件 md5 同为 `eca0ba17…`。② 三平台同例：QEMU/gem5 `cause_ip=0xa0000008`（carrier `fault_handler(cause_ip=…)` 为真断言）、RTL `0x2002e000004`=VA_BASE+stub_ld、`cause_info=0x180000000040` 非 EA；QEMU/gem5 腿仅证据内只读包装切 `cg4 rc3`，仓库 carrier 仍 rc2（rc2→rc3 归 `m20-testcases-027` B，未越界）。③ 范围：6 文件 = 补丁+changelog+`tests/arch/ptw/{README,carrier 注释,ptw_sig.S}`+本任务书；无 `WumingFP`、无 spec/契约/版本、未综合；`ptw_carrier_tlb.py` 仅注释改动。④ 断言可达 FAIL：`__VERIFY_RD 7` ⇒ `__EXIT 7`，注入实测 exit 7，非恒真。**未提交 git**（HEAD 仍 `f9186ec60`）。
**附注（非阻断）**：`run.sh` 的 `chipyard segment` 断言写死 `35 patch(es)`，属写死计数（fail-closed），建议改为由 series 现场派生。
