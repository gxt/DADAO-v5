# m20-testcases-028: Vast step5 BootROM 固件 64 KiB 化（power 段偏移 0 / hmon-smon 落 SRAM base+0x2000）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何数值 + 64 KiB BootROM 内部布局 §6.1 已冻结）
**可并行分片**：否（同改 `tests/ee-vast/*.S/.lds` + `tools/testcases/arch/build_step5_bootrom.py` + 根 `Makefile` 的 `_locked-build-bootrom`；与 `m20-testcases-029` 同 `tests/` + `tools/testcases/arch/`，须串行）
**预估**：4–8 h
**档位**：大改（固件几何 + 构建链，复核 ≤60 min）
**状态**：已验证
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

**测试结果**：`make build-bootrom` rc=0；三产物均 `stat -c%s`=65536（现场派生）；证据 `run.sh` 常规 30 项 + `--inject` 5 项全 PASS。
**修改文件**（12 项）：`tests/ee-vast/{power_vast,hmon_vast,smon_vast}.{S,lds}`（6）、`tests/ee-vast/{runtime.yaml,README.md}`（2）、`tests/shared/asm/machine-vast.inc`、`tools/testcases/arch/build_step5_bootrom.py`、`Makefile`（`_locked-build-bootrom` 段）、本任务书（`.tao/tasks/testcases/m20-testcases-028-Vast-BootROM-64KiB.md`）。
**验收结果**：
1. **布局（实现选择、用户未裁定；已与 RTL `m20-chipyard-004` 对齐）**：power@`0x0000`（9912 B）、hmon@`0x2800`（step5 ELF 5768 B；RTL tiny handler 7192 B）、smon@`0x4420`（6456 B）、表@`0xE000`（80 B）；现场 dump 表 magic/version/count=`0x44424f54/1/2`、表项 off=`0x2800/0x4420`、hmon/smon `e_entry`=`base+0x2000`。
2. **qemu 起**：`bootrom-image + raw body` rc=0，console 收到 `M20-BOOTROM-64K-SIG`；`-d cpu` 首块 `PC=0xffffffff0000`，链上见 `0x0fff00002000`（hmon）与 `0x100000`（body）。
3. **注入**：回 4 MiB（`POWER_OFF=0x3f0000`）⇒ build rc≠0（先产 4194304 B，自检/比较拒绝）；4 MiB image ⇒ qemu rc=1 报 “65536”；`cp`+md5 还原 ⇒ rebuild rc=0、尺寸 65536。
4. 其他门控：`check-asm-list`/`check-code-range`/`check-knowledge-refs` rc=0；`check-tests-index`、`check-interface` 见遗留。
**新发现/坑**：① 表移到 `0xE000` 后按「表@0」解析的下游失效——`min_rom_probe_integ046t.py`（`check-arch-smoke` 消费）归 `m20-testcases-029`、`k0_boot_probe.py` 归 K0/Linux 后续。② 已合入的 chipyard `bootrom.vast.hex` 仍为本件前字节：power 仅 rbsp 立即数（`0x7fff`→`0x3fff`）、smon 仅链接地址（base→base+0x2000）不同，hmon/表逐字节相同；需用本件 `--hex-out` 重出。③ smon 的 pmem 64 KiB 清零/DMA 未随 8 KiB 收缩（step5 不进 smon），K0/smon 路由需分块重写。
**遗留问题**：① `check-tests-index` rc=1：仅 `kernel_vast.lds` 4 条旧几何（2 GiB/4 MiB/`__heap_end`），属「待裁定 #2」的 K0 载体、不在本件文件集。② `check-interface` rc=1：3 条 QEMU 几何（本分支在 qemu-004 合入前，rebase 后消失）+ 1 条 `kernel_vast.lds`，无一条指向本件文件。③ chipyard/gem5 腿未跑：chipyard 需先用本件 canonical hex 重出资源（~5 min，与并行复核争用）；gem5-008 复核中、条件不稳。④ 下游/卫生项后续任务处置。⑤ 证据脚本 F1/F2 为**非 rc=0 断言**（分别断言「无新违规」/「无失败指向本件文件」，而非门控 rc=0）——保持现状；待 `m20-testcases-030` 合入 `kernel_vast.lds` 收口后改回 rc=0 断言。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| smon 仍从 ROM 基址读表头（现在基址是 power 复位向量，表已移 `0xE000`） | ✅已修 | `smon_vast.S` 读 `BOOTROM_BASE + 0xe000`，自检期望值不变 | 反汇编见 `or.w rb4, wp0, 0xe000`；`make build-bootrom` rc=0 |
| `hex_to_bytes(size=BOOTROM_SIZE)` 默认值在 import 时为 `None`（profile 尚未加载） | ✅已修 | 改为 `size=None` 时函数内解析 | `--self-test` hex 往返 PASS |
| `align16` 因固定偏移后不再使用（本件改动产生的孤儿） | ✅已修 | 删除该函数 | `grep align16` 0 命中；build rc=0 |
| 证据脚本 D3 仅 grep stdout，QEMU `SYS_WRITE0` 实际走 stderr | ✅已修 | 同时 grep out/err | `run.sh` D3 PASS，`run.sh` 整体 rc=0 |
| smon 的 pmem 64 KiB 清零/DMA 与 M20 的 8 KiB pmem SRAM 不符 | ⏸延后 | 未改（step5 不进入 smon） | 完成区「新发现/坑」③ 记录，归 K0/smon 路由 |
| 表移 `0xE000` 使 `min_rom_probe_integ046t.py` / `k0_boot_probe.py` 的「表@0」解析失效 | ⏸延后 | 未改（不在本件文件集） | 现场复现 `min_rom_probe` 报 `entry type 1 missing`；归 029 / K0 后续 |

