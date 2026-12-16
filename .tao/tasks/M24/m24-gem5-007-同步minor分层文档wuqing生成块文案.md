# m24-gem5-007: 同步 gem5 分层文档生成块 wuqing 旧文案

**模块**：gem5
**项目里程碑**：M24
**依赖**：`m24-gem5-005`（合入并 replay 后共享源树无 wuming-cycle 生成表；若 006 尚未执行）
**可并行分片**：否
**预估**：30 min–1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
