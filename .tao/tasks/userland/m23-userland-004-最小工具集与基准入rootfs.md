# m23-userland-004: 最小工具集与可再分发基准入 rootfs

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-003`（erofs + overlay + SD 布局）、`m23-integ-001`（`make check-userland`）
**可并行分片**：否（同一 Buildroot 外部树）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

用户 2026-12-10 要求 rootfs 带真实构建工具（至少 make），并用**可自由再分发**的负载替代 SPEC。当前 target 仅 3.2 MB（busybox + musl + coremark/embench/自建 C/C++）。SPEC 后置；ssh/sshd 本轮不做（用户 2026-12-10 裁定）。

## 目标

1. `dadao_vast_defconfig` 增加：`BR2_PACKAGE_MAKE`、`BR2_PACKAGE_BASH`、`BR2_PACKAGE_COREUTILS`、`BR2_PACKAGE_UTIL_LINUX`、`BR2_PACKAGE_FILE`、`BR2_PACKAGE_WHICH`、`BR2_PACKAGE_TAR`、`BR2_PACKAGE_GZIP`、`BR2_PACKAGE_XZ`、`BR2_PACKAGE_ZSTD`，以及可再分发基准 `BR2_PACKAGE_DHRYSTONE`、`BR2_PACKAGE_WHETSTONE`、`BR2_PACKAGE_LMBENCH`、`BR2_PACKAGE_COREMARK_PRO`、`BR2_PACKAGE_STRESS_NG`。
2. 重建 rootfs（erofs + sd.img + manifest），记录 target 体积变化；保持**只读 erofs + `/tmp`、`/var` tmpfs**，不引入 ssh/网络设备。
3. 在 QEMU user、QEMU Vast、gem5 FS 各抽验至少 1 个新负载；`make check-userland` 保持绿。

## 验收标准（逐条贴真实 rc/输出）

1. defconfig 实测包含上述符号；`.config` 与 target 文件对应（`make --version`、`bash --version`、`tar --version`、`file --version` 等）。
2. 新基准至少各跑 1 次 rc=0（dhrystone / whetstone / lmbench / coremark-pro / stress-ng 抽验可执行性；完整跑批不要求）。
3. rootfs 重建 rc=0；`manifest.json` 与 target 对账 0 differing；`sd.img[0:erofs]` 与 `rootfs.erofs` 逐字节相同；记录新体积。
4. `make check-userland` PASS/FAIL/SKIP 与改动前基线对比（FAIL=0；新增用例可加）。
5. **可达 FAIL ≥1**：从 defconfig 删 `BR2_PACKAGE_MAKE` ⇒ 重建后 target 无 `make`、断言红；还原（`cp`+md5）后回绿。
6. `check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-patch-tree` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 只改 `userland/buildroot/**`、`userland/images/rootfs/**`（如需）、`tests/`（如需增用例）与本任务书；不改内核/QEMU/gem5/spec/契约；不 commit、不 push。
- 临时目录 `/tmp/opencode/m23-userland-004/`；构建用后台并留 `*_EXIT`。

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
