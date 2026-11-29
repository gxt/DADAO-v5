# m20-testcases-031: PTW smoke 载体迁 hmon mode SRAM（`R_DADAO_ABS48 out of range` 收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（Vast 几何：BootROM 64 KiB / umon·smon·hmon 各 64 KiB SRAM 已冻结）；`m20-testcases-028`（step5 64 KiB BootROM：power@0/hmon@0x2800/smon@0x4420/表@0xE000）；`m20-testcases-029`（arch 载体按运行模式落位，`common/sram.py` 入口 = `base+0x2000` + env 机制）；`m20-qemu-004` / `m20-chipyard-004` / `m20-gem5-008`（三平台 mode SRAM 可装载窗口）
**可并行分片**：否（同改 `ptw_carrier_tlb.py` + `README.md`，单一载体单一写者）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；`check-arch-smoke` 派 qemu 本机，gem5 经 `qemu_gem5_shim`）

## 背景 / 问题根源

`make check-modules` → `check-arch-smoke` 第 [3/3] 段（`ptw_carrier_tlb.py --qemu … --mode hmon --cfx-access 0,2,4,32,63`）红：

```
ld.lld: error: …/arch_ptw_tlb/env_hmon.o:(.envcode+0x18): relocation R_DADAO_ABS48 out of range: 281474978762804 …; references 'env_perm_prep'
```

根因：`tests/arch/ptw/ptw_carrier_tlb.py:341` 的 `ENV_BASE = P.BOOTROM_BASE + 0x200000`，并把整个 env/body 段**写进 ROM 镜像**（`build_image` 里 `rom[env_off + off …]`）。旧 BootROM 是 4 MiB @ `0xffff_ffc0_0000`，`+2 MiB` 仍在 ROM 内；现在 BootROM 是 **64 KiB @ `0xffff_ffff_0000`**（`m20-spec-003`），`ENV_BASE = 0xffff_ffff_0000 + 0x20_0000` 直接越过 48 位地址上限（`env_perm_prep` 落 `ENV_BASE + 0x5000`，链接时 `R_DADAO_ABS48` 装不下 49 位地址）。

同类隐患（仍按旧 ROM 假设写死）：`ptw_carrier_tlb.py:592` 的 `P.RESET_PC - P.BOOTROM_BASE + P.BODY_OFF`、`tests/arch/ptw/README.md` 里「ROM 内偏移 / body 仍在载体自己的 4 MiB ROM」的表述、`assemble_env` 里 `.envperm` 窗口上限用 `P.BOOTROM_SIZE - ENV_PERM_OFF`（64 KiB 时代即 0xB000，语义已不成立）。

## 范围

- `tests/arch/ptw/ptw_carrier_tlb.py`（QEMU/gem5 driver 载体，主目标）
- `tests/arch/ptw/README.md`（「ROM 内偏移」「4 MiB ROM」「body 在 ROM」表述随改）
- `tests/arch/ptw/ptw_tlb.lds` **仅在命中旧几何/旧文案时**（预计不涉及——它是 RTL 载体 `ptw_tlb.S` 的链接脚本，已在 `m20-testcases-029` 迁过；若 `--selfcheck`/盘点命中再动）

## 接口规范（目标形态）

1. **载体不再内嵌进 BootROM**。env/body 落到 **hmon mode SRAM 代码区**：
   - `ENV_BASE = sram.entry("hmon")` = `machine_profile.HMON_BASE + 0x2000` = `0x0fff_0000_2000`（几何唯一来源 `common/sram.py`，不写裸值）。
   - 布局仍用 `common/env.lds` 四段（`--defsym` 现场传入，本载体现有值不变）：`ENV_BASE + 0x0000` .env / `+ 0x1000` .body / `+ 0x4000` .envtail / `+ 0x5000` .envperm；总长 < 40 KiB（落在代码窗 `[0x2000, 0xC000)`，不压 `STACK@+0xC000`、不压 `SIGNATURE@+0x1000`/`DUMP@+0x0800`）。
   - BootROM 只保留 64 KiB step5 规范固件（`power@0`/`hmon@0x2800`/`smon@0x4420`/表 `@0xE000`），即 `bootrom_step5.bin`（`--bootrom` 参数启用；现状 `main()` 显式接受但不使用，迁移后改为真用）。
