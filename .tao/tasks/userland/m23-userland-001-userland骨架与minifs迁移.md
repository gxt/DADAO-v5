# m23-userland-001: userland/ 骨架与 minifs 迁移

**模块**：userland
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否（单点机械迁移；与 `m23-spec-001` 无文件交集，可并行）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

M23 = userland（`.tao/knowledge/milestones-m23.md`）。仓根当前**没有** `userland/`；minifs 仍由 `tools/linux/make_initramfs.py` 生成（`check-linux-k6` 用它卡 4 MiB 上限），并被 `boot_busybox.py`、`make_ldso_image.py`、`suite/make_image.py`、`longrace_matrix.py`、`check_writer_guards.py` 等活文件 import 或直接调用。本任务只做「建骨架 + 迁移脚本 + 改活引用」，**不改镜像内容**。

## 目标

1. 建 `userland/` 骨架：
   - `userland/README.md`：目录职责与规则（`packages/<pkg>/`、`images/{minifs,rootfs}/`、`configs/`；只**引用** `components/<c>` 产物、**不复制补丁**；镜像以 manifest 逐文件 sha256 锁定、禁构建时间戳）。
   - `userland/images/minifs/`：承载迁移后的 minifs 生成器。
2. 用 `git mv tools/linux/make_initramfs.py userland/images/minifs/make_initramfs.py` 迁移（保留 git 历史），把**活引用**改到新位置：
   - `Makefile`（`_locked-linux-initramfs` 的调用）
   - `tools/linux/boot_busybox.py`（`from tools.linux import make_initramfs` 与 `run_script` 路径）
   - `tools/linux/make_ldso_image.py`（import）
   - `tools/linux/suite/make_image.py`（import）
   - `tools/testcases/longrace_matrix.py`（命令行路径）
   - `tools/infra/check_writer_guards.py`（路径清单）
   - `tools/infra/writer_guard.py`、`tools/infra/musl_sigframe_probe.py`（仅当活引用/文档字符串写死了旧路径）
   - 以 `grep -rn "make_initramfs"` 现场枚举为准；**不豁免**任何活文件。
3. 镜像内容、条目布局、`/init`、manifest 语义、`INITRAMFS_MAX_BYTES = 4 MiB`、确定性口径（`SOURCE_DATE_EPOCH=0`、`-ffile-prefix-map`、`--build-id=none`、cpio mtime/uid/gid 0、字典序、4 字节对齐）**一律不变**。

## 接口规范

- 输入：现有 `make linux-initramfs` 构建链与 `tools/linux/paths.py`（运行期目录不变）。
- 输出：脚本新位置 `userland/images/minifs/make_initramfs.py`；`make linux-initramfs` 行为与产物不变；`userland/README.md`。
- 约束：只改上述活文件；**不改** `.tao/archive/**`、`.tao/tasks/**` 历史册中的旧路径（历史记录不改写）；不改 `components/`、`spec/`、`contracts/`。

## 验收标准（逐条贴真实 rc/输出）

1. 迁移前后同一构建树、同一工具链下，`initramfs.cpio` 与 `manifest.json` **字节一致**（md5 前后对账，给出两值）。
2. `make linux-initramfs` rc=0；连续两次运行产物 md5 相同（确定性）。
3. `make check-linux-k6` rc=0，计数与迁移前基线逐项相同。
4. `make check-writer-guards` rc=0；并用一次注入（删新路径的 `register_writer(` 调用）证明该门控仍红，`cp`+md5 还原后回绿。
5. 全仓活文件 `grep -rn "tools/linux/make_initramfs.py"` 0 命中；`from tools.linux import make_initramfs` 0 命中（历史归档/任务书命中单独列出并说明豁免）。
6. 注入①：把 `/init` 内容改 1 字节 ⇒ 第 1 条 md5 对账 FAIL（证明对账可达 FAIL），还原后回绿；注入②：把新脚本的 `INITRAMFS_MAX_BYTES` 改小 ⇒ `make linux-initramfs` 或 `check-linux-k6` 红（证明上限断言仍生效），还原后回绿。
7. `make check-tasks`、`make check-knowledge-refs`、`make check-dirs` 真实 rc=0；完成区不写运行期路径。

## 约束

- 提交在本任务分支（分支名 = 任务号），不 push；完成区 ≤30 行。
- 失败保留现场（命令、完整输出、退出码、日志路径），继续推进；只有需用户语义裁定才在任务书「待裁定」留问。
- 任务树 `.work`/`.dadao` 必须是主工作树软链（`ISS-389`）。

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
