# 项目里程碑

> **项目里程碑 = M23**（M23 台账的唯一断言；`check-milestones-fresh` 按本断言把任务号路由到本页）

> **本页只维护 M23 任务台账**：历史任务见 `.tao/archive/`；当前讨论/规划见 `.tao/knowledge/discussing.md`。

> **M23 定位（用户 2026-12-08 裁定）**：**userland（用户态软件包与镜像）**。
> ① **组装层**：仓根 `userland/` 管「把一组组件组装成可启动镜像」——包选择、FHS 布局、init 形态、打包脚本、镜像配方与 manifest；只**引用** `components/<c>` 产物，**不复制补丁**。
> ② **两个产物**：**minifs**（ramfs/initramfs，常驻内存，验「核与 ISA 对不对」；Tiny/Vast 均可用）与 **rootfs**（块设备镜像，验「真实程序能不能跑」；仅 Vast）。
> ③ **构建方式**：rootfs 用 **Buildroot**（external toolchain = 本仓 clang + musl sysroot；新增 DADAO 大端 arch）；minifs 沿用现有确定性脚本。
> ④ **rootfs 形态**：**只读 erofs + tmpfs overlay**（掉电安全、无需 fsck；`/tmp`、`/var` 在 overlay 上）。
> ⑤ **载体方向**：QEMU/gem5 **user 模式（linux-user / SE）直接挂载宿主目录**；**Vast 块设备走 SD 卡 + `cfx_blk`**（块设备层，名称已定；**编号 / 寄存器 / 命令语义 / 数据通路均未定**），与 FPGA 对齐；**不采用 virtio**。
> **已定边界（用户 2026-12-08）**：
> - minifs **迁移到 `userland/images/minifs`**，**不新增向量**、保留 4 MiB 上限，`check-linux-k6` 改指向后仍绿。
> - 首个真实负载 = **可自由再分发**（coremark / embench / 自建 C/C++）；SPEC CPU2017 源不可再分发，后置。
> - rootfs 首期只在 **QEMU/gem5**（user 模式 + Vast）验证；**FPGA SD 物理通道不在本册**。
> **`cfx_blk` 已定口径（用户 2026-12-08 逐条裁定）**：
> - 编号 `cfxha = 33`；块设备层（SD 协议在设备侧，QEMU/gem5/FPGA 各自实现）。
> - 扇区大小**由 INFO 上报、可配置**；INFO 返回扇区大小 + 总扇区数 + flags（只读/可移除/写保护）+ 单次最大传输扇区数。
> - 命令集首期 = `INFO / READ / WRITE / FLUSH`，单请求、无队列。
> - **自带 DMA**（改 `spec/DADAO-12 §4.8` 的「不设 per-cfx DMA」）；DMA 地址 56 位 PA、8 字节对齐，长度 = 扇区数 × 扇区大小。
> - 完成通知 = 状态位（BUSY/DONE/ERROR）+ `cg16` 中断（mask/pending/ack，异步进 `cfx_hart`），与 `cfx_pmem` 同构。
> - 错误 = `ERROR` + `ERR_CODE` **分两类 one-hot**（请求错误 / 介质错误）。
> **未定（立任务前逐个裁定，见 `discussing.md`）**：`cfx_blk` 寄存器表细节与 DMA/D-cache 一致性条款、Buildroot 版本与下载源、Buildroot 与 `components/busybox` 的关系、rootfs init 形态与 overlay 结构、内核配置集。
> **前置**：M22 Linux 启动级（minifs 启动到 shell）；musl/busybox 组件已跑通；QEMU `kaiwu-vast` / gem5 FS 可用。

本页分三张**任务表**，**表位置 = 任务状态**（不另设状态列）：

| 表 | 收录 | 列 |
| --- | --- | --- |
| 待开始（未开工） | 尚未派单的 `待开始` | `编号` / `预估时间` / `一句改动` |
| 进行中（已派单） | 已派单未合并：`待开始`（实现中）、`待验收`、`待返工` | `编号` / `派单时间` / `预估时间` / `一句改动` |
| 已验证 | `已验证` | `编号` / `完成时间` / `一句改动` |

## 待开始（未开工）

| 编号 | 预估时间 | 一句改动 |
| --- | --- | --- |
| m23-spec-001 | 8–16 h | cfx_blk（cfxha 33）契约与寄存器表草案：命令/DMA/cg16/错误，版本号待认可 |

## 进行中（已派单：待开始 / 待验收 / 待返工）

| 编号 | 派单时间 | 预估时间 | 一句改动 |
| --- | --- | --- | --- |
| m23-userland-001 | 2026-12-08 22:19 | 4–8 h | userland/ 骨架 + minifs 迁移：脚本迁家、活引用改指向、镜像字节不变 |

## 已验证

| 编号 | 完成时间 | 一句改动 |
| --- | --- | --- |

## 本批说明

- **先只做一件**：`userland/` 骨架与 minifs 迁移（范围与验收都明确、不碰内核/spec）；其余任务等设备功能扩展与 Buildroot 口径逐个定下来再立。
- **顺序约束**：设备功能扩展的命名与语义 → 平台模型 → 内核驱动 → 端到端；Buildroot 组装与 user 模式验收可并行。
- **不在本册**：FPGA SD 物理通道与板级验证（M22）；SPEC 源与许可（后置）。