2. **装载方式随之改**：从「拼 ROM 二进制」（`P.build_rom` + `P.run` 仅 `bootrom-image`）改为「step5 BootROM + `-kernel` ELF 把 env/body 写进 hmon SRAM 可装载窗口」（QEMU `load_elf` 经 `dadao_sram_translate` 落 mode SRAM、`e_entry = base+0x2000`；gem5 经 `qemu_gem5_shim` 同款）。参照 `tests/arch/common/check_mode_env.py` / `check_cache.py` 的 env 装载模型，**只把链接入口从 PA `0x100000` 换成 hmon SRAM `0x0fff_0000_2000`**（ptw 的 body 必须绕 PTW，不能在 RAM）。
3. **相对跳转改绝对**：预置段 hand-off 用 `ENV_OFF = ENV_BASE - P.RESET_PC`（`jump_rel`，`imms24` 自相对 ±32 MiB）无法从 BootROM（cfx63 `0xffff_ffff_xxxx`）够到 hmon SRAM（cfx3 `0x0fff_0000_xxxx`，相距远超 ±32 MiB）⇒ 改为**绝对地址跳转**（`load_rb(rb, ENV_BASE)` + `jump [rb, rd0, 0]`），或说明为何仍能保留相对。
4. **015 复核**：`arch-ptw-015` 判据靠「store 到只读 ROM ⇒ `ILLI`」（`ROM_STORE = P.ROM_BASE + 0xC000`、`_open_power_mem_mask` 清 cfx_power cfxmem 位 3）。迁移后 store 目标仍须落在**只读 64 KiB step5 BootROM**内（`P.ROM_BASE = RESET_PC + BODY_OFF`，`+0xC000` 仍在 64 KiB 内）；若实测 step5 BootROM 的 store 走 `CFXMEM` 而非 `ILLI`（RTL 侧 `m20-testcases-023` 曾记此差异），则 015 在 QEMU/gem5 载体需按 `DADAO-12 §5.2` 的另一触发指令改写——**先实测登记，不静默降级**。

## 验收标准

1. **`check-arch-smoke` 第 [3/3] 段改造前红 → 改造后绿**：`ptw_carrier_tlb.py --qemu <qemu> --mode hmon --cfx-access 0,2,4,32,63` 全量 case（当前 **20 条** `arch-ptw-*`，`--list` 现场派生，不写死；`Makefile` 注释「15」为 `m20-testcases-022` 前的旧计数）逐条 `rc=0`，贴改造前后 rc 与日志尾部。
2. **`ld.lld` 无 `R_DADAO_ABS48 out of range`**：构建 `env_hmon.o`（及 smon/umon 自检路径）全程 grep 0 命中该 relocation。
3. **门控 rc=0**：`run_arch --self-test`、`make check-tests-index` 均 rc=0（后者旧几何残留 0）。
4. **注入（可达 FAIL + 还原回绿）**：把 `ENV_BASE` 改回 `P.BOOTROM_BASE + 0x200000` ⇒ `ld.lld` 报 `R_DADAO_ABS48 out of range`（或 loader 拒越界装载窗口）**可复现、非零 rc**；`cp` + md5 还原 ⇒ 回绿（rc=0）。
5. **不要动（master 同红记录）**：`ISS-m20-045`（S/U 全红）、`ISS-m20-043/044`（hart/pmem 红）。smon/umon 若命中按「同一 case/mode/platform、同一 rc」给 master 对照，不记 PASS、不因 S/U 红判本件失败；`arch-hart-001`/`arch-pmem-001` 同理。
6. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-testcases-031`）；不提交 git；不改 spec/契约/RTL/引擎/step5 固件；只动 `tests/arch/ptw/{ptw_carrier_tlb.py,README.md}`（必要时 `ptw_tlb.lds`）；`common/env-{hmon,smon,umon}/env.S`、`common/env.lds`、`common/sram.py`、`node_probe_prelude.py` **只读复用不写**（它们已 defsym 驱动）；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定 / 后续（只列不改）

1. **015 触发指令面**：step5 BootROM 的 store ⇒ `ILLI` 还是 `CFXMEM` 待实测；若为后者，015 的 QEMU/gem5 载体需按 `§5.2` 换触发指令（RTL 侧 `m20-testcases-023` 已用 `trap` reserved `cfxha` 的等价触发）。**先实测登记，超出本件「hmon 真绿」范围时转后续**。
2. **smon/umon 下 body 从 cfx3（hmon SRAM）取指**：cfx3 的 `cfxexe` 两轴掩码是否放行源 supv/user 待确认；若不放行，smon/umon 保持与 master 同红（`ISS-m20-045`），不属本件。
3. **盘点结论（其它「4 MiB ROM 内嵌 payload」假设）**：
   - **只有 `ptw_carrier_tlb.py`** 写死 `BOOTROM_BASE + 0x200000`（4 MiB ROM + 2 MiB 偏移），是本件唯一命中。
   - `tests/arch/power/power_vast.py`、`tests/arch/umon/umon_fence.py` 仍用 `P.build_rom`（自建 ROM），但 body 在 `ROM_BASE = RESET_PC + BODY_OFF`（64 KiB 内、几何已正确），**不因 64 KiB 变化而坏**；其 `tests/arch.yaml` 注释（约 320/344 行）仍写「4 MiB BootROM 镜像」为陈旧文案。二者 `level: full`、不进 L2 smoke，属后续清理。
   - `tests/arch/pmem/{pmem.S,pmem_dma.S}` 已迁（`ROM_BASE = 0xffffffff0000`；`PA_T = 0x200000` 是 PA 非 ROM）。
   - `tools/testcases/arch/node_probe_prelude.py` 的 `build_rom` 已按 `BOOTROM_SIZE`（64 KiB）建镜像，非 4 MiB。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（工程师自审 subagent 的意见、问题、判决及 finding 处置）

#### 第 1 轮 reviewer 验收
（审查者独立验证的重跑记录、约束核验、判决；Needs Revision 返工后，下一轮标 `第 2 轮`）
