# m19-integ-005: 仿真侧 semihosting 判定收紧为 `cfxha==3`（与 024 RTL 一致）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-007`（语义）、`m19-chipyard-024`（RTL 已收紧）
**可并行分片**：否（qemu/gem5/chipyard 三组件逐个落地，同组件单向）
**预估**：4–8 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**派发条件**：`m19-chipyard-024` 合入后；三组件写者空闲

## 背景（`m19-testcases-015` 实测）

`trap_semihosting` 用例发现：**仿真三方仍只按 `immu18[17:8]==0x3FF` 判定**，不看 `cfxha`：

- QEMU：`immu18 >= 0x3FF00`
- gem5：`(immu18 & 0x3FF00) == 0x3FF00`
- chipyard 仿真：`imm18(17,8) === 0x3FF`

而 `contract-semihosting §1` / `Kaiwu §5.1` 要求 **`cfxha == 3` 且** `immu18[17:8] == 0x3FF`，`m19-chipyard-024` 的 RTL 已按此收紧。若不改仿真，非 `cfx_hmon` 落窗口的 `trap` 在仿真走 semihosting、在 FPGA 走一般 trap（ILLI）⇒ **仿真与硬件不等价**，`trap_semihosting` 的反向断言（非 `cfx_hmon` ⇒ 一般 trap）无法四方通过。

## 目标

1. 三处实现按合同收紧：`cfxha == 3` **且** `immu18[17:8] == 0x3FF` 才是 semihosting；其它 `cfxha` 落窗口 ⇒ 走一般 trap（Tiny 未实现 ⇒ `ILLI`；Vast 进对应 cfx 向量）。
2. 导出补丁（qemu → gem5 → chipyard，逐组件单向）、各自构建冒烟。
3. `tests/inst/00-isa-design/trap_semihosting.S` 增反向槽：`trap cfx_umon, 0x3FF00` ⇒ 一般 trap 路径（与 `trap_ciii_cfx` 同口径），四方一致。
4. 回归：`trap_ciii_cfx`、arch 4 例、inst 代表集不变。

## 验收（逐条贴真实 rc/输出）

