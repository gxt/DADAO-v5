# m24-infra-020: LLVM ABI 修复合入后全链路重建与回归

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-llvm-002`（LLVM 代码生成/ABI 修复）
**可并行分片**：否（共享安装根/构建产物与重建链）
**预估**：2–4 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-12-18 指出：`m24-llvm-002 修复聚合传参与栈对齐及 va_arg 复合类型` 会改变编译结果；合入后必须重编 musl、picolibc、BusyBox 和内核再测，否则新旧目标文件混用，结果不可信。LLVM 补丁改动后按 `sdd/process/Process-01` 还要 `replay_source.sh llvm-project` → 重编 `build-mc`/`lld` → `install-host`，再让所有 clang 产物的下游组件在干净/失效构建下重建并回归。

## 目标 / 范围

1. 在 `m24-llvm-002` 合入 master 后，主会话执行共享 LLVM 补丁集重放与安装更新：`sdd/flow/replay_source.sh llvm-project` → `make install-host`（确保 clang/llc/ld.lld/llvm-mc 等安装根全部来自新 ABI 修复且 `--source-state` E1/`check-patch-tree` 0 problem；记录版本/输入绑定）。
2. 识别并重建所有受 LLVM codegen 变更影响的产物与缓存：至少 `make build-musl`、`make build-musl-shared`（如适用）、`make build-picolibc`、`make build-busybox`、内核 `make linux-defconfig`/`linux-vmlinux`（或 `kernel/tools/linux/boot_busybox.py --build`）、initramfs/相关静态测试产物；检查构建树 stamp/源 stamp/`check-musl-freshness`、`check-builtins-freshness` 等确保无新旧目标文件混用；清理或重建任何旧 clang 生成的目标文件（按各组件重建规则，不只依赖时间戳）。
3. 重建后回归：至少运行受影响代表门控/冒烟（LibC/LLVM-ts smoke、picolibc smoke、busybox/K6 启动、内核 K5/K6 相关、QEMU user/gem5 代表、相关 L1/L2 门控或按主会话预算最小代表集；记录真实命令/退出码/日志），验证 ABI 修复（byval/align/vacx 等复现程序）在新全链路产物上仍 PASS，且无旧对象污染。
4. 文档/门控：更新受影响任务/知识记录（如合并流程需记录），通过 `check-knowledge-refs`/`check-dirs`/`check-manifests-guard`/任务号/残留/`make check`（既有基线红逐行归因）；证据脚本落运行期证据目录内的 `run.sh`：默认+注入（如旧产物检测/篡改构建 stamp 使其红）→还原→回绿，主工作树拒绝 rc=2，变更集口径正确。

## 验收标准

1. 共享 LLVM 源/安装根已重放并更新，所有声明下游（musl 静态/共享、picolibc、BusyBox、内核 vmlinux/initramfs 及必要静态测试产物）均用新 clang 重建且有 stamp/新鲜度证据，无新旧目标文件混用。
2. 受影响代表回归与 ABI 复现程序全 PASS（真实输出/退出码）；无共享回退/伪报。
3. 门控 rc=0；证据可复跑、注入红→还原→回绿；完成区 ≤30 行、无运行期/宿主路径；`**状态**` 改 `待验收`；第 1 轮 engineer 自审写入任务书。

## 约束

- 本任务涉及主会话共享安装/构建根写操作，按 `AGENTS.md` §3 写者互斥与门控串行执行；不改 LLVM 补丁语义/不修新代码（若回归发现缺陷另立任务）；不 commit/push（除主会话合并流程）；临时目录按 `AGENTS.md` §8。
- 若某下游重建因磁盘/环境阻塞，记录精确日志并给出替代证据，不得伪报 PASS。

## 完成区

（待填写）

## 审阅记录

（待填写）
