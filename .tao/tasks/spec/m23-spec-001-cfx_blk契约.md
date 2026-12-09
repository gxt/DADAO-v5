# m23-spec-001: cfx_blk（cfxha 33）契约与寄存器表草案

**模块**：spec
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否（单点契约改动；与 `m23-userland-001` 无文件交集，可并行）
**预估**：8–16 h
**档位**：大改/契约（复核 ≤60 min）
**状态**：待验收

## 背景

M23 已定 `cfx_blk` 口径（见 `.tao/knowledge/milestones-m23.md`「`cfx_blk` 已定口径」）：

- 块设备层、编号 `cfxha = 33`；SD 协议在设备侧（QEMU/gem5/FPGA 各自实现）。
- 扇区大小由 `INFO` 上报；INFO 返回扇区大小 + 总扇区数 + flags（只读/可移除/写保护）+ 单次最大传输扇区数。
- 命令集首期 `INFO / READ / WRITE / FLUSH`，单请求、无队列。
- **自带 DMA**；地址 56 位 PA、8 字节对齐；长度 = 扇区数 × 扇区大小。
- 完成通知 = 状态位（BUSY/DONE/ERROR）+ `cg16` 中断（mask/pending/ack，异步进 `cfx_hart`）。
- 错误 = `ERROR` + `ERR_CODE` 分两类 one-hot（请求错误 / 介质错误）。

现状阻断点：`spec/DADAO-12 §4.8` 明确「不设 per-cfx DMA」；保留 cfx 文本写「6–14、16–31、33–60」。**用户 2026-12-08 已逐条裁定 8 项口径（见下节），本任务只落已定口径；具体 rc 编号/位名/命令字编码由本任务草案化，审阅时确认。**

## 已定口径（用户 2026-12-08 逐条裁定，不得改动）

1. 寄存器布局 = **`cg8`（INFO/几何：`exist`、扇区大小、总扇区数、flags、最大传输）+ `cg15`（命令/DMA：LBA、扇区数、DMA 地址、命令+START、status/err）+ `cg16`（中断 mask/pending/ack）**，与 `cfx_pmem` 同构。
2. INFO 的 4 个值 = **固定字段寄存器**（INFO START 后设备装入 `cg8` 固定 rc，CPU 直接读）。
3. `FLUSH` = **介质 flush**（之前写命令落介质后 DONE；无写缓存可立即 DONE）。
4. LBA = **64 位**（`cg15` 两个 rc：lo/hi；当前 SD 只填低 32 位）。
5. INFO 上报的最大传输扇区数 = **设备硬校验**（count 超限 ⇒ 请求错误、不启动）。
6. `ERR_CODE` = **单寄存器双位段**：bit0–7 请求错误 one-hot、bit8–15 介质错误 one-hot。
7. `cg8 rc0 = exist`（与 uart/pmem 一致）；`version` 用 `cg7` 通用寄存器，不另设。
8. **版本号升 0.8.5-rc**：`DADAO-12` 与 `DADAO-22`（SBI）同号；各册文末补变更记录；`README.md` 版本表同步。

## 目标

1. `spec/DADAO-12` 新增 `cfx_blk` 节（放在 cfx 专有节同一层级），写清：块设备层职责边界、INFO/READ/WRITE/FLUSH 命令语义、容量与 flags、单请求模型、错误分类。
2. 修订 `§4.8` 的 DMA 条款：保留「`cfx_pmem` 的 DMA」原样，增加 `cfx_blk` 例外；一致性规则与 `cfx_pmem` 同套（START 前 `clean`、DONE 后 `invalidate`、`BUSY` 期间可见性、`fence` 不替代、硬件不 snoop）。
3. 寄存器表草案（`cg8`/`cg15`/`cg16`）：命令/参数（LBA、扇区数、DMA 地址）、INFO 固定字段、状态/错误、`cg16` mask/pending/ack；给出 64 位字段的大端高低位顺序与 `BUSY` 期间写忽略规则。
4. 更新 cfx 合约生成物与保留区间：`.tao/contracts/contract-cfx-aliases.md` 用生成器重生成；保留区间文本改为「34–60」；`contracts/` 侧合法性/别名投影按 `cfx_allocation.py` 派生，不写死编号。
5. 起草 `.tao/adr/adr-0070-cfx-blk.md`（状态 `Proposed`）：记录「cfx_blk 自带 DMA（相对 §4.8 的例外）」「编号 33」「不采用 virtio」「单请求无队列」四项决定及理由；decision 逐条经用户确认后才可 `Accepted`。
6. **版本号升 `0.8.5-rc`**：`DADAO-12` 与 `DADAO-22` 同步；两册文末各补变更记录（SBI 侧写「随 SEE 组升号，语义不变」）；`README.md`「当前版本号」表把 SEE/SBI 在研版本改为 `0.8.5-rc`；`.tao/contracts/contract-see*.md` 的版本投影同步。

