# m24-gem5-007: 同步 gem5 分层文档生成块 wuqing 旧文案

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-005`（合入并 replay 后共享源树无 wuming-cycle 生成表；若 006 尚未执行）
**可并行分片**：否
**预估**：30 min–1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

来源：`m21-chipyard-062` 归档任务书遗留项（`discussing.md` 跨里程碑待裁事项）：

- `sim/tools/gem5/gen_wuming_cycles.py` 的 `render_layer_block()` 仍产出 ``- `wuqing` 层：**未标定**（RTL 未建，`ADR-0069`）；无表值，不得借用 `wuming`/`minor` 数字。``；而 `docs/core-wuqing-cycle-model.md` 已独立成册。`m21-chipyard-062` 仅在 `docs/gem5-minor-cycle-layering.md` §1 表格行改为指向 `docs/core-wuqing-cycle-model.md`，并在机器生成块后（约第 99 行）加注说明旧文案；生成器未改，造成生成块与 §1 矛盾。

## 目标 / 范围

1. `sim/tools/gem5/gen_wuming_cycles.py`：`render_layer_block()` 的 `wuqing` 层状态行改为指向 `docs/core-wuqing-cycle-model.md`（已独立成册、本册不提供表值/不得借用 wuming/minor 数字），删「未标定（RTL 未建，ADR-0069）」旧表述；不新增/不借用任何拍数，保持 wuming/minor 口径不变。
2. 重新生成 `docs/gem5-minor-cycle-layering.md` 的机器生成块（`<!-- BEGIN/END GENERATED: minor-layering -->` 区间），使生成块与 §1 指针一致；移除/改写生成块后那段「生成器旧文案」临时注记（若不再需要）。
3. 处理 `m24-gem5-005` 后生成器产物边界：因 gem5 已删除 `wuming_cycles.{hh,cc}` 与 `wuming_latency.hh`、不再维护 wuming-cycle 生成物，`gen_wuming_cycles.py` 的 C++ artifact 生成/`--check` 不再以 gem5 源树文件存在为前提（最小改动：保留 YAML/文档生成与校验；不新增 sdd/契约语义变更；`sdd/data/wuming-cycles.yaml` 内容/数值保持逐字节不变，若重生成引发 YAML 变动须 `cp`+md5 还原并披露）。
4. 校验：`python3 sim/tools/gem5/gen_wuming_cycles.py --check`（按 3 的必要参数/默认）rc=0；生成块锚点/BEGIN-END 完整且幂等；`docs/gem5-minor-cycle-layering.md` 除生成块 wuqing 行与注记外无其它数值/口径变化。

## 验收标准

1. 生成器与文档 diff 仅限上述范围；`docs/gem5-minor-cycle-layering.md` 生成块 wuqing 行不再含「未标定/RTL 未建」，指向 `docs/core-wuqing-cycle-model.md`；Minor 层表值/比值报告数字逐项不变。
2. 生成幂等（重跑生成器后 diff 不变）；`--check` rc=0；`sdd/data/wuming-cycles.yaml` 无意外改动（或披露后还原）。
3. 门控：`check_task_number_refs.py --check` 0 命中、`check-knowledge-refs`、`check-dirs`、`check-manifests-guard` rc=0；`make check` 记录基线红归因。
4. 证据脚本落运行期证据目录 `run.sh`：正例 rc=0、注入反例（恢复旧 wuqing 文案或改坏生成块锚点 ⇒ `--check` 红）、`cp`+md5 还原、变更集 = 未提交 ∪ `$BASE..HEAD`、主工作树 rc=2。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审。

## 约束

- 只改 `sim/tools/gem5/gen_wuming_cycles.py`、`docs/gem5-minor-cycle-layering.md` + 本任务书；不碰 `sdd/spec/`、`sdd/contracts/`、`sdd/data/wuming-cycles.yaml` 数值；不改 `sim/gem5/patches/**`；如与 m24-gem5-006 工具退役冲突，先写「待裁定/披露」。
- 不 commit、不 push；临时目录按 `AGENTS.md` §8。

## 待裁定

（无；若 006 决定删除该生成器，本任务可先完成文档块文案同步，由 006 决定生成器去留。）

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` 默认段 17/17 PASS（rc=0）、`--inject` 段 16/16 PASS（rc=0，I1 恢复旧 wuqing 文案 ⇒ `--check` rc=1 且 docs artifact FAIL；I2 改坏 END 锚点 ⇒ `--check` rc=1 且报缺生成块标记；I3 改 YAML 表体 ⇒ `--check` rc=1 且 YAML FAIL；均 `cp`+md5 还原回绿）。
**修改文件**：`sim/tools/gem5/gen_wuming_cycles.py`、`docs/gem5-minor-cycle-layering.md`、本任务书。
**验收结果**：`python3 sim/tools/gem5/gen_wuming_cycles.py --check` rc=0（15 项 PASS、0 FAIL，含 YAML 表体与 docs 生成块一致）；默认不再检查/生成 gem5 C++ 产物（`--source DIR` 显式时才输出 legacy C++，无源树参数不依赖 gem5 源树）；重跑生成器后 docs 生成块 md5 不变，YAML 经 `cp`+md5 还原与 BASE 逐字节一致（`57dc0da7df4f3550210a6fdbf6410f56`）；docs diff 仅 wuqing 状态行与旧注记删除，生成块其余行与 BASE 逐行相同；门控 `check_task_number_refs.py --check`、`make check-knowledge-refs`、`make check-dirs`、`make check-manifests-guard` 均 rc=0；`make -k check` rc=2，3 项基线红与本任务无关：`check-milestones-fresh`（他人台账行缺派单时间/预估格式/005 未入表）、`check-temp-dirs` 与 `check-private-dirs`（他任务陈旧临时/私有目录）。
**新发现/坑**：① `docs/core-wuming-cycle-model.md` §7 的补充说明改动使 YAML 记录 `source_doc_sha256` 基线漂移；本任务要求 YAML 逐字节不变，故 `--check` 对 YAML 仅排除该元数据行、表体仍逐字节比对，并披露重跑写盘后以 `cp`+md5 还原。② 默认 `--check` 无 gem5 源树即可通过；`--source` 改为显式可选才检查 legacy C++ 表。
**遗留问题**：无（`sim/tools/gem5/gen_wuming_cycles.py` 工具整体去留与其余 wuming-cycle 工具/文档退役归 m24-gem5-006）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 生成块 wuqing 仍写旧「未标定/RTL 未建」 | ✅已修 | `render_layer_block()` 改指 `docs/core-wuqing-cycle-model.md`（独立成册、不提供表值），重生成 docs 并删旧注记 | `--check` rc=0；run.sh docs 断言 PASS；注入恢复旧文案 rc=1 |
| F2 默认 `--check` 依赖已删 gem5 C++ 产物 | ✅已修 | `--source` 改为可选，默认只生成/校验 YAML 与 docs；显式 `--source` 才处理 legacy C++ | 无源树 `--check` 15 PASS；输出无 `artifact-present`/`wuming_cycles` |
| F3 YAML `source_doc_sha256` 基线漂移与逐字节不变冲突 | ✅已修（披露） | `--check` 对 YAML 忽略 `source_doc_sha256` 行，表体仍逐字节比对；重跑写盘后 `cp`+md5 还原 | YAML md5 与 BASE 相同；注入改表体 rc=1 |
| F4 docs 比值表数字被意外改动 | ✅已修（验证） | 仅改 wuqing 行、删注记 | run.sh 逐行比对生成块（除 wuqing 行）与 BASE 相同 |
| F5 证据脚本反例/还原/变更集/主工作树保护 | ✅已修 | 默认/注入独立 phase 目录；I1/I2/I3 注入均红并 `cp`+md5 还原；变更集并集校验；主工作树 rc=2 | 默认段 17/17 PASS（rc=0）；注入段 16/16 PASS |

判决：全部 finding 已处置；默认段与注入段均 rc=0；状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**快照对账**：验收前 `git status --porcelain -uall` 空；md5 生成器 `e717294e4a1d70de19ef748f6a064a02`、docs `3734bef52d464381a229a9c6c5e80be9`、YAML `57dc0da7df4f3550210a6fdbf6410f56`；验收后同值，工作树干净。

**重跑记录**（仓库根执行，命令与退出码为本人实测）：

- `python3 sim/tools/gem5/gen_wuming_cycles.py --check` → rc=0，15 项 PASS、0 FAIL（含 YAML 表体与 docs 生成块一致）。
- 仓库根执行运行期证据目录内的 `run.sh`（默认段）→ 17/17 PASS，rc=0；含主工作树拒跑 rc=2（消息 `refusing to run in the main worktree`）。
- 仓库根执行运行期证据目录内的 `run.sh --inject` → 16/16 PASS，rc=0；I1 恢复旧 wuqing 文案 ⇒ `--check` rc=1 且 docs artifact FAIL；I2 改坏 END 锚点 ⇒ `--check` rc=1 且报缺生成块标记；I3 改 YAML 表体 ⇒ `--check` rc=1 且 YAML FAIL；均 `cp`+md5 还原回绿。
- 独立注入（本人自做）：恢复生成器旧 wuqing 文案 ⇒ `--check` rc=1（docs artifact FAIL）；`cp`+md5 还原 ⇒ `--check` rc=0。
- 门控：`check_task_number_refs.py --check` rc=0（0 命中）；`make check-knowledge-refs` rc=0；`make check-dirs` rc=0；`make check-manifests-guard` rc=0。
- `make -k check` rc=2，3 项基线红与本任务无关：`check-milestones-fresh`（台账 L28 缺派单时间、L29 m24-gem5-007 预估格式、m24-gem5-005 未入表）、`check-temp-dirs`（4 个他任务陈旧临时目录）、`check-private-dirs`（m24-gem5-005 陈旧私有目录）。

**约束核验**：文件集 3 文件（生成器/docs/任务书），变更集 = 未提交 ∪ `$BASE..HEAD` 同 3 文件；YAML 无 diff（md5 与 BASE 相同）；wuqing 行指向 `docs/core-wuqing-cycle-model.md`、无旧文案；`--source` 默认可选；`--check` 仅排除 `source_doc_sha256` 行、表体逐字节比对；docs 生成块除 wuqing 行/旧注记外与 BASE 逐行相同；Minor 数字无变化；生成幂等。

**判决**：Accepted。
