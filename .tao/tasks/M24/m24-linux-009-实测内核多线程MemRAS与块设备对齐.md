# m24-linux-009: 实测内核态多线程 MemRAS 与块设备对齐

**模块**：linux
**项目里程碑**：M24
**依赖**：第三轮复审报告第 4 节第 3 项；`m24-linux-004`（clone 子线程 MemRAS 初始化）、`m24-linux-005`（块设备对齐）、`m24-toolchain-005`（线程栈 MemRAS 口径）已合入
**可并行分片**：否（共享内核测试/运行产物）
**预估**：1–2 h
**档位**：中改（≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

第三轮复审第 4 节明确未覆盖：内核态多线程的 MemRAS（#20）与块设备对齐（#10）仍没有单独实测。相关实现此前已合入（`m24-linux-004`/`m24-linux-005`/`m24-toolchain-005`），但缺少针对这两项的内核态独立实测证据；需要补实测任务（如发现缺陷则按失败处置留现场并记录/派修）。

## 目标 / 范围

1. 核对 `m24-linux-004`/`m24-linux-005`/`m24-toolchain-005` 的内核测试入口与现有 K0/K5 探针/用户态测试，设计并运行两项独立实测：
   - **内核态多线程 MemRAS（#20）**：在 Kaiwu-Vast Linux（QEMU/gem5 或既有内核运行路径）上创建/运行多线程（含不同栈尺寸/自定义栈/递归调用），验证线程栈顶 MemRAS 64 KiB 放置、`ra0.MRPTR`/`RACNT` 初始化/切换、`call`/`ret` 压弹栈越界/递归与线程独立、不破坏可用栈；期望值独立派生自 `sdd/spec/DADAO-21 §3.5` 与内核实现口径，不从 sim/LLVM 反推；记录真实 rc/输出。
   - **块设备对齐（#10）**：对 Kaiwu-Vast `cfx_blk`（`DADAO-12 §4.12`/`contract` 口径）用自定义/既有内核驱动或探针测试非整扇区分段拒绝、`dma_alignment`/对齐约束、合法整扇区读写与错误返回；覆盖边界（0/未对齐/超长/跨段）并独立核对期望。
2. 若发现缺陷，保留完整日志/复现/退出码，按规则在任务书披露并另行派修/登记（不在本任务盲改内核实现）；若仅测试缺口，则将可复现探针/测试脚本落合适测试资产并接入最低足够门控（遵循现有 test harness 风格，不新增无谓门控）。
3. 证据脚本落运行期证据目录内 `run.sh`（默认+注入至少 1 路：如篡改探针期望/回退关键行为→FAIL→`cp`+md5 还原→回绿；主工作树拒绝 rc=2；变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（L1；环境红逐行归因）；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写任务书；`**状态**` 改 `待验收`；不 commit/push；不改 spec/contracts/版本/共享安装根（可只读用现有安装根；若需重建另立/说明）；临时目录按 `AGENTS.md §8`；日志命名规则。

## 验收标准

1. 两项（内核多线程 MemRAS #20、块设备对齐 #10）均有真实内核态独立实测结果与可复现日志/证据；期望值独立于实现；边界项覆盖并记录。
2. 如发现缺陷已如实披露并给出复现/日志（或修复建议），不掩盖；测试脚本/探针落点合理且不弱化门控。
3. 证据脚本默认+注入+主树拒绝 rc=2 合规；无越界/版本改动；完成区/自审格式合规。

## 约束

