# m20-integ-014: semihosting 标准句柄 handle2 → 宿主 stderr（裁定 B，ISS-m20-554）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-gem5-018`（gem5 semihosting 单写者串行；其按 A 实现的 handle1/2 同 console 需调 B）、`m20-integ-012`（契约 SEE/SBI 0.8.4 / Kaiwu 0.4.11 现行基线）
**可并行分片**：否（跨契约 + qemu/gem5 两引擎共用同一期望值与证据 `run.sh` 收口；RTL 只作基准不改）
**预估**：2–3 h
**档位**：中改（复核 ≤40 min；跨组件契约文本 + 2 引擎 sink 改动 + 三平台测试改造）
**状态**：待开始
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；三平台冒烟按需派节点）

## 背景（用户 2026-12-04 裁定 B，`ISS-m20-554`）

semihosting 标准句柄 1/2 的 sink 归属此前未在契约/规范中定义：RTL `WumingSemi init_gfiles()` 把 `SYS_WRITE(handle 2)` 落**宿主 stderr**；qemu/gem5 则把未打开 handle 1/2 都写 `--console-out`（同 `SYS_WRITEC`）。`contract-semihosting §3` 只定「写缓冲区到文件 / 返回未写字节数」、`spec/Kaiwu §5.3` 只定 ISTTY 的 isatty，均未规定 1/2 的 sink。`m20-gem5-018` 已按 A（1/2 同 console）实现 gem5，其探针以「console == expected（含 handle2）」为判据。

用户裁定 **B**：**handle 1 → console（stdout sink）、handle 2 → 宿主 stderr**。RTL 现行为即 B，**不改**；需改 qemu/gem5 的 handle2 走向、把口径写进契约，测试按「console 比 handle1、stderr 比 handle2」两路断言。落点即本任务。

## 范围

1. **契约 + 规范（版本号不升）**：
   - `contract-semihosting.md §3` 服务表下补一条口径：**未打开的标准句柄 `1` → console（stdout sink，同 `SYS_WRITEC`/`SYS_WRITE0`）；未打开的标准句柄 `2` → 宿主 stderr**；已打开句柄仍以打开者优先、行为不变。附录 B 变更记录补一条（标「版本不变（用户未认可升号）」）。
   - `spec/Kaiwu-测试机运行环境.md §5.3` 服务表下同步上述 sink 口径；文末「附录：版本与变更记录」补对应条目。
   - **版本号不升**：属 v5 内容注记（与同日 2026-12-04 cfx_hmon 收紧、2026-12-04 SEE/SBI 0.8.4 逐条同口径），不改 SEE/SBI 0.8.4、不改 Kaiwu 0.4.11、不改 `spec/.manifests.toml` 的 sha（仅 Kaiwu 册与 semihosting 契约内容变 → 若 `check-spec-drift`/`check-manifests-guard` 要求重算 sha 则重算，版本号仍不动）。
2. **qemu**：`semihosting/arm-compat-semi.c` 的 `common_semi_std_out()` 现对未打开 1/2 都路由到 `console_out_gf`。改为：未打开 **1** 仍走 `console_out_gf`（不变）；未打开 **2** 改写**宿主 stderr**（新路径，不占 `console_out_gf`）；已打开句柄行为不变（仍走 `semihost_sys_write`）。`SYS_WRITEC`/`SYS_WRITE0`/`SYS_ISTTY`/`SYS_CLOSE` 的句柄判定同步改口径（ISTTY 对未打开 1/2 的 isatty 语义不受 sink 归属影响，仅确认不回归）。
3. **gem5**：`src/arch/dadao/semihosting.cc` 的 `callDadaoWrite()` 现把未打开 1/2 整块写 `console`。改为：未打开 **1** 仍写 `console`（不变）；未打开 **2** 改写 `stderr`（`std::fwrite(..., stderr)` + `std::fflush(stderr)`，或 `std::cerr`）；已打开句柄仍走 `BaseSemihosting::callWrite`（不抢占 `SYS_OPEN` 后句柄）。返回口径不变（未写字节数 / 短写 `EIO`）。
4. **探针（证据 `run.sh`）**：分两路采集——**console/stdout 一路**、**stderr 一路**；期望分别比对：console 只比 handle1（+`SYS_WRITEC`/`SYS_WRITE0`），stderr 只比 handle2。`handle0` 仍丢弃（不出现在任一路）。同步把 `m20-gem5-018` 探针「console == expected（含 handle2）」的旧判据改为两路断言（其 `run.sh` 为运行期证据、不入库，本件在证据目录内重建/复用，不改已合入的 gem5-018 任务书）。
5. **关 issue**：`.tao/knowledge/issues-m20.yaml` 的 `ISS-m20-554`（`status: closed` / `closed_in: M20` / `resolved_by: m20-integ-014`）+ `check_issues.py --update` 重算 `manifests/issues-counts.lock.toml`。

## 验收

1. 三平台（qemu / gem5 / RTL）**handle1 内容一致**、**handle2 内容一致**，且 handle2 都在 **stderr 侧**、handle1 都在 **console 侧**；RTL 不改即基准（其 handle2 已落宿主 stderr）。贴真实逐字节/逐行对拍输出。
2. 注入（gem5 把未打开 handle2 改写回 console，或 qemu 把 handle2 路由回 `console_out_gf`）⇒ 红（stderr 侧缺失 handle2）；`cp`+md5 还原 ⇒ 绿（贴真实 rc）。
3. 门控 rc=0：`check-patch-tree`（私有树 **480 patches OK / 0 problem**）、`check-spec-drift`、`check-contract-spec-facts`、`check-arch-smoke`；`check-issues` rc=0。
4. 证据 = 运行期证据目录内固定名 `run.sh`（两路采集 → 注入 FAIL → `cp`+md5 还原 → 回绿并对账 md5）。

## 约束

跨组件（契约/spec 文本 + qemu/gem5 引擎）：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`）；独立 worktree（分支 `m20-integ-014`）、**不提交 git**（由 architect 收尾显式 staging 提交）；还原 `cp`+md5（还原后重建，避免假绿）；完成区 ≤30 行、审阅记录每轮 ≤40 行；无运行期路径；日志命名 `<TASK-ID>-<purpose>.log`；新 issue 号段由主会话派单指定（本次只关 `ISS-m20-554`）。

## 说明（边界）

1. **RTL 零改动**：RTL `WumingSemi init_gfiles()` 已是 handle2→stderr，本件仅以它作 oracle 基准，不改 chipyard。
2. **已打开句柄优先不变**：`SYS_OPEN(":tt")` 等打开后，句柄 1/2 若被 guest 实际打开，仍走打开者（文件/终端），sink 归属仅作用于**未打开**的 1/2；`SYS_OPEN` 首个句柄仍从 1 分配（不占号位口径不变）。
3. **版本号不升**：与 2026-12-04 同日两处裁定（cfx_hmon 收紧、SEE/SBI 0.8.4）同口径，均为「内容注记、版本不变（用户未认可升号）」，不升 0.8.4 / 0.4.11。
4. **`m20-gem5-018` 探针为运行期证据、不入库**：本件在证据目录内重建两路断言，不改已合入的 gem5-018 任务书正文；若主会话要求把两路断言固化为入库探针（`tools/testcases/arch/`），另行立任务，本件只做证据级两路断言。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
