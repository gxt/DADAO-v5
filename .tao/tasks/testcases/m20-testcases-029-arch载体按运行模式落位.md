# m20-testcases-029: tests/arch 载体按运行模式落位（U→umon / S→smon / H→hmon，入口 base+0x2000）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值 + 64 KiB/8 KiB SRAM 布局 + 测试约定已冻结）；`m20-chipyard-004`（loader 多窗口/多入口）；`m20-testcases-028`（64 KiB BootROM 供三平台起）。**取代已作废的 `m20-testcases-027`**（其把入口迁到 `0xffffff010100`，已被否定）
**可并行分片**：否（同改 `tests/arch/**` 的 .lds/.S/生成器/`run_arch.py`；与 `m20-testcases-028` 同 `tests/` + `tools/testcases/arch/`，须串行）
**预估**：8–16 h
**档位**：大改（载体几何 + 全量盘点迁移，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（主控机；`run_arch` 派 qemu/gem5 本机 + chipyard 模拟）

## 背景

`m20-spec-003` 把 Vast 地址空间重定：PA RAM 1 GiB、BootROM 64 KiB、umon/smon/hmon 各 64 KiB SRAM + 7 个 8 KiB SRAM；测试载体**按运行模式落位**（U 态→umon、S 态→smon、H 态→hmon），入口 = `base+0x2000`。当前 `tests/arch/` 载体的 `.lds` 入口仍是旧几何（含 `m20-testcases-027` 曾迁的 `0xffffff010100`，作废），且存在 `>1 GiB` 的 PA 地址（如 `m20-testcases-023` 用的 PA `0x6e00_0000` = 1.84 GB）越界新 1 GiB PA RAM。本件全量盘点迁移。

## 范围（全量盘点迁移，据实修正）

- `tests/arch/{umon,smon,hmon,cache,hart,pmem,ptw,time,power}/` 的 `.lds`/`.S`/生成器（`gen_*_rtl.py`）/`check_*_rtl.py` 驱动/`README`。
- `tools/testcases/arch/run_arch.py`、`common/platform.py`、各 `check_*_rtl.py` 中硬编码入口/几何校验。
- 页表/stub/签名段（`SIGNATURE` @ `base+0x1000`、`EXIT_BLOCK` @ `+0x0030`）随新几何核对不越界。

## 接口规范（测试约定，照 `m20-spec-003`）

- 入口 = 各 mode SRAM `base+0x2000`（umon `0x03ff_0000_2000` / smon `0x0bff_0000_2000` / hmon `0x0fff_0000_2000`）。
- **S/H 态**：stack 16 KiB 于各自 64 KiB SRAM（`+0xC000`，`SP = base+0x10000`）、**无 guard、无 MemRAS**。
- **U 态**：stack **16 MiB**（PA RAM，向下增长，经页表映射）+ **MemRAS 64 KiB** 紧贴 stack 之上（`ra0.MRPTR` 指向其起点、8 B 对齐）。
- **所有 `>1 GiB` 的 PA 地址迁到 1 GiB 内**（`0x6e00_0000` 等），页表/stub/签名段核对不越界。

## 验收标准

1. `run_arch --platforms chipyard,qemu,gem5` 代表集**改造前红 → 改造后绿**（逐条贴 rc）。
   - **H 模式**：cache / time / ptw / umon 各至少一条必须**真绿**（三平台）。
   - **S/U 模式**：本件**不要求转绿**——master（未含本件）上 S/U 同样 `rc=183`（hmon 未处理故障），属既有缺口 `ISS-m20-045`。本件的判据改为「**与 master 同红**」（同一 case、同一 rc），并在完成区逐条贴 master 对照值；不得把 S/U 记成 PASS，也不得因 S/U 红而判本件失败。
   - `ptw-001` 的 `R_DADAO_ABS48 out of range` 同样按 master 对照处理。
2. **PA 越界归零**：grep 现场派生 `tests/arch` 内所有 `>0x4000_0000` 的 PA 常数，改造后 0 命中（改造前逐条列出）。
3. **注入**（可达 FAIL + 还原回绿）：某 `.lds` 入口改回旧值（`0xffffff010100` 或 `0xffffff002000`）⇒ chipyard 腿红（loader 拒绝）；`cp` + md5 还原 ⇒ 回绿。
4. 门控 rc=0：`check-tests-index`、`run_arch --self-test`、`check-knowledge-refs`。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-029`）；不提交 git；不改 spec/契约/RTL/引擎；只动 `tests/arch/**` + `tools/testcases/arch/**`；`machine-tiny.inc`（Tiny 共用）**不得改**；qemu/gem5 腿（`--defsym ENTRY=0x100000`/`_qemu.lds`）不回退；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **U 态 stack 的具体 VA**：U 态 stack 16 MiB 在 PA RAM 经页表映射，其 VA 落点（页表布局/映射起点）是否已由 `m20-spec-003` §6 首张页表定稿；未定时登记并由用户裁定，不自行拍。
2. **embench 是否真在 Vast 上跑**：若 `tests/arch` 内 embench 载体在 Vast 三平台有运行诉求，其 PA 落点是否一并迁 1 GiB 内；未定语义登记，不自行扩展范围。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
