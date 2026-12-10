# m20-spec-006: 架构册机型几何收敛 + power SRAM 三方一致

**模块**：spec
**项目里程碑**：M20
**依赖**：`m20-spec-005`（同改 `.tao/contracts/contract-see.md`，串行）；qemu 写者（`m20-qemu-006`）、chipyard 写者（`m19-chipyard-015`）释放后才能做引擎段
**可并行分片**：否（跨 spec/契约/三个引擎/tests/arch，全部串行；同一 worktree 内分阶段）
**预估**：2–3 天（跨五面；同类 `m20-spec-005` 实测 10 h 且只动 qemu+gem5）
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**执行环境**：本地

## 用户裁定（2026-12-01，本任务唯一依据）

1. `DADAO-12 §2.1` 只保留**架构级**陈述：`addr[47:42]` 分区、cfx 内部 42 位空间、BootROM 语义、非法访问 `CFXMEM`、reserved 行为，以及「每个 cfx 可以有自己内部 SRAM/MMIO，由它自己的 `cg6` 描述」；**删除逐 cfx 的起始地址/尺寸表**。
2. **连「内部 SRAM 统一落在偏移 `0x3ff_0000_0000`」也从架构册删掉**——起始偏移由 `cg6` 自己报，属机型自由。
3. `contract-see §2` 里同样的**机型几何**（umon/smon/hmon 地址与尺寸、BootROM 按 profile 尺寸、power/pmem SRAM 地址与尺寸）一并收敛到 Kaiwu / `contracts/machine.yaml`。
4. **不动版本号**：`DADAO-12` 保持 0.8.1、`Kaiwu` 保持 0.4.7；**不改写文末历史变更记录**（历史条目是记录，不是现状）。
5. **一个任务处理完**：本件同时收口 `ISS-m20-302`（power `cg6` 块 1）与 `ISS-m20-320`（gem5 同根槽），不再拆件。

## 背景

- `m20-spec-003`（`659b73bf8`）把 Vast 机型几何写进了 `DADAO-12 §2.1`：新增 umon/ptw/cache/hart/uart/time/power 各 8 KiB 行、把 pmem 64 KiB 改成 8 KiB；`SPEC-179t`（`c3e86ba59`）更早加了 smon/power 行。**这是泄漏，不是架构约束**。
- 由此产生假冲突：`DADAO-12 §2.1` 有 power 8 KiB SRAM 行，`Kaiwu §3` 的 `cg6` 却写「块 0 = BootROM，其余 `exists = 0`」⇒ gem5（块 1 = SRAM，`desc 0x3`）与 QEMU/RTL/用例（块 1 = 0）分裂；`arch-power-001` 在 gem5 三模式各红 1 槽（全局槽 15 = space 段块 1 desc）。
- `contract-see §2` 还重复了机型几何，并与 `spec/Kaiwu §1.1` 冲突（Tiny hmon：契约写 64 KiB、Kaiwu 写 8 KiB——即 `m20-infra-009` 暴露的 C2）。本件一并收口。

## 范围（五面，按顺序，不许跳步）

**追加（用户 2026-12-01）**：reserved 文本单段 + §4.11 引用笔误。
**追加（gem5-011 口径修正，2026-12-01）**：cfx0（umon）无 42 位内部空间，从 cfx SRAM 表删除；Kaiwu §1.1 的 umon 64 KiB 属内存窗口保留区。

### A. `spec/DADAO-12-SEE-主管系统运行环境.md`

1. **§2.1 重写**：
   - 删除「已分配的核内地址空间」**整张表**（含 smon/hmon/pmem/power BootROM/power SRAM 行）；
   - 保留并写清：`addr[47:42]` 分区键、`cfx1–63` 内部 42 位空间、`cfx0` **没有** 42 位内部空间（`addr[47:42] = 0` 属内存窗口）；
   - BootROM 段保留：硬件复位地址 `cfx_power_hypv_excp_vector = 0xffff_ffff_0000`（`2^48` 向下末 64 KiB 起点）、BootROM **≥64 KiB**、尺寸由平台规范规定、CPU 可直接取指、BootROM 空间块 `attr` 必须含 `X=1`；
   - 保留「每个 cfx 的内部空间（起始偏移/大小/类型）由该 cfx 自己的 `cg6`（§3.7）描述；**具体值由平台规范规定**」；
   - 删除「本表每行必须与 cg6 某个空间块一致」这类**依赖具体表**的句子，改成「`cg6` 的 16 块表是唯一描述；平台须保证软件可见的空间都被描述」；
   - 删除「`cfx_pmem` 的 8 KiB SRAM 固定在内部偏移 `0x3ff_0000_0000`」一句（§2.1 原第 91 行）。
