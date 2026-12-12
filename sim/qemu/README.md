# QEMU 组件（qemu）

DADAO 的 QEMU 目标（CPU 模型 + 解码 + 标量执行 + 裸机测试机）。上游基线与补丁序列由 `manifests/components.lock.toml` 锁定；工作树由 `make fetch` + `make apply-series` 在 `.work/source/qemu` 建立。

## 机器（machine）

- 两台机器类型（M12 起，`spec/Kaiwu「内存映射与复位」`）：`-M kaiwu-tiny`（**8 KiB BootROM + 256 KiB SRAM + 8 KiB hmon SRAM**，无 cfx/PTW；`m19-qemu-001` 起的新几何）与 `-M kaiwu-vast`（4 MiB BootROM + 2 GiB PA RAM，完整 cfx/PTW）。几何与能力在注册时按机器类型固定（`DadaoProfile`），**不再有运行期 `profile=` 选择器**。
- **Tiny 装载与主 SRAM 布局（`spec/Kaiwu「Kaiwu-Tiny 的 BootROM 布局与 hmon 装载契约」/「Kaiwu-Tiny 的主 SRAM 布局与放核握手」`；`m19-qemu-001`）**：`bootrom-image`/`-bios` 只接受**恰好 8 KiB** 的固件、原样装入 `0xffff_ffff_0000`（复位 PC 不变）；`-kernel`（raw 或 ELF）只能落在应用窗口 `MAIN_SRAM_BASE + 0x2000` 起 128 KiB 内，raw 基址与入口统一 `0xffff_ff00_2000`（`kernel_reserved = 0`），`e_entry ≠ 0xffff_ff00_2000`、`PT_LOAD` 落在 BootROM/hmon SRAM/头区或窗口外、bootrom 尺寸不符均**报错退出**；头区（`VERSION`@0x0000、`MAILBOX`@0x0100（magic `0xDADA_0000_0000_ADAD`）、`EXIT_BLOCK`@0x0030）、`DUMP`@0x0800（0x800）、`SIGNATURE`@0x1000、`STACK`@0x39000、`MemRAS`@0x3F000 按该布局建模，`guard_lo`@0x38000（4 KiB）为 reserved 区、与其余主 SRAM 一样连续映射（`m19-qemu-004` / `m19-spec-009`：无地址解码 ⇒ 无洞）。放核握手：`m19-qemu-003` 起 Tiny 装载路径在应用 payload 写完后按 spec「Kaiwu-Tiny 的主 SRAM 布局与放核握手」写 `VERSION=1` → `MAILBOX` 低半 → 高半（`power` 据此放核）。
- 过渡别名已移除（`m12-integ-001`）：旧机器名与旧 profile 名不再接受，`-M help` 只列 `kaiwu-tiny`/`kaiwu-vast`；用旧名字启动得到明确的 machine not found / invalid choice 错误，不再静默映射。
- `cfx5`（`cfx_cache`）在 Vast 上**始终存在**（`kaiwu-tiny` 无）：`-machine kaiwu-vast,cache-model=off`（默认）时 `cache_exist` 读 0、`cache_ctrl` 合法编码被接受但无效果、非法编码仍 `CFXREG`；`on` 时 `cache_exist` 读 `0b11`。两种模型下 `cache_enable`/`cache_addr_start`/`cache_addr_size` 都可读写，`cache_ctrl` 为 WO；`cg0`–`cg7` 走 `contract-see「cfx 与权限」` 的共有寄存器表（含 `cg3 rc12` 的 `hypv_cg_reg_deleg`，bit3 恒 1），`cg8` 的其余 rc 按 `contract-cache.md` 报 `CFXREG`；`cache-model` 非法值或 Tiny 上给 `on` 均在启动期报错退出。
- **影子 D-Cache 数据通路（`cache-model=on`；`m16-qemu-002`）**：8 路 × 128 组 × 64 B 写回 D-Cache（`contract-cache` CACHE-05/27/30，几何与 Wuming RTL 一致），读命中读影子、读缺失整行填充、写命中只改影子并置 dirty、写缺失写分配、脏行淘汰整行写回；数据侧由 `tlb_fill` 重定向到代理 `MemoryRegion`，**DMA（`cfx_pmem`）与镜像装载直连底层 RAM、绕过影子**，`off` 不建代理（行为与直通现状一致）；页表读取与 A/D 回写走同一影子路径以保持一致性。
- **`cache_ctrl` 维护命令（`m16-qemu-003`）**：`[1:0]` 操作（none/clean/invalidate/flush）× `[3:2]` 范围（all/PA 单行/PA 区间/reserved）× `[15:14]` 选择（bit15=I、bit14=D），`addr_start`/`addr_size` 按 56 位 PA；D 侧 clean 写回保留、invalidate 丢弃不写回、flush 写回+删除；I 侧 clean no-op、invalidate/flush 使后续取指重取（不做 I 阵列）；两侧全选先 I 后 D；`cache_enable` 对应位为 0 时该侧不维护（校验不受影响）、不可缓存/MMIO PA 无效果不报异常；`cache-model=off` 下合法命令 no-op、非法仍 `CFXREG`。
- **cfx 共有寄存器 0.8.1 布局（`m20-qemu-001`；`DADAO-12「cg4 - 同步异常现场寄存器」–「cg7 - 核芯功能扩展配置与暂存寄存器」`）**：`cg4` = 同步异常现场（`rc0`–`rc3` 入口记录、`rc4` cause id、`rc5` cause info；`rc6+` 保留 ⇒ `CFXREG`），`cg5` = 出口意图（`rc0`–`rc3` HW/RW，`rc4+` 保留 ⇒ `CFXREG`），`cg6` = 内部空间描述（16 块、只读），`cg7` = 配置/计数（`rc0`–`rc6` 硬写、软件只读）+ scratch 窗口（`N = cg7 rc6`，复位 2、范围 2..16，自 `rc63` 向下；窗口外与 `rc7`–`rc47` ⇒ `CFXREG`）。编号：`cfx61` = uart、`cfx62` = time、`cfx63` = power、`cfx33` = blk；`34`–`60`、`6`–`14`、`16`–`31` 保留（`ILLI`）；无 `cfx_llc`。
- **cfx_uart 只有两个实例（`DADAO-12「cfx_uart - uart」`）**：寄存器组 `cg32`/`cg33`（协议数据，64 位 RW 存储）、`cg16` 的 `rc16`/`rc17`/`rc18`（bit32/bit33 = UART32/UART33 的 mask/pending/ack）、`cg8 rc1` 的 `uart_exist`（硬件置 `0b11`）；异步源身份 = cfxha 61，与 TIMER(15)/PMEM_DMA(32) 一起在 `cfx_hart` 合并进入。Tiny 不实现 `cfx_uart`/`cfx_time`（寄存器访问 ⇒ `CFXREG`，`trap` ⇒ `ILLI`）。
- **cfx_blk（cfxha 33，Vast；`DADAO-12 §4.12`；`m23-qemu-001`）**：`cg8` INFO 几何（exist/扇区大小/总扇区数/flags/max transfer）、`cg15` 命令/DMA/状态（`INFO/READ/WRITE/FLUSH`、64 位 LBA、56 位 PA DMA、BUSY/DONE/ERROR、请求/介质双段 ERR_CODE）、`cg16` mask/pending/ack（bit0）；数据由 `QEMUTimer` 异步完成、`dma_memory_read/write` 直接搬 PA，后端 = `-drive if=none,format=raw,id=<id>` + `-machine kaiwu-vast,blk-drive=<id>`（无后端 ⇒ `exist=0`）。异步源 = cfxha 33，并入 `cfx_hart` 的统一仲裁。Tiny 不实现（寄存器 ⇒ `CFXREG`，`trap`/`escape` ⇒ `ILLI`；Vast 未实现 cfx 的 `escape` 仍按 `DADAO-12 §5.4` ⇒ `CFXESC`）。
- **异常原因编码（`m20-qemu-001`；`DADAO-12「cg4 - 同步异常现场寄存器」/「cfx_ptw - page table walker」`）**：`excp_cause_id` 是 `[15:0]` 内的**一位** one-hot 同步 cause；`[63:16]` 保留为 0。PTW/TLB 故障统一为 `PTWFAULT`（`1<<15`），细节是 `cfx_ptw cg8 rc4` 的 16 位 one-hot（`bit0`–`bit7` MISS*、`bit8`–`bit14` NUPERM–NXPERM、`bit15` PTWACCERR，硬件写、软件只读），`cause_info`：缺失/权限 = 访问的 VA、`PTWACCERR` = PTE 物理地址；`CFXMEM` = 被访问的核内地址、`CFXPERM` = 触发指令地址（与 `excp_cause_ip` 同值）。PTW 故障按当前运行模式进对应 monitor（Tiny 无 PTW）。`dadao_cause_check()` 在异常进入时校验 `[63:16] == 0` 且恰一位，违反即 `exit(1)`（不静默屏蔽）。
- 安装根 `qemu-system-dadao` 由 `make install-host` 写入（ADR-0016 D9）。

