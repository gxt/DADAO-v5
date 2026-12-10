# m20-llvm-006: E2E smoke 四例迁到 M19 新 Tiny 几何（entry 0x2000 / EXIT 0x30 / 无 +0x100 前缀）

**模块**：llvm
**项目里程碑**：M20
**依赖**：无（几何真源 `m19-spec-002`、`m19-testcases-002` 均已合入；本件只迁 `tests/unit/llvm/e2e/**` 四例，非阻塞）
**可并行分片**：否（四例同属 `tests/unit/llvm/e2e/`，单写者；且与 `check-lit` 证据脚本共用）
**预估**：1–2 h（无组件重建；纯测试资产迁移 + 一次 `make check-lit`/`check-unit`）
**档位**：小改（复核 ≤20 min）
**状态**：已验证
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

**测试结果**：① 修复前单跑四例 `Failed: 4`（均 `Exit Code: 124`，rc=1），`make check-lit` 基线 184/188；② 修复后 `make check-lit` **188/188 rc=0**（四例 `0.05s` 内 PASS）；③ `make check-unit` **rc=2**，仅两个**基线红**成员：`check-picolibc-tests`（`math_test` blocked `link error (unclassified)`）与 ir-lli（structural：2 个未归类 `.ll`），二者输入与本次 8 文件不相交（见「新发现/坑」）；④ `check-case-ledger`/`check-tests-index`/`check-knowledge-refs` 均 **rc=0**，无需 `--write`；⑤ 证据脚本 29/29 检查通过、rc=0，含 2 路注入→FAIL→`cp`+md5 还原→回绿。
**修改文件**：`tests/unit/llvm/e2e/smoke_{arith,add,fp,jump}.s`（EXIT_BLOCK wyde `0x0030/0xff00/0xffff` + 注释去旧字面量）、`tests/unit/llvm/e2e/lit/smoke_{arith,add,fp,jump}.test`（删 `dd`/`cat` 前缀两 RUN 行，`-kernel %t.raw`→`%t.code`）、本任务书。`git status -uall` 与本节一致（8 文件全部 M，无新增/删除）。
**验收结果**：四例 `llvm-mc` rc 全 0；反汇编首三指令逐例为 `set.zw rb16, wp0, 0x30` / `or.w rb16, wp1, 0xff00` / `or.w rb16, wp2, 0xffff`；`0xff7e`/`0xFFFF_FF7E_0000` 全仓 `tests/unit/llvm/e2e/` 残留 0（`check-tests-index` 地址扫描 962 文件「旧几何残留 0」旁证）。期望值由 `contracts/machine.yaml` tiny `ram.base + 0x0030` 与 `tests/ee-tiny/runtime.yaml` `exit_block` 独立推导（脚本 A/B/E 逐例校验），未抄实测。
**新发现/坑**：① `m20` 基线（`9e633bf6c`）`check-unit` 本已红两处，均与本件无关：`math_test` 在基线文件在场 + `--force` 下输出与当前**逐行相同**（`diff` 无差异），ir-lli 的 2 个未分类 `stack-protector*.ll` 由 `m14-llvm-002`（11-14 05:17）晚于 manifest 最后变更（11-14 01:44）遗留 ⇒ 建议单独立 issue/任务修复，勿在本类迁移件里兜。② `.test` 注回 `bs=256`+`cat` 后的 md5 与基线文件 md5 完全相同，说明该注入精确复原旧几何（非"近似反例"）。③ lit 用例身份/哈希未变：ledger 仍 5889 条、tests-index 503 条 PASS，无需 `--write`。
**遗留问题**：无（`check-unit` 的两处基线红超出本件范围，需另立任务，见「新发现/坑①」）。

## 审阅记录