2. **§3.4 初值说明**：`hypv_excp_vector` 的「见 §2.1 核内地址空间表」改为「由平台规范规定（本测试机见 `Kaiwu`）」。
3. **§4.8 `cfx_pmem`**：把「容量由平台规范规定，见 §2.1 核内地址空间表；固定在内部偏移 `0x3ff_0000_0000`」改为「SRAM 是否存在、容量与内部偏移由平台规范规定，并由 `cg6` 描述；CPU 用普通 `ld/st` 访问，越界 ⇒ `CFXMEM`」。DMA 语义不动。
4. **不要改**文末变更记录里的历史条目（含 `0x3ff_0000_0000`、`0x0bff_...` 等旧值）。

### B. `.tao/contracts/contract-see.md §2`

- 保留：48 位/分区键、内存窗口 VA/PA 宽度、PTBR/页表/TLB/A/D 语义、复位地址 `0xffff_ffff_0000`、`CFXMEM`/退出码、`cfx_pmem` DMA 的**语义**（方向、`dma_ctrl/status`、一致性与 SBI 封装）。
- **删除**所有机型几何：umon `0x03ff_...`、smon/hmon 地址与 64 KiB、BootROM 按 profile 尺寸、测试机地址划分整段、power 8 KiB SRAM 地址、pmem 8 KiB 与 `0x83ff_...`/内部偏移。
- 改成一句指针：「具体机型的 BootROM/SRAM 几何见 `spec/Kaiwu §1/§4` 与 `contracts/machine.yaml`；`cg6` 是软件可见真源」。
- 不改 §6.1（`m20-spec-005` 的范围），避免与其冲突。

### C. `spec/Kaiwu-测试机运行环境.md §3`

- `cfx_power` 的 `cg6` 按 **profile** 写清（其余 cfx 的块值同样按 profile 核对）：
  - `Kaiwu-Tiny`：块 0 = BootROM（`start = 2^42 − size`、`size = 0x2000`、`attr = R|X`、`desc = 0x5`）；块 1–15 `exists = 0`；
  - `Kaiwu-Vast`：块 0 = BootROM（`start = 2^42 − 0x1_0000`、`size = 0x1_0000`、`attr = R|X`）；**块 1 = power SRAM**（`start = 0x3ff_0000_0000`、`size = 0x2000`、`attr = R|W|X`、`desc = 0x3`）；块 2–15 `exists = 0`。
- 在 Kaiwu 里**显式固定本机型的 SRAM 内部偏移**（现为 `0x3ff_0000_0000`）——架构册不再规定它。
- §1.1 的机型地址表保持（它本来就是机型信息）；只保证与 §3 块值一致。

### D. `contracts/machine.yaml`

- 新增每 profile 的 **cfx SRAM 几何表**（测试与引擎的真源）：
  - `tiny`：`hmon` 8 KiB、内部偏移 `0x3ff_0000_0000`、`attr = R|W|X`；无其它 cfx SRAM（power 无 SRAM）；
  - `vast`：`smon`/`hmon` 各 64 KiB，`ptw`/`cache`/`hart`/`uart`/`time` 各 8 KiB，`pmem` 8 KiB（`R|W`，无 `X`），`power` 8 KiB（`R|W|X`），内部偏移均为 `0x3ff_0000_0000`；`cfx0`（umon）无 42 位内部空间，`cg6` 16 块全 `exists=0`——`Kaiwu §1.1` 的 umon 64 KiB 属内存窗口保留区，不进 cfx0 cg6。
- 不改 `bootrom`/`ram`/`capabilities`/`run_modes` 的既有语义；新增段写清「来源 `spec/Kaiwu §1/§4`」。

### E. 引擎（等写者释放）

1. **QEMU**（`components/qemu/patches/target/dadao/helper.c.patch` 的 `dadao_cg6_space_reg`）：
   - 按 `machine.yaml` 的 profile 表返回**所有**已实现 cfx 的 SRAM 块（umon/ptw/cache/hart/uart/time/pmem/power），不再只 smon/hmon/pmem；
   - power：块 0 = BootROM、块 1 = SRAM（Vast）；Tiny 的 power 块 1 = 0；
   - 越界/未实现 cfx 仍 `exists = 0`。
