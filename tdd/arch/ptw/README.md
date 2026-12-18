# tdd/arch/ptw — cfx4（TLB/PTW）用例与 RTL 承载

本目录是 cfx4 的 arch scope：24 条 `arch-ptw-*`（14 条 +
超页/小页缺失 6 条 + monitor
连续/嵌套进入 2 条 + 普通页 warm→missing 2 条；QEMU/gem5 期望在 `expected.yaml`），以及 cfx4 的 RTL 承载。

## 文件

| 文件 | 作用 |
|------|------|
| `ptw_carrier_tlb.py` / `check_tlb.py` | QEMU/gem5 的载体与驱动入口（`kind: driver`，`--only <case>`） |
| `expected.yaml` | 24 条 case 的期望清单（大类/子原因/`cause_info` 语义/已接线签名槽/来源 §） |
| `ptw_geometry.py` | 页表几何与缺失位名：从 `sdd/spec/DADAO-12` 现场派生（`--selfcheck`） |
| `ptw_sig.S` + `ptw_sig.lds` + `gen_ptw_sig_tables.py` | **RTL 承载**：同一组 case id/期望；`--defsym PTW_CASE=1..13、15 与 16..25` 选场景（015 的 stub 在 `.ptstub` 段，装到 PA RAM 后经超页映射取指；024/025 的 warm→missing 取指 stub 在 `.ptda`/`.ptda_m` 段，经 L2 普通页映射取指） |
| `check_ptw_rtl.py` + `rtl-coverage.yaml` | RTL 驱动与 24 条 case 的覆盖清单（`signature`/`guest`/`partial`/`gap`） |
| `ptw_regs.S` / `check_ptw_regs.py` | cfx4 寄存器面 + 地址路由（由原 `hdl/tools/chipyard/ptw/` 迁入） |
| `ptw_walk.S` + `gen_ptw_walk_tables.py` / `check_ptw_walk.py` | 两级步查 + A/D + 故障（由原 `hdl/tools/chipyard/ptw/` 迁入） |
| `ptw_tlb.S` + `gen_ptw_tlb_tables.py` / `check_ptw_tlb.py` | I/D TLB（由原 `hdl/tools/chipyard/tlb/` 迁入） |

命名按 `tdd/arch/README.md`：`ptw_` 前缀、`check_*`/`gen_*`、`.S`/`.lds`；
**不建** `data/` 子目录。

## 签名流

机制只有一份：汇编侧 `tdd/shared/asm/signature.inc`（`SIG_BEGIN`/`SIGUPD`/
`SIG_DUMP`；旧 `__REC` 就是 `SIGUPD`），host 侧 `tdd/shared/signature.py`
（`parse`/`compare`）。`check_ptw_regs/walk/tlb.py` 不再自带 `unpack` 解析器；
`check_ptw_rtl.py` 用同一 `parse`/`compare`。

`arch-ptw-002/006/007` 的 RTL 槽与 QEMU/gem5 **逐字节相同**：`ptw_sig.S`
用与 `ptw_carrier_tlb.py` 同一组数据地址/PTE 值（DA/DB/DC、`hsju=0x8`、
`frags=0xFF`）。其它 case 的签名流为 0 槽（QEMU/gem5 侧也是 0 槽），判据是
guest 内断言（非零退出 = 该镜像内第 N 条断言失败）。

## 三方与差异

`run_arch.py --cfx 4 --platforms qemu,gem5,chipyard` 逐槽比较。RTL 的登记差异
在 `tdd/arch/expected-divergences.yaml` 的 `slots`（`scope: [chipyard]`、
`close_when` 必填）：cfx4 当前**没有**逐槽例外。**页表一律放在内存里**（PTE 用
内存物理地址，用户 2026-11-25 裁定），**PTWACCERR 不做用例**（`DIV-04`，已按该
裁定关闭）；`arch-ptw-007` 只留 `flush_ok` 两槽，`arch-ptw-014`（PTWACCERR「条目级
遇错即停」）整条删除（15→14 case）。

## 覆盖与缺口（不假装全覆盖）