## 接口规范

- 输入：`.tao/knowledge/milestones-m23.md` 的已定口径；`spec/DADAO-12` 现有 cfx 章节与 §4.8；`.tao/adr/` 现有格式。
- 输出：`spec/DADAO-12` 的 `cfx_blk` 节与 §4.8 修订；重生成的 `.tao/contracts/contract-cfx-aliases.md`；`adr-0070`（Proposed）；寄存器表草案（正文 + 待裁定清单）。
- 约束：不改 QEMU/gem5/内核/`userland/`；不改已 Accepted ADR；不手改生成物；改动须过 `check-cfx-aliases` / `check-cfx-alias-table` / `check-legality-invariants` / `check-contract-spec-facts`。

## 验收标准（逐条贴真实 rc/输出）

1. `make check-cfx-aliases` rc=0（含 `cfx_allocation.py --self-test`）；`make check-cfx-alias-table` rc=0；`make check-legality-invariants` rc=0。
2. 生成器重跑后 `git diff` 只含预期文件；手改生成物 0 处（`cfx-aliases.md` 头部的 AUTO-GENERATED 标记保留）。
3. 保留区间断言：`cfxha 33` 已分配、`34–60` 保留；`trap`/`escape` 到 33 合法、到 34 仍 ILLI（给出探针/gate 输出）。
4. 寄存器表草案完整性：`INFO/READ/WRITE/FLUSH` 四个命令各有参数/状态/错误路径；`cg16` 位定义与 `cfx_pmem` 同构（mask/pending/ack）。
5. DMA 条款：§4.8 原文的「不设 per-cfx DMA」与 `cfx_blk` 例外同时可见；一致性规则四要素（clean 时机、invalidate 时机、BUSY 可见性、fence 不替代）逐条在正文出现。
6. **可达 FAIL ≥2 路**：① 把保留区间文本写回「33–60」⇒ `check-cfx-aliases` 红（`cp`+md5 还原后回绿）；② 把 `cfx_blk` 编号改为已占用的 61 ⇒ 冲突断言红；均贴注入前后输出。
7. 版本号 = **`0.8.5-rc`**，且 `DADAO-12`/`DADAO-22` 同号；两册文末变更记录与 `README.md` 版本表一致；`make check-spec-drift` rc=0（若红，逐条给出原因，不静默改号）。
8. `make check-tasks`、`make check-knowledge-refs`、`make check-dirs` 真实 rc=0；完成区不写运行期路径。

## 约束

- **已定口径不得改**（见「已定口径」8 条）；只可草案化具体 rc 编号、错误位名、命令字编码等机械细节。
- 只改 `spec/DADAO-12`、`.tao/contracts/contract-cfx-aliases.md`（生成）、`.tao/adr/adr-0070-cfx-blk.md`、必要的生成器输入；不改实现代码。
- 提交在本任务分支，不 push；完成区 ≤30 行。

## 待裁定（机械细节已草案化，随审阅确认）

