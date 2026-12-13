# m22-chipyard-001: 回正轨「1 拍运算」范围测量（只测不改）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：M21 全部合入（`milestones-m21.md` 23 件已验证，当前 master）；`m19-fpga-002`/`m21-chipyard-023` 的 Vivado 流程与基线
**可并行分片**：是（多个变体可分节点并行综合/实现，单变体单节点）
**预估**：6–10 h
**档位**：中改（测量，复核 ≤40 min）
**状态**：已验证
**派发条件**：无（只测量，不改 master）

## 背景

M22 的回正轨要求「常见运算 1 拍」，但范围（窄/中/宽）用户 2026-12-07 定「测试后再说」。当前（M21 切段后）的拍数与关键路径现状：

- `div/rem`：迭代 9/17/33/65 拍（本任务不要求 1 拍）；
- 整数乘：5 级 DSP48，mul 6 拍；
- FP 加减/乘：6 级、7 拍；FMA：9 级、10 拍；
- 转换/缩放：4 级、5 拍；
- 比较/最小最大：单拍；写回/译码：M21 已各加 1 拍。

本任务只做**测量**：在私有树里对「恢复 1 拍」的各候选做 what-if 变体，给出每个变体的 WNS/TNS/资源/关键路径与建议范围，供用户裁定；**不合并任何 RTL 改动**、不改 master、不接板。

## 目标

1. 先用现有 routed 报告（`m21-chipyard-023` 的 100/50 MHz 报告）取各运算单元的**最坏组合路径**（logic delay / route 占比 / 级数），给出「1 拍所需逻辑延迟」的初判。
2. 构造至少三档 what-if 变体（只在私有树，不导出为组件补丁）：
   - **窄**：整数 ALU + 整数乘 1 拍；`div/rem` 保留迭代、FP 保留切段；
   - **中**：窄 + FP 加减乘/FMA 1 拍（转换/缩放保留切段）；
   - **宽**：除 `div/rem` 外全部单拍（写回/译码/入口切段是否回退单列，先不动，除非为达成 1 拍所必需）。
3. 每档跑 `WumingTinyFPGAConfig` 50 MHz 综合/实现（同一 flow、同一节点策略），记录：WNS/TNS/failing endpoints、worst path（源/目的/级数/logic/route）、LUT/FF/BRAM/DSP、拍数变化。
4. 若某档在 50 MHz 无法收敛，再补一档更低频率（如 25 MHz）给出「该档可达频率」。
5. 产出建议：各档的代价（频率、资源、RTL 改动面）与「1 拍范围」的裁定输入；**不替用户做裁定**。

## 验收（逐条贴真实 rc/输出）

1. 基线复述：从 `m21-chipyard-023` 报告现场取 100/50 MHz 的 WNS、资源、top 族（贴原始行），并与本任务基线的私有树复跑对照（若复跑，给 rc 与 WNS 差）。
2. 三档变体各自的 Vivado `EXIT=0`/`FLOW_OK`；WNS/TNS/worst/资源/拍数逐档列表。
3. **可达 FAIL ≥2 路**：① 变体未真正生效（如乘仍 6 拍）⇒ 拍数断言红（证明测量对拍数敏感）；② 同档重复跑 WNS 差 ≥ 0.5 ns ⇒ 确定性断言红（证明测量可复现）。
4. 结论段：三档的代价对比与「不可行」项（若某档综合失败/时序无法收敛，如实写失败点与日志）。
5. 不改 master、不导出组件补丁、不接板、不烧录、不提交 git；完成区 ≤30 行，不写运行期路径。
6. 私有树 `check-patch-tree` chipyard 段 0 problem、`--source-state` OK（what-if 变更不得进入交付补丁集）；`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` 真实 rc=0。

## 约束

- 独立 `git worktree`（分支 = 任务号）；变体只在 `tools/infra/private_source.sh chipyard m22-chipyard-001` 的私有树里改，共享源树只读；**不 `make_patch` 导出**。
- Vivado 只在节点执行（`server207`/`server208`）；载荷按 `Process-07 §5c`，节点目录用完即清。
- 只测运算单元；`ld/st` 与 `cfx2rd/cfx2rc` 的「按返回状态判就绪」握手**不在本任务范围**（另立任务）。
- 不预设 100 MHz 目标；测量以 50 MHz 为主、必要时补 25 MHz。
- 完成区不写具体运行期路径。

