# m20-llvm-006: E2E smoke 四例迁到 M19 新 Tiny 几何（entry 0x2000 / EXIT 0x30 / 无 +0x100 前缀）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（几何真源 `m19-spec-002`、`m19-testcases-002` 均已合入；本件只迁 `tests/unit/llvm/e2e/**` 四例，非阻塞）
**可并行分片**：否（四例同属 `tests/unit/llvm/e2e/`，单写者；且与 `check-lit` 证据脚本共用）
**预估**：1–2 h（无组件重建；纯测试资产迁移 + 一次 `make check-lit`/`check-unit`）
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（install-host；lit）

## 背景（问题根源 + 已核实事实，自包含）

`make check-lit` 的 L2 收口唯一红：`DADAO-E2E :: smoke_{arith,add,fp,jump}.test` 4 例（184/188，均 `Exit Code: 124` 超时）。根因是这 4 例是 `tests/unit/llvm/e2e/lit/` 里**仅存**的 raw 管线（`llvm-mc`→`llvm-objcopy --only-section=.text`→`dd` 拼前缀→`cat`→`qemu -kernel <raw>`），仍用 **M19 之前的旧几何**，而其它 e2e 例早已走 ELF 管线（`%clang`→`%crt0`→`%ld -T %linker_script`→`qemu -kernel <elf>`）。`m20-llvm-004/005` 复核均已独立证「与基线逐行相同」而放行，登记 `ISS-m20-009`；现在它成为 M20 收口门控唯一红，须迁移消除。

**旧几何（四例现状，逐条可复验）**：

1. `.test` 里 `dd if=/dev/zero of=%t.bin bs=256 count=1` + `cat %t.bin %t.code > %t.raw` —— 256 B = `0x100` 前缀 = 旧 `kernel_reserved=0x100`；旧入口 `0xffff_ff01_0100`（见 `m19-spec-002` finding ① 旧口径「0x10100 入口」、`m19-testcases-002` 待裁定 2 的 `0xffffff010100`）。
2. `.s` 里 `EXIT_BLOCK = 0xFFFF_FF7E_0000`，由 `set.zw rb16, wp0, 0x0000` / `or.w rb16, wp1, 0xff7e` / `or.w rb16, wp2, 0xffff` 拼出（wp2 高位 `0xffff`、wp1 `0xff7e`、wp0 `0x0000`）。

**新 Tiny 几何真源（本件不改，只对齐）**：

- `contracts/machine.yaml` tiny：`ram.base=0xFFFF_FF00_0000`、`ram.size=0x4_0000`（256 KiB）。
- `tests/ee-tiny/runtime.yaml`：`entry=0xFFFF_FF00_2000`（=`kernel_base`，`kernel_reserved=0`）、`exit_block=0xFFFF_FF00_0030`、`dump_base=0xFFFF_FF00_0800`（`dump_size=0x800`）、`signature_base=0xFFFF_FF00_1000`、`sp=0xFFFF_FF03_F000`。
- `spec/Kaiwu-测试机运行环境.md` §6.2 主 SRAM 表：`0x0030 EXIT_BLOCK`（16 B，退出码在 `+0x38`）、`0x0800 DUMP`、`0x1000 SIGNATURE`、`0x2000 ENTRY/raw 基址`（`kernel_reserved=0`，image_window `0x2_0000`）。

**后果**：旧前缀使 raw 代码落在 `0x2000+0x100=0x2100`，BootROM power→hmon 链跳 entry `0x2000` 处是 256 B 零填充（非 `_start`）；旧 `EXIT_BLOCK 0xffff_ff7e_0000` 在新 256 KiB RAM（`0xffff_ff00_0000..0xffff_ff03_ffff`）之外，SYS_EXIT 参数块写越界 ⇒ guest 永不退出 ⇒ qemu `Exit Code: 124`。

