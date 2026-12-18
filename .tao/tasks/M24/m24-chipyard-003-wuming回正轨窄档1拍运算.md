# m24-chipyard-003: wuming 回正轨窄档 1 拍运算

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-infra-014`
**可并行分片**：否（改 `hdl/chipyard` 补丁集/文档；同组件单写者）
**预估**：2–4 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

`m22-chipyard-001` 测量：「回正轨 1 拍运算」窄档 = 整数 ALU + 整数乘 1 拍（运算单元 `start→done` 同拍），50 MHz WNS +1.917/0 failing，LUT 约 +357、DSP +12，整数乘由多拍降到与 ALU 同 1 拍；中/宽档（含 FP/FMA 单拍）50 MHz 不可收敛（实测约 20–21 MHz）。用户 2026-12-18 裁定采用**窄档**立项。当前 wuming 经 `m22-chipyard-011` 已去除部分时序切段（简单指令执行/写回同拍），但整数乘仍走多周期 MCP；本任务按窄档把整数 ALU 与整数乘执行统一为 1 拍，`div/rem` 保持迭代、FP/转换/慢路径保持多周期、访存保持 `MemUnit` MCP；整条指令取指/译码/写回拍数不额外回退。

## 目标 / 范围

1. 核对当前 `WumingCore`/`WumingMul`/`WumingExecute`/`WumingParams`（或实际对应模块）执行级结构，确认整数 ALU 与整数乘（各宽度 `mul.*`）的现有拍数；实现窄档：整数运算（含整数乘）`start→done` 同拍（执行 1 拍），`mul.*` 数值语义与溢出/标志/写回时序与原实现逐位一致；`div/rem`、FP、转换保持既有 MCP。
2. 同步文档与规格口径：更新架构/周期文档中的 wuming 运算拍数口径（`docs/core-wuming-cycle-model.md`、`docs/core-wuming-latency-and-fmax.md` 等受影响处）、`hdl/chipyard/README.md` 相关描述与 `hdl/chipyard/changelog.md`（只记事实，不写任务号）；`docs/core-gewu-machine-state.md` 若受影响一并同步。
3. 可达 FAIL 与行为证据：
   - 仿真拍数：整数乘（如 `mul.uw`/`mul.o` 等代表）由多拍降为执行 1 拍（整条指令同 `add.si`/原基线口径，明确区分「执行 1 拍」与「整条 N 拍」）；ALU 代表不回归；
   - 功能回归：`tdd/inst` 代表集、`arch` 中受影响用例（含 FP/div/mul/访存）在 chipyard 上 PASS / 与既有登记差异一致；用私有树重建仿真器（允许私有树构建，共享源树只读；构建后如需共享产物留给主会话/说明）；
   - 综合可行性：若沿用 `m22-chipyard-001` 的 50 MHz what-if/综合流程，记录核组 WNS/TNS/failing 与资源，确认 50 MHz 不回归；如环境/时间限制无法重跑，给出可复现命令与既有测量引用并如实标 KNOWN-GAP（不伪报已跑）。
4. 注入：将整数乘改回多周期或破坏一个结果位 ⇒ 拍数/功能检查红，`cp`+md5 还原并按需重建 ⇒ 回绿（独立 phase）。
5. 门控：`check-patch-tree`（chipyard 段 0 problem、`--source-state` E1）、`check-component-changelog`、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check` rc=0；`make check` 记录基线红归因；证据脚本落运行期证据目录 `run.sh` 默认段+注入段 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD`。

## 验收标准

1. 整数 ALU+整数乘执行 1 拍实现落地（只改 `hdl/chipyard` 必要补丁，单写者）；功能/数值/写入行为不回归；div/FP/访存保持原 MCP 口径。
2. 拍数 trace 佐证（前后对照、区分执行拍与整条拍）；文档与代码一致；50 MHz 综合结论有实跑或明确 KNOWN-GAP 证据。
3. 门控全绿；注入红→还原回绿；证据脚本与完成区合规；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书。

## 约束

- 允许改：`hdl/chipyard/patches/generators/dadao-wuming/**`（及必要的 `hdl/chipyard/series` 重生成）、`hdl/chipyard/README.md`、`hdl/chipyard/changelog.md`、`docs/core-wuming-*`/`docs/core-gewu-machine-state.md`（必要处）、`tdd` 中受影响期望（如确需且说明）、本任务书；不 `git add -A`；不改 `sdd/spec`/`sdd/contracts` 语义、不改共享 `dadao-gewu` 语义、不 commit/push；临时目录按 `AGENTS.md` §8。
- 共享源树只读：构建在私有树；若需绑定私有仿真器，在任务书披露路径以「运行期私有构建树」措辞，不写具体 `.work/**`。

## 完成区

**测试结果**：默认段 `run.sh` rc=0（pass=57 fail=0）；注入段 `run.sh --inject` rc=0（pass=13 fail=0，A/B 均红→还原重建绿）；私有源树 Tiny/Vast 重建 rc=0；Tiny `tdd/inst` 275/275 镜像 PASS；Vast `run_arch --cfx 4,5 --platforms qemu,chipyard` 26 case×2 PASS（1 既有 GAP）；`check_mul` 探针/扩展 962 PASS（8 个 `.S` 与陈旧 oracle 的 6 项差异在改前共享仿真器同现，属既有）；门控 `check-patch-tree`（550 patches）/`--source-state`（E1 content=OK）/`check-index-blobs`/`check-component-changelog`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0；`make check`（`DADAO_SOURCE_ROOT` 指私有源）rc=0；裸 `make check` 仅 `check-patch-tree` 红（共享源树仍是 master 补丁集，任务分支未合入）。
**修改文件**：`hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingMul.scala.patch`、`WumingCore.scala.patch`、`WumingALU.scala.patch`；`hdl/chipyard/README.md`；`hdl/chipyard/changelog.md`；`docs/core-wuming-cycle-model.md`；`docs/core-wuming-latency-and-fmax.md`；`docs/core-gewu-machine-state.md`；`sdd/data/wuming-cycles.yaml`；本任务书。
**验收结果**：
- 拍数（前后实测 trace，执行/写回 vs 整条）：Tiny `mul.uo` 7→2（整条 11→6）、`mul.{ub,uw,ut,sb,sw,st}` 6→1（整条 10→5）；Vast hmon `mul.uo` 7→2（整条 11→6）、窄位 6→1（整条 10→5）；`mul.uo`/`mul.so` 双目的 2 拍（高半 `EXEC` + 低半 `sDual`）；`add.si` 1/5、`add.uo` 2/6、`div.uo` 65/69、`ftadd` 7/11、`ftfma` 11/15、`ftdiv` 31/35 不回归。
- 注入（独立阶段）：A 整数乘改回多周期（`sSwym` 等待 1 拍）⇒ `mul.uw` 执行/写回 1→2、整条 5→6 拍数红；B 乘积 bit0 翻转 ⇒ `mul.uw_orrr_rd` 功能红；均 `cp`+md5 还原并重建后回绿，私有源树 `--source-state` content=OK。
- 综合：50 MHz 未重跑，标 KNOWN-GAP；既有同形态窄档 what-if 核组 WNS +1.917 ns / TNS 0 / 0 failing、LUT +357 / FF −704 / DSP +12（50）/ BRAM 68，可复现命令记 `docs/core-wuming-latency-and-fmax.md`。
- 文档：`mul.*` 周期口径、状态清单（去 `sMul`）、简单指令表、Vast 注与口径同步；`sdd/data/wuming-cycles.yaml` 由生成器重生成；`div/rem`/FP/转换/`MemUnit` MCP 未改。
- 范围：未改 `sdd/spec`/`sdd/contracts`/共享 `dadao-gewu`/共享源树或仿真器；未 commit/push。
**新发现/坑**：`make_patch` 要求私有源树 E1（clean + base+1），改后须在私有树显式 `git add` 并 amend patch-series commit 再导出；`check_mul.py` 的 8 个 `.S` 镜像 oracle 在改前共享仿真器上同样 6 项红（陈旧 oracle）；Vast hmon 当前取指实测 4 拍（旧表记 7），本次只重测 mul 行并在表下注明；裸 `make check` 只红 `check-patch-tree`（共享源树仍是 master 补丁集）。
**遗留问题**：① 50 MHz 综合未重跑（KNOWN-GAP，见上）；② `hdl/tools/chipyard/mul/check_mul_cycles.py` 仍钉 `MUL_LATENCY=5` 与旧 `mul_cycles_expect.json`，不在任务允许改列表，需另立任务重标；③ `docs/core-wuqing-microarch.md` 的 `WumingMul`（5 级）描述属 wuqing 口径，未改。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行）

范围：私有源树 `WumingMul.scala`/`WumingCore.scala`/`WumingALU.scala`、重导出补丁、`docs/core-wuming-*`、`docs/core-gewu-machine-state.md`、`hdl/chipyard/README.md`/`changelog.md`、运行期证据目录内 `run.sh` 与 `analyze_cycles.py`。逐项审查逻辑/边界/注释（`AGENTS.md`「注释与出处」）、防造假与范围。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 `mul.uo/so` 双目的下 `sDual` 低半沿用 `alu.io.lo` 会写 0 | ✅已修 | `dualW1Data := Mux(imulOp, imul.io.lo, alu.io.lo)` | `tdd/inst` 275/275；`check_mul` 962 PASS；`cycles/mul.uo` total=6 exec_wb=2 |
| F2 删 `mulW*`/`sMul` 后索引/使能/数据须取 `d.*` 与 `imul.io` | ✅已修 | `w0SelData` 按 `imulOp` 选 `lo/hi`；`w1*` 去 `sMul` 分支；`dualBothExec`/`w1EnLog` 去 `!imulOp` | `tdd/inst` 275/275；`cycles/add.uo`/`mul.uo` 对照 |
| F3 注释残留 5 级流水/历史 rationale，违反「注释与出处」 | ✅已修 | `WumingMul` 头注释只留契约/语义；Core/ALU/README/周期册改窄档单拍事实 | `static/*` 20 项 PASS；`check_task_number_refs --check` 0 hit |
| F4 删 `sMul` 后状态清单/简单指令表/周期册不同步 | ✅已修 | `docs/core-gewu-machine-state.md` 删 `sMul`、拆 `mul` 与 `div/rem` 行；README 状态机同步 | `static/doc-state-*` PASS |
| F5 改周期册后生成器 YAML 失配 | ✅已修 | 重跑 `gen_wuming_cycles.py` 重生成 `sdd/data/wuming-cycles.yaml` | `gen_wuming_cycles.py --check` 全 PASS |
| F6 文档正文新增日期违反出处禁令 | ✅已修 | 删去周期册新增日期；docs 无任务号 | `check_task_number_refs --check` PASS；`grep 2026-12-18 docs/core-wuming*` 无 |
| F7 注入 A 首版只延迟写回但漏 `w0EnLog`，功能先错、`exec_wb` 空 | ✅已修 | 注入脚本在 `w0EnLog` 加 `mulW0`，使写回发生在等待拍 | `run.sh --inject` A `exec_wb=2` 红、还原重建 `exec_wb=1` 绿 |
| F8 Vast 旧表 hmon 取指 7 与当前实测 4 冲突 | ✅已修 | 延迟册表下注明 mul 行按当前实测（fetch 4/latency 3），其余行沿用上轮 | `cycles/vast-*` 全部 PASS |
| F9 50 MHz 综合未重跑 | ⏸延后 | 文档标 KNOWN-GAP + 既有窄档测量 + 可复现命令；遗留已记 | `synth/*` 3 项 PASS |

**判决**：F1–F8 已修并有复验证据；F9 已披露并登记遗留；状态置 `待验收`。

### architect 提交留痕（WIP）

- 档位：WIP（engineer 完成、状态 `待验收`，reviewer 未验收）
- 提交号：`410a732164a76fb98fc9a61e57db3bb66eefd481`
- 文件集对账：staged 10 文件与完成区「修改文件」逐项一致；无越界、无 `sdd/spec`/`sdd/contracts` 语义改动；任务书无具体运行期/宿主路径（仅约束段 `.work/**` 星号形豁免）；`sdd/data/wuming-cycles.yaml` 为 `docs/core-wuming-cycle-model.md` 生成器必同步产物（`gen_wuming_cycles.py --check` rc=0、`source_doc_sha256` 匹配、F5 自审已披露），属生成物附带同步，非未披露范围扩张。

### 第 1 轮 reviewer 验收

**重跑记录**（workdir=任务 worktree 根，相对路径）：
- `git status --short -uall` → 空（rc=0）；`git diff --name-only 647fd4ff2..HEAD` → 10 文件（rc=0）。
- `DADAO_SOURCE_ROOT=<私有源树> make -s check-patch-tree` → 550 patches OK（rc=0）；`DADAO_SOURCE_ROOT=<私有源树> python3 sdd/flow/check_patch_tree.py --source-state chipyard` → OK HEAD=b33e233469d7 count=1 clean=True content=OK（rc=0）。
- `make -s check-knowledge-refs` → PASS（rc=0）；`make -s check-dirs` → PASS（rc=0）；`make -s check-manifests-guard` → PASS（rc=0）。
- `python3 sdd/flow/check_task_number_refs.py --check` → PASS 0 hits（rc=0）；`python3 sdd/flow/check_milestone_residue.py --check` → PASS（rc=0）。
- `make -s check-component-changelog` → PASS（rc=0）；`make -s check-chipyard-decode` → PASS（rc=0）。
- `python3 sim/tools/gem5/gen_wuming_cycles.py --check` → PASS（rc=0）；`python3 tdd/arch/run_arch.py --self-test` → PASS（rc=0）。
- `make -s check-patch-tree`（共享源树）→ rc=2（预期：共享源树 HEAD=dc73582 仍是 master 补丁集，任务分支未合入；任务书已披露）。
- 独立跑 `mul.uw`（私有 Tiny sim）→ `exec_wb_hist={"1":16}`、`mul_start_done_hist={"1":16}`、`mul`/`mul-done` 同 cycle（rc=0）；独立跑 `mul.uo` → `exec_wb_hist={"1":2,"2":16}`、`mul_start_done_hist={"1":18}`（rc=0）。
- 运行期证据目录内 `run.sh` 默认段 SUMMARY pass=57 fail=0 rc=0；注入段 SUMMARY pass=13 fail=0 rc=0（A/B 均红→还原重建绿）。

**约束核验**：
- 文件集 10 文件与完成区「修改文件」逐项一致；无 `sdd/spec`/`sdd/contracts` 语义改动；任务书无具体运行期/宿主路径（仅约束段星号形豁免）。✅
- `WumingMul` 组合单拍（Latency=0/done:=start）、`WumingCore` 删 `sMul/mulW*`、`Enum(26)`、`mul.uo/mul.so` 高半 EXEC/低半 sDual、`div/rem`/FP/访存 MCP 未改。✅
- 文档 `mul.*` 拍数与实现一致；`sdd/data/wuming-cycles.yaml` 生成器 `--check` rc=0。✅
- 50 MHz 综合 KNOWN-GAP 如实（引既有 what-if 测量 + 可复现命令）。✅
- 遗留 `check_mul_cycles.py` 钉 `MUL_LATENCY=5` 不在允许改列表、非门控，已如实登记非阻断。✅

**判决**：Accepted。
