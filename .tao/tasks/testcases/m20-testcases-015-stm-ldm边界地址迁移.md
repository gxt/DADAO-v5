# m20-testcases-015: stm/ldm 边界地址迁移（8 MiB 尾单元 → 256 KiB 尾单元）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-013`（已验证：Tiny hmon cfx 槽迁移，`make check-idl` 现可跑出 12 红基线 = 8 个 `stm.*` + 4 个 cfx）、`m20-qemu-001`（已验证：QEMU 0.8.1，check-idl/check-inst-asm 的 QEMU 腿可用）
**可并行分片**：否（单一目录 `tests/inst/01-load-store/` 内同一批 `.S` 源文件 + 单条签名/台账重生成链；与 `m20-testcases-006` 分工不重叠文件——006 只碰 `tests/inst/11-cfx` + `tests/arch`，见背景）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`make check-idl` 的 8 个 `stm.*` 红（`tests/inst/01-load-store/`）不是 cfx 槽位问题，而是**旧 8 MiB SRAM 边界地址**没跟上 M19 的几何迁移：

- M19 把 Tiny SRAM 从 8 MiB 改为 **256 KiB**（`contracts/machine.yaml` `profiles.tiny.ram`：`base 0xFFFF_FF00_0000` / `size 0x4_0000`；`tests/ee-tiny/runtime.yaml`：`entry 0xFFFF_FF00_2000` / `sp 0xFFFF_FF03_F000` / `image_window 0x2_0000`）。RAM 尾字节 = `0xFFFF_FF00_0000 + 0x4_0000 − 1` = **`0xFFFF_FF03_FFFF`**。
- `tests/inst/01-load-store/` 的边界用例仍写旧 8 MiB 尾单元 `0xFFFFFF7FFFF8`（= 尾字节 `0xFFFF_FF7F_FFF8` 的 8 字节对齐尾单元），这些地址现在远超出 256 KiB RAM ⇒ 越界 `CFXMEM`。
- 后果：`stm.*` 的「SRAM 尾数据单元可写」正向用例（`set.rb rb4, 0xFFFFFF7FFFF8` + `stm`）现在意外故障 ⇒ 8 红；`ldm.*`/`stm.*` 的「首元素在 SRAM 尾、后续元素越界 ⇒ CFXMEM」故障用例虽仍能故障（远地址照样 CFXMEM）但**测的是错误的边界**，须一并迁。
- `m20-testcases-006` 范围是 `tests/inst/11-cfx` + `tests/arch`，**不含 `01-load-store`** ⇒ 本件单列。

**现场精确计数（本人 grep，仓库根）**：旧 8 MiB 尾常量 `0xFFFFFF7FF*` 共 **45 处、19 个文件**，含大写指令行 + 小写注释行两路：

| 旧尾单元（对齐宽度） | 值 | 处数 | 分布 |
| --- | --- | --- | --- |
| 8 字节尾单元（大写指令） | `0xFFFFFF7FFFF8` | 25 | 12 文件（8 `stm.*` + 4 `ldm.o_rrri_{ra,rf,rb,rd}`） |
| 8 字节尾单元（小写注释） | `0xffffff7ffff8` | 8 | 8 个 `stm.*` 的 `@@ boundary：SRAM 尾部数据单元（…）` 注释 |
| 4 字节尾单元 | `0xFFFFFF7FFFFC` | 6 | `ldm.{st,t,ut}` + `stm.t`（`stm.t_rrri_rf` 占 2 处） |
| 2 字节尾单元 | `0xFFFFFF7FFFFE` | 3 | `ldm.{sw,uw}` + `stm.w` |
| 1 字节尾单元 | `0xFFFFFF7FFFFF` | 3 | `ldm.{sb,ub}` + `stm.b` |

> 注：`0xFFFFFF7FFFF8` 值合计 33 处（25 大写指令 + 8 小写注释）——即「12 文件 33 处」的来源；但按「全部旧 8 MiB 尾常量（含 FFFC/FFFE/FFFFF 三档宽度）」计为 45 处 / 19 文件。

19 文件清单：

