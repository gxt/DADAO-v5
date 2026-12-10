# m23-infra-004: userland 迁移与 Buildroot 接入（锁/补丁树/fetch）

**模块**：infra
**项目里程碑**：M23
**依赖**：`ADR-0071`（Accepted）、`m23-userland-001`（userland 骨架）
**可并行分片**：否（共享 manifest/tools，串行）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始

## 背景

`ADR-0071` 定：Buildroot 上游（2025.02.20 LTS，GitLab，commit `3eae9c69…`）只进 `.cache`；Buildroot 与 busybox 的补丁树放 `userland/`，沿用 components 同一套管理。本任务只做「迁移 + 接入」，不做 rootfs 配方。

## 目标

1. `git mv components/busybox userland/busybox`（`patches/`、`series`、`config.min`、README、changelog 原样迁移）；更新所有**活文件**引用（`tools/linux/build_busybox.py`、`tests/unit/linux/check_k6.py`、`tests/ee-system/**`、Makefile 帮助、`manifests/components.lock.toml` 的 `patch_dir/patch_series`）；历史任务书/归档不改写。
2. 在 `manifests/components.lock.toml` 增 `buildroot` 条目：`repository = https://gitlab.com/buildroot.org/buildroot.git`、`commit = 3eae9c69c08fe743b695566ef4813472d2e40631`、`shallow = true`、`shallow_ref = "2025.02.20"`、`patch_dir = "userland/buildroot/patches"`、`patch_series = "userland/buildroot/series"`、`role`；**不建 `components/buildroot`**。
3. 建 `userland/buildroot/{patches,series,README.md}`（series 可先空；README 写「补丁树与 components 同规、上游只在 .cache/.work/source」）；确认 `manifest_check`/`check_patch_tree`/`apply_series` 接受 `userland/` 路径（若逻辑硬编码 `components/`，按最小改动参数化并补门控）。
4. 跑 `fetch.py buildroot`（GitLab 浅取 tag；下载源已由用户 2026-12-10 认可）；记录 `.cache/buildroot.git` 的 commit/tag；`apply_series buildroot` 到共享源树（`owner=main-session`），`check-patch-tree --source-state buildroot` OK（0 patch 时也应通过或明确 N/A）。
5. 不改 spec/契约/内核/模拟器；不改 QEMU/gem5 实现。

## 验收标准（逐条贴真实 rc/输出）

1. 全仓活文件 `components/busybox` 0 命中（历史归档/任务书豁免）；`userland/busybox` 的 `patches/series/config.min` 与迁移前逐字节一致（md5 对账）。
2. `make build-busybox` rc=0，产物与迁移前 md5 相同（同一工具链）；`make check-linux-k6` rc=0（111/111，与基线同）。
3. `fetch.py buildroot` rc=0，`.cache/buildroot.git` 的 tag/commit 与锁一致；`apply_series buildroot` rc=0。
4. `make check-patch-tree`（含 buildroot 段）0 problem；`make check-manifests-guard`/`check-dirs`/`check-tasks`/`check-knowledge-refs` rc=0。
5. **可达 FAIL ≥2 路**：① 把 busybox 补丁路径改回 `components/` ⇒ 门控/构建红；② 把 Buildroot commit 改错 ⇒ `fetch`/`check-patch-tree` 红；均 `cp`+md5 还原后回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 共享源树写者只由本任务/主会话持有；组件补丁导出用私有树 + `make_patch`，禁手改 `.patch`。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-infra-004/`。

## 待裁定

（无，按 ADR-0071；若工具改造超出「路径参数化」，停下报告）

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
