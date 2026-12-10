# m20-infra-010: busybox 全 applet + 内核 devtmpfs（完整用户态第一半）

**模块**：infra
**项目里程碑**：M20
**依赖**：无（组件侧改动）
**可并行分片**：否（components/busybox + components/linux 双组件写者）
**预估**：1 天
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 背景（用户 2026-11-30 裁定）

`ISS-left-028` 选 A 并放大口径：**能开的 applet 全开，做一个比较完整的文件系统**；并选定**直接替换 K6 交付镜像**（不另加 profile，见 `m20-infra-011`）。

现状：`components/busybox/config.min` 是 `allnoconfig` + 逐条打开，只开 12 个 applet（`ash cat cp echo grep kill ls mkdir mv ps rm sh`），二进制 313,824 B；`README` 明写「首版不做 `/proc`、无作业控制」。内核 `CONFIG_PROC_FS=y` 已有，但 **`CONFIG_DEVTMPFS` 未开**。

## 目标（本件只做组件侧）

1. **busybox 全 applet**：
   - `config.min` 改为「以 `defconfig` 为基线 + 逐条确认」的方式（保留「`config.min` 是唯一真源 + `.config` 是产物 + 双向判定（added/removed 都算变更）」的既有机制）；
   - 保留 `CONFIG_STATIC=y`；保留 `ash` 与 `kill`；其余 applet 尽量全开；
   - **不写死 applet 条数**：`applets.txt` 现场派生，文档只写「全量（条数见产物）」。
2. **内核 `CONFIG_DEVTMPFS`**：在 `components/linux/patches/arch/dadao/configs/defconfig.patch` 打开 `CONFIG_DEVTMPFS=y` 与 `CONFIG_DEVTMPFS_MOUNT=y`；若 `check-config-pins` 要求，把新符号加进相应 `CONFIG_PINS`（只加这两项）。
3. 文档：`components/busybox/README.md` 与 `config.min` 头注释里「首版不做 `/proc` / 不做作业控制」的口径按新目标改（作业控制是否开由你判断，开了要写清风险）。

## 验收（逐条贴真实 rc）

1. `make build-busybox` rc=0；`applets.txt` 条数**现场派生**（`wc -l`），比原来显著增加（贴前后值）；
2. `busybox --version` / `--list` / `sh -c` / `ls` / `ps`（在 qemu-user 宿主 /proc 下）rc=0；
3. 内核：`make linux-vmlinux` rc=0，且私有源/构建树中 `CONFIG_DEVTMPFS=y`、`CONFIG_DEVTMPFS_MOUNT=y`（共享源树按 `m20-infra-003` 单写者规则合入前不可能为 `y`；合入后由共享树复核该两项）；
4. `check-config-pins`、`check-component-changelog`、私有 `check-patch-tree`（busybox + linux 两段 0 problem）rc=0；
5. 注入：把 `config.min` 里某个 applet 删掉 ⇒ `build_busybox --check-config` 报「removed」并 rc=1；还原 ⇒ rc=0；
6. **构建体积记录**：二进制与 initramfs 的尺寸前后值（供 011 设上限）；
7. 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-infra-010`）；不提交 git；不改 spec/契约/RTL/引擎；组件补丁走私有源树 + 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-090`–`094`。

## 完成区

