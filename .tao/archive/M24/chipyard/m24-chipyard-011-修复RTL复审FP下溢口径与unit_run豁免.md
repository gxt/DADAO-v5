# m24-chipyard-011: 修复 RTL 复审 FP 下溢口径与 unit_run 豁免

**模块**：chipyard
**项目里程碑**：M24
**依赖**：`m24-spec-009`（FP tininess 口径先落地）、`m24-chipyard-010`（同组件串行）
**可并行分片**：否（同组件 RTL 单写者）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

2026-12-19 第二轮复审 #21：RTL 的公共舍入函数与 gem5 同口径（按目标格式舍入后判 tiny），在 `fo2ft(0x380fffffef800000)` 最小正规数边界不置 UF，而 QEMU 置 UF|NX（符合 IEEE after-rounding 指数无界口径）；`hdl/tools/chipyard/fp_unit/unit_run.py:185` 的 `is_uf_boundary` 正好豁免了该差异（复审说明 RTL 未仿真，须本任务实测）。`m24-spec-009` 先落地 IEEE 口径；本任务按新规范/契约修正 RTL 公共舍入/FP 单元及测试，移除豁免。

## 目标 / 范围

1. 等 `m24-spec-009` 合入后，用 `sdd/flow/private_source.sh chipyard m24-chipyard-011` 建私有源（不写共享源/构建）；核对 `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch`（及 hardfloat 公共舍入/underflow 判定）与 unit harness `hdl/tools/chipyard/fp_unit/unit_run.py:185`，写失败复现（0x380fffffef800000 边界旧行为 no UF）。
2. 修复 RTL FP 公共舍入/underflow 判定按 IEEE after-rounding 指数无界口径（与 spec/契约/IDL/gem5 对齐）；重导出补丁（禁手改 `.patch`），更新 `hdl/chipyard/changelog.md`；移除 `unit_run.py` `is_uf_boundary` 豁免并新增/更新边界测试（覆盖最小正规数/次正规/零/方向等）。
3. 用私有 RTL 构建/仿真验证（最小 `fp_unit` unit_run + 必要 WumingVast/Tiny 编译；RTL 仿真可按任务资源估算，日志/EXIT 留痕；不得只读代码声称仿真通过）；注入红→`cp`+md5 还原重建回绿；`series` 不变、版本未升、无 spec/contracts 越界；既有 cache/ptw/arch 回归代表不回归或说明不适用。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务；#24 CFXMEM 需用户裁定不在本任务。

## 验收标准

1. RTL 公共舍入/underflow 判定与 `m24-spec-009`/IEEE/gem5 一致，0x380fffffef800000 边界实测置 UF|NX；`unit_run.py` 豁免移除且新增边界用例可达 FAIL；私有 RTL 构建/仿真结果有真实日志/退出码。
2. 补丁非手改导出、`series` 不变、版本未升、无 spec/contracts 越界；注入红→还原回绿；证据脚本与门控合规。

## 约束

