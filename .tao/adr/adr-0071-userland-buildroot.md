# ADR-0071: userland 镜像层（Buildroot 外部树 + userland 补丁树）

**状态**：Accepted（2026-12-10；D1–D6 用户确认）
**日期**：2026-12-10
**关联**：`M23`（`milestones-m23.md`）；`ADR-0036`（代码模型/REL26）；`docs/Process-01`（组件补丁树）；`m23-userland-001`（minifs 迁入 userland）、`m23-linux-001`（内核 cfx_blk 驱动）。
**范围**：M23 的 rootfs 组装层（不做内核、不做 RTL/模拟器实现）。

## Context（背景）

M23 已定：`userland/` 管「把组件组装成可启动镜像」；minifs 已迁入 `userland/images/minifs`；rootfs 用 Buildroot、只读 erofs + tmpfs overlay、user 模式宿主目录直挂、Vast 走 SD + `cfx_blk`（`m23-spec-001`/`m23-qemu-001`/`m23-gem5-002`/`m23-linux-001` 已验证）。

Buildroot 上游无 DADAO 架构；本仓工具链是 clang + musl（非 GCC）。现有 `components/<c>/{patches,series}` + `apply_series`/`make_patch`/`check_patch_tree` 是补丁树唯一管理方式。用户 2026-12-10 追加：Buildroot 上游仓库下载到 `.cache`；Buildroot 与 busybox 的补丁树放在 `userland/`，但**沿用 components 的同一套补丁树管理**。

## Decision（决策）

- **D1 版本与来源**：Buildroot 用 **2025.02.20 LTS**，官方 GitLab 仓库 `https://gitlab.com/buildroot.org/buildroot.git`，pin commit **`3eae9c69c08fe743b695566ef4813472d2e40631`**（tag `2025.02.20`）；浅取该 tag；上传镜像到 `.cache/buildroot.git`。
  - **勘误（2026-12-10，m23-infra-004 实现期）**：上文 `3eae9c69…` 是**注解 tag object**（`git ls-remote` 的 tag 行），不是 commit；`manifests/components.lock.toml` 实际记的是 peeled commit **`2f9129e7909bff6d78ae8cfda3d0e73503dfcac6`**（`^{}` 剥离后的 commit，与 qemu/linux/ltp 同例）。`apply_series` 按 peeled commit 与 HEAD 比对，tag-object pin 会被 `head == base` 字符串比较拒绝。本决策其余内容不变。
- **D2 目录归属**：**不建 `components/buildroot` 源码目录**；上游只存在于 `.cache`/`.work/source/buildroot`。Buildroot 的补丁树在 `userland/buildroot/{patches,series}`，用与 components 相同的 `apply_series`/`make_patch`/`check_patch_tree` 机制（manifest 的 `patch_dir`/`patch_series` 指向 userland）。
- **D3 busybox 迁移**：`components/busybox` → **`userland/busybox`**（`patches/`、`series`、`config.min`、README、changelog 原样迁移），manifest 路径改指 `userland/busybox`；构建入口 `tools/linux/build_busybox.py` 与门控引用同步。
  - **勘误（2026-12-11，`m23-userland-009` 实现期；用户裁定）**：构建入口迁至 **`userland/busybox/build.py`**（原 `tools/linux/` 下的脚本），与补丁树/config 同处；门控/导入引用同步改指新路径。文件深度不变、构建行为不变。本决策其余内容不变。
- **D4 rootfs 形态**：Buildroot **external tree** 放 `userland/buildroot/external/`；external toolchain = 本仓 clang + musl sysroot（GCC 风格 wrapper/探测适配由实现任务评估）；**Buildroot 不编内核**（用现有 vmlinux）；产物 = **只读 erofs** + `/init` 挂载 tmpfs overlay（`/tmp`、`/var`）；按 manifest 逐文件 sha256、禁构建时间戳。
- **D5 首期包集合**：busybox（复用 `userland/busybox` 源码/补丁/`config.min`）+ 动态 musl + 可自由再分发的负载（coremark/embench/自建 C/C++）；**不做在线包管理**。
- **D6 验收载体**：QEMU user / gem5 SE **直接挂载 Buildroot 输出目录**（不产生块设备）；QEMU/gem5 **Vast 用 SD 原始镜像 + `cfx_blk`** 启动 rootfs。FPGA 侧 buildroot/rootfs 不在本 ADR 范围（后续里程碑）。

## Rationale（理由）

- **为什么 pin LTS 2025.02.20**：LTS 线仍在维护（20 个补丁版），且 custom arch/外部工具链这类侵入式补丁的返工面最小；GitLab 为官方源，tag commit 可复现。
- **为什么上游只进 `.cache`、不建 components/buildroot**：Buildroot 是「一次性出镜像的构建系统」，不是被我们链接的库/工具；把它当普通组件而长期维护 `components/buildroot` 源码树收益低。但补丁树仍需审计与机械校验，故沿用 components 的补丁管理，只是落点在 `userland/`。
- **为什么 busybox 迁入 userland**：busybox 是镜像组装的一部分（applet 集合、`/init` 形态由 userland 决定），其补丁/配置应与 rootfs 配方同处；迁移不改变补丁内容与构建方式。
- **为什么 user 模式不产生块设备**：user 模式（linux-user/SE）本质是宿主进程 + 宿主文件系统；强行塞块设备反而偏离验收目的（真实程序/动态链接），Vast 才验证 SD + `cfx_blk`。

## 被否方案

- ① Buildroot 跟 `.x` 分支漂移（不可复现）。
- ② 建 `components/buildroot` 并把它当普通组件长期维护（收益低、与「组装层」定位冲突）。
- ③ busybox 留 `components/`（补丁树与镜像配方分处两地，违背用户 2026-12-10 口径）。
- ④ Buildroot 编内核 / 自带 GCC 工具链（DADAO 无 GCC 后端；内核已有组件与门控）。
- ⑤ rootfs 用可写 ext4（用户已选只读 erofs + tmpfs overlay）。

## Consequences（影响）

- **正面**：补丁树、镜像配方、manifest 同处 `userland/`，审计链清晰；Buildroot 上游可缓存/离线；user 模式与 Vast 两条验收路径明确。
- **负面/约束**：需改造/确认 `apply_series`/`check_patch_tree`/`manifest_check` 对 `patch_dir` 在 `userland/` 的支持（manifest 已参数化，预期无需改逻辑，但需实测）；Buildroot 的 GCC 风格工具链探测对 clang 的适配是主要风险，需在任务内先做最小验证；`components/busybox` 迁移会影响工具/文档引用与历史任务书（历史不改写）。
- **不变**：`spec/`、`.tao/contracts/`、版本号零改动；`components/` 继续承载工具链/模拟器/内核等真正被链接的组件。

## 状态说明

2026-12-10 用户确认本方案（对话「可以」）后立此 ADR；D1–D6 均按上述口径。实现任务：`m23-infra-004`（迁移/接入）、`m23-userland-002`（Buildroot 外部树/工具链/最小 rootfs）、`m23-userland-003`（erofs 镜像/init/overlay/SD 布局）、`m23-integ-001`（端到端）。