## 补丁集

- 形态：**树形补丁集**（`patches/<上游相对路径>.patch`，一文件一补丁），清单见 `series`。
- 规范：`docs/Process-01-组件补丁组织与构建编排.md`；上位决策：`ADR-0002 D4`（rev. 2026-09-23）。
- 规模（2026-11-08 现场统计）：**66 份** = 新增 49 + 修改 17。
- 主要内容：`target/dadao` 骨架、`insn.decode` 解码、RD/RB/RA 指令语义、`translate.c` 拆分（12 个 `insn_trans/*.c.inc`）、控制流、TB 续接修复、SEE/semihosting（含唯一 RAM 段与 boot ROM 映射）；另有 17 处对上游既有文件的修改（`accel/tcg/cpu-exec-common.c`、`hw/Kconfig`、`hw/meson.build`、`include/qemu/base-arch-defs.h`、`include/system/memory.h`、`linux-user/{meson.build,mmap.c,qemu.h,signal.c,syscall.c,syscall_defs.h,user-mmap.h}`、`qapi/machine.json`、`qemu-options.hx`、`system/memory.c`、`target/{Kconfig,meson.build}`）。
- 用户态目标（`QEMU-062t` / P3）：`linux-user/dadao/**`（cpu_loop / elfload / signal / target_* 头 / 号表）+ `configs/targets/dadao-linux-user.mak`，`make build-qemu` 同时产出 `qemu-system-dadao` 与 `qemu-dadao`。

## 校验

```
make check              # 含 check-patch-tree（五断言）
python3 tools/infra/check_patch_tree.py
```
