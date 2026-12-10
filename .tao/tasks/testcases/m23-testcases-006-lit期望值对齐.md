# m23-testcases-006: lit MC 期望值跟随 DADAO 机器名与 cfx_blk 别名

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-llvm-001`（readobj 打印 `DADAO`）、`m23-spec-002`/cfx_blk 别名表（`cfx33 → cfx_blk`）
**可并行分片**：否（4 个用例同一目录）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`make check-lit` 在 master（`m23-llvm-002` 合入后）有 **4 个稳定的 MC 失败**，均为**期望值过期**、非实现回归：

- `tests/unit/llvm/lit/MC/DADAO/rela.s`：`HDR: Machine: 0xDA0` → 实际 `Machine: DADAO (0xDA0)`（`m23-llvm-001` 给 `EM_DADAO` 加了显式名）。
- `tests/unit/llvm/lit/MC/DADAO/e_flags.s`：`CHECK: Machine: 0xDA0` → 同上。
- `tests/unit/llvm/lit/MC/DADAO/cfx-codes.s`：`trap cfx33` → 实际 `trap cfx_blk`（cfxha 33 已有别名）。
- `tests/unit/llvm/lit/MC/DADAO/cfx2-escape-frame.s`：`escape cfx33` → 实际 `escape cfx_blk`。

现场证据：`make check-lit` = 190 passed / 4 failed；`llvm-readobj -h` 实测 `Machine: DADAO (0xDA0)`；`llvm-objdump` 对 `7f 84 00 00` 实测 `trap cfx_blk`、`7e 84 00 00` 实测 `escape cfx_blk`。

## 目标

1. 更新上述 4 个用例的期望字符串（及紧随注释里的「reserved/无别名」措辞），使它们反映**当前已定口径**：`EM_DADAO` 显示名 `DADAO`、cfxha 33 = `cfx_blk`。
2. 不改任何实现/补丁/门控；不改其它用例的语义。
3. 确认没有其它同类过期期望：全仓 grep `Machine: 0xDA0` 与 `cfx33`（`tests/` 内），逐条判定是否同批修正或说明保留理由。

## 验收标准（逐条贴真实 rc/输出）

1. 修复前：`make check-lit` 4 FAIL（贴失败名）；修复后 `make check-lit` **0 FAIL**（`Passed` 计数 = 总数），rc=0。
2. `git diff` 仅 4 个 `.s` 文件（+注释），无实现/门控改动。
3. 反证：把某一处期望改回旧值 ⇒ 对应用例红；`cp`+md5 还原后回绿。
4. `check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
5. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `tests/unit/llvm/lit/MC/DADAO/{rela.s,e_flags.s,cfx-codes.s,cfx2-escape-frame.s}` 与本任务书；不改 `components/`、`userland/`、内核/QEMU/gem5/spec/契约。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-testcases-006/`。

## 完成区

**测试结果**：修复前 `make check-lit` rc=2，190 passed / 4 failed（cfx-codes.s、cfx2-escape-frame.s、e_flags.s、rela.s）；修复后 rc=0，`Passed: 194 (100.00%)`、无 `Failed` 行。运行期证据目录内 `run.sh` rc=0（默认段 / 注入段 / 还原段独立 phase 目录，全部 PASS）。
**修改文件**：`tests/unit/llvm/lit/MC/DADAO/{rela.s,e_flags.s,cfx-codes.s,cfx2-escape-frame.s}` 及本任务书（只改期望串 + 紧邻注释，未动输入行）。运行期证据脚本在证据目录（不入库）。
**验收结果**：
- 改后 lit 输出：`Total Discovered Tests: 194` / `Passed: 194 (100.00%)` / 无 `Failed:` 行。
- 反证：把 `rela.s` 的 `Machine: DADAO (0xDA0)` 改回 `Machine: 0xDA0` ⇒ 该用例 `FAILED` rc=1；`cp` 备份还原、md5 对账一致后单测 `PASS` rc=0。
- `check-tests-index` / `check-tasks` / `check-knowledge-refs` / `check-dirs` 均 rc=0。
- 证据脚本主工作树守卫：在主工作树执行 ⇒ rc=2 拒跑。
**新发现/坑**：全仓 tests/ 内 `Machine: 0xDA0` / `cfx33` 逐条判定——`rela.s`、`e_flags.s` 为过期期望（已改）；`cfx-codes.s`、`cfx2-escape-frame.s` 仅输入行与期望已改；`tests/unit/linux/check_toolchain.py`（数值说明）、`tests/unit/userland/check_userland.py`（`ELF_MACHINE_DADAO = 0xDA0` 常量）为正确数值口径、保留；`tests/ee-vast/hmon_k0_vast.S` 与 `tests/data/cfx/README.md` 已是 `cfx_blk` 口径、保留。
**遗留问题**：无。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 期望串须精确匹配 readobj/objdump 现状 | ✅已修 | 4 文件期望改为 `DADAO (0xDA0)` / `cfx_blk` | check-lit 194/194 rc=0 |
| 输入行 `trap/escape cfx33` 是否也应改 | ❌不修 | 保留数字形输入，仍验证「数字形与别名等价」 | ASM/OBJ 期望已为 `cfx_blk`，用例绿 |
| 注释里「33/34 reserved/无别名」措辞过期 | ✅已修 | cfx-codes.s 三处、cfx2 一处注释改为 cfxha 33 = cfx_blk | check-lit 绿 |
| 反证须可失败 | ✅已修 | 注入旧值⇒红、cp+md5 还原⇒绿 | 运行期证据脚本 A4 段 |
| 证据脚本须拒主工作树 | ✅已修 | cwd 推 ROOT + 主工作树守卫 | 主工作树执行 rc=2 |

#### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，仓库根）**
- `make check-lit` → **rc=0**：`Total Discovered Tests: 194` / `Passed: 194 (100.00%)`，无 `Failed:` 行；4 目标用例均 `PASS`。
- 修复前对照（4 个 `.s` 换回 master 版本后重跑）→ **rc=2**：`Passed: 190 (97.94%)`、`Failed: 4 (2.06%)`，失败名 = `cfx-codes.s` / `cfx2-escape-frame.s` / `rela.s` / `e_flags.s`；`cp`+md5 还原后回绿（rc=0、194/194、4 文件 md5 全 OK）。
- 独立注入①（`rela.s` 期望改回 `Machine: 0xDA0`）→ **rc=2**、`FAIL: DADAO-MC :: rela.s`、`Passed: 193 / Failed: 1`；`cp`+md5 还原（本人执行）→ rc=0、194/194。
- 独立注入②（`cfx-codes.s` 期望改回 `trap cfx33, 0`）→ **rc=2**、`FAIL: DADAO-MC :: cfx-codes.s`、`Passed: 193 / Failed: 1`；`cp`+md5 还原 → rc=0、194/194。
- 门控：`check-tests-index` **rc=0**（517 条 PASS）；`check-tasks` **rc=0**（①漏收尾 1 = 本任务，报告型不阻断）；`check-knowledge-refs` **rc=0**（悬空 0）；`check-dirs` **rc=0**（PASS）。
- 实测口径（独立执行，非采信）：`llvm-readobj -h` ⇒ `Machine: DADAO (0xDA0)`；`llvm-objdump -d` 对 `7f 84 00 00` ⇒ `trap cfx_blk, 0`、对 `7e 84 00 00` ⇒ `escape cfx_blk`。

**约束核验**
- 变更集 = 未提交（空）∪ `$BASE..HEAD`：仅 4 个 `.s` + 本任务书；无 `components/`、`Makefile`/门控、`manifests/` 改动。
- 4 个 `.s` 只改期望串与紧邻注释；输入行 `trap cfx33, 0`、`escape cfx33` 原样保留数字形 33。
- 全仓 `tests/` 内 `Machine: 0xDA0` 残留 **0**；`cfx33` 仅存于输入行与两处无关注释。
- 未 commit / 未 push；`git status --porcelain -uall` 为空；注入前后 md5 对账一致。完成区 13 行（≤30）。

**判决：Accepted**（上述命令与输出均为本人重跑，与完成区声明逐条一致；无越界改动）。
**finding（非阻断）**：任务书「约束」行的临时目录写法为 architect 建册原文遗留，engineer 未改动。

#### 提交审计（architect）
- 档位：WIP（任务状态「待验收」，reviewer 未验收）
- commit：`b1132849f`（WIP: m23-testcases-006 lit MC 期望值对齐；5 files，+27/-16）
- 文件集对账：完成区「修改文件」5 项（任务书 + 4 个 .s）与 `git status -uall` 逐项一致，无漏提/多提/越界。
- 门控抽核：`make check-lit` rc=0（Passed 194/194、无 Failed）；`check-tests-index`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 rc=0。
- diff 性质：仅期望串（`Machine: DADAO (0xDA0)`、`cfx33→cfx_blk`）+ 紧邻注释；输入行保留数字形 33（等价性验证仍在）；无实现/补丁/门控/manifest 改动。