1. `cg8`/`cg15`/`cg16` 的 rc 编号：草案 = `cg8 rc0 exist`/`rc1 扇区大小`/`rc2–3 总扇区数 lo·hi`/`rc4 flags`/`rc5 最大传输`；`cg15 rc0–1 LBA lo·hi`/`rc2 count`/`rc3–4 DMA 地址 lo·hi`/`rc5 cmd`/`rc6 status`/`rc7 err_code`；`cg16 rc16–18 mask/pending/ack`。
2. `ERR_CODE` 位名/位序：草案 = 请求段 bit0 `BAD_CMD`、bit1 `BAD_COUNT`、bit2 `LBA_RANGE`、bit3 `DMA_ALIGN`、bit4 `PA_RANGE`、bit5 `PA_FAULT`；介质段 bit8 `MEDIA_FAULT`、bit9 `WRITE_PROTECT`、bit10 `NO_MEDIA`。
3. `flags`：草案 = bit0 只读、bit1 可移除、bit2 写保护。
4. `cmd` opcode：草案 = `[2:0]` 0 `INFO`/1 `READ`/2 `WRITE`/3 `FLUSH`，`bit7` START（自清）。
5. 64 位字段 rc 对顺序：草案 = 低 rc 存低 32 位（`lo`）、高 rc 存高 32 位（`hi`）；DMA 高位 rc 只用 `[23:0]`（`PA[55:32]`），`[31:24]` 保留。
6. **用户 2026-12-09 裁定「现在全修」，已完成**：4 处 `components/*.patch`（qemu/gem5/chipyard）保留集改为 `34–60`，经私有树重导出；`check-contract-spec-facts` rc=0。

## 完成区