- 允许改：本任务书、相关内核测试/探针脚本（如需新增/修正，限于内核测试目录并说明）、运行期证据/日志；不改内核实现（发现缺陷另派）、spec/contracts/版本；不写共享源/安装根；不物理硬件操作；不 commit/push；临时目录按 `AGENTS.md §8`；勿用 `git add -A`/`git checkout/restore/stash`。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --default` 46/46 rc=0；`run.sh --inject` 56/56 rc=0；主工作树拒绝 rc=2。失败原因：无。
**修改文件**：`kernel/tests/unit/linux/mt_memras_probe.py`（新，内核态多线程 MemRAS 探针）、`kernel/tests/unit/linux/blk_sector_probe.py`（边界补全）、本任务书。
**验收结果**：
- #20 内核多线程 MemRAS：`mt_memras_probe.py` 145/145 checks、QEMU rc=0（8 静态 ELF + 137 引导；`--boots 10` 10/10 引导均 137/137）。4 个 pthread 线程（setstacksize 64 KiB/128 KiB、默认、自定义 3 页/128 KiB 可用）：`sp_top=stackaddr+stacksize+0x10000`、16B 对齐、`[sp_top-0x10000,sp_top)` 初始全零且 8192 槽全可读写、本地/TLS 不落入 MemRAS；96 层交替递归 `peak RACNT=63`、`base_racnt=2`、`spills=35`、`peak MRPTR=sp_top-8-8*spills`、溢出槽都在区间且条目有效、回退后 `RACNT=0`/`MRPTR=sp_top-8-8*base_racnt`、顶槽 0、可用栈哨兵完整；4 线程 sp_top 互异、交叉标记与主线程 ra0 不变；raw clone 两个 sp_top 均 RACNT=0/MRPTR=sp_top-8/ra1..63=0/顶槽 0/父 ra 不变。无内核缺陷。
- #10 cfx_blk 对齐与边界：`blk_sector_probe.py` 60/60 checks、QEMU rc=0；sysfs `dma_alignment=511`/`logical_block_size=512`/`size=256`；零长读写 ret=0，超容量读截断 131072 且全镜像 FNV 匹配，129 扇区跨页写/读回一致，双 iovec 读 1536 匹配；非整扇区长度/偏移/缓冲/iovec 均 EINVAL 且介质不变；EOD 写失败（ENOSPC）、EOD 读 0；host raw 镜像写区与未写区逐字节核对通过。无缺陷。
- 注入（独立 phase 目录、`cp`+md5）：`process.c` 的 `ra[0]` 偏移改为 `sp_top-16` → mt 探针红（4 线程 entry MRPTR 失败）→ md5 还原 `9399bf20b37e3f73b30db807d30afbe9` → 绿 145/145；`dadao_blk.c` 的 `dma_alignment` 退回 `CFX_BLK_DMA_ALIGN-1` → blk 探针红（sysfs 7、bad-buf/split-iov 失败）→ md5 还原 `d0f4cc1cb5d9326d703b81d18b60c192` → 绿 60/60；私有源 clean。
- 门控：`check_knowledge_refs`/`check_dirs`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_config_pins`/`check_manifests_guard`/`check_component_changelog`/`check_index_blobs` rc=0；`make check` rc=2 仅 `check-milestones-fresh`（环境红：并发非本任务 worktree 未入本分支台账），与分叉点基线 `VIOLATION` 逐行 diff 为空且本任务 0 命中。私有源 `make_patch` 0 written/112 unchanged、`check_patch_tree` 0 problem、`--source-state linux` clean base+1 content=OK、`series` 双向一致。
- 变更集 = 未提交 ∪ `$BASE..HEAD` 恰 3 文件（两份探针 + 本任务书），与「修改文件」逐项一致；未改内核实现/spec/contracts/版本/共享安装根。
**新发现/坑**：① `SimRISC-00` C3b/D4b：深递归把基线条目溢出到 MemRAS 后，回退到基线深度时 `RACNT=0`、`MRPTR=sp_top-8-8*base_racnt`（逻辑返回栈仍在 MemRAS，非原始寄存器表示），期望须按此推导。② 探针跨线程 marker 检查需在 join 释放栈前用独立 barrier 收口，否则偶发读已释放栈（SIGSEGV）。③ `dma_alignment=sector_size-1` 下 VFS 边界：零长读写返回 0、超容量读按容量短读、EOD 写 ENOSPC、EOD 读 0；129 扇区跨页写（64 KiB+512 B 两个整扇区 bvec）合法。④ 端到端内核探针保持独立测试资产（不新增 L1 启动门控，沿用 K5/K6/memras 风格；`check-config-pins` 自动纳管新探针的配置钉子），两项实测由证据脚本执行。
**遗留问题**：无未完成项。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`mt_memras_probe.py`（guest 多栈/自定义栈/递归/raw clone/线程独立/判据与推导）、`blk_sector_probe.py` 新增边界用例与 host 镜像核对、证据脚本默认/注入/门控/变更集/主树拒绝。
- 逻辑正确性：sp_top 公式、MemRAS 64 KiB、C3b 溢出数 `base_racnt+96-63` 与 D4b 回退态（`RACNT=0`/`MRPTR=sp_top-8-8*base_racnt`）逐条按 `DADAO-21`/`SimRISC-00` 推导；host 期望由 `initial_pattern()`/写入模式独立生成；raw clone 断言来自内核初值契约。
- 设计与惯例：复用现有 K6 静态 musl 引导、QEMU Vast 引导与 `blk_sector_probe` 脚手架；未改函数签名、未引入外部依赖、未改内核实现/spec/contracts/版本；新探针配置钉子完整（`check-config-pins` 通过）。
- 注释/出处：新注释只写契约/边界/踩坑事实；无任务号/日期/人名/辩解句；`check_task_number_refs --check` rc=0。
- 防造假：探针与注入均为真实构建/QEMU 运行；注入段 diff 非空、md5 变化、`cp`+md5 还原、私有源 clean；默认/注入 phase 目录独立；证据脚本不带 `tee` 吞码；每条断言有可达 FAIL（两路注入可达红）。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 首次注入基线偶发 guest SIGSEGV(139)：barrier2 后主线程 join 释放线程栈，其他线程仍读其 MemRAS 交叉标记 | ✅已修 | 新增 barrier3，所有线程完成交叉标记读取后再进入 join/返回 | `run.sh --default` 46/46 rc=0、`--inject` 56/56 rc=0；mt 探针 `--boots 10` 137/137 10/10 PASS |
| F2 初始判据误期望深递归回退到基线 `RACNT=base_racnt/MRPTR=sp_top-8`；实际按 C3b/D4b 基线条目留在 MemRAS | ✅已修 | guest 与判据改为期望 `RACNT=0`、`MRPTR=sp_top-8-8*base_racnt`，并核对溢出槽数/范围/条目有效 | mt 探针 137/137 PASS；注入红/还原回绿 |
| F3 证据脚本 red-check 断言匹配行数恰为 1，4 个线程同时命中 entry MRPTR 失败 | ✅已修 | 改判存在性（>=1）而非行数相等 | `--inject` 56/56 rc=0 |
| F4 `CUSTOM_RE` 缺 `re.MULTILINE` 致自定义栈 base/sp_top 判据取到 0 | ✅已修 | 正则加 `re.MULTILINE` | w3 custom base/sp_top/usable 三项 PASS |
| F5 新探针未入 L1 启动门控 | ⏸延后 | 不新增（沿用现有端到端探针风格，L1 保持静态；探针已由 `check-config-pins` 纳管并由证据脚本执行） | `gate:config-pins:rc` rc=0；`make check` 环境红逐行归因无本任务命中 |
| F6 `make check` 受并发任务新建 worktree 影响触发 `check-milestones-fresh` 环境红 | ✅已修 | 证据脚本加基线 worktree 逐行 `VIOLATION` diff 归因与本任务 0 命中检查 | `--default` 46/46 rc=0，diff 为空 |

