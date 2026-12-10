# Buildroot（userland/buildroot）changelog

列表式（不用表格）+ 按里程碑分节；体例见 `docs/Process-01`，形态由 L1
`check-component-changelog` 校验。

## M23

- **2026-12-10 `m23-infra-004`**
  - 摘要：**建立 Buildroot 补丁树空首态**（`ADR-0071 D1/D2`）：`patches/.gitkeep` + `series` 零条目（合法首态，`docs/Process-01`「空补丁集首态」）；manifest 新增 `buildroot` 条目（GitLab `buildroot.org/buildroot`，tag `2025.02.20` → peeled commit，`shallow = true`），`patch_dir`/`patch_series` 指向本目录。上游只在 `.cache`/`.work/source`；external tree 与外部工具链适配由后续任务落地。
  - 执行者：engineer