**测试结果**：`make build-busybox` rc=0；applet 12→425（`applets.txt` 与 `--list` 均现场派生且相等）；二进制 313,824→2,099,576 B。`qemu-dadao` 下 `--version`/`--list`/`sh -c`/`ls`/`ps` 全 rc=0。内核（私有源树+私有构建树）：`make linux-defconfig`/`linux-vmlinux` rc=0，`CONFIG_DEVTMPFS=y`/`CONFIG_DEVTMPFS_MOUNT=y`，vmlinux 5,971,496→6,758,728 B；initramfs 335,136→2,120,888 B。`check-config-pins`、`check-component-changelog`、私有 `check-patch-tree`（busybox + linux 两段 0 problem，共 469 patches OK）rc=0。注入：删 `CONFIG_LS` ⇒ `--check-config` rc=1 且报 removed、还原（cp+md5）⇒ rc=0；内核 defconfig 去 DEVTMPFS ⇒ 构建 `.config` 两项回落、还原回绿。证据脚本 `run.sh --inject` 43/43 PASS、rc=0（默认档 40/40；applet 比对已补 `sort`+`diff` 集合断言，不止比条数）。
**修改文件**（7 项，与 `git status -uall` 逐行一致）：`components/busybox/config.min`、`components/busybox/README.md`、`components/busybox/changelog.md`、`components/linux/patches/arch/dadao/configs/defconfig.patch`、`components/linux/changelog.md`、`tools/linux/build_busybox.py`、本任务书。
**验收结果**：真实输出摘要——`build-busybox: product ... (2099576 bytes)`、`build-busybox: 425 applet(s)`、`build-busybox: PASS`；`make_vmlinux: PASS`；`check-patch-tree: 12 patch set(s), 469 patches OK`；`PASS=43 FAIL=0`（完整日志在运行期证据目录）。
**新发现/坑**：① musl 内部头 `src/include/features.h` 定义 `hidden` 宏，会静默删掉同名结构体字段（`mkfs_vfat` 的 `uint32_t hidden` ⇒ BUG3），全量构建只能用 musl 公开头；② 全量 applet 需要内核 uapi，用锁定内核 `make headers_install` 的 scratch `O=` 生成，不写共享内核构建树；③ `tc` 依赖锁定内核 uapi 已移除的 CBQ 常量、12 个 SELinux applet 需 libselinux，二者关闭并在 README 写明；④ 作业控制保持关闭（与 `shell/ash.c.patch` 的 `SIG_DFL`+同步 `wait4` 冲突），行编辑关闭；⑤ 共享 `check-patch-tree` 在未合并分支上必红（linux ⑥/⑨），私有源树 rc=0；另有 5 条 chipyard ⑥/⑨ 基线漂移（非本件文件，根因是分支落后 master 7 个提交）。
**遗留问题**：无未完成项。`make check` 的共享 `check-patch-tree` 在合入前 KNOWN-RED（linux 2 条 = 本任务待合并补丁差异；chipyard 5 条 = 本分支落后 master 7 个提交、`484b41fe3 m21-chipyard-006` 已合入，主树 rc=0，非本件引入、不建议登记 issue）。任务号已按 `m20-infra-010` 记。
**合并后必须**：`tools/infra/replay_source.sh busybox` + `tools/infra/replay_source.sh linux` → 重建（busybox/vmlinux/initramfs）→ `make install-host`（两个组件补丁都变了，不重放会立刻出现安装根与补丁集不一致）。

## 审阅记录

### 第 1 轮 engineer 自审（2026-11-30）

审查范围：`config.min` 全量符号、`build_busybox.py`（defconfig/uapi/wrapper/stamp）、内核 defconfig 补丁、README/changelog、证据脚本。结论：任务内 finding 已全部处置，判「待验收」。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| config.min 重复 `CONFIG_ASH`/`CONFIG_BUSYBOX`，首次构建 rc=2 | ✅已修 | 生成时按符号去重 | `make build-busybox` rc=0、425 applet |
| 全量构建三处编不过：无 `__linux__`（`free` 缺 `struct sysinfo`）、无内核 uapi（`openvt`/`kbd_mode`）、musl 内部头 `hidden` 宏吞字段（`mkfs_vfat` BUG3） | ✅已修 | wrapper 加 `-D__linux__` + `headers_install` uapi；musl 仅公开头 | 构建 PASS；运行 5 项 rc=0 |
| `tc` 与锁定内核 uapi 的 CBQ 常量不兼容 | ✅处置 | `CONFIG_TC=n`，README 写明原因（不静默） | `--list` 无 `tc`，构建/门控绿 |
| 私有 initramfs 证据缺 musl（`make_initramfs` 取 linux 源树同级） | ✅已修 | 私有源根指向共享 musl 构建 | `linux-initramfs` rc=0，cpio 2,120,888 B |
| 共享 `make check` 的 `check-patch-tree` 红（linux ⑥/⑨ + 3 条 chipyard） | ⏸延后 | 未改本件范围外文件 | 私有 `check-patch-tree` rc=0；chipyard 为并行基线，建议 `ISS-m20-090` |

### 第 1 轮 reviewer 验收（2026-11-30）

**重跑记录（rc 均为本人实测，未采信完成区转述）**

