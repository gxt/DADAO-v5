# m20-integ-005: 三方探针随 Vast 新几何复核（载体地址 / 采样点 / ACCEPTED_DIFFS）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-spec-003`（几何）+ `m20-chipyard-004`/`m20-qemu-004`/`m20-gem5-008`（三引擎新几何）+ `m20-testcases-028`（64 KiB BootROM，探针要能起）
**可并行分片**：否（同改 `run_probe.py` + `three-way-report.md`，单写者）
**预估**：3–5 h
**档位**：中改（探针几何 + 报告归因，复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（主控机；`run_probe.py --engines qemu,gem5,chipyard --machines vast,tiny`）

## 背景

`tools/integ/cfx3/run_probe.py` 的 `LAYOUTS` 现写死三套探针载体地址：`vast-rtl` = 固定 `appEntry 0xffff_ff01_0100`（8 MiB 窗口，**已被删**）、`vast-qemu` = PA `0x6200_0000`（≈1.53 GiB，**越界新 1 GiB**）、`tiny` = `MAIN_SRAM_BASE+0x2000`。`ACCEPTED_DIFFS` 与 `three-way-report.md` 的三方差异归因随新几何需复核。

## 范围

`tools/integ/cfx3/run_probe.py` + `tests/data/cfx/three-way-report.md`（连带 `gen_probe.py` 若有几何常量）。

## 接口规范

- 探针载体地址/采样点随新几何复核：`vast-rtl` 由固定 appEntry 改为按运行模式落 umon/smon/hmon `base+0x2000`（与 `m20-chipyard-004` 多窗口语义一致）；`vast-qemu` 的 PA 落点迁入 1 GiB 内；`tiny` 不变。
- `ACCEPTED_DIFFS` 逐条复核：几何导致的差异记为 `expected-divergences`（或修引擎/载体）；未列出的差异仍 fatal。

## 验收标准

