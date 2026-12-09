# m23-qemu-002: integ049t 探针旧 cfx33 对照修正

**模块**：qemu
**项目里程碑**：M23
**依赖**：`m23-qemu-001`（cfx33 已在 Vast 实现）、`m23-gem5-002`（同）
**可并行分片**：否（单探针）
**预估**：0.5–1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`tools/testcases/arch/min_rom_probe_integ049t.py::unimpl_cfx` 仍以 **cfx33** 作为「已分配未实现 cfx」对照；但 `m23-qemu-001`/`m23-gem5-002` 已在 Vast 实现 33。该探针当前不在自动门控（`ARCH_CFX_PROBES` 未被 `check-arch` 调用、`tests/arch.yaml` 无该 id），且因 `ISS-465`（debug 窗口护栏缺 `-dfilter`）当前跑不起来。

## 目标

1. 把该探针的「未实现 cfx」对照从 33 改为 **cfx1（jmon，已分配、非 reserved、两 profile 均未实现）**；同步注释/期望。
2. 全仓 grep `tools/testcases/arch/*` 与 `tools/qemu/*` 中「cfx33 当未实现」的旧对照，列出并修正同类（若存在）；`tests/inst`/`tests/arch` 的向量不动（已由 `m23-spec-001` 处理）。
3. 不改实现、不改 spec/契约。

## 验收标准

1. 探针中 cfx33 旧对照 0 处（grep）；cfx1 对照的期望与 `spec/Kaiwu §3`（未实现 cfx ⇒ CFXREG/ILLI）一致。
2. 静态检查：`python3 -m py_compile` 通过；能跑的等价检查 rc=0；`ISS-465` 阻塞的实跑如实记录（不伪绿）。
3. **可达 FAIL**：把对照改回 33 ⇒ 静态断言/grep 红；`cp`+md5 还原后回绿。
4. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/testcases/arch/min_rom_probe_integ049t.py`（及同类探针，需逐条披露）；不 commit/push。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