**测试结果**：一键验收脚本（运行期证据目录内的 `run.sh`）PASS（48 项 PASS / 0 项 FAIL）：spec/合约门控 + `check-contract-spec-facts` / `check-component-changelog` / `check-index-blobs` / `check-inst-asm` / `check-qemu-forms` / `check-isa-coverage` / `check-patch-tree`（私有源根）全部 rc=0；3 路注入均「红 → `cp`+md5 还原 → 回绿」。
**组件修改文件**：`components/qemu/patches/target/dadao/cpu.h.patch`（`DADAO_CFX_IS_RESERVED` 33→34）、`components/gem5/patches/src/arch/dadao/node_cfx.cc.patch`、`components/gem5/patches/src/arch/dadao/tiny_cfx.cc.patch`（`*CfxReserved` 33→34）、`components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`（`isReservedCfx` 33→34 + 注释 `33-34, 35-60`→`34-60`），以及 `components/qemu/changelog.md`、`components/gem5/changelog.md`、`components/chipyard/changelog.md` 的 M23 条目；均为私有树改源码后 `make_patch.py` 重导出（1/2/1 written，`series` 72/110/35 不变）。
**修改文件**：`spec/DADAO-12-SEE-主管系统运行环境.md`、`spec/DADAO-22-SBI-主管系统二进制接口.md`、`spec/Kaiwu-测试机运行环境.md`、`README.md`、`.tao/contracts/contract-cfx-aliases.md`（重生成）、`.tao/contracts/contract-see.md`、`.tao/contracts/contract-isa.md`、`contracts/cfx-aliases.txt`（重生成）、`contracts/opcodes.yaml`（重生成）、`contracts/legality_rules.yaml`、`tests/arch/ptw/gen_ptw_sig_tables.py`、`tests/arch/umon/umon_fence.py`、`tests/arch/umon/m5_perm_reserved_illi.S`、`tests/data/cfx/README.md`、`tests/data/cfx/cfx-platform-applicability.tsv`、`tests/inst/11-cfx/{fence_ciii_cfx,trap_ciii_cfx,cfx2rc_crrr_cfx,cfx2rd_crrr_cfx}.S`、`.tao/adr/adr-0070-cfx-blk.md`（新建）、本任务书。
**验收结果**：`check-cfx-aliases`/`check-cfx-alias-table`/`check-legality-invariants`/`check-opcodes-repro`/`check-legality-drift`/`check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-spec-refs`/`check-cfx-vectors`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-arch-self-test`/`check-qemu-forms`/`check-isa-coverage` = 0；`check-contract-spec-facts` = 0（A9 转绿，无其它违例）；`check-component-changelog` = 0；`check-index-blobs` = 0（365 new-file / 121 modification skipped）；`check-patch-tree DADAO_SOURCE_ROOT=<任务私有源根>` = 0（12 patch set / 486 patches OK，qemu/gem5/chipyard 三段全量 ⑥⑦⑧⑨）。
**组件回归**：qemu 私有 `make -j32` rc=0（configure 30 s + build 21 s），`ld.o_rrii_ra` PASS（28 检查点/224 B）；gem5 私有 `build_gem5.py --jobs 32` rc=0（`gem5.opt` md5 `163d5e19…`），`ld.o_rrii_ra` PASS（224 B）；chipyard 私有 `sims/verilator CONFIG=WumingTinyConfig -j32` rc=0（`simulator-…-WumingTinyConfig` md5 `08556af3…`），`fence_ciii_cfx` PASS（14 检查点/112 B，故障链含 `cfx34` ⇒ ILLI）。
**注入**：① §1 表写回 `33-60` ⇒ `check-cfx-aliases` rc=2（MISMATCH）；② blk=61 ⇒ rc=2（`cfxha 重复分配`）；③ qemu 私有源码/补丁改回 `33–60` 并重导出 ⇒ `check-contract-spec-facts` rc=2（A9 qemu VIOLATION）→ `cp` 还原源码+补丁、md5 全匹配、重导出 ⇒ rc=0。
**新发现/坑**：① `allocated_expr` 把相邻编号合成 `(cfxha >= 32 && cfxha <= 33)`，`gen_ptw_sig_tables.py` 的 legality 解析已补区间形态；② `make <gate>` 失败退出码是 2；③ umon/fence 探针硬编码 33 为保留（须随分配改 34）；④ chipyard 构建必须 `RISCV=<conda>/riscv-tools`（不是 conda 根），且换 env 后要删 `generated-src/<cfg>` 让 `VTestDriver.mk` 重新生成，否则缓存旧 `-I` 路径；⑤ 证据脚本注入用 `sed` 替换含 `&` 会展开整段匹配，改用 Python 精确替换。
**遗留问题**：`tests/data/cfx/cfx-register-matrix.tsv` 尚未补 `cfx_blk` 寄存器行（`check_cfx_coverage.py` 未入门控，需 testcases 任务跟进）；共享 `.work/source/<c>` 的重放按任务约定归主会话合并后执行。

## 审阅记录

#### 第 1 轮 engineer 自审

**自审方式**：自主逐行审查改动（subagent_depth=1，无法嵌套）。审查面：`DADAO-12` 新增节/§4.8/保留集/异步源全量、两个生成物、`opcodes.yaml`/`legality_rules.yaml`、版本链（册头/文末/README/合约投影）、ADR、两个测试载体。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 §4.8 插入块误吞 `cfx_pmem` 寄存器表头（首行被拼到粗体行） | ✅已修 | 恢复表头+`cfx_pmem_exist` 行 | `check-cfx-vectors` 从「unknown alias `cfx_pmem_start[3]`」回绿；`cfx_pmem_start[0..63]` 重新出现在别名表 |
| F2 证据脚本把 `escape` 的 `imms18==0` 项代入 `cfxha` 求值 ⇒ NameError | ✅已修 | 只对含 `cfxha` 的 legality 项求值 | `run.sh` phase 1 全 PASS |
| F3 `allocated_expr` 相邻编号合成区间 `(cfxha >= 32 && cfxha <= 33)`，`tests/arch/ptw` 解析只认单比较 ⇒ `--selfcheck` 崩 | ✅已修 | 补 `>= lo && <= hi` 形态解析 | `gen_ptw_sig_tables.py --selfcheck` PASS（4 case/11 槽） |
| F4 `tests/arch/umon` 保留面采样硬编码 33（已分配）⇒ `check-arch-self-test` 红（16 vs 17 槽） | ✅已修 | 采样边界 33 → 34（保留集变更后正确边界） | `check-arch-self-test` PASS |
| F5 `contract-see` 的 `reserved cfxha（…33–60）` 英文形态漏改（A2 红） | ✅已修 | 改为 `34–60` + §7 变更记录一行 | `check-contract-spec-facts` A2 全 PASS（仅剩 A9） |
| F6 A9：4 个 `components/*.patch` 手抄保留集仍 `33–60` | ✅已修（用户 2026-12-09 裁定全修） | 私有树改源码 + `make_patch.py` 重导出 4 份补丁 | `check-contract-spec-facts` rc=0（A9 0 违例） |
| F7 `BAD_COUNT`/`LBA_RANGE`/`PA_*` 未限定命令，会把 `INFO`/`FLUSH` 的 `count=0` 误判为错误 | ✅已修 | 错误表与判序加「`READ`/`WRITE` 时」限定；补 `INFO` 无介质/`FLUSH` 只读的直接完成语义 | 逐行复核错误表与命令表一致；`check-legality-*` 与门控全绿 |

| F8 组件 A9 修复的连带回归：`fence_ciii_cfx.S` 仍采样 `cfx33` 为 reserved（改后 qemu/gem5/chipyard 不再 ILLI） | ✅已修 | 采样 33→34（编码 `0x79840000`→`0x79880000`，`llvm-mc` 回读确认），并同步 `11-cfx`/umon 说明与 `tests/data/cfx` 文档 | `check-inst-asm` 275/275 PASS；chipyard `fence_ciii_cfx` PASS |
| F9 chipyard 首轮构建失败（`fesvr/tsi.h` 缺失）：`RISCV` 指 conda 根而非 `riscv-tools`；换 env 后旧 `VTestDriver.mk` 仍缓存旧 `-I` | ✅已修 | `RISCV=<conda>/riscv-tools` + 删 `generated-src/<cfg>` 与旧 simulator 重新生成 | 第三轮构建 rc=0，simulator md5 `08556af3…`，`fence_ciii_cfx` PASS |
| F10 证据脚本注入③用 `sed` 替换含 `&` 的串（`&` 展开整段匹配）导致注入无效 | ✅已修 | 改用 Python 精确 `str.replace` + `assert count==1` | 注入③ rc=2 红（A9 qemu），还原后 0；`run.sh` 48 PASS / 0 FAIL |

**结论**：F1–F10 全部已修并复验（F6 按用户 2026-12-09 裁定完成）；任务书状态与自审判决对账：交付物齐全、可验项全绿，无未修 finding。

#### 第 1 轮 reviewer 验收

**重跑（rc 取被检命令自身；`make <gate>` 失败映射为 2）**
- **绿 rc=0（我方逐条实跑）**：`check-cfx-aliases`、`check-cfx-alias-table`、`check-legality-invariants`、`check-opcodes-repro`、`check-legality-drift`、`check-spec-drift`、`check-spec-changelog`、`check-spec-numbering`、`check-spec-refs`、`check-cfx-vectors`、`check-contract-spec-facts`（A9 PASS、违例 0、注记旧值 13/54 逐条看过均为 `/** */` 或 `#` 注释、且全部落在本任务 28 文件改动集之外）、`check-component-changelog`（44 项）、`check-index-blobs`（365 new-file / 121 skipped）、`check-inst-asm`（275/275）、`check-qemu-forms`、`check-isa-coverage`、`check-tasks`、`check-dirs`、`check-arch-self-test`；`check-patch-tree DADAO_SOURCE_ROOT=<任务私有源根>` rc=0（12 patch set / 486 patches OK，0 problem，qemu/gem5/chipyard 三段未走 skip ⇒ ⑦⑧⑨ 已跑）。
- **红：`make check-knowledge-refs` rc=2** —— `结果: FAIL (1 具体 .work/** 引用不可复现)`，唯一定位到本任务书「提交审计」段第 117 行的具体源根字面量；`git log -L` 证明该串由 `bff9bc3dc` 引入，`b9820e3ac`/`46fd944db` 两版均无。
- **证据脚本（运行期证据目录内的 `run.sh`）我方重跑 rc=1**：48 项 PASS、2 项 FAIL —— phase2 `check-knowledge-refs actual_rc=2`、phase3 `changed set changed=0 expected=28`（脚本用裸 `git status` 判变更集，与「变更集 = 未提交 ∪ `$BASE..HEAD`」口径不符，提交后必红）。3 路注入「红 → `cp`+md5 还原 → 回绿」在我方重跑下均成立（① MISMATCH rc=2、② `cfxha 重复分配` rc=2、③ A9 qemu VIOLATION rc=2，还原后各 rc=0）。
- **独立注入（我方，非脚本）**：`spec/DADAO-12` §1 两行合并回 `33-60`（`count=1`）⇒ `check-cfx-aliases` **rc=2**、`MISMATCH (174 actual vs 156 expected lines)`；`cp` 还原后 md5 `80846071…` 与注入前相等 ⇒ **rc=0**。收尾对账：`git status -uall` 与验收前快照逐行相同（均 0 行）、11 个关键文件 md5 全 OK、三棵私有源树均 clean。
- **组件探针**：qemu / gem5 `run_inst_tiny.py --platforms {qemu,gem5} --id ld.o_rrii_ra` 均 rc=0（28 检查点 / 224 B）；chipyard `fence_ciii_cfx` rc=0（14 检查点 / 112 B，私有仿真器 md5 `08556af3…`，与完成区一致）。
- **编码独立回读**：dadao `llvm-mc` 实测 `fence cfx34,0 → 0x79880000`、`cfx33 → 0x79840000`、`cfx_power,0x0FFF → 0x79FC0FFF`，与 `fence_ciii_cfx.S` 故障例 21 及同文件既有样例完全自洽。

