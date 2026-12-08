# m22-integ-001: Gewu cfx 六列覆盖盘点（只读）

**模块**：integ
**项目里程碑**：M22
**依赖**：无（当前 master；M22 重定见 `milestones-m22.md`）
**可并行分片**：是（按 cfx 分组，但产物单文件，建议单写者）
**预估**：4–8 h
**档位**：中改（只读盘点，复核 ≤40 min）
**状态**：待开始
**派发条件**：无

## 背景

M22 于 2026-12-09 重定为「Gewu cfx 完善 → RTL 验证 → FPGA 验证 → DDR（独立）→ Linux 启动」。在拆逐 cfx 任务之前，必须先有一份**当前 master 的覆盖盘点**：每个 cfx 在六个面上到底有没有实现、有没有验证载体、证据在哪里。

已知漂移（现场复核，不由本任务修）：
- `tests/arch/time/` 仍把 `cfx_time` 记为 cfxha **34**，而 `spec/DADAO-12` 与 `WumingCfxHa` 是 **62**；
- `tests/arch` 的 RTL 承载目前只覆盖 cfx4/5/15/32/34/63，**cfx61 uart 无 RTL 用例**；
- 板级只有 Tiny 的 hmon/power/semihosting/inst runner，**Vast 无 FPGA 配置与 cfx 探针 runner**。

## 目标

产出 `tests/arch/cfx-coverage.md`（+ 机器可读 `cfx-coverage.tsv`），对 **Vast 的 cfx 0/2/3/4/5/15/32/61/62/63 与 Tiny 的 cfx3/63** 逐行记六列状态：

1. **spec**：`spec/DADAO-12` 对应节、`contract-see` 行、`tests/data/cfx/cfx-register-matrix.tsv` 的行数（现场统计）。
2. **RTL**：`WumingCfxHa`/`WumingGewuParams`/`GewuFile` 是否实现；`tests/arch/<cfx>/check_*_rtl.py` 是否存在。
3. **QEMU**：`components/qemu/patches/target/dadao/**` 的实现与探针。
4. **gem5**：`components/gem5/patches/src/arch/dadao/node_cfx.*` 的实现与探针。
5. **tests/arch**：用例 id（`tests/arch.yaml`）、`kind`（asm/driver）、覆盖矩阵文件（如 `rtl-coverage.yaml` 的 gap 条目）。
6. **板级**：M19 runner 是否已有该 cfx 探针；Vast 是否可达（无 TSI/无外壳时记 `missing` 与原因）。

状态只允许 `implemented` / `missing` / `n-a`（不适用）三种；每条状态后给**文件:行号**证据（现场 grep/sed 取值）。

## 验收（逐条贴真实 rc/输出）

1. 生成 `tests/arch/cfx-coverage.md` 与 `.tsv`；行数 = cfx 数 × 列数（现场派生，不写死）；每状态都有证据位置。
2. 证据抽样复核：随机抽 ≥10 条（或脚本全量）用 `grep -n`/`sed -n` 现场验证「文件:行号」确实存在且内容匹配；贴命中行。
3. **可达 FAIL ≥1 路**：注入一条错误证据（指向不存在的行号或错误符号）⇒ 校验脚本/复核清单报红；`cp`+md5 还原后回绿。
4. 列出「已知漂移」与「缺口清单」：按 cfx 分组，每条给建议归属（阶段 1 完善 / 阶段 2 RTL 载体 / 阶段 3 板级 / 另立修编号）。
5. 只读：不改 RTL/QEMU/gem5/spec/测试用例/契约；不改 `cfx-register-matrix.tsv` 的生成脚本。
6. `check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0；不提交 git；完成区 ≤30 行，不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；**不提交 git**。
- 产物入库（`tests/arch/`），**不得只放运行期目录**。
- 证据行号必须现场核对，禁止凭记忆或复制旧盘点（`vast-arch-inventory.md` 是 m16 快照，可参考但必须重新核对）。
- 不改任何实现；发现的问题写进任务书「新发现/坑」或缺口清单，不在本任务修。

## 待裁定

- 盘点落点若与既有 `tests/arch/vast-arch-inventory.md` 冲突（是否合并），按「新建、旧文件保留为历史快照」处理，不改写旧文件；若用户另有指定，以用户为准。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