## 待裁定

- 本任务不裁定 1 拍范围；只给数字与建议。
- 若三档之外还有用户关心的单元（如移位/比较/分支），按同一方法补测，不扩大结论。

## 完成区

**测试结果**：三档 what-if 全部综合/实现 `EXIT=0`/`FLOW_OK`（50 MHz；medium/wide 另跑 25 MHz）；私有树 `check-patch-tree` chipyard `clean=True content=OK`、`check-source-state` OK；`run.sh all` **rc=0**（gates/cycles/arms/determinism/repo/inject 全绿）；变体只存在于运行期私有树，交付补丁集未变。
**修改文件**：仅本任务书；RTL what-if 只在运行期私有树内生成（未 `make_patch`、未提交、未合 master），证据与生成脚本在运行期证据目录。
**验收结果**：
- 基线（m21-chipyard-023 报告）：50M **+3.165**/TNS 0、LUT 67609/FF 37764/BRAM 68/DSP 38；100M **−1.569**；50M 同步 worst `qHead→pfBeatV/CE` +3.514（16.229 ns、23 级）。
- 窄（整数 ALU+乘 1 拍）：50M WNS **+1.917**/TNS 0（0/104164）、post-place +1.807；LUT 67966/FF 37060/BRAM 68/DSP 50；worst `srcB→wbRaData` 17.686 ns（logic 8.852/route 8.834、35 级、CARRY4 18）。对基线 50M 代价 **1.248 ns**。
- 中（+FP 加减乘/FMA 1 拍，rf 加第 3 读口）：50M **−29.956**/TNS −15019（2545 失败）、post −27.404；25M **−8.869**/TNS −1099（131 失败）；50M LUT 71216/FF 33473/DSP 50、worst `qBeat→wbRbData` 49.596 ns（12.910/36.686、140 级、CARRY4 59）；25M worst 48.499 ns → 可达约 **20.6 MHz**。
- 宽（+转换/取整/缩放 1 拍）：50M **−29.113**/TNS −20215（2825 失败）post −25.609；25M **−8.100**/TNS −1013（132 失败）；50M LUT 71312/FF 31169/DSP 50、worst 48.701 ns（13.554/35.147、148 级）；25M worst 47.691 ns → 可达约 **21.0 MHz**。
- 拍数（真实 WumingTinyConfig trace，基线→变体）：`mul.uw` 8→**3**、`ftadd` 9→**3**、`ftfma` 13→**3**、`it2ft` 7→**3**（各档按范围）；`add.si` 恒 3；`ftdiv/fodiv/ftroot/foroot` 33/62/33/62 不变（宽档明确不含 FP div/rem）。3 = EXEC + 写回提交 + 取指/译码，与单拍 `add.si` 相同；若要求**整条指令 1 拍**还需回退 M21 切段，超出本测量。
- 可达 FAIL ≥2：`check_cycles_variant --inject-unapplied` 三档均 rc=1（乘 8/fladd 9/fma 13）；determinism 注入 WNS+0.5 ⇒ rc=1。真实重复（窄档同载荷再跑）WNS 差 **0.000 ns**。
- 资源差（50M vs 基线）：窄 LUT +357/FF −704/DSP +12；中 LUT +3607/FF −4291/DSP +12；宽 LUT +3703/FF −6595/DSP +12；BRAM 三档均 68（不变）。
- 结论/建议：**窄档 50 MHz 可行**（+1.917，代价 +357 LUT/+12 DSP，乘由 8 拍降到与 ALU 相同的 3 拍）；**中/宽档 50/25 MHz 均不可收敛**，瓶颈是 FP 单拍锥（logic≈13 ns + route≈35 ns、140+ 级），实测可达仅约 20–21 MHz，代价 LUT +3.6–3.7k、FF −4.3–6.6k；是否接受该频率由用户裁定，本任务不替用户定范围。
- 范围说明：中/宽为达成 1 拍 FMA，what-if 给 rf 增加第 3 读口（否则第三源需额外 1 拍）；宽档不含 `WumingFpSlow`（FP div/root/rem 仍为迭代算法）。
**新发现/坑**：① 三档的 1 拍是“运算单元 start→done 同拍”，整条指令仍是 3 拍（与 add.si 同），引用时须区分；② 中/宽 worst 的 route 占 71–73%，单次放置波动大（宽 50 比中 50 略好 0.84 ns），只能判“该次实现不可收敛”；③ 私有树首次 sbt 需缓存，拷贝共享 `.sbt/.ivy2/.classpath_cache` 后 10 分钟级；④ `run_arm.sh` 在 medium/wide 50 运行中被编辑导致两档驱动日志记 rc=127 且未自动出 top100；节点流程本身 `EXIT=0/FLOW_OK`，top100 已从保留的 routed.dcp 重出（数据有效，驱动书账缺陷）。
**遗留问题**：① 中/宽档若要求 50 MHz，需另立任务评估“FP 多拍但 ≤2 拍”的折中或更优拓扑；② 整条指令 1 拍（回退 decode/writeback/entry 切段）未测；③ `fpSlow` 未纳入宽档；④ 本 what-if 未跑功能 oracle（只跑拍数 trace），功能等价性未验证。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-08，逐行）

