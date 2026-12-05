# M20：四方差分与longrace基准

- 生成时间：2026-11-30 14:20（CST）；数值取自同日的 L1/L2/L3 与 `make check-idl-full` 现场日志
- 数据来源：`make check-idl-full`（四方签名槽 + 退出码）、`make check` / `check-modules` / `check-full`（三层门控）、`tools/testcases/longrace.py::DEFAULT_MEMBERS` 与 `MEMBER_TIMEOUTS`（成员与预算真源）
- 机器指纹：x86_64 / 64 核；qemu `34ce3010…`、gem5 `620924a4…`、chipyard Tiny `cc197a0d…` / Vast `3e80e4b5…`、Tiny BootROM `4d13ab54…`
- 复现：「M20 基准快照」末（`make check-idl-full`）与「longrace基准」（`make longrace`）

> 本册是 M20 收口判据 ②③ 的**书面化基准**：四方差分的参与集与口径、已知 GAP 与裁决、longrace的成员与预算、失败判据与报告落点。数值均为 **2026-11-30 现场实测**；成员清单真源是 `tools/testcases/longrace.py::DEFAULT_MEMBERS`（条数现场派生，本册不写死），本册只做快照与索引。

## 1. 四方差分：判据与参与集

- **判据（唯一）**：签名槽流（8 B/槽）**逐槽**相等 **且** 退出码相等；每方还要各自对独立 oracle `tests/data/inst-signature/expected.tsv` 逐槽比对——四方一致但全错仍判红。
- **参与方（4）**：IDL 参考模型（golden）、QEMU、gem5、chipyard（RTL / `WumingTinyConfig`）。
- **参与集**：`tests/inst/**` 现场派生，减去 `07-floating-point` 与 `[[pending]]` 清单项；M20 收口时 **274 例**（主清单、现场派生、pending 均为 274 / 274 / 0）。
- **零检查点镜像**：`undi_reserved` 等 0 检查点镜像的空签名是**期望形态**；其判据为「0 槽却出现非空流」或「现场派生检查点数 ≠ 0」⇒ 红（`m20-integ-006` 落地，`slots_asserted=False` 显式记录，不冒充通过）。
- **两方与四方分层**：L2 的 `make check-idl` 只跑 IDL+QEMU（主控机不依赖 Verilator）；全四方 `make check-idl-full` 是 nightly 成员（`idl:four-way`），缺任一引擎/固件 ⇒ rc=2，不静默跳过。

## 2. M20 基准快照（2026-11-30）

| 项 | 值 |
| --- | --- |
| `make check-idl-full` | **274/274**，rc=0，耗时约 2.5 min |
| `make check-idl`（L2 两方） | 274/274，rc=0 |
| IDL 执行器 | `idl/tools/idl_exec.py`，锚 `idl/data/exec_anchor.toml` |
| QEMU | `qemu-system-dadao` md5 `34ce3010…`（`m20-qemu-004`） |
| gem5 | `gem5.opt` md5 `620924a4…`（`m20-gem5-008` + `m20-gem5-009`） |
| chipyard | Tiny `cc197a0d…`（`m20-chipyard-006`）/ Vast `3e80e4b5…`（`m20-chipyard-005` 后） |
| 固件 | Tiny BootROM `4d13ab54…`；Vast 64 KiB（`m20-testcases-028`，表 `@0xE000`） |

复现：`make check-idl-full`（只读产物，不占 `gate.lock`）。日志落运行期日志目录（`check-idl-full.log`），门控自动记录各引擎 md5，便于回溯「哪份二进制出的结论」。

## 3. 已知 GAP 与裁决

逐条真源是 `tests/arch/expected-divergences.yaml`（8 条，M20 收口时）；它是**唯一例外清单**，新增例外必须由用户裁定并写明影响面与日期。三条永久（经用户 2026-11-22 同意）与其余临时/收窄项的性质：

- **DIV-01**：QEMU 为功能模型，cache 时序/替换不建模；
- **DIV-02**：I-Cache 命中/缺失只影响性能观测，功能面只比命令与数据效果；
- **DIV-03**：RTL 未实现投机预取与 I/D 一致性交互；
- **DIV-04**：页表必须放内存（PTE 用内存物理地址），且不构建 ADWBFAIL 用例；
- **DIV-05**：RTL U/S 路由已落地，三方载体随 `run_arch` 收口；
- **DIV-09**：cfx0/cfx2 的模式行开放范围与 cfx3/4 的 legacy 面；
- **DIV-15**：QEMU 无 I 阵列，写回 RAM 会经 `DIRTY_MEMORY_CODE` 失效；
- **DIV-17**：`cfx15.S` 期望由 QEMU/gem5 的 hmon 起点派生，RTL 走 Tiny hmon 保存槽。

判据：例外只允许写在上述文件里，**不得**在用例或驱动里用「平台值」当期望；`m20-chipyard-006` 已删除闭合项 `DIV-18`。

## 4. longrace基准

- **一条命令**：`make longrace`（可选 `NIGHT_DATE` / `NIGHT_DRY_RUN` / `NIGHT_MEMBERS` / `NIGHT_MACHINE_ID`）。
- **成员（真源 `DEFAULT_MEMBERS`，2026-11-30 快照 9 项）**：
  - QEMU user/system：`tset:libc-test`、`tset:llvm-ts`、`tset:embench`、`arch:cfx`；
  - gem5 SE：`tset:gem5-se-libc`、`tset:gem5-se-llvm`、`tset:gem5-se-embench`；
  - gem5 FS：`arch:gem5-fs`（inst + arch 裸机 E2E，QEMU system 同 case 对照）；
  - 全四方：`idl:four-way` = `make check-idl-full`。
- **每成员墙钟上限（`MEMBER_TIMEOUTS`）**：gem5-se-libc 3600 s、gem5-se-llvm 10800 s、gem5-se-embench 3600 s、gem5-fs 14400 s、idl:four-way 1800 s；QEMU 四成员**无超时**（保持既有语义）。超时以 **rc=124** 落 manifest，报告中单列「超时」，不并成普通失败。
- **失败判据**：成员 rc≠0 即失败；超时单列；`--dry-run` 只列成员与预算不执行。**不得**为凑绿放宽超时或吞 rc。
- **报告落点**：`tools/testcases/longrace.py` 按日期生成 `meta.json`（command / started_utc / finished_utc / members）与运行日志；落点在运行期日志目录（不入库）。历史报告结论回写 `docs/TestReports/`。

## 5. 与 L1/L2/L3 的关系

- L1 `make check`：静态 + 冒烟，秒级到分钟级；
- L2 `make check-modules`：模块代表集（含 `check-idl` 两方、`check-arch-smoke`）；
- L3 `make check-full`：全量代表集；
- nightly：只放**慢且贵**的成员（含全四方与 gem5 长尾），不进 L1/L2/L3。

M20 收口时三层门控均为 **rc=0**（`make check` / `check-modules` / `check-full`），全四方 274/274 见「M20 基准快照」。