**内容核对（非只跑门控）**
- §4.12 八条已定口径逐条落位：cg8+cg15+cg16 与 `cfx_pmem` 同构、INFO 四值装入 `cg8` 固定 rc、`FLUSH`=介质 flush、LBA 64 位 `lo`/`hi`（SD 只用低 32 位）、`max_transfer` 设备硬校验、`ERR_CODE` 单寄存器 bit0–7/`bit8–15` 双段、`cg8 rc0 exist` + `version` 走 `cg7 rc1`、版本 0.8.5-rc。
- §4.8 L718 保留「不设 per-cfx DMA」、L745–752 `cfx_blk` 为唯一例外，四要素（硬件不 snoop / `START` 前 `clean` / `DONE` 后 `invalidate` / `BUSY` 可见性 / `fence` 不替代）逐条在正文。
- 4 份 `.patch` 仅 33→34 + 注释 + index 哈希，`series` 72/110/35 未变；`gen_cfx_aliases.py` 重跑 **0 diff**、AUTO-GENERATED 头在位（生成物未手改）。
- 版本链：`DADAO-12`/`DADAO-22` 册头与文末变更记录均 0.8.5-rc，README 在研列 0.8.5-rc；`contract-see` 头 0.8.4 = README 已发布列、§7 有 2026-12-09 条目，`check-spec-drift` rc=0 一致。ADR-0070 状态 `Proposed`、D1–D4 四项齐全。
- 文件集：`git diff --name-only <派单基..HEAD>` = 28 项，与完成区「修改文件 21 + 组件修改文件 7」逐项全等；完成区 10 行（≤30）、无运行期路径。

