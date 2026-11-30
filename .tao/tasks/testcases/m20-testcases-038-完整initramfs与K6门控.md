# m20-testcases-038: 完整 initramfs（/proc /sys /dev /tmp + 交互集 + 门控）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-037`（busybox 全 applet + 内核 `CONFIG_DEVTMPFS`）
**可并行分片**：否（initramfs 组装 + K6 门控）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地

## 背景

用户 2026-11-30 裁定：**直接替换 K6 交付镜像**为「比较完整的文件系统」（不另加 profile）。`m20-testcases-037` 负责 busybox 全 applet 与内核 devtmpfs；本件负责**镜像组装、`/init`、交互集与门控**。

现状：K6 镜像的 `/init` 不挂任何伪文件系统，镜像无 `/proc`/`/sys`/`/dev`/`/tmp` 目录；`ps` 只能 `can't open '/proc'`（`ISS-left-028`）。

## 目标

1. **initramfs 目录树**：加 `/proc`、`/sys`、`/dev`、`/tmp`（后两者若 devtmpfs 自动挂载则 `/dev` 只留挂载点）。
2. **`/init`**：按顺序挂 `/proc`（proc）、`/sys`（sysfs）、`/dev`（devtmpfs；若内核 `DEVTMPFS_MOUNT=y` 已自动挂则显式挂为幂等/跳过）、`/tmp`（tmpfs，容量上限写死并注明），再 `exec /bin/sh`；挂载失败要**显式打印并 rc≠0**（不静默继续）。
3. **交互/命令集扩展**：K6 门控的代表命令从 5 条扩到「`ps` + `mount`/`df` + 原 5 条」；`ps` 断言要能看到**至少有 `init`/`sh`/`ps` 进程**（不是空表）。
4. **尺寸上限**：initramfs 不得超 **4 MiB**（由 037 实测值定得更紧也可，但要在任务书/门控写明依据）；超限 rc=1。
5. **文档**：K6 相关 README / 任务书里「无 `/proc`、ps 退化」的口径删除；`ISS-left-028` 可关闭（在完成区写明由哪条断言覆盖）。

## 验收（逐条贴真实 rc）

1. `make check_linux_k6`（或 `check-linux-k6`）**PASS**，输出含 `ps` 的进程列表证据（贴 TAP/console 行）；
2. `df`、`mount` 在 K6 控制台 rc=0（各贴一行输出）；
3. 尺寸断言：`stat -c%s` initramfs < 上限，超限注入 ⇒ 该断言红；
4. 注入：把 `/init` 的 procfs 挂载注释掉 ⇒ `ps` 失败、K6 红；还原 ⇒ 绿；
5. `check-suite`（S3c stale 行）、`check-tests-index`、`check-knowledge-refs` rc=0；
6. 回归：`check-linux-k0..k5` 不因镜像变化而红（若红，逐条判断是否本件引入）；
7. 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-038`）；不提交 git；不改 spec/契约/RTL/引擎；不改 busybox/kernel 组件（那是 037）；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-095`–`099`。
