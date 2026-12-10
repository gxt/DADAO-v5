# Buildroot（userland/buildroot）

M23 的 **rootfs 组装系统**：Buildroot 上游（2025.02.20 LTS，官方 GitLab）负责把
`userland/busybox` + musl + 本仓 clang 工具链组装成镜像；决策见 `ADR-0071`（D1/D2）。

## 上游在哪

- **本目录不是上游源码树**（`ADR-0071 D2`：不建 `components/buildroot`）。上游只存在于
  运行期的 `.cache/buildroot.git`（裸镜像）与 `.work/source/buildroot`（一次性工作树），
  由 `make fetch` / `python3 tools/infra/fetch.py` 建立（`shallow = true`，`--depth 1`
  取 tag `2025.02.20`）。
- 版本锁定只在 `manifests/components.lock.toml` 的 `buildroot` 条目（`repository` /
  `commit` / `shallow_ref`），本目录不重复记录版本。

## 补丁树（与 components 同规）

`patches/` + `series` 沿用 `components/<c>/` 的**同一套**管理机制，只是落点在 `userland/`：

- 形态：`patches/<上游相对路径>.patch`（一文件一补丁、纯镜像），清单 `series`
  一行一个、按路径字典序；manifest 的 `patch_dir` / `patch_series` 指向本目录。
- 规范正文：`docs/Process-01-组件补丁组织与构建编排.md`；导出用
  `tools/infra/make_patch.py buildroot`（从私有源树生成，**禁手改 `.patch`**），
  应用用 `apply_series.py`，校验用 `check_patch_tree.py`（三者不区分
  `components/` 与 `userland/`，路径全取自 manifest）。
- **现状**：空补丁集首态（`series` 零条目 + `patches/.gitkeep`），`ADR-0071 D4` 的
  external tree / 外部工具链适配由 `m23-userland-002` 起逐任务落地。

## 目录

| 路径 | 职责 |
| --- | --- |
| `patches/` | 补丁纯镜像（当前仅 `.gitkeep`） |
| `series` | 补丁清单（当前零条目） |
| `external/` | Buildroot external tree（M23 后续任务建立，`ADR-0071 D4`） |
| `configs/` | defconfig / 片段（M23 后续任务建立） |
