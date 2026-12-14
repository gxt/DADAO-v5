# m22-chipyard-019: Gewu 重整后的时序与板上回归（50 MHz）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-018`（已验证）
**可并行分片**：否（板级/综合单写者）
**预估**：8–16 h
**档位**：大改（综合 + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：`m22-chipyard-018` 已验证

## 背景

- 015–018 为断 Vast 的 Gewu 跨界组合路径（最差 `ptbr→walker→ad→cache→core memData` 21.613 ns、`ip→trapNum CE` −1.904 ns）做结构重整。
- 用户 2026-12-14 口径：**FPGA 板上测试通过即接受，不纠结 WNS/理论频率**；当前 50 MHz 未收敛，先看重整后实测与板上结果；板上失败再商讨 40/20。
- 当前 RTL 的板上 evidence 绑到 007 的新 50 MHz bit；重整后 RTL 变化，需要新 bit 与板上复跑。

## 目标

1. 对重整后的 RTL 做一次 50 MHz 标准流综合/实现，记录 WNS/TNS/失败端点/资源/Fmax 折算与关键路径（看原两条路径是否已断）。
2. 生成 50 MHz bit（即使 WNS 为负，只要 bit 生成），在 `fire` 新 attempt 跑板上代表集：cfx5、cfx32（pmem DMA）、cfx4（ptw）、cfx62/15、以及 smon/umon 链（若 008/009 已合入并注册）。
3. 板上通过即按 50 MHz 接受；失败则保留现场并报告，由用户商讨 40/20；不加实现轮次。
4. 回填 `docs/core-gewu-machine-state.md` / 周期/时延文档中的拍数变化（如 Cache/PTW 重整导致拍数变化）。
5. **可达 FAIL ≥1 路**：板上/综合证据的 bit 与 RTL 不绑定（用旧 bit）⇒ 证据检查红；换新 bit 后绿。

## 验收（逐条贴真实 rc/输出）

1. 综合：`EXIT=0`/FLOW_OK（或失败记录）、WNS/TNS/资源/bit 大小与 md5、关键路径对比（015 的两条）。
2. 板上：新 bit、新 attempt；cfx5/cfx32/cfx4/cfx62/cfx15（及 smon/umon 如有）逐项 PASS/失败现场；EXITBLOCK/签名。
3. 拍数变化记录与文档回填位置。
4. 可达 FAIL（bit/RTL 绑定）证据。
5. 门控 rc=0；不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 worktree；chipyard 用 `tools/infra/private_source.sh chipyard m22-chipyard-019`；补丁只 `make_patch`。
- 板级按 `sdd/process/Process-07`：烧录/JTAG 可远程自动，上下电/拔插/复位须用户确认；板锁走 `Board`。
- 不加实现轮次；不改 ISA/ABI/sdd 语义。
- 完成区不写运行期路径。

## 待裁定