- 4 个 `ldm.o_rrri_*.S`：`ldm.o_rrri_ra` / `ldm.o_rrri_rf` / `ldm.o_rrri_rb` / `ldm.o_rrri_rd`
- 7 个 `ldm` 变体：`ldm.sb_rrri_rd` / `ldm.st_rrri_rd` / `ldm.sw_rrri_rd` / `ldm.t_rrri_rf` / `ldm.ub_rrri_rd` / `ldm.ut_rrri_rd` / `ldm.uw_rrri_rd`
- 8 个 `stm.*`：`stm.w_rrri_rd` / `stm.o_rrri_rb` / `stm.t_rrri_rd` / `stm.b_rrri_rd` / `stm.o_rrri_rf` / `stm.t_rrri_rf` / `stm.o_rrri_ra` / `stm.o_rrri_rd`

**新尾单元（由 `machine.yaml` `ram.base` + `ram.size` 现场派生，禁写死其它值）**：

| 宽度 | 新值（下划线形） | 新值（文件现行非下划线形） |
| --- | --- | --- |
| 8 字节尾单元 | `0xFFFF_FF03_FFF8` | `0xFFFFFF03FFF8` |
| 4 字节尾单元 | `0xFFFF_FF03_FFFC` | `0xFFFFFF03FFFC` |
| 2 字节尾单元 | `0xFFFF_FF03_FFFE` | `0xFFFFFF03FFFE` |
| 1 字节尾单元 | `0xFFFF_FF03_FFFF` | `0xFFFFFF03FFFF` |

> 同一目录内**无**其它旧几何常量（本人 grep 复核：无旧 SP、无 4 MiB 端点、无 `0xFFFF_FFxx_` 下划线形、无 `0xFFFFFF[^7]` 其它大绝对址）；`ENTRY + 偏移`/`MSTORE + 偏移` 均为符号相对引用，不受几何迁移影响，不改。

## 范围

- `tests/inst/01-load-store/{stm,ldm}*.S` 共 **19 个文件、45 处**旧 8 MiB 尾常量（37 大写指令行 + 8 小写注释行）迁移到上表新 256 KiB 尾单元（保持每处原有对齐宽度语义：`FFFC`→4B、`FFFE`→2B、`FFFFF`→1B），**注释同步**（8 个 `stm.*` 的 `@@ boundary：SRAM 尾部数据单元（0xffffff7ffff8）` 注释行，及 `stm.o_rrri_rd.S:34` 等各处；`TEST_FAULT_M` 上方 `@@ 整段越出地址窗口（首元素在 SRAM 尾…）` 注释若含旧地址字样一并改）。
- 官方重生成 `tests/data/inst-signature/{expected.tsv,inputs.sha256}`（`make inst-signature-data`，即 `tools/testcases/inst/check_inst_sig.py --write`）与 `tests/case-ledger.tsv`（`python3 tools/infra/check_case_ledger.py --write`）；重生成后的 `git diff` 逐条解释（预期：仅 37 处指令地址 + 8 处注释变化的槽值/签名变化，无结构增删）。
- **不改** `spec/`、`contracts/`、`.tao/contracts/`、引擎、`Makefile`、`tests/arch/**`、`tests/inst/11-cfx/**`、`tests/ee-tiny/runtime.yaml`、`contracts/machine.yaml`。

## 验收