审查范围：`apply_variant.py` 的类块替换/括号展开、三档私有树 diff、生成 Verilog（`WumingMul`/`WumingAddRecFN`/`WumingMulAddRecFN`/转换族是否仍有 `always @`）、`WumingCore` 的 EXEC 写回与 rf 第三读口、三档 25/50 报告、拍数 trace、`run.sh`/`check_*.py`。

- **变体真实性**：生成 Verilog 中 `WumingMul.io_done = io_start`、`WumingAddRecFN`/`WumingMulAddRecFN`/`WumingRecFNToIN`/`WumingF2F`/`WumingFpRound`/`WumingFpScale` 的 `always @` 计数均为 0；三档拍数 trace 与范围一致（窄仅 mul，宽含 it2ft）。
- **数字来源**：WNS/TNS/资源/worst 全部从 `timing_summary.rpt`/`worst_paths.rpt`/`util_route.rpt` 现场解析，未手工填；拍数由模拟器 `exec ... cycle=` 现场取最小值。
- **可达 FAIL**：基线数据喂入 ⇒ 三档拍数断言 rc=1；WNS+0.5 注入 ⇒ determinism rc=1；真实重复跑差 0.000 ns。
- **还原/范围**：私有树已用 `cp`+md5 还原（四文件 md5 全对），`check-source-state` content=OK；`git rev-list master..HEAD=0`、无额外改动文件；未提交、未接板。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 rf 第 3 读口用 `MuxLookup` 常量选择器，综合后 `readA` 错读 `rfR1`，foroot 由 62 拍变 7 拍 | ✅已修 | `bankSlot3` 改嵌套 `Mux` | medium 拍数 foroot=62、ftroot=33；生成 Verilog `readA` 用 `rfR0Data` |
| F2 宽档 `Stall=0` 使 `(Stall-1).U` 为负，生成 rc=2 | ✅已修 | `cvtLast` 用 `math.max(0, Stall-1)` | 宽档 gen rc=0、FLOW_OK |
| F3 编辑运行中的 `run_arm.sh`，medium/wide 50 驱动日志 rc=127、未自动出 top100 | ⏸不改数据（驱动缺陷） | 从节点保留的 routed.dcp 重跑 top100 | 两档 top100=100 条；节点 `EXIT=0/FLOW_OK` 原始行在 |
| F4 determinism 浮点 0.49999 判成 PASS | ✅已修 | 差值 `round(...,3)` | 注入 0.5 ⇒ rc=1；真实 0.000 ⇒ rc=0 |
| F5 宽档是否含 FP div/root 有歧义 | ❌不扩大范围 | 明确排除 `WumingFpSlow`，完成区标注 | 拍数 ftdiv/fodiv/ftroot/foroot 不变 |
| F6 1 拍 FMA 需第 3 rf 读口 | ✅按“为达成 1 拍所必需”纳入 what-if | 中/宽 rf 加 1 读口 | 拍数 ftfma=3；资源已计入 |

### 第 1 轮 reviewer 验收（2026-12-08）

**判决：Accepted**（测量任务口径 = 证据可复现、数字与结论如实；**不**等于 1 拍范围已裁定）。

**亲跑（我自己的 rc/输出）**：仓库根执行运行期证据目录内 `run.sh all` → **rc=0**（`gates rc=0`／`cycles rc=0`／`arms rc=0`／`determinism rc=0`／`repo rc=0`／`inject rc=0`，`run.sh all rc=0`）；主工作树同脚本 → **rc=2**，输出 `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`。gate 日志 `grep -cE "FAIL|ERROR|Error 1"` 六个文件均 **0**；`repo` 段 `commits on task branch: 0`、`extra changed files: 0`。

