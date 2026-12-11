# m22-gem5-002: SE fork/exec 地址空间复制与 256 MiB 池

**模块**：gem5
**项目里程碑**：M22
**依赖**：无（与 `m22-gem5-001` 独立；基于 M21 gem5 SE 基线）
**可并行分片**：否（`se.py`/`mem_pool.cc`/`process.cc` 单写者）
**预估**：8–16 h（粗估）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 gem5 树）

## 背景（现状证据）

`configs/dadao/se.py --mem-size` 默认 `256MiB`；`src/sim/mem_pool.cc` 的 `MemPool::allocate` 在池尽时 `fatal`；gem5 `Process::clone` 对非 `CLONE_VM` 逐页 `replicatePage`。musl 在 RISC-V 上 `vfork()` = `syscall(SYS_clone, SIGCHLD, 0)`（无 `SYS_fork`）⇒ 整地址空间复制 + 同一池 ⇒ `functional/vfork` OOM。M20 changelog 已记「`CLONE_VM` 非线程 fork 仍复制地址空间」。实测：256MiB 时 91 s OOM；抬到 1GiB 后 OOM 消失但 4+ 分钟未跑完（需真修，不是只调默认值）。

## 范围

1. 先做根因测量：每进程实际驻留页、fork 复制量、execve 新旧映像峰值。
2. 再选实现：惰性/COW 页复制、或按进程分池 + execve 复用、或 fork 后共享只读页；不追求改 QEMU 语义。

## 接口规范

- 输入：`configs/dadao/se.py`（`--mem-size`）、`src/sim/mem_pool.cc`（`MemPool`）、`src/sim/process.cc`（`clone`/`replicatePage`）。
- 输出：fork/exec 内存模型修复 + 峰值实测。
- 约束：不改 `spec/`、`contracts/`；只改 `components/gem5/patches/**`。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. `functional/vfork`（含 `/bin/sh -c` 子例）在默认 256MiB 下 **pass**。
2. 内存峰值现场实测并写入任务书。
3. `fork`/`execve`/`wait4` 既有探针（`GEM5-025t` 59/59）**不回归**。
4. **注入**：关掉 COW/分池 ⇒ OOM 或断言 FAIL；`cp`+md5 还原 ⇒ 回绿。
5. 不改 `spec/`、`contracts/`；M21 SE 基线不回归。

## 约束

只改 `components/gem5/patches/**` + `components/gem5/series`/`changelog.md` + 本任务书；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：COW 页复制 vs 按进程分池 vs fork 后共享只读页——三者取舍以根因测量定，优先「最小改动 + 不回归 GEM5-025t」；实现后写清最终选型与理由。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待工程师填写）

#### 第 1 轮 reviewer 验收
（待审查者填写）
