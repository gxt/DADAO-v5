# m24-testcases-018: 修复 tdd 工具与驱动复审问题

**模块**：testcases
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `tdd` 工具/驱动行为）
**预估**：3–5 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审发现 tdd 工具/驱动问题：

1. **[中高] #13、#42：中断 L2 时测试成员仍在跑、锁已释放**：`run_group.run` 异常退出时不清理子进程；L2 中断后成员仍运行。`tdd/tools/run_group.py`（异常/信号退出路径应 kill 整个子进程组并做 survivor 检查）。
2. **[中高] #14、#43：longrace 放行返回码 1**：`tdd/tools/longrace.py:910` 当成员写出全 PASS JSON 后异常退出（rc=1）仍整体判 PASS；成员 rc≠0 必须红/非 PASS，并保留产物/失败证据；补自测。
3. **[中] #15：测试驱动自己先退出时遗留模拟器不清理也不报告**：核查相关驱动/runner（含 `tdd/arch/run_arch.py` 及子驱动等），确保驱动退出/异常/被信号终止时模拟器进程树被回收并对遗留报错，不只依赖正常超时路径。
4. **[中] #42 `run_parity.py:141` 超时处理未改**：`tdd/tools/parity/run_parity.py` `subprocess.run(timeout=)` 仅杀载体，孙进程存活；改用 `run_group` 或进程组/树清理并在超时后校验无存活。
5. **[低] #59 `cache-model` 未传递**：`tdd/arch/{hart/check_hart.py,ptw/check_tlb.py,hmon/check_hmon.py,smon/check_smon.py,power/power_vast.py,umon/umon_fence.py}` 接受 `--cache-model` 但未传给模拟器，报告却显示已开启；统一透传或拒绝/准确报告，并验证实际命令行/报告一致。

## 目标 / 范围

1. 复现 1–4（按复审 POC 行为：异常退出/超时/rc=1/驱动先退出）和 5（桩命令记录实际参数验证 `--cache-model` 是否出现）；先写可达 FAIL 测试/自测。
2. 修复 `tdd/tools/run_group.py`、`run_parity.py`、`longrace.py` 及相关驱动（#15）的进程树清理与返回码判据；修复 6 个 arch 驱动 `--cache-model` 传递/报告。
3. 补/更新自测（`longrace.py --self-test`、相关 driver 自测或新增测试）并注入红→`cp`+md5 还原回绿（禁 git checkout/restore/stash）；对 L2 中断/超时/rc=1 做本地可复现测试，不破坏既有 L2/L3/longrace 口径（超时/预算/成员集合不改）。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace 运行（当前后台 longrace run1 正在跑，禁止杀/干扰；本任务只本地合成复现）。

## 验收标准

1. 异常/信号/超时/驱动提前退出均清理完整进程树并如实报 FAIL/遗留；longrace 成员 rc=1 不再被全 PASS JSON 掩盖；#59 六个驱动 `--cache-model` 行为与报告一致。
2. 新增自测/注入可达 FAIL 并还原回绿；既有 tdd 自测与 L1 门控不回归；证据脚本合规。

## 约束

- 允许改：`tdd/tools/**`、`tdd/arch/**`、必要测试/清单/任务书；不改组件补丁/spec/contracts；不升版本号；不 commit/push；不写共享源/构建/安装根；不改 longrace 超时/预算/成员集合。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
