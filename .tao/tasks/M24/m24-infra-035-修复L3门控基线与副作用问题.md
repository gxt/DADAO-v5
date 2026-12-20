# m24-infra-035: 修复 L3 门控基线与 install-host 副作用问题

**模块**：infra
**项目里程碑**：M24
**依赖**：`m24-infra-034` L3 结果/分诊；`m24-infra-034` 先合入（共享源/节点当前状态）
**可并行分片**：否（共享 `tdd/tools/l3_run.py`、manifest/门控）
**预估**：2–4 h
**档位**：中改（≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`m24-infra-034` L3 `make check-full` 首次 rc=2：8 主机 preflight 报 `code tree tools None != controller None` / `DRIFT 8/8` / `REFUSED before dispatch`——根因 `tdd/tools/l3_run.py` 的 `CODE_PATHS = ("tdd", "tools", "Makefile")` 仍含 M23 已删除的根 `tools/`（当前根已无该目录）。加 `--allow-host-drift` 重跑（报告 `20261219T172731Z`）rc=1：8 主机 415 用例全绿 wall 857.7s，21 成员 19 绿；红项为 `unit/full`（check-lit 225/226 既有基线 `data-directive-unique-set.s`）、`tset/m6-integration`（ir-lli manifest 13 个未归类 CodeGen `.ll`）、以及 `balance_status=fail`（ratio 3.65>2.0，server207/208 单核较慢）。另 L3 触发 `install-host` 重装导致 clang ctime 改变、共享内核构建树变动，需重编 picolibc 与 `linux-defconfig`/`linux-vmlinux` 恢复（生产风险）。

## 目标 / 范围

1. 修复 `tdd/tools/l3_run.py`：
   - `CODE_PATHS` 移除已删除根 `tools/`，同步更新 self-test/预检（保留对真实代码树漂移的检测，不弱化 preflight）；根工具若在 subdir 下按现行真源路径处理。
   - 处理 `tset/m6-integration` 的 ir-lli manifest 13 个未归类 CodeGen `.ll`：按现行语料分类/清单真源补齐/归类（不弱化校验；若需更新 manifest/文档，明确落点并门控）。
   - 处理 `balance_status` ratio 3.65>2.0：核实 server207/208 单核计划权重/负载口径（是调度器/权重问题或基线阈值问题），在保持负载均衡语义前提下修正或按真实数据校正，须有证据与测试（不得简单放宽掩盖失衡）。
   - 消除/明确 L3 `install-host` 对共享 ctime/内核构建树的副作用：要么 L3 不重装共享安装根（使用隔离/只读方式），要么在 L3 后自动恢复/重编受影响下游；不能留下 freshness/内核构建树漂移；说明理由。
2. 验证：`tdd/tools/l3_run.py` self-test/单测；定向运行 L3 预检/模块成员（不必重跑完整 857s 除非已修复需验证；可先 `--allow-host-drift` 或目标成员抽测）；`make check` L1、L2 `check-modules`（确保无副作用）；freshness（picolibc/busybox/initramfs/kernel 标记/musl/builtins）后服务状态检查；证据脚本 `run.sh` 落运行期证据目录内（默认+注入≥2路：回退 CODE_PATHS/manifest/balance/副作用处理→检查 FAIL→`cp`+md5 还原回绿；主树拒绝 rc=2、变更集口径）；完成区≤30行、无运行期/宿主路径；第1轮自审写任务书；`**状态**`改`待验收`；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 验收标准

1. `make check-full` 默认预检无 `tools` 漂移/REFUSED；`tset/m6-integration` 13 `.ll` 归类正确；`balance_status` 按真实计划/权重通过或有据校正；`unit/full` 仅既有 check-lit 基线（或同口径）不再扩大；`install-host` 副作用不再遗留共享树/freshness 漂移。
2. 自测/门控/证据合规（默认+注入+主树拒绝 rc=2）；无越界/版本/spec/contracts改动；完成区/自审合规。

## 约束

- 允许改：本任务书、`tdd/tools/l3_run.py` 及必要相关工具/测试/manifest 文档、`toolchain/tests/unit/llvm/ir-lli/manifest.yaml`（若归类落点）、`Makefile`（如 L3 入口必要）运行期证据/日志；不改组件源码/补丁/spec/contracts/版本；不 commit/push；不物理硬件操作；临时目录按 `AGENTS.md §8`；日志命名规则；勿用 `git add -A`/`git checkout/restore/stash`。

## 待裁定

- 若 `unit/full` 的既有 check-lit 基线（`data-directive-unique-set.s`）需本任务修/归档或 balance 阈值需口径裁定，记录任务书待裁定不擅自放宽。

## 完成区

**测试结果**：待填。
**修改文件**：待填。
**验收结果**：待填。
**遗留问题**：待填。

## 审阅记录

（待填）
