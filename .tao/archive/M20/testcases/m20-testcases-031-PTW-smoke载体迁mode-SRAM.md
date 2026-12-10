# m20-testcases-031: PTW smoke 载体迁 hmon mode SRAM（`R_DADAO_ABS48 out of range` 收口）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-003`（Vast 几何：BootROM 64 KiB / umon·smon·hmon 各 64 KiB SRAM 已冻结）；`m20-testcases-028`（step5 64 KiB BootROM：power@0/hmon@0x2800/smon@0x4420/表@0xE000）；`m20-testcases-029`（arch 载体按运行模式落位，`common/sram.py` 入口 = `base+0x2000` + env 机制）；`m20-qemu-004` / `m20-chipyard-004` / `m20-gem5-008`（三平台 mode SRAM 可装载窗口）
**可并行分片**：否（同改 `ptw_carrier_tlb.py` + `README.md`，单一载体单一写者）
**预估**：3–6 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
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

**测试结果**：`check-arch-smoke` 目标体 rc=0（[1/3] 10 case；[2/3] 25 服务；[3/3] **33/33 checks = 20 cases**，条数由 `--list` 现场派生）；`run_arch --self-test` rc=0；`make check-tests-index` rc=0（旧几何残留 0）；`--selfcheck` rc=0。gem5（shim）抽测 001/009/013/015 rc=0。注入（`ENV_BASE` 回 `BOOTROM_BASE+0x200000`）⇒ driver rc=2、`R_DADAO_ABS48` 2 命中；`cp`+md5 还原 ⇒ 001 回绿。
**修改文件**：`tests/arch/ptw/ptw_carrier_tlb.py`、`tests/arch/ptw/README.md`、`Makefile`（未动 `ptw_tlb.lds`/modes.yaml/共享 env）。
**验收结果**：① `make -o install-host -o build-bootrom _locked-check-arch-smoke` rc=0，[3/3] 33/33；② hmon/smon/umon env 构建均 0 命中 `R_DADAO_ABS48`；③ 第 3/4 条门控 rc=0（见测试结果）；④ 注入可达 FAIL + 还原回绿（见上）；⑤ 证据 `<运行期证据目录>/run.sh` 12/12 PASS rc=0。
**新发现/坑**：① **装载路线偏离任务书字面（已实测）**：`-machine kaiwu-vast,bootrom-image=step5` + **ELF** `-kernel` 被 QEMU K0 契约拒（`ELF-VA-TO-PA`；Vast `dadao_k0_contract` 恒真）；无 BootROM 的 path A 接受 `e_entry=base+0x2000` 但以 **cfx63/power** 运行（`CFXCODE:63`），承载不了 cfx_hmon 语义。故用与 `check_mode_env`/`check_cache` 相同的 **step5 BootROM + raw `-kernel`**：镜像头是生成的拷贝 stub（以 hmon 身份把四段拷进 `sram.entry("hmon")`，再绝对 `jump [rb,rd0,0]` 交接；e_entry=profile ENTRY `0x10_0000`）。env/body 落点、四段偏移、`ENV_BASE` 与任务书一致。② 015 实测：QEMU 上 hmon 对 step5 BootROM 的 store 无论清不清 `cfx_power cfxmem` 源位都 `ILLI`（缺省掩码已放行源 cfx3）；RTL 的 `CFXMEM` 差异仍在（`ISS-m20-040` 面，未改语义）。③ `PT_L1` 改用 step5 的 `PTBR=0`（旧自建 `0x3FF0_0000` 已不生效）。
**遗留问题**：① smon/umon 仍红、未转绿：master 同 case/mode rc=2（链接期 `R_DADAO_ABS48`），本分支 rc=1（运行期 timeout）。新增定位：`common/env-smon|env-umon` 仍写 `cg3 rc10` 向量（**0.8.0（2026-11-26）条目**（`spec/DADAO-12` L1220/L1222）已移 `rc15`）⇒ 写 reserved 得 `CFXREG`，`trap cfx_hmon` 落回 step5 固件再跳 ENTRY ⇒ 拷贝 stub 重入，**未到达 cfx3 取指面**；env 属只读共享件，按 master 同红登记 `ISS-m20-045`，本件不改。② `modes.yaml` 第 92 行「body 留在载体自己的 ROM 里」为陈旧文案（`m20-testcases-031` 后 body 已落 hmon mode SRAM）——按 reviewer F3「不改、只登记」保留，归后续清理；Makefile `[3/3]` echo「15 cases」已改「20 cases」（本件 architect 收尾）。

## 审阅记录

#### 第 1 轮 engineer 自审