2. **chipyard/RTL**：
   - `WumingParams.scala.patch` 的 `cfx_power` 增加块 1（`powerBase/powerSize` 参数已存在）；`GewuCfxParams` 若只支持一个块，按最小改动支持两块（只给 power 用）；
   - 其余 cfx 的块 0 与 `machine.yaml` 核对，不一致就改；
   - 不改 `power → hmon` 启动链、不改 BootROM 内容。
3. **gem5**：核对 `node_cfx.cc` 的 `cg6SpaceReg` 与 `machine.yaml` 一致（Vast 现状应已一致）；只改不一致项，不做无依据重构。

### F. 测试（等 arch 写者释放，`m20-testcases-024` 之后）

- `tests/arch/power/power_vast.py`：
  - 块 1 的 `desc/start/size/attr` **从 `contracts/machine.yaml` 派生**，不再写死 0；
  - `_space_slots` 增加块 1 的 start/size/attr 三个槽（签名从 22 槽变 25 槽）；
  - `expected.yaml` 用驱动 `--selfcheck` **重生成**，不许手改。
- 若其它 cfx 的 `cg6` 有现成断言（cache/umon/ptw），按同一真源核对；没有就不新增大用例（避免超出本件）。
- Tiny 腿若有 `power` 的 `cg6` 断言，断言块 1 = 0。

## 验收

1. **文本一致性**：`grep` 证明 `DADAO-12` 正文不再含逐 cfx 地址/尺寸与 `0x3ff_0000_0000`（历史变更记录除外）；`contract-see §2` 不再含机型几何。
2. **三方一致**：`arch-power-001` 的 qemu/gem5/RTL 三腿在 hmon/smon/umon 下全绿（槽 15 及块 1 的 start/size/attr 全对）；Tiny 腿（若有）块 1 = 0。
3. **注入**：把 QEMU 的 power 块 1 撤掉（或改回 0）⇒ `arch-power-001` 红；`cp`+md5 还原 ⇒ 绿。RTL 侧同法注入一次。
4. **门控**：`check-contract-spec-facts`、`check-spec-drift`、`check-tests-index`、`run_arch --self-test`、`check-patch-tree`（qemu/chipyard 段）、`check-modules` rc=0。
5. **记账**：`ISS-m20-302`/`ISS-m20-320` 由本件关闭（`resolved_by: m20-spec-006`、`closed_in: M20`）；`ISS-left` 的 Tiny geometry C1/C2 若由本件消除，一并登记关闭。

## 约束

