# m20-linux-004: Linux Vast RAM 2 GiB → 1 GiB（ram_size / boot info / 设备树 / 启动契约 / K6-kselftest）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-spec-003`（Vast 几何 1 GiB + `contract-linux-boot`/`linux-boot.yaml` 几何已随 spec 改 1 GiB）
**可并行分片**：否（同改 `arch/dadao` 内核 patch + 启动契约/镜像布局，单组件单写者）
**预估**：4–8 h
**档位**：中改（内核几何 + 契约一致性，复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（私有源树 `private_source.sh linux` + 私有安装根 + 对应门控）

## 背景

Vast PA RAM 由 2 GiB 降为 1 GiB（`m20-spec-003`）。Linux 侧需同步：`arch/dadao` 的 `ram_size`/boot info/设备树（`/proc/iomem`、`memory` 节点、initramfs 落点）仍按 2 GiB 生成。`contract-linux-boot.md`/`linux-boot.yaml` 的几何已由 spec 侧改 1 GiB，本件负责内核代码 + `check-linux-boot-contract` 与 K6/kselftest 镜像布局的一致性复核。

## 范围（据实盘点，凡写 Vast 2 GiB 几何处）

- `components/linux/patches/arch/dadao/` 内 `ram_size`/boot info/设备树/initramfs 落点（`kernel/setup.c.patch`、`mm/init.c.patch`、`include/asm/setup.h.patch` 等，现场 grep 派生，不写死）。
- 启动契约一致性：`check-linux-boot-contract`、`check-config-pins` 的期望几何与 1 GiB 对齐；`contract-linux-boot`/`linux-boot.yaml` 若仍有未改的 Vast 2 GiB 残留（spec 侧遗漏）则本件收口。
- K6/kselftest 镜像布局（若按 2 GiB 铺开，迁 1 GiB 内）。

## 接口规范

- `ram_size` = `0x4000_0000`（1 GiB），三处声明（内核 boot info、设备树 `memory` 节点、启动契约）**一致**；`/proc/iomem` 反映 1 GiB。
- initramfs 落点仍在 1 GiB 内、不越界。

## 验收标准

1. `ram_size` 三处声明一致 = 1 GiB（现场 grep + 对照，禁写死）。
2. 门控 rc=0：`check-linux-boot-contract`、`check-config-pins`（及 `check-component-changelog`）。
3. Vast 上内核启动 + `mm-pfnmap`/`proc-iomem` 相关用例按新 1 GiB 复核（贴 rc）。
4. **注入**（可达 FAIL + 还原回绿）：`ram_size` 回 `0x8000_0000` ⇒ 契约/用例红；`cp` + md5 还原 ⇒ 回绿。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-linux-004`）；不提交 git；只动 `components/linux/**`（+ 若 spec 侧遗漏的契约几何收口，改前报备）；不改 spec 正文/RTL/引擎/qemu/gem5；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **契约几何归属**：`contract-linux-boot`/`linux-boot.yaml` 的 Vast 几何由 `m20-spec-003` 负责；本件只做内核侧 + 一致性复核。若发现 spec 侧遗漏的非几何语义（设备树字段、启动协议），**不顺手改**，登记由用户裁决。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
