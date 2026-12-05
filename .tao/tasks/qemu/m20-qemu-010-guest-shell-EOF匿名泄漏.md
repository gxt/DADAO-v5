# m20-qemu-010: guest shell EOF 触发的 QEMU 匿名内存泄漏（anon-rss 线性失控 → oom-killer）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-infra-039`（qemu 内存护栏，默认 16 GiB；本任务修**根因**，039 只做 runner 侧护栏兜底、不能替代根因修复）
**可并行分片**：否（qemu 单写者，定位+修复须在共享 `.work/source/qemu` 与 gate-locked 构建树上迭代；且第 4 点 runner 侧规避改的文件 `boot_busybox.py`/`run_suite.py`/`run_group.py` 与 `m20-infra-039` 同文件，共享文件一律串行）
**预估**：4–6 h
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（主控机共享 `.work/source/qemu` + 共享构建树；`make build-qemu` gate-locked、`JOBS=32`；泄漏复现与 5 min RSS 观测本地短启动完成，不派节点）

## 背景（2026-12-05 事故 + 已确证根因，全部有实测数据）

2026-12-05 10:49，一个 `qemu-system-dadao` 进程 anon-rss 从 29 GiB 涨到 **114.7 GiB**（页表 241 MB），触发宿主 `ALL CPUs/TCG invoked oom-killer`，宿主 12:23 日志中断、12:38 重启。

`m20-infra-039` reviewer **独立复现**：**`stdin=/dev/null` + guest shell 收到 EOF 空转** ⇒ QEMU 宿主侧匿名内存**线性 ~105–125 MB/s**：
- 15 s 1.56 GB、60 s 7.0 GB、120 s 14.4 GB、165 s **19.2 GB**；
- 16 GiB 约 **137 s** 越过；外推 114 GiB ≈ **17 min**，与事故时间形态吻合。

**排除项**（均实测）：`stdout=/dev/null`（控制台 0 字节）同样增长 ⇒ 不是输出缓冲；`sleep` 对照组 20 s 稳定 79 MB；增量全是新增 **128 MB `rw-p` 匿名映射**，`RssAnon`/`Private_Dirty` 同步涨，guest RAM 仅 1 GiB ⇒ 不是 guest RAM lazy touch。

事故形态与复现一致指向：guest 在交互 shell 收到 EOF 后进入某种**异常/退出热路径**，QEMU 在该路径上**每次分配但不释放** 128 MB 匿名块（疑似 `g_malloc`/TCG TB 缓存/chardev/semihosting 之一），宿主侧匿名内存线性打满直至 oom-killer。`m20-infra-039` 的 16 GiB 护栏能兜底止血，但**根因在 QEMU 侧、必须本任务修复**。

## 目标

修掉 guest shell EOF 触发的 QEMU 宿主侧匿名内存泄漏根因：定位 128 MB 匿名块的分配来源与调用栈，在 QEMU DADAO 侧或通用路径修复，使同一场景 5 min RSS 平稳；runner 侧加 `stdin` 不空转的规避作为兜底（不替代根因）。

## 范围（逐条）

### 1. 复现脚本
`qemu-system-dadao` + `-chardev stdio` + `stdin=/dev/null` + K6 guest（`/init` → `exec /bin/sh`）空闲；周期性记录 RSS 曲线（`VmRSS`/`RssAnon`/`Private_Dirty`）与 `smaps` 的 **128 MB 匿名块**，固定到证据 `run.sh`。复现判据：RSS 线性 ~100 MB/s 增长、增量为新增 128 MB `rw-p` 匿名映射。

### 2. 定位
在泄漏发生时周期性抓 `/proc/<pid>/smaps`，确定 128 MB 块的来源——是 TCG TB 缓存、`qemu_ram_alloc`、chardev、semihosting，还是每次 guest 异常/退出路径的 `g_malloc`；用 `-d` 追踪或 gdb/watchpoint 辅助；产出**调用栈或代码位置**（补丁文件/函数/行）。定位结论写进完成区，不得停在「疑似」。

### 3. 修复（根因）
在 QEMU DADAO 侧（`components/qemu/patches/**` + `series`）或通用路径修；改后**同一场景 5 min RSS 平稳**（波动 <200 MB）。修复须最小改动，不"顺手优化"周围代码。

