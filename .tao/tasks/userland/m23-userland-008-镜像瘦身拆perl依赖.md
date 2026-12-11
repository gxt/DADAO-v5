# m23-userland-008: 镜像瘦身（拆 coremark-pro 的 target perl 依赖）

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-004`（rootfs 71 MB、coremark-pro 拉入 perl 的证据）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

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