**范围披露**：只改任务书列出的两文件；`ptw_tlb.lds` 未命中（`--selfcheck`/索引盘点均未要求）。共享 `common/env-*`/`env.lds`/`sram.py`/`node_probe_prelude.py` 只读复用。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 首版拷贝 stub 用 `add.si rd`（0x59）改 `rb3/rb5`，指针不前进 ⇒ 死循环 | ✅已修 | 改 `P.add_si_rb`（0x5B） | 001 由 TIMEOUT 变 PASS；P3 33/33 |
| F2 umon 沿用旧「body 在 ROM」的 `ENV_COPY_OCTAS=0`/`ENV_UENTRY=BODY_BASE`，user 不可取指 | ✅已修 | 改拷贝 body+tail 到 `sram.U_BODY`，`ENV_UTAIL` 按拷贝落点 | P5 三模式构建 rc=0；运行仍红属 env rc10（F6） |
| F3 `.envperm` 窗口上界用 `P.BOOTROM_SIZE`（旧 64 KiB ROM 语义），且代码窗止点误取 `STACK_TOP` | ✅已修 | 改 `ENV_WINDOW_END = sram.STACK_TOP_OFF - 0x4000`（STACK 起点 0xC000） | 构建 rc=0；selfcheck 四段次序/止点断言 |
| F4 任务书字面（step5+ELF、e_entry=base+0x2000）不可达 | ✅实测并披露 | 采 step5 + raw `-kernel` + 拷贝 stub | path C+ELF 原始报错、path A `CFXCODE:63` 均留日志 |
| F5 `--selfcheck` 未核落点/窗口 | ✅已修 | 加 `ENV_BASE==sram.entry(hmon)`、`base+0x2000`、四段次序/止点断言 | P1 rc=0；注入 ENV_BASE 时 P1/P3 亦红 |
| F6 smon/umon 红因（env 写 `cg3 rc10`） | ❌不修（只读共享件） | 仅登记 | 见遗留①；master rc=2 / 分支 rc=1 对照 |

#### 第 1 轮 reviewer 验收

**判决：Accepted**（以下全部为 reviewer 亲自重跑的真实输出与退出码；3 条 finding 均不阻断，architect 收尾处理）

**重跑记录（均在仓库根执行）**
- `make -o install-host -o build-bootrom _locked-check-arch-smoke` ⇒ **rc=0**；尾部 `33/33 checks passed` 与 `check-arch-smoke: PASS`；carrier 日志 `PASS` 行 33 条、唯一 case 20 个、`R_DADAO_ABS48` 0 命中。`--list` ⇒ `20 cases, 33 checks`，与 `grep -c '^- id: arch-ptw-' tests/arch.yaml`（=20）一致，**非写死 15**。
- 运行期证据目录内 `run.sh` ⇒ **rc=0，`SUMMARY: PASS (12 checks, 0 failures)`**：P3 `33/33 checks passed`、P4 `0 命中`、P5 `3 built`、P6 `self-test: PASS`、P7 `结果: PASS（…旧几何残留 0）`、I2 `driver rc=2, hit=2`、I3 md5 相等、I4 `1/1 checks passed`。脚本审核：P2/P3/P5/P7 期望值现场派生（`$checks`、`grep -c`），无恒真、无两支同果；I2 有可达 FAIL。
- **独立注入（不走 run.sh）**：`ENV_BASE` 改回 `P.BOOTROM_BASE + 0x200000`（`cp` 备份 + md5 记档）⇒ `--selfcheck` **rc=1**（`FAIL ENV_BASE 0x10000001f0000 ≠ sram.entry(hmon) 0xfff00002000`）；`--only arch-ptw-001` **rc=2**、`R_DADAO_ABS48 out of range: 281474978762804` 2 命中（与任务书原始报错同值）；`cp` 还原后 md5 `167645dfd892611d453025fbbd942dfa` 与注入前相等 ⇒ `--selfcheck` rc=0、`--only 001` **rc=0** `1/1 checks passed`。
- master 对照：同一注入态 `--mode smon --only arch-ptw-001` ⇒ **rc=2**（链接错）；本分支 **rc=1**（`FAIL … rc=TIMEOUT`、`0/1 checks passed`）——与完成区披露一致，按 `ISS-m20-045` 同红登记，不判本件失败。

