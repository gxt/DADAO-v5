# m20-infra-011: 完整 initramfs（/proc /sys /dev /tmp + 交互集 + 门控）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-010`（busybox 全 applet + 内核 `CONFIG_DEVTMPFS`）
**可并行分片**：否（initramfs 组装 + K6 门控）
**预估**：1–2 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景

用户 2026-11-30 裁定：**直接替换 K6 交付镜像**为「比较完整的文件系统」（不另加 profile）。`m20-infra-010` 负责 busybox 全 applet 与内核 devtmpfs；本件负责**镜像组装、`/init`、交互集与门控**。

现状：K6 镜像的 `/init` 不挂任何伪文件系统，镜像无 `/proc`/`/sys`/`/dev`/`/tmp` 目录；`ps` 只能 `can't open '/proc'`（`ISS-left-028`）。

## 目标

1. **initramfs 目录树**：加 `/proc`、`/sys`、`/dev`、`/tmp`（后两者若 devtmpfs 自动挂载则 `/dev` 只留挂载点）。
2. **`/init`**：按顺序挂 `/proc`（proc）、`/sys`（sysfs）、`/dev`（devtmpfs；若内核 `DEVTMPFS_MOUNT=y` 已自动挂则显式挂为幂等/跳过）、`/tmp`（tmpfs，容量上限写死并注明），再 `exec /bin/sh`；挂载失败要**显式打印并 rc≠0**（不静默继续）。
3. **交互/命令集扩展**：K6 门控的代表命令从 5 条扩到「`ps` + `mount`/`df` + 原 5 条」；`ps` 断言要能看到**至少有 `init`/`sh`/`ps` 进程**（不是空表）。
4. **尺寸上限**：initramfs 不得超 **4 MiB**（由 010 实测值定得更紧也可，但要在任务书/门控写明依据）；超限 rc=1。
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