**判决**：finding 均已修或按既有门控分层延后；无未修阻断 finding，状态置「待验收」。

### 第 1 轮 reviewer 验收

**档位**：中改。独立重跑证据脚本 4 次（默认/注入/独立注入/还原回绿）+ 单项门控，约 14 min；全量复跑交 longrace。
**重跑记录**（仓库根执行运行期证据目录内的 `run.sh`）：
- `run.sh --default`：`PASS=46 FAIL=0`；本树 `make check` 恰 1 红（exit 2，`check-milestones-fresh`），脚本 baseline 归因 diff 为空、本任务命中 0。
- `run.sh --inject`：`PASS=56 FAIL=0`（inject 独立目录）；`ra0=sp_top-16`→mt rc=1、`entry MRPTR 期望=sp_top-8 实际=sp_top-16`；`dma_alignment` 退回→blk rc=1（sysfs 7、bad-buf/split-iov errno=EIO）；md5 还原一致、私有源 clean；回绿 145/145 与 60/60。
- 探针真实行：MT `entry_ra0=0x200aaaaaefff8`（RACNT=0/MRPTR=sp_top-8）、`peak_racnt=63 spills=35 post_racnt=0`；raw `racnt=0 ra_zero=1 top_slot=0x0`；BLK `dma_alignment=511 lbs=512`、`bad-* errno=22`、`eod-write errno=28`。
- `make check`（源树目录指向本轮已校验私有树）exit 2，唯一红为 `m24-spec-015` R1；我在 detached 分叉点 worktree 直跑 `check_milestones_fresh`：当前与基线各 1 条 VIOLATION 逐行相同，并发环境红。
- 单项：`check-knowledge-refs` rc=0、`check-config-pins` rc=0、`check-manifests-guard` rc=0；主工作树拒绝 rc=2；`make_patch` 0 written/112 unchanged、`check_patch_tree` 0 problem、`--source-state` content=OK。
**独立注入**（只读探针判据，非 engineer 两路；`cp`+md5 备份，禁 git 还原）：mt `MemRAS initially all zero` 期望 1→0、blk `overlong clamped` 期望 131072→131584 → `run.sh --default` rc=1、`PASS=33 FAIL=11`（mt 4 条/4 线程、blk 1 条，恰为被改项）→ `cp` 还原 `md5sum -c` 两文件 `OK`（mt `17566a9b…`、blk `bce01a1e…`）→ `run.sh --default` rc=0 `PASS=46 FAIL=0`。
**约束核验**：变更集 = 未提交 ∪ 分叉点..HEAD 恰 3 文件（`git status` 空），与完成区一致，无 sdd/kernel 实现/Makefile/manifest/版本改动；提交号 `50fd8653e…` 真实，`f46817506`/`5107cc6ba` 与 `git rev-parse HEAD` 一致；`.work`/`.dadao` 软链；探针无任务号/日期/人名/运行期路径；期望值逐条对照 `DADAO-21 §3.5`（64 KiB/16B/MRPTR/ra 初值/newsp+0x10010）、`SimRISC-00` C3b/D4b（35 溢出、回退态）、`DADAO-12 §4.12`（512 扇区/8B DMA）、musl `EINVAL`=22；barrier3 收口合理，4 线程峰值期间 `cross_ok` 各 boot 均 1；F5 可接受。
**采信（未重跑）**：engineer 完成区 137/137、10/10 boots、53/53（本轮实测 145/145、60/60 为其超集；差异属完成区数字按 6.5 由 architect 收尾改，不阻断）。
**判决**：**Accepted**（仅代表 engineer 达标，最终由 architect 终审）。无阻断 finding。

