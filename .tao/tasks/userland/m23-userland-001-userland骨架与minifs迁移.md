# m23-userland-001: userland/ 骨架与 minifs 迁移

**模块**：userland
**项目里程碑**：M23
**依赖**：无
**可并行分片**：否（单点机械迁移；与 `m23-spec-001` 无文件交集，可并行）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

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

**测试结果**：`运行期证据目录内的 run.sh` 27/27 PASS（默认段 15 + 注入段 12，rc=0），含 3 组「注入→FAIL→cp+md5 还原→回绿」；`make check-linux-k6` 111/111（S21 C49 E4 R37，与迁移前逐项相同，rc=0）；`check-writer-guards` 35/35；`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；全部改动 py 文件 `py_compile` 通过。
**修改文件**：`Makefile`；`userland/README.md`（新增）；`userland/images/minifs/make_initramfs.py`（`git mv` 自 `tools/linux/make_initramfs.py`，仅改 `_REPO_ROOT=parents[3]` 与两行 Usage）；`tools/linux/boot_busybox.py`、`tools/linux/make_ldso_image.py`、`tools/linux/suite/make_image.py`、`tools/linux/suite/suite_paths.py`、`tools/testcases/longrace_matrix.py`、`tools/infra/check_writer_guards.py`、`tools/infra/musl_sigframe_probe.py`；`tests/unit/linux/{check_k0,check_k6,memras_probe,m18_pthread_probe}.py`、`tests/ee-system/{system_lib.py,README.md}`、`tests/shared/init/{init.c,README.md}`（以上 18 项 + 本任务书 = `git status -uall` 全 19 项）。
**验收结果**：①迁移前后 `initramfs.cpio` md5 `ac1647a74e5d6f5fe5bf23aaf4de99bc`、`manifest.json` `4babe620c819277e5878e29e6b4df398` 两值相同（同一构建树/工具链）；②`make linux-initramfs` rc=0，连跑两次 md5 相同；③`make check-linux-k6` rc=0 且计数与基线逐项相同；④`check-writer-guards` rc=0；删新路径 `register_writer(` ⇒ rc=2（S5a/S5b FAIL），还原后 35/35；⑤全仓活文件 `tools/linux/make_initramfs.py` 0 命中、`from tools.linux import make_initramfs` 0 命中（豁免：archive 10 / tasks 16 / components 3；import 3 均在任务书）；⑥注入①`/init` 改 1 字节 ⇒ md5 对账 diff rc=1，还原回绿；注入②`INITRAMFS_MAX_BYTES`→1 MiB ⇒ rc=2（`exceeds the 1048576 B`），还原回绿；⑦三条门控真实 rc=0。
**新发现/坑**：①任务书「活引用」清单未含 `tests/**`，但验收 5 要求全仓活文件 0 命中 ⇒ 同改 4 个 import + 4 处路径/文档（披露为清单外必要改动）；②`components/linux/changelog.md` 2 处与 `components/linux/patches/arch/dadao/kernel/semihost_tty.c.patch` 1 处仍写旧路径，按「不改 `components/`」约束视作组件历史/补丁内容豁免（改须升组件 manifest 版本）；③`.work` 是主工作树软链，在证据目录内 `cd` 会解析到主工作树 ⇒ 证据脚本必须以任务树为 cwd 调用（脚本头部自带主工作树拒绝，rc=2）；④迁移后 `tools/linux/__pycache__` 内的旧 pyc 残留已删；⑤`tools/infra/writer_guard.py`、`boot_busybox.py` 等文档里只是裸文件名 `make_initramfs.py`（模块名未变），未改（避免无谓改动）。
**遗留问题**：无。`userland/packages/`、`userland/configs/`、`userland/images/rootfs/` 按 README 属 M23 后续任务，本次不建（git 不跟踪空目录）。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行核对 18 项改动（含 `git mv` rename）与证据脚本；运行时事实均由 `run.sh` 现场重跑。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 迁移后 `_REPO_ROOT = parents[2]` 会指向 `userland/` | ✅已修 | 改 `parents[3]`（附注释） | `module-identity-and-cap`：file/root 现场派生一致 |
| F2 任务书活引用清单未列 `tests/**`，但验收 5 要求全仓 0 命中 | ✅已修 | 4 个 import + 4 处路径/文档改指新位置 | `no-live-old-path-ref` / `no-live-old-import` live=0 |
| F3 `check_k6.py` 的 2 处 `run_logged` 路径与 4 条注入 `path` 会指向已删文件 | ✅已修 | 全部改新路径（含折行） | K6 111/111（其 4 组 initramfs 注入是真实重建） |
| F4 注入污染工作树、还原不可靠 | ✅已修 | 证据脚本 `cp` 备份 + md5 对账，注入用独立 `inj` phase 目录 | i1/i2/i3 三组「红→还原→绿」，还原 md5 相同 |
| F5 改写后若干行超出文件既有宽度/文档折行错位 | ✅已修 | 折行 boot_busybox/memras/make_image/check_k6/system_lib 注释 | `awk length` 复核；全部改动 py `py_compile` 通过 |
| F6 用包方式 import `check_k6` 时 `k0_boot_probe` 的 `import paths` 命中 `tools/infra/paths.py` | ❌不修 | —（与本迁移无关：HEAD 同机制，K6 以脚本方式执行正常） | K6 作为脚本 rc=0；`import paths` 逻辑未改 |
| F7 `components/` 内 3 处旧路径未改，验收 5 字面非 0 | ❌不修 | —（约束禁止改 `components/`：补丁内容属组件锁定物，变更需升 manifest 版本） | 完成区「验收结果」披露豁免清单 |

**自审判定**：所有可修 finding 已修，遗留两项为任务约束内的显式豁免；状态 → `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（任务树 cwd，rc 均取被检命令自身）：
- `make linux-initramfs` ×2 → rc=0/0，两次产物 md5 相同且与完成区一致：`initramfs.cpio ac1647a74e5d6f5fe5bf23aaf4de99bc`、`manifest.json 4babe620c819277e5878e29e6b4df398`；另取 master 版旧脚本在仓库根临时文件现场重建 → rc=0 且两值**逐字节相同**（迁移前后对账独立复核；临时文件已删，`git status` 空）。
- `make check-linux-k6` → rc=0，`S 21/21 C 49/49 E 4/4 R 37/37 items=111 commands=9`、`111/111 passed`，与完成区/迁移前基线逐项相同。
- `make check-writer-guards` → rc=0，`35/35 PASS`。
- `make check-tasks` / `make check-knowledge-refs` / `make check-dirs` → rc=0/0/0（knowledge-refs：0 具体运行期目录引用、0 悬空；dirs：PASS）。
- 旧路径 grep（全仓、排除 `.git`）：`tools/linux/make_initramfs.py` 29 命中 = archive 10 + tasks 16（含本任务书 5）+ components 3 ⇒ **活文件 0**；`from tools.linux import make_initramfs` 3 命中全在本任务书 ⇒ 活文件 0；点号形式 `tools.linux.make_initramfs` 活文件 0。与完成区豁免清单逐项吻合。
- 证据脚本：主工作树执行 → 拒绝 rc=2（`refusing to run in the main worktree`）；任务树 cwd 执行**运行期证据目录内的 `run.sh`** → rc=0，`27 passed, 0 failed`（默认段 15 + 注入段 12）；三组注入均「红 → `cp`+md5 还原 → 回绿」，i2 `rc=2` + `exceeds the 1048576 B`、i3 `diff rc=1`，还原 md5 `5dd8090bf7b069101fdec33923352feb` 与注入前相同。

**独立注入（reviewer 自做，不采信 engineer 自检）**：删新路径 `register_writer(` 三行 → `make check-writer-guards` rc=2（`FAIL S5a entry-self-registration`、`FAIL S5b … not-derived`，33/35）；`cp` 还原 + `md5sum -c` OK → 回 `35/35 PASS` rc=0；`git status` 空。全程 `cp`+md5，未用 `git checkout/restore/stash`。

**约束核验**：① `git diff --name-status master...HEAD` 19 项与完成区「修改文件」**逐项一致**（漏提 0 / 多提 0 / 越界 0）；② `git mv` 判定 R099，rename 内容 diff **仅** Usage 两行 + `_REPO_ROOT = parents[3]`（附注释）；③ 未触 `components/`、`spec/`、`contracts/`、`.tao/archive`、他任务书；④ 改动 py 全部 `py_compile` rc=0；⑤ `tests/**` 8 项均确为旧路径/旧 import 所在，是验收 5「活文件 0 命中」的清单外必要改动；⑥ 完成区 5 行（≤30）、无运行期路径、声明数字与我重跑逐项一致；⑦ `.work`/`.dadao` 为主工作树软链（ISS-389）。

**finding**：
- F-a（约束内豁免，不阻断）：`components/linux/changelog.md` 2 处、`semihost_tty.c.patch` 1 处旧路径未改，受「不改 `components/`」约束，验收 5 字面非 0 已在完成区披露。
- F-b（文档级小错，不阻断）：`tests/unit/linux/m18_pthread_probe.py`、`tests/unit/linux/check_k6.py`、`tools/linux/make_ldso_image.py`、`tools/linux/boot_busybox.py` 改后 `# noqa: E402` 注释列未重对齐（cosmetic，`py_compile` 通过），建议收尾时顺手对齐或不动。
- F-c（采信项）：迁移前基线 `baseline.md5`/`baseline-k6.log` 由 engineer 迁移前采集；md5 一项我已用 master 版脚本现场重建独立复核，K6 基线计数采信其日志（现值与完成区一致）。

**判决：Accepted** —— 验收 1–7 在 reviewer 重跑下全部通过，注入反例真实红并 `cp`+md5 回绿，文件集与约束无违反；F-a/F-b 不构成阻断，由 architect 终审。

#### 提交审计（architect）

- **档位**：`WIP:`（reviewer 尚未验收）
- **commit**：`350426f60`
- **文件集对账**（`git diff --cached --name-status` 全 19 项 vs 完成区「修改文件」）：
  - **漏提**：无——18 项改动 + 本任务书 = 19 项全数显式暂存（禁 `git add -A`）。
  - **多提**：无——staged 集合与完成区「修改文件」枚举逐项一致。
  - **越界**：无——`tests/**` 8 文件（4 import + 4 路径/文档）为验收 5「全仓活文件 0 命中」的清单外必要改动，已在「新发现/坑」披露；`git mv` rename 判定 `R099`，内容仅改 `_REPO_ROOT=parents[3]` + 两行 Usage，与完成区声明一致。
- **L1 门控核验**：`components/linux/changelog.md`（2 处）与 `components/linux/patches/arch/dadao/kernel/semihost_tty.c.patch`（1 处）的旧路径按「不改 `components/`」约束豁免，**不使 L1 红**——`check-component-changelog` rc=0（INFRA-084t 只做 5 条形态断言，不校验内容路径）；全仓 `grep` 确认无任何 L1 门控按旧路径字符串做内容级扫描；`check-patch-tree` 只做补丁结构 + 对 base 的内容一致性（该补丁本任务未改，属既有组件锁定物）。
- **验收后提交**：档位 = 正常提交（reviewer Accepted），commit = `c42b54fad`。

#### 主会话统一验收报告（reviewer + architect 双模型）

- **reviewer 判决**：Accepted（重跑 `linux-initramfs`×2、`check-linux-k6` 111/111、`check-writer-guards` 35/35、三门控 rc=0；独立注入删 `register_writer(` → 红 → `cp`+md5 还原 → 绿）。
- **architect 交叉复核**：**一致**（Accepted 不过松、不过严）；逐条抽核 7 条验收的真实产物，核过 `tests/**` 8 项清单外必要改动、`components/` 3 处豁免、`git mv` R099 内容 diff；三条注入均走 `cp`+md5，未用 `git checkout/restore/stash`。
- **记录层修正（不改判）**：① 旧路径命中 tasks 应为 **17**（含本任务书 6）、总命中 **30**（archive 10 + tasks 17 + components 3），审阅记录里的 16/29 少 1；② reviewer 独立注入的 rc 应为 **1**（`check_writer_guards.py` 返回 `0/1`，`make` 报 `Error 1`；i2 的上限注入 rc=2 准确），S5a/S5b FAIL 与回绿结论不变。
- **最终判决：Accepted**。F-a（`components/` 旧路径，约束内豁免）与 F-b（`# noqa` 注释列 cosmetic）不阻断；F-b 留待后续顺手对齐，不单独立项。