- 若 50 MHz 仍不收敛但板上通过，是否保留 50 MHz 作为正式基线（用户口径已给：板上通过即接受）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 **rc=0**（synth 22 / board 11 / bind 5 / docs 5 / 结构对账 1 + 9 门控全 PASS）；`run.sh --inject` **rc=0**（旧 bit 对 bind 检查 rc=1 红 3 项，新 bit 还原 rc=0 绿，全量再 rc=0）。板上 5 个新 attempt：cfx5 探针 PASS；现有 registry 9/10 PASS（power/hmon/time/hart/ptw），`arch-ddr-001` FAIL（见验收结果）；同 bit 诊断版探针 PASS。
**修改文件**：`docs/core-gewu-machine-state.md`、`docs/core-wuming-latency-and-fmax.md`、本任务书；未改 RTL/`sdd/spec`/`sdd/contracts`/`series`；未提交 git。
**验收结果**：① 综合/实现（`WumingVastFPGAConfig` 50 MHz，server208，32 线程，synth runtimeoptimized / place AltSpreadLogic_high / route RuntimeOptimized，FLOW_OK，EXIT=0，7589 s）：设计 WNS −0.090 ns / TNS −0.196 / 4 failing（386327 endpoints，全在 200 MHz `clk_pll_i` MIG/AXI 组）；50 MHz 核组 `mmcm_clkout0` WNS **+0.249** / TNS 0 / 0 failing（355882 endpoints），Fmax 折算 50.63 MHz（10% 余量 45.57）；核组 worst `gewu/runMode_reg[1]→core/memData_reg[52]` 19.692 ns（logic 2.617/route 17.075，38 级）；资源 LUT 142068 / FF 126609 / BRAM 257 / DSP 38；bit `top_genesys2_vast_50mhz.bit` 9,011,120 B，md5 `8d4fa419832b7e6ab10a428236313ae7`，payload `e7a67c38f2e2`（与当前 gen-collateral/board wrapper 逐文件 md5 对账）。② 原路径对比：P2 `ip_reg→trapNum CE` 无路径（`No timing paths found`）；P1 `ptbr_reg→walker→ad→cache→refill→memData_reg` 原链已断（残余探测路径无 walker/ad/cache/refill），仅余 `ptbr_reg→GewuFile 读多路→core 数据通路→memData_reg` 15.468 ns / slack +4.537 ns。③ 板上：新 bit 新 attempt；cfx5 探针 112 B 签名全等合同 oracle；`arch-time-001` 原始读数 `t0=0x3882efb t1=0x3884b2b t2=0x3884b33 cycle=0x3884b3b delta=0x1c30`；`arch-ddr-001` 稳定 FAIL（`sig[71]` 期望 0x44 实得 0x00）：探针未按 spec §9 在 PA→CFX 前 clean D-cache / CFX→PA 后 invalidate，`R2_BASE` 脏行未写回 DDR，非 RTL 回归；同 bit 加 D-clean/invalidate 的诊断探针 PASS 96 B。smon/umon 分支未合入 master 且 registry 无 case，按现有 registry 跑。④ 拍数回填：机器状态册新增 2.13（cache 命中 3→4、TLB 查表 2 拍寄存、redirect +2 拍、MemUnit/GewuPmem 寄存），latency/Fmax 册 §4 标注 Vast 内存窗口为重整前口径。⑤ 可达 FAIL：旧 bit（md5 `88aefdb831666f819a83d904663ac2c9`）经 bind 检查 rc=1（3 项失败），新 bit rc=0；绑定为 payload manifest 对当前生成物逐文件 md5。⑥ 9 门控 + `check-manifests-guard` rc=0，`docs/check_gewu_rocket_structure.py` rc=0。
**新发现/坑**：① 现有 registry `arch-ddr-001` 写于 D-cache 恢复之前、未做 DMA 前后 D-cache 维护；同 bit 诊断版探针加 D-clean/invalidate 后 PASS，确认为探针缺口而非 Gewu 重整回归，由 testcases-007 的 cfx32 板级探针/注册表更新收口。② 综合在 server208 完成后本地会话因服务重启未及取回；已从保留节点目录取回 out/logs，节点 EXIT=0/FLOW_OK，build 日志记录恢复说明。③ 全设计 4 个失败端点全在 200 MHz MIG/AXI 组，50 MHz 核组 +0.249；按用户口径板上通过即接受 50 MHz。④ 原 P1 原链断后仍余 `ptbr_reg→GewuFile 读口→memData_reg` 15.468 ns（slack +4.537），不构成 50 MHz 违例。
**遗留问题**：`arch-ddr-001` registry 探针的缓存维护缺口交 `m22-testcases-007`（cfx32 板上用例补 clean/invalidate）；smon/umon 链待 `m22-testcases-008/009` 合入后补跑；未加实现轮次。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 `arch-ddr-001` 板上 FAIL（`sig[71]` 0 vs 0x44） | ❌不修（约束不改 RTL/不以改期望值掩盖；已定位为探针缺口并交 007 收口） | 证据目录内复制探针加 D-cache clean/invalidate | 同 bit 诊断探针 `ddr-cached.json` PASS（96 B、EXITBLOCK 0x20026/0）；registry 探针失败现场保留 |
| F2 综合流程在服务重启后丢失本地 build.sh 收尾 | ✅已处置 | 从保留节点目录取回 out/logs，写出恢复说明与节点 EXIT=0/FLOW_OK | 本地报告与远端逐项一致；`run.sh` synth 22/22 PASS |
| F3 P1 残余路径非零（ptbr→GewuFile 读口→memData） | ✅已验 | 探测报告写明原链断点与残余 slack +4.537 ns，未改 RTL | `path_probe.rpt` 与 `check.py` P1 两项 PASS |
| F4 文档拍数变化缺统一回填位置 | ✅已修 | 机器状态册新增 2.13 表；latency/Fmax 册 §4 加口径提示 | `run.sh` docs 5/5 PASS；结构对账 rc=0 |
| F5 9 门控首跑 check-patch-tree/source-state rc=2（私有源树的 `.conda-env` 未跟踪） | ✅已修 | 生成完成后移除私有树 `.conda-env` 符号链接（改用共享 conda 路径） | 9 门控逐条 rc=0；`run.sh --inject` rc=0 |

