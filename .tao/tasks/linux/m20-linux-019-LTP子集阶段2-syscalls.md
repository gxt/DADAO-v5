# m20-linux-019: LTP 子集阶段 2（syscalls）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-018`（**并行**，不共享输出文件：阶段 1 写 `suite.yaml`/`triage.yaml`/`candidates-stage1.yaml`，本阶段只写 `candidates-stage2.yaml`/`suite-stage2.yaml`；但共享 `.work/source/ltp` + `components/ltp/patches` 单写者写面、共享内核/安装根，构建动作须与阶段 1 串行协调，跑批可并行）
**可并行分片**：是（按 syscall 族分批，节点 server207/208 并行跑；文件面不相交）
**预估**：1–2 天（用户 2026-12-04 裁定口径）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：主控机串行构建一次内核 + 分批 initramfs，节点（**server207/208 优先**，ics150–180 归阶段 1）`--skip-build` 并行跑；构建 `JOBS=32`、测试 `--jobs` 按节点核数 ×3/4（64 核⇒48、40 核⇒30）

## 用户裁定（2026-12-04）

> LTP 分三阶段推进，阶段 2 = **`syscalls` 子集（1922 条）**，可分族/分批；**与阶段 1（`linux-018`）并行**，但要**文件隔离**避免互踩。

## 背景

`syscalls` 是 LTP `runtest/` 最大子集（机械计数 **1922 条**，与阶段 1 背景一致），覆盖文件/内存/进程/信号/时钟等各 syscall 族。阶段 1（`mm`/`fs`/`syscalls-ipc`/`sched`，267 条）已把「候选清单派生 → `run_suite.py --expect` 跑批 → 分诊四类 → 稳定 PASS 入子集」的骨架跑通；本阶段把同一骨架复用到 `syscalls` 全量，先跑「核心面」约 500 条，再扩全量，并在节点并行。目标不是全绿，而是**真实跑完 + 分诊**：稳定 PASS 与其余按类登记，最终并表由**后续汇总任务**做，本阶段不动正式 `suite.yaml`/`triage.yaml`。

## 文件隔离（硬要求）

- **只写**：
  - `tests/unit/linux/suite/ltp/candidates-stage2.yaml`（候选清单 + 分诊，落点与 schema 对齐阶段 1 的 `candidates-stage1.yaml`）
  - `tests/unit/linux/suite/ltp/suite-stage2.yaml`（或等价分批定义，如 `suite-stage2-<族>.yaml`）
- **禁改**：`tests/unit/linux/suite/ltp/suite.yaml`、`tests/unit/linux/suite/ltp/triage.yaml`、`tests/unit/linux/suite/ltp/candidates-stage1.yaml`（阶段 1 正在写）。
- **共享面协调**：`.work/source/ltp` + `components/ltp/patches` 与阶段 1 同组件单写者；内核/安装根共享，构建动作串行、跑批并行；不引入第三份 suite 定义去覆盖正式 `suite.yaml`。
- 最终并表（把阶段 2 稳定 PASS 并入正式 `suite.yaml`/`triage.yaml`）由后续汇总任务做，本阶段**不碰**。

## 范围

1. **候选生成**：从 `.work/source/ltp/runtest/syscalls` 机械派生候选清单——处理 `-a/-v/-p` 等参数、同一 `prog` 的多 tag（`open01_02`）、helper 依赖（`resource_files`、`*.sh` 脚本）、datafiles/`LTPROOT`/安装树依赖（标 `SUITE_ENV` 候选，不阻塞其余）；去重并落 `candidates-stage2.yaml`（「runtest 条目 → suite 字段（id/dir/prog/timeout/族）」映射 + 每条 verdict/排除原因）。
2. **按族分批**：把候选按 syscall 族（文件/内存/进程/信号/时钟/其它）分组；每族一「批」，先筛**核心面约 500 条**（每族取代表，优先不依赖安装树/helper 在 PATH 的用例）跑通，再扩**全量 1922**。
3. **跑批与分诊**：主控机构建一次内核 + 各批 initramfs；节点 `--skip-build` 并行跑每批；每条给 `PASS/TCONF/FAIL/SKIP` 等 verdict 与归类；**TCONF 必须写原因**；非 PASS 按 triage 四类（`KERNEL_BUG`/`TEST_ADAPT`/`UNSUPPORTED`/`SUITE_ENV`）分类 + 证据 + 复评条件，写回 `candidates-stage2.yaml`。
4. **不改内核/测试语义**；不改 LTP 上游源码（如需适配，补丁走 `components/ltp/patches` 一文件一补丁并说明，`docs/Process-01`；注意该目录与阶段 1 共享，加补丁须先核阶段 1 是否已占用同名文件）。

