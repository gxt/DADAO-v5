# m24-infra-024: LLVM 剩余 ABI/代码生成修复合入后全链路重建与回归

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-llvm-005`（及 `m24-llvm-003`/`m24-llvm-004` 已合入；待 LLVM 链全部落地后一次重建）
**可并行分片**：否（共享安装根/构建产物与重建链）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-llvm-003`（帧指针函数 SP 之下保存 rb2 序言/尾声修复）已合入 master 并已 `replay_source.sh llvm-project`，共享源树已更新而共享安装根 clang/ld.lld 与下游产物仍为旧工具链构建；`m24-llvm-004`（LLVM 剩余审查）与 `m24-llvm-005`（128 位返回值配对与栈上 float 位置）还将继续修改 LLVM 代码生成/ABI。按 `sdd/process/Process-01` 与用户 2026-12-18 要求（LLVM ABI 修复合入后必须重编 musl/picolibc/BusyBox/内核再测，否则新旧目标文件混用），需在 LLVM 链（`m24-llvm-003`/`004`/`005`）全部合入后统一执行共享安装根与下游全链路重建/回归；不能只重放源树而保留旧安装根/旧目标文件。

## 目标 / 范围

1. 在 `m24-llvm-004`、`m24-llvm-005` 合入 master 后核 `replay_source.sh llvm-project` 已执行且 `--source-state llvm-project` E1 content=OK；执行 `make install-host JOBS=32` 刷新共享安装根（clang/llc/ld.lld/llvm-mc/builtins 等），核对 build-tree == install-root 的 build-id/md5 与工具版本绑定（记录真实值）。
2. 按 Process-01/上一轮 `m24-infra-020` 口径，用新 clang 重建所有受影响下游产物并核 stamp/新鲜度、无新旧对象混用：`make build-musl JOBS=32`、`make build-musl-shared JOBS=32`、`make build-picolibc JOBS=32`、`make build-busybox JOBS=32`、内核清空/干净重建 `linux-initramfs`→`linux-defconfig`→`linux-vmlinux`（或既有 `build-bootrom` 等必要静态产物）；核 `check-musl-freshness`/`check-builtins-freshness`/picolibc stamp/digest、`check_install_tools`。
3. 回归：ABI 复现程序（byval/byval2/align/vacx/vacx_ld、栈上 float/A 选 A、128 位多返回值配对等新修复代表）在新全链产物上 O0/O2 全 PASS；代表门控/冒烟（`check-lit`/picolibc/libc/llvm smoke、K5/K6、`check-modules` 或任务书预算最小代表集）真实命令/退出码/日志留存；确认 `m24-spec-007` 栈上 float A 与 `m24-llvm-005` 行为一致。
4. 文档/门控：更新必要任务/台账记录；跑 `check_knowledge-refs`/`check-dirs`/`check_manifests-guard`/`check_task_number_refs --check`/`check_milestone_residue --check`/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内 `run.sh`：默认+注入（如篡改 stamp/freshness 或旧产物检测必红→`cp`+md5 还原回绿）、主工作树拒绝 rc=2、变更集口径。
5. 完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书；口径不明写「待裁定」。

## 验收标准

1. 共享 LLVM 源/安装根已重放并更新（输入绑定 build-id/md5/版本记录），下游 musl 静态/共享、picolibc、BusyBox、内核 vmlinux/initramfs 均用新 clang 重建且有 stamp/新鲜度证据，无新旧目标文件混用。
2. 受影响 ABI/代表回归全 PASS（真实输出/退出码）；无共享回退/伪报；LLVM 链新修复（帧序、返回值配对、栈上 float 等）在重建产物上验证通过。
3. 证据脚本默认+注入 rc=0、主工作树拒绝 rc=2、门控 rc=0；完成区/审阅记录格式合规。

## 约束

- 本任务涉及主会话/共享安装/构建根写操作，按 `AGENTS.md §3` 写者互斥与 gate_lock 串行；不改 LLVM 补丁语义/不修新代码（回归发现缺陷另立任务或写待裁定）；不 commit/push（除主会话合并流程）；临时目录按 `AGENTS.md §8`；若某下游重建因磁盘/环境阻塞，记录精确日志与替代证据，不得伪报 PASS；证据脚本落运行期证据目录内 `run.sh`。

## 完成区

（待填写）

## 审阅记录

（待填写）