**对照关系（内容溯源，非执行必需）**：上游 `DADAO-0628` 的 `tests/e2e/smoke_{add,arith,jump}.s` + `tests/scripts/gen_e2e_binary.py` 是旧上游 ISA（`addi/add/halt` MMIO 停机）的 smoke，与本件无关——DADAO-v5 已把 smoke 改写为 Kaiwu ISA + semihosting `SYS_EXIT`，几何（EXIT_BLOCK/入口）是 DADAO-v5 特有（Kaiwu），**真源只在本仓 `spec/Kaiwu`/`contracts/machine.yaml`/`tests/ee-tiny/runtime.yaml`**，不从上游抄几何。

## 目标（分条，可验收）

1. **四例 `.s` 迁新 EXIT_BLOCK**：`EXIT_BLOCK` 由 `0xFFFF_FF7E_0000` → `0xFFFF_FF00_0030`，即三句 wyde 构造改为 `set.zw rb16, wp0, 0x0030` / `or.w rb16, wp1, 0xff00` / `or.w rb16, wp2, 0xffff`（仅 wp0 `0x0000→0x0030`、wp1 `0xff7e→0xff00`，wp2 不变）；同步更新注释里的旧地址字面量（含 `smoke_jump.s` 的逐指令 layout 注释「build SYS_EXIT block address (RAM)」「RAM base high wyde, profile tiny」等）。**不得改** `_start` 之后的被测指令逻辑、`br.nz`/`jump`（相对 rb0，与绝对入口无关）、`trap cfx_umon, 0x3FF00`（见「说明」口径）。
2. **四例 `.test` 去 `+0x100` 前缀**：删 `dd if=/dev/zero ... bs=256` 与 `cat %t.bin %t.code > %t.raw` 两步；`-kernel %t.raw` → `-kernel %t.code`（raw 直接落 `kernel_base=0x2000`，`kernel_reserved=0` 无保留前缀）。`-bios %bootrom` 与 `-M kaiwu-tiny` 保留不变（已证能到 guest 执行阶段，非红因）。
3. **期望按几何推导**（不抄实测）：这 4 例走 semihosting `SYS_EXIT` 退出码，**无** signature/DUMP 期望文件；唯一「期望」= ① EXIT_BLOCK 地址由 `MAIN_SRAM_BASE+0x0030` 推导（`0xffff_ff00_0030`），② 每例 guest 退出码 `0x00`（PASS）。迁完后 `check-lit` 四例应转 `PASS`。
4. **门控**：`make check-lit` 从 184/188 → **188/188**，rc=0；`make check-unit` rc=0；`make check-knowledge-refs` rc=0。
5. **证据脚本**：运行期证据目录内 `run.sh`，含**至少 1 路可达 FAIL**——把某例（建议 `smoke_add.s`）的 `EXIT_BLOCK` 注回旧值（`0x0000/0xff7e`，即 wp0 `0x0030→0x0000`、wp1 `0xff00→0xff7e`，或等效地把 `.test` 前缀加回 `bs=256`）⇒ 该例 lit 红（`Exit Code: 124` 或非 0 退出）→ `cp`+md5 还原 → 回绿；`run.sh` 默认档 rc=0。

## 范围（真源与落点）

- `tests/unit/llvm/e2e/lit/smoke_{arith,add,fp,jump}.test`（删前缀两 RUN 行、改 `-kernel` 路径）。
- `tests/unit/llvm/e2e/smoke_{arith,add,fp,jump}.s`（EXIT_BLOCK wyde 值 + 注释）。
- 本任务书。
- **不改**：`tests/ee-*` 固件/链接脚本、`spec/`、`.tao/contracts/`、QEMU/引擎、`Makefile`/门控、`tests/ee-tiny/runtime.yaml`、`contracts/machine.yaml`、`tests/case-ledger.tsv`（本件不增删 lit pattern，无需 `--write`）。**不升版本号**。

## 约束（硬约束）