**约束逐条核验**
1. 主目标 ✅ rc=0 / 33/33 / 20 cases 现场派生（见上）。
2. 落点与跳转 ✅ `ENV_BASE = sram.entry("hmon")` = `0x0fff_0000_2000`；实测四段 `.env 0x0000` / `.body 0x1000` / `.envtail 0x4000` / `.envperm 0x5000`，payload 末 `base+0x7898` < STACK `base+0xC000`（<40 KiB），不压 SIGNATURE/DUMP；交接为 `load_rb(2, ENV_BASE)` + `jump_rrii(2,0,0)` = **绝对** `jump [rb,rd0,0]`，`ENV_OFF` 残留 grep 0 命中。
3. 装载路线偏离 ✅ **必要且等价**：reviewer 实测 `-machine kaiwu-vast,bootrom-image=step5 -kernel <链到 0x0fff_0000_2000 的 ELF>` ⇒ rc=1 `K0 ELF kernel … ELF-VA-TO-PA: … (expected p_paddr = p_vaddr - 0x20000000000)`（`dadao-machine.c:1419` 命中 `dadao_k0_load_kernel`，Vast 恒满足 `dadao_k0_contract`）⇒ 任务书字面路线不可达；raw `-kernel` + 拷贝 stub 与 `check_mode_env.py:297/302`、`check_cache.py:273/278` 同款（`bootrom-image` + `objcopy -O binary`），`e_entry` = profile `entry=0x10_0000`。
4. 015 ✅ `ROM_STORE = P.BOOTROM_BASE + 0xC000` = `0xffff_ffff_c000`（64 KiB 内）；`expected.yaml` 未改（cause 仍 `ILLI`），实测 `PASS arch-ptw-015 … rc=0x00`（`cause_info` = 指令编码，非 `CFXMEM`）——判据未为变绿而改。
5. smon/umon 根因 ✅ **成立，可据此另立任务**：spec `DADAO-12` §3.4 表行 L379/L381（`cg3 rc8`/`rc10` = reserved ⇒ `CFXREG`）+ L387「`rc14`/`rc15` …由原 `rc8`/`rc10` 迁入，原 `rc8`/`rc10` 归 reserved」；§3.1 L320/L322/L327、§3.3 L362/L364 同；QEMU `helper.c` `cfx_mode_reg()`（L2201–2211）对 rc8/rc10 返回 NULL ⇒ `CFXREG`（L2304 注释「A software write is CFXREG」）。env 侧：`env-smon/env.S:55`（`_start` 首个动作 `cfx2rd cfx_hmon, cg3, rc10`）、L68/L70/L75/L77（cg2）、L82/L84/L108（cg3）；`env-umon/env.S:126/128/133/135`（cg0）、L140/L142（cg3）；`env-hmon/env.S` 完全不写向量（注释「本环境不改 cfx_hmon 的 hypv 向量」）⇒ 与实测（hmon 33/33 绿、smon TIMEOUT）一致。
6. 范围 ✅ `git status -uall` 恰 3 项（carrier / README / 任务书）；完成区 8 行 ≤30、无构建树/源码树/临时目录/家目录等运行期路径；未提交 git；共享 `common/env-*`、`env.lds`、`sram.py`、Makefile、`ptw_tlb.lds` 0 改动；`git diff` 无「银行」。

**finding（不阻断，architect 收尾改）**
- **F1** 装载窗口 guard 比所述不变量松 0x2000：`build_image` 的 `len(payload) > ENV_WINDOW_END(0xC000)` 与 `.envperm` 上限 `ENV_WINDOW_END - ENV_PERM_OFF` 都以 **ENV_BASE** 为原点，却套用 **base** 原点的 `0xC000` ⇒ 形式上允许 payload 到 `base+0xE000`（压 STACK `base+0xC000`）。实测当前 `.envperm=0x898`、总末 `base+0x7898` **合规**；建议改 `ENV_WINDOW_END - ENTRY_OFF`（0xA000）并同步 `assemble_env` 的 limit。
- **F2** 完成区「0.8.1 已移 rc15」版本归属不准：该迁移记在 spec 变更 **0.8.0（2026-11-26）** 条目（L1220/L1222），0.8.1（L1200 起）无此条（文档头版本确为 0.8.1）；寄存器编号结论本身正确。
- **F3** Makefile `[3/3]` echo「15 cases」与 `modes.yaml`「body 留在 4 MiB ROM」陈旧文案（工程师已披露、越界未改）。

#### 第 2 轮 architect 收尾（reviewer 3 条 finding）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 窗口 guard 原点混用（真 bug） | ✅已修 | 新增 `ENV_WINDOW_SIZE = ENV_WINDOW_END - sram.ENTRY_OFF`（`0xA000`）；`build_image` `len(payload) > ENV_WINDOW_SIZE`、`assemble_env` `.envperm` 上限 `ENV_WINDOW_SIZE - ENV_PERM_OFF`（`0x5000`） | `make -o install-host -o build-bootrom _locked-check-arch-smoke` rc=0、[3/3] **33/33**；`--selfcheck` rc=0；注入 `ENV_WINDOW_SIZE=0x5500` ⇒ rc=2 `SETUP: env-hmon .envperm 段 3448 B 越过窗口（1280 B）`；`cp`+md5（`89fe5dd1…`）还原 ⇒ 回绿 |
| F2 版本归属不准（文档） | ✅已修 | 完成区「0.8.1 已移 rc15」→「**0.8.0（2026-11-26）条目**（`spec/DADAO-12` L1220/L1222）已移 rc15」 | 寄存器编号结论不变 |
| F3 越界陈旧文案（只改一处） | ✅改 Makefile、登记 modes.yaml | Makefile `[3/3]` echo「15 cases」→「20 cases」；`modes.yaml`「body 留在载体自己的 ROM」不改、仅登记（完成区遗留②） | smoke echo 显示 `(20 cases)` |

**文件集对账**：改动集 = `tests/arch/ptw/ptw_carrier_tlb.py` + `tests/arch/ptw/README.md`（engineer 已改）+ `Makefile` + 本任务书；与完成区「修改文件」一致，无越界（`modes.yaml` 未改、共享 env/`ptw_tlb.lds` 未动）。

**commit**：`c0a5d18d7`（本分支 `m20-testcases-031`；档位 = 正常提交，reviewer Accepted；文件集对账 = 4 文件与完成区一致，无漏提/越界；未 push）。