1. `tests/inst/01-load-store/` 内旧 8 MiB 常量 grep = 0（**大小写不敏感** `grep -rniE '0xffffff7ff'` rc=1，须同时盖住大写指令行与小写注释行），且新常量 `0xFFFFFF03FFF[8C]|0xFFFFFF03FFFE|0xFFFFFF03FFFF` 恰好对应上表 4 值（无引入其它新硬编码值）。
2. `make check-inst-asm` rc=0 且**前后红集对比**：修前 8 个 `stm.*`（`stm.w_rrri_rd`、`stm.o_rrri_{rb,rf,ra,rd}`、`stm.t_rrri_{rd,rf}`、`stm.b_rrri_rd`）红 ⇒ 修后转绿（给出修前/修后各自红名单 + 退出码）；`make check-case-ledger`、`make check-tests-index` rc=0。
3. `make check-idl` 失败集从 12 降到 4（只剩 `cfx2rc/cfx2rd/escape_ciii/fence_ciii`，归 `m20-testcases-006`）；给出修前 12 红 / 修后 4 红名单。
4. 证据脚本落运行期证据目录内 `run.sh`，含「注入旧地址（如 `0xFFFFFF03FFF8` 改回 `0xFFFFFF7FFFF8`）⇒ FAIL → `cp`+md5 还原 → 回绿」≥1 路可达 FAIL（取被检命令自身退出码，禁 `tee` 吞码）。
5. 不改 `spec/`、契约、引擎、`Makefile`、`tests/arch/**`、`tests/inst/11-cfx/**`；`git status` 变更集 == 19 个 `.S` 源文件 + `tests/data/inst-signature/{expected.tsv,inputs.sha256}` + `tests/case-ledger.tsv` + 任务书。

## 约束

独立 worktree（分支 = `m20-testcases-015`）；不提交 git；术语 bank = 寄存器组；签名/台账只走官方 `--write` 重生成，禁手改生成物；只动任务书列出的 19 个源文件 + 3 个生成物 + 任务书（越界披露）。

## 完成区

**测试结果**：证据脚本 12/12 PASS（rc=0）。`make check-inst-asm` 修前 262/274（rc=2，红=8 stm + 4 cfx）→ 修后 270/274（rc=2，红=4 cfx：`cfx2rc/cfx2rd/escape_ciii/fence_ciii`，归 006）；`make check-idl` 修前 262/274（rc=2，红=12）→ 修后 270/274（rc=2，红=同 4 cfx）；`check-case-ledger`/`check-tests-index` rc=0；`inst-signature-data` 与 `--data-only` rc=0。
**修改文件**：19 个 `tests/inst/01-load-store/{stm,ldm}*.S`（45 处：37 大写指令 + 8 小写注释）；`tests/data/inst-signature/inputs.sha256`；`tests/case-ledger.tsv`（21 行，全部 `TEST_FAULT_M` 地址）；`expected.tsv` 重生成后无变化（槽值不含绝对地址）；任务书。
**验收结果**：旧常量 `grep -rniE '0xffffff7ff'` = 0 行（rc=1）；新常量恰好 33/6/3/3（8B/4B/2B/1B）共 45 处；新端点由 `contracts/machine.yaml` `tiny.ram`（base `0xFFFFFF000000` + size `0x40000`）派生尾字节 `0xFFFFFF03FFFF`、尾单元 `0xFFFFFF03FFF8/FFFC/FFFE/FFFF`；注入 `stm.w_rrri_rd.S` 首处 8B 地址回旧值 ⇒ 定向用例 rc=1（CFXMEM，检查点 22），`cp` 还原后 md5 `a6e9c462…` 一致且 rc=0。
**新发现/坑**：8B 尾单元 33 处 = 25 指令 + 8 注释，故 45 处按宽度计数为 33/6/3/3；case-ledger 只登记 `TEST_FAULT_M` 行，`set.rb` 行不入台账。任务验收 2 写「check-inst-asm rc=0」，但 4 个 cfx 属 006 范围，本件无法转绿，按派单口径以「8 个 stm 转绿、红集 12→4」为准并给真实 rc。
**遗留问题**：4 个 cfx 红（`m20-testcases-006`）；`make check-inst-asm`/`check-idl` 因此仍 rc=2，非本件回归。其余无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐文件核对 45 处替换：宽度语义保持（`FFFC`→4B、`FFFE`→2B、`FFFF`→1B；8B 尾单元 33 处，含 8 处注释）。✅
- `expected.tsv` 无 diff：检查其槽值均为寄存器/内存相对值，不含绝对边界地址；`inputs.sha256` 19 条随源码变化。✅
- `case-ledger.tsv` 21 行 diff 逐条为 `TEST_FAULT_M` 地址；`set.rb` 等非用例行不入台账（生成器 `--write` 结果）。✅
- 注入/还原：md5 原值 `a6e9c4629a60e92816c29797750f2c94`，注入值 `fcda7f9256c2a609aec9d394c10ce9d1`；还原后 md5 一致。✅
- 证据脚本初版两处缺陷（`0x0x` 前缀、`case` 模式语法）已修，最终 run.sh 全绿。✅
- 变更集仅 21 个受控文件 + 任务书，无 `spec/`、契约、引擎、`Makefile`、`tests/arch`、`11-cfx` 改动。✅
- 4 cfx 红为修前既有、修后同集，非本件引入。✅