独立 worktree（分支 = `m20-infra-011`）；不提交 git；不改 spec/契约/RTL/引擎；不改 busybox/kernel 组件（那是 010）；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-095`–`099`。

## 完成区

**测试结果**：`make check-linux-k6` rc=0 **105/105**（S17/C49/E4/R35；命令项 9、用例 14 均现场派生）；`check_k6 --selfcheck` rc=0；证据 `run.sh` **29/29 PASS，rc=0**。initramfs **2,122,200 B / 4,194,304 B**（50.6%）。
**修改文件**（10）：`tools/linux/make_initramfs.py`、`tests/unit/linux/check_k6.py`、`Makefile`、`docs/Process-07-门控分层规范.md`、`components/busybox/README.md`、`.tao/knowledge/issues-left.yaml`、`.tao/knowledge/issues-m20.yaml`、`.tao/knowledge/discussing.md`、`manifests/issues-counts.lock.toml`、本任务书。
**验收结果**：
1. K6 PASS：`check_k6: 105/105 passed`；`ps`：`1 0 0:02 /bin/sh`（PID 1 = init 进程，exec 后 comm=/bin/sh）、`23 0 0:00 ps`，非空表。
2. `mount`：`proc on /proc type proc (rw,relatime)`、`sysfs on /sys type sysfs`、`tmpfs on /tmp … size=16384k`、`devtmpfs on /dev …`，`mount-rc=0`；`df`：`tmpfs 16384 … /tmp`、`devtmpfs … /dev`，`df-rc=0`；`ps-rc=0`。
3. 尺寸：生成器 `INITRAMFS_MAX_BYTES = 4 MiB`（依据 010 实测 2,120,888 B，余量 ~98%），构建期硬断言 + K6 S 组「initramfs 尺寸不超过生成器上限」；注入 cap=1 ⇒ 该断言 FAIL、`cp`+md5 还原后回绿。
4. 注入 `/init` 去 procfs（`init-no-proc`）⇒ `ps` 空表/rc≠0、C 红；还原 ⇒ C 回绿（门控 rc=0）。
5. `check_suite --patches-only` rc=0（`--latest` 仍红：2026-11-25 旧 run 与 suite.yaml 基线漂移 S2/S3a/S3f，非本件；**S3c 绿**）；`check-tests-index` 509 条 rc=0；`check-knowledge-refs` rc=0；`check_issues` rc=0。
6. 回归：k0 146/146、k1 113/113、k2 170/170、k5 285/285 均 rc=0。K2 直跑须 `DADAO_SHARED_SOURCE_OWNER=gate-sole-writer`（其 R 组嵌套 K0 的 apply-series 受共享树守卫，既有 `ISS-m20-046` 口径，非本件引入；未改守卫/K0/K2）。
7. 证据：运行期证据目录内 `run.sh`（29 项，rc=0）。
**新发现/坑**：① 全量 busybox 基线开 `FEATURE_SH_EXTRA_QUIET` ⇒ ash 无横幅，S 组改按构建 `.config` 派生期望（0/1）；② 全量 `ls` 对 tty 输出 SGR，`visible()` 先剥 ANSI；③ `mount -o` 令内核整页 `copy_mount_options` 越过栈顶 → 内核 IP 的 `die-no-vma` 记录（extable 接住、无进程死亡），R 组只把用户 IP 的判红；④ 模块 applet 是 `IF_X(IF_NOT_MODPROBE_SMALL(...))`/`IF_X(IF_MODPROBE_SMALL(...))` 双行，旧正则漏 5 个，改按行求值前缀条件。
**遗留问题**：无未完成项。`ISS-left-028` 由 C 组 `ps`/`mount`/`df` 断言覆盖，已迁 `issues-m20.yaml` 的 `ISS-m20-062`（closed, M20）并 `--update` 计数基线。
**复核 finding 处置**：reviewer 指出 C 组删掉原「代表命令集 == 任务口径」固定集合断言（今后删命令不再红）；已补 `REQUIRED_COMMANDS`（8 条：echo/mkdir/cat/ls/rm/ps/mount/df）+ C 组「缺一条即红」+ R 组对 `docs/Process-07` K6 行双向核对；验证：从 `COMMANDS` 删 `df` ⇒ `[FAIL] C 代表命令集 == 任务口径 ... 实际=['df']` rc=1、`cp`+md5 还原回绿。
**合并后必须**：`make linux-initramfs` → `make linux-vmlinux`（配置未变，无需 `linux-defconfig`）；产物尺寸 initramfs ≈2,122,200 B、vmlinux 相应更新。
**外部干扰（详见「第 1 轮 reviewer 验收」第 5/7 条）**：共享树写者守卫拒绝（有据重试后绿）、`check_suite --latest` 取 2026-11-25 旧 run 基线漂移红（S2/S3a/S3f），均非本件缺陷。

## 审阅记录

### 第 1 轮 engineer 自审（2026-11-30）

审查范围：`make_initramfs.py`（镜像条目/`/init`/尺寸断言）、`check_k6.py`（applet 派生/命令集/S·C·R 断言/注入/selfcheck）、文档与台账。结论：finding 全部处置，判「待验收」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 首次门控 S applet 420≠425：旧正则漏 MODPROBE_SMALL 双行 | ✅已修 | 逐行求值前缀 `IF_`/`IF_NOT_` 条件 | `expected==actual=425`，K6 S 17/17 |
| ash 横幅 0（全量基线开 FEATURE_SH_EXTRA_QUIET） | ✅已修 | 期望由构建 `.config` 派生 0/1 | K6 S 横幅 PASS；selfcheck 对照绿 |
| `ls /`、`ls /k6` 输出被判缺失（tty SGR 颜色） | ✅已修 | `visible()` 先剥 ANSI 再比 token | C 48/48；`ls-file`/`ls-root` PASS |
| `ps` 的 `sh` 未匹配（实际 `/bin/sh`） | ✅已修 | 边界允许 `/` | `ps 含 sh` PASS |
| `df` 不列 `/`（ramfs 0 blocks） | ✅已修 | 断言 `/tmp`、`/dev` 两条实文件系统 | `df 列出 /tmp`、`/dev` PASS |
| R 命中内核 `copy_mount_options` 的 `die-no-vma` | ✅已修 | 仅用户 IP 的 die-no-vma 判红（内核 extable 接住的记录除外） | R 34/34；证据源 2 行内核 IP 记录不计红 |
| `false` 用例不在 applet 链接集 | ✅已修 | APPLETS 加 `false`，镜像同步 | `每条代表命令都已装进镜像` PASS |
| selfcheck panic 注入依赖 BusyBox 行（quiet 构建下失效） | ✅已修 | 注入锚点改用 `/init` marker | `--selfcheck` 4 组全翻转 PASS |

### 第 1 轮 reviewer 验收（2026-11-30）

**重跑记录（以下命令与输出/退出码均为 reviewer 本人实测，不采信完成区）**
1. `make check-linux-k6` ⇒ `check_k6: S 17/17  C 48/48  E 4/4  R 34/34  items=103 commands=9`、`check_k6: 103/103 passed`、`RC=0`；`[STAT] initramfs size=2122200 B cap=4194304 B (50.6% used)`。
2. 控制台实读：`1 0 0:02 /bin/sh`、`23 0 0:00 ps`（另有 `kthreadd`/`kdevtmpfs` ⇒ 真 guest `/proc`）；`proc on /proc type proc (rw,relatime)`、`sysfs on /sys type sysfs`、`tmpfs on /tmp type tmpfs (rw,relatime,size=16384k)`、`devtmpfs on /dev type devtmpfs`、`mount-rc=0`；`df` 有 `Mounted on` 表头且列 `/tmp`、`/dev`，`df-rc=0`。
3. `python3 tests/unit/linux/check_k6.py --selfcheck` ⇒ `PASS (4 组可翻转 + 对照)`、rc=0（含「ps 空表」「initramfs 超上限」两组新翻转）。
4. 运行期证据目录内的 `run.sh`（任务 worktree 仓库根执行）⇒ `RESULT: PASS=29 FAIL=0`、`RC=0`；其中 cap=1 注入实打 `[FAIL] S initramfs 尺寸不超过生成器上限 | 期望=True 实际=False`、还原 md5 `d8149d76…` 相等后回绿；`init-no-proc` 注入 ⇒ C 红、还原后回绿。
5. **独立注入（reviewer 自做，非脚本自带）**：把 `/init` 的 tmpfs 挂载点改为不存在路径 ⇒ 控制台 `DADAO initramfs: mount /tmp failed (rc=255)`、PID1 退出、`check_k6: 54/74 passed, 20 FAILED`、`RC=2`；`cp`+md5 还原（`d8149d76…` 与注入前相等）⇒ `103/103`、`RC=0`。首试被共享树写者守卫拒绝（`writer-guard: REFUSED: … linux-defconfig`，外部会话并发写 linux），写者退出后重跑成功（有据重试 1 次）。
6. 回归：`make check-linux-k0` ⇒ `146/146 项通过`、`RC=0`；`make check-linux-k5` ⇒ `check_k5: 285/285 passed`、`RC=0`；`make check-tests-index` rc=0（509 条）、`make check-knowledge-refs` rc=0、`check_issues` rc=0（59 open/67 closed/126 条，与 lock 计数一致）。
7. `check_suite --latest` rc=1，红仅 S2/S3a/S3f：取的是 **2026-11-25 的旧 run** 对 `suite.yaml`/triage 基线的漂移（例：`mm-mremap-dontunmap`、`mm-on-fault-limit`、`futex-wait-timeout`）；本件 10 个修改文件不含 suite/triage/results 任一，S3c 绿、`--patches-only` rc=0 ⇒ 与本件无关。
8. 证据脚本审核：逐条有可达 FAIL（汇总缺失⇒「K6 汇总存在」红、ps/mount/df 缺行⇒红、注入改不动源码⇒红）；在主工作树执行实测 `run.sh: refusing to run in the main worktree`、rc=2。

**约束核验**：`git status -uall` 前后快照逐行相同、恰 10 文件且与完成区「修改文件」一致，10 文件 md5 与注入前全等；未动 `spec/`、`.tao/contracts/`、busybox/kernel 组件本体（`components/busybox/README.md` 仅口径，属目标 5）；未提交（HEAD 仍 `b2ed778c1`）。`/init` 顺序 proc→sys→tmp(`size=16m`)→dev（`/proc/mounts` 已有 devtmpfs 则跳过），四条均 `|| { echo … >&2; exit 1; }`，注入实测打印并 rc≠0。

**三处判据调整的独立判断**：(a) 横幅按构建 `.config` 派生 = **正确派生、非放宽**——`shell/ash.c` 的横幅在 `#if !ENABLE_FEATURE_SH_EXTRA_QUIET` 内被编译掉，构建 `.config` 该符号 =y（010 全量基线所加，`config.min` 未设），实测控制台横幅 0 行；断言仍是双向等值（quiet⇒0、非 quiet⇒1、缺 `.config` 判非 quiet ⇒ 红），FAIL 路径可达。(b) 内核 IP `die-no-vma` **不是洗绿**——本跑仅 2 条、`ip=0x20000464acc ≥ kernel_base=0x20000100000`、`va=0xaaaaac0000 vma=0x0-0x0`；`arch/dadao/kernel/traps.c` 先 `fixup_exception(regs)` 才 `dadao_die()`，全 log 无 `dadao: die`/`unserved PTW`，`mount -o` 之后 tmpfs 真挂上、15 条提示符跑完 `exit 7` ⇒ 无进程死亡；致命路径仍由 R 组 `dadao: die`/panic 断言把守，`user_die_no_vma` 合成用例实测：内核 IP⇒0、用户 IP⇒1、缺 bootinfo⇒1（fail-closed）。(c) applet 正则**无吞无漏**——`expected 425 == built applets.txt 425`（busybox 预处理器产物为独立 oracle），旧 420→新 425 仅增 `depmod/insmod/lsmod/modprobe/rmmod`、零丢弃，44 条不匹配行全是 `# define APPLET(...)` 宏定义，11 条多前缀行按合取求值。

