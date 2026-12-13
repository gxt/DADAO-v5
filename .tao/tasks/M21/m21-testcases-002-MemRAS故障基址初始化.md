# m21-testcases-002: MemRAS 故障基址初始化（ldm 部分写回值四侧可比）

**模块**：testcases
**项目里程碑**：M21
**依赖**：`m21-chipyard-026`（ldm/stm CFXMEM RTL 修复；026 验收后再派本件）
**可并行分片**：否（单用例镜像改动 + 复跑比较器）
**预估**：2–3 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（测试镜像 + 私有 gem5/chipyard 树复跑比较器）

## 背景（026 F1 证据）

`m21-gem5-003`/`m21-gem5-005` 的 `ldm.o_rrri_rd` 部分生效故障例，故障基址 `0xffffff03fff8` 落在 Kaiwu **MemRAS 区** `[+0x3f000,+0x40000)`（`contracts/machine.yaml` 的 `memras` 窗口），该测试镜像**未初始化**该字：

- RTL（Verilator）读到**未初始化 SRAM 的确定性伪值**（实测 `0xd203b62dd50d6906`）；
- IDL / gem5 / QEMU 读 **0**；
- ⇒ `ldm` 部分写回的元素 0 **值**（`val`）两侧不同，**不是架构定义量**，003 逐字段对拍与 005 比较器 `RTL aligned` 分支的 `val` 比对无法对 `ldm` 例成立（`stm` 例只差 `info`，已由 026 修好）。

`m21-chipyard-026` 已把 RTL 语义修对（`info`=首个失败元素地址、逐元素预检、部分写回集合），但**值比较**因上游镜像未初始化基址而无法闭环（026 F1，reviewer 已裁「另立 testcases follow-up」）。

## 范围

1. 改测试镜像/用例：使 `ldm` 部分生效故障例在**触发故障前先写已知值**到故障基址字（`0xffffff03fff8` 所在 8 B），或把故障基址**移出 MemRAS 区**（到 SRAM 数据区）；确保四侧（IDL/QEMU/gem5/RTL）读同一值。
2. 复跑 003/005 比较器：`ldm` 例的 `dst/val/exc.info` 四侧全等，`val` 可比。
3. **不改 RTL/gem5 语义**（026 已修 RTL，本件只修测试载体）。

## 接口规范

- 输入：`contracts/machine.yaml`（`memras` 窗口 `[+0x3f000,+0x40000)`）、`m21-gem5-003`/`-005` 的故障例（`ldm.o_rrri_rd` EA=`0xffffff03fff8`）、`tests/ee-tiny` 镜像生成。
- 输出：改后的测试镜像/用例 + 四侧 `ldm` 故障 `dst/val/exc.info` 全等证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；不改 RTL/gem5 实现语义；只改测试载体。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. 四侧（IDL/QEMU/gem5/wuming RTL）同一 ELF 的 `ldm` 故障记录 `dst/val/exc.info` **全等**（`dst=['rd5']`、`rd6` 未写、`val`=已知值、`info=0x…40000`）。
2. 复跑 `m21-gem5-003`/`-005` 比较器：`ldm` 例 `RTL aligned`（含 `val` 比对），不再因未初始化 SRAM 产生 `val` 差。
3. **注入**：把「故障前初始化已知值」去掉（还原成未初始化）⇒ 比较器 `val` FAIL（两侧值不同）；`cp`+md5 还原 ⇒ 回绿。
4. 不改 RTL/gem5 语义：`components/chipyard/**`、`components/gem5/patches/**` 0 改动（`git status` 对账）。

## 约束

只改测试镜像/用例（`tests/**`）（+ 本任务书）；私有 gem5/chipyard 树复跑比较器，共享树只读；`cp`+md5 还原，禁 git 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：初始化方案二选一（① 故障前写已知值到基址字；② 把故障基址移出 MemRAS 到 SRAM 数据区）——推荐 ①（最小改动，保持现有 EA/向量几何），最终由实现按最小改动原则定。

## 完成区