**finding**
- **F-R1（阻断）**：验收标准 8 的 `check-knowledge-refs` rc=2。改法：把本任务书「提交审计」段第 117 行的具体源根字面量改写为「`DADAO_SOURCE_ROOT` = 任务私有源根」，改后 `make check-knowledge-refs` 须 rc=0。
- **F-R2（阻断，证据脚本）**：`run.sh` phase3 用裸 `git status` 判变更集，提交后必红（我方实测 rc=1）。改法：变更集改为「未提交 ∪ `$BASE..HEAD`」并重跑，`run.sh` 须 rc=0。
- F-R3（非阻断）：`tools/testcases/integ/cfx3/gen_probe.py` 注释/采样仍含 `33`，`tests/inst/inventory.md` 仍写 `35–61`，gem5 两个 `.hh.patch` 声明注释仍写 `33-60` —— 均非本任务改动集、门控不判红，建议后续任务清理。

**判决：Needs Revision**（阻断项 = 验收标准 8 未达成：`check-knowledge-refs` rc=2，连带 `run.sh` rc=1；验收标准 1–7 在我方重跑下全部通过）。

#### 提交审计（architect，2026-12-09）

- **档位**：`WIP:`（reviewer 未验收）；**commit**：`46fd944db`（`WIP: m23-spec-001 cfx_blk 契约与三实现保留集同步`，28 files changed，447+/142−；未 push）。
- **文件集对账**：`git status -uall --short` 28 项（27 M + 1 新 ADR）与完成区「修改文件/组件修改文件」逐项全等，**无漏提、无多提、无越界**；显式 staging（禁 `git add -A`），`git diff --cached --name-only` 与完成区声明完全一致。
- **专项核验**：① 4 份 `.patch`（qemu `cpu.h`/gem5 `node_cfx.cc`+`tiny_cfx.cc`/chipyard `WumingCore.scala`）仅改保留集 33→34 与注释（+ 重导出 index 哈希），`series` 72/110/35 不变；② 三 `changelog.md` 各有一条 M23（`check-component-changelog` 44 项 PASS）；③ 生成物 `contracts/opcodes.yaml`/`cfx-aliases.txt`/`.tao/contracts/contract-cfx-aliases.md` 均保留 AUTO-GENERATED 标记、非手改；④ 版本链 `DADAO-12`/`DADAO-22`/`README` 在研列 0.8.5-rc。
- **抽核 rc**：`check-contract-spec-facts`=0（A 类 58 项失败 0，注记旧值 13/54 为注释类非可执行提及、默认不判红）、`check-component-changelog`=0、`check-patch-tree`（`DADAO_SOURCE_ROOT` = 任务私有源根）=0（12 patch set / 486 patches OK）、`check-spec-drift`=0（contract-see 版本 0.8.4 与 README 已发布列一致）。
- **待留意的两点（非阻断，供 reviewer 独立复核）**：① `contract-see.md` 版本头仍 `0.8.4`（非 0.8.5-rc），§7 变更记录明示「已发布版本不随在研段变动」，与里程碑口径 #8（仅 DADAO-12/DADAO-22 同号 0.8.5-rc）一致、`check-spec-drift` 绿；② gem5 `node_cfx.hh.patch`/`tiny_cfx.hh.patch` 的**声明注释**仍写 `33-60`（可执行函数体在 `.cc` 已改 34-60），属「注记旧值」注释类、非可执行手抄，门控不判红——如需彻底消除可后续补改注释。
- **验收后提交（第 2 轮，2026-12-09）**：reviewer 第 2 轮判决 **Accepted**（F-R1/F-R2 独立重跑成立）；任务书返工记录与第 2 轮验收已提交为 `748146d12`（`m23-spec-001: 返工记录与第 2 轮验收（reviewer Accepted）`，1 file，45+/3−）；本行提交号见下一条。