## 接口规范

- 输入：`.work/source/ltp/runtest/syscalls`（1922 条）；`tests/unit/linux/suite/ltp/suite.yaml`（阶段 1 在读，只读参考 schema）；构建器 `tools/linux/suite/build_ltp.py`、runner `tools/linux/suite/run_suite.py`、校验 `tests/unit/linux/suite/check_suite.py`；节点工具 `tools/infra/remote.py`、`sync_node_artifacts.sh`、`sync_node_repo.sh`。
- 输出：
  - `tests/unit/linux/suite/ltp/candidates-stage2.yaml`：候选清单（1922 条映射，含「族」字段用于分批 + 每条 verdict/排除原因/分诊依据）。
  - `tests/unit/linux/suite/ltp/suite-stage2.yaml`（或等价分批定义）：每批的 suite 定义，供 `run_suite.py --expect` 使用。
  - 运行期 `results.json`/`summary.txt`/逐启 console（落运行期证据目录，节点回传经 `remote.py collect` 汇总）。
- 约束：只写上述 stage2 文件；禁改 `suite.yaml`/`triage.yaml`/`candidates-stage1.yaml`；不改 `components/linux/**`、`tests/**` 判据、`spec/`、`.tao/contracts/`、QEMU 模型；不改版本号；不套用 RISC-V/x86/ARM 经验（DADAO 页 64 KiB、大端）；独立 worktree（分支 `m20-linux-019`）；实现阶段不提交 git；还原一律 `cp`+md5。

## 验收标准

1. 每批在节点真实跑完并回传结果：贴 `summary.txt`/`results.json` 统计（候选数、PASS/TCONF/FAIL/SKIP 计数、退出码）。
2. `check_suite.py` 对本阶段定义 rc=0；若需扩展 checker 支持多 suite 定义，先按「待裁定 1」说明方案再动手。
3. `make check-patch-tree` 485/0（或仅 chipyard 2 条已知）。
4. `python3 tools/infra/check_issues.py` rc=0。
5. 证据脚本固定名 `run.sh`（落运行期证据目录），含**节点调度**（host 列表、批次→节点映射）与**汇总**（各批统计合并 + 全量 1922 的 verdict 分布）。
6. **不接 L2/L3**（用户口径：先跑通再评估）。
7. 体例：完成区 ≤30 行；日志 `<TASK-ID>-<purpose>.log`；不提交 git。

## 待裁定 / 说明

1. **checker 多 suite 定义（须先说明再动手）**：`suite_cases.SUITES` 只有 `kselftest`/`ltp`，`check_suite.py --suite` 的 `choices` 限此二；且 `suite_checks.run_checks` 里 triage 台账文件名硬编码为 `suite_path.parent / "triage.yaml"`——而本阶段**禁改** `ltp/triage.yaml`。故「check_suite.py 对本阶段定义 rc=0」须二选一：(a) 扩展 `SUITES` 加 `ltp-stage2` 并给 stage2 配独立 `triage-stage2.yaml`（改 `suite_cases.py`/`suite_checks.py` 支持非 `triage.yaml` 名，动共享代码）；(b) 不注册正式 suite，用 `run_suite.py --expect <stage2 def> --skip-checks` 跑，校验由 `run.sh` 内独立脚本按 `candidates-stage2.yaml` 逐条重算 verdict/分类一致性（不动共享 checker）。工程师开工时须先说明选择与理由，不得静默改共享 checker。
2. **节点 `--skip-build` 复用粒度（须先说明）**：`run_suite.py --skip-build` 只跳过「构建 LTP 二进制 + 造镜像」，仍会 `build_kernel`（把镜像 cpio 嵌进 vmlinux）。节点要复用主控机一次性构建的 vmlinux + 各批 cpio，需确认复用机制（copy 预构建 vmlinux + 批 cpio 后如何让 runner 认到，或扩展 runner 加 `--skip-kernel` 类开关）。开工前先说明节点侧复用方案。
3. **条数口径**：1922 = `runtest/syscalls` 机械条目数（含同一 `prog` 多 tag 与 helper）；「核心面约 500」为量级，以实际筛选为准。若口径有误请主会话转达。
4. **candidates-stage2 落点与 schema**：沿用阶段 1 `candidates-stage1.yaml` 的 schema（runtest 条目 → suite 字段映射 + verdict/分类），加「族」字段。若阶段 1 的 candidates 落点/schema 有变，本阶段跟随（文件隔离仍成立，只是 stage2 文件；但最终并表口径留给后续汇总任务）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（按轮次追加）
