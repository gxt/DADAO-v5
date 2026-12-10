# m23-userland-006: 镜像产物落 `.dadao/images/`

**模块**：userland
**项目里程碑**：M23
**依赖**：`m23-userland-003`（rootfs/SD 布局）、`m23-integ-001`（`check-userland`）
**可并行分片**：否（构建入口 + 门控路径单点）
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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
