# m24-infra-026: 按当前真源重新生成 ISA 覆盖矩阵与 cfx 别名投影

**模块**：infra
**项目里程碑**：M24
**依赖**：无（仅重新生成生成式投影，不改语义）
**可并行分片**：否（同一组生成产物）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

M24 合入后 `make -k check` 仅剩两个生成式投影门控红：

- `check-cfx-aliases`：`sdd/contracts/contract-cfx-aliases.md` 的「来源」列仍是旧行号（如 `DADAO-12:465` vs 现场 `464`），因 `m24-spec-008` 精简 `DADAO-12` 使行号移动；`sdd/data/cfx-aliases.txt` 与 spec 仍一致。
- `check-isa-coverage`：`toolchain/tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与真源不一致（约 2 项），因 `m24-llvm-003/004/005` 改动后端补丁使证据物理行号移动；现有 install-root 工具链已由 `m24-infra-024` 全链重建。

两者均为**生成产物漂移**，应由生成器按当前真源重生成，禁止手改投影。

## 目标 / 范围

1. 确认生成器入口与真源：`sdd/tools/gen_cfx_aliases.py`（重生成 `sdd/contracts/contract-cfx-aliases.md`）与 `toolchain/tools/llvm/gen_isa_coverage.py`（无 `--check` 重生成 `toolchain/tools/llvm/llvm-isa-backend-matrix.tsv`/`.md`）。
2. 重生成两处投影；逐项核对差分**仅限来源/证据物理行号**（与当前 `sdd/spec/DADAO-12` 行号、当前后端补丁行号一致），语义字段（cfxha/cg/rc、两层判定 yes/no/accept/reject、覆盖计数 263/203/60、证据行复核数等）零变化；若出现语义级差分停下报告（不当生成器盲从）。
3. 跑 `make check-cfx-aliases`、`make check-cfx-alias-table`、`make check-isa-coverage`、`gen_isa_coverage.py --self-test`、`cfx_allocation.py --self-test`，并跑 L1 `make check`（若仍有既有基线红，逐行与分叉点基线比对归因，新增红必须修）。
4. 写运行期证据目录内 `run.sh`：默认段校验两门控+语义计数+差分范围；注入段至少对两投影各做一次篡改（改来源行号/翻一个层值）→ 对应门控红 → `cp`+md5 还原 → 回绿；主工作树执行拒绝 rc=2；变更集口径；证据脚本落证据目录内独立子目录临时文件。

## 验收标准

1. 两投影由生成器重生成，差分仅来源/证据行号，语义零变化。
2. `make check-cfx-aliases` / `make check-cfx-alias-table` / `make check-isa-coverage` / `--self-test` 均 rc=0；`make check` 绿或仅剩与本任务无关的既有基线红且逐行归因。
3. 证据脚本默认+注入可失败可达、还原回绿；主工作树拒绝 rc=2；完成区≤30 行、无运行期/宿主路径；第 1 轮自审写入任务书。

## 约束

- 允许改：`sdd/contracts/contract-cfx-aliases.md`、`toolchain/tools/llvm/llvm-isa-backend-matrix.tsv`、`toolchain/tools/llvm/llvm-isa-backend-matrix.md`、本任务书；不改 spec/生成器逻辑/其它组件实现；不升版本号；不 commit/push；临时目录按 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
