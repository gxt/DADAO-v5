# m20-testcases-015: stm/ldm 边界地址迁移（8 MiB 尾单元 → 256 KiB 尾单元）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-013`（已验证：Tiny hmon cfx 槽迁移，`make check-idl` 现可跑出 12 红基线 = 8 个 `stm.*` + 4 个 cfx）、`m20-qemu-001`（已验证：QEMU 0.8.1，check-idl/check-inst-asm 的 QEMU 腿可用）
**可并行分片**：否（单一目录 `tests/inst/01-load-store/` 内同一批 `.S` 源文件 + 单条签名/台账重生成链；与 `m20-testcases-006` 分工不重叠文件——006 只碰 `tests/inst/11-cfx` + `tests/arch`，见背景）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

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

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
