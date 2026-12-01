# m20-testcases-042: arch -d cpu dump 超 128 MiB 上限（umon-012/013 + power）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同族，共用 `runlimit.py` dump 上限与 power/umon 载体窗口）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地

## 背景

arch 载体 `-d cpu` 日志体积超过 `runlimit.py` 的 128 MiB 上限被 `RC_DUMP_CAPPED` 截断，签名 0 槽、无法完成比对。power 与 umon 是同族（150 条目已明确 power 两条归 061，本册合并处理）。

## 范围（逐个失败例）

1. `ISS-m20-150` `arch-umon-012/013`：`-d cpu` dump 134,427,067~135,266,304 B > 134,217,728 B（128 MiB），qemu 与 gem5 atomic/timing 均复现，签名 0 槽。现码证据：`tests/arch/common/runlimit.py` `DEFAULT_MAX_DUMP=128<<20` 超限即 `RC_DUMP_CAPPED`。
2. `ISS-m20-061` power qemu 腿：dump 134,916,594 B > 128 MiB。现码证据：`tests/arch/power/power_vast.py:708` 已用 `-dfilter 0x…+body_len` 限定窗口仍超限。

## 验收

1. 定位 dump 超限根因（power 腿 body/ROM 为何产生 ~135 MB `-d cpu` 日志：dfilter 窗口失效/指令数爆炸），并收窄窗口或修正 dfilter，使 `arch-umon-012/013` 与 `arch-power-001/002` 在 qemu（与 gem5 对应腿）上正常产出签名并 PASS。
2. dump 体积现场派生：证据脚本实测 dump 字节数 < 上限并打印（禁写死「已收窄」结论）。
3. 不依赖「调高上限」掩盖：若仅提高 `DEFAULT_MAX_DUMP` 而不查根因，须说明为何该根因可接受（经用户认可）——默认**不收窄上限**，优先收窄窗口。
4. 注入：还原旧 dfilter/窗口 ⇒ dump 超限、该例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
5. 范围对账：改动仅限 `tests/arch/common/runlimit.py`、`tests/arch/power/**`、`tests/arch/umon/**`（如需）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-042`）；不提交 git；不改 `spec/`/契约/引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

## 完成区

**测试结果**：qemu 8 腿（4 例 × `modes.yaml` 声明模式）全 PASS；gem5 6 腿 PASS，`arch-power-001` 3 腿各红 1 槽（成因是 gem5 的 `cfx_power cg6` 块 1，见 ISS-m20-302，非本病因）；`run_arch --self-test`、`check-tests-index`、`check-knowledge-refs`、`check_power|check_fence --selfcheck` rc=0；证据 `run.sh` 30 项全 PASS（含 4 路注入）。

**修改文件**：`tests/arch/umon/umon_fence.py`、`tests/arch/power/power_vast.py`、`tests/arch/power/expected.yaml`、`tests/arch/power/gen_power_rtl.py`、`tests/arch/power/check_power_rtl.py`；记账 `issues-m20.yaml` + `manifests/issues-counts.lock.toml`（`--update`；二者不在任务书列出的文件集内，但「新 issue」要求必须记账，越界在此披露）。`runlimit.py` **未改**（上限没动）。

**验收结果**（运行期证据目录内 `run.sh`，rc=0）：
- 性质判定：dump 超限**不是**上限过严、也不是 `-d cpu` 开太宽——是载体**自陷循环**。旧载体写 `cfx_hmon cg3 rc10`（R3 后 reserved ⇒ `CFXREG`），异常向量仍指预置 hmon 段 ⇒ 每轮重跑 prelude 再跳回 body；每轮 1 份 body 窗口 dump（~17 KB），10 s 内 ~7.7k 轮 ⇒ 134 MB。
- 修法：`rc10`/`rc8` ⇒ `RC_VECTOR=15`/`RC_SWITCH=14`；cause 改读 `cg4 rc4`/`rc2`；`escape ..., 1` ⇒ `cg5 rc2 = cause_ip+4` 后 `escape cfxHA`（`imms18=0`）；power 的 `cg4` counters/`cg6` scratch ⇒ `cg7 rc0/2–5`/`cg7 rc63/62`。
- dump 现场实测（上限 134,217,728 B 现场读，`run.sh` 内每腿打印、非写死）：qemu 8 腿 **87,905–1,054,860 B**、gem5 942,893–10,162,301 B；同例跨次方差来自 `-d cpu` 按 TB 入口记录（链式跳过与否），判据以 `run.sh` 现场派生为准。
- 注入：回退 rc10 ⇒ `arch-umon-012` 红且 `dump_capped=True`（134,424,326 B）；`escape imms18=1` ⇒ `arch-power-002` 红；去掉 `-dfilter`（全量 `-d`）⇒ 修好的载体仍绿（5,485,274 B）、坏载体 + 全量 `-d` ⇒ 再次 `dump_capped`；三处 `cp`+md5 还原均回绿。

**新发现/坑**：① `-dfilter` 对 `-d cpu` **生效**（窗口外 prelude 的 PC 不进 dump），所以「全量 `-d`」不是病因；真正变量是异常向量回指预置段形成的自陷环。另：qemu-system 的 `-D` 只是日志文件名，没有 start/end 时间窗，能收窄 `-d cpu` 的只有 `-dfilter`（地址窗）。② `DADAO-12 §3.4/§3.6` 的 R3 重排（`rc8/rc10` ⇒ reserved、`escape imms18` SBZ）在多份载体里没同步：本任务修掉 umon/power，另登记 ISS-m20-300/301（`tools/gem5/check_node_escape_intr.py`、`tests/arch/umon/check_cfx02_regs.py`）。③ `cfx_power cg6` 块 1：gem5 返 `desc 3`（= `§2.1` 的 power SRAM 行 + `Kaiwu §4`），QEMU 返 0（= `Kaiwu §3`「其余块 exists=0」）⇒ 两处 spec 冲突**待裁定**，不是「QEMU 缺块」（ISS-m20-302）。④ 任务书写的预留号段 `ISS-m20-113`–`119` 与派单口径 `ISS-m20-300`–`309` 不一致，按派单用 300–303。

**遗留问题**：① `arch-power-001` 的 chipyard 腿 180 s/900 s 均超时（ISS-m20-303），本任务未取证；② gem5 `arch-power-001` 3 腿各 1 槽红（ISS-m20-302）；③ `runlimit.DEFAULT_MAX_DUMP` 保持 128 MiB，未收窄也未放宽；④ 记账档 `issues-m20.yaml`/`issues-counts.lock.toml` 越界（记账所需，已披露）。

## 审阅记录

#### 第 1 轮 engineer 自审

**判决**：实现可交付（全部 finding 已修或已登记），状态 `待验收`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 power 的 `_config_slots` 仍是合并前寄存器图（`cg4` 当 counters、`cg6` 当 scratch），首跑 `arch-power-001` 在 `cfx_power cg6 rc0` 写处吃 `CFXREG` 并自陷 | ✅已修 | `cg7 rc0`/`rc2–rc5` + scratch `cg7 rc63/62`（`§3.8`） | qemu `arch-power-001` hmon 36 槽与 `expected.yaml` 逐槽相同（含 `cfx_id=63`、counter=0、`0x5a5a…`/`0xa5a5…` 回读） |
| F2 power 的 smon/umon 模式切换仍写 `rc10`/`rc8`（reserved）⇒ 两条腿自陷 | ✅已修 | 改 `RC_VECTOR=15`/`RC_SWITCH=14`（hypv 行与目标模式行共 6 处） | qemu power-001 smon/umon + umon-012 smon/umon 全 PASS（`modes=[2,3]`/`[0,3]`） |
| F3 两载体故障处理程序用 `escape cfxHA, 1`（`§5.1`：`imms18` 非 0 ⇒ `ILLI`），`arch-umon-013`/`arch-power-002` 在 handler 内二次自陷 | ✅已修 | 读 `cg5 rc2` → `add.si 4` → 写回 → `escape cfxHA`（`imms18=0`） | 013 slots 全 `0x100`（ILLI）、002 slots 全 `0x4`（CFXREG），两例 PASS |
| F4 handler 读 cause 用 `cg5 rc2`（出口意图）而非 `cg4 rc4`（cause id） | ✅已修 | `cg4 rc4` = cause id、`cg4 rc2` = cause ip（`§3.5`） | 注入回退后失败形态与旧版一致；修正后 013/002 的 cause 槽正确 |
| F5 证据脚本首版把「dump 超限」判定写反（`dumpcheck` 失败反而记 `capped=0`），注入 (a) 误报 FAIL | ✅已修 | 新增 `cappedcheck`（读 driver `run.json` 的 `dump_capped`），(a)/(d) 两处改用 | 重跑 run.sh 30/30 PASS（注入 (a) 打印 `dump_capped=True dump_bytes=134424326`） |
| F6 gem5 `arch-power-001` 各模式第 15 槽 = 3（QEMU=0）：`§2.1` 表列 power 另有 8 KiB SRAM，gem5 符合 spec，QEMU 缺块 | ❌不修（出组件范围） | 未改期望值（改则 qemu 腿必红、需组件修复）；证据脚本改为「恰好 1 槽、且实际 0x3」的精确断言 | 登记 ISS-m20-302；run.sh 三个 gem5 power-001 检查全 PASS |
| F7 `arch-power-001` chipyard 腿 180 s 超时 | ⏸延后（登记 ISS-m20-303） | 无（验收口径是 qemu + gem5 同因校验；RTL 取证不在本任务） | 900 s 复核同样超时（`semi.out` 0 B）；标定 `arch-umon-013` RTL 62 s/10 槽 |
| F8 是否「调高阈值掩盖」 | ✅确认未发生 | `DEFAULT_MAX_DUMP`/`DADAO_ARCH_DUMP_MAX` 均未改（证据脚本现场读 128 MiB 比对） | `git diff` 中无 `runlimit.py`；run.sh 每腿打印 `cap=134217728` |


#### 第 1 轮 reviewer 验收

**判决：Accepted**（验收命令块在我自己的重跑下全绿；3 条文档级 finding 交 architect 收尾改）

**重跑记录**（任务 worktree、相对路径；退出码取被检命令本身）
- `python3 tests/arch/run_arch.py --self-test`→rc=0；`make check-tests-index`→rc=0；`make check-knowledge-refs`→rc=0；`tools/infra/check_issues.py`→rc=0（87 open/72 closed，基线随 300–303 更新）
- 运行期证据目录内 `run.sh`→**rc=0，PASS 30 / FAIL 0**（qemu 8 腿 + gem5 6 腿 + power-001 gem5 3 腿 + 4 路注入）
- 我自跑：`arch-power-001 hmon` qemu dump=**10,900,220 B**/36 槽/PASS；`arch-umon-012 hmon` dump=**4,571,060 B**/16 槽/PASS；`arch-umon-013 hmon` rc=0。`run.sh` 内现场读的 8 腿 qemu dump = 87,905–1,054,860 B、gem5 = 942,893–10,162,301 B，均 < 上限 134,217,728（`DEFAULT_MAX_DUMP` 现场读）
- 注入①向量回退 `rc10`（`cp` 备份）：`exit_code=-3`、`dump_capped=True`、**dump=134,811,108 B > 134,217,728**、签名 0 槽 ⇒ 与 ISS-m20-150 形态一致；`cp` 还原后 md5 `72069e0f…` 与注入前相同、回绿 rc=0
- 注入② `runlimit.dfilter` 返 `[]`（全量 `-d`）：修好的载体仍 PASS、dump=931,795 B < 上限 ⇒ 「窗口非病因」成立；还原后 md5 `bc2f4513…` 相同
- 对账：注入前后 `git status --porcelain -uall` 逐行 diff 无差异、三个目标文件 md5 一致；`git diff --name-only` = 8 个声明文件

**规范依据（我自读 spec）**：`DADAO-12 §3.4` 表 `cg3 rc10 = reserved（访问 ⇒ CFXREG）`、`rc14/rc15 = switch_run_mode/excp_vector`；`§3.5 cg4 rc4 = cause_id`、`rc2 = cause_ip`；`§3.6 cg5 rc0–rc3 出口意图、rc4+ reserved`；`§5.1`「`imms18 != 0` ⇒ `ILLI`」；`§3.8 cg7 rc0/2–5 计数、scratch 自 rc63 向下 N≥2` ⇒ 改后 `RC_VECTOR=15`/`RC_SWITCH=14`、`cg4 rc4/rc2`、`cg7 rc0/2–5`+`rc63/62` 全部一致。

**约束核验**：阈值未放宽（`runlimit.py` md5 未变、`DEFAULT_MAX_DUMP=128<<20`、diff 无该文件）✓；两载体仍带 `-dfilter` ✓；范围 = 8 个声明文件，`components/**`/`spec/`/契约改动 **0** ✓；未提交 git ✓；完成区 17 行、无运行期路径 ✓；状态 `待验收` ✓。

**gem5 归因核对**：逐槽 diff 证实**只有槽 15**（期望 0 / 实际 3），其余 35 槽两侧逐槽相同 ⇒「同一张表、只差块 1 的值」成立；方向可采信（`DADAO-12 §2.1` 的 power SRAM 行 + `Kaiwu §4` Vast 表 + 变更日志「power 在 Vast 设 SRAM」），但不完整（见 F1）。

**Finding（文档级，architect 收尾改，不阻断）**
- F1 `ISS-m20-302`/完成区：`spec/Kaiwu` §3「`cfx_power` 的 `cg6`」测试机约定明写「其余空间块 `exists = 0`」，恰是 QEMU 与登记值的做法；`DADAO-12 §2.1` 亦写「`cfx_power` 是否设 SRAM 由平台规范规定」。故「期望只与 QEMU 现状一致」不成立（它与机器规范一致）⇒ 改写为「spec 内部冲突（§2.1/Kaiwu §4 ↔ Kaiwu §3）待裁定」；`attr=7` 无 spec 出处，删或标待定。
- F2 完成区 dump 数字：我重跑 qemu 8 腿 = 87,905–1,054,860 B，与完成区写的 3.0–11.2 MB 不同（同例跨次方差大，源于 `-d cpu` 按 TB 入口记录、链式跳过与否）；上限判据在 `run.sh` 内现场派生，无门控影响。
- F3 `ISS-m20-300`「一进入就自陷」为静态推断（`cfx2rc(3,3,10,22)` 属实，我未实跑该 gem5 工具）⇒ 措辞降为「按 §3.4 应自陷（未实跑）」。
