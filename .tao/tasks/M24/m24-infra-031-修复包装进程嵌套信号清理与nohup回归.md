# m24-infra-031: 修复包装进程嵌套信号清理与 nohup 回归

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（同改 `gate_lock.py`/`writer_guard.py`）
**预估**：1–2 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

2026-12-19 第二轮复审：

1. **[高] 取消构建后底层任务仍在写共享目录（#13 修复不完整，局部复现）**：`sdd/flow/gate_lock.py:72`、`sdd/flow/writer_guard.py:124` 两层均 `SIGNAL_GRACE = 2.0`。按 `install-host` 真实链路 gate_lock → writer_guard → 任务，任务忽略终止信号时向 gate_lock 发 TERM，外层返回 143 但内层来不及清理子会话，底层任务仍在写（3 次均现）。2 秒内能退出的任务不受影响。建议外层等待 > 内层，或强杀时按进程树清理；补两层嵌套自测。
2. **[中] `nohup make <被锁目标>` 失效（#13 回归，局部复现）**：包装覆盖了继承的 SIGHUP 忽略设置，断线后任务被杀。包装应保留父进程已有的 `SIG_IGN` 语义（尤其 SIGHUP），同时保留自测的转发/优雅退出语义。

## 目标 / 范围

1. 复现：构造 gate_lock → writer_guard → 子任务嵌套链（子任务忽略 TERM/INT 或延迟退出），向 gate_lock/外层发 TERM 验证底层任务是否仍写；构造 `nohup` 等价（忽略 SIGHUP）调用被锁目标，发 SIGHUP 验证任务存活。
2. 修复：调整两层信号 grace/嵌套清理顺序与进程树终止逻辑，确保外层返回前内层及其子会话已清理/被强杀回收；保留 SIG_IGN 继承语义；不弱化既有 `gate_lock.py`/`writer_guard.py` 的锁/写者 guard/自测语义。
3. 补/更新两层嵌套自测与 SIGHUP/SIG_IGN 自测（`gate_lock.py --self-test`/`writer_guard.py --self-test` 或对应自测入口），注入证明旧行为红→修复回绿；`check-writer-guards` 保持 PASS。
4. 证据脚本落运行期证据目录内 `run.sh`（默认+注入、主工作树拒绝 rc=2、变更集口径）；门控 `check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check_writer_guards`/`make check`（基线红逐行归因；勿用裸 flock 包 make）。
5. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释 §9；不干扰 longrace/其它任务。

## 验收标准

1. 两层嵌套下外层 TERM 后返回前底层任务不再写共享目录（实测）；`nohup` 等价场景 SIGHUP 不再杀被锁任务；既有自测/门控全绿。
2. 新增/更新自测可达 FAIL（旧逻辑红→修复绿）；证据脚本与门控合规；无越界/版本升。

## 约束

- 允许改：`sdd/flow/gate_lock.py`、`sdd/flow/writer_guard.py`、必要测试/文档/任务书；不改 Makefile/其它组件；不升版本号；不 commit/push；不写共享源/构建/安装根。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