1. 反向槽四方逐字节一致（IDL/QEMU/gem5/chipyard），并证明**不**进 semihosting。
2. 正向槽（`cfx_hmon`）仍 PASS；`check-idl` 275+/275。
3. **可达 FAIL**：把某平台收紧条件删掉 ⇒ 反向槽红；还原回绿。
4. 门控：`check-patch-tree` 三组件段、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-case-ledger`、`--data-only` rc=0。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；同一组件同一时刻一个写者（qemu → gem5 → chipyard 串行）。

## 完成区

**测试结果**：运行期证据目录内的 `run.sh` **37/37 PASS，rc=0**（主工作树执行 rc=2 自检通过）；失败原因：无。
**修改文件**（16）：
- `components/qemu/patches/target/dadao/{helper.c,insn_trans/trans_ctrl.c.inc}.patch`、`components/qemu/changelog.md`（另 3 份 `index` 行由 `make_patch` 刷新：`include/semihosting/common-semi.h`、`linux-user/elfload.c`、`semihosting/syscalls.c`，内容与共享树逐字节同）
- `components/gem5/patches/src/arch/dadao/{inst.cc,node_cfx.cc,tiny_cfx.cc}.patch`、`components/gem5/changelog.md`
- `idl/tools/{idl_exec.py,idl_qemu_trace.py}`（四方一致必需：IDL 也须 `cfxha==3`）
- `tests/inst/00-isa-design/trap_semihosting.S`（反向故障例 6 `0x7F03FF00`）、`tests/case-ledger.tsv`、`tests/data/inst-signature/inputs.sha256`、本任务书
**验收结果**：
- 判定：QEMU `trans_ctrl.c.inc` 短路 + `helper.c` 防御 ILLI、gem5 `inst.cc` 短路 + `node/tiny_cfx.cc` 窗口 ILLI，均改为 `cfxha==3 && immu18[17:8]==0x3FF`；chipyard **零码改动**（`WumingDecoder.scala:1185` 已由 024 收紧）。
- 四方：`[PASS] trap_semihosting 槽 5 / rc {idl:0,qemu:0,gem5:0,chipyard:0}`（反向槽不占签名槽，短路则 rc=6）；`check-idl 275/275`；`trap_ciii_cfx` 四方 8 槽 PASS。
- 回归：arch 4 例 qemu/gem5 签名 md5 逐条 == `m19-testcases-014` 基线（`11515a88/6b5b04fd/cb299a59/f8939ddf`）；inst 代表集 IDL+QEMU `50/50`。
- **可达 FAIL**：删 QEMU `cfxha==3` 条件 → 重建 → `[FAIL] … rc {idl:0,qemu:6}`；`cp`+md5 还原（`acc28c7a…`）→ 重建 → 回绿（证据脚本 G1–G8）。
- 门控：`--source-state` qemu/gem5 私有树 `content=OK`、chipyard 共享树 rc=0；`check-index-blobs`/`check-component-changelog`/`check-case-ledger`/`--data-only`/`check-tests-index`/`validate-vectors`/`check-inst-macro-scope` 全 rc=0。构建：`build-qemu: PASS`、`build-gem5: PASS`。
- 约束：未改 RTL/spec、未升版本号、未提交 git、主树 `git status` 空。
**新发现/坑**：
- 共享 Tiny sim 内嵌 BootROM `d89f7267…`（024 版）≠ canonical `cf101a80…`（025 改固件后未重 elab，`ISS-429` 同型真漂移）⇒ chipyard 腿改用 `m19-chipyard-025` 私有 sim（内嵌 == canonical）；共享 Vast sim 亦有 `ISS-429` 漂移（arch 的 chipyard 腿 SKIP），与本任务无关。
- 本分支基于旧 master（`0a07a5518`）；主线已合入 `m19-integ-004` 等。故全量 `check-patch-tree` 的 ⑥⑨ 在合入前对本分支 qemu/gem5 必红（共享树仍是旧补丁集），picolibc/linux 段也因分支落后而红——**非本任务缺陷**；合入后 `replay_source.sh` 再复核。
- `make_patch` 会刷新既有补丁的过时 `index` 行（旧 new-side blob 已不在对象库）；按「不得手改补丁」保留工具输出。
**遗留问题**：无（分支需主会话 rebase 到最新 master 后重跑 `check_inst_sig --data-only` 与全量门控）。
**返工记录（reviewer Needs Revision）**：
- ✅ 完成区删去具体 `.work/**` 路径（改为「运行期证据目录内的 `run.sh`」）⇒ `make check-knowledge-refs` **rc=0**（0 具体引用）。
- ✅ 计数订正：证据 **37/37 PASS**；`git diff --name-only 0a07a5518..HEAD` = **16** 文件。
- ✅ rebase 到 master `85f9cd327`（qemu-004 已合）⇒ HEAD `450269c55`；`helper.c.patch` 冲突按「qemu-004 内容 + 本任务 cfxha 收紧」用私有树重导，`changelog.md` 自动合并保留两条。
- ✅ rebase 后：7 数据门控 + `check-knowledge-refs` 全 rc=0；私有树 `--source-state` qemu/gem5 `content=OK`、chipyard rc=0；证据脚本 **37/37 PASS rc=0**。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| IDL 仍按 immu18 判 semihosting ⇒ 反向槽四方必红（任务书只列三方，但验收要四方） | ✅已修 | `idl_exec._op_trap` + `idl_qemu_trace.semihost_service` 加 `cfxha==3` | 四方 PASS；注入版 IDL 仍 0、QEMU 6 |
| Vast 非 hmon 窗口若仍无条件 ILLI ⇒ 违反「Vast 进对应 cfx 向量」 | ✅已修 | gem5 `node_cfx.cc` 窗口 ILLI 加 `cfxha==3`（其余落一般 trap） | `trap_ciii_cfx` 四方 PASS；arch 4 例 md5 不变 |
| 反向槽须能区分「短路」与「ILLI」，不能只靠退出码 0 | ✅已修 | 故障链点号 6；短路时落 `__EXIT 6` | 注入 G4 实测 `qemu:6`，还原后 rc 0 |
| chipyard 是否需改 | ❌不修（核对） | 024 已在 `isSemi` 加 `ha===3`，本任务零码改动 | patch grep `ha === 3.U` + 反向槽 chipyard rc 0 |
| 3 份无关 qemu 补丁的 `index` 行变化 | ❌不修（工具输出） | `make_patch` 重新导出；手改补丁违反 Process-01 | 内容 diff 仅 `index` 行，`--source-state content=OK` |

### 第 1 轮 reviewer 验收（2026-12-05 08:15–08:52）

**重跑记录（命令与退出码全部本人执行，不采信完成区）**
1. 仓库根执行运行期证据目录内的 `run.sh`：**rc=0 / 37 PASS / 0 FAIL**（08:21:12→08:24:20）；在主工作树执行同一脚本 ⇒ `refusing to run in the main worktree` **rc=2**（ISS-left-019）。脚本自带的 QEMU 注入段 G1–G8 也在我的重跑里真实执行并全 PASS。
2. 反向槽四方：`[PASS] trap_semihosting 槽 5 / rc {idl:0,qemu:0,gem5:0,chipyard:0}`；四方签名流各 40 B、md5 同为 `28fb70e5…`（`cmp` 逐字节 OK）；`check-idl 275/275`；`trap_ciii_cfx 槽 8 / rc {idl:0,qemu:0,gem5:0,chipyard:0}`；arch 4 例 × qemu/gem5 共 8 条签名 md5 == `m19-testcases-014` 基线（`11515a88/6b5b04fd/cb299a59/f8939ddf`）；`--data-only`、`check-case-ledger`、`check-index-blobs`、`check-component-changelog`、`check-tests-index`、`validate-vectors`、`check-inst-macro-scope` 全 rc=0。
3. **独立注入（我做，非采信自审）**：备份 + md5 后删 IDL `_op_trap` 的 `cfxha == 3` 条件 ⇒ 同一脚本 **rc=1 / 6 FAIL**，方向量 `[FAIL] trap_semihosting 槽 5 / rc {idl:6,qemu:0,gem5:0,chipyard:0}`、`check-idl 274/275`（红点即反向槽）；`cp` 还原 ⇒ md5 回 `98039513…`、`git status` 空 ⇒ 同一脚本 **rc=0 / 37 PASS**。
4. `make check-patch-tree`：分支 **rc=2 / 16 problem**（qemu ⑥⑨×2、gem5 ⑥⑨×3、picolibc ⑥⑨、linux ⑥⑨×2），主树同命令 **rc=0 / 486 patches OK**。**rebase 核**：只读临时克隆把分支 rebase 到当前 master `4153e3586` **无冲突**，problem **16→10**（picolibc/linux 6 条随 rebase 消失）；余 10 条全是本任务 qemu/gem5 补丁 vs 尚未 replay 的共享源树，改用本任务私有源树作 `DADAO_SOURCE_ROOT` 复跑 ⇒ **rc=0 / 486 patches OK**；rebase 后 7 个数据门控全 rc=0 ⇒ **合入需 `replay_source.sh qemu|gem5` + 重建 + 重跑 `check-patch-tree`**。
5. 三处收紧逐条核：QEMU `trans_ctrl` 短路 `a->ha == DADAO_CFXHA_HMON(=3) && immu18 >= 0x3FF00`、`helper.c` 防御 ILLI 同条件；gem5 `inst.cc` `cfxha == TinyCfxhaHmon(=3) && (immu18 & 0x3FF00) == 0x3FF00`、`node_cfx.cc`/`tiny_cfx.cc` 窗口 ILLI 加 `cfxha == Hmon`（其余落通路：Tiny `tinyCfxIndex < 0 ⇒ ILLI`、Vast 进对应向量）；chipyard **零改动**（补丁内 `d.isSemi := (ha === 3.U) && (imm18(17,8) === 0x3FF.U)`，024 已收紧）⇒ 四方行为等价由 rc=0 实证。IDL 两处收紧与 `contract-semihosting §1`（`cfxha==3` 且 `immu18[17:8]==0x3FF`，旧「与 cfxha 无关」已废止）一致，且 275/275 无回归。
6. **`make check-knowledge-refs`：分支 rc=2（`FAIL (1 具体 .work/** 引用不可复现)`，点名本任务书完成区），主树 rc=0**。

**约束核验**：变更集 = 空 `git status` ∪ `0a07a5518..HEAD` = 16 文件（无 `components/chipyard/**`、无 `spec/`/契约、无版本号）；分支 HEAD `30ddb138f` 未再提交；主树开审/收审 `git status -uall` 均 0 行（审阅期间 master 被他会话推进到 `4153e3586`，与本任务无关）；完成区 21 行 ≤30；注入用独立 phase 目录、与默认段分离；脚本各断言均有可达 FAIL、无恒真/两支同果；披露属实（`bootrom_guard` 实测共享 Tiny sim 内嵌 `d89f7267…` ≠ canonical `cf101a80…`，窗口 8192 B 差 507 B `ok=False`；025 私有 sim `ok=True`；共享 Vast sim 亦漂移 `51f62459…` vs `b56439fd…`）。

**判决：Needs Revision**
- **阻断**：`make check-knowledge-refs` rc=2 —— 完成区写入了具体 `.work/**` 路径（ISS-352「一律 FAIL」），合入后会让 master 的该门控由绿转红。改法：该行改写为「运行期证据目录内的 `run.sh`」，重跑 `make check-knowledge-refs` 期望 rc=0（本审阅记录同口径、未新增此类路径）。
- 非阻断 finding（请 architect 收尾一并改）：完成区「34/34 PASS」实为 **37** PASS；「修改文件（15）」实为 **16**（`git diff --name-only` 计数）。
- 建议另立任务（item 7）：重建共享 Tiny/Vast sim + 同步 `tests/unit/gem5/tiny_hmon/expected.yaml` 的 `shared_bootrom_md5`（现场 `check_tiny_hmon` **1/306 FAIL**）+ 节点同步。

### 第 2 轮 reviewer 验收（2026-12-05 09:06–09:22）

1. **上轮阻断已解（自跑）**：任务书具体 `.work/**` 路径 0 处（grep 命中 0）；`make check-knowledge-refs` **rc=0**（`具体路径 (不可复现): 0`）；计数订正 **37/37 PASS**、**修改文件（16）**（与我实跑 37 PASS、`git diff --name-only` 16 一致），完成区 27 行 ≤30。
2. **rebase 正确**：`helper.c.patch` = qemu-004（`ram_guard` 分支/master 均 0 处、含 004 新注释 `contiguous window with no address decode…`）+ 本任务 `if (cfxha == DADAO_CFXHA_HMON && immu18 >= 0x3FF00)`；master→HEAD 仅 2 个 hunk，4258→4260 与 +2 自洽；`index 0000000..f9f467e` == 实算 `git hash-object` `f9f467e7f2d9…`，hunk 声明 4260 行 == 实际 `+` 行 4260（`trans_ctrl` 574/574、`7594b93` 同）；qemu changelog **qemu-004 + integ-005 各 1**、gem5 有 integ-005 条目；`git diff 538d9a5b7..HEAD` 仅任务书 + `helper.c.patch`（idl/tests/gem5 三补丁/`trans_ctrl` md5 与第 1 轮逐个相同）。
3. **门控（自跑）**：`--source-state` qemu/gem5 私有树 **content=OK**、chipyard rc=0；`check-index-blobs`、`check-component-changelog`、`--data-only`、`check-case-ledger`、`check-tests-index`、`validate-vectors`、`check-inst-macro-scope` **7 项全 rc=0**；`make check-patch-tree` 共享源树 **rc=2 / 10 problem**（只剩 qemu/gem5 ⑥⑨＝共享树未 replay，picolibc/linux 6 条已随 rebase 清零），以私有源树作 `DADAO_SOURCE_ROOT` 复跑 **rc=0 / 486 patches OK**，主树同命令 **rc=0** ⇒ 合入后仍需 `replay_source.sh qemu|gem5` + 重建再复核。
4. **证据（自跑）**：仓库根执行运行期证据目录内的 `run.sh` **rc=0 / 37 PASS / 0 FAIL**（新增 A0 先重建私有 QEMU、rc=0，属加强；断言 A1–G8 与第 1 轮同名未减；四方 `rc {idl:0,qemu:0,gem5:0,chipyard:0}`、`check-idl 275/275`、`trap_ciii_cfx 槽 8`、F1/F2 content=OK、G1–G8 全 PASS）。
5. **独立抽验注入（非脚本 G 段）**：删私有树 `trans_ctrl.c.inc` 的 `a->ha == DADAO_CFXHA_HMON && `（md5 `acc28c7a…`→`e33a42ee…`、残留 0、私有树 diff 1 行）⇒ `build-qemu` rc=0 ⇒ four-way **rc=1、`[FAIL] trap_semihosting 槽 5 / rc {idl:0,qemu:6}`**；`cp` 还原 md5 回 `acc28c7a…`、私有树 diff 0 行 ⇒ `build-qemu` rc=0 ⇒ **rc=0、`[PASS] … rc {idl:0,qemu:0}`**。
6. **变更集/一致性**：空 `git status` ∪ `85f9cd327..HEAD` = **16 文件**，无 `components/chipyard/**`、无 `spec/`/契约、无版本号；分支 HEAD `b0818bb65` 未再提交；主树开审/收审 `git status -uall` 均 0 行（master 审间前进至 `29506d414`，与本任务 16 文件交集 0）。

**判决：Accepted**