#### 第 1 轮 engineer 自审
逐行审阅 8 个改动文件：`.s` 仅触 rb16 三句 wyde 与注释（`_start` 之后逻辑、`br.nz`/`jump`/`trap cfx_umon, 0x3FF00` 未动）；`.test` 仅删两 RUN 行并改 `-kernel` 目标。核 `wpN` 语义（`wp0`=bit[15:0]）与 `set.zw`/`or.w` 编码，确认 `0x0030|0xff00<<16|0xffff<<32 = 0xFFFF_FF00_0030` 与 `runtime.yaml` 一致；`st.o [rb16, 8]` 不变 ⇒ 退出码落 `+0x38`，符合 `spec/Kaiwu §6.2`。
| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 期望值仅硬编码在脚本 B/E | ✅已修 | 脚本改为现场解析 `runtime.yaml` 的 `exit_block` 再比对 wyde 重建值与反汇编 | 脚本 B/E 逐例 PASS（打印 `runtime.yaml 0x0000ffffff000030`） |
| F2 仅有 EXIT_BLOCK 一路注入，`.test` 前缀侧无 FAIL 证据 | ✅已修 | 脚本加 I7–I10：注回 `bs=256`+`cat` ⇒ 红；`cp` 还原 ⇒ 绿 | I8 `lit rc=1`、I9 md5 归位、I10 `Passed: 1` |
| F3 `check-unit` 红未归因即写"遗留:无"风险 | ✅已修 | 做基线对照（基线文件在场 + `--force`）+ git 归属核，完成区如实记 KNOWN-RED | 两次 `math_test` 单例输出 `diff` 无差异；`git log` 证 `stack-protector*.ll` 早于本件 |

#### 第 1 轮 reviewer 验收

**重跑记录（本人执行，全部以真实输出/退出码为准）**
- `make check-lit` → `Total Discovered Tests: 188` / `Passed: 188 (100.00%)`，**rc=0**；四例单跑 `-v` → 4/4 PASS（`Testing Time: 0.05s`），rc=0。
- `make check-case-ledger` **rc=0**（现场身份 **5889** 条：asm 5326 / lit 563，清单==现场派生）；`make check-tests-index` **rc=0**（**503** 条 PASS，地址扫描 962 文件旧几何残留 0）；`make check-knowledge-refs` **rc=0**（悬空 0、具体 `.work/**` 引用 0）。三者均无需 `--write`。
- `make check-unit` **rc=2**，唯一门控成员为 ir-lli：`structural: on-disk=104 include=20 exclude=82 unclassified=2` → `stack-protector-guard-tls.ll`、`stack-protector.ll` 未归类 FAIL；本次 `picolibc-tests: PASS (fail=0, blocked=0)`，因 `math_test` 被判 `in flight in another runner pool` 而 skip（并发 runner 掩盖，见下）。
- 独立复现 picolibc 红：`run_picolibc_tests_tiny.py --stage fast --jobs 8 --only math_test --force` → `math_test blocked link error (unclassified)`、`picolibc-tests: FAIL`，**rc=1**。
- 证据脚本（仓库根执行运行期证据目录内的 `run.sh`）→ `SUMMARY: 29/29 checks passed, failures=0`、`RESULT: PASS`，**rc=0**；逐条审阅 A–S：A/B/E 期望现场解析 `runtime.yaml`/`machine.yaml`（非写死）、C/D/F 真跑、I1–I10 两路注入均 `cp`+md5 闭合，无恒真/两支同果。
- 独立注入（本人做，非采信 engineer 自检）：注入前记 md5 `d9bb1f5b8fa01bbfc87432f64cf5f1a5` + mtime → `smoke_add.s` wp0/wp1 注回 `0x0000/0xff7e`（md5 变 `4d5b4f39…`）→ `llvm-lit -v smoke_add.test` → `Failed: 1`、**`Exit Code: 124`**、`Testing Time: 30.06s`，**rc=1**；还原前复查注入态 md5 → `cp` 还原 → md5 与注入前相同、mtime 变（cp 预期）→ 重跑 `Passed: 1`，**rc=0**。

**几何核验（现场解析，非抄实测）**
- `contracts/machine.yaml` tiny `ram.base=0xFFFF_FF00_0000` + `0x0030` = `tests/ee-tiny/runtime.yaml` `exit_block=0xFFFF_FF00_0030`；`entry=kernel_base=0xFFFF_FF00_2000`、`kernel_reserved=0`。四例 wyde 三句重建值逐例 == `exit_block`；objdump 首三指令 `set.zw rb16, wp0, 0x30` / `or.w rb16, wp1, 0xff00` / `or.w rb16, wp2, 0xffff`（`_start` 即 offset 0，无 padding）。
- `.test` 已无 `dd`/`bs=256`/`%t.bin`/`%t.raw`（`grep` 残留 rc=1=0 处），`-kernel %t.code`、`-bios %bootrom`/`-M kaiwu-tiny` 保留 —— 前缀拼装确实删除。
- `st.o rdX, [rb16, 8]` → 退出码落 `0x…0038`，与 `spec/Kaiwu §6.2` 表 `0x0030 EXIT_BLOCK（退出码在 +0x38）` 一致；SYS_EXIT 码传播到 host `$?`（QEMU changelog 已证）⇒ lit PASS 即 guest `0x00`。
- `tests/unit/llvm/e2e/` 内 `0xff7e`/`0xFFFF_FF7E_0000` 残留 **0**。

