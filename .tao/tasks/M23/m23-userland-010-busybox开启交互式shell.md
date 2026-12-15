# m23-userland-010: busybox 开启交互式 shell（行编辑 + 补全 + 作业控制）

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-kernel-003`（semihost 控制台 termios/作业控制内核支持，须先合入）
**可并行分片**：否
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`userland/busybox/config.min` 目前关闭了 `CONFIG_FEATURE_EDITING`、`CONFIG_FEATURE_TAB_COMPLETION`、`CONFIG_ASH_JOB_CONTROL`、`CONFIG_HUSH_JOB`（README 第 22 行有理由记录），原因是 M20 时内核 semihost 控制台不支持 termios/作业控制。`m23-kernel-003` 已补齐内核侧；用户 2026-12-15 裁定支持交互式 shell。`/bin/sh` = ash（`SH_IS_ASH`）。

## 目标

1. `config.min` 打开交互式所需符号：`CONFIG_FEATURE_EDITING=y`、`CONFIG_FEATURE_TAB_COMPLETION=y`、`CONFIG_ASH_JOB_CONTROL=y`；`CONFIG_HUSH_JOB` 视 hush 配置（`HUSH` 已开）一并打开并注明。历史大小/保存历史等子项按 busybox defconfig 默认处理（`FEATURE_EDITING_HISTORY` 等），若默认 `FEATURE_EDITING_SAVEHISTORY=y` 在只读根/无 `$HOME` 可写时有副作用，须在验收里实测说明并做最小合理处理（不静默坏）。
2. 检查 `userland/busybox/patches/shell/ash.c.patch`：在作业控制打开后是否仍必要/是否与新路径冲突；注释与内容按事实调整（需重新导出则走私有源树，不手改补丁正文）。
3. 更新 `userland/busybox/README.md` 的「关闭项及理由」（行编辑/作业控制不再是关闭项）与 `changelog.md`（组件条目按已有格式追加；不改历史条目）。
4. 重新 `make build-busybox`，确认 applet 集/配置双向判定/可复现哈希等既有门控仍通过；`/bin/sh`、K6 镜像与 rootfs 使用同一 busybox 产物。
5. 新增自动化交互测试（pty 驱动 QEMU 交互 shell，落 `kernel/tests/unit/linux/` 与 `check-linux-k6` 同机制或独立门控并接入 L2 列表；须可注入失败）：
   - 方向键上/下历史召回与执行；Tab 文件名/命令补全；行内左右移动或退格编辑；
   - `^C` 中断前台命令并回提示符；`^Z` 停住前台作业并回提示符，`jobs` 显示 Stopped，`bg`/`fg` 可用，`kill %1` 可终止；
   - `cmd &` + `jobs` + `wait` 正常；
   - 非交互 `--command`/脚本管道路径不回归（`check-linux-k6` 现有成员全绿）。

## 验收标准（逐条贴真实 rc/输出）

1. `config.min` 含 `FEATURE_EDITING`/`FEATURE_TAB_COMPLETION`/`ASH_JOB_CONTROL`（`=y`），`build-busybox.py --check-config` rc=0；`make build-busybox` rc=0，产物 ELF 属性/大小/hash 按既有记录口径更新。
2. 交互测试逐项通过并贴真实 pty 输出：历史、补全、编辑、`^C`、`^Z`+`jobs`+`fg`/`bg`+`kill %1`、`&`+`wait`；在 minifs（K6）镜像实跑；rootfs（Vast）至少冒烟一次或说明为何共用同一 busybox 二进制即可。
3. 回归：`make check-linux-k6` rc=0；`check-patch-tree`、`check-config-pins`、`make check` rc=0（环境红按基线错误集逐行 diff 证明）。
4. 注入：把 `ASH_JOB_CONTROL` 改回 `n`（或 `FEATURE_EDITING` 改 `n`）⇒ 交互测试对应项 FAIL；`cp`+md5 还原回绿。
5. 完成区 ≤30 行、不写运行期路径；证据脚本放运行期证据目录。

## 约束

- 只改 `userland/busybox/**`（config.min/README/changelog/必要补丁重导出）、新增/修改交互测试与门控接线；不改内核、不改 `sdd/spec`、`sdd/contracts`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-userland-010/`。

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