1. 重跑 `run_probe --engines qemu,gem5,chipyard --machines vast,tiny`，`fatal=0`；差异逐条归因（几何导致的记为 `expected-divergences` 或修掉）。
2. 报告 `--from-json` 产出 md5 **稳定**（同输入幂等；贴两次 md5 全等）。
3. **注入**（可达 FAIL + 还原回绿）：回退一处几何（如 `vast-rtl` 改回 `0xffff_ff01_0100` 或 `vast-qemu` 改回 `0x6200_0000`）⇒ 探针红；`cp` + md5 还原 ⇒ 回绿。
4. 门控 rc=0：`check_cfx_coverage.py`（现场确认入口名）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-integ-005`）；不提交 git；只动 `tools/integ/cfx3/**` + `tests/data/cfx/**`；不改引擎/RTL/载体本身（几何归因若需修载体，登记回派到 `m20-testcases-029`，不在本件改）；还原一律 `cp`+md5。

## 待裁定

（无；几何数值均已冻结。若探针载体落点需跨引擎统一语义而 spec 未明，登记后由用户裁定。）

## 完成区

**测试结果**：通过 6/6 组合；失败原因：无。全量 `run_probe --engines qemu,gem5,chipyard --machines vast,tiny` ⇒ `PASS diffs=0 accepted=0 fatal=0 record_divergence=0`（6 组合 × 758 行 / 1057 采样点）；代表组 g1,g2,g6 重跑同绿。
**修改文件**：`tools/integ/cfx3/run_probe.py`、`tools/integ/cfx3/gen_probe.py`、`tools/integ/cfx3/README.md`、`tests/data/cfx/three-way-report.md`、`tests/data/cfx/README.md`；证据 `run.sh`（运行期证据目录内）。
**验收结果**：
- `gen_probe --self-check` rc=0（753 行 / 11 cfx / 6342 槽）；`check_cfx_coverage.py` rc=0。
- 报告 `--from-json` 两次 md5 全等：`628d81d33a9fdc547af6725003f9da7d`；入库报告与该输出逐字节相同（`cmp` rc=0）。
- 注入：`vast-rtl` 入口回退 `0x0fff00002000 → 0xffffff010100`（`gen_probe.py` md5 `68d7eece…→2259ebda…`）⇒ `run_probe --groups g7 --engines chipyard --machines vast` rc=2（红线）；`cp` 还原 md5 回 `68d7eece…`、重跑 rc=0 / `fatal=0`（回绿）。
- 全量 `fatal=0`、`accepted=0`；矩阵 md5 `fd54f3a580ae0dcd97a79f7af8ff51dd`。
**新发现/坑**：
1. chipyard Vast 必须用 `POWER_RTL_BODY=1` 的 `bootrom_vast.bin`；QEMU 的 `bootrom_step5.bin` 不跳 hmon SRAM 入口，整批挂起。
2. hmon SRAM 头区 `SIGNATURE` 仅 2 KiB，而单组签名最多 1272 槽（≈10 KiB）；签名区须放窗口尾部 `base+0xC000`（代码 ASSERT ≤40 KiB），否则预填会覆盖 `_start` 致死循环。
3. `ACCEPTED_DIFFS` 原 9 条全部为死条目（RTL mode rows 已随 `m20-chipyard-003` 打开 `commonRows` 并关闭 ISS-m20-018），已清空；此后任何差异都 fatal。
4. 报告原 md5 `6946…` 已因矩阵更新失效，本次按新矩阵 `fd54f3a5…` 重算并同步。
**遗留问题**：
1. 旧入口残留 `0xffffff010100`：`tools/chipyard/cfx/{m20cfx,moderows-vast}.lds`、`tools/testcases/lib/verify_harness_dump.py`、`tools/chipyard/{excp,icache,dcache,swym}` 多处仍写旧值（本件范围外）→ **已由 `m20-testcases-033` 承接**，本件不改。
2. 签名落点：`vast-rtl` SIGNATURE 仅 2 KiB vs 单组签名 10 KiB，签名/回落槽占用 STACK/保留区 → 已登记 **`ISS-m20-052`**，**待用户裁定**，本件不改。

## 审阅记录

#### 第 1 轮 engineer 自审

- 逐行核对 `run_probe.py`：新地址均在 `[0,1 GiB)` PA RAM 或 hmon 64 KiB 窗口内；`elf_load_size` 改按 ELF64 大端 `PT_LOAD` 的 `memsz` 判窗（旧 `.o` 尺寸检查会把 28 KiB 文本误判为 84 KiB 超限），QEMU/gem5 仍按最终 flat bin 判。
- `bootrom(machine, engine)` 仅对 Vast+chipyard 切 `bootrom_vast.bin`；QEMU/gem5/Tiny 路径不变。
- `ACCEPTED_DIFFS = ()`；`render_report` 的无差异分支与几何说明已加，入库报告与 `--from-json` 输出逐字节一致。
- `run.sh`：几何回退注入可达 FAIL（rc=2）、`cp`+md5 还原回绿；from-json 两次 md5 全等；无未修 finding。

#### 第 1 轮 reviewer 验收

**快照对账**：验收前后两次 `git status --porcelain -uall` 均 6 行且逐行相同——本任务书 + `tools/integ/cfx3/{gen_probe.py,run_probe.py,README.md}` + `tests/data/cfx/{three-way-report.md,README.md}`；无引擎/矩阵/spec/契约改动、无未跟踪残留；分支 `m20-integ-005`、HEAD 仍为派单提交（engineer 未提交）；md5 对账 `gen_probe 68d7eece…`、`run_probe 94190c10…`、报告 `628d81d3…`（注入前后一致）。

**重跑记录（判决只基于下列我自己的输出/退出码）**

1. 仓库根 `python3 tools/integ/cfx3/run_probe.py --work-dir <运行期证据目录> --engines qemu,gem5,chipyard --machines vast,tiny --json … --report …`（15:16:21→15:32:31）：**rc=0**，输出 `run_probe: PASS diffs=0 accepted=0 fatal=0 record_divergence=0`；6 组合各 `rows=758 pass=758 fail=0 points=1057`，复位 343/343/343 与 58/58/58 全 PASS；该轮报告 md5 `628d81d33a9fdc547af6725003f9da7d`，`cmp` 入库 `tests/data/cfx/three-way-report.md` **rc=0**。
2. 仓库根执行运行期证据目录内的 `run.sh`（无参，15:32:45→15:40:12）：**13/13 PASS、`RUN_EXIT=0`**——含 `gen_probe --self-check` rc=0（753 行/11 cfx/6342 槽）、`check_cfx_coverage.py` rc=0（`PASS all checks`）、代表组 g1,g2,g6 × 六组合 `rc=0`+`fatal=0`、`--from-json` 两次 md5 全等 `628d81d3…` 且与入库 `cmp` rc=0、注入红 `rc≠0`、`cp` 还原 md5 `68d7eece…` 回绿 `rc=0`+`fatal=0`。
3. **独立注入（我自改被测产物，不采信自审）**：`cp` 备份 md5 `68d7eece…` → `vast-rtl` 入口 `0x0fff00002000` 改回 `0xffffff010100` → md5 `2259ebda…`（与完成区所记一致）→ `run_probe --groups g7 --engines chipyard --machines vast` **rc=2**（`run_probe: FAIL: vast/chipyard 退出码 1`）→ `cp` 还原 md5 回 `68d7eece…` → 重跑 **rc=0**、`PASS diffs=0 accepted=0 fatal=0`。

**约束核验**

- **白名单非凑绿**：9 条旧条目逐条回查本轮 `results.json`——vast `hmon/ptw`、tiny `hmon/power` 的 cg0–cg2 与 cg3 rc12、tiny hmon cg15 rc3 行**全部仍在**、`platform=implemented`、chipyard 观测齐全且 status 槽=0（ok），叠加 `diffs=0` ⇒ `expected=ok/observed=CFXREG` 谓词不可再命中（死条目）；`git diff -U0` hunk 清单仅 `LAYOUTS`/`ACCEPTED_DIFFS`/`bootrom`/`elf_load_size`/`build_image`/`command`/`render_report`（gen_probe 仅 `LDS`），采样与比较逻辑未动、矩阵未改（md5 `fd54f3a5…`），无凑绿/弱化断言。
- **几何**：`vast-qemu` sig/land/exit = `0x3FF80000/0x3FF84000/0x3FF88000` 均 < `0x4000_0000`（1 GiB）且在 spec §6.3 四段固定分区之外；`vast-rtl` ELF `e_entry=0x0FFF00002000`、sig `0x0FFF0000C000`、`ASSERT ≤0xA000`（实测 `elf_load_size`=25340 B ≤ 40960）；Makefile 以 `--defsym POWER_RTL_BODY=1` 产 `bootrom_vast.bin` 并明写「跳到 hmon mode-SRAM entry `0x0fff_0000_2000`」，产物 65536 B 存在；`tiny` 布局未改。
- **报告**：两次 `--from-json` md5 全等 `628d81d3…`、与入库逐字节相同；报告内 617/398/401、Vast 343、Tiny 58、104/87/2/26 与 `results.json` 现场值一致（`render_report` 从 `results` 现场计数，非写死）。
- **遗留属实**：`tools/chipyard/cfx/{m20cfx,moderows-vast}.lds`、`tools/testcases/lib/verify_harness_dump.py` 仍写 `0xffffff010100`（另 `tools/chipyard/{excp,icache,dcache,swym}` 多处同旧值），而 `m20-chipyard-004`（已验证）已删 `appEntry`；`ISS-m20-042` 已关闭且未覆盖这些文件 ⇒ **需另立任务**核实其是否已红，按完成区归 `m20-testcases-029`/后续件；本件范围外、不改判。
- **发现（须登记，交 architect/用户裁定）**：`vast-rtl` 签名占 spec 定义的 STACK 区 `+0xC000..+0xFFFF`、回落槽占保留全零区 `+0x0040`；根因是 spec `SIGNATURE` 仅 2 KiB 而单组签名 10 KiB。探针不用栈且六组合实测绿，任务书「待裁定」本就约定此类 spec 未明落点应登记后由用户裁定 ⇒ 随遗留件立册/开 issue，**不因此判红**。

**判决：Accepted** —— 验收标准 1–5 在我自己的重跑下全部通过（全量 `fatal=0 accepted=0`、报告 md5 稳定且与入库逐字节一致、注入红/还原回绿、两门控 rc=0、`run.sh` 13/13），约束（独立 worktree / 不提交 / 只动范围内文件 / `cp`+md5 还原）逐条守住；上列两条为 finding，由 architect 收尾处置。
