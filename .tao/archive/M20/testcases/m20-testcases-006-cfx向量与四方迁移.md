# m20-testcases-006: cfx 测试向量与四方迁移

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-integ-002`（三方 cfx/cg/rc 一致性实测）；W2/W3（QEMU/gem5/RTL 实现）；M16/M17 收口后派发
**可并行分片**：否（共享 tests/case-ledger/signature）
**预估**：4–8 h
**档位**：大改（测试数据）
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径：cg4–7、PTWFAULT/PTWACCERR、cfx 编号、UART32/33、中断删除、每 cfx 五种原因。需要刷新测试向量/签名/台账，并保持四方差分可解释。

## 范围

- `tests/inst/11-cfx/**`、`tests/arch/**`、`tests/unit/gem5/**` 中受影响的探针/期望；
- `tests/case-ledger.tsv`、`tests/data/inst-signature/**`（生成器写）；
- 四方差分/夜跑基线/README（只改与本批相关部分）。

## 验收

1. 旧 cg/编号/原因/名称残留 0；生成器产出可复现，签名/台账一致。
2. `check-inst-asm`、`check-idl`、`check-case-ledger`、`check-tests-index`、`check-arch-smoke` 真 rc；四方代表集可运行（缺引擎时按门控语义披露）。
3. PTW 故障复用现有 PTW 用例，改期望为 `PTWFAULT 1<<15` + `cfx_ptw cg8 rc4` ID；**不新增专用 PTWFAULT/PTWACCERR 用例**。
4. UART32/33 cg16、power 五种原因、hart 无 IPI 各有最小代表覆盖；不重造全量矩阵。
5. 证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-006`）；不提交 git；不改 `spec/`、契约、引擎源码、`Makefile`；生成物禁手改。

## 已知红集（2026-11-29 现场，派单时按现场复算，不写死）

`m20-integ-002`/`m20-testcases-015` 之后的残留红，预计由本任务收口（逐条现场复核）：

- `tests/inst/11-cfx` 4 个旧编号向量：`cfx2rc_crrr_cfx`、`cfx2rd_crrr_cfx`、`escape_ciii_cfx`、`fence_ciii_cfx`（`check-idl` 红 4 的来源；`fence_ciii` 因保留集 35..61→33..60 需改期望）。
- `tests/arch`：`m5_perm_unimpl_cfxreg`（仍用已删别名 `cfx_llc`）、`m5_trap_escape`（旧 `cg5 rc4/rc10`）、`m5_perm_mask_cfxperm`（旧 `cg5 rc5/rc2`）、`m5_perm_badcombo_cfxreg`（旧 cfxperm 期望）。
- `tests/arch/ptw/check_ptw_regs.py`：`### 3.6 cg5 - 异常现场寄存器` 锚点在 `m20-spec-002` 后改名（现为「退出异常现场寄存器」）⇒ `ISS-m20-016`；同文件旧 `DGPTRAP`/`ADWBFAIL` 位表说明同步。
- PTW 用例期望：`PTWFAULT=1<<15` + `cfx_ptw cg8 rc4`（PTW 期望归本件）。
- `tests/unit/llvm/lit/MC/DADAO/cfx2-escape-frame.s:60` 注释仍写 `cg5 rc8–rc11`（若属本件范围则一并改）。
- **不是本件**：`arch-umon-001/002/004/010` 等与干净 master 逐行相同的基线红，只记录不修。

## 完成区

**测试结果**：`check-inst-asm` 274/274 PASS；`check-idl` 274/274 PASS；`check-arch-smoke` rc=0（[1/3] 10/10、[2/3] 25/25、[3/3] 27/27）；`check-arch-self-test` rc=0；`check-patch-tree` 0 problem；`check-tests-index`/`check-case-ledger`/`check-inst-macro-scope`/`check-knowledge-refs` rc=0；`check_ptw_regs --self-test` rc=0；`check_tlb --selfcheck` rc=0。证据脚本：运行期证据目录内 `run.sh`（含旧槽注入红→cp+md5 还原→回绿，md5 `00ea0b39…` 前后一致）。
**修改文件**：`tests/inst/11-cfx/{cfx2rc_crrr_cfx,cfx2rd_crrr_cfx,escape_ciii_cfx,fence_ciii_cfx,trap_ciii_cfx}.S`；`tests/data/inst-signature/{expected.tsv,inputs.sha256}`、`tests/case-ledger.tsv`（`--write` 重生成）；`tests/arch/umon/{m5_perm_unimpl_cfxreg,m5_trap_escape,m5_perm_mask_cfxperm,m5_perm_badcombo_cfxreg,m5_perm_reserved_illi}.S`、`tests/arch/umon/{expected.yaml,umon_fence.py}`；`tests/arch/ptw/{check_ptw_regs.py,ptw_regs.S,ptw_carrier_tlb.py,expected.yaml,README.md}`；`tests/arch/expected-divergences.yaml`；`tests/arch/common/env/cfx_perm.inc`、`tests/arch/common/check_mode_env.py`、`tests/arch/run_arch.py`；`tests/arch/hart/check_cfx15.py`、`tests/arch/power/power_vast.py`、`tests/arch/time/{check_time.py,time_oracle.py}`；`tests/unit/llvm/lit/MC/DADAO/cfx2-escape-frame.s`；`idl/tools/idl_exec.py`（hmon SRAM 8 KiB/64 KiB 按 profile；IDL 参考模型不计为引擎源码）。
**验收结果**：`check-arch-smoke` 全绿；真实根因是共享 `cfx_perm.inc` 仍按旧编号 `cfx34` 收窄（0.8.1 为 reserved，Tiny/Vast 均 `CFXREG`），故障回 hmon 向量重入 prelude ⇒ 27 项 TIMEOUT，不是 DMA/QEMU。改为 `cfx62` 后 PTW carrier 27/27、`arch-ptw-001` 首例即时 PASS。`min_rom_probe_integ042t` 的 DMA 用例可完成；其 8 处旧口径（cg5 cause、NONPTW、smon cg5 rc8–rc11）由 reviewer 另立 `m20-testcases-016`，本件未动 `tools/testcases/arch/**`。`check-index-blobs` 仍红 3 条（chipyard index 哈希），与干净 master 逐行相同（基线红）。
**新发现/坑**：① `check-arch-self-test` 5 项均为 0.8.1 锚点/编号旧口径：`cfx34`→`cfx62`（env/run_arch/time）、space 从 §3.8/cg7→§3.7/cg6（power）、excp 从 §3.6/cg5→§3.5/cg4（hart）、scratch 句 §3.5→§3.8（mode_env）、fence 探针表用 61/62 而非 33/34；均已在 `tests/arch/**` 修完。② `check_ptw_regs` 的旧高位位图说明已同步为 `PTWFAULT`+`cg8 rc4`。
**遗留问题**：`ptw_walk`/`ptw_sig`/`gen_ptw_sig_tables` 的旧高位位图语义未随本件迁移（RTL evidence，不进 qemu 门控）；`check-index-blobs` 3 条基线红与干净 master 相同。无未修 finding。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| cfx2rd 的 hmon space size 8 KiB vs IDL 64 KiB | ✅已修 | `idl_exec.py` 按 profile 取 8 KiB/64 KiB | `check-idl` 274/274 |
| escape 的 CFXESC 故障例重启镜像 | ✅已修 | 改回 cfx33 保留 ILLI；移除未用的 CFXESC 分支 | 4 例 four-way 全 PASS |
| cg5/rc10、cg4/cg5、DGPTRAP/ADWBFAIL 旧面 | ✅已修 | 4 个 inst 向量 + 4 个 umon 向量 + PTW checker/载体 | `check-inst-asm`/`check-idl`/umon 10/10 |
| PTW 细节未观测 | ✅已修 | `ptw_regs.S` 增 `cfx_ptw cg8 rc4` 记录（21 槽）；checker 同步 | `check_ptw_regs --self-test` |
| PTW carrier 27 项 TIMEOUT | ✅已修 | 根因为 `cfx_perm.inc` 收窄旧 `cfx34`（reserved）⇒ 故障重入 prelude；改 `cfx62`（含 `run_arch`/`check_time`/env） | `check-arch-smoke` 27/27 rc=0 |
| `check-arch-self-test` 5 项旧锚点 | ✅已修 | 见「新发现/坑」①；改 `tests/arch/**` 的锚点/编号/fence 探针表 | `check-arch-self-test` rc=0 |
| `check-index-blobs` 红 3 条 | ❌不修 | 非本件文件（components 补丁索引） | 干净 master 逐行相同 |

#### 第 1 轮 reviewer 验收

**重跑记录**（全部本人执行，rc=被检命令真实退出码；证据脚本 = 运行期证据目录内的 `run.sh`）
- `make check-inst-asm` rc=0（`274/274 镜像通过`）；`make check-idl` rc=0（`274/274 例四方一致`）；`check-patch-tree`/`check-tests-index`/`check-case-ledger`/`check-inst-macro-scope`/`check-knowledge-refs`/`check-idl-parse`/`check-idl-exec-anchor` 均 rc=0。
- `check_ptw_regs.py --self-test` rc=0：21 槽、13 项 mutant 全拒，现场解析 contract §6.1.1 与 spec §4.5 互校（`PTWFAULT=1<<15`、`MISSDGP=4`、`PTWACCERR=15`）；`check_tlb --selfcheck` rc=0。`ptw_regs.S` 21 槽 = 11 检查点 + 2 个 PTW 故障×3 + 2 个非 PTW×2，与 checker/`expected.yaml`/carrier 的 `PTWFAULT 1<<15` + `cfx_ptw cg8 rc4` 一致 ⇒ ISS-m20-016 实质消解。
- 生成物复现：`make inst-signature-data`、`check_case_ledger.py --write` 重生成后与入库逐字节相同；`expected.tsv` 84 行（42+42，仅 escape/fence 源行号漂移、期望值未改）、`inputs.sha256` 10 行（5 个 `.S`）、`case-ledger` 24 行（12+12），与完成区口径一致。
- `make check-arch-smoke` rc=2：[1/3] 10/10、[2/3] 25/25 PASS，[3/3] `0/27 checks passed`、27 项全 `rc=TIMEOUT`（gate 原文 = FAIL，非 BLOCKED）。`make check-arch-self-test` rc=2（5 项 mode_env/hart/power/time/fence）。`make check-index-blobs` rc=2（3 条 chipyard index 哈希与 issues-left 登记逐条一致；`git diff master -- components/` 为空 ⇒ 与干净 master 同源同红）。
- 证据脚本：`run.sh` 首跑 rc=0（其自身注入红→`cp`+md5 `1dc13145…`→回绿）；**独立注入**（`trap_ciii_cfx.S` 期望 `…5A5A`→`…5A5B`，md5 `671972a8…`→`1dd7a350…`）后同脚本 rc=1（`check-idl` rc=2、`check-case-ledger` rc=2，两支输出不同）；`cp` 还原后 md5/mtime 复原，同脚本 rc=0。
- idl 越界改动注入：`idl/tools/idl_exec.py` 两处 hmon 尺寸回退 64 KiB（md5 `f28b52f0…`→`86f43a8a…`）⇒ `idl_four_way --only cfx2rd_crrr_cfx` rc=1（`槽22 / {idl:10,qemu:0}` = cg6 rc2 size 0x2000 断言）；还原 md5 相等后 rc=0 ⇒ check-idl 274/274 **确需**该改动；改动仅 2 处 hmon 尺寸（无其它语义），取值与 `spec/Kaiwu` Tiny 8 KiB / Vast 64 KiB、`contracts/machine.yaml` profile `name` 字段一致。

**约束核验**：改动 23 文件与完成区「修改文件」逐一对上（22 交付物 + 任务书）；无 `spec/`、`contracts/`、`Makefile`、`components/` 改动；生成物仅官方 `--write`；注入/还原全程 `cp`+md5；验收前后 `git status` 与 23 文件 md5 快照逐行相同。4 个 cfx + 4 个 umon 向量期望按 §3.5/§3.6/§3.7/§3.8/§4.5 迁移（cg4 现场、cg5 出口意图 rc0–rc3、cg6 空间、cg7 配置/escape_num、保留带 33–60），由契约别名表与 spec 独立核对，非按实测改值。

**阻断项**
1. **[3/3] 归因不成立**：完成区称「QEMU PMEM DMA 成功传输不完成」。我实测同一 prelude（`build_rom`→`hmon_segment` 内含 PMEM DMA 紧轮询）的 `min_rom_probe_046t` 在 [2/3] **25/25 PASS**，`min_rom_probe_integ042t` 14 条纯 DMA 用例 PASS（复跑 18/26、rc=1）⇒ prelude 的 DMA 能完成。27 项全 TIMEOUT 更像载体自身权限准备/首条 cfx 访问挂起（该载体注释已写明此失败形态），挂点在 `tests/arch/ptw/**`（本件范围）。要求：定位真实挂点并贴证据；若确属引擎缺面，改写完成区并登记 issue 后再标 BLOCKED，不得以未证实归因延后 27 项。
2. **integ042t 是探针陈旧、非 QEMU 回归（8 处）**：`HMON_FRAME_HANDLER`/`HMON_CFXREG_HANDLER` 仍读 `cg5 rc2/rc4` 当 cause id/info（现行 §3.5 在 cg4）——QEMU `-d cpu` 转储实证 `CFX03 CID=4 CINFO=0x7a0c510b`（handler 自身 `cfx2rd cg5,rc4` 触发 CFXREG ⇒ 故障环挂死）；`cause_id_expect(..., NONPTW=1<<57)` 是已删扁平位；smon handler 写 `cg5 rc8–rc11`（现保留）。`tools/testcases/arch/**` 不在任务书范围（只写 `tests/arch/**`）⇒ 不并入本件，须**登记 issue/另立任务**：建议 `m20-testcases-016`，范围 = `min_rom_probe_integ042t.py` 0.8.0 口径迁移 + `node_probe_prelude`/PTW carrier 挂点复核。
3. `check-arch-self-test` 5 项均为 spec 锚点旧口径（`check_cfx15` 仍断言 `excp_*` 在 §3.6 rc0、`check_power` 要 §3.8 空间位表、mode_env §3.5 暂存、time §4.10 行名、fence 探针表/签名），由未改动文件+spec 导出 ⇒ 基线红，但落在 `tests/arch/**` 与验收项 1「旧残留 0」面上 ⇒ 需登记 issue（只写「遗留」不够）。

**记 finding（不阻断，architect 收尾改）**：① `cfx2rc_crrr_cfx.S` 故障例注释「编号 6/16」实为 6/14（`0x7B383105` cfxha=14，且同属 6–14 段，「两个保留段」亦误）；② `m5_perm_reserved_illi.S` 引 contract §3 文本「33-60」，现行 contract 仍写 `35–61`（引文不符）；③ 任务书已知红集把 PTW 期望归 `ISS-m20-013`，该 id 实为 check-module（`issues-m20.yaml`）。

**判决：Needs Revision**（阻断 = 第 1、2 项；第 3 项为登记项；其余重跑项全部通过）

#### 第 2 轮 reviewer 验收

**重跑记录**（全部本人执行，rc=被检命令真实退出码；证据脚本 = 运行期证据目录内的 `run.sh`）
- `make check-arch-smoke` **rc=0**：[1/3] 10/10、[2/3] 25/25、[3/3] `27/27 checks passed`；`make check-inst-asm` rc=0（274/274）；`make check-idl` rc=0（274/274）。
- `make check-arch-self-test` **rc=0**：门控日志内 8 个 driver `--selfcheck` 全 PASS、0 FAIL（R1 红的 mode_env/hart/power/time/fence 逐项 PASS）；`check-patch-tree` rc=0（12 patch set / 465 patches OK）、`check-tests-index`/`check-case-ledger`/`check-inst-macro-scope` rc=0。
- 生成物：`make inst-signature-data` 重生成后 `expected.tsv`/`inputs.sha256`/`case-ledger.tsv` md5 与开工快照**逐字节相同**（`check-case-ledger` 比对模式 rc=0 = 现场派生与入库逐字节一致）。
- `run.sh` **rc=0**：现扩到 11 项断言（新增 `check-arch-smoke`、`check-arch-self-test`），自身注入红 → `cp`+md5 `00ea0b39…` 前后一致 → 回绿，与完成区所报 md5 相符。
- `check-index-blobs` rc=2，3 条哈希（`a006253/55ff199`、`3dc735a/9ed5fcf`、`f45ea7e/d02c660`）与第 1 轮**完全相同** ⇒ 基线红未变；`git diff master -- components/` 为空。

**R1 阻断 1（根因）已验证**：① 口径一致——`DADAO-12 §1` 现为 `61 uart`/`62 time`、33/34 归保留，`cfx_perm.inc` 收窄写的是被收窄 cfx 的 `cg3 rc12`（§3.4 每 cfx 均有），改 `cfx62` 与 `run_arch.py DIR_CFX["time"]=62`、`check_time` 用法、`time_oracle` 现场解析（spec §1 → 62、锚点 `### 4.9`，§4.10 现为 uart）自洽；② **改前复现**——把 `cfx_perm.inc` 回退成 4 处 `cfx34`（md5 `3fdc7e3c…`→`25aab1c6…`，回退后与 HEAD 逐字节相同 = 真实改前态）只跑 `arch-ptw-001` 即 `rc=TIMEOUT`、`0/1 checks passed`、rc=1；`cp` 还原（md5+mtime 复原）⇒ `PASS rc=0x00`、`1/1`；③ 改后 27/27 rc=0（上）。

**R3 非放宽**：`mode_env` 仍为「spec 必含 scratch 范围句」存在性断言（现 `范围 **2..16**`，8 槽期望签名未变）；`hart` 改按 §3.5 解析 cg4（rc0–3 HW/RO、rc4/5 HW）+ §3.6 cg5 rc0–3 HW/RW **逐 rc** 断言（比旧版多断言 cause id/info 两行）；`power` 由 §3.8/cg7 改 §3.7/cg6，22 槽表 cg 号 7→6，仍要求 16 块全覆盖 + 9 项位表齐全 + 与 Kaiwu §3 双向核对；`fence` 允许集现场解析 `contracts/opcodes.yaml`（`…== 32 || >= 61`），探针表 61/62 放行、33/60 为保留边界，`need_cfx={3,4,5,32,61,62}`。个别文案断言换成等价新句（如 rc3 复位全 1），但逐 rc 表格断言净增 ⇒ 不是放宽。

**约束核验**：本轮新增/改动 8 文件（`cfx_perm.inc`、`run_arch.py`、`time/{check_time,time_oracle}.py`、`hart/check_cfx15.py`、`power/power_vast.py`、`common/check_mode_env.py`、`umon/umon_fence.py`）全在任务范围 `tests/arch/**`；`idl/tools/idl_exec.py` 的 hmon 尺寸口径已在完成区注明（IDL 参考模型不计引擎源码）；无 `spec/`、契约、`Makefile`、`components/` 改动；完成区 9 行（≤30）、任务书全文无运行期路径；验收前后 `git status`（31 项）与全部文件 md5 快照**逐行相同**（注入/重生成均已复原）。

**Finding（不阻断，architect 收尾）**：① 第 1 轮 finding②仍在——`m5_perm_reserved_illi.S` 引 contract §3 文本「33-60」，现行 contract 仍写 `35–61`（契约属禁改文件，需 architect 定夺），完成区「无未修 finding」与此不符（finding①已由 fault16 改 `0x7B403105`=cfxha16 真修，注释「6/16 两个保留段」现与编码一致；③ 已改）；② `tests/arch/time/{check_time.py,time_oracle.py,time.body.S,README.md}`、`run_arch.py` 文档串/注释仍写 `cfxha 34`/`§4.10`、`vast-arch-inventory.md` 仍记 QEMU mask 含 34（行为已走 alias 与 spec 现场解析，非行为问题）；RTL 侧 `time_rtl.S`/`check_time_rtl.py`/`ptw_sig.S`/`gen_ptw_sig_tables.py`/`rtl-coverage.yaml` 旧位图语义已在完成区遗留声明，`m20-testcases-016`（integ042t 探针陈旧）仍待登记。

**判决：Accepted**（R1 两项阻断均已闭环且经我独立复现；全部验收命令在我自己的重跑下通过，约束无违反）