`rtl-coverage.yaml` 是机器可读清单，`check_ptw_rtl.py --selfcheck` 与
`tdd/arch.yaml` 的全部 `arch-ptw-*` 双向核对。当前：`signature` 4 条
（002/006/007/**013**）、`guest` 20 条（001/003/004/005/008/009/010/011/012、
**015**、016–021、**022/023** 与 **024/025**）、`gap` **0** 条。`gap` 返回 77（`GAP`），不当作通过；
`run_arch` 只对清单登记过的 gap 放行。

**超页/小页缺失**：`arch-ptw-016`–`021` 逐位补齐
`cfx_ptw cg8 rc4` 的 bit1–3/5–7（`MISSDSP`/`MISSDSPF`/`MISSDGPF` 数据，
`MISSISP`/`MISSISPF`/`MISSIGPF` 取指）。触发条件取自 `sdd/spec/DADAO-12`
第 2/3/5 级；要清的 SPF/GPF 位与 VA 片段由 `ptw_geometry.py` 按
的 `bit = 8 + VA[28:26]` / `bit = 8 + VA[15:13]` 现场算出（片段取 1 号，即
bit9，证明「按 VA 选位」而不只是最低位）。RTL 侧同一组 case 写在 `ptw_sig.S`
的 `PTW_CASE=16..21`，逐个断言 `excp_cause_id = PTWFAULT`、`cg8 rc4` 恰好一位、
`cause_info` = 访问 VA。

**普通页小页 warm→missing**：`arch-ptw-024`（数据）与 `arch-ptw-025`（取指）
覆盖「先访问同页存在片段 1 填好翻译缓存，再访问/取指同页缺失片段 2」的
warm→missing 序列。几何与缺位由 `ptw_geometry.py` 从 `sdd/spec/DADAO-12`
现场派生（缺失片段 2 非最低位，验证 `VA[15:13]` 选位；存在片段 1 位保持 1）；
期望：缺失访问两次均报 `PTWFAULT` + `cg8 rc4` `MISSDGPF`/`MISSIGPF`，
`cause_info`/`cause_ip` 正确，存在片段随后仍可访问/执行。RTL 侧在 `ptw_sig.S`
的 `PTW_CASE=24/25`（取指 stub 由 `.ptda`/`.ptda_m` 段装入 PA RAM 后经 L2
普通页映射取指），QEMU/gem5/RTL 三方一致。

**013 从 gap 提升为 signature**：补齐
RTL 的 `cfx_pmem` SRAM 窗口后，`ptw_sig.S` 加 `PTW_CASE=13`（页表整表清零仍能
写/读 cfx_pmem SRAM；保留 cfx 的普通 ld ⇒ `CFXMEM`，`cause_info` = 访问地址），
签名流 3 槽 `[写后回读, cause_id, cause_info]`，与 QEMU/gem5 同一组值。

**RTL PTW cause 回归（0.8.1）**：把 RTL 的
`excp_cause_id` 对齐 `PTWFAULT`（`1<<15`）+ `cfx_ptw cg8 rc4` 的 16 位 one-hot 细节
（旧的高位位图 DGPTRAP/ADWBFAIL 等已删除；`CFXMEM`/`CFXPERM` 置位时 `[63:32]` 全 0）
后，RTL 承载的 case 全部转绿：`009/011/013` 由 known-red 变 `PASS`（rc=0），
`002/006/007` 不回归；`014` 已随后续裁定删除（用户 2026-11-25，`DIV-04`），
`015` 的 gap 关闭（见下）。`arch-ptw-013` 的签名槽 0
（cfx_pmem 写后回读）原先在 `SIGUPD` 前被 `INVAL_ALL` 覆写的 `rd6`
（`CTL_INVALID_ALL`）覆盖，记成命令字而非回读值；把 `SIGUPD`
移到回读断言之后（槽序不变），与 `expected.yaml` 的 MARK1 逐字节一致。

**015 关 gap**：RTL 承载补 `PTW_CASE=15`，判据现场派生、
**不从 RTL 观测反推**——`ILLI` 的 `cause_info` = 触发指令的 32 位编码
（`contract-see` 的 `1 << 8` 行 = `sdd/spec/DADAO-12`），触发方式取
的「`trap` 到 reserved `cfxha` ⇒ `ILLI`」（`cfxha` 取 reserved 集合最小值：spec 的
区间与 `sdd/data/opcodes.yaml` 的 `legality` 两份来源互校，编码由
`trap_ciii_cfx` 现场拼出）。触发指令的 IP 落在**内存窗口页**：stub 由镜像装到 PA
RAM 的 `.ptstub` 段（`0x2e00_0000`），经 `L1[0x1001]` 的 512 MiB 超页映射成 VA 后
**取指**执行（`VA[47:42] = 0`、`ptw_enable = 1`）。guest 断言：`ptw_enable = 1`、
`cause_id = ILLI`、`cause_info` = 该 `trap` 编码（非 0、非访存地址）、`cause_ip` =
窗口内指令地址；**对比面**在同一次运行里对同一站点做 reserved cfx 的普通 `ld` ⇒
`CFXMEM` + `cause_info` = 访存地址、`cause_ip` = 该 `ld` 的指令地址（不是 EA），
把「指令编码 vs 访存地址」两种 info 语义区分开。**QEMU/gem5 的 015 用同一组触发方式**（
`ptw_carrier_tlb.py` 的 stub 首指令 = reserved cfxha 的 `trap`；同一窗口页内
reserved cfx 的普通 `ld` 为 `CFXMEM` 对比面）——不再用「store 到 BootROM ⇒ `ILLI`」
载体：BootROM 属 `cfx_power` 核内地址空间，只读区 store 按 `sdd/spec/DADAO-12`
报 `CFXMEM`（rev. 2026-12-01），QEMU/gem5/RTL 三方一致。

## 盘点：位图 / 矩阵 / A/D / 替换 / 取指 / 越界（只核不造）

机器可读真源 = `expected.yaml`（QEMU/gem5 期望）+ `rtl-coverage.yaml`（RTL 承载）；
本节只做索引与结论，不新建用例。

**`cfx_ptw cg8 rc4` 16 位位图（`contract-see` = `sdd/spec/DADAO-12`）**

- bit0 `MISSIGP`（取指普通页缺失）— 已测：`arch-ptw-010`
- bit1 `MISSISP`（取指超页缺失）— 已测：`019`
- bit2 `MISSIGPF`（取指普通页小页缺失）— 已测：`021`（warm→missing：`025`）
- bit3 `MISSISPF`（取指超页小页缺失）— 已测：`020`
- bit4 `MISSDGP`（数据普通页缺失）— 已测：`010`
- bit5 `MISSDSP`（数据超页缺失）— 已测：`016`
- bit6 `MISSDGPF`（数据普通页小页缺失）— 已测：`018`（warm→missing：`024`）
- bit7 `MISSDSPF`（数据超页小页缺失）— 已测：`017`
- bit8 `NUPERM`（user 缺 `U`）— 已测：`011` 的 `checks_by_mode[umon]`
- bit9 `NJPERM`（jail 缺 `J`）— **moot**：`J` 不测（用户 2026-11-22 裁定；
  `modes.yaml` 无 jail 行）
- bit10 `NSPERM`（supv 缺 `S`）— 已测：`011` 的 `checks_by_mode[smon]`
- bit11 `NHPERM`（hypv 缺 `H`）— 已测：`011`（hmon 主检查 `nhperm`）
- bit12 `NRPERM`（读且 `R=0`）— 已测：`011`（三模式各一条）
- bit13 `NWPERM`（写且 `W=0`）— 已测：`011`（三模式各一条）
- bit14 `NXPERM`（取指且 `X=0`）— 已测：`011`（三模式各一条）
- bit15 `PTWACCERR`（PTE 物理访问/回写失败）— **moot**：用户 2026-11-25 裁定
  「页表必须放内存、不构建 PTWACCERR 用例」（`DIV-04`；`arch-ptw-014` 与 007 的
  `flush_adwbfail` 已删）

结论：**14 已测 / 0 缺 / 2 moot**（bit9 `NJPERM`、bit15 `PTWACCERR`）。该计数由
证据脚本现场从 `expected.yaml` 的 `subcause` 与 `contract-see` 位表派生
（不写死）。

**权限矩阵 `H/S/U × R/W/X`**：`arch-ptw-011` 逐格覆盖 —— hypv 行 `nrperm`/
`nwperm`/`nxperm` + `nhperm`（HSJU 缺 `H`）与优先级 `nhperm_before_nwperm`；
supv 行同样三条 `R/W/X` + `nsperm`（缺 `S`）+ 优先级 + `s_plus_u_allowed`/
`s_only_allowed`（无「S 排除 U」、非 hypv 不要求 `H`）；user 行三条 `R/W/X` +
`nuperm`（缺 `U`）+ 优先级 + `u_plus_s_allowed`/`u_only_allowed`。`J` 列不测
（同上裁定）；`R/W/X` 与 HSJU 正交（`sdd/spec/DADAO-12`）。`checks_by_mode`
与 `expected.yaml` 逐项核对，无缺项。

**A/D 置位与写回**：`006`（load+store 后 `clean` 回写出的 PTE = `A1D1` ⇒ 访问置位
`A/D`（`TLB-14`）+ `clean` 原子 OR 回写且保留条目（`TLB-15/17`）；`invalid` 不回写）
与 `007`（`flush` 回写 A/D 并删除）三载体同值（RTL 签名槽与 QEMU 逐字节相同）；
`002` 证明命中不重读 PTE。RTL 侧的 `ad-wb` 事件面（`kind=cmd|replace`）另由
`ptw_walk.S` + `check_ptw_walk.py --log` 核对，属实现层证据，不进 arch 逐槽清单。

**TLB 失效 / 替换**：失效面 `003`（`scope=VA`）、`004`（`range` 相交者、
`size=0`/保留 scope ⇒ `CFXREG`、`scope=all` 忽略 start/size）、`005`
（`ASID_ANY`/`G`）、`008`（写 PTBR/ASID/`ptw_enable` 不隐含失效）、`012`
（改 PTE 需显式失效）已测；**替换策略**（LRU 等）由实现决定、arch 不测，RTL 侧
`ptw_tlb.S` 的 `tlb-evict` 受害者序列由 `check_ptw_tlb.py --log` 对照 LRU 模型
（实现层证据）。

**I 侧取指 fault**：`010`（未映射 ⇒ `MISSIGP`）、`019/020/021`（超页 / 超页小页 /
普通页小页缺失）已测；015 另证明「IP 在 PTW 映射页内」时 `ILLI` 的 `cause_info`
仍是指令编码（取指本身经 PTW，且与访存地址区分）。

**PTW 越界 ⇒ `CFXMEM` / `PTWACCERR`**：`VA[47:42] ≠ 0` 的 cfx 空间旁路由 `013`
覆盖（`cfx_pmem` SRAM 在空页表下可读写；保留 cfx 的普通 `ld` ⇒ `CFXMEM`；
`TLB-40`）；`ptw_enable = 0` 的窗口访存 ⇒ `CFXMEM`（`TLB-41`）由 `009` 覆盖。
**PTE 的物理地址越界归 `PTWACCERR`（`cg8 rc4` bit15）而非 `CFXMEM`**
（`contract-see`「`PTWFAULT` 与 `PTWACCERR` 不互换」+ bit15），按
用户 2026-11-25 裁定不做用例（`DIV-04`）⇒ moot。

**monitor 异常帧的连续/嵌套进入**：`arch-ptw-022`（连续
两次进入：`MALIGN` 后 `ILLI`）与 `arch-ptw-023`（嵌套：外层 `PTWFAULT`，处理程序
内再触发 `CFXTRAP`）逐帧断言 `cg4 rc0`–`rc5`（prev run mode / prev cfx code /
cause ip / prev intr mask / cause id / cause info）与 `cg5 rc0`–`rc3`（出口意图），
以及 `cg7` 的 `excp_sync_num`/`trap_num`/`escape_num` 增量；嵌套用例按
「异常嵌套由软件解决」先快照外层现场、LIFO 恢复后逐层 `escape`。判据来自
`sdd/spec/DADAO-12`（不从平台输出反推）。两例只跑 hmon（帧在 cfx_hmon；
S/U 的同一语义在 cfx_smon/cfx_umon，另立用例）。022 的两次进入用 `MALIGN` +
`ILLI`；`CFXMEM` 的 `cause_ip` 由 015(b) 的对比面单独断言。

## H/S/U（J 不测）

22 条 case（001–013、015–021、024/025）在 **hmon/smon/umon** 各跑一次（`modes.yaml` 的
`modes: [hmon, smon, umon]`）；022/023 见上（只 hmon，`reasons` 逐模式登记）。镜像由「**step5 64 KiB BootROM**（`--bootrom`；power→hmon→
PTW on）+ `-kernel` 原始镜像」组成：镜像头是载体生成的拷贝 stub（step5 的 hmon
跳到 profile ENTRY 后，把 env/body 四段拷进 **hmon mode SRAM** 并以绝对 `jump`
交给共享环境），其后是 **共享** `common/env-<mode>/env.S` + 本 case 的 body；
进入/退出、异常向量、签名输出与 cfx 权限准备全部来自共享环境，不在本目录重写。
env/body 落 `sram.entry("hmon")`（`base + 0x2000`；`+0x1000` body、`+0x4000`
envtail、`+0x5000` envperm，止于 STACK `+0xC000` 之前），**不再内嵌 BootROM**
其中 015 的 store 目标仍是只读的 step5 BootROM。`arch-ptw-007`
的 PTWACCERR 子项与 `arch-ptw-014` 已删除（用户 2026-11-25：页表必须放内存、
不构建 PTWACCERR 用例，`DIV-04`）。

- 测试页 PTE 的 `HSJU = H|S|U`（`0xD`，J 不测）：`DADAO-12` 只查当前
  模式那一位 ⇒ 同一页在三种模式下都允许，**签名流与运行模式无关**，三方逐槽
  不必按模式分叉。
- **PTE 的 S/U 轴**（`arch-ptw-011` 的 `checks_by_mode`）：supv 下 `S=0`（H|U）
  ⇒ `NSPERM[34]`、`S=1` 即使 `U=1` 也允许（无「S 排除 U」）；user 下 `U=0`
  （H|S）⇒ `NUPERM[32]`、`U=1` 即使 `S=1` 也允许；两组都带 `R/W/X` 组合
  （`W=0`⇒`NWPERM` 等）与优先级（HSJU 先于 `R/W/X`：缺 S 且 `W=0` ⇒ `NSPERM`）。
  hypv 的 H 轴（`NHPERM`）保留。
- `cfx_access: [umon, smon, ptw, pmem, power]`：body 访问 `cfx_ptw`
  （PTBR/`ptw_enable`/TLB 命令）、`cfx_pmem`（013 的 SRAM 窗口）、`cfx_power`
  （固件 BootROM 取指；015 的 stub 走 PTW 映射的内存窗口页，不再 store ROM）；
  smon/umon 下**同步故障处理程序**在**当前模式
  监视器**（cfx_smon/cfx_umon）名下、**触发模式**里运行（读自身 `cg5`、`escape`
  回原指令之后），所以还要声明 `smon`/`umon`（写它们的异常向量、读它们的帧）。
   收口（原待裁定）：body 从 cfx3
  （hmon SRAM）取指在 user/supv 下走 **self 绕过**（`trap cfx_hmon` 后当前 cfx
  仍是 3）；同步异常进入 cfx_umon/cfx_smon 后当前 cfx 变成 0/2，故障处理程序
  的取指与读 cfx_hmon 现场要按 cfx_hmon 对应模式行判权 ⇒ 由
  `common/env-{smon,umon}/env.S` 在 hmon 阶段放开该行的
  `cfxmem`/`cfxreg`/`cfxexe` 源位（把原来只在本载体
  `_mode_prelude` 里的放行下沉到公共 env）。**umon 不把 body 拷到 U 页**（`ENV_COPY_OCTAS=0`，
  body 留在 hmon SRAM）：009/013 要求代码不依赖 PTW；同时把 L1[1..3] 恒等超页
  的 HSJU 改成 `0xF`（数据页/页表/EXIT_BLOCK 都在 L1[1]）。
- 环境的按需开关（缺省不变）：`ENV_PERM_ALLOW`（打开时同时清监视器 cfx 的
  源位）、`ENV_TLB_INVALIDATE`（改过 L1 的 U 位后丢掉旧转换）、`ENV_COPY_OCTAS=0`
  （不把 body 拷到 U 页），见 `common/env-README.md`。
- `R/W/X` 与 HSJU 正交；`J` 位按用户 2026-11-22 裁定不测。
## 板级（`board_cfx_run.py`）

`tdd/ee-vast/ptw_vast.S` + `check_ptw_vast.py` 是 cfx4 的**板级**探针
（`arch-ptw-vast-001`）：页表由 `cfx_pmem` DMA 播到 PA `0x1_0000`/`0x2_0000`，
PTBR 存字节地址，PTE 经恒等超页的 VA 别名读写；槽覆盖 TLB 缺失/填充/命中、
VA→PA、A/D 回写、`PTWFAULT`、`ptw_enable=0` 的 `CFXMEM` 与 PTBR 对齐遮蔽。
板上与 chipyard 仿真跑同一份槽体（`TBOARD` 只换收尾）。详见
`tdd/ee-vast/README.md` 的「Board probes」。

**RTL 侧只出 hmon**：`check_ptw_rtl.py` 收
  `--mode hmon|smon|umon`（与 `check_cache_rtl.py`/`check_hart_rtl.py` 同接口），
  允许集从 `modes.yaml` 现场取；cfx4 在 Vast 上没有 `<mode>` 行（U/S ⇒
  `CFXPERM`，`expected-divergences.yaml` 的 `DIV-09`）⇒ smon/umon 返回 77
  （`GAP`）并打印 DIV-09 原因，不静默按 hmon 跑；`run_arch --platforms
  chipyard` 因此不再因未知 `--mode` 参数 rc=2。`modes.yaml` 的 `cfx_access`
  是 QEMU/gem5 环境做权限准备的输入（RTL cfx4 没有 env 载体，U/S 访问本来就
  被 DIV-09 排除），RTL 侧只核对声明与允许集一致，不放宽掩码。