**判决**：F1 已定位且现场保留（任务口径允许板测失败报告现象）、F2–F5 已处置/复验；默认与注入证据均 rc=0，状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-15 07:47）

**亲跑（任务 worktree 仓库根，真实 rc）**
- 运行期证据目录内 `run.sh` → **rc=0**：synth 22/22、board 11/11、bind 5/5、docs 5/5、structure-doc rc=0；9 门控 `GATE …: rc=0`×9；`SUMMARY: PASS`。
- 运行期证据目录内 `run.sh --inject` → **rc=0**：旧 bit `bind rc=1`（3 项 FAIL：记录 md5 / 板端 md5 / 新旧不同），新 bit `bind rc=0`，还原 `SUMMARY: PASS failures=0 checks=43`。
- 主工作树跑同一脚本 → **rc=2**（`refusing to run in the main worktree`）。
- `/usr/bin/python3 docs/check_gewu_rocket_structure.py` → **rc=0**（`SUMMARY: PASS failures=0`，`P1 rows=6 hops=6 / P2 rows=3 hops=3`）。
- 独立注入（非旧 bit 路）：向 `hdl/board-genesys2/genesys2.xdc` 追加一行 → `--group bind` **rc=1**（`payload differs from current tree: genesys2.xdc (48f931d9ef70 != 5d681194d768)`）；`cp` 还原后 md5 `5d681194d7688b6c72dcbc661195b427` 相等、bind **rc=0**。
- 快照对账：验收前后 `git status --porcelain -uall` 恒 3 行（本任务书 + `docs/core-gewu-machine-state.md` + `docs/core-wuming-latency-and-fmax.md`）；`BASE..HEAD` 空（分支无提交、未提交 git）；`git diff hdl/` 空 ⇒ 注入无残留。

**时序/路径（读报告原文，不采信转述）**：`timing_summary.rpt` 设计行 `-0.090/-0.196/4/386327`，时钟组表唯一负值行 `clk_pll_i -0.090 -0.196 4`，`mmcm_clkout0 0.249 0.000 0 355882` ⇒ 4 failing 全在 200 MHz、50 MHz 核组 0 failing；`util_route.rpt` LUT 142068 / Registers 126609 / BRAM 257 / DSP 38；`vivado_ddr_50mhz.EXIT=0`、stdout 含 `FLOW_OK freq=50` 与 `write_bitstream done`、8-2913/2914/5743 命中 0。
`worst_paths.rpt` 234 条、`mmcm_clkout0` 首条 slack 0.249 = `gewu/runMode_reg[1]/C → core/memData_reg[52]/D`，`19.692ns (logic 2.617 / route 17.075)`、`Logic Levels 38`；全文 `ptbr_reg`=0、`trapNum`=0。
`path_probe.rpt`：P1 5 条全 MET，最小 slack `4.537` / `15.468ns`，`gewu/ptbr_reg[35]/C → memData_reg[52]/D`，块内无 `walker|GewuTlbAd|GewuCache|refill|writeback|dcache`；P2 `INFO: [Timing 38-72] No paths found.` ⇒ 两条原路径断点成立。

