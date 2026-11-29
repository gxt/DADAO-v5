# m20-testcases-028: Vast step5 BootROM 固件 64 KiB 化（power 段偏移 0 / hmon-smon 落 SRAM base+0x2000）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值 + 64 KiB BootROM 内部布局 §6.1 已冻结）
**可并行分片**：否（同改 `tests/ee-vast/*.S/.lds` + `tools/testcases/arch/build_step5_bootrom.py` + 根 `Makefile` 的 `_locked-build-bootrom`；与 `m20-testcases-029` 同 `tests/` + `tools/testcases/arch/`，须串行）
**预估**：4–8 h
**档位**：大改（固件几何 + 构建链，复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（主控机；构建 `make build-bootrom` 需 `install-host`）

## 背景

`tests/ee-vast/` 现按 **4 MiB 稀疏 BootROM** 构造：`power_vast.S/.lds` 的 power flat 段在镜像偏移 `0x3f_0000`（末 64 KiB，链接地址 = `0xffff_ffc0_0000` 末窗）、`build_step5_bootrom.py` 按 `POWER_OFF = BOOTROM_SIZE - POWER_WINDOW` 打包 4 MiB、hmon/smon 载体入口仍是旧几何。改为 **64 KiB ROM**：power 段在偏移 0（复位 = 起始）、索引表/ELF 段按 64 KiB 重排；hmon/smon 载体落到各自 64 KiB SRAM `base+0x2000`，按新布局写栈/签名。

## 范围

- `tests/ee-vast/power_vast.S` + `power_vast.lds`（power 段链接地址 = BootROM 起始、镜像偏移 0）。
- `tests/ee-vast/hmon_vast.S` + `hmon_vast.lds`（落 hmon SRAM `0x0fff_0000_2000`，栈 16 KiB @ `+0xC000`、`SP = base+0x10000`、签名 @ `+0x1000`）。
- `tests/ee-vast/smon_vast.S` + `smon_vast.lds`（落 smon SRAM `0x0bff_0000_2000`，同上布局）。
- `tools/testcases/arch/build_step5_bootrom.py`（canonical 生成器：4 MiB → 64 KiB，`POWER_OFF` → 0、复位在起始、索引表/ELF 段按 64 KiB 重排；自测 `--max-image-size=4096` 等断言同步改）。
- 根 `Makefile` 的 `_locked-build-bootrom`（step5 段几何/断言随改）。
- `tests/ee-vast/README.md`（4 MiB / `0x3f_0000` 表述随改）。
- **`tests/ee-vast/runtime.yaml`**（`machine-vast` 的 `sp` / `exit_block` / 栈顶仍是 2 GiB 时代的值，例如 `sp 0x7fff_0000`）——按 1 GiB RAM 与新 SRAM 布局重算；这是**硬阻塞**：`machine_profile.load("vast")` 现在直接抛 `ProfileError`，所有 Vast 探针（含 `check_node_cfx_m20.py`）在迁移前全红。
- **`tests/shared/asm/machine-vast.inc`**（同为 2 GiB 时代的 `sp` 等常量），与 `runtime.yaml` 同笔对齐。

## 64 KiB BootROM 内部布局（**实现选择，用户未裁定**）

`m20-chipyard-004` 已在 RTL 侧定为：`power@0x0000`、`hmon@0x2800`、`smon@0x4420`、镜像索引表 `@0xE000`。**本件必须与之一致**（否则固件与 RTL 对不上），并在完成区把它记为「实现选择、待用户裁定」；同时给出 `power/hmon/smon` 三段的偏移与长度现场值。

## 接口规范（64 KiB mode SRAM 布局，照 `m20-spec-003`）

`+0x0000` VERSION/MAILBOX/EXIT、`+0x0800` DUMP 2 KiB、`+0x1000` SIGNATURE 2 KiB、`+0x2000..+0xBFFF` 代码 40 KiB、`+0xC000..+0xFFFF` 栈 16 KiB（`SP = base+0x10000`）、**无 guard**。系统态测试不设 MemRAS。

## 验收标准

1. `make build-bootrom` rc=0，产出 `bootrom_step5.bin` 与 `bootrom_step5_inst.bin` **恰好 64 KiB**（`stat -c%s` 现场派生，禁写死）。
2. **Vast 能起**：64 KiB bootrom 在 qemu/gem5/chipyard 三平台能起，**至少 qemu 一条**贴 rc=0 + 签名证据（其余平台在对应组件任务收口后复核）。
3. **注入**（可达 FAIL + 还原回绿）：退回 4 MiB 布局（`POWER_OFF`/`BOOTROM_SIZE` 或 power lds 链接地址回旧值）⇒ `make build-bootrom` 产物尺寸/装载被拒；`cp` + md5 还原 ⇒ 回绿。
4. 门控 rc=0：`check-tests-index`（如涉及索引）、相关 Makefile 门控（现场确认本件触达者）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-028`）；不提交 git；不改 spec/契约/RTL/引擎/qemu/gem5/chipyard 实现；只动 `tests/ee-vast/**` + `tools/testcases/arch/build_step5_bootrom.py` + 根 `Makefile`（`_locked-build-bootrom` 段）；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **索引表/ELF 段在 64 KiB 内的具体偏移**：依赖 `m20-spec-003` §6.1 定稿（复位在起始 ⇒ power 段落 0，索引表与 hmon/smon ELF 后移）；未定时沿用 Tiny 式布局类推并登记。
2. **`kernel_vast.lds` / `*_k0_vast.*` 是否属本件**：这些是 K0（Linux 启动）载体，几何与 Linux Vast RAM 1 GiB 相关（`m20-linux-004`）。若其含 4 MiB ROM 几何且被本件 `build-bootrom` 链消费则纳入，否则登记归口 `m20-linux-004`。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
