# m20-testcases-034: 测试侧 C 批（arch 载体/探针收口 + RTL 待裁定项）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-029`（已验证）、`m20-testcases-032`（已验证，env-smon/umon 迁 0.8.1）、`m20-testcases-033`（清除旧入口，**待验收/合入**）
**可并行分片**：否（同写 `tests/arch/**`，与 `m20-testcases-033` 串行）
**预估**：10–11 h（测试侧 8 条合计 ~17 h × 0.6 ≈ 10 h；另 4 条「待裁定只交定位/方案」各 ~1 h 共 +4 h → 合计 14 h；见逐条说明）
**档位**：大改（跨 tests/arch 多子目录 + 引擎侧定位，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（主控机；`run_arch` 派 qemu/gem5 本机 + chipyard 模拟）

## 背景

`m20-integ-007` 可自动处理项中属「测试侧」的一批，主体在 `tests/arch/**` 与 `tests/unit/linux/**`、`docs/**`。**本批与 `m20-testcases-033` 同写 `tests/arch/**`，必须在 033 合入 master 后开工**（或在其私有树基础上承接，避免重复改同一 .lds/.S）。凡确认需改 RTL（chipyard 面）的条目，**只交定位与方案、不实现**，落「待裁定」（RTL 归 M19 当前窗口）。

## 接口规范（逐条）

**测试侧（可实现，8 条）**

| id | 现码证据（file:line） | 要改 | 验收命令 |
| --- | --- | --- | --- |
| ISS-left-014 | `docs/DDLN/C-资源管理/DD-C009-资源管理--外部设备.md:66`「两层掩码」、`:68`「编号小的先处理」与 DD-C008:83 矛盾 | 改 DD-C009 两行（③互斥说明待 architect） | `grep -n '两层掩码\|编号小' docs/DDLN/C-资源管理/DD-C009-*.md` ⇒ 无旧口径 |
| ISS-left-024 | `tests/unit/linux/check_k6.py:427` 只应用 CONFIG_PINS+K6_SHELL_LINE，无 CONFIG_INITRAMFS_SOURCE；`tools/linux/make_ldso_image.py:832-845` 可照抄 | check_k6 build_kernel 显式写 `CONFIG_INITRAMFS_SOURCE=…/initramfs.cpio` | `make check-linux-k6` 不再静默启动错误 /init；`grep -n CONFIG_INITRAMFS_SOURCE tests/unit/linux/check_k6.py` 命中 |
| ISS-left-003 | `tests/arch/power/check_power_rtl.py:469-480` argparse 无 --signature-out/--mode；`tests/arch/common/platform.py:210` 对 RTL 承载固定传 --signature-out | 接受并忽略两参数 | `run_arch --platforms chipyard --cfx 63`（power）不再 rc=2 |
| ISS-m20-035 | 现场 `arch-ptw-002 --mode umon --platforms qemu` 载体 rc=1（TIMEOUT）；smon 已绿（049/032） | 定位 umon 下 ptw 载体取指/权限面，再补用例或登记 GAP | `run_arch --mode umon`（ptw）rc=0 或登记 GAP（贴 run.log） |
| ISS-m20-038 | 现场 `--filter regression/malloc-brk-fail` ⇒ static PASS、dynamic FAIL（`malloc-brk-fail.c:73`）；原文「两档均 FAIL」已过时 | 定位 dynamic 下 mallocng reclaim_gaps 捐赠与 TESTCASES-100t 补丁预算 | dynamic 档该例 PASS 或登记 KNOWN-RED（贴 run.log） |
| ISS-m20-043 | 现场 `arch-hart-001 --platforms qemu` FAIL（模拟器超时 10 s、0 槽），与原文 cause=0x80 不同 | 定位 10 s 超时（qemu 未退出/载体卡住），再判探针期望/异常路由 | 定位结论 + 探针期望修正或引擎归因（贴 run.log） |
| ISS-m20-044 | 现场 `arch-pmem-001 --platforms qemu` FAIL：slot 31..41 actual=0xdeadbeef | 按现 spec 重派生 expected（每源 pending/mask/ack），再判引擎缺口 | 重派生后 qemu 腿 rc=0 或明确登记引擎缺口（贴 run.log） |