**测试结果**：运行期证据目录内 `run.sh --inject` **rc=0（35 checks / 0 FAIL）**，默认/注入/还原三 phase 目录独立。四侧同一 ELF 的 `ldm` 故障记录（故障 pc 由 `__fc_27` 符号 + 反汇编现场派生，非写死）：IDL/QEMU/gem5/RTL 均 `dst=['rd5']`（`rd6` 未写）、`val=['0x0f1e2d3c4b5a6978']`、`exc={cfx:3,cause:0x2,info:0x0000ffffff040000}` 逐字段全等。3 平台签名回归（同一镜像 chipyard/qemu/gem5）`ldm.o_rrri_rd` 1/1 镜像、检查点 21、168 B、rc 0 三侧一致。
**修改文件**：`tests/inst/01-load-store/01-load-store.inc`、`tests/inst/01-load-store/ldm.o_rrri_rd.S`、`tests/case-ledger.tsv`（改动 1 行：点 27 的 `TEST_FAULT_M` 调用行；由任务 worktree 根 `python3 tools/infra/check_case_ledger.py --write` 重生成）、本任务书。
**验收结果**：
- 修法 **①**（触发前写已知值到基址字，EA/几何不变）：基址 `0xffffff03fff8`（Tiny MemRAS `[+0x3f000,+0x40000)`）由故障前的 `st.o` 写入 `0x0F1E2D3C4B5A6978`；`ldm` 元素 0 读到该值、元素 1 落 `0xffffff040000` 报 CFXMEM。
- 注入（去掉初始化尾参）⇒ 比较器 **val FAIL**：IDL/QEMU/gem5 `val=0x0` vs RTL `val=0xd203b62dd50d6906`（原缺陷复现），`dst`/`info` 仍全等；`cp`+md5 还原（`eac51f8a…` 复归）⇒ 回绿。
- 38 个 `01-load-store/*.S` 全部汇编+链接 rc=0；`check-inst-macro-scope` rc=0（宏三层 + 无死宏）；`make check-case-ledger` **rc=0**（清单 == 现场派生，5929 条）。
**新发现/坑**：① Tiny `MemRAS`（`+0x3F000..+0x40000`）与 SRAM 顶部数据单元 `0x…3FFF8` 重叠且镜像不装载该字：RTL 读 Verilator 随机初始化伪值、其余三侧读 0；任何以该字为「合法首元素」的故障例都必须先写已知值。② `st.o` 是 rrii（只收立即数偏移），不能写 `[rb, rd]`；初始化用 `st.o initreg, [base, offval]`。③ 目的寄存器初值恰等于写入值会被「同值不列」吞掉 ⇒ 初始化后显式把目的寄存器置 0，保证 `dst` 可观测。④ `TEST_FAULT_M` 增可选尾参用 `.ifnb` 判空，llvm-mc 实测支持，未传时展开逐字不变。⑤ 改 `TEST_FAULT_M` 调用行必须重生成 `tests/case-ledger.tsv`，否则 `check-case-ledger` 报「缺 1/多 1」。
**遗留问题**：无。全量 `make check-inst-asm` 已由 reviewer 复跑 **rc=0（275/275 镜像，646 例）**（早前 gate.lock 阻塞已解除）；`stm.o_rrri_rd` 故障例的值不来自内存读，无需初始化；本件只按任务范围改 `ldm` 例。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 初始化首版写 `st.o \initreg, [\base, \offreg]`，`st.o` 只收立即数偏移 ⇒ 汇编报 invalid operand | ✅已修 | 改 `st.o \initreg, [\base, \offval]`（本用例偏移 0） | `llvm-mc` rc=0；反汇编见 `set.rd rd5,0x…6978`→`st.o rd5,[rb3,0]`→`set.rd rd5,0`→`ldm.o` |
| 直接改共享宏影响面：其它 `TEST_FAULT_M` 调用（8 参）须零变化 | ✅已修 | 尾参用可选形参 + `.ifnb` 判空；不传时宏体不展开新增指令 | 38 个 `01-load-store/*.S` 全部汇编+链接 rc=0；`check-inst-macro-scope` rc=0 |
| 插入 3 条指令使故障 pc 从 `0x…445c` 移到 `0x…4474`，比较器若写死 pc 即假绿 | ✅已修 | `derive_expect.py` 由 `__fc_27`/`__fc_28` 符号范围 + 反汇编现场定位该 `ldm.o`；每 phase 重派生 | 默认 phase pc=`0x…4474`、注入 phase pc=`0x…445c`，两值均由脚本打印 |
| 目的寄存器初值若恰等于写入值 ⇒ 同值不列，`dst` 为空 | ✅已修 | 初始化后 `set.rd \initreg, 0`，保证 `ldm` 写回 0→已知值 | 四侧 `dst=['rd5']`、`rd6` 未写 |
| 注入若只删指令不删参数、或删错锚点会空注入假绿 | ✅已修 | 注入删精确串 `, rd19, 0x000, rd5, 0x0F1E2D3C4B5A6978`，断言命中 1 次、源 md5 变化 | 注入 md5 `eac51f8a…→851d9c23…`；`val` 差异实测（0 vs 0xd203…） |
| 比较器需能失败（禁恒真） | ✅已修 | `--expect pass/valfail` 双模式；`--expect valfail` 断言 `val` 必须分歧 | 默认 0 FAIL；注入期三条断言全 PASS，反向（若一致）会 FAIL |
| 证据脚本主工作树守卫 | ✅已核 | 头两行按 `git rev-parse` + worktree list 拒绝主工作树 | 主工作树执行 rc=2（`refusing to run in the main worktree`） |
| 手工 gem5 试跑在仓库根留下 `m5out/stats.txt` | ✅已修 | 删除临时残留 | `git status -uall` 仅本件 2 个测试文件 + 任务书 |
| 全量 `make check-inst-asm` 被另一会话的 `gate.lock`（`build-gem5`）阻塞 | ⏸无法取得锁（非本件失败） | 保留阻塞日志并停止等待；改用 38/38 汇编+链接 + 本 id 三平台签名回归 | `ldm.o_rrri_rd` 3 平台 `168 B / rc 0` 一致；38/38 镜像 rc=0 |