- 允许改：`hdl/chipyard/patches/**`（私有树导出）、`hdl/chipyard/changelog.md`、`hdl/tools/chipyard/fp_unit/**`（必要测试/豁免移除）、必要测试/任务书；不改 spec/contracts/QEMU/gem5/LLVM/内核实现；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 `rc=0`（`SUMMARY phase=default pass=32 fail=0`，含 `patch-source-state`/`check-patch-tree`/`make_patch` 幂等/私有源树 fp_unit 全量 `unit_run.py` `TOTAL failed=0`/`WumingVastConfig`+`WumingTinyConfig` 重建/FP 册 50/50/`arch-cache-001/002`、`arch-ptw-002/004`/各门控/变更集）；`--inject` `rc=0`（`SUMMARY phase=inject pass=11 fail=0`），注入旧 `sRoundedExp < outMinNormExp` 判定重建后 `TOTAL failed=38`（`f2f fo2ft uf` table/hf-flag/oracle diff=4、`mul ft uf` diff=6、随机 fma 命中边界 2+2），`cp`+md5 还原重建后 `TOTAL failed=0`；主工作树直接运行 `rc=2`。私有源树 `WumingVastConfig`/`WumingTinyConfig` 重建 `VERILOG_RC=0`/`MAKE_RC=0`、`%Error=0`；Tiny 浮点册 50/50 镜像（108 例）通过。
**修改文件**：
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFP.scala.patch`（私有源树 `make_patch` 导出）
- `hdl/chipyard/patches/generators/dadao-wuming/src/main/scala/wuming/common/WumingFPUnitHarness.scala.patch`（私有源树 `make_patch` 导出，注释同步）
- `hdl/chipyard/changelog.md`
- `hdl/tools/chipyard/fp_unit/tb_fp_unit.cpp`
- `hdl/tools/chipyard/fp_unit/unit_run.py`
- 本任务书
**验收结果**：`WumingRoundAnyRawFNToRecFN` 按目标精度 + 无界指数范围暂定舍入判 `tinyAfterRounding`（跨两流水分界传递），`common_underflow = common_inexact && tinyAfterRounding`；实测 `fo2ft(0x380FFFFFEF800000)` RNE `0x00800000` + `UF|NX`(0x18)、RUP 仅 `NX`(0x10)，`0x380FFFFFFFFFFFFF` RNE 仅 `NX`，精确次正规/零不置 UF，`ftmul` 同口径；hardfloat 与 oracle 逐标志 0 差。`unit_run.py` 移除 `is_uf_boundary` 豁免、修正迁移后仓库根路径、新增 `fo2ft` 边界表 35 例与 `mul ft` 边界表 10 例；`tb_fp_unit.cpp` 对 4 级流水的转换/取整/scaleB op 补 4 拍时钟；`series` 不变、版本未升、无 spec/contracts 越界。门控 `check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check` 均 rc=0。
**新发现/坑**：① 迁移后 `unit_run.py` 的 `REPO_ROOT` 少一层 dirname（指向 `hdl/`）导致无法导入 `idl_fp`，一并修正。② 转换/取整/scaleB 族 4 级流水后 `tb_fp_unit.cpp` 仍按组合采样（读到 0），须对 ops 14-23/47-50 时钟 4 拍；修复旧 RTL 仅在下溢边界与 hardfloat/oracle 不一致（随机 fma 也命中），证明移除豁免后边界用例可达 FAIL。③ 私有树还原源码后须 `touch` 触发重编（classpath 按时间戳缓存）。
**遗留问题**：`make -k check` rc=2：本任务相关红仅 `check-patch-tree` 4 条（`WumingFP`/`WumingFPUnitHarness` 各 ⑥/⑨，本任务补丁未重放进共享源树，按约束不写共享源树、合并后重放消除）；另有并行 LLVM 补丁 ⑨/⑥ 8 条与 `check-musl-freshness` 4 条，非本任务 6 文件。无功能遗留。

## 审阅记录

### 第 1 轮 engineer 自审

**审查范围**：`WumingFP.scala.patch`（`WumingRoundMid` 新字段、无界指数暂定舍入、`common_underflow`、注释）、`WumingFPUnitHarness.scala.patch` 注释、`unit_run.py`（豁免移除、边界表、路径修正）、`tb_fp_unit.cpp`（4 拍时钟）、`changelog.md`、证据脚本默认/注入段；逐行自审。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 新增 `unit_run.py` 注释含 `§7.5` 节号，违反注释规则（规范指针写名称不写 § 数字） | ✅已修 | 4 处改为 `IEEE 754-2019` / `sdd/spec/SimRISC-07「异常与标志」` | 全文件 `§` 0 命中；重跑默认/注入 unit_run 仍通过/预期红 |
| F2 迁移后 `REPO_ROOT` 少一层 dirname，`unit_run.py` 报 `ModuleNotFoundError: idl_fp` | ✅已修 | `REPO_ROOT` 改 4 层 dirname | 默认 `unit_run.py` rc=0；注入红/绿复现 |
| F3 `tb_fp_unit.cpp` 未对 4 级流水 op（14-23、47-50）时钟化，采样旧寄存器值 0 ⇒ 转换/取整/scaleB 假红 | ✅已修 | 新增 `is_piped`，采前 tick 4 拍；harness 注释同步 | 旧 RTL+新台仅下溢边界/随机 fma 边界红（38）；新 RTL `TOTAL failed=0` |
| F4 `unbRounded` 以 `(adjustedSig >> 2) +& unbRoundIncr` 取 bit `outSigWidth`，确认宽输入/窄输入的隐藏位位置一致且 `midR.tinyAfterRounding` 在 split=0/2 均传递 | ✅已核对（无缺陷） | 无 | `fo2ft` 35 例双符号五档 + `ft`/`fo`/`f2i`/`i2f`/`f2f` 全随机 hardfloat/oracle 0 差 |
| F5 新代码注释含任务号/日期/辩解型措辞 | ✅已核对无 | 无 | `check_task_number_refs --check` rc=0；补丁/工具新增注释只述契约 |
| F6 边界表未单独列 `add`/`fma` 边界（`fma` 随机采样已命中） | ⏸延后（非阻断） | 已覆盖 `fo2ft` 最小正规数/次正规/零/五档/双符号与 `ftmul` 双符号边界 | 注入旧判定后 `fma ft/fo` 随机各 2 例边界红，证明同一原语路径 |

**判决**：F1/F2/F3 已修并经默认/注入重跑复验，F4/F5 核对无缺陷，F6 非阻断延后；无未修阻断 finding；状态置 `待验收`。

### 第 1 轮 architect 提交与文件集审核

**档位**：reviewer 尚未验收（状态 `待验收`）⇒ `WIP:` 提交。

**文件集对账**：`git status --porcelain -uall` 变更集 = 完成区声明 6 文件，逐项核对通过；无多提/漏提/越界（无 spec/contracts/版本升/其它组件改动，`series` 不变）。

- 2 补丁经 `make_patch` 重导出自洽：`WumingFP.scala.patch` index `1311995`/hunk `+1,2680` 与 `git hash-object` 重算及 `+` 行计数逐字一致；`WumingFPUnitHarness.scala.patch` index `01ea68c`/`+1,765` 同。
- FP 下溢判定：`WumingRoundAnyRawFNToRecFN` 新增无界指数暂定舍入 `tinyAfterRounding`，`common_underflow = common_inexact && tinyAfterRounding`；与 `sdd/spec/SimRISC-07「异常与标志」`（IEEE 754-2019 §7.5 after-rounding 无界指数）逐例一致（`0x380FFFFFEF800000` RNE→`0x00800000`+`UF|NX`、`0x380FFFFFFFFFFFFF` RNE→`NX`）。
- `is_uf_boundary` 豁免已移除（定义+4 处调用全清）；`fo2ft` 边界表 7 shape×5 档=35 例、`mul ft` 边界表 2×5=10 例；`tb_fp_unit.cpp` 新增 `is_piped` 对 op 14-23/47-50 tick 4 拍。
- 变更文件无任务号/日期/运行期路径/`§` 节号/辩解注释（grep 全 0 命中）；`check-manifests-guard` rc=0（`hdl/tools`/`hdl/chipyard` 属 `hdl/.manifests.toml` 子树，本次为修改非增删，无需登记）。

**提交**：首个提交 `94569aea1f3df5f8c3f15c50ebcf6fa79eba75b2`（engineer 5 文件，`WIP: m24-chipyard-011 修复 RTL 复审 FP 下溢口径与 unit_run 豁免`）。本记录追加后提交任务书（`WIP: m24-chipyard-011 审核记录`）。未 merge master、未 push、未删 worktree、未改主工作树台账、未 replay/重建共享源树。

### 第 1 轮 reviewer 验收

**输入绑定**：`BASE=$(git merge-base HEAD master)=c733abbda729382f16cd05848d0071cd47c7f771`；`git diff --name-only $BASE..HEAD` = 6 文件，与完成区「修改文件」逐项一致；`git status --porcelain -uall` 验收前后均为空；`series` 无 diff，sdd/spec、sdd/contracts、idl/qemu/gem5/toolchain/linux 0 改动；提交 `94569aea1f3df5f8c3f15c50ebcf6fa79eba75b2`/`667ca846cbc857f97a09fbc79d43f9a11cc843c8` 均存在（`git cat-file -t` = commit）。
**补丁**：`make_patch.py chipyard --source <私有源树>` rc=0（0 written, 67 unchanged），两补丁 md5 不变；hunk 声明与新增行数自洽（2680/765）；`check_patch_tree.py --source-state chipyard` `OK HEAD=4059c2cff0a8 count=1 clean=True expected=1 content=OK` rc=0；`check_patch_tree.py`（私有源根）`14 patch set(s), 555 patches OK` rc=0。
**独立重跑**（engineer 私有源只读，未写共享源/构建/安装根）：`WumingFPUnitEmit` sbt rc=0；verilator `--cc --exe --build` rc=0；`unit_run.py` rc=0，`f2f fo2ft uf: 35 vectors | table-diff=0 hf-value-diff=0 hf-flag-diff=0 oracle-diff=0`、`mul ft uf: 10 vectors | 0/0/0/0`、`TOTAL failed=0`（rnd 15384/15384、sclb 71792/71792 全绿）；oracle 独立重算边界锚点逐字一致。
**长跑抽样**（未重跑 rebuild 全量，采信 `VERILOG_RC=0`/`MAKE_RC=0`、`%Error`=0、simulator 时间戳晚于最后源码改动）：`arch-cache-001` rc=0、`arch-ptw-004` rc=0、`tdd/inst/07-floating-point` 50/50 镜像（108 例）rc=0。
**独立注入**（去 `midR.anyRound` 的 `common_inexact` 条件，非 engineer 的 `sRoundedExp` 注入）：注入前 md5 `b2afea5c0b30995290c57a502c43ff31`；重建后 `unit_run.py` rc=1、`f2f fo2ft uf` 20/20、`mul ft uf` 10/10、`TOTAL failed=105946`（可达 FAIL）；`cp` 还原 + `md5sum -c` OK + `git -C <私有源树> status` 空 + 重建 harness md5 与注入前逐字节相同，复跑 `TOTAL failed=0` rc=0。
**证据脚本**：主工作树内 `run.sh` rc=2；独立 phase 目录 `phase-inject`/`phase-default`；变更集用「未提交 ∪ $BASE..HEAD」现场统计；断言有可达 FAIL 路径。
**门控**：`check-chipyard-decode`/`check-component-changelog`/`check-index-blobs`/`check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-private-dirs`/`check-temp-dirs`/`check_writer_guards` 均 rc=0；`is_uf_boundary` 0 命中、新增注释无 `§` 节号/任务号/辩解措辞。写本记录后复跑 `make -s check-knowledge-refs` rc=0。`check-milestones-fresh` rc=2（`FAIL (2 项)`，VIOLATION R1：`m24-spec-010`、`m24-toolchain-005` 有 worktree 但未列入「进行中」表）——均为并行任务台账行，与本任务 6 文件无关，不属本任务阻断（采信主工作树台账，未由我修改）。
**finding**：无阻断项。非阻断建议（architect 收尾定夺）：`WumingRoundMid.tinyAfterRounding` 在 `split=2` 流水新增一级寄存器，未做布线后时序评估；`fo2ft`/`ftmul` 边界表为固定常量（oracle 锚点经我独立重算逐字核对、非恒真），`add`/`fma` 未单列边界表（F6 已登记）。
**判决**：Accepted。

### 第 1 轮交叉复核（architect）

**判决**：Accepted（交叉复核确认，无阻断）。

**关键核验**（读盘事实，未重跑 RTL 全量）：
- FP 口径正确：`WumingFP.scala.patch` 新增无界指数暂定舍入 `tinyAfterRounding`（drop=2、无次正规间距）跨流水分界传递，`common_underflow = common_inexact && tinyAfterRounding`；边界例 `fo2ft(0x380FFFFFEF800000)` RNE `0x00800000`+`UF|NX`、RUP 仅 `NX`，与 IEEE 754-2019 after-rounding 无界指数口径（`spec/SimRISC-07「异常与标志」`）一致，与 gem5/QEMU 对齐。豁免 `is_uf_boundary` 定义+4 处调用全清（grep 0 命中）。
- 文件集对账：`BASE=c733abbda…c7f771`，`git diff --name-only $BASE..HEAD` = 6 文件，与完成区「修改文件」逐项一致；`git status --porcelain -uall` 仅本任务书未提交（reviewer 记录），无多提/漏提/越界。`series` 无 diff、sdd/spec 与 sdd/contracts 0 改动、无版本号升级、无 QEMU/gem5/LLVM/内核改动。
- 提交号真实：`94569aea1…eba75b2`、`667ca846c…cc843c8` 均 `git cat-file -t = commit`，`git log` 顺序一致。
- 受管清单：5 个变更文件位于 `hdl/.manifests.toml` 的 `subdirs`（`chipyard`/`tools`，目录级），均为修改非增删/改名，无需改清单（与 architect 首轮审核一致）。
- 注释合规：变更文件 `§` 节号 0 命中、`m24-chipyard-011` 任务号 0 命中（changelog.md 为组件台账约定标题，`check_task_number_refs --check` rc=0）、无辩解/日期注释（`20260111` 仅为 `--seed` 默认值）。

**两项非阻断建议处置**：① `split=2` 新增寄存器未做布线后时序评估 → 属后续布线后时序收敛范围（longrace/时序任务跟进），本任务不阻断、不就地展开；② `add`/`fma` 未单列边界表 → F6 已登记延后（同原语路径，`fma` 随机采样已命中边界红）。均无遗留功能缺陷。

**备注**：reviewer 记录中 `check-milestones-fresh rc=2`（`m24-spec-010`/`m24-toolchain-005` worktree 未入「进行中」表）为并行任务台账行，与本任务 6 文件无关，不属本任务阻断，主会话收尾时另行对账。