**RTL/组件面（只交定位与方案，落「待裁定」，不实现）**

| id | 现码证据（file:line） | 只交：定位与方案 | 说明 |
| --- | --- | --- | --- |
| ISS-433 | `components/chipyard/patches/.../WumingCore.scala.patch:2141-2151` Tiny(!useVM) 只放 monitorHa、其余 ILLI；spec/Kaiwu:207 规定 cfx_power 按通用 trap | Tiny 分支对 implemented cfx 走 enterTrapTo（:2159 已有） | RTL 面，归 M19；本批只写定位+diff 方案，标题标 `**待裁**` |
| ISS-448 | `WumingDecoder.scala.patch:828` rfRows[2]/[3]=0x7F，应按 opcodes.yaml opc 0x44 派生为 0xFF（ftsgnj/fosgnj） | 改 0xFF + 加 RTL 位图↔opcodes 机械对账方案 | RTL 位图，归 M19；本批只写方案 |
| ISS-m20-005 | runner 半已由 m20-integ-006 落地（platform.py:341/run_arch.py:560/idl_four_way.py:428）；余 chipyard 签名 dump flush 竞争窗口 | 定位 chipyard 签名 dump flush，随 RTL 面处理 | RTL 面；本批只写定位+方案 |
| ISS-m20-045 | 现场 qemu/gem5 的 cache/time/umon-011 × smon/umon 全 PASS，仅 chipyard 腿待定位（原文 400 s 超时） | 收窄为 chipyard 腿超时定位（随 verilator 面） | RTL 面；本批只写定位+方案 |
| ISS-left-012 | `components/linux/patches/.../processor.h.patch:113` 有 TASK_UNMAPPED_BASE，无「exec 后 mm->mmap_base 页对齐」断言；用户态不可观测，须内核探针 | 另立 linux 组件任务补 k5_pagesz_selftest | 组件（linux）面，不属本批可实现；本批只登记「待裁定」 |

## 协作与写者

- **与 `m20-testcases-033` 串行**：033 改 `tests/arch/{hart,pmem,ptw}/**` 与 `tools/chipyard/**`、`tools/integ/cfx3/**`，本批同写 `tests/arch/**` ⇒ 等 033 合入 master 后开工。
- **与 `m20-integ-009`（B 批）串行**：B 批 462/465/m20-050 落点涉 `tests/arch/common/**`，本批也写 tests/arch ⇒ 二选一先完成，勿并行。
- RTL 面 5 条（433/448/m20-005/m20-045/left-012）不改 RTL/组件，只交定位+方案，不产生与 M19 chipyard 会话的写者冲突。

## 验收标准

1. 测试侧 8 条逐条跑通上表「验收命令」，贴真实 rc；每条有可达 FAIL 自证（改坏 → 红 → `cp`+md5 还原 → 绿），证据 `run.sh`。
2. RTL/组件面 5 条：任务书「待裁定」段写清定位结论 + 方案 + 依据（file:line），**不得改 components/**（RTL/linux 补丁）**。
3. 范围对账：`git status -uall` 只含 tests/arch、tests/unit/linux、docs/DDLN 的受控文件 + 任务书；无 `components/**` 改动。
4. 收尾跑 `run_arch --self-test`、`check-tests-index`、`check-knowledge-refs` rc=0。

## 追加条目（主会话 2026-11-30）

- **`ISS-m20-056`**：`tools/chipyard/cfx/check_m20cfx.py` 26/27，`time_space0_desc` 期望 0、实际 `0x3`。根因：`m20-chipyard-004` 给 `cfx_time` 加了 8 KiB SRAM ⇒ `cg6` 空间块 desc 变成「exists+SRAM」。**按 `spec/Kaiwu §1.1` + `contract-see §3` 重派生期望（不要按 RTL 实测抄）**，并核对同族其它 `*_desc` 槽；判据：`check_m20cfx` 27/27。

## 约束

独立 worktree（分支 = `m20-testcases-034`）；不提交 git；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；**新发现只能用预留号段 `ISS-m20-060`–`ISS-m20-069`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
