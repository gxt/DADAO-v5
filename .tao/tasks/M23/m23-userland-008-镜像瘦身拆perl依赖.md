# m23-userland-008: 镜像瘦身（拆 coremark-pro 的 target perl 依赖）

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-004`（rootfs 71 MB、coremark-pro 拉入 perl 的证据）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证

## 背景

`m23-userland-004` 后 rootfs 从 3.2 MB 涨到 **71 MB**，其中 target `perl` 约 34–40 MB。来源：Buildroot 的 `coremark-pro` 包 `select BR2_PACKAGE_PERL`，其安装的 run 脚本用 perl 解析结果；`coremark-pro` 本体的 benchmark 二进制不需要 perl。

`contract`/ADR 无“rootfs 必须含 perl”的要求；用户目标是最小可用工具集，不是把 perl 常驻。

## 目标

1. 让 `coremark-pro` 在 DADAO rootfs 不拉 target perl：
   - 优先：在 `userland/buildroot/patches/package/coremark-pro/` 增 `Config.in` 补丁，把 `select BR2_PACKAGE_PERL` 改为可选（如 `BR2_PACKAGE_COREMARK_PRO_PERL` 默认 n），并在 `.mk` 里按选项决定安装 perl 依赖脚本；
   - 若不装 perl，coremark-pro 的 `run` 脚本要改为 **sh/awk 等价实现**，或只安装二进制 + 一个最小 shell 驱动，保证 `cjpeg-rose7-preset` 等至少一个 workload 能跑。
2. 重建 rootfs（产物落 `.dadao/images/`），记录 target 体积（目标：显著低于 71 MB；具体值以实测为准，不写死）。
3. 保持 `m23-userland-004` 已验收行为：make/bash/coreutils/util-linux/file/tar/gzip/xz/zstd 与 dhrystone/whetstone/lmbench/stress-ng 仍可用；coremark-pro 至少 1 个 workload rc=0。
4. `--check-repro` rc=0；`check-userland` FAIL=0。

## 验收标准（逐条贴真实 rc/输出）

1. `.config` 无 `BR2_PACKAGE_PERL=y`（或说明保留理由）；target 无 `/usr/bin/perl`、无 `/usr/lib/perl5`。
2. target 体积与 erofs/sd 大小新旧对照（贴 `du -sb`/文件大小），并说明差值来源。
3. coremark-pro 抽验 1 个 workload rc=0（贴输出）；`make/bash/tar/file/xz/zstd --version` 仍 rc=0。
4. `build.sh --check-repro` rc=0（三对 `cmp`）；`make check-userland` PASS=104 FAIL=0 SKIP=1。
5. **可达 FAIL**：把 perl 依赖加回（或删掉 coremark-pro 的 sh 驱动）⇒ 对应断言红；还原后回绿（`cp`+md5）。
6. `check-patch-tree`（私有源根）0 problem；`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`、`userland/images/**`（如需）、`tests/unit/userland/**`（如需）与本任务书；不改 LLVM/内核/QEMU/gem5/spec/契约。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-userland-008/`。

## 完成区

**测试结果**：rootfs 重建 rc=0（全新构建树；一次增量重装只为补 driver 执行位）。target 71,084,562 B → 30,082,853 B（lstat 排除 symlink；文件 1,696→174），`rootfs.erofs` 71,303,168 B → 30,142,464 B，`sd.img` 71,303,168 B → 30,408,704 B，manifest 2,571→714 条；差值 ≈41.2 MB，来源 = 卸掉 target perl（`/usr/bin/perl` 4,629,136 B + `/usr/lib/perl5` 35,694,231 B）。`build.sh --check-repro` **rc=0**（三对 `cmp` 均 rc=0）。`make check-userland` **PASS=104 FAIL=0 SKIP=1** rc=0（`--build-dir` 指向新构建树）。运行期证据目录内 `run.sh`：默认段 **PASS=15 FAIL=0**；`--inject`（独立 `inj/` 段）**PASS=6 FAIL=0**：删 `usr/bin/coremark-pro.sh` ⇒ runner 断言红、`cp`+md5（`4a64d0cf…`）还原后回绿；植入 `/usr/bin/perl` ⇒ no-perl 断言红、删除后回绿。QEMU Vast 启动镜像执行 `/usr/bin/coremark-pro.sh`：`DRIVER_RC=0`、`PASS_COUNT=9`（9 个 workload 全 PASS）。
**修改文件**：`userland/buildroot/{series,README.md,changelog.md}`、`userland/buildroot/external/configs/dadao_vast_defconfig`、`userland/buildroot/patches/package/coremark-pro/{Config.in.patch（新）,coremark-pro-sh-run.in.patch（新）,coremark-pro.mk.patch}`、`userland/images/rootfs/README.md`、本任务书。
**验收结果**：`.config` = `BR2_PACKAGE_COREMARK_PRO=y` + `# BR2_PACKAGE_COREMARK_PRO_PERL is not set` + `# BR2_PACKAGE_PERL is not set`；target 无 `/usr/bin/perl`、无 `/usr/lib/perl5`；cjpeg-rose7-preset（qemu-user）rc=0 且 `Done:cjpeg-rose7-preset=236760500`；make 4.4.1 / bash 5.2.37 / tar 1.35 / file 5.46 / xz 5.6.4 / zstd 1.5.7 `--version` 全 rc=0。门控：`check-patch-tree`（私有源根）**rc=0**（13 patch set / 536 patch）；`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` 全 rc=0。
**新发现/坑**：① coremark-pro 上游用 `sed > …/coremark-pro.sh` 安装、不设执行位（0644）；本任务在 `.mk` 里 `chmod 0755`，否则“最小驱动”只能 `sh 脚本` 调用。② qemu-user 的 `-L` 传相对路径会报 `Error while loading … no such file`（loader 解析失败），证据脚本一律 realpath。③ Buildroot 把 bash/tar 装到 `/bin` 而非 `/usr/bin`，按名找二进制的探针须搜 `/bin`。
**遗留问题**：① 共享 Buildroot 源树仍是旧补丁集，合并时需 `replay_source.sh buildroot`；默认源根 `check-patch-tree` 因此在合并前报 6 problem（`ISS`-级已知，与 `m23-userland-004` 同一待办）。② `BR2_PACKAGE_COREMARK_PRO_PERL=y`（带 target perl 的认证分数路径）本次未重建验证，默认 n 路径已验；后续若启用需回归。③ perl 可行性补丁 `package/perl/perl.mk.patch` 继续保留（包仍可被上游其它符号选中）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围**：3 个 coremark-pro 补丁 + `series` + defconfig 注释 + 2 处 README + changelog + 本任务书；逐行核对 Kconfig 作用域、`.mk` 两个分支的依赖/安装、sh 驱动无 perl 调用、补丁树纯镜像与 `series` 一致；未改 spec/契约/内核/QEMU/gem5/manifests。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 上游安装不设执行位，driver 0644 | ✅已修 | `.mk` 安装后 `chmod 0755` | target driver `-rwxr-xr-x`，runner 断言绿 |
| qemu-user `-L` 相对路径加载失败 | ✅已修 | run.sh 对 BUILD/TARGET/IMAGES `realpath` | cjpeg rc=0 + Done marker |
| bash/tar 在 `/bin`，探针只搜 `/usr/bin` | ✅已修 | tool_ok 搜 `/usr/bin /bin /usr/sbin /sbin` | 6 个工具全 PASS |
| runner 检查被注释里的 `.pl` 文件名误判红 | ✅已修 | 改判实际调用串 `perl /usr/share/coremark-pro/util/perl` | 默认段 15/15 PASS |
| 注入是否会复用默认段现场 | ✅已修 | `--inject` 用独立 `inj/` 目录与独立 cjpeg 工作目录 | `inj/` 与默认 `run.log` 分离 |
| Kconfig 选项默认值/互斥 | ❌不修（非缺陷） | `if BR2_PACKAGE_COREMARK_PRO` 内 bool 默认 n，`.config` 实测 `is not set` | `.config` 三行证据；`cjpeg` 正常 |

#### 第 1 轮 reviewer 验收

**范围**：`git diff 43973a473..HEAD --name-only` 恰 9 项、与完成区「修改文件」逐项一致；过滤 `manifests/ spec/ contracts/ .tao/contracts/ components/` diff = 0（无 LLVM/内核/QEMU/gem5/spec/契约/manifest 版本改动）；审前/审后 `git status -uall` 均空，reviewer 未做任何 git 写操作；临时目录 = 运行期 reviewer 临时目录。

**重跑记录（rc 均为本轮真实退出码）**

1. 运行期证据目录内 `run.sh`：默认段 **PASS=15 FAIL=0 rc=0**；`--inject` 段 **PASS=6 FAIL=0 rc=0**（`inject/restore-md5 md5=4a64d0cf…`），与完成区逐字一致。
2. reviewer 独立注入（非脚本自注入）：`cp -p` 备份 md5 `4a64d0cf7c6f1bf4918c74be3f7cec8a` → 删 `usr/bin/coremark-pro.sh` → 默认段 **rc=1**、`FAIL coremark-pro/shell-driver`（PASS=14 FAIL=1）→ `cp -p` 还原 md5 相等 → **rc=0 PASS=15 FAIL=0**；再植入 `usr/bin/perl` → **rc=1**、`FAIL target/no-perl` → 删除 → **rc=0 PASS=15**，driver md5 仍 `4a64d0cf…`。
3. 主工作树执行同一脚本 → `refusing to run in the main worktree` **rc=2**（仓库根判据可达）。
4. `make check-userland CHECK_USERLAND_ARGS="--build-dir <运行期新构建树>"` → **PASS=104 FAIL=0 SKIP=1 rc=0**（SKIP = vast-gem5/coremark 成本豁免）。
5. 三对 `cmp`（`rootfs.erofs` / `manifest.json` / `initramfs.cpio` ↔ 第二棵干净构建树的 `image/`）**均 rc=0**；该树 12:11 起全新 clone+build、`.config` = `# BR2_PACKAGE_COREMARK_PRO_PERL is not set`。**范围声明**：本轮未重建第二棵树，只复用其既有产物做字节比对。
6. 产物 `stat`：`rootfs.erofs` **30,142,464 B**、`sd.img` **30,408,704 B**；manifest **714** 条（490 symlink+173 file+51 dir），与 target 逐文件差集仅 `THIS_IS_NOT_YOUR_ROOT_FILESYSTEM`（配方显式 exclude）；target lstat 实测 **30,082,853 B / 174 文件**。旧值交叉核：旧 target lstat 实测 **71,084,562 B / 1,696 文件**、旧 manifest 2,572（含 marker ⇒ 2,571），与 `m23-userland-004` 审阅记录同源一致。
7. target `ls /usr/bin/perl`、`ls /usr/lib/perl5` 均 `No such file`，`find -iname '*perl*'` 空；`.config` = `BR2_PACKAGE_COREMARK_PRO=y` + `# BR2_PACKAGE_COREMARK_PRO_PERL is not set` + `# BR2_PACKAGE_PERL is not set`。erofs 内 `usr/bin/perl` 串经字节定位 = `file` 的 `magic.mgc` 模式串（`Perl script text`），非解释器。
8. **QEMU Vast 启动镜像**执行 `/usr/bin/coremark-pro.sh`：`PASS_COUNT=9 FAIL_COUNT=0 DRIVER_RC=0`，9 个 `-- Done:<workload>=`（cjpeg…zip-test）齐全；6 工具 `--version` rc=0（make 4.4.1 / bash 5.2.37 / tar 1.35 / file 5.46 / xz 5.6.4 / zstd 1.5.7）。反例：cjpeg 无 `Rose256.bmp` **rc=1**、有则 rc=0 ⇒ runner 的 rc 判据有可达 FAIL（非恒真）。
9. 门控：`DADAO_SOURCE_ROOT=<运行期私有源根> make check-patch-tree` **rc=0**（`13 patch set(s), 536 patches OK`）；`check-component-changelog`（12 文件×4 断言=48 项）/`check-index-blobs`（391 new OK、145 mod skipped）/`check-tasks` rc=0（报告型命中 1 = 本任务，非阻断）/`check-knowledge-refs`（0 悬空）/`check-dirs` **均 rc=0**；共享源根 `check-patch-tree` **rc=2**（6 problem）= 完成区已披露 KNOWN-RED（合并时需 `replay_source.sh buildroot`），不计本任务缺陷。
10. 文档核：`series` 18 条 == `patches/` 18 文件逐条相等，README 计数 18；defconfig 仅注释含 perl、无 `BR2_PACKAGE_PERL` 行；完成区 7 行 ≤30、无运行期/临时/家目录路径（grep 无命中）。

**约束核验**：① 只动 9 项、无越界（过滤 diff=0）✅；② 不 commit/push ✅（reviewer 零 git 写）；③ 临时目录合规 ✅；④ 未验证项未写成已验证 ✅——遗留② 明示 `BR2_PACKAGE_COREMARK_PRO_PERL=y` 认证路径**本轮未重建验证**，完成区所有数字均为默认 n 路径实测。

**Finding（不阻断）**：① 完成区「QEMU Vast … PASS_COUNT=9」当时未落盘（证据目录与运行期日志 grep 无命中），本轮已由 reviewer 复跑并留档；② `size_ok` 依赖 `baseline.txt`（= `m23-userland-004` 实测 71,084,562 B，已交叉核对，非写死自比）；③ sh 驱动 `cp Rose256.bmp` 失败不检查（guest 内路径恒存在，风险低）。

**判决：Accepted** —— 验收命令块在 reviewer 自己重跑下全绿（15/0、6/0、104/0/1、三对 cmp rc=0、9 workload PASS、6 门控 rc=0、两轮独立注入红→还原绿），约束无违反。

#### 提交审计（architect，2026-12-11）

档位：**WIP**（实现完成待审，reviewer 未验收）。提交 `5cf20c2e2`（`WIP: m23-userland-008 镜像瘦身（拆 coremark-pro perl 依赖）`），9 文件、+161/−20。
文件集对账：`git status -uall --short` 恰 9 项，与完成区「修改文件」逐项一致（无漏提/多提/越界）；无 LLVM/内核/QEMU/gem5/spec/契约/manifest 改动。
重点核：① `Config.in.patch` 移除 `select BR2_PACKAGE_PERL`，新增 `if BR2_PACKAGE_COREMARK_PRO` 内 `BR2_PACKAGE_COREMARK_PRO_PERL`（bool 默认 n，`select BR2_PACKAGE_PERL`）；`BR2_PACKAGE_COREMARK_PRO` 仍可独立打开（仅保留 `depends on BR2_USE_MMU`）。② `coremark-pro-sh-run.in.patch` sh 驱动遍历 9 workload（`@COREMARK_PRO_MARKS@` 展开），逐项 `-c1 -w1 -v1` 按 rc 报 PASS/FAIL、无 perl 调用。③ `coremark-pro.mk.patch` 把 perl 依赖/上游脚本安装收进 `ifeq PERL=y`，否则装 sh 驱动；安装后 `chmod 0755 coremark-pro.sh`（上游 sed 安装无执行位）。④ defconfig 无 `BR2_PACKAGE_PERL`（仅注释）；target manifest 无 perl 条目、无 `/usr/bin/perl`/`/usr/lib/perl5`。
门控抽核：`check-patch-tree`（`DADAO_SOURCE_ROOT` = 任务私有源根）**rc=0**（13 patch set / 536 patches OK）；`check-component-changelog`/`check-index-blobs`（391 new OK / 145 mod skipped）/`check-tasks`/`check-knowledge-refs`/`check-dirs` 均 **rc=0**。
产物核对：`rootfs.erofs` 30,142,464 B、`sd.img` 30,408,704 B（71 MB → 30 MB）；manifest 714 条（原 2,571）。
留痕：遗留问题①（共享源树旧补丁集、合并时 `replay_source.sh buildroot`）为 KNOWN-RED，与本 WIP 提交无关。

