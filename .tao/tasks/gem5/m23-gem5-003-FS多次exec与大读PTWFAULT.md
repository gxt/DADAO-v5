# m23-gem5-003: gem5 FS Vast 多次 exec / 大读 PTWFAULT（QEMU 无）

**模块**：gem5
**项目里程碑**：M23
**依赖**：`m23-gem5-002`（cfx_blk）、`m23-userland-003`（rootfs 启动）
**可并行分片**：否（gem5 单点）
**预估**：8–16 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`m23-userland-003` 在 gem5 FS Vast 启动 rootfs 时发现：连续多次 applet exec，或一次 2 MiB 读，会触发 **`PTWFAULT` / `MISSIGP`**；同镜像在 QEMU Vast 正常。任务用「一次 mount + 内建命令」绕行，未修 gem5。

## 目标

1. 最小复现：gem5 FS Vast 下 `busybox sh -c '<多次 exec>'` 或 `dd if=/dev/dadao-blk0 bs=2M count=1`，稳定触发 `PTWFAULT`/`MISSIGP`；记录 IP/cause/TLB 现场。
2. 与 QEMU/gem5 SE 对照（QEMU 正常），定位 `src/arch/dadao/fs_tlb.cc`/`node_tlb.cc`/PTW 状态在 exec/大读路径的差异（候选：TLB 未 flush、ASID/PTBR 切换、跨页/大块翻译、`MISSIGP` 条件）。
3. 修复；若属 spec 语义缺口，停下写「待裁定」。
4. 回归：同一脚本在 gem5 FS Vast 通过；`check-gem5-decode`/`check_b6`/`check-patch-tree` rc=0。

## 验收标准（逐条贴真实 rc/输出）

1. 最小复现：修改前稳定 `PTWFAULT`/`MISSIGP`（贴日志/cause）。
2. 修复后同一脚本 rc=0；QEMU 同例仍 rc=0（不引入回归）。
3. 根因段给代码/ spec 证据。
4. **可达 FAIL**：回退修复 ⇒ 复现；`cp`+md5 还原后回绿。
5. 门控 rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `components/gem5/patches/**`（私有树 + `make_patch`）；不改 QEMU/内核/userland/spec；不 commit/push；临时目录 `/tmp/opencode/m23-gem5-003/`。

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