### 第 1 轮 architect 提交与文件集审核

**档位**：WIP（任务状态 `待验收`，reviewer 尚未验收）。
**首个提交**：`50fd8653e417c4b4a4d86fd07712c76de099024b`（`WIP: m24-linux-009 实测内核多线程 MemRAS 与块设备对齐`）。
**文件集对账**：显式 staging `git diff --cached --name-only` 恰 3 文件（`.tao/tasks/M24/…md`、`kernel/tests/unit/linux/blk_sector_probe.py`、`kernel/tests/unit/linux/mt_memras_probe.py`），与完成区「修改文件」逐项一致，无漏提/多提/越界；未改内核实现/spec/contracts/版本/共享源树/共享安装根。
**受管清单与门控**：`check-manifests-guard` PASS（`kernel/tests/unit/linux/*.py` 非文件清单受管目录，无需登记）；`check-config-pins` PASS（`mt_memras_probe.py` C2/C3/C4 全通过）；`check-task-number-refs --check` PASS；任务书无运行期/宿主路径、完成区 12 行（≤30）、探针注释无任务号/日期/人名。

### 交叉复核（architect 终审，/complete 步骤 2.5）

**判决**：确认 reviewer **Accepted**；未发现遗漏关键验收项、约束违反或过严过松，不判 Needs Revision。

**关键核验**：
- 变更集 `git diff master...HEAD` 恰 3 文件（两份探针 + 本任务书），与完成区「修改文件」一致，无越界/版本/spec/内核实现改动。最终 rebase 到 master `af2bdb711` 后两提交为 `9e55d1e0d`（实测 MemRAS 与块设备对齐）+ `6cd052f0e`（审核记录）；reviewer 记录中的 `f46817506`/`5107cc6ba` 为第一轮 rebase 到 `b6d60b649` 的中间态，`50fd8653e` 为 architect 首提 pre-rebase 号——均已随最终 rebase 更新。
- 探针 check 数口径（抽样静态计数核对）：`mt_memras_probe.py` judge 引导 137 条 + 静态 ELF 8 条 = 145；`blk_sector_probe.py` judge 引导 53 条 + 静态 ELF 7 条 = 60。reviewer 的 145/60 为 run.sh 计的总报告行数（含静态 ELF），engineer 完成区原 137/53 为仅引导期计数——已按 finding 1 修正完成区为总数。
- 期望值独立派生（`DADAO-21 §3.5`/`SimRISC-00` C3b/D4b/`DADAO-12 §4.12`）、两路注入可达红 + 独立注入、`cp`+md5 还原回绿、barrier3 无新竞态，抽核确认；`mt`/`blk` 判据无恒真（两路注入均能命中 FAIL）。

**doc finding 处置**：
- #1 完成区数字：137/53 → 145/60（含静态 ELF 口径，见上），已改。
- #2 断言名：自审 F5 复验证据 `gate:config-pins` → `gate:config-pins:rc`，已改。
- #3 `make check` baseline 归因：仅证当前/基线 worktree list 报错集逐行相同，根因属并发环境红（`check-milestones-fresh`），记录口径、不阻断。
- #4 blk sysfs 解析/`eod-write` 只判 `ret=-1` 观察：两路注入 + 独立注入均可达红、断言非恒真，记录口径、不阻断。

`**状态**` 仍为 `待验收`，由主会话在 /complete 收尾合并时与台账同步置 `已验证`。
