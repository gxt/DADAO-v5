# m20-testcases-030: Vast K0/Linux 启动载体的 1 GiB 几何（kernel_vast.lds / K1 hmon-smon / 探针 / k0_boot_probe）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-028`（64 KiB BootROM 布局 + `runtime.yaml`/`machine-vast.inc` 落定）；`m20-qemu-004`（已合入，Vast 几何/装载窗口）
**可并行分片**：否（同改 `tests/ee-vast/**` + `tools/testcases/arch/` + `tools/qemu/`，与 028/029 同 `tests/`+`tools/` 目录须串行）
**预估**：2–4 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；`k0_boot_probe` 需 `make install-host` 工具链 + `make build-bootrom` 产物 + qemu）

## 背景

`m20-testcases-028` 完成后，`tests/ee-vast/kernel_vast.lds` 仍有 4 条旧几何（`check-tests-index` 红：RAM LENGTH 2 GiB、ROM 4 MiB、栈顶/退出块/堆顶 2 GiB 时代值）；`hmon_k0_vast.{S,lds}`、`smon_k0_vast.{S,lds}`、`probe_kernel_k0_vast.{S,lds}` 同属 K0/K1 载体；`tools/testcases/arch/min_rom_probe_integ046t.py` 索引表偏移仍按旧布局（表@0）；`tools/qemu/k0_boot_probe.py` 的表读取偏移与 ram_size 期望随几何变。

## 范围（据实盘点，数值照抄）

1. `tests/ee-vast/kernel_vast.lds`：RAM LENGTH `0x80000000`→`0x40000000`、ROM ORIGIN `0xffffffc00000`→`0xffffffff0000` + LENGTH `0x400000`→`0x10000`、`__stack_top`/`__exit_block`/`__heap_end` 按 1 GiB RAM 重算（`__heap_end == sp-0x1000`，sp 取 028 落定的 runtime.yaml 值）。
2. `tests/ee-vast/hmon_k0_vast.{S,lds}` + `smon_k0_vast.{S,lds}`：K1 boot hmon/smon；`smon_k0_vast.S` 的 `.equ RAM_SIZE, 0x80000000`→`0x40000000`；链接/入口按 mode SRAM `base+0x2000` 对齐；共享 ROM 助词偏移（`RESET_PC+0x2000`/`+0x2400`）随 028 power 重排核对。
3. `tests/ee-vast/probe_kernel_k0_vast.{S,lds}`：K1 探针内核；KVA 不变，核对 `EXIT_BLOCK`/`PTE_INDEX` 等与 1 GiB 几何一致（据实，无需改则登记依据）。
4. `tools/testcases/arch/min_rom_probe_integ046t.py`：`table_entry`/`entry_elf`/`elf_entry` 索引表偏移 表@0→表@`0xE000`；power 段 `[size-64KiB]`→`[0]`。
5. `tools/qemu/k0_boot_probe.py`：`_elf_entry` 表读取偏移 0→`0xE000`；ram_size 期望与 boot info（`contracts/linux-boot.yaml`，已 `0x40000000`）对齐。

## 接口规范（几何，照 `contracts/machine.yaml` vast / `m20-spec-003`）

- PA RAM **1 GiB**（base `0x0`，size `0x4000_0000`）。
- BootROM **64 KiB**（base/reset `0xffff_ffff_0000`，size `0x10000`）：`power@0x0000`、`hmon@0x2800`、`smon@0x4420`、表 `@0xE000`。
- mode SRAM 入口 `base+0x2000`（umon `0x03ff_0000_2000` / smon `0x0bff_0000_2000` / hmon `0x0fff_0000_2000`）。
- `linux-boot.yaml` `ram_size` value = `0x4000_0000`（已由 spec-003 落定）。

## 验收标准

1. `check-tests-index` rc=0（旧几何残留 0；profile↔`kernel_vast.lds` 交叉核对全过）。
2. `check-linux-k0`（或等价 K0 门控）rc=0。
3. `k0_boot_probe` 在 Vast 上 rc=0（贴 rc；boot info `ram_size=0x40000000` 现场读数）。
4. **注入**（可达 FAIL + 还原回绿）：退回旧几何（如 `kernel_vast.lds` RAM LENGTH 回 `0x80000000` / 或 `smon_k0_vast.S` RAM_SIZE 回 `0x80000000`）⇒ `check-tests-index` 红 / k0_boot_probe 红；`cp`+md5 还原 ⇒ 回绿。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-030`）；不提交 git；只动上述 5 组文件（据实盘点）；不改 spec/契约/RTL/引擎/qemu/gem5/chipyard 实现、不改 `machine-tiny.inc`；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **K1 boot hmon/smon 链接地址**（`base+0x0000` vs `base+0x2000`）：mode SRAM 布局（头区 VERSION/MAILBOX/DUMP/SIGNATURE @`+0x0000..+0x1FFF`）是否约束固件自身装载入口，`spec/Kaiwu §6.3` 未明确则登记、由用户裁定，不自行拍。
2. **共享 ROM 助词偏移**（`rom_validate_table`/`elf_loader` 是否仍为 `+0x2000`/`+0x2400`）取决于 028 `power_vast.S` 重排落定；据 028 产物现场核对，不写死。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