### 4. runner 侧规避（兜底，可并行）
`boot_busybox.py` / `run_suite.py` / `run_group.py` 不把 `stdin=/dev/null` 留给 guest 交互 shell（如用 `-serial null` 或保持 tty/pipe 打开）；作为兜底写进实现，但**不能替代根因修复**（根因修好后该规避仍保留为纵深防御）。注意：这些文件与 `m20-infra-039` 共享，需与其协调串行或折入，避免写冲突。

### 5. 验收
见「验收标准」。

### 6. 边界
不改 `spec/`、`.tao/contracts/`、任何版本号；qemu 组件补丁按 Process-01 导出（`private_source.sh` → `make_patch`，`--source-state` OK）+ `check-patch-tree` 0 problem。

## 接口规范

- **输入**：`components/qemu/patches/**`（疑点区域：`accel/tcg/`、`chardev/`、`semihosting/`、`system/`、`target/dadao/`）+ `components/qemu/series`；runner 侧 `tools/linux/boot_busybox.py`、`tools/linux/suite/run_suite.py`、`tools/testcases/run_group.py`。
- **输出**：新增/修改的 qemu 组件补丁（`components/qemu/patches/**` + `series`）；runner 侧 `stdin` 规避改动；运行期证据目录内 `run.sh`。
- **约束**：
  - 独立 worktree（分支 `m20-qemu-010`）；`.work`/`.dadao` 为主工作树软链（ISS-389）；worktree 缺 `.cache` 时先软链到主工作树。
  - qemu 单写者；补丁编辑走私有树 `private_source.sh qemu m20-qemu-010` → `make_patch` 导出（`--source-state` OK）；重建 `make build-qemu` gate-locked、`JOBS=32`；禁手工 `cp` 进制安装根；禁 `pkill -f`，按进程组收尾。
  - 第 4 点 runner 侧文件与 `m20-infra-039` 共享：写前核对 039 分支状态，同文件串行、避免并行写冲突；若 039 已改同一处，以 039 为准、本件只补 `stdin` 不空转的部分。
  - 不改 spec/契约/其它引擎/RTL，不改 gem5/linux/chipyard；不升任何版本号。
  - 证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、审阅记录每轮 ≤40 行、无具体运行期路径（`.work/**` 一律 FAIL）；日志命名 `<TASK-ID>-<purpose>.log`（如 `m20-qemu-010-leak-repro.log`）。
  - 不提交 git（engineer/reviewer 不提交；提交由 architect 收尾显式 staging）。

## 验收标准

1. **复现**：`stdin=/dev/null` + guest shell EOF 空转 ⇒ `run.sh` 记录 RSS 线性 ~100 MB/s 增长，`smaps` 现新增 128 MB `rw-p` 匿名映射；断言捕被检命令自身退出码（禁 `| tee` 吞码）。
2. **定位**：完成区给出 128 MB 块的**调用栈/代码位置**（补丁文件+函数+行），经独立复核可复现，非猜测。
3. **修复**：改后同一场景 **5 min RSS 平稳**（波动 <200 MB）；贴 RSS 曲线作证（不靠断言放水）。
4. **runner 规避（兜底）**：`boot_busybox.py`/`run_suite.py`/`run_group.py` 不再把 `stdin=/dev/null` 留给 guest 交互 shell；注入（回退规避）⇒ guest 空转、修复后根因已消失 ⇒ RSS 仍平稳（证明根因修好、非仅靠规避）。
5. **注入（回退根因修复）⇒ 复现 105 MB/s 增长 ⇒ 红；`cp`+md5 还原 ⇒ 回绿**（两条断言均有可达 FAIL 路径）。
6. **门控不回归**：`make check-patch-tree` qemu 段 0 problem（全仓口径）；`make check-qemu-forms`、`python3 tools/qemu/check_qemu_trans.py --strict`、`make check-arch-smoke`、`make check-linux-k6` 不回归（KNOW-RED 须逐行与主树相同才可记）。
7. **护栏不触发**：正常泄漏场景修复后，`m20-infra-039` 的 16 GiB 护栏不被触发（RSS 远低于阈值）。

## 不做

- 不把 runner 侧规避当作根因修复的替代（根因修复是本任务硬要求）。
- 不改 `spec/`、`.tao/contracts/`；不升任何版本号。
- 不改 gem5/linux/chipyard/其它引擎/RTL。
- 不提交 git（提交由 architect 收尾）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

按轮次追加，每次返工新增一轮，避免多轮记录混杂。

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
