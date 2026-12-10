# m23-testcases-006: lit MC 期望值跟随 DADAO 机器名与 cfx_blk 别名

**模块**：testcases
**项目里程碑**：M23
**依赖**：`m23-llvm-001`（readobj 打印 `DADAO`）、`m23-spec-002`/cfx_blk 别名表（`cfx33 → cfx_blk`）
**可并行分片**：否（4 个用例同一目录）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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