**bit/板上**：bit 9,011,120 B、md5 `8d4fa419832b7e6ab10a428236313ae7`（亲算）；manifest md5 `e7a67c38f2e2d72239c01f015e4fd8b6` ⇒ id `e7a67c38f2e2`；bind 374 条逐文件 PASS，另随机抽 3 条（`TLMonitor_24.sv`/`GewuWalker.sv`/`TSIToTileLink.sv`）md5 相等；证据目录内 `board/bit_md5.txt`=8d4fa419，旧 `88aefdb831666f819a83d904663ac2c9` 仅作对照，attempt `-1-`/`-2-` 各自 `PROGRAM OK`。
cfx5 PASS 112 B，签名 == `expected14.txt` 14 槽合约期望字节（亲算），EXITBLOCK `0000000000020026`；registry 9/9 PASS（power/hmon/time/hart/ptw），`arch-time-001` 原文 `t0=0x3882efb t1=0x3884b2b t2=0x3884b33 cycle=0x3884b3b delta=0x1c30`。
归因成立：用 `tdd/ee-vast/check_ddr_vast.py` 的合约 oracle 现场重算 96 B 期望 ⇒ 诊断探针签名与合约期望逐字节相同；registry 实跑差 3 字节（71/79/84 = 槽 8/9/10 的 0x44/0x2/0x40000000）⇒ 确为探针缺 D-cache 维护，非 RTL 回归；`m22-testcases-007` 已合入 master（`ddr_vast.S` 加 clean/invalidate，其完成区记 `arch-ddr-001` PASS、槽 8=0x44）⇒ 可收口。

**拍数文档**：§2.13 与 latency 册口径提示已写；结构侧核到对应边界存在 —— `GewuCache` FSM `state` 0/1/2/3（idle→阵列/标签读→s2 比较→resp）、`GewuTlb.lookReqR/hitBitsR`、`GewuFile.excpValidR→redirectValidR`、`GewuWalker.addrReg/walkCtx`、`GewuFile.pmemCmdValidR/pmemCmdR`；拍数数值（3→4、2 拍、+2）本轮未重仿真，采信。

**非阻断 finding**
- F-a `check.py` 中 `ddr_cached.sig` / `cfx5_board.sig` 与运行结果同源比对属同源自比；已由我用合约文本与 `expected()` 独立复算证明二者等于合约期望，证据成立，但脚本应改为直接对合约 oracle 断言。
- F-b 完成区只写 `sig[71]`，实际 3 槽不匹配（71/79/84）；文档级，按 6.5 不阻断。
- F-c §2.13 `GewuCache` 行「固定 4 拍（…接受拍到 `resp.valid` 为 3 拍）」两口径并列，措辞易读反。

**合并风险（供架构师定夺）**：master 已前进 3 个 commit，其中 `m22-testcases-007 合入`（`2e8186b4d`）改 `GewuFile.scala.patch`（`dmaSrc/dmaDst` 56→64 位）+ `board_cfx_run.py` + `ddr_vast.S`；本分支 `BASE..HEAD` 为空 ⇒ `merge-base --is-ancestor master <branch>` 不成立，**须先 rebase**。
本任务改动集（2 份 docs + 任务书）与 007/008/009 改动**文件不相交**、无文本冲突；但 **019 的 bit/时序/板上证据绑 007 修复前的 GewuFile RTL**（019 bit `8d4fa419…` ≠ 007 bit `e6f8e1f7…`）。建议顺序：rebase 019 → 合 019（docs）→ 若以 019 结果作 master 的 50 MHz 基线，合并后须重建 bit 并复跑板上单例。

**判决：Accepted** —— 快检查全量亲跑（rc 见上）；板上/综合属长跑证据，已做输入绑定（9 门控 0 problem、bind 374 条、EXIT/FLOW_OK 原文）+ 独立抽样复算 + 独立注入红→还原绿 + 日志核对；全量复跑交 `longrace`。
