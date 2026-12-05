# m20-linux-023: shell applet 自动展开与 sysfs topology WARN 修复

**模块**：linux
**项目里程碑**：M20
**依赖**：无（补记录 + 复核；修复已由主会话提交 `cc154ab40`，本件不新增代码改动）
**可并行分片**：否（单件补记录 + 复核）
**预估**：1 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（K6 交付镜像 + qemu Vast；`make linux-shell` / `make check-linux-k6` / `make check-patch-tree` / `make linux-defconfig`）

## 背景（用户 2026-12-05 报障，主会话已修并提交 `cc154ab40`，本任务书补记录 + 复核）

1. `make linux-shell` 进 shell 后要手动 `busybox --install` 才有 applet —— 不应让用户手动；
2. 启动有 `WARNING: fs/sysfs/group.c:137 at 0x0, CPU#0: swapper/0/1`。

## 已实施（主会话已完成，提交 `cc154ab40`，本段仅记录）

1. `tools/linux/make_initramfs.py`：`/init`（`INIT_SCRIPT`）在 `exec /bin/sh` 前增加
   `busybox --install -s /bin 2>/dev/null || true`。
   效果：实测启动后 `ls /bin | wc -l` = **426**（425 applet + busybox 自身），无需手动展开。
2. `components/linux/patches/arch/dadao/Kconfig.patch`：`config DADAO` 增加
   `select GENERIC_CPU_DEVICES`（带注释）。
   根因：DADAO 未 select 该符号 ⇒ `cpu_dev_register_generic()` 不注册 `struct cpu`
   ⇒ `get_cpu_device(cpu)` 返回 NULL ⇒ `drivers/base/topology.c:topology_add_dev()`
   用 NULL kobj 调 `sysfs_create_group()` ⇒ `WARN_ON(!kobj || (!update && !kobj->sd))`
   （`fs/sysfs/group.c:137`）。RISC-V 的 Kconfig 同款 select。
   效果：修复后 `WARN=0`，`/sys/devices/system/cpu/` 下出现 `cpu0`。
   定位证据：临时 printk 定位到 `sysfs-group: kobj=NULL parent=NULL grp=topology update=0`
   （源码已 `cp` 还原，无残留）。

## 验收标准（复核者独立重跑，不采信本完成区）

1. 启动后 `ls /bin | wc -l` ≥ 400，且随机 5 个 applet 可直接调用（不经 `/bin/busybox`）。
2. `dmesg | grep -c 'cut here'` = 0。
3. `/sys/devices/system/cpu/cpu0` 存在。
4. `make check-linux-k6` **111/111**。
5. `make check-patch-tree` **486/0**。
6. `make linux-defconfig` 后 `.config` 仍含 `CONFIG_GENERIC_CPU_DEVICES=y`（由 select 派生，不写死 defconfig）。

## 边界

- 不改 defconfig 本身（`CONFIG_GENERIC_CPU_DEVICES=y` 由 `select` 派生，非写死）。
- 不改 busybox 配置。
- 不改 Judgement / 判据（`check-linux-k6` / `check-patch-tree` 口径不变）。

## 完成区

**测试结果**：主会话已实测——启动后 `ls /bin | wc -l` = 426；`dmesg` 无 `cut here`；`/sys/devices/system/cpu/cpu0` 出现；`check-linux-k6` 111/111；`check-patch-tree` 486/0。
**修改文件**：`tools/linux/make_initramfs.py`、`components/linux/patches/arch/dadao/Kconfig.patch`（均已随 `cc154ab40` 提交）。
**验收结果**：待 reviewer 独立重跑（见审阅记录）。
**新发现/坑**：无。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-05 12:45 起，reviewer 独立重跑）

说明：任务 worktree/分支已不存在（代码随 `cc154ab40` 合入 master、任务书随 `25f2e101d` 合入后清理），故在仓库根 master 独立复核；前后快照 `git status --porcelain -uall` 均 0 行、diff 为空。

1. 启动实测 `python3 tools/linux/boot_busybox.py --build -c '…'` rc=0：`ls /bin | wc -l` = **426**；`sed/awk/find/zcat/seq` 全 **ok**；`dmesg | grep -c "cut here"` = **0**；`/sys/devices/system/cpu/` 含 **cpu0**。
2. `grep -c 'CONFIG_GENERIC_CPU_DEVICES=y' .work/build/linux/.config` = **1**；`make linux-defconfig` rc=0 后仍 = **1**；`arch/dadao/configs/defconfig` 与 `make_defconfig.py` grep 均无该符号（rc=1）⇒ 由 `arch/dadao/Kconfig` 的 `select` 派生，未写死。
3. `make check-patch-tree` rc=0 → `12 patch set(s), 486 patches OK`、problem 计数 **0**；`make check-linux-k6` rc=0 → `S 21/21 C 49/49 E 4/4 R 37/37 items=111`、`111/111 passed`、`[FAIL]` **0**（注入还原后各重跑一次，均同）。
4. 代码审查 `git show cc154ab40`：仅 2 文件；`make_initramfs.py` 只新增 2 行注释 + `busybox --install -s /bin 2>/dev/null || true`（其余行未动）；`Kconfig.patch` 只新增 4 行注释 + `select GENERIC_CPU_DEVICES`（含 patch 头 index/行数自洽），无其它 hunk。
5. 可达 FAIL（本人独立注入）：`cp` + md5 备份后把源树 `select GENERIC_CPU_DEVICES` 注释掉 → 重建启动 → `cut here` = **1**、`WARNING: fs/sysfs/group.c:137 … swapper/0/1` **复现**、`cpu0` 消失、`.config` 该符号 0；`cp` 还原（md5 与备份逐字节相等、源树 git status 干净、注入标记 grep rc=1）→ 重建启动 `426 / 0 / cpu0` **回绿**。全程未用 checkout/restore/stash、未用 pkill、未提交 git。
6. 两目标文件 md5 还原后与注入前快照一致（`md5sum -c` OK）。

**判决：Accepted**（6 项验收标准全部由本人重跑通过；边界——不改 defconfig/busybox 配置/判据口径——均未违反）。
