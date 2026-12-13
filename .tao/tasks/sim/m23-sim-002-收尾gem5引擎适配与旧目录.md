# m23-sim-002: 收尾：gem5 SE 引擎适配迁入 `sim/` + 清空旧 `tools/{qemu,gem5}`

**模块**：sim
**项目里程碑**：M23
**依赖**：`m23-sim-001`（目录级迁移）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`m23-sim-001` 按目录迁走了 `tools/qemu`、`tools/gem5` 的**全部 tracked 脚本**（12 + 24 个，旧目录已 0 tracked 文件）；但 gem5 的**引擎适配层** `tools/testcases/lib/gem5_se_engine.py` 位于共享的 `tools/testcases/lib/`，不在迁移目录内，仍留在原处（9 个消费者：`tests/ee-user/*`、`sim/tools/gem5/compare_chipyard.py`、`userland/tests/check_userland.py` 等）。chipyard 的对称文件 `chipyard_engine.py` 已在 `m23-hdl-001` 计划迁入 `hdl/`。

另：`tools/qemu/`、`tools/gem5/` 现只剩 gitignored 的 `__pycache__`（`git status --ignored` 为 `!!`），应删除空目录。

`tools/testcases/parity/**`（qemu/gem5/chipyard 三平台对拍）**不迁**：它是跨引擎套件，不属单一引擎。

## 目标

1. `git mv tools/testcases/lib/gem5_se_engine.py sim/tools/gem5/gem5_se_engine.py`（保留模块名，减少 import 改动）。
2. 更新 9 个消费者：`tests/ee-user/{run_gem5se_baseline_user,run_libc_test_user,run_ansibench_user,run_llvm_ts_user,run_embench_user,gem5se_sample_insts_user,run_gem5se_ratio_user}.py`、`sim/tools/gem5/compare_chipyard.py`、`userland/tests/check_userland.py`（含 `gem5se_sample_insts_user.py` 里 `ENGINE_MODULE` 的逐段路径，以及各脚本的 `sys.path.insert` 目标）。
3. 删除空目录 `tools/qemu/`、`tools/gem5/`（只含 `__pycache__`；删除前 `git ls-files` 应为 0）。
4. 不改引擎行为、不改判据。

## 验收标准（逐条贴真实 rc/输出）

1. `git ls-files tools/qemu tools/gem5` = 0；两目录不存在；`git diff -M --summary <BASE>` 显示该文件为 rename。
2. `grep -rn "tools/testcases/lib/gem5_se_engine\|tools/testcases.*gem5_se_engine.py"`（活文件）0 命中。
3. 消费者可运行：`python3 tests/ee-user/run_libc_test_user.py --help`、`run_embench_user.py --help`、`run_llvm_ts_user.py --help`、`userland/tests/check_userland.py --help` 均 rc=0；`make check-userland` PASS=104 FAIL=0 SKIP=1。
4. gem5 SE 实跑抽验 1 例（如 `run_embench_user.py --engine gem5 ...` 或对应 smoke），rc=0。
5. `check-comment-refs`/`check-dirs`/`check-tests-index`/`check-tasks`/`check-knowledge-refs` rc=0；`check-patch-tree` 的 chipyard 红若仍是他会话在途，记录 KNOWN-RED。
6. 注入：把某消费者指回旧路径 ⇒ 对应命令失败；`cp`+md5 还原回绿。
7. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改上述文件 + 本任务书；不改引擎逻辑/补丁、不改 `spec/`/`.tao/contracts/`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-sim-002/`。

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