**范围/约束逐条**
- `git status --porcelain -uall` 注入前后快照逐行相同：**仅 8 个 e2e 文件 + 本任务书**（9 行全 ` M`，无 untracked、无 staged）；`git diff HEAD -- spec/ contracts/ Makefile tests/ee-tiny tests/case-ledger.tsv` 空；`tests/ee-*`、spec/契约/引擎/门控未动；HEAD 仍为派单提交 `9e633bf6c`（**未提交 git**）；无版本号升级；完成区 7 行 ≤30、无运行期路径/绝对路径；还原全程 `cp`+md5，无 `checkout/restore/stash`。

**两个基线红与本件交集（独立确认）+ 建议**
- ir-lli：2 个 `.ll` 由 `e620c5e6c m14-llvm-002`（2026-11-14 05:17）引入，manifest 最后变更 2026-11-14 01:44；本 worktree 中该目录 `git status` 为空（未改动），已由 M17 归档登记 **`ISS-left-005`**。与 4 例（仅 `.s`/`.test`）输入/路径/产物零交集。**建议**：按 `ISS-left-005` 原口径由 LLVM 侧归 include/exclude，已登记不重复开单。
- picolibc `math_test`：我方独立 `--only math_test --force` 复现 `link error (unclassified)` rc=1；engineer 的基线/修改两份单例输出 `diff` 逐字节相同且 input-fingerprint 与本次一致，输入为 picolibc 自测源 + `libc.a`/crt0/bootrom/链接脚本，与 `tests/unit/llvm/e2e/**` 零交集。**建议**：该红**未**在任何 issue 登记（`grep math_test .tao/issues-*` 无命中）⇒ 单独立 issue/任务定位 link error 根因，勿在本类迁移件兜；验收时须 `--force` 单跑，避免 `in flight … skip` 掩盖。

**发现（不阻断）**
- F1：「修复前 184/188、Failed: 4」的原始输出未在盘上留档（证据目录与运行期日志均无修复前记录）；其等价状态已由本人两路注入独立复现（`.s` 侧 `Exit Code: 124`、前缀侧 `run.sh` I8 rc=1），故不阻断，建议收尾提交补一句留档说明。
- F2：`run.sh` 的 S1 用 `git diff --name-only HEAD`，不覆盖 untracked 新增；本次 `git status -uall` 无 untracked，实际无缺口（已由本人快照核）。

**判决：Accepted** —— 验收 1–5 在我自己的重跑下全部通过，约束无违反；两处基线红与本件零交集（其一已登记 `ISS-left-005`，其一需另立 issue）。

## 说明（边界、口径、假设）

- **signature/DUMP 与这 4 例无关**：4 例只用 semihosting `SYS_EXIT`（`rd16=0x18`、`rb16=EXIT_BLOCK`、`trap …, 0x3FF00`），不读/写 SIGNATURE（`0x1000`）、DUMP（`0x800`）；目标 1 里的「signature/DUMP 一致」只要求**不与之矛盾**（这 4 例天然满足），不产生新引用。
- **`trap cfx_umon, 0x3FF00` 是既有写法，非本次几何迁移项**：`spec/Kaiwu §5.1` 明确 semihosting 判定只看 `immu18[17:8]==0x3FF`、**与 `cfxha` 无关**（统一写法 `trap cfx_hmon, 0x3FF00`，但任意 `cfxha` 等效），故 `cfx_umon` 功能等价；`cfx_umon` 仍是合法别名（`m20-llvm-004` 未删）。**不改**它——除非实测发现新 QEMU 对 `cfx_umon` 译码异常（那才需要按 spec 统一写法改 `cfx_hmon` 并单列说明，非本件默认动作）。
- **入口（rb0=ENTRY）与 `_start` 落点**：`.s` 无 `.section`/`.align` 前缀，`_start` 即 `.text` 首指令、objcopy 后 offset 0；raw 落 `kernel_base=0x2000` 时首指令即 `_start`。若个别例首指令前有对齐 padding 导致落点偏移，需在完成区披露并修正（预期四例均无）。
- **分支落后 master 的派单提交**可能使 `check-milestones-fresh` 等非本件门控红（合并时消解），非本件范围。
