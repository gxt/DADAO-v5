# m23-gem5-001: cfx 分配同步：gem5 生成物刷新（cfxha 33）

**模块**：gem5
**项目里程碑**：M23
**依赖**：`m23-spec-001`（已验证：`cfxha 33` 分配给 `cfx_blk`，SEE/SBI 0.8.5-rc）
**可并行分片**：否（单组件生成物）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`m23-spec-001` 合入后，共享树检查发现 gem5 的两个**生成物**仍按旧分配：

- `.work/source/gem5/src/arch/dadao/exec/cfx_alloc.inc`（由 `components/gem5/patches/src/arch/dadao/exec/cfx_alloc.inc.patch` 承载）：`kCfxAllocated[33] = false`，即 gem5 仍把 33 当 reserved ⇒ `trap`/`escape`/`cfx2rd`/`cfx2rc` 到 33 会走 ILLI，违反 `DADAO-12 §1`（33 已分配、按「未实现 cfx」处理）。
- `components/gem5/decode-assertions.tsv`（生成物）：同样落后于当前 `contracts/opcodes.yaml`。

`make check-gem5-decode` 当前报 `stale: .../cfx_alloc.inc` 与 `stale: components/gem5/decode-assertions.tsv`（该门控为 opt-in，不在 `make check`，但生成物必须与契约一致）。

## 目标

1. 用 `tools/gem5/gen_decode_table.py --source <gem5 源根>`（非 `--check`）从当前 `contracts/opcodes.yaml` 重新生成：`src/arch/dadao/decode/decode_table.inc`、`decode_assertions.inc`、`src/arch/dadao/exec/cfx_alloc.inc`、`components/gem5/decode-assertions.tsv`、`components/gem5/decode-negative.tsv`。
2. 用私有树 + `make_patch.py gem5 --source <私有树>` 重导出变更的 `cfx_alloc.inc.patch`（**禁手改 `.patch`**）；`series` 行数不变；其余生成物直接入库（非 patch 的 `components/gem5/*.tsv`）。
3. 私有 gem5 构建 rc=0，并跑一条 cfx 33 行为探针：`trap cfx33` / `escape cfx33` 应走「已分配未实现」路径（按 `DADAO-12` 与 `contract-see` 的未实现 cfx 语义，而非 reserved ILLI）；若现成探针不支持 33，新增最小探针并落 `tests/arch` 或 `tools/gem5`（按现有载体选择，不新建大套件）。
4. `components/gem5/changelog.md` 增一条（2026-12-09，`m23-gem5-001`）。

## 接口规范

- 输入：`contracts/opcodes.yaml`、`.tao/contracts/contract-cfx-aliases.md`、`tools/gem5/gen_decode_table.py`。
- 输出：刷新后的 gem5 生成物（含 patch 与非 patch 数据）、changelog、探针证据。
- 约束：不改 spec/契约；不改 qemu/chipyard/内核/userland；生成物只由生成器产出。

## 验收标准（逐条贴真实 rc/输出）

1. `tools/gem5/gen_decode_table.py --check --source <私有树>` rc=0（生成物与契约逐字节一致）。
2. `make check-gem5-decode` rc=0（264 行断言；stale 清零）。
3. `make check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` rc=0（gem5 段 0 problem，`series` 未变）。
4. `cfx_alloc.inc` 中 `kCfxAllocated[33] == true`，且 `[34] == false`（探针或静态断言，双侧 dump）。
5. cfx 33 行为探针 rc=0：33 按已分配未实现处理（与 reserved 34 的 ILLI 形成对照，贴两侧期望与实际）。
6. **可达 FAIL**：把 `cfx_alloc.inc` 的 33 位改回 false ⇒ `gen_decode_table.py --check` 红；`cp`+md5 还原后回绿。
7. `check-component-changelog` rc=0；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树构建（`private_source.sh gem5 m23-gem5-001`），不写共享 `.work/source`；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进。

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
