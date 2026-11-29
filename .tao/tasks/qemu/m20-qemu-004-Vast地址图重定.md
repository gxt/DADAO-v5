# m20-qemu-004: QEMU kaiwu-vast 地址图重定（BootROM 64 KiB / PA RAM 1 GiB / 10 SRAM / 装载校验）

**模块**：qemu
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值已由用户 2026-11-29 逐条裁定冻结）；窗口表语义（readOnly 集 / 允许入口集）与 `m20-chipyard-004` §接口规范第 2 件对齐（只读其任务书，不依赖其 RTL 合入）
**可并行分片**：否（同改 `dadao-machine.c.patch`，单组件单写者）
**预估**：4–8 h
**档位**：大改（几何 / 装载契约，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有源树 `private_source.sh qemu` + 私有安装根 + 对应门控）

## 背景

用户 2026-11-29 对 `Kaiwu-Vast` 地址空间重定（spec 落 `m20-spec-003`；RTL 落 `m20-chipyard-004`；本件落 QEMU）。`components/qemu/patches/hw/dadao/dadao-machine.c.patch` 现写死：Boot ROM 4 MiB @ `0xffff_ffc0_0000`（复位 = ROM base + `0x3f_0000`）、PA RAM 2 GiB（`DADAO_K0_RAM_SIZE 0x8000_0000`）、`bootrom-image` 尺寸校验 = 恰 4 MiB、SRAM 仅 hmon/smon/pmem。改为新几何。

## 范围

`components/qemu/patches/hw/dadao/dadao-machine.c.patch`（主改动）+ `components/qemu/changelog.md`（M20 追加一条）。

## 接口规范（新几何，照 `m20-spec-003` 逐条落地）

- **BootROM**：**64 KiB** @ `0xffff_ffff_0000`（cfxha 63），复位向量 = **起始** = base（删 `+0x3f_0000` 复位偏移，`bootromReset` = base）。
- **PA RAM**：`[0, 1 GiB)`（`0x4000_0000`，原 `0x8000_0000`）。
- **核内 SRAM**（基址公式 `(cfxha<<42)|0x3FF_0000_0000`）：umon(0) `0x03ff_0000_0000` 64 KiB（新增）、smon(2) `0x0bff_0000_0000` 64 KiB、hmon(3) `0x0fff_0000_0000` 64 KiB、ptw(4) `0x13ff_0000_0000` 8 KiB、cache(5) `0x17ff_0000_0000` 8 KiB、hart(15) `0x3fff_0000_0000` 8 KiB、pmem(32) `0x83ff_0000_0000` **8 KiB（原 64 KiB）**、uart(61) `0xf7ff_0000_0000` 8 KiB、time(62) `0xfbff_0000_0000` 8 KiB、power(63) `0xffff_0000_0000` 8 KiB。若 QEMU 侧存在 core-internal 8 MiB 窗口残留或 `0xffffff010100` 旧入口常量，一并清除。
- **`bootrom-image` 尺寸校验**：`size != rom_size` 报错，`rom_size` = 64 KiB；旧 4 MiB 镜像须**显式拒绝**（报错行写清期望 64 KiB）。
- **装载校验**（`e_entry` / `PT_LOAD` 落点）与新窗口表一致：允许入口 = umon/smon/hmon 各 `base+0x2000`；每条 `PT_LOAD` 整段落**一个**可装载窗口（umon/smon/hmon 或 PA RAM，禁跨窗口）；BootROM 与 7 个 8 KiB SRAM 为只读（宿主 loader 不得写）。

## 验收标准

1. **Tiny 不回归**：Tiny 几何（BootROM 8 KiB / SRAM / 装载）数值不变；相关 Tiny 用例 rc 不回退。
2. **Vast 装载**：64 KiB `bootrom-image` 装载成功（贴 rc=0）；旧 4 MiB 镜像被显式拒绝（贴 rc≠0 + 报错行含期望 64 KiB）。
3. **门控 rc=0**：`check-qemu-forms`、`check-module COMPONENT=qemu`、私有 `check-patch-tree` qemu 段 0 problem、`check-component-changelog`。
4. **注入**（可达 FAIL + 还原回绿）：把 BootROM 尺寸/复位偏移改回 4 MiB（`0xffff_ffc0_0000` + `+0x3f_0000`）⇒ 装载/校验红；`cp` + md5 还原补丁 + 重建 ⇒ 回绿（qemu 二进制 md5 与注入前全等）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-qemu-004`）；不提交 git；只动 `components/qemu/**`（`dadao-machine.c.patch` + `changelog.md`）；私有源树/私有安装根纪律；不改 spec/契约/RTL/gem5/linux/testcases；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **hmon 头区是否对 loader 设下限**：64 KiB mode SRAM `+0x0000..+0x1FFF` 头区（VERSION/MAILBOX/DUMP/SIGNATURE）是否禁 `PT_LOAD` 覆盖，与 `m20-chipyard-004` 待裁定 1 同源，等 spec `§6.2.1` 定稿；未定时按「整段 64 KiB 可装载、入口 `+0x2000`」执行并登记。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
