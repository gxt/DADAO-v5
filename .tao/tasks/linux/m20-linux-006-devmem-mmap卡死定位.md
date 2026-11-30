# m20-linux-006: kselftest `mm-pfnmap` /dev/mem mmap 卡死定位

**模块**：linux
**项目里程碑**：M20
**依赖**：无（定位任务；上游事实见 `ISS-left-027`；`-d cpu` 写盘教训见归档 `m19-testcases-006`）
**可并行分片**：否（linux 组件写者 + 套件镜像跑批，单写者）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有 linux 源树 + `run_suite.py` 单例 + `-d cpu` 窗口）

## 背景（ISS-left-027 = mm-pfnmap SUITE_ENV/SKIP；用户 2026-11-30 裁定选 A：投入实现）

`tests/unit/linux/suite/triage.yaml:44-46` 记 `mm-pfnmap` `class: SUITE_ENV / verdict: SKIP`（`1..0 # SKIP Cannot open '/dev/mem'`）；`suite.yaml:38-42` `expect: SKIP`。台账证据原文：加 1:1 `/dev/mem` 节点后 guest 在用例 mmap 物理范围时**卡死**（无 console 进展、宿主 idle 超时）。本件只定位、不改行为。

已核事实（不重复查证）：

- 构建配置 `CONFIG_DEVMEM=y`、`CONFIG_PROC_PAGE_MONITOR=y`，**`CONFIG_DEVTMPFS` 未开** ⇒ `/dev` 非 devtmpfs，节点须 initramfs 静态 mknod（`tools/linux/suite/make_image.py` 的 `DEVICES` 只列 console/null/zero）。
- `arch/dadao/include/asm/io.h`：`ioremap(addr,size)` 恒等映射（`(void __iomem *)(addr)`，注释 VA==PA+2 TiB），`iounmap` 空实现；arch 内**无** `remap_pfn_range`/`vm_insert_pfn` 覆盖。
- 内核 `drivers/char/mem.c` `mmap_mem_prepare()`：`valid_mmap_phys_addr_range` → `private_mapping_ok` → `range_is_allowed` → `phys_mem_access_prot_allowed` → `mmap_action_remap_full(desc, pgoff)`。
- 测试 `tools/testing/selftests/mm/pfnmap.c`：从 `/proc/iomem` 取首条 `System RAM`，`start` 上对齐页、要求 `end > start + 2*PAGE`；`mmap(NULL, 2*PAGE, PROT_READ, MAP_SHARED, fd, start)`；随后 `check_vmflag_pfnmap()`（`/proc/self/maps` PROCMAP_QUERY 查 `pf` 标志）与 `force_read_pages()`。

## 目标（只交定位结论，不改任何实现、不删 SUITE_ENV 行）

二分到「内核侧（`mmap_mem_prepare`/remap/`pfn_valid`/procfs 标志查询）vs 用户侧（测试自身读写/信号处理）」，给出可复现最小命令、`-d cpu` 日志关键行、**候选根因排序**（每条附证据），并回答「下一件（007）要改什么」。

## 定位手段与约束

- 用 `-d cpu`（PC 钉死可判自陷环）；**`-D`/`dump` 必须带窗口限制**（`-D` 无 `--debug-start/--debug-end` 会写满盘——`check_pmem_rtl` 的 `-D` 窗口教训；power qemu 腿 `-d cpu` 曾超 128 MiB 基线红，见归档 `m19-testcases-006`）。逐次 dump 记字节数、留 `EXIT` trap 杀进程组。
- 最小复现：私有 linux 源树 + 临时在 suite 镜像 `DEVICES` 加 `dev/mem`（major 1 minor 1，chardev）或改 init 静态 mknod，单例跑 `mm-pfnmap`；若用 `run_suite.py --only mm-pfnmap` 留 rc/log。
- 观察面：console 进度、`/proc/self/maps` 的 `pf` 标志、QEMU monitor `info registers`、`-d cpu` 的 PC/异常序列、是否进用户态异步投递环（对照 `ISS-m20-003` 的帧/取消经验，仅作思路参照）。

## 验收（逐条贴真实 rc）

1. 复现卡死：加节点后单例 `mm-pfnmap` 卡死/超时（保留 rc + console + `-d cpu` 窗口日志，给日志字节数与 kill-after 证据）。
2. 根因证据链：明确指向「内核侧」或「用户侧」，含具体文件/函数/行为点（如 `mmap_action_remap_full` 未实际建立映射 vs `pfn_valid` 对 PA 窗口判假 vs `force_read_pages` 触发的地址/信号路径）；每条候选附证据、按可能性排序。
3. 给出 007 的**落点清单**（改什么文件/补丁、预期改法），不实现。
4. 证据 `run.sh`：含注入（加节点）/还原（去掉节点）对比；每条断言有可达 FAIL。
5. 范围对账：`git status -uall` 无 `components/**`/`tests/**`/`Makefile` 改动（仓内零改动；仅任务书 + 运行期产物）。

## 约束

独立 worktree（分支 = `m20-linux-006`）；不提交 git；不改实现、不删 `triage.yaml` SUITE_ENV 行、不改 `suite.yaml` expect；私有 linux 源树；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；**新发现只能用预留号段 `ISS-m20-080`–`ISS-m20-084`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
