# m20-spec-006: 架构册机型几何收敛 + power SRAM 三方一致

**模块**：spec
**项目里程碑**：M20
**依赖**：`m20-spec-005`（同改 `.tao/contracts/contract-see.md`，串行）；qemu 写者（`m20-qemu-006`）、chipyard 写者（`m19-chipyard-015`）释放后才能做引擎段
**可并行分片**：否（跨 spec/契约/三个引擎/tests/arch，全部串行；同一 worktree 内分阶段）
**预估**：2–3 天（跨五面；同类 `m20-spec-005` 实测 10 h 且只动 qemu+gem5）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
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
  - `vast`：`umon`/`smon`/`hmon` 各 64 KiB，`ptw`/`cache`/`hart`/`uart`/`time` 各 8 KiB，`pmem` 8 KiB（`R|W`，无 `X`），`power` 8 KiB（`R|W|X`），内部偏移均为 `0x3ff_0000_0000`。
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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

（待填）