**判决**：findings 全部处置并实测；四侧 `dst/val/exc.info` 全等、注入 FAIL→`cp`+md5 还原回绿；交独立复核。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令在任务 worktree 根执行；证据 = 运行期证据目录内 `run.sh`）
- `run.sh --inject` → **rc=0**，`PASS 35 / FAIL 0`，末行 `run.sh: PASS (0 failed checks)`；默认/注入/还原三 phase 各自独立目录。
- 四侧同一 ELF @pc `0xffffff004474`：`dst=['rd5']`（`rd6` 未写）、`val=0x0f1e2d3c4b5a6978`、`exc={cfx:3,cause:0x2,ip:0xffffff004474,info:0x0000ffffff040000}` 逐字段全等；RTL 原文 `trace-wr … old=0x0000000000000000 val=0x0f1e2d3c4b5a6978`、`trace-retire … info=0x0000ffffff040000`；默认 pc `0x…4474` / 注入 pc `0x…445c` 均由脚本现场派生。
- **独立注入（reviewer 自做，非采信 engineer）**：① 删调用尾参（md5 `eac51f8a…`→`851d9c23…`）⇒ `val` 分歧 `0x0`×3 vs RTL `0xd203b62dd50d6906`、`dst/info` 仍全等；② 另删宏内 `st.o`（保留字面量）⇒ 默认模式 `compare_ldm: FAIL (9 failed checks)`、`run.sh` rc=1；`cp` 还原后 md5 复归 `436ab7dc…`/`eac51f8a…`，默认跑 rc=0。
- `make check-inst-macro-scope` rc=0；`check-knowledge-refs` rc=0；`01-load-store` 38/38 汇编+链接 rc=0；HEAD/现版双树汇编逐字节比对 **275 个 `.S` 仅 `ldm.o_rrri_rd.S` 不同**（其余全同 ⇒ 未传尾参时宏展开逐字不变，`.ifnb` 判空正确）；`git status -uall` 仅 3 文件、三文件 md5 审前审后一致；`components/**`、`spec/`、`contracts/` 0 改动；3 平台签名回归 `ldm.o_rrri_rd` **21 检查点 / 168 B / rc 0 三侧一致**（reviewer 复跑 rc=0）。
- `make check-inst-asm` **本次复跑 rc=0（275/275 镜像，646 例）**，原 gate.lock 阻塞已解除。

**阻断缺陷**
1. `make check-case-ledger` **rc=1**：改了 `TEST_FAULT_M 27` 调用行却未重生成 `tests/case-ledger.tsv`（清单多出旧行、缺新行，缺 1/多 1）。修订：任务树内 `python3 tools/infra/check_case_ledger.py --write` → 复跑至 rc=0，并把 `tests/case-ledger.tsv` 补进完成区「修改文件」（改 3 文件为 4 文件）。

**非阻断 / 环境**
- `make check` 停在 `check-patch-tree`（10 problem，全在共享 gem5 源树与 `components/gem5/patches` 不符；审中该共享树正被并行会话重建，gem5.opt md5 审中变化）＝环境/并发，非本件改动（本件只动 `tests/**`+任务书）；**合并前需复跑 L1**，不得当绿。
- 完成区「遗留问题」中 check-inst-asm 未跑一句已过期（本件复跑绿），随返工一并改。
- 证据目录 README 的 `bash run.sh` 须在任务 worktree 根执行；在证据目录内（物理落主树）执行会被守卫拒 rc=2（reviewer 实测）。

