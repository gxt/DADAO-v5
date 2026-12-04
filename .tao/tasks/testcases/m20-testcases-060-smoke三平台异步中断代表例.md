# m20-testcases-060: smoke 三平台异步中断代表例

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-056`、`m20-testcases-057`
**可并行分片**：否（单点：`tests/arch.yaml` + `tests/arch/PLAN.md`，与 `check-arch-smoke`/`check-arch-smoke-gem5`/`check-arch-smoke-chipyard` 共享，单一写者强串行）
**预估**：3–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：主控机（gem5 + chipyard Vast RTL；RTL 需共享 sim）

## 背景

用户裁定（2026-12-04，方案 B 修正）：`check-arch-smoke` 的 gem5 / RTL 代表集各换一个**带异步中断**的用例，但**至少保留一个 PTW 用例**（PTW 是 gem5/RTL 各自独有价值，不可换出）。已核实事实：

- `tests/arch.yaml` 现 50 条：gem5 代表集 = `arch-ptw-002` + `arch-cache-001`；chipyard 代表集 = `arch-ptw-006` + `arch-cache-001`；QEMU smoke（`level: smoke` 11 例）不变。
- `arch-hart-003` / `arch-hart-004` 现为 `level: full`、无 `smoke_platforms`；`tests/arch/modes.yaml` 两者都 `modes: [umon]`。
- `tests/arch/hart/check_hart_rtl.py` 已显式接 003/004 的 RTL 承载（`CASES`/`SOURCES`/`ORACLES` 映射到 `cfx15_xcut.S`/`cfx15_lrsc.S` 及对应 oracle），RTL 侧**不需要新写载体**；`tests/arch/hart/check_hart.py`（QEMU/gem5 driver）亦已同映射。
- gem5 经 `tools/testcases/parity/qemu_gem5_shim.py` 复用 QEMU driver，003/004 理论上可跑，**必须实测**。
- 字段约束（`tools/testcases/check_tests_index.py`）：`level: full` 条目的 `smoke_platforms` 不得含 `qemu`；`level: smoke` 条目必含 `qemu`。
- `tests/arch/PLAN.md §11` 现写「gem5：cfx4 PTW + cfx5 cache」「RTL：cfx4 PTW + cfx5 cache」，须同步改成本次组合并给理由——**异步中断面此前三平台 smoke 均未覆盖**。
- 槽数（`tests/arch/hart/expected.yaml` 现场派生）：`arch-hart-003` = 32 槽（`cfx15_xcut.S` / `check_cfx15_xcut.py`）；`arch-hart-004` = 25 槽（`cfx15_lrsc.S` / `check_cfx15_lrsc.py`）。

## 目标 / 口径（2026-12-04 方案 B 修正）

gem5 / RTL 代表集各换一个异步中断用例，同时各保留一个 PTW 用例：

- **gem5**（`smoke_platforms` 含 `gem5`）：保留 `arch-ptw-002`（cfx4 PTW 命中/权限，timing/TLB 建模）；去掉 `arch-cache-001` 的 gem5 代表资格，加上 `arch-hart-003`（S2 异步跨切面：user→supv→user 进入-ack-返回、源 cg16 rc16 + umon cg15 rc3 双掩码、jump 精确点/不重放，32 槽，只出 UMON）。即 gem5 = **ptw-002 + hart-003**。
- **chipyard（RTL）**（`smoke_platforms` 含 `chipyard`）：保留 `arch-ptw-006`（cfx4 PTW clean A/D 回写签名）；去掉 `arch-cache-001` 的 chipyard 代表资格，加上 `arch-hart-004`（S3 `lr`→异步中断进入→`sc`，25 槽，只出 UMON）。即 RTL = **ptw-006 + hart-004**。
- **`arch-cache-001`** 从 gem5/RTL 的 `smoke_platforms` 移除，但仍是 QEMU smoke 成员（`level: smoke` + qemu），`check-arch` full 仍覆盖它——不丢失 cfx5 覆盖。
- **QEMU smoke**（`level: smoke` 11 例）不动。

## 范围

1. **改 `tests/arch.yaml` 三条目**（`arch-ptw-002` / `arch-ptw-006` 不动）：
   - `arch-cache-001`：`smoke_platforms: [qemu, gem5, chipyard]` → `[qemu]`（去 gem5/chipyard 代表资格）。
   - `arch-hart-003`：新增 `smoke_platforms: [gem5]`。
   - `arch-hart-004`：新增 `smoke_platforms: [chipyard]`。
2. **同步 `tests/arch/PLAN.md §11`**：gem5 代表集由「PTW + cache」改为「PTW + hart-003 异步中断」，chipyard 由「PTW + cache」改为「PTW + hart-004 异步中断」，写明理由（PTW 为平台独有价值须保留；cfx5 cache 换出由 QEMU smoke + full 兜底；异步中断面此前三平台 smoke 均缺）。
3. **实测**：`make check-arch-smoke-gem5`（ptw-002 + hart-003）与 `make check-arch-smoke-chipyard`（ptw-006 + hart-004）真实跑通，记录 verdict、槽数、墙钟。若某平台跑不通（umon 模式 / 页表 U 位 / 中断未实现），**不得静默降级**——按顺序回退候选：gem5 的 hart-003 → `arch-hart-004` 或 `arch-pmem-002`（**ptw-002 必须保留**）；RTL 的 hart-004 → `arch-hart-003` 或 `arch-pmem-002`（**ptw-006 必须保留**）；在完成区写明实测原因；仍不通则判本任务 Needs Revision 并报「待裁定」。
4. **门控**：`check-tests-index`（515 条不变、profiles/smoke_platforms 校验）、`check-arch-smoke`（QEMU 11 例不回归）、`check-arch-smoke-gem5`、`check-arch-smoke-chipyard`、`check-patch-tree`（485/0）、`check_issues.py`；证据 `run.sh`。
5. **不改 `check_tests_index.py` 校验逻辑**（如确有 schema 缺口，先报「待裁定」）；不升任何版本号。

## 验收标准

1. `make check-tests-index` rc=0（515 条不变；profiles/smoke_platforms 校验绿）。
2. `make check-arch-smoke` rc=0（QEMU 11 例不回归，墙钟 ≤5 min 或按现 300 s 护栏口径）。
3. `make check-arch-smoke-gem5` rc=0（ptw-002 + hart-003，真实 verdict/槽数/墙钟）；`make check-arch-smoke-chipyard` rc=0（ptw-006 + hart-004）。
4. 注入：删某平台全部代表例 ⇒ 对应门控能红（可达 FAIL，计数现场派生，禁写死）；`cp`+md5 还原回绿（禁 git 还原）。
5. `make check-patch-tree` rc=0（485/0）、`python3 tools/infra/check_issues.py` rc=0。
6. 证据 `run.sh`（主工作树拒绝执行 rc=2）；不提交 git（提交由 architect 在任务书阶段完成）；完成区 ≤30 行；日志命名 `<TASK-ID>-<purpose>.log`；禁 `pkill -f`。

## 约束

独立 worktree（分支 `m20-testcases-060`）；只改 `tests/arch.yaml` + `tests/arch/PLAN.md` + 本任务书；**不改** spec/契约/RTL 语义/期望值（`contracts/`、`spec/`、`components/` 零改动）、`check_tests_index.py` 校验逻辑；`cp`+md5 还原，禁 git 还原；任务树 `.work`/`.dadao` 必须主工作树软链；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待 engineer 自审 / reviewer 验收后追加，每轮 ≤40 行）