#### 第 2 轮 engineer 返工（F-R1 / F-R2）

- **F-R1 已修**：`提交审计`段的源根字面量改为「`check-patch-tree`（`DADAO_SOURCE_ROOT` = 任务私有源根）」；全扫任务书（完成区/自审/审阅记录/提交审计）确认无其它具体运行期路径（`.work` 字面量、`/tmp`、`/mnt`、`/home` 均无）。`make check-knowledge-refs` **rc=0**（0 具体引用 / 0 悬空）。
- **F-R2 已修**：证据脚本 phase 3 改为「变更集 = 未提交 ∪ `$BASE..HEAD`」——`BASE=$(git merge-base master HEAD)`，取不到时回退分支起点 `b9820e3ac`；声明集从任务书「修改文件 + 组件修改文件」两行**现场解析**（`{a,b}` 展开、仅收仓库路径前缀），任务书自身单列允许；期望文件数 = 现场 `len(declared)`，不写死。对账：`changed=28, declared=28`，无未声明、无缺失。
- **复跑**：`run.sh` **rc=0**、**48 PASS / 0 FAIL**；phase 3 输出 `[PASS] changed set == declared set (changed=28, declared=28, base=b9820e3ac831)`。3 路注入仍「红 → `cp`+md5 还原 → 回绿」：① `check-cfx-aliases` rc=2→0；② 重复分配 rc=2→0；③ `check-contract-spec-facts` A9 qemu rc=2→0。
- 未改 spec/组件/测试实现；F-R3 不在本次返工范围。

#### 第 2 轮 reviewer 验收

**F-R1 已核**：「提交审计」段的源根字面量已改为「`check-patch-tree`（`DADAO_SOURCE_ROOT` = 任务私有源根）」；全任务书扫描 `grep -E '\.work/[A-Za-z0-9]|/tmp/|/mnt/|/home/|~/|\.dadao/'` 仅命中第 85 行 `.work/source/<c>`（`<c>` 通配形，门控豁免），无其它具体运行期路径。独立跑 `make check-knowledge-refs` **rc=0**（`结果: PASS (0 具体 .work/** 引用; 0 悬空…)`；扫描 341 文件 / `.work/` 引用 345 / 悬空 0）。