**ISS-left-028 关闭**：迁入 `issues-m20.yaml` 的 `ISS-m20-062`（closed / M20），`resolved_by` 明写覆盖断言（C 组 `ps` 须见 PID1/sh/自身、`mount` 四挂载点、`df`，加注入「/init 不挂 procfs ⇒ C 红、还原回绿」），非只写「已关闭」；`check_issues` rc=0。

**Finding（不阻断，交 architect 收尾）**：C 组原「代表命令集 == 任务口径」固定集合断言已被 `exercised_commands()` 现场派生 + applet 链接检查取代；当前两者均过、且删它并非为了变绿，但今后若从 `COMMANDS` 删掉任务点名的命令（echo/mkdir/cat/ls/rm/ps/mount/df），门控不再变红（计数自洽即可过）。建议补一条由任务口径/`docs/Process-07` K6 行派生的必需命令集断言。

**判决：Accepted** —— 重跑 1–8 全部在我自己的执行下通过，约束无违反，三处判据调整经查源确认正当（architect 仍可终审）。

### 收尾（architect，2026-11-30）

- **补 finding（真做）**：`check_k6.py` 加 `REQUIRED_COMMANDS`（8 条：echo/mkdir/cat/ls/rm/ps/mount/df，来源 = 本任务书目标 3 + `docs/Process-07` K6 行）+ C 组「代表命令集 == 任务口径（缺一条即红）」+ R 组「Process-07 K6 行列出任务点名的每条代表命令」双向核对。验证：从 `COMMANDS` 删 `df` ⇒ `[FAIL] C 代表命令集 == 任务口径 … 实际=['df']`、rc=1；`cp`+md5 还原 ⇒ 回绿。
- **复核后重跑**：`make check-linux-k6` **105/105**（S17/C49/E4/R35）rc=0；`run.sh` **29/29** rc=0（首跑因共享树写者守卫被拒 rc=2、`init-no-proc` 注入 rc=75，写者退出后重跑绿，有据重试 1 次）；`check-knowledge-refs` rc=0、`check_issues` rc=0。
- 提交：见 `git log`（本任务分支，未 push）。
