# m20-gem5-008: gem5 Vast（node profile）地址图重定（PA RAM 1 GiB / BootROM 64 KiB / 10 SRAM）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值已由用户 2026-11-29 逐条裁定冻结）
**可并行分片**：否（同改 `DadaoNodeTlb.py.patch` + `fs_workload.hh.patch`，单组件单写者）
**预估**：3–6 h
**档位**：大改（几何，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有源树 `private_source.sh gem5` + 私有安装根 + 对应门控）

## 背景

gem5 的 Vast 机型在内部称为 **node profile**（`DadaoNodeTlb`/`DadaoNodeMMU`/`DadaoNode*CPU`、`profile="node"` = Kaiwu-Node；用户侧 `--profile vast` 选它）。`DadaoNodeTlb.py.patch` 现写死 `rom_base = 0xFFFF_FFC0_0000`、`rom_size = 0x40_0000`（4 MiB）、`ram_size = 0x8000_0000`（2 GiB）、SRAM 仅 hmon/smon/pmem（各 64 KiB）；`fs_workload.hh.patch` 注释「4 MiB BootROM + 2 GiB PA RAM」及相关几何。按新几何改，**只动 node（vast）profile，不动 tiny profile**。

## 范围

`components/gem5/patches/src/arch/dadao/DadaoNodeTlb.py.patch` + `fs_workload.hh.patch` + `components/gem5/changelog.md`（M20 追加一条）。

## 接口规范（新几何，照 `m20-spec-003` 逐条落地）

- `DadaoNodeTlb.py.patch`：
  - `rom_base = 0xFFFF_FFFF_0000`（原 `0xFFFF_FFC0_0000`）；`rom_size = 0x1_0000`（64 KiB，原 `0x40_0000`）；复位向量 = 起始 = base。
  - `ram_size = 0x4000_0000`（1 GiB，原 `0x8000_0000`）。
  - SRAM 清单补齐：新增 umon `0x03FF_0000_0000` 64 KiB；新增 ptw/cache/hart/uart/time/power 各 8 KiB（`0x13FF_0000_0000`/`0x17FF_0000_0000`/`0x3FFF_0000_0000`/`0xF7FF_0000_0000`/`0xFBFF_0000_0000`/`0xFFFF_0000_0000`）；pmem `0x83FF_0000_0000` **64 KiB → 8 KiB**（基址不变）；hmon/smon 各 64 KiB 不变。
- `fs_workload.hh.patch`：`profile="node"` 注释段「4 MiB BootROM + 2 GiB PA RAM」及关联几何描述改为「64 KiB BootROM（精确尺寸）+ 1 GiB PA RAM」；相关装载/reset 语义（复位 PC = BootROM 复位向量）按新几何核对。**`profile="tiny"` 段不动**。

## 验收标准

1. **门控 rc=0**：`check-gem5-decode`、`check-tiny-hmon`、`check-module COMPONENT=gem5`、私有 `check-patch-tree` gem5 段 0 problem、`check-component-changelog`。
2. **Vast 探针跑通**：node profile 下 Vast 探针（或等价最小载体）跑通，贴 rc=0 + 签名/readback 证据。
3. **Tiny 不回归**：tiny profile 几何/探针不回退（`check-tiny-hmon` 覆盖）。
4. **注入**（可达 FAIL + 还原回绿）：把 `ram_size`/`rom_base`/`rom_size` 回旧值（`0x8000_0000` / `0xFFFF_FFC0_0000` / `0x40_0000`）⇒ 探针红；`cp` + md5 还原补丁 + 重建 ⇒ 回绿（gem5 二进制 md5 与注入前全等）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-gem5-008`）；不提交 git；只动 `components/gem5/**`（`DadaoNodeTlb.py.patch` + `fs_workload.hh.patch` + `changelog.md`）；私有源树/私有安装根纪律；不改 spec/契约/RTL/qemu/linux/testcases；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

（无；几何数值均已冻结。若在 node/vast 命名或装载语义上发现 spec 未覆盖的口径，登记后由用户裁定。）

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