**独立取数（直接读 `timing_summary.rpt`/`worst_paths.rpt`/`util_route.rpt`，不读 summary.json）**：narrow50 `1.917 / 0.000 / 0 失败`、worst `srcB→wbRaData` 17.686 ns（8.852/8.834、35 级、CARRY4 18）；medium50 `−29.956 / −15019.304 / 2545`、49.596 ns（12.910/36.686、140 级）；medium25 `−8.869 / −1098.964 / 131`、48.499 ns；wide50 `−29.113 / −20214.941 / 2825`、48.701 ns（13.554/35.147、148 级）；wide25 `−8.100 / −1013.224 / 132`、47.691 ns。资源：narrow LUT `67219+747=67966`/FF 37060/DSP 50/BRAM 68、medium `70469+747=71216`/33473/50/68、wide `70606+706=71312`/31169/50/68 —— **与完成区逐项一致**；post-place 1.807／−27.404／−25.609 一致；可达频率 1000/48.499=20.6、1000/47.691=21.0 一致。

**拍数独立重算**（按 `llvm-nm` 取 `blk_/end_` 符号 + 原始 `exec … cycle=` trace 取块内相邻最小差）：wide `mul/ftadd/ftfma/it2ft = 3`、`ftdiv 33`、`foroot 62`；narrow `mul 3`、`ftadd 9`；medium `ftadd 3`、`foroot 62`；`cycles_base.json` = 8/9/13/7 —— 与完成区一致（F1 修复的 `readA` 错读已消失）。

**可达 FAIL（我亲跑）**：`--inject-unapplied` narrow/medium/wide **rc=1**（FAIL 行 1/3/4）；determinism WNS+0.5 ⇒ **rc=1**（`delta 0.500 … FAIL`）；真实重复 `1.917 vs 1.917` ⇒ **rc=0**（`delta 0.000 PASS`），且 narrow-repeat 与 narrow 的 worst 路径逐字节相同。

**约束核验**：master HEAD 仍 `4431edb24`、`git rev-list master..HEAD=0`、工作树除本任务书无其它改动（未提交）✓；`make_patch.py` 只是 `private-source.sh` 的建议命令回显、未执行（私有树 patch-tree `count=1 expected=1 content=OK`）✓；私有树 `check-source-state` content=OK（what-if 已 `cp`+md5 还原）✓、共享源树 chipyard 段 OK ✓；evidence 内无 `program_hw/open_fpga`（未接板）✓；节点 payload `433b5e4945c5/79bd978dfb08/696585583a39` 在 server207、server208 **均已删除**、两节点无 vivado 进程 ✓；注入产物落 `phase-inject/` 独立目录 ✓；完成区 14 行 ≤30、无运行期路径 ✓。

**口径核验**：完成区写明「1 拍 = 运算单元 start→done 同拍，整条指令仍 3 拍（与 add.si 同）」✓；中/宽写明「route 占 71–73%、单次放置波动大，只能判**该次实现不可收敛**」而非绝对不可行 ✓；窄 +1.917 为真实 MET、中/宽红如实写红，**无红判绿** ✓。

**非阻断 finding**：① 主工作树任务书有**未提交改动**（完成区+第 1 轮自审，与 worktree 副本 md5 相同 `d590197d…`），须 architect 确认写入方并提交，master HEAD 未动；② 全量共享树 `make check-source-state` **gem5 FAIL**（assertion ⑥ patch 不复现 worktree，chipyard OK），与本任务无关，建议另立单 `replay_source`；③ medium/wide 50 驱动日志 rc=127（F3），但 arm 层 `vivado_50mhz.EXIT=0`、`M19_FPGA004 FLOW_OK freq=50`、bitstream 与 worst 原始行俱在，数据有效、已披露；④ 基线 m21-chipyard-023 原始 rpt 已清理，基线数字我对到已验收任务书原始行 + 本任务 `baseline-m21-023/top100-family-*`（rank1 = 3.165 / −1.569 吻合），采信该已验收记录。

**采信/未采信**：全部变体数字、拍数、注入 rc = 我亲跑或从原始 rpt/trace 重算；基线 100/50M 原始行 = 采信 `m21-chipyard-023` 已验收任务书（其原始 rpt 已清理，见 finding ④）。

