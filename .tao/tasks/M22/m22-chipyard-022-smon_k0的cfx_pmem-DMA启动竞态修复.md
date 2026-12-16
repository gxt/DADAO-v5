# m22-chipyard-022: `smon_k0` 的 `cfx_pmem` DMA 启动竞态修复

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-linux-001`、`m22-linux-002`、`m22-chipyard-021` 已合入 master；关联 `ISS-m22-001`
**可并行分片**：否（BootROM 固件 + 综合 + 板上单写者）
**预估**：4–8 h
**档位**：大改（固件/BootROM + 50 MHz bit + 板上，复核 ≤90 min）
**状态**：已验证
**派发条件**：无

## 背景

- `m22-linux-002` 完成 Linux marker/semihost 板上验证时发现既有 `tdd/ee-vast/smon_k0_vast.S` 的 `cfx_pmem` DMA 使用存在 START 竞态：每次 START 前未清 sticky `DONE`/`ERROR`，且只等 `BUSY=0`；板上多轮 k0 启动约 3/40 次在进内核前以固定码 `0xC5` 退出（重试可通过）。该频次目前只有口头记录，运行期证据目录无原始抽样日志（reviewer F5）。
- 影响：Linux 启动链（`power → hmon_k0 → smon_k0 → kernel`）及后续 `m22-linux-003`/`004` 的板级重复启动稳定性；属于 BootROM 固件缺陷，需重建 BootROM 与 50 MHz bit，单独立项。
- 规范依据：`sdd/spec/DADAO-12 §4.8` / `contract-see` 的 `cfx_pmem` DMA 状态语义；`cfx_pmem` `STATUS` 的 `BUSY`/`DONE`/`ERROR` 是 sticky/W1C，START 前若有残留状态须按规范清；完成后按 DONE/ERROR 判完成而非只看 BUSY。`smon_k0_vast.S` 里建页表 DMA（`smon` 多处分块 8 KiB 拷贝/读回）及 `hmon_k0` 相关路径需逐处检查。

## 目标

1. **复现并留证**：在当前 master（含 021/002 的 RTL/BootROM）用板级 k0 marker（`board_vast_linux.py marker` 或等价最小启动）重复足够多次（建议 ≥60 次或直到稳定复现），保留原始 attempt/log（包括 `0xC5`/失败计数、分母、bit md5）；记录修复前频率。若当前环境无法复现，也须用可构造的 stale-status/提前 BUSY 场景做独立反例证明判据有效。
2. **修复 `smon_k0_vast.S`**：按 `cfx_pmem` 规范在每个 DMA START 前正确处理 sticky `DONE`/`ERROR`（清/置位方式按契约与 RTL 实现），START 后等待 `DONE` 或 `ERROR`（并确认 `BUSY=0`），错误码路径与现有 `0xC5` 失败语义保持；检查 `hmon_k0`/`smon_k0` 及测试构建器中的所有 `cfx_pmem` DMA 使用点，避免同源竞态；不改变 Linux ABI/bootinfo/PTE 语义。
3. **BootROM/补丁链**：`make build-bootrom` rc=0；`bootrom.vast.linux.fpga.hex` 及其 chipyard 补丁资源（`bootrom.vast.linux.fpga.hex.patch` 等）按组件补丁流程重导出（`make_patch`），`check-patch-tree`/`--source-state` 通过；同步 `firmware/README.md`/`tdd/ee-vast/README.md` 若涉及。
4. **测试/门控**：BootROM 检查（`check_vast_linux_bootrom` 等）覆盖新等待逻辑；板上修复前后对比；至少一路可达 FAIL（例如恢复只等 BUSY/不清 sticky 的旧等待 ⇒ 复现失败或注入测试红；`cp`+md5 还原后绿）；重复启动统计；不改 guest ABI/semihost 服务。
5. **新 50 MHz bit 与板上回归**：用唯一 `WumingVastFPGAConfig`（Linux BootROM）重建 50 MHz bit（`--node server208` 或空闲节点、`--route-dir RuntimeOptimized`），记录 WNS/TNS/资源/bit md5/payload；同一 bit 板上跑 Linux marker 重复样本 + `semihost-vast` 脚本/交互回归 + cfx5 22 槽 + registry 14 例；通过即接受 50 MHz；失败留现场。
6. **证据/文档**：运行期证据目录内 `run.sh`（bootrom 构建、重复启动统计、bit 绑定、板上、门控、注入）；更新相关文档/changelog；完成区 ≤30 行、不写运行期路径；不提交 git。

## 验收（逐条贴真实 rc/输出）

1. 修复前复现统计（尝试数/失败数/样本日志/0xC5）与修复后同样样本（如 ≥60 次）0 次 0xC5 或明确统计对比；无法复现时给反例注入证明。
2. BootROM 构建/检查 rc=0；`smon_k0_vast.S` 的 DMA 等待逻辑与规范字段对照；相关补丁树/清单/索引门控 rc=0。
3. 新 50MHz bit：EXIT/FLOW_OK、50 MHz 核组/全设计 WNS/TNS/资源、bit md5/payload/大小；板上同 bit marker + semihost + cfx5 + registry 回归结果。
4. 可达 FAIL 至少一路（注入→红→`cp`+md5 还原→绿）。
5. 门控 9 项 + manifests + 相关测试 rc=0；完成区 ≤30 行、不写运行期路径；不提交 git。

## 约束

- 独立 worktree；chipyard 补丁用 `tools/infra/private_source.sh chipyard m22-chipyard-022` + `make_patch`；固件源文件 `tdd/ee-vast/` 直接改；不提交 git。
- 不改 `sdd/spec`/`sdd/contracts` 语义与版本号；不改 kernel/app semihosting ABI、L1 cache、LLC/coherence 配置（021 已定）；不新增第二 FPGA config。
- 板级按 `Process-07`：JTAG 烧录可远程自动，上下电/拔插/复位须用户确认；Board 锁；server208/fire 与其他任务串行。
- 临时目录 `/tmp/opencode/m22-chipyard-022/`；新文件落点沿现有 `tdd/ee-vast/`、`tdd/unit/host/`；完成区不写运行期路径。
- 若 50 MHz/资源不可接受或重复启动仍有其他失败模式，保留现场停下报告（不自行降频/改容量）。

## 待裁定

- 无（按 `DADAO-12 §4.8`/`contract-see` 现有语义修；若发现规范缺口停下记录）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 **rc=0**（bootrom-check 96/96、evidence 158/158、host-tiny 140/140、host-vast-ddr 145/145、semihost-tohost 32/32、semihost-fpga 63/63、task-number-refs 0 hits、9 门控+manifests 全 rc=0、git diff --check rc=0）；`run.sh --inject` **rc=0**（删 `smon_dma_prepare` 调用：静态协议+QEMU stale `dma_status` 用例红 21/23、guest exit `0xc5`，`cp`+md5 还原 `cc8658410e7873b280ba905dec7567e9` 后 23/23 绿；old-bit bind rc=1→delivered bit bind rc=0）；主工作树执行 run.sh rc=2。旧 bit `f163465f…`：marker 60 次 55 PASS/5 FAIL_TIMEOUT，semihost 60 次 57 PASS/3 FAIL_0xC5（host rc=197，attempt 29/30/32，stdout 空=进内核前）；同一新 bit `80ee8d4f…`：marker 60/60 PASS、semihost 60/60 PASS（0 次 0xC5/0 失败；记录 bit md5 逐次等于交付 bit）。
**修改文件**：`firmware/README.md`、`hdl/chipyard/{README.md,changelog.md}`、`hdl/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.linux.fpga.hex.patch`、`tdd/ee-vast/{README.md,smon_k0_vast.S,hmon_k0_vast.S,ddr_vast.S}`、`tdd/unit/host/check_vast_linux_bootrom.py`、本任务书。
**验收结果**：① 规范对照（`DADAO-12「cfx_pmem - physical memory management」`/`contract-see`）：新增 `smon_dma_prepare` 等空闲并 W1C `dma_status`（cg15 rc4←0x6）直至读回 `BUSY=0` 且 `DONE|ERROR=0`，smon 4 处 `START` 前均调用；`smon_dma_wait` 等 `BUSY=0` 且 `DONE|ERROR≠0`，`ERROR→0xC5`（DONE/ERROR 粘滞语义与失败码不变）；`hmon_k0` 负例路径清零+等待、`HMON_STALE_DMA` 测试变体、`ddr_vast.S` POLL 同步；`marker_kernel` 不轮询状态且受单 64 B I-cache 行（60 B）约束未加指令，`ptw_vast` 原已合规。② BootROM/补丁链：`make build-bootrom` rc=0（smon 984→1056 B）；私有树 `make_patch` 1 written/64 unchanged；`check-patch-tree` 与 `--source-state` chipyard/testchipip/rocket-chip 全 OK；`check_vast_linux_bootrom` 96/96（含协议源码检查 + hmon 预置 sticky ERROR 的 QEMU 用例通过）。③ 新 50 MHz bit（唯一 `WumingVastFPGAConfig`，server208，payload `6de41b5a98f0`/manifest `6de41b5a98f0bde33c9dd78bbe1b9b2f`，synth runtimeoptimized/place ExtraTimingOpt/route RuntimeOptimized，一次全实现 7769 s，EXIT 0/FLOW_OK）：50 MHz 核组 `mmcm_clkout0` WNS **+0.535** ns/TNS 0/0 failing（306182 端点，最差 `runMode_reg[0]_rep→srcA_reg[38]_rep__4` 19.170 ns/35 级）；全设计 WNS **−0.182** ns/TNS −0.726/4 failing（336614 端点，4 条全在 200 MHz `clk_pll_i` MIG/AXI 组，最差 `u_axi_dw/.../aw_pipe/m_payload_i_reg[34]→u_mig/.../bid_fifo_0/cnt_read_reg[0]`；同 021 接受口径，50 MHz 核组正余量）；LUT 127947/FF 109333/BRAM 205/DSP 38；DRC 0 error/0 critical warning；bit 8,970,916 B md5 `80ee8d4f8209457e7ab75e32322b35e7`（payload gen-collateral 仅 `SparseTLROM.sv` 较 002 变）。④ 板上同一 bit：semihost-vast 7 模式全 PASS（script_exit/exit_ext=`semihost-vast\n!hello\nOK\n` rc0、fail rc0xe1、eof rc0xe2、timeout host_rc5+`semihost TIMEOUT`、interactive PASS、interactive_timeout host_rc5）；cfx5 22 槽 PASS（176 B==合约 oracle）；registry 14/14 PASS（attempts=1、EXITBLOCK 0x20026/0）；Linux marker PASS（32 B==合约前缀，host/read rc0）；全部板级/统计记录 bit md5 等于交付 bit。⑤ 门控与证据：9 项（patch-tree/source-state/changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks/manifests-guard）rc=0；注入红→md5 还原→绿与 old-bit bind 红→交付 bit 绿均留原始日志。
**新发现/坑**：① 旧 bit 可复现失败为两种观测：marker 模式超时（5/60，无 marker 写入）与 semihost 脚本固定 `0xC5`（3/60，host rc=197、kernel 输出为空），合计与既有约 3/40 一致；机制为 START 前未 W1C 粘滞 DONE/ERROR 且只等 BUSY=0，状态读可在新传输未完成/旧状态残留时判错或早退。② QEMU 的 cfx_pmem DMA 语义不暴露 BUSY 读延迟，需 hmon test-only `HMON_STALE_DMA=1` 预置 sticky ERROR 才能在 QEMU 红（删 `smon_dma_prepare` 调用即 `guest exit 0xc5`），已纳入 check_vast_linux_bootrom。③ 新 bit 全设计 −0.182 与 021 同为 200 MHz MIG/AXI 组 4 条失败、50 MHz 核组 +0.535/0 failing；本任务仅 BootROM 二进制变化（1 个 gen-collateral 文件），未做同 synth.dcp 再实现。④ 板级与另一任务（m21-fpga-002 板级批）通过 `Board` 锁串行，未发生 bit 串扰；每次 attempt 均复核远端 bit md5。⑤ 旧 `firmware/vast/smon_vast.S` 为 pre-M20 非 Linux k0 路径（step5 不进入 smon），按最小改动未改（避免扩大 BootROM 变更面）；`marker_kernel` 单行限制见上。
**遗留问题**：全设计 200 MHz `clk_pll_i`（MIG/AXI）组 WNS −0.182/4 failing 已披露（50 MHz 核组 +0.535 接受；如需全设计正余量可基于同一 synth.dcp 重实现，但会使当前板级证据绑定失效）；FPGA 通道仍仅 5 个 semihosting 服务（既有 fail-closed）；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `check.py` 读取的 BootROM 检查日志文件名与 `run.sh` 实际阶段名不一致（bootrom-check.log vs check-vast-linux-bootrom.log），evidence 152/158 红 | ✅已修 | `check.py` 改为读取 `checks/bootrom-check.log` | `run.sh` 默认段 rc=0、evidence 158/158 |
| F2 `smon_dma_wait` 协议静态检查正则未转义 `{rd7}?` 花括号导致 1/96 假红 | ✅已修 | 改为逐段精确子串匹配 | `check_vast_linux_bootrom` 96/96 |
| F3 旧 bit marker 失败仅为 host 超时，未直接看到 0xC5；需证明与 code 0xC5 同源 | ✅已修 | 追加旧 bit semihost 60 次统计（host rc=197=0xC5、stdout 空）并与 QEMU stale-ERROR 注入红 `0xc5` 对照 | 旧 semihost 3/60 FAIL_0xC5；注入红 `guest exit 0xc5`；新 bit 60/60 PASS/0 次 0xC5 |
| F4 全设计 200 MHz group −0.182/4 failing | ❌不修（披露） | 不改 RTL/不重实现；50 MHz 核组 +0.535/0 failing 闭合，按 021 口径接受 | synth report 与 summary 一致；完成区与遗留已写明 |
| F5 `marker_kernel_k0_vast.S` 同样未清 sticky 且不等完成 | ❌不修（有据） | 该内核不轮询 dma_status（无新旧完成混淆），且单 64 B I-cache 行只剩 4 B 余量，加 2 条 W1C 指令会越行 | 镜像 60 B；marker 板上 60/60 PASS；S 源码注释/说明 |
| F6 私有树 `.conda-env` 软链使 `check-patch-tree`/`--source-state` 报 dirty | ✅已修 | 完成生成后删除私有树 `.conda-env` 软链（不改 worktree 文件） | 私有树 `check-patch-tree`/`--source-state` rc=0 |

**自主审查结论**：改动限定在 BootROM 固件源（smon/hmon 测试变体/ddr 探针）、BootROM hex patch、检查脚本、文档/changelog 与任务书；未改 `sdd/spec`/`sdd/contracts`、Linux ABI/bootinfo/PTE/semihosting/L1 cache/LLC 或第二 FPGA config；代码注释仅留规范指针与不变量、无任务号与运行期路径；`git diff --check` rc=0；未提交 git；状态置待验收。

### 第 2 轮 reviewer 验收

**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- 默认段 `run.sh` rc=0：`build-bootrom` rc=0；`check_vast_linux_bootrom` 96/96 rc=0（含 `smon_dma_prepare` 4 处调用、W1C `cg15 rc4<-0x6`、`smon_dma_wait` BUSY=0+DONE|ERROR、ERROR→0xC5 静态检查与 `stale_dma_status` QEMU 用例）；host-tiny 140/140、host-vast-ddr 145/145、semihost-tohost 32/32、semihost-fpga 63/63；task-number-refs 0 hits；evidence-check 158/158；9 门控（patch-tree/source-state/changelog/index-blobs/dirs/no-residue/knowledge-refs/tasks/manifests-guard）全 rc=0；`git diff --check` rc=0。
- 注入段 `run.sh --inject` rc=0：删 4 处 `call [rb0, smon_dma_prepare]` 后 md5 `cc8658410e7873b280ba905dec7567e9`→`89591590e61ce6f994fa14f0f65ca289`，红 rc=1（FAIL「calls smon_dma_prepare before every START」+ `stale_dma_status: guest exit code expected 0x0, got 0xc5`）；`cp`+md5 还原 `cc8658410e7873b280ba905dec7567e9` 后绿 rc=0（23/23）；old-bit bind rc=1→交付 bit bind rc=0（6/6）。
- 主工作树执行 `run.sh` rc=2（拒绝运行）。
- 注入前后 `smon_k0_vast.S` md5 一致；`git status --porcelain -uall` 10 个修改文件与完成区「修改文件」逐项一致。

**约束核验**：
- 规范对照：`DADAO-12 §4.8` `dma_status` bit0=BUSY(RO)/bit1=DONE(W1C)/bit2=ERROR(W1C)/bit3-15=ERR_CODE(RO)，DONE/ERROR 粘滞、START 不清、BUSY 期间写/W1C 忽略；RTL `GewuFile.scala` 与 QEMU `helper.c` 同语义。`smon_dma_prepare` 等 BUSY=0→W1C 0x6→读回确认，`smon_dma_wait` 等 BUSY=0 且 DONE|ERROR≠0，ERROR→0xC5；4 处 START 前均调用，寄存器 clobber 无活值冲突。
- `hmon_k0` 负例路径清零+等待、`HMON_STALE_DMA=1` 测试变体、`ddr_vast.S` POLL_BUSY 同步；未改 Linux ABI/bootinfo/PTE/semihosting/L1 cache/LLC/第二 config。
- smon 1056 B @0x5f0，在 64 KiB 布局内、低于 rbsp 0xff0；hex patch 新增 88 行与规范构建 hex 逐行相等。
- 板上记录：旧 bit `f163465f…` marker 55/60 FAIL_TIMEOUT（host_rc 3、`stayed zero`）、semihost 57/60 FAIL_0xC5（host_rc 197、stdout 空）；新 bit `80ee8d4f…` marker 60/60、semihost 60/60（0 次 0xC5）；semihost-vast 7 模式、cfx5 22 槽、registry 14/14、Linux marker 全 PASS，bit md5 逐次等于交付 bit。
- 综合：EXIT 0/FLOW_OK freq=50；50 MHz 核组 WNS +0.535/0 failing/306182 端点；全设计 WNS −0.182/TNS −0.726/4 failing（仅 200 MHz `clk_pll_i` MIG/AXI 组）；LUT 127947/FF 109333/BRAM 205/DSP 38；DRC 0 error/0 critical；bit 8,970,916 B md5 `80ee8d4f8209457e7ab75e32322b35e7`。
- 未改 `sdd/spec`/`sdd/contracts`；未提交 git；完成区 ≤30 行、无运行期路径。

**判决**：**Accepted**。阻断 finding：无。非阻断 finding：① 200 MHz `clk_pll_i` 组 WNS −0.182/4 failing 已披露，按 021 口径接受；② `marker_kernel_k0_vast.S` 未加 W1C（F5 有据，60 B 单行限制）；③ 旧 `firmware/vast/smon_vast.S` 未改（pre-M20 路径）；④ 合并注意：master 已前进 4 提交（M21/M24），仅 `hdl/chipyard/changelog.md` 重叠（不同 hunk，3-way 可合），合并后需 `replay_source.sh chipyard` + `--source-state` 复核；`ISS-m22-001` 由主会话在合并后关闭。