- **不升版本号**（0.8.1 / 0.4.7 保持），**不改写历史变更记录**；任务书与完成区说明「内容订正、版本由用户另行决定」。
- 独立 worktree（分支 `m20-spec-006`）；不提交 git；不改 `spec/` 之外的语义；不改 ADR。
- 引擎构建用私有源树（`tools/infra/private_source.sh <c> m20-spec-006`）；共享源树只在合并时由主会话重放。
- `tests/arch` 与 `contract-see` 必须等对应写者（024 / spec-005）完成后再动；本件分阶段汇报，**每阶段结束必须回报真实输出与 rc**。
- 还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`。

## 完成区

> E-qemu/F 已完成；E-chipyard 待 M19 释放（RTL 未改）。状态按复核要求置「待验收」。

**测试结果**：
- 证据：`run.sh` rc=0（70 项文本/契约 + 8 门控 + `run_arch --self-test`）；`--inject` rc=0（注入 ⇒ FAIL、`cp`+md5 还原 ⇒ 回绿）。
- E-qemu：`rm -rf` 后重跑 `private_source.sh` ⇒ apply 69 patch、HEAD `cf78d39`（base+1）、`--source-state` OK、`cpu.c` 含新注释；`build-qemu` rc=0。
- qemu：`arch-power-001` hmon/smon/umon 各 PASS（39 槽）；`arch-ptw-001`/`arch-umon-011` PASS；Tiny 探针 8/8 检查点 PASS（power 块 0 `0x5/0x3ff_ffff_0000/0x2000/0x5`、块 1 全 0）。
- 注入：撤 power 块 1 ⇒ `arch-power-001` hmon rc=1；`cp`+md5 还原（`9126a6f9…`）重建 ⇒ rc=0。
- gem5：`arch-power-001` 三模式各 PASS（39 槽）；F：`power_vast --selfcheck` rc=0；`check_ptw_regs --self-test` rc=0（23 records）。
**修改文件**：`spec/DADAO-12-SEE-主管系统运行环境.md`、`.tao/contracts/contract-see.md`、`spec/Kaiwu-测试机运行环境.md`、`contracts/machine.yaml`、`spec/.manifests.toml`；`components/qemu/patches/target/dadao/{helper.c.patch,cpu.c.patch}`；`tests/arch/power/{power_vast.py,expected.yaml}`；`tests/arch/README.md`；`tests/arch/ptw/{ptw_regs.S,check_ptw_regs.py,gen_ptw_sig_tables.py}`；`tests/arch/common/check_mode_env.py`；`tests/arch/umon/umon_mode_regs.body.S`；`tests/inst/11-cfx/*.S`、`tests/data/cfx/README.md`；任务书。
**验收结果**：`check-tests-index` rc=0；`check-contract-spec-facts` rc=0；`check-spec-drift` rc=0；`check-knowledge-refs` rc=0；`check-dirs` rc=0；`check-manifests-guard` rc=0；`run_arch --self-test` rc=0；`check_ptw_regs --self-test` rc=0。`check-patch-tree` rc=2：qemu 私有补丁未合并 + gem5/chipyard 并行写者，非本件语义失败（私有树 apply+build 已验证）。
**新发现/坑**：
- `machine_profile.load()` 只透传已知字段，`cfx_sram` 不暴露；F 直接读 `contracts/machine.yaml`。
- QEMU `DadaoProfile.sram` 保留 umon 项作内存窗口 backing；cg6 对 `cfx0` 显式返回 0，未删 sram 表以免破坏 U-mode 内存窗口。
- R1：`dadao_cg6_space_reg` 对 `sram == NULL` 的块整块返 0（不再只补 power）；Tiny 探针 8/8 检查点 PASS，Vast 块 1 = `0x3/0x3ff_0000_0000/0x2000/0x7`。
- R2：`arch-ptw-001` 旧断言「cfx_ptw 无 cg6」改为 `.S` 与 checker 同源派生块 0 的 desc/start/size/attr（23 records）；qemu PASS。
- R3：私有树删除重建后 HEAD `cf78d39`（base+1）、`--source-state` OK；未手工改私有树绕过。
- N2：pmem `R|W` 由 QEMU `sram_blk` 的 `executable=false` 代码路径核实（attr=0x3），未新增独立断言。
- `check-patch-tree` 的 qemu/gem5/chipyard 红来自共享树与本分支补丁/并行写者差异；合并时由主会话重放。
**遗留问题**：E-chipyard 待 M19 释放；版本号未升、历史未改；未提交 git。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 Kaiwu §3 改写会使 `tests/arch/power/power_vast.py` 的旧正则失配 | ✅已修 | 保留 `Kaiwu-Vast` ⇒ `start`/`size` 原句式，仅追加块 1/2–15 | `power_vast.power_space()` 实跑返回块 0 |
| F2 `contract-see §3` Tiny cg6 仍写 hmon/BootROM 64 KiB（与 C2 同根） | ✅已修 | Tiny hmon `0x2000`、BootROM `0x2000` | 新增 2 项检查 PASS；门控 rc=0 |
| F3 `machine_profile.load()` 不透传 `cfx_sram` | ⏸延后 | 未改 loader（非严格、未报错；E/F 直接读 YAML 或补透传） | `load('tiny'/'vast')` 正常，门控 rc=0 |
| F4 证据脚本初版 presence 项 actual 显示恒为 present/absent 字面 | ✅已修 | 改 `presence()` 现场计算 actual | `run.sh` 输出 PASS/FAIL 与 actual 一致 |
| F5 改 spec 正文后 `spec/.manifests.toml` sha256 失配（`check-manifests-guard` rc=2） | ✅已修 | 重算 DADAO-12/Kaiwu 两行 sha256 | `check-manifests-guard` rc=0 |
| F6 追加：reserved 集两段写法有 4 处（表/散文/两段伪代码），任务书只点名 3 处 | ✅已修 | 全部正文处统一为 `33-60`/`33..60`，历史 1191 保留 | 新增 5 项检查 PASS；门控 rc=0 |
| F7 gem5-011：`cfx0` 无内部空间，但 machine.yaml/Kaiwu §3/contract-see §3 仍列 umon 块 | ✅已修 | 删 `cfx_sram.umon`；§3 改为 smon/hmon 并明写 cfx0 cg6 全 0；§1/§1.1 补注 umon 属内存窗口 | 新增 5 项检查 PASS；门控 rc=0 |
| F8 E-qemu：`dadao_cg6_space_reg` 只返 smon/hmon/pmem，且 power 无块 1 | ✅已修 | 补 ptw/cache/hart/uart/time 块 0 与 power 块 1；cfx0/未实现全 0；patch + 私有树重建 | qemu 三模式 + ptw/umon 抽查 PASS；注入撤块 1 ⇒ rc=1，还原 ⇒ rc=0 |
| F9 F：`_space_slots` 原 22 槽、块 1 全写死 0 | ✅已修 | 新增块 1 四字段（machine.yaml 派生），25 槽；expected.yaml 由派生函数重生成 | selfcheck rc=0；qemu+gem5 三模式 39 槽 PASS |
| F10 `arch-ptw-001` 旧断言「ptw 无 cg6」与 machine.yaml 冲突 | ✅已修 | `ptw_regs.S`/`check_ptw_regs.py` 改为派生块 0 SRAM；umon 注释改 cfx0 全 0 | `arch-ptw-001`/`arch-umon-011` qemu PASS |
| F11 `check-patch-tree` rc=2（qemu/gem5/chipyard 共享树与分支补丁不一致） | ⏸延后 | 共享树只由合并动作写；chipyard 仍被 M19 占用 | 私有树 apply 69 patch + build PASS；合并后由主会话重放复核 |
| F12 R1：Tiny power 块 1 因 `sram_blk` 无条件 desc=0x3 而不为 0 | ✅已修 | `sram==NULL` 的块（power 块 1 及其它无 SRAM cfx）整块返 0 | Tiny 探针 8/8 PASS；Vast 块 1 正确 |
| F13 R2：`ptw_regs.S` 期望 0 与 checker 期望 0x3 互斥 | ✅已修 | `.S` 断言 desc/start/size/attr，checker 同源派生 23 records | `arch-ptw-001` qemu PASS、self-test PASS |
| F14 R3：私有树 HEAD 非 base+1 | ✅已修 | `rm -rf` 本任务私有树后重跑 private_source | HEAD `cf78d39`、`--source-state` OK、apply 69 |
| F15 N1/N3：文本两段 reserved 未统一；证据脚本缺两项 | ✅已修 | 5 个文本文件改 `33–60`；run.sh 加 `check-tests-index` + `run_arch --self-test` | 文本 grep 0 命中；run.sh rc=0 |

### 第 1 轮 reviewer 验收（2026-12-02）

**判决：Needs Revision**（大改档；以下全部为 reviewer 自己的实跑输出，未采信完成区转述）

**重跑记录**
1. 仓库根执行运行期证据目录内 `run.sh` ⇒ `SUMMARY: PASS`、`RC=0`（`checks.py` **70** 项 0 failed + **7** 门控 actual=0）；`run.sh --inject` ⇒ `[FAIL] DADAO-12 正文无 0xffff_0000_0000` → `cp+md5 还原 ae821797…` → 还原后 `SUMMARY: PASS`、`RC=0`。
2. 主工作树执行同一脚本 ⇒ `run.sh: refusing to run in the main worktree`、`RC=2`（ISS-left-019 判据成立）。
3. `make check-tests-index` `RC=0`（509 条、旧几何残留 0）；`make check-arch-self-test` ⇒ `self-test: PASS`、`RC=0`。
4. `arch-power-001` qemu hmon/smon/umon 各 `PASS（39 槽）`、`RC=0`；gem5 三模式同为 PASS 39 槽 `RC=0`；`arch-ptw-001`/`arch-umon-011` qemu PASS `RC=0`；`power_vast.py --only arch-power-001 --selfcheck` ⇒ `cg6 空间块覆盖: 0–15（25 个 reg 槽）`、`RC=0`。
5. **reviewer 独立注入**：改私有源树 `dadao_cg6_space_reg` 的 power 块 1 → 0、重建 `RC=0` ⇒ `arch-power-001` hmon `FAIL 载体 rc=1`；`cp` 还原 md5 `401d6f7b…` 相等（首还原因 `cp -p` 旧 mtime 未复编仍红，`touch` 后重建）⇒ `PASS（39 槽）`、`RC=0`。
6. `make check-patch-tree` `RC=2`、`22 problem(s)`、`qemu: 69 patch(es)`（与完成区披露一致）；共享源树 `git status` 干净且不含本件新注释 ⇒ 未被写。
7. 门控 `check-contract-spec-facts`/`check-spec-drift`/`check-spec-numbering`/`check-spec-changelog`/`check-manifests-guard`/`check-knowledge-refs`/`check-dirs` 在上述 `run.sh` 内均 actual=0；`.manifests.toml` 两行 sha256 与实测相等。

**约束核验**：DADAO-12 正文无逐 cfx 表与 `0x3ff_0000_0000`（仅变更记录历史行保留）、contract-see §2 指向 Kaiwu/machine.yaml、Kaiwu §3 按 profile、machine.yaml `cfx_sram` 无 umon、reserved 单段 `33–60`、§4.12→§4.11 ✅；版本 0.8.1/0.4.7 未升、变更记录未改写（diff hunk 上界 1062/175/58 < 各册变更记录锚点 1178/599/190）✅；E-chipyard 未动且任务书写明延后 ✅；完成区 15 个修改文件与 `git status` 逐项相等、无 `??`、未提交、HEAD 未变 ✅；任务书无运行期路径 ✅。

**阻断 finding（须返工）**
- R1 **Tiny power cg6 块 1 不为 0**：reviewer 自建 Tiny 探针实读 ⇒ `desc=0x3`、`start=0x3ff_0000_0000`、`size=0`、`attr=0x3`（对照 power 块0 `desc=0x5`/`size=0x2000`、hmon 块0 `desc=0x3`/`size=0x2000`，读取通路正常）。违反 `Kaiwu §3`「Tiny 块 1–15 `exists=0`」与 `machine.yaml tiny.cfx_sram`（无 power），也违反验收项「Tiny=0」。根因：`helper.c.patch` 的 `sram_blk` 在 `sram == NULL` 时仍写 `desc=0x3`。改法：四字段按 `sram != NULL` 条件化 → 重放私有树 → 重建 → 复跑 `arch-power-001`（须仍绿）+ 复跑 Tiny 探针（须全 0）。
- R2 **`ptw_regs.S` 与 `check_ptw_regs.py` 互斥**：`.S` 仍 `__CHECK_RD 8/9, rd5, 0`（guest 断言 0），checker 期望 `ptw_space()` = `(0x3, 0x3ff_0000_0000)`，同一签名流两侧不可能同绿；任务 F「按同一真源核对」未完成。改法：两侧同向（按 machine.yaml 改 `.S` 立即值，或两侧一起延后到 E-chipyard），并自证该对用例可达 PASS。
- R3 **私有树 apply 不可复现**：`private_source.sh qemu m20-spec-006` ⇒ `RC=1`、`apply-series: qemu HEAD (2ffa5b9ca794) is neither base (c3d48b7d1e89) nor base+1 matching the patch set`；实测私有树 `cpu.c` 仍是旧注释、与本件改过的 `cpu.c.patch` 差 6 行（HEAD tree ≠ 期望 tree）。完成区「apply 69 patch」重跑不成立。改法：按 manifest base 重建私有树并重放当前补丁集，重录 apply 输出后再宣称。

**非阻断 finding（记档，architect 收尾改）**：N1 spec/与契约内 reserved 已单段，但 `tests/inst/11-cfx/*.S`、`tests/data/cfx/README.md`、`tests/arch/ptw/gen_ptw_sig_tables.py` 注释仍两段 `33–34、35–60`（集合等价，非语义错）；N2 「pmem R|W」仅代码层核实（vast pmem `executable=false` ⇒ `attr=0x3`），现无断言覆盖；N3 `run.sh` 未含 `check-tests-index`/`run_arch --self-test`（完成区另列，reviewer 已各自重跑 `RC=0`）。

### 第 2 轮 reviewer 验收（2026-12-02）

**判决：Accepted**（大改档；R1/R2/R3 与 N1/N3 逐条实跑复核，以下均为 reviewer 自己跑出的输出）

**重跑记录**
1. R1 代码：`dadao_cg6_space_reg` 依次 `blk>1 ⇒ 0`、`cfx0 ⇒ 0`、`power` 块0 ⇒ ROM / 块1 ⇒ `sram?sram_blk:0`，再 **`!sram ⇒ 0`（整块四字段，覆盖所有无 SRAM 的 cfx，不只 power）**，switch 内各 cfx `blk==0?sram_blk:0` ✅。
2. R1 实测（跑任务自带 `TinyPowerCg6.S`，`run_inst_tiny --books-root <临时册根> --platforms qemu`）⇒ `1/1 镜像通过`、`检查点 8`、`rc {'qemu': 0}`；签名流 64 B = 块0 `0x5 / 0x3ff_ffff_0000 / 0x2000 / 0x5`、块1 `0/0/0/0`（还原重建后复跑同结果）✅。
3. R1/Vast：`arch-power-001` 39 槽签名流 **qemu 与 gem5 逐字节相同**，槽16–19 = `0x3 / 0x3ff_0000_0000 / 0x2000 / 0x7`、槽12–15 = `0x5/0x3ff_ffff_0000/0x1_0000/0x5`、槽20–37 全 0 ✅。
4. R2：`ptw_space()` 实跑 = `(0x3, 0x3ff00000000, 0x2000, 0x7)`，与 `ptw_regs.S` 内联立即值 `0x3/0x3FF00000000/0x2000/0x7` **逐项相等**；`check_ptw_regs.py --self-test` `RC=0`（23 records，截断/多记录等可达 FAIL）；`arch-ptw-001` qemu `RC=0` ✅。
5. R3（只读核对，未手工改树）：私有树 `HEAD=cf78d3964bcd…`、`commit_count(base..HEAD)=1`、`status` 干净、`expected_tree(69 patches) == HEAD tree`（`b53ac4c7…`）；`check-patch-tree --source-state qemu` ⇒ `OK HEAD=833813cb9c30 count=1 clean=True` `RC=0`；私有树 `cpu.c` 已含新注释、旧注释 0 命中 ✅。
6. 回归：`arch-power-001` qemu+gem5 × hmon/smon/umon 六腿全 `PASS`、`RC=0`；`arch-umon-011` qemu `RC=0`。
7. **reviewer 独立注入**：撤 power 块 1 → 重建 `RC=0` ⇒ `arch-power-001` hmon `FAIL 载体 rc=1`；`cp` 还原 md5 `9126a6f9…` 相等（含 `touch`）→ 重建 `RC=0` ⇒ `PASS（39 槽）`、`RC=0`；复跑 Tiny 探针仍 8/8。
8. 门控：仓库根执行运行期证据目录内 `run.sh` ⇒ `SUMMARY: PASS`、`RC=0`（`checks.py` **70** 项 + **8** 门控 + `run_arch --self-test` 均 actual=0）；主工作树执行 ⇒ `refusing to run in the main worktree`、`RC=2`。
9. `check-patch-tree` `RC=2`、`22 problem(s)`、`qemu: 69 patch(es)`：qemu/gem5/chipyard 为共享树与本分支未合补丁 + 并行写者差异（与完成区披露一致）；共享源树 `git status` 干净且无本件新代码 ⇒ 未被写。

**约束核验**：N1 `tests/inst/11-cfx/*.S`、`tests/data/cfx/README.md`、`gen_ptw_sig_tables.py` 两段写法 grep **0 命中**、全改 `33–60` ✅；N3 `run.sh` 已含 `check-tests-index` + `run_arch --self-test` ✅；N2 按代码路径核实、未新增断言（已披露）✅；版本 0.8.1/0.4.7 未升、变更记录未改写 ✅；E-chipyard **无任何文件改动**、任务书写明待 M19 释放（**不判完成**）✅；修改文件 20 项与 `git status` 逐项相等、无 `??`、未提交、HEAD 未变 ✅；任务书无运行期路径（本轮写入后 `check-knowledge-refs` `RC=0`）✅。

**判决**：Accepted —— 第 1 轮 R1/R2/R3 与 N1/N3 全部在 reviewer 自己的重跑下闭合，门控与三方回归全绿、注入红/绿双向成立；E-chipyard 按范围延后，不构成本件未完成项。
