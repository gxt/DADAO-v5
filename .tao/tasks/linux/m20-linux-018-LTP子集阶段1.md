# m20-linux-018: LTP 子集阶段 1（mm/fs/ipc/sched）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-testcases-053`（软依赖：其 3 轮 ltp 复测已证当前 14 例子集在 qemu Vast 上稳定 PASS，是阶段 1 扩张的基线结论；不依赖其运行期产物）
**可并行分片**：否（本地 QEMU 单机长跑，共享内核/initramfs/suite 镜像与 `.config`、LTP 组件 `.work/source/ltp` + `components/ltp/patches` 单写者写面；不占节点）
**预估**：6–8 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（QEMU system `-M kaiwu-vast`；`JOBS=48`（64×3/4，`free -g` 可用 108 GiB，<8 GiB 才降档并记次数）；长跑用后台 + 日志 + `*.EXIT`；不占节点）

## 用户裁定（2026-12-04）

> 全量 LTP 按上游 `runtest/<子集>` 分子集（66 个，约 4237 条；`syscalls` 1922、`mm` 93、`fs` 86、`sched` 20）。**分阶段推进测试，先做阶段 1**：`mm` + `fs` + `ipc` + `sched` 四个子集（约 200 条）。

## 背景

当前 LTP 子集 = `tests/unit/linux/suite/ltp/suite.yaml` 的 14 例（`m18-linux-006`），14 例全 PASS、`triage.yaml` 空；`m20-testcases-053` 已证其 3 轮稳定。本任务把 LTP 覆盖从 14 例手工子集扩张到 runtest 的四个**上游整子集**：`mm`（93 条）、`fs`（86 条）、`syscalls-ipc`（68 条，即用户说的 `ipc`）、`sched`（20 条），机械计数共 **267 条**（用户估「约 200」为量级，以 267 为准，见「待裁定」）。目标不是全绿，而是**真实跑完 + 分诊**：稳定 PASS 入 `suite.yaml`，其余按类登记，不改内核/测试语义。

## 范围

1. **候选生成**：从 `.work/source/ltp/runtest/{mm,fs,syscalls-ipc,sched}` 机械派生候选清单——处理 `-a/-v/-p` 等参数、同一 `prog` 的多 tag（`mmap21_01/02`）、helper 依赖（`mmap1/mmap2/mmstress`、`run_sched_cliserv.sh`/`sched_stress.sh` 等脚本、`growfiles` 的 `$TMPDIR`），去重并落一份「runtest 条目 → suite.yaml 字段（id/dir/prog/timeout）」映射；**不含 datafiles/`LTPROOT`/安装树依赖的优先**（有该依赖的在映射里标记为 `SUITE_ENV` 候选，不阻塞其余）。映射落 `tests/unit/linux/suite/ltp/candidates-stage1.yaml`（入库，供阶段 2+ 复用）。
2. **批量跑与分诊**：`run_suite.py --suite ltp --expect candidates-stage1.yaml --skip-checks`（或按子集分批镜像）在 qemu Vast 跑全部候选；每条给 `PASS/TCONF/FAIL/SKIP` 等 verdict 与归类；**TCONF 必须写原因**；非 PASS 按 triage 四类（`KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV`）分类 + 证据 + 复评条件。
3. **入子集**：稳定 PASS 写入 `tests/unit/linux/suite/ltp/suite.yaml`（带 `note` 依据）；不稳定/FAIL 不入，保留在候选清单与分诊记录。
4. **不改内核/测试语义**；不改 LTP 上游源码（如需适配，补丁走 `components/ltp/patches` 一文件一补丁并说明，`docs/Process-01`）。

## 接口规范

- 输入：`.work/source/ltp/runtest/{mm,fs,syscalls-ipc,sched}`；`tests/unit/linux/suite/ltp/suite.yaml`（14 例）+ `triage.yaml`（空）；构建器 `tools/linux/suite/build_ltp.py`、runner `tools/linux/suite/run_suite.py`、校验 `tests/unit/linux/suite/check_suite.py`。
- 输出：
  - `tests/unit/linux/suite/ltp/candidates-stage1.yaml`：候选清单（267 条映射 + 每条 verdict/排除原因，`note` 载参数处理/helper/datafiles 依赖与分诊依据）。
  - `tests/unit/linux/suite/ltp/suite.yaml`：只新增稳定 PASS 用例（`id`/`kind: ltp`/`dir`/`prog`/`timeout`/`expect: PASS`/`note`）。
  - `tests/unit/linux/suite/ltp/triage.yaml`：沿用现有机制，只服务**正式 suite.yaml 内**非 PASS 用例（阶段 1 只入 PASS，理应保持空；见「待裁定」）。
  - 运行期 `results.json`/`summary.txt`/逐启 console（落运行期证据目录）。
- 约束：不改 `components/linux/**`、`tests/**` 判据、`spec/`、`.tao/contracts/`、QEMU 模型；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）；独立 worktree（分支 `m20-linux-018`）；实现阶段不提交 git；还原一律 `cp`+md5。

## 验收标准

1. 阶段 1 四个子集在 qemu-system Vast 上真实跑完：贴 `summary.txt`/`results.json` 统计（总条数、PASS/TCONF/FAIL/SKIP 计数、退出码）。
2. `check_suite.py --suite ltp --latest` rc=0。
3. 扩张后 `suite.yaml` 条数与现场一致（`grep -c '^  - id:'` == 14 + 稳定 PASS 数）。
4. 每条非 PASS（无论是否入选）有分诊记录：TCONF 写原因、FAIL 按类登记（正式 suite.yaml 内 → `triage.yaml`；被排除候选 → `candidates-stage1.yaml`）。
5. 证据脚本固定名 `run.sh`（落运行期证据目录），含**复跑一次**（两轮 verdict 一致才判稳定 PASS）。
6. **不接 L2/L3**（用户口径：先跑通再评估）。
7. 体例：完成区 ≤30 行；日志 `<TASK-ID>-<purpose>.log`；不提交 git。

## 待裁定

1. **条数口径**：用户估「约 200」，机械计数 `mm`93 + `fs`86 + `syscalls-ipc`68 + `sched`20 = **267**；`ipc` 对应 runtest 目录 `syscalls-ipc`（无独立 `ipc` 子集）。本任务书按 267 候选全集推进，若口径有误请主会话转达。
2. **triage 语义**：现有 `check_suite.py` S3 只校验「正式 suite.yaml 内的非 PASS 有 triage 行，且无过期行」（PASS 不得留台账）。故「被排除候选（FAIL/不稳定）的分诊」落 `candidates-stage1.yaml`（复用 triage 四类语义），正式 `triage.yaml` 保持只服务 suite.yaml 内非 PASS——阶段 1 目标下应为空。若用户希望被排除候选也进正式 `triage.yaml`，需先调整 S3 判据，本任务按「不调整判据」默认解读执行。
3. **候选清单落点**：`tests/unit/linux/suite/ltp/candidates-stage1.yaml` 为架构师选定落点（与 suite.yaml/triage.yaml 同域、供阶段 2+ 复用）；如改为运行期目录，请主会话转达。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（按轮次追加）
