# m24-infra-021: 修复 Makefile 路径戳记与写者告警问题

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（Makefile/writer_guard 共享文件）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

审查基线 `ea800173b` 清单剩余明确应修项（第 6/7 节）：

1. **#38**：QEMU 使用私有源码树时路径拼接错误（`Makefile:543` `$(CURDIR)/$(QEMU_SRC)/configure` 在 `QEMU_SRC` 为绝对路径时拼错）；用 `$(abspath ...)` 或等价处理。
2. **#39**：配置戳记不含源码路径，可能编旧树却报 PASS（`Makefile:454,458,535,543`；LLVM 局部复现、QEMU 推理）；把源码路径（及必要配置/输入）纳入 `.dadao-llvm-config`/`.dadao-qemu-config` 戳记，换源码树必重新配置/构建。
3. **#63**：冷树首次 `install-host` 失败（`Makefile:705` 的 `:=` 在解析期求值，导致未 build 的 clang resource 版本/路径为空或失败）；改为延迟求值/在目标内解析，确保冷树首次 `install-host` 成功并失败时清晰报错。
4. **#64**：写者告警恒出现（`Makefile:147,169`、`sdd/flow/writer_guard.py:230-279`）；修复告警条件，只在确有写者/冲突时打印，正常构建不刷恒真告警；不削弱写者守卫。

## 目标 / 范围

1. 逐项先写/跑能失败的测试/复现（Makefile 可用 `make -n`/隔离临时树测试变量展开与戳记；LLVM/QEMU 可用已有私有树局部复现/干跑；writer_guard 用 `--self-test`/`check_writer_guards.py` 加回归）。
2. 直接修改 `Makefile`、`sdd/flow/writer_guard.py`（必要时关联测试/脚本/本任务书）；不破坏 L1/L2 门控与写者互斥语义；不改 spec/contracts/组件补丁。
3. 验证：冷树首次 `install-host`（在隔离/模拟冷树或按可行最小测试）不再解析期失败；换源路径触发重配/戳记变化；QEMU 私有源路径正确；正常/并发写者告警条件正确；`check_writer_guards.py` 通过。
4. 可达 FAIL 注入（独立 phase；`cp`+md5 还原；禁 `git checkout/restore/stash`）：每项至少 1 路（共 ≥4 路）撤修复后测试/复现红，还原回绿。
5. 门控：`check-knowledge-refs`、`check-dirs`、`check-manifests-guard`、`check_task_number_refs.py --check`、`check_milestone_residue.py --check`、`check_writer_guards.py` 等；证据脚本落运行期证据目录内的 `run.sh`：默认+注入 rc=0、主工作树拒绝 rc=2、变更集 = 未提交 ∪ `$BASE..HEAD` 仅声明文件；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 允许改：`Makefile`、`sdd/flow/writer_guard.py` 及必要测试/本任务书；不改 spec/contracts/其它组件；不 commit/push；临时目录按 `AGENTS.md` §8；注释遵循 `AGENTS.md` §9。
- 注意其它在跑任务的构建/门控并发：测试用隔离临时目录，不干扰共享门控/进程；不按通用名杀进程。

## 完成区

（待填写）

## 审阅记录

（待填写）