**判决：Needs Revision**（唯一阻断 = check-case-ledger 未重生成）

#### 第 2 轮 reviewer 验收

**阻断项闭环（我自己的输出）**
- `python3 tools/infra/check_case_ledger.py` 与 `make check-case-ledger` 均 **rc=0**（`PASS（清单 == 现场派生；逐条用例/pattern 受守护）`，现场身份 5929 条 = asm 5363 / lit 566）。
- `git diff --numstat -- tests/case-ledger.tsv` = `1 1`，仅第 484 行点 27 调用行（`- …rd19, 0x000` → `+ …rd19, 0x000, rd5, 0x0F1E2D3C4B5A6978`）。
- 完成区「修改文件」已列 **4 文件**（含 `tests/case-ledger.tsv` 及重生成方式）。

**全量复跑（均本轮实测）**
- 运行期证据目录内 `run.sh --inject` → **rc=0，PASS 35 / FAIL 0**，末行 `run.sh: PASS (0 failed checks)`；四侧 @`0xffffff004474` `dst=['rd5']`、`val=['0x0f1e2d3c4b5a6978']`、`exc={cfx:3,cause:0x2,ip:0xffffff004474,info:0x0000ffffff040000}` 逐字段全等；注入 phase md5 `eac51f8a…`→`851d9c23…`、`val` 分歧 `0x0`×3 vs RTL `0xd203b62dd50d6906`（pc `0x…445c`）、`dst/info` 仍全等；还原 md5 复归 `eac51f8a…`、还原 phase 回绿——与第 1 轮逐项一致。
- `make check-inst-macro-scope` rc=0；`make check-knowledge-refs` rc=0（本记录写入后复跑仍 rc=0）。
- `git status --porcelain -uall` = **4 文件**（任务书 / `tests/case-ledger.tsv` / `01-load-store.inc` / `ldm.o_rrri_rd.S`）；`components/**`、`spec/`、`contracts/`、`.tao/contracts/` **0 改动**；两测试文件 md5 审前审后不变（`436ab7dc…` / `eac51f8a…`）。

**文档项**
- 完成区「遗留问题」已改为「无。全量 `make check-inst-asm` 已由 reviewer 复跑 rc=0（275/275 镜像，646 例）」，与我第 1 轮实测相符。
- 完成区 10 行（≤30）、自审 9 行（≤40）；任务书四类红线路径（运行期目录、系统临时目录、家目录、宿主绝对路径）逐条 grep **0 命中**；证据目录 README 已补「须在任务 worktree 根执行，证据目录内执行被主树守卫拒 rc=2」。

**环境（非本件，沿用第 1 轮）**：`make check` 仍停在 `check-patch-tree`（共享 gem5 源树与 `components/gem5/patches` 不符，期间该共享树被并行会话写）；合并前由 architect 复跑 L1，不得当绿。

**判决：Accepted**（唯一阻断项闭环；本轮只追加审阅记录，未改完成区/自审，未提交 git）

#### 第 2 轮 engineer 自审（返工）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| **阻断**：改了点 27 的 `TEST_FAULT_M` 调用行却未重生成 `tests/case-ledger.tsv` ⇒ `make check-case-ledger` rc=1（缺 1/多 1） | ✅已修 | 任务 worktree 根执行 `python3 tools/infra/check_case_ledger.py --write`，清单点 27 行替换为新调用行（1 行 diff）；完成区「修改文件」补 `tests/case-ledger.tsv`（4 文件） | `make check-case-ledger` **rc=0**（现场身份 5929 条）；`git diff --stat tests/case-ledger.tsv` = 1 insertion/1 deletion，仅点 27 行 |
| 文档级：完成区「遗留问题」称全量 `check-inst-asm` 未跑，已过期 | ✅已修 | 改为「reviewer 复跑 rc=0（275/275 镜像，646 例）」；早前 gate.lock 阻塞已解除 | 与 reviewer 第 1 轮记录一致 |
| 文档级：证据 README 未说明 `run.sh` 的 cwd 要求 | ✅已修 | README 补「必须在任务 worktree 根执行；在证据目录内执行会被主树守卫拒 rc=2」 | 主工作树/证据目录执行实测 rc=2 |
| 返工后证据与门控需重跑 | ✅已核 | 重跑 `run.sh --inject`、`check-case-ledger`、`check-inst-macro-scope`、`check-knowledge-refs` | `run.sh --inject` **rc=0（35 checks / 0 FAIL）**；另三门控 rc=0 |

**判决**：唯一阻断（case-ledger）已重生成并复跑绿；文档两项已改；证据/门控重跑通过，交独立复核。