#### 第 1 轮 reviewer 验收

**重跑记录（均在任务 worktree 仓库根由 reviewer 亲自执行，输出为真实终端输出）**
1. `make build-bootrom` → `BUILD_RC=0`；`stat -c%s` 三产物 = **65536 / 65536 / 65536**（`bootrom_step5.bin`、`bootrom_step5_inst.bin`、`bootrom_vast.bin`，现场取值）。
2. `machine_profile.load("vast")` → `rc=0`：`bootrom_size=0x10000 reset_pc=0xffffffff0000 sp=0x3fff0000 exit=0x3ffd0000 dump=0x3ffe0000 fault=0x3ffc0000 ram_end=0x3fffffff`；四槽全落 `[0,0x40000000)`，按 16/16/2048 B 逐对核算无重叠（dump 尾 `0x3ffe0800` < sp `0x3fff0000` ⇒ 栈可用 63488 B；sp 上方余 65536 B）。
3. 从**产物字节**现场解码（reviewer 自写解码器，非脚本常量）：表@`0xE000` magic/ver/cnt=`0x44424f54/1/2`、表项 off=`0x2800`(5768)/`0x4420`(6456)、表尾 `0xE050 ≤ 0x10000`；四段 power`[0,0x26b8)`、hmon`[0x2800,0x3e88)`、smon`[0x4420,0x5d58)`、表`[0xe000,0xe050)`，相邻 gap 全 ≥0 不重叠；`bootrom_vast.bin` type1=7192 与完成区一致。
4. 反汇编核载体：hmon `_start@0x0fff00002000`、smon `_start@0x0bff00002000`；`set.zw rb1,wp2,…`+`or.w rb1,wp1,…` ⇒ `SP=base+0x10000`；scratch `+0xbe00/+0xbe40`（不覆盖 SIGNATURE`+0x1000`、DUMP`+0x0800`）；power/smon 读表均为 `BOOTROM_BASE|0xe000`。`grep -iE 'guard|memras' tests/ee-vast tests/shared/asm` → **rc=1 无命中**（`tests/inst/**` 的 MemRAS 与本件无关）。
5. 仓库根执行「运行期证据目录内的 `run.sh`」：常规 **30 PASS / 0 FAIL → rc=0**；`--inject` **35 PASS / 0 FAIL → rc=0**（G2 build rc=2、G3 md5 还原、G4 rc=0、G5 65536）。
6. **reviewer 独立注入**（不采信 engineer 自检）：`POWER_OFF 0 → 0x3f0000`（md5 `8a87934a… → fb1e2bcd…`）⇒ 重跑同一 `run.sh` **rc=1**，`[FAIL] B1 make build-bootrom expect: rc=0 | actual: rc=2`，真错误行 `step5: FAIL: power flat segment is 9912 bytes > -4118528`；`cp` 还原后 `md5sum -c` → `OK`（`8a87934a…`）⇒ `make build-bootrom` **rc=0**、三产物 65536。另独立给 qemu 4 MiB `bootrom-image` → **rc=1**：`dadao: bootrom-image '…' is 4194304 bytes; the Kaiwu-Vast BootROM is exactly 65536 bytes (… m20-spec-003)`。
7. 门控逐条 rc：`check-knowledge-refs=0`、`check-asm-list=0`、`check-code-range=0`、`check-manifests-guard=0`；`check-tests-index=1`（4 条全 `kernel_vast.lds`）；`check-interface=1`（3 条 QEMU + 1 条 `kernel_vast.lds`）。
8. **master 对照**（HEAD `6b3035309`）：`components/qemu/patches/target/dadao/cpu.h.patch` 已为 `DADAO_RAM_SIZE (1024ULL*1024*1024)`、`ROM_BASE 0xFFFFFFFF0000`、`ROM_SIZE (64*1024)` ⇒ 分支那 3 条 QEMU 项确系**分支滞后**、master 上消失；master 上 `check-tests-index`/`check-interface` 当前**崩溃** `ProfileError: profile 'vast': sp 0x7fff0000 outside RAM [0x0, 0x3fffffff]`（本件 `runtime.yaml` 正是解阻件）。`grep -c kernel_vast Makefile` = **0** ⇒ 不在本件 `build-bootrom` 链；`kernel_vast.lds` 未被本件改动。
9. 快照对账：`git status --porcelain -uall` 注入前后**逐行相同**（12 行）；`md5sum -c` 17 文件全 `OK`；改动全落声明文件集 + 任务书本身，未碰 `spec/`、`contracts/`、`components/`、qemu/gem5/chipyard。完成区 **12 行（≤30）**，全文无运行期路径。

**约束核验**：独立 worktree / 分支名 = 任务号 ✓ · 未提交 git ✓ · 未越出任务文件集 ✓ · 还原一律 `cp`+md5 ✓ · 术语 bank 未误用 ✓ · 64 KiB 内部布局已记为「实现选择、用户未裁定」并声明与 RTL `m20-chipyard-004` 对齐 ✓。

**Findings（不阻断）**：① 两门控残留 rc=1 已由架构师立册 `m20-testcases-030`（`bc15cfaf0`）收口；证据脚本 F1/F2 为**单文件具名豁免**且日志逐条打印全部违规行（非掩盖、非通配），但本质是「非 rc=0 断言」——030 合入后应改回 rc=0。② 脚本文案写 `m20-linux/029`（实为 030）、完成区「修改文件」未列任务书本身（12 改动 vs 声明 11）——文档级小错。

**判决：Accepted**