1. 独立 worktree（分支 = `m20-llvm-006`）；不提交 git；证据脚本 = 运行期证据目录内 `run.sh`；完成区 ≤30 行、**无运行期路径**（禁 `.work/**`/绝对路径/构建树/安装根/家目录）。
2. 只动上节「范围」列出的文件；**不改** `tests/ee-*`、spec/契约/引擎/Makefile；**不升版本号**。
3. 本件无组件补丁/源树改动，**不重建 LLVM**；仅需 `make install-host` 已就绪的 host 工具链（`llvm-mc`/`llvm-objcopy`/`qemu-system-dadao`/`bootrom_tiny.bin`）跑 lit。若 `bootrom_tiny.bin` 陈旧需 `make build-bootrom`，须在完成区记录 md5 并核对 `spec/Kaiwu §6`。
4. 期望值以 `spec/Kaiwu §6.2` + `contracts/machine.yaml` + `tests/ee-tiny/runtime.yaml` 为准，不从实测反推。
5. 还原一律 `cp`+md5；禁 `git checkout`/`restore`/`stash`。
6. 术语红线：`bank`=寄存器组（本件不涉寄存器组，仅提醒注释措辞）。

## 验收（逐条贴真实 rc）

1. **修复前复现**：跑 `make check-lit`（或单跑 `llvm-lit` 这 4 例）记录 4 例 `Exit Code: 124`、总 184/188 —— 留真实输出作对照。
2. 修复后：4 例 `.s` 汇编 rc=0，`llvm-objdump` 反汇编确认 `EXIT_BLOCK` 三句编码为 `0xffff_ff00_0030`（wp0=`0x0030`、wp1=`0xff00`、wp2=`0xffff`）；`grep` 无 `0xff7e`/`0xFFFF_FF7E_0000` 残留；`.test` 无 `dd`/`bs=256`/`%t.bin` 残留。
3. `make check-lit` rc=0（**188/188**）；`make check-unit` rc=0；`make check-knowledge-refs` rc=0。
4. **可达 FAIL ≥1 路**：注入旧 EXIT_BLOCK（或加回 `+0x100` 前缀）⇒ 该例 lit 红（Exit 124 / 非 0），`cp`+md5 还原后回绿——留真实输出与 md5 闭合。
5. 约束逐条核：`git status -uall` 与完成区「修改文件」对账一致；无 spec/契约/引擎/Makefile/`tests/ee-*` 改动；未提交 git。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）

## 说明（边界、口径、假设）

- **signature/DUMP 与这 4 例无关**：4 例只用 semihosting `SYS_EXIT`（`rd16=0x18`、`rb16=EXIT_BLOCK`、`trap …, 0x3FF00`），不读/写 SIGNATURE（`0x1000`）、DUMP（`0x800`）；目标 1 里的「signature/DUMP 一致」只要求**不与之矛盾**（这 4 例天然满足），不产生新引用。
- **`trap cfx_umon, 0x3FF00` 是既有写法，非本次几何迁移项**：`spec/Kaiwu §5.1` 明确 semihosting 判定只看 `immu18[17:8]==0x3FF`、**与 `cfxha` 无关**（统一写法 `trap cfx_hmon, 0x3FF00`，但任意 `cfxha` 等效），故 `cfx_umon` 功能等价；`cfx_umon` 仍是合法别名（`m20-llvm-004` 未删）。**不改**它——除非实测发现新 QEMU 对 `cfx_umon` 译码异常（那才需要按 spec 统一写法改 `cfx_hmon` 并单列说明，非本件默认动作）。
- **入口（rb0=ENTRY）与 `_start` 落点**：`.s` 无 `.section`/`.align` 前缀，`_start` 即 `.text` 首指令、objcopy 后 offset 0；raw 落 `kernel_base=0x2000` 时首指令即 `_start`。若个别例首指令前有对齐 padding 导致落点偏移，需在完成区披露并修正（预期四例均无）。
- **分支落后 master 的派单提交**可能使 `check-milestones-fresh` 等非本件门控红（合并时消解），非本件范围。