- 证据脚本（仓库根执行运行期证据目录内的 `run.sh`，参数 `--inject`）：**PASS=42 FAIL=0，rc=0**；默认模式 PASS=39 FAIL=0 rc=0（差 3 项＝第 8 段内核注入）。逐项含 `applets.txt == --list want=425 got=425`、`--version/--list/sh -c/ls/ps rc=0`、`CONFIG_STATIC/ASH/KILL=y`、`FEATURE_EDITING/ASH_JOB_CONTROL/PAM is not set`。
- `wc -l` 两侧均 425，`sort`+`diff` **集合完全相同**（不止比条数）；`make build-busybox` rc=0（`425 applet(s)`、`2099576 bytes`）；`build_busybox.py --check-config` → `config current (448 fragment symbols)` **rc=0**。
- 门控：`check-config-pins` rc=0（109 项 0 败）、`check-component-changelog` rc=0（44 项）、私有 `check-patch-tree` **rc=0**（`12 patch set(s), 469 patches OK`，busybox 3 / linux 106 两段齐全）。
- `make check` rc=2；`make -k check` 红 3 处逐条：① `check-patch-tree` 7 problem ＝ linux ⑥/⑨ **2 条**（本件补丁未合入，预期）+ chipyard **5 条**；② `check-run-artifacts` 20 条全在 `evidence-035`；③ `check-temp-dirs` 5 条全为他人陈旧临时目录 —— ②③ 我在 **master 主树复跑同样红**（同名文件/同名目录），属基线红、非本件引入。
- chipyard 独立核验：主树 `check-patch-tree` **rc=0 / 470 patches OK**；根因＝本分支落后 master **7 个提交**（`484b41fe3 m21-chipyard-006` 于 19:46:07 合入，共享源树已带 WumingMul 补丁、本分支没有）⇒ **与本件无关**，rebase/合入即消，**不建议登记 `ISS-m20-090`**。
- 独立注入（非 engineer 自检）：私有内核源树 defconfig 删 `CONFIG_DEVTMPFS(_MOUNT)` 两行 → 重跑同一 `run.sh` **rc=1、FAIL=5**（4 条 devtmpfs 断言 + 私有 check-patch-tree）→ `cp` 还原、md5 `f3da6ccb…` 相等 → 重跑 **rc=0、PASS=42**。仓库 7 个改动文件 md5 审前审后逐项相同。
- 尺寸实测：busybox `2,099,576 B`（原 313,824）；initramfs `2,120,888 B`（原 335,136，内含 busybox 2,099,576）；vmlinux `6,758,728 B`（原 5,971,496，+787,232）。对 4 MiB 上限余 **2,073,416 B（≈98%）**，011 只加空目录与 `/init` ⇒ **不紧，建议维持 4 MiB**（要更紧可设 3 MiB，仍余约 0.9 MiB）。

**约束核验**

- 范围：`git status -uall` 7 行 ＝ busybox 组件 3 + linux 补丁/changelog 2 + `tools/linux/build_busybox.py` + 本任务书；**无** `tests/arch/**`、`spec/`、`.tao/contracts/`；`git log master..HEAD` 空（未提交）。
- config 机制未稀释：`defconfig` 基线 + 逐条覆盖 + `silentoldconfig` 后按**请求值**再断言；fragment 记录**双向**集合比较 + 值漂移 + `FORBIDDEN`（新增 `ASH_JOB_CONTROL`/`HUSH_JOB`）三条可达 FAIL；`STATIC`/`ASH`/`SH_IS_ASH`/`KILL` 保留；425 个 applet 全部有对应 fragment 符号 ⇒「每个 applet 逐条列出」成立。
- 三处构建修复最小：uapi 只进 `uapi_tree()`（scratch `O=`，树摘要入 stamp）；`-D__linux__` 只在本组件生成的 CC wrapper；musl 仅删 `src/include`/`src/internal`/`obj/src/internal` 三个内部目录 —— 未碰 Makefile、未碰其它组件。
- defconfig 补丁自洽：`@@ -0,0 +1,68 @@` 与 68 行 `+` 内容一致，`index … dda34ebca71` 与重算 `git hash-object` 相同；只加 2 个符号 + 4 行注释；`CONFIG_PINS` 无需变更。
- 关闭项抽查 2 条为**真关闭**而非「编不过就关」：`tc` —— `networking/tc.c` 用 `TCA_CBQ_MAX`/`struct tc_cbq_*`，锁定内核 `include/uapi/linux/pkt_sched.h` **无 cbq**（musl 也无该头）；SELinux —— 12 个符号全部 `depends on SELINUX`（`Config.in` default n，需 libselinux），12 个名字在 `--list` 中全缺席。
- 证据脚本审核：仓库根判据＝cwd `git rev-parse --show-toplevel` 对 `worktree list` 首项比较（相等即 rc=2 拒绝）；断言均有可达 FAIL（我实测 5 FAIL）、无恒真/两支同写；计数现场派生；`cp`+md5 还原。

**发现（不阻断，交 architect 收尾改）**

1. 任务书验收 3 的字面 `grep` 目标是**共享** Linux 构建树 `.config`，实测 `# CONFIG_DEVTMPFS is not set` —— 共享源树按 `m20-infra-003` 单写者仍是合入前补丁序列，**合入前不可能为 y**；语义已由私有源树+私有构建树证明（两项均 `=y`）。属任务书写死运行期路径的口径问题，建议改措辞或注明「合入后复核」。
2. 完成区「chipyard 3 条」实为 **5 条**（3×⑨ + 2×⑥，涉 WumingMul/ALU/Core 三文件）；「修改文件」列 6 项 vs `git status` 7 行，**漏列本任务书**（`m20-infra-009` 惯例含「本任务书」）。
3. README 写「11 个 SELinux applet」，`config.min` 实为 **12** 个 `=n` 符号（`restorecon` 是 `setfiles` 的 ODDNAME）。
4. `run.sh` 的 `applets.txt == --list` 只比条数不比集合（集合我已另做比对：相同），建议下轮补集合断言。

**判决：Accepted**
