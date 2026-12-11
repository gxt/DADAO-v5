# m23-llvm-007: 重新生成 ISA 覆盖矩阵证据行（m23-llvm-006 后）

**模块**：llvm
**项目里程碑**：M23
**依赖**：`m23-llvm-006`（`DADAOISelDAGToDAG.cpp.patch` 行号位移）
**可并行分片**：否（生成物单点）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-llvm-006` 修改了 `components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelDAGToDAG.cpp.patch`（新增 PIC 分支），补丁内物理行号整体后移。`tools/llvm/llvm-isa-backend-matrix.{md,tsv}` 里记录的是**补丁物理行号**（如 `isel-cpp:DADAOISelDAGToDAG.cpp.patch:861:br_nz_rb`），未同步导致 L1 `check-isa-coverage` 失败：

```
-| `br.nz_riii_rb` | ... | isel-cpp:DADAOISelDAGToDAG.cpp.patch:861:br_nz_rb |
+| `br.nz_riii_rb` | ... | isel-cpp:DADAOISelDAGToDAG.cpp.patch:883:br_nz_rb |
gen_isa_coverage --check: FAIL（2 项）
make[1]: *** [Makefile:2279: check-isa-coverage] Error 1
```

## 目标

1. 在任务 worktree 内运行生成器重新派生矩阵（`python3 tools/llvm/gen_isa_coverage.py`，默认写 `tools/llvm/llvm-isa-backend-matrix.{tsv,md}`），确认 `python3 tools/llvm/gen_isa_coverage.py --check` rc=0。
2. 逐条核对 diff：应只有因行号位移产生的**证据行号**变化（如 861→883、860→882 等），不得有层取值（accept/reject、yes/no）或记录增删的语义变化；若出现语义变化 ⇒ 停下报告。
3. 提交生成物（md + tsv），不改补丁/不改脚本/不改 `contracts/opcodes.yaml`。

## 验收标准（逐条贴真实 rc/输出）

1. `gen_isa_coverage.py --check` rc=0，输出 `PASS`（贴“真源记录 263；第①层 …；第②层 …；证据行复核 …”整行）。
2. `git diff --stat` 仅 2 个生成物；`git diff` 逐条列出变化行，确认只有行号且新旧行号与补丁实际行对应（可 `sed -n '<new>p'` 抽验 2 条）。
3. `check-isa-coverage`（`make check-isa-coverage`）rc=0。
4. `check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tools/llvm/llvm-isa-backend-matrix.{tsv,md}` 与本任务书；不改 `components/`、`contracts/`、脚本。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-llvm-007/`。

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