### 第 1 轮 reviewer 验收

**重跑记录**（worktree 仓库根，相对路径，本人执行）

1. 旧常量：`grep -rniE '0xffffff7ff' tests/inst/01-load-store/` → 0 行，rc=1；`tests/` 全树亦 0。
2. 新常量（大小写不敏感）：`0xFFFFFF03FFF8`=33、`FFFC`=6、`FFFE`=3、`FFFF`=3，合计 45 处 / 19 文件，与任务书 33/6/3/3 一致；无其它 `0xFFFFFF03` 外的大绝对址。
3. 端点派生（本人从 `contracts/machine.yaml` `tiny.ram` 现场算）：base `0xFFFF_FF00_0000` + size `0x4_0000` − 1 = 尾字节 `0xFFFFFF03FFFF`；8/4/2/1B 尾单元 = `FFF8/FFFC/FFFE/FFFF` —— 与现场 4 值逐条相等，无写死错值。
4. `make check-case-ledger` rc=0（5889 条现场身份）；`make check-tests-index` rc=0（503 条）；`check_inst_sig.py --data-only` rc=0（274 镜像 / 4687 槽）。
5. **修后** `make check-inst-asm` → 270/274，rc=2，红 4 = `cfx2rc/cfx2rd/escape_ciii/fence_ciii`；`make check-idl` → 270/274，rc=2，红 4 同集。
6. **修前**（19 源回退至派单 commit 后实测）：`check-inst-asm` 262/274 rc=2 红 12 = 8 `stm.*` + 4 cfx；`check-idl` 262/274 rc=2 红 12 同集 —— 与任务书 12→4、8 stm 转绿完全吻合。
7. 证据脚本（运行期证据目录内 `run.sh`）两跑均 rc=0、12/12 PASS。
8. **本人独立注入**：`ldm.st_rrri_rd.S` 4B 尾单元错档改 8B ⇒ 定向用例 rc=1（`[FAIL] 检查点 17`）；`cp` 还原前复查 md5 一致后还原，md5 `462aa999…` 回原值 ⇒ 定向用例 rc=0。

**约束核验**：`git status -uall` 22 项 = 19 `.S` + `inputs.sha256`（恰 19 条变更）+ `case-ledger.tsv`（21 行，逐行 grep 全为 `TEST_FAULT_M`）+ 任务书；`expected.tsv` `git diff` 为空（槽值确不含绝对地址）；无 `spec/`、契约、引擎、`Makefile`、`tests/arch`、`11-cfx` 越界；完成区 5 行 ≤30、无运行期路径；全程未提交 git。审前/审后 `git status -uall` 与 22 文件 md5 双快照逐行 `diff` 一致。

**脚本审核**：7 条断言均有可达 FAIL，无 `tee` 吞码，注入走 `cp`+md5。期间因本人还原循环误用 `git status` 枚举（修前状态文件不在 status 内 ⇒ 空转假绿），工作树一度停留修前态，`run.sh` 真实报 7 FAIL —— 该状态错位如实披露，同时构成「非恒真」的实证；随后用固定 19 文件清单 `cp` 还原并双快照对账回绿。

**finding（不阻断）**：`run.sh` 变更集用裸 `git status --porcelain`（未合 `$BASE..HEAD`），本件 `BASE..HEAD` 为空（`git diff 1de8578b3..HEAD` 空）故结果等价，建议后续改口径。

**判决：Accepted** —— 验收 1–7 在本人重跑下全部通过，硬约束无违反。
