# m23-userland-006: 镜像产物落 `.dadao/images/`

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-003`（rootfs/SD 布局）、`m23-integ-001`（`check-userland`）
**可并行分片**：否（构建入口 + 门控路径单点）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

用户 2026-12-10 裁定：**最终镜像产物应落在 `.dadao`（安装/产物根，ADR-0016），不留在 `.work/build`**。当前 `userland/images/rootfs/build.sh` 把 `rootfs.erofs`、`sd.img`、`manifest.json` 写到 `<build-dir>/image/`，`vmlinux` 与 `initramfs.cpio` 写到 `<build-dir>/linux/`、`<build-dir>/boot-initramfs/`。`.dadao` 下没有 images 目录，`manifests/install-dirs.lock.toml` 也无对应键。

## 目标

1. `manifests/install-dirs.lock.toml` 增加 `images_dir = ".dadao/images"`；`tools/infra/paths.py` 与 `tools/infra/check_dirs.py` 的必需键/子目录键同步（`images_dir` 必须在 `sdk_dir` 下）。
2. 构建入口默认把**最终产物**写入 `images_dir`：`rootfs.erofs`、`sd.img`、`manifest.json`、`initramfs.cpio`、`vmlinux`；`.work` 只保留构建中间物（buildroot 树、target、内核构建树）。
3. `userland/images/rootfs/{build.sh,make_image.py,build_boot_kernel.py,boot.py}` 与 `tests/unit/userland/check_userland.py` 的默认路径改用 `images_dir`（仍允许命令行覆盖，便于私有树/复现构建）。
4. 文档同步：`userland/images/rootfs/README.md`、`userland/README.md` 写清「产物在 `.dadao/images`，构建树在运行期目录」。

## 验收标准（逐条贴真实 rc/输出）

1. `check-dirs` rc=0，且 `manifests/install-dirs.lock.toml` 的 `images_dir` 被 `paths.py` 正确解析（贴路径与 `sdk_dir` 前缀断言）。
2. 一次完整构建 rc=0：5 个产物都在 `.dadao/images/`；`.work` 构建树的 `image/` 不再出现最终产物（贴 `ls`/`find` 证据）。
3. 确定性：迁移前后 `rootfs.erofs` 与 `sd.img` 的 sha256 相同（内容未变，仅落点变化）；若不同须逐项解释。
4. `boot.py` 用默认路径从 `.dadao/images/sd.img` + `.dadao/images/vmlinux` 启动 QEMU Vast 到 shell；`mount` 仍显示 erofs 只读根 + tmpfs overlay。
5. `make check-userland` 默认路径下 PASS/FAIL/SKIP 与迁移前一致（FAIL=0）。
6. **可达 FAIL ≥1**：删除或改坏 `.dadao/images/sd.img`（或把 `images_dir` 指到空目录）⇒ 门控/启动断言红；`cp`+md5 还原后回绿。
7. `check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-patch-tree` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `manifests/install-dirs.lock.toml`、`tools/infra/{paths.py,check_dirs.py}`、`userland/**`、`tests/unit/userland/**` 与本任务书；不改内核/QEMU/gem5/spec/契约；不 commit、不 push。
- 不迁移/不复制既有 `.work` 产物作为「结果」；重建产生新产物。
- 临时目录 `/tmp/opencode/m23-userland-006/`。

## 完成区

**测试结果**：运行期证据脚本 26/26 PASS（rc=0）；`make check-userland` 默认路径 PASS=104 FAIL=0 SKIP=1（与迁移前一致）；注入损坏 sd.img ⇒ 门控 2 条 FAIL + QEMU Vast 启动失败 ⇒ `cp`+md5 还原后回绿。
**修改文件**：`manifests/install-dirs.lock.toml`；`tools/infra/{paths.py,check_dirs.py}`；`userland/images/rootfs/{build.sh,make_image.py,make_boot_initramfs.py,build_boot_kernel.py,boot.py,README.md}`；`userland/README.md`；`tests/unit/userland/{check_userland.py,README.md}`；本任务书。
**验收结果**：
- `paths.py images_dir` = `<sdk_dir>/images`（`.dadao/images`）；`check-dirs`/`check-tasks`/`check-knowledge-refs`/`check-patch-tree` 均 rc=0（patch-tree: 13 组 519 patches OK）。
- 完整构建（`build.sh --kernel`，rc=0）：五个产物均在 `.dadao/images/`（rootfs.erofs/sd.img/manifest.json/initramfs.cpio/vmlinux）；构建树无 `image/`、无 rootfs.erofs/sd.img（`find` 为空）。
- 迁移前后 sha256 不同（erofs `f63a…→1a40…`、sd `ca64…→164b…`），逐项解释：清单 519 条 entries 仅 `usr/lib/os-release`（116 B）不同——其 `VERSION=2025.02.20-1-g<buildroot 补丁树本地提交>` 内嵌 buildroot 运行时克隆的补丁提交短 id（基线 add8f765；本轮共享树先按 E5 重放得 697be652，`m23-userland-005` 合入 5 补丁集后又变 b3af38fe）。同一构建树另用 `--out` 再建一次，四产物与 `.dadao/images` **逐字节相同**（cmp rc=0）；boot initramfs 与基线逐字节相同。vmlinux 每次重建字节不同（内核 UTS_VERSION 内嵌构建时刻，先于本任务存在，非落点问题）。
- QEMU Vast 默认路径启动：guest_status=0；`/dev/dadao-blk0 on / type erofs (ro,…)`、`tmpfs on /tmp`、`tmpfs on /var`。
- 可达 FAIL（独立 phase 目录）：清零 sd.img 前 4 KiB ⇒ `image/sd-sha256`、`image/sd-erofs-segment` FAIL，`boot.py` rc=1（`cannot find valid erofs superblock`）；备份 md5 `f337c635…` 还原后门控 PASS=15 FAIL=0。
**新发现/坑**：共享构建树的 buildroot 克隆会在补丁/工具链变化后过期（旧 patch `da0` vs llvm-readelf 打印 `DADAO`，`check-bin-arch` 报 `architecture ... should be "da0"`）；`--buildroot-src` 直用会跳过 `apply_series`，应走默认路径按 E5 收敛。buildroot 的 `usr/lib/os-release` 内嵌补丁树本地 commit 短 id，重放/合入补丁集即改变镜像字节，与产物落点无关。内核 `vmlinux` 不可跨次复现：`strings` 显示 UTS_VERSION 内嵌构建时刻（`#N <date>`），每次重建必变；EROFS/sd.img 因 `-T 0` 不受影响。
**遗留问题**：分支已 fast-forward 到 master `26a95d68c`（无新增提交，含 `m23-userland-005` 合入），以消除共享 buildroot/chipyard 补丁树与本分支旧基线的漂移（未对齐前 `check-patch-tree` 报 15→4 problems，对齐后 523 patches OK）。

## 审阅记录

#### 第 1 轮 engineer 自审

**审查范围**：manifest + `paths.py`/`check_dirs.py`、`build.sh`/`make_image.py`/`make_boot_initramfs.py`/`build_boot_kernel.py`/`boot.py`、`check_userland.py`、3 个 README。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| `make_boot_initramfs` 的 manifest.json 写到 `--out`，会覆盖镜像 manifest | ✅已修 | 新增 `--manifest PATH`，`build.sh` 把该 manifest 指回构建树 | 五产物同名共存；check-userland 全绿 |
| `--check-repro` 第二棵构建树会覆盖 images 最终产物 | ✅已修 | `build_tree` 增加 product-out 参数，repro 写回自身构建树再 `cmp` | 代码审查 + 迁移重建 rc=0 |
| 运行期 buildroot 克隆过期（da0 vs DADAO）使 `check-bin-arch` 红 | ✅已修（环境） | 按 E5 在运行期克隆重置到 base 后重放 series（非仓库改动） | 构建 rc=0；patch-tree 519 OK |
| 迁移前后 sha256 不同 | ✅已解释 | 仅 `usr/lib/os-release` 的 buildroot 补丁提交短 id 变 | 清单逐项 diff；同树二次构建逐字节相同 |
| `boot.py` 默认日志目录仍随 sd 父目录（落在 images_dir/boot） | ❌不修 | 任务只要求产物默认路径；日志目录由 `--outdir` 控制 | 证据脚本显式 `--outdir`，产物目录仅 5 个文件 |

#### 第 1 轮 reviewer 验收

**重跑记录**（均在任务 worktree 自行执行；输出为实测，退出码逐条 `echo $?`）：

- 文件面：13 项改动与完成区「修改文件」逐项一致；`git diff --name-only master...HEAD` 无内核/QEMU/gem5/spec/契约路径（`grep` 结果 NONE）。
- `python3 tools/infra/check_dirs.py` ⇒ `check-dirs: PASS` rc=0；`paths.py images_dir` = `…/.dadao/images`，`sdk_dir` = `…/.dadao`，前缀断言 True；`--make` 含 `IMAGES_DIR := …` rc=0。
- 私有根：`DADAO_INSTALL_ROOT=/tmp/opencode/m23-userland-006-reviewer/privroot` ⇒ `images_dir=<root>/images`、`sdk_dir=<root>`；unset 回默认 ⇒ **语义未破坏**。
- 四门控（23:56 首轮）rc=0：`check-dirs` / `check-tasks` / `check-knowledge-refs` / `check-patch-tree`（`13 patch set(s), 523 patches OK`）；收尾复跑时三者仍 rc=0，`check-patch-tree` 转红见下两条。
- 五产物齐（`ls -la .dadao/images`）：rootfs.erofs 3117056、sd.img 3145728、manifest.json 64916、initramfs.cpio 2102692、vmlinux 10314648；构建树 `image/` 不存在，`find` 无 rootfs.erofs/sd.img/initramfs.cpio（仅内核构建树 `linux/vmlinux` 与 buildroot 构建 manifest，属中间物）。
- 默认路径门控 `make check-userland` ⇒ rc=0，`check-userland: PASS=104 FAIL=0 SKIP=1`，打印 `image=/mnt/tao/DADAO-v5/.dadao/images`（PASS/FAIL/SKIP 与完成区一致）。
- 默认启动 `boot.py --engine qemu`（不给 `--kernel/--sd`）⇒ rc=0，`/dev/dadao-blk0 on / type erofs (ro,…)`、`tmpfs on /tmp`、`tmpfs on /var`。
- 覆盖参数仍生效：`--sd <改坏副本>` ⇒ `[FAIL] image/sd-erofs-segment` + `[FAIL] image/sd-sha256`，`PASS=13 FAIL=2 rc=1`，默认 sd md5 不变。
- 独立注入：`truncate -s 0 .dadao/images/sd.img` ⇒ `boot.py` rc=1（`erofs … cannot read erofs superblock`）；`cp`+md5 还原 ⇒ rc=0；五产物 md5 与注入前逐行相同（未用 git 还原）。
- 证据脚本 `.work/evidence/<本任务>/run.sh`：主工作树执行实测 **rc=2 拒跑**；重跑 rc=0，`PASS=26 FAIL=0`。首跑 24/2（`SETUP ERROR: missing user-gem5 binary` rc=2）＝另一会话并发 `make build-gem5` 使 `gem5.opt` 短暂缺失，环境干扰，有据重试 **1/3**。
- 确定性：`build.sh --skip-target --out <临时目录>` rc=0，rootfs.erofs/sd.img/manifest.json/initramfs.cpio 与 `.dadao/images` `cmp` 全 identical，images 未被改写。
- `make check-patch-tree`：**23:56 rc=0（`13 patch set(s), 523 patches OK`）**；**00:15 起 rc=2 / 脚本 rc=1（2 次复跑同错）**，错误集恰 2 条，全在 `llvm-project` `DADAOSubtarget.cpp`（⑨ HEAD diff 与补丁不符、⑥ patched-index 与源树不符）。
- 该红的根因（实测）：`00:07:40 5098c533e m23-llvm-002 合入` 改了 `components/llvm-project/patches/.../DADAOSubtarget.cpp.patch`+`changelog.md`，共享源树 `00:07:44` 同步；分支 `932d0649c` 基于 `26a95d68c`，`git log HEAD..master` 含 4 个新提交 ⇒ 旧补丁 vs 新源树。**对照**：同一共享源树在 master（`3578d4850`）连续 3 次 rc=0、`523 patches OK`；`git diff 26a95d68c..HEAD -- components/` 为空 ⇒ 错误输入与分支基线逐项相同，**非本任务改动引入**（属共享工作树被并发推进的环境红）。
- 快照对账：验收前 `git status --porcelain -uall` 为空；本轮仅新增本审阅记录；`.dadao/images` 五产物 md5 前后一致，审查产生的 `images/boot/`（默认 `--outdir` 落点）已清除，产物目录回到 5 个文件。

**约束核验**：改动限允许的 13 文件；未 commit/push；注入用 `cp`+md5；未迁移/复制既有 `.work` 产物（本轮重建为 `--out` 到临时目录，`cmp` identical）；无内核/QEMU/gem5/spec/契约改动。

**findings（均非阻断，交 architect 收尾）**：① `boot.py` 默认 `--outdir=<sd 父目录>/boot` ⇒ README 默认用法会在 `.dadao/images/boot/` 落固件+日志；② `make_image.py` 独立运行时 `--log-dir` 默认 = `--out` ⇒ mkfs/fsck 日志会进 images（`build.sh` 已重定向，主链路不受影响）；③ 完成区/自审表写 `519 patches OK`，实测 `523 patches OK`（数字笔误）；④ ADR-0016 未记 `.dadao/images` 新键、Makefile 未加 `IMAGES_DIR` 变量；⑤ `make_boot_initramfs.py --out` 仍必需（不在任务书默认路径清单内，主链路由 build.sh 传参保证）。

**KNOWN-RED（环境/基线，非交付物缺陷）＋合入前阻断项**：`check-patch-tree` 在本分支当前基线下为红。阻断项：**architect 合入前把分支同步到 master 后复跑 `make check-patch-tree`，须 rc=0 且 `523 patches OK`**；engineer 无提交权，不需改任何实现代码。此红是否随合入自然消解，由 architect 终审定夺。

**判决：Accepted** —— 除上述环境红外，验收命令块在本轮独立重跑下全部通过（四门控 23:56 全 rc=0、`check-userland` rc=0 `PASS=104 FAIL=0 SKIP=1`、默认启动 rc=0、注入→红→还原→回绿、证据脚本 26/26、私有根语义与覆盖参数均验证），硬约束无违反。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未判决，任务状态「待验收」）
- 提交号：`a54ed78fa`（`WIP: m23-userland-006 镜像产物落 .dadao/images`）
- 文件集对账：完成区「修改文件」13 项与 `git diff --cached --name-only` 逐项一致，无漏提/多提/越界；无未暂存/未跟踪残留。
- 抽核（独立）：`make check-dirs` rc=0；`python3 tools/infra/paths.py images_dir` = `sdk_dir`+`/images`（`.dadao/images`，前缀断言 OK）；`.dadao/images` 五产物齐（rootfs.erofs/sd.img/manifest.json/initramfs.cpio/vmlinux）；构建树无 `image/`、无 rootfs.erofs/sd.img/initramfs.cpio 残留（仅内核构建树中间 `linux/vmlinux`）；`check_userland.py --help` rc=0 且 `--sd/--kernel/--image-dir` 覆盖参数保留。
