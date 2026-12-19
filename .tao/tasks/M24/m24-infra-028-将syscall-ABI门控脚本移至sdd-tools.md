# m24-infra-028: 将 syscall ABI 门控脚本移至 sdd/tools

**模块**：infra
**项目里程碑**：M24
**依赖**：无
**可并行分片**：否（单脚本移动+引用更新）
**预估**：30 min
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户裁定（2026-12-19）：
1. `sim/tools/qemu/check_syscall_abi.py` 是跨组件 syscall ABI 漂移门控（L1 `make check-syscall-abi`），检查 musl/QEMU/gem5/内核五载体参数银行表与内核宽度常量，不属于 QEMU 组件工具，应移动到 `sdd/tools/check_syscall_abi.py`。
2. `m24-qemu-005` #66「缺 live Linux 源且补丁也缺」的退出语义保持现状 **rc=2**（清晰报错、不裸 Traceback）；`discussing.md` 中该待裁项按裁定移除（本任务书留裁定记录）。

移动注意：脚本以 `Path(__file__).resolve().parents[N]` 计算仓库根（原 `sim/tools/qemu/` 为 `parents[3]`，移到 `sdd/tools/` 后应为 `parents[2]`）；测试 `sim/tests/unit/qemu/check_syscall_abi_missing.py` 构建临时仓库根时把脚本复制到旧路径，必须同步改为新路径，否则临时根解析错位。

## 目标 / 范围

1. 移动 `sim/tools/qemu/check_syscall_abi.py` → `sdd/tools/check_syscall_abi.py`（删除旧文件；保持检查语义/输出/退出码零变化：live→patch→双缺 rc=2，三条路径不变）；只修正脚本内仓库根 `parents` 层级，不改检查逻辑/文案。
2. 更新活引用（不得改写历史归档/已合并任务书）：
   - `Makefile` 的 `check-syscall-abi` 目标指向 `sdd/tools/check_syscall_abi.py`；
   - `sim/tests/unit/qemu/check_syscall_abi_missing.py` 的 `SCRIPT` 与临时根复制/执行路径改为 `sdd/tools/check_syscall_abi.py`（保留三例行为：补丁退路 rc=0、双缺 rc=2）；
   - `sdd/process/Process-07-门控分层规范.md` 中该门控的脚本路径/行号引用更新；
   - `kernel/tests/unit/linux/k5_syscall_probe.py` 文档字符串中的脚本路径引用更新（仅注释文字，不改逻辑）；
   - 扫描全仓确认无其它当前活引用（`.tao/archive/**`、已合并任务书、`sim/qemu/changelog.md` 历史条目等历史文本不改写，并在完成区说明）。
3. 验证：
   - 新旧路径：旧 `sim/tools/qemu/check_syscall_abi.py` 已不存在；
   - `python3 sdd/tools/check_syscall_abi.py` 从仓库根与从其它 cwd 均 rc=0（86/86 或现计数）；
   - `make check-syscall-abi` rc=0；
   - `python3 sim/tests/unit/qemu/check_syscall_abi_missing.py` rc=0（双例 PASS）；
   - 证据脚本落运行期证据目录内 `run.sh`（默认+注入：如篡改 `sdd/tools/check_syscall_abi.py` 或 Makefile 路径→门控红→`cp`+md5 还原回绿；主工作树拒绝 rc=2；变更集口径）；
   - 门控：`check_knowledge_refs`/`check_dirs`/`check_manifests_guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`check-index-blobs`/`make check`（既有基线红逐行归因）。
4. 完成区≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮自审写入任务书；不 commit/push；临时目录 `AGENTS.md §8`；日志命名规则；注释遵循 `AGENTS.md §9`。

## 验收标准

1. 脚本位于 `sdd/tools/check_syscall_abi.py`，旧路径删除；从仓库根和外部 cwd 执行均通过；`make check-syscall-abi` 与测试脚本 rc=0；#66 双缺路径仍 rc=2。
2. 活引用全部更新且无残留断链；无 spec/contracts/组件实现/版本号变更；门控通过或既有基线红逐行归因；证据脚本默认+注入可达 FAIL、主工作树拒绝 rc=2、变更集仅声明文件。
3. 完成区/审阅记录格式合规。

## 约束

- 允许改：移动 `sim/tools/qemu/check_syscall_abi.py` → `sdd/tools/check_syscall_abi.py`、`Makefile`、`sim/tests/unit/qemu/check_syscall_abi_missing.py`、`sdd/process/Process-07-门控分层规范.md`、`kernel/tests/unit/linux/k5_syscall_probe.py`（仅路径字符串）、本任务书、`.tao/knowledge/discussing.md`（仅删除已裁定的 #66 项，由主会话派单时已处理）；不改组件补丁/spec/contracts/版本号；不 commit/push。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