**F-R2 已核**：`run.sh` phase3 = 「变更集 = 未提交 ∪ `$BASE..HEAD`」——`BASE=$(git merge-base master HEAD)`（实测 `b9820e3ac831…` = 分支起点；回退值也是固定分支起点，非 `HEAD~1`）；声明集从任务书「`**修改文件**：`/`**组件修改文件**：`」两行**正则现场解析**（`{a,b}` 展开、只收仓库路径前缀、任务书自身单列）；期望数 = `len(declared)` 现场派生，`grep -E 'expected=28|== 28|28 项'` 无命中 ⇒ **不写死**。phase0 仓库根守卫（主工作树 ⇒ rc=2）仍在。
- 独立重跑 **`run.sh` rc=0、48 PASS / 0 FAIL**，phase3 `[PASS] changed set == declared set (changed=28, declared=28, base=b9820e3ac831)`。
- **可达 FAIL 注入（我方）**：`tests/` 下放一个未声明文件后重跑同一 `run.sh` ⇒ `[FAIL] changed set == declared set (changed=29, declared=28)` + `undeclared: ['tests/r2_probe_undeclared.S']`、**rc=1**（其余 47 项仍 PASS）；`rm` 清理后回 rc=0。
- **3 路注入仍「红 → `cp`+md5 还原 → 回绿」（我方重跑）**：① §1 表回 `33-60` ⇒ `check-cfx-aliases` rc=2（MISMATCH 174/156）→ `cp`+md5 `80846071…` → rc=0；② `blk=61` ⇒ rc=2（`cfxha 重复分配`）→ rc=0；③ qemu 保留集回 `33-60`+重导出 ⇒ `check-contract-spec-facts` rc=2（A9 VIOLATION）→ 还原源码+补丁、md5 全匹配+重导出 → rc=0。

**回归**：收尾 `git status -uall` 与本轮开跑快照**逐行相同（仅任务书 1 项）**；11 个关键文件 md5 全 OK；三棵私有源树 clean（qemu `cpu.h` md5 `78b4c28d…` 与第 1 轮一致）；`check-tasks`/`check-dirs`/`check-spec-changelog`/`check-spec-numbering` 均 **rc=0**；`git diff --name-only <派单基..HEAD>` 仍 28 项；完成区仍 10 行；**未 commit、未 push**（HEAD 仍 `bff9bc3dc`）。
**F-R3 维持非阻断**：`gen_probe.py`、`tests/inst/inventory.md`、gem5 两个 `.hh.patch` 本次返工 **0 触碰**（对这些路径 `git status` 0 行），仍不在改动集、门控不判红，留后续任务清理。

**判决：Accepted** —— F-R1/F-R2 均在我方独立重跑下成立（`check-knowledge-refs` rc=0、`run.sh` rc=0 / 48 PASS / 0 FAIL、phase3 可达 FAIL 已实证），无回归；本 Accepted 仅表示工程师达标，最终接受仍由 architect 终审。

#### 变基与重导出（master 前进后，2026-12-09）

- **新 HEAD**：`57f0cd6a9`（rebase onto master `8faf900ff`；原 4 个分支提交重写）。
- **冲突文件**：仅 `components/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingCore.scala.patch`（内容冲突；`README.md` 与 `components/chipyard/changelog.md` 自动合并，其余无冲突）。
- **解决方式（不手改 hunk）**：用 `private_source.sh chipyard m23-spec-001-rebase` 基于**当前 master 补丁集**建新私有树，在源码 `WumingCore.scala` 上做 `isReservedCfx` 33→34 + 注释订正，`make_patch.py` 重导出（**1 written / 34 unchanged**；testchipip 子模块 3 份 0 written）并覆盖冲突文件，`git add` 后 `git rebase --continue`。与 master 版补丁逐行 diff = 仅注释 + `33→34` 两处 hunk + `index` 哈希。
- **重导出后验证**：`check-patch-tree`（`DADAO_SOURCE_ROOT` = 新私有源根）rc=0（12 patch set / 489 patches）；chipyard 私有 `sims/verilator CONFIG=WumingTinyConfig -j32` rc=0（新 simulator md5 `6fd964f3…`）；`fence_ciii_cfx` PASS（14 检查点 / 112 B，故障链含 `cfx34` ⇒ ILLI）；`check-contract-spec-facts` / `check-knowledge-refs` / `check-cfx-aliases` / `check-cfx-alias-table` / `check-spec-drift` / `check-component-changelog` / `check-index-blobs` 均 rc=0。
- **整套 `run.sh`**：rc=0、**48 PASS / 0 FAIL**；`BASE=8faf900ff087`（merge-base），`changed=28, declared=28`；3 路注入仍「红 → `cp`+md5 还原 → 回绿」。
