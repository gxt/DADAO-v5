# m19-qemu-004: 删除 QEMU 的 `ram_guard` 人工洞（随 spec-009）

**模块**：qemu
**项目里程碑**：M19
**依赖**：`m19-spec-009`（guard_lo 改保留区）、`ISS-m19-004/005`
**可并行分片**：是（只动 `components/qemu`）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：spec-009 裁定已落（用户已裁 ①）

## 背景

`components/qemu/patches/target/dadao/cpu.c.patch` 按旧 spec 字面给 Tiny 配了 `ram_guard_offset = DADAO_TINY_GUARD_LO_OFF` / `ram_guard_size`，在 `tlb_fill` 把 `0x38000..0x39000` 判为洞（且 16 KiB 页粒度导致漏检）。用户 2026-12-05 裁定：**guard_lo 是保留区，不做地址解码**，QEMU 应与连续 SRAM 一致。

## 目标

1. 删除/置零 `ram_guard_offset/size` 与 `tlb_fill` 中的洞判定（Tiny profile）；相关注释同步。
2. 回归：写/读 `0x38FF8`、`0x39000` 均正常（与 RTL 一致）；`m19-testcases-018` 的 canary 若放 `0x38FF8` 也不再挂（可顺带验证，但不必改 018）。
3. 五例/代表集回归：`trap_semihosting`、arch 4 例、inst 子集不变。
4. 补丁以 master 为 base 重导出；`check-patch-tree`/`--source-state`/`changelog`/`index-blobs` rc=0。

## 验收（贴真实 rc/输出）

1. `grep` 证明 qemu 补丁中 `ram_guard` 逻辑已删/置零；`0x38FF8` 写读正常（给 QEMU 探针输出）。
2. **可达 FAIL**：恢复洞判定 ⇒ 写 `0x38FF8` 变 CFXMEM/超时；还原回绿。
3. 回归：`trap_semihosting` 正反向 + arch 4 例 rc=0。
4. 关闭 `ISS-m19-004`（`ISS-m19-005` 由 spec-009 关闭）。
5. 不改 RTL/spec；不升版本号；不提交 git；完成区 ≤20 行。

## 约束

独立 `git worktree`；**不提交 git**；与 spec-009 并行（不同目录）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行核对 4 处改动：Tiny/Vast profile 不再有 guard 字段；`tlb_fill`/debug 物理视图/monitor 可达性三处的 RAM 判定均为整段；`DADAO_TINY_GUARD_LO_OFF` 无代码引用、仅保留地址常量。判据：私有树 base+1 干净 + `check_patch_tree` ⑥ 内容一致。
- finding（已修）：证据脚本初版把故障 PC 写死为 hmon（`0x0fff…`），实测故障可停在 BootROM `0xffffffff01a4` ⇒ 改为断言 PC 落 BootROM 或 hmon（均在探针外），复跑 32/32 PASS。
- finding（已处置）：`make_patch` 顺带刷新了 integ-005 正在改的 3 份 semihosting patch 的 `index` 行（仅有 index 行、hunk 相同）；为避让已 `cp` 还原，不纳入本任务改动。

### 第 1 轮 reviewer 验收（2026-12-05，独立重跑）

- **重跑（全部我执行）**：任务 worktree cwd `bash 运行期证据目录内的 run.sh` 两次 ⇒ 均 `summary: PASS=31 FAIL=1`、`EXIT=1`，失败项两轮不同——r1 `[FAIL] injected hole: PC in BootROM/hmon (out of probe) expect=1 actual=0`（采样 `PC: 0000ffffff002028`）、r2 `[FAIL] injected hole: RB[02] == faulting 0xffffff038ff8 expect=1 actual=0`（`PC: 0000ffffffff01b4`、`RB[02]: 0000ffffff000000`）。主工作树 cwd 同脚本 ⇒ `refusing to run in the main worktree`、`EXIT=2`。完成区「32/32 PASS、EXIT=0」的 run.log 真实存在，但**不可复现**。
- **根因**：注入段只在 `sleep 2` 后单次 `info registers` 快照；洞恢复后 CPU 在「故障点 ↔ BootROM/hmon」间循环、handler 改写 rb2。我独立采样 11 次：`PC=0000ffffff002028` ×1、BootROM/hmon ×10，`RB[02]` 随采样点在 `0000ffffff038ff8`/`0000ffffff000000` 间变 ⇒ 两条断言非确定，单快照可假红。
- **reviewer 独立注入**：私有源树 `helper.c` 的 tlb_fill 加回洞（md5 `94a2e7b67e48110cbe989dd9f678b7d5` → `1e6732cc6bdbba174d8f0e7c3f4f76ae`，措辞与脚本不同）⇒ 同脚本 `[FAIL] probe_green_38FF8_and_39000 expect=0 actual=124`、`xp 0xffffff038ff8`/`0xffffff039000` `expect=1 actual=0` ×2、`EXIT=2`；`cp`+md5 还原回 `94a2e7b6…`、私有树 clean，复跑 `probe_green`/两条 `xp` 全绿（回证还原）。
- **洞删除**：`grep -rn "ram_guard\|GUARD_LO" components/qemu` 仅 changelog 历史条目 + `DADAO_TINY_GUARD_LO_OFF /* reserved; no address decode */`；`ram_guard_offset/size`、`DADAO_TINY_GUARD_LO_SIZE`、guard `_Static_assert` 全删；`tlb_fill` RAM 分支、debug/semihosting 物理视图、monitor 向量可达性三处判定均删（逐 hunk 核 diff）。
- **行为/回归/门控（我重跑）**：绿态写读 `0x38FF8`、`0x39000` rc=0，monitor `xp` 回读 `0xdeadbeefdeadbeef` 一致；`trap_semihosting` 1/1（5 检查点/40 B）、inst 4/4、arch 4 例 rc=0；`check-patch-tree`、`--source-state qemu`、`check_component_changelog`、`check_index_blobs` 两轮均 `rc=0`。
- **补丁/变更集**：4 份补丁以 master 为 base（`git diff 602d530d5 master -- components/qemu/` 空）；变更集 = 开审状态空 ∪ `602d530d5..HEAD` 1 提交 7 文件，与完成区「修改文件」逐一对上；主树开审/收审 `git status --porcelain -uall` 逐行 diff 相同（均空）；收审时 worktree 状态仅含本审阅记录 1 处改动；未动 spec/RTL、无版本号升级。
- **冲突核实**：integ-005 已于 08:15:39 把 `helper.c.patch` + 3 份 semihosting `index` 行提交到其分支（现仅 `idl/tools/idl_exec.py` 未提交）；qemu-004 分支不含那 3 份 ⇒「make_patch 顺带刷新、已 cp 还原」属实。两分支同 base 改 `helper.c.patch`（`index` 行必冲、hunk 异位）+ `changelog.md` 双追加 ⇒ 后合者须 `make_patch` 重导并重跑门控。**建议先合 qemu-004、再合 integ-005**（integ-005 本就需 rebase 到最新 master，在其 rebase 中重导最省；反过来会重开已验收的 qemu-004）。
- **ISS-m19-004**：根因「tlb_fill 洞判定」已消除、spec 前提已由 m19-spec-009 改写，`resolved_by=m19-qemu-004` 关闭理由成立（「RTL 是否只在 fill 判」随裁定①作废）；关闭动作留主会话 `/complete`。
- **判决：Needs Revision** —— 验收命令块在我重跑下 2/2 红（`EXIT=1`，失败项两轮不同），属断言类阻断。**改法**：运行期证据目录内 `run.sh` 注入段两断言改有界轮询（如 5×1 s，任一样本同时满足 `PC∈{BootROM,hmon}` 且 `RB[02]=0xffffff038ff8` 即 PASS；绿态 qemu 已退出、无有效样本 ⇒ FAIL 仍可达），或删单快照 PC/RB 断言、只留稳定判据 `rc=124`+探针不完成，PC/RB 落日志作证据；改后须连续 ≥2 次全绿。

### 第 2 轮 reviewer 验收（2026-12-05，返工复核）

- **返工核读**：运行期证据目录内 `run.sh` 注入段改 `run_monitor_poll_regs`（5×1 s 有界轮询）+ `poll_sample_ok`（任一样本同时满足 `PC∈{BootROM,hmon}` 且 `RB[02]=0000ffffff038ff8` 才 PASS；绿态已退出、无样本 ⇒ FAIL 仍可达），旧单快照两断言已删；32 检查项名单与第 1 轮逐行 diff **仅注入段 3 项换名换判据**，其余未动。
- **连续 2 次全绿（我执行）**：两次 `bash 运行期证据目录内的 run.sh` ⇒ 均 `summary: PASS=32 FAIL=0`、`EXIT=0`（含 `polling run`/`samples captured`/`handler PC + RB[02]` 三条新 PASS）；engineer 的 `run-rework-1/2.log` 均 32/32 属实；主树 cwd 同脚本仍 `refusing to run in the main worktree`、`EXIT=2`。
- **reviewer 独立注入**：私有源树 `helper.c` 在 RAM 分支前插回 Tiny 洞（md5 `94a2e7b6…`→`3d11e56e…`，脚本锚点块保持完整）⇒ 同脚本 `EXIT=1`、`PASS=25 FAIL=7`：`[FAIL] probe_green … actual=124`、`xp`×2、还原后 probe 仍 124、私有树不净、`check-patch-tree`/`--source-state qemu` rc=1；同时 `probe must time out 124` 与 `handler PC + RB[02]` **轮询命中 PASS**。`cp`+md5 还原回 `94a2e7b6…`、私有树 clean，复跑 ⇒ `PASS=32 FAIL=0`、`EXIT=0`。
- **其余与第 1 轮一致**：洞三处判定仍删、`grep "ram_guard\|GUARD_LO" components/qemu` 仅 changelog 历史 + 保留常量；绿态写读 `0x38FF8`/`0x39000` rc=0 且 `xp` 回读一致；`trap_semihosting` 1/1（5 检查点/40 B）、inst 4/4、arch 4 例 rc=0；四门控 rc=0；4 份补丁 base=master（`602d530d5..master` 的 `components/qemu` 空 diff，master 已进至 `05effb71d` 未动 qemu）；变更集 = 2 提交 7 文件（返工提交只追加任务书），主树开审/收审 `git status --porcelain -uall` 逐行相同（均空）。
- **判决：Accepted**（验收命令块在我重跑下全绿 ×2，独立注入红 → 还原回绿均真实；无约束违反）。**合并提示：先合 `m19-qemu-004`、再合 `m19-integ-005`**——005 rebase 到最新 master 时须 `make_patch` 重导 `helper.c.patch`（同 base 双改、`index` 行必冲），并重跑 `check-patch-tree`/`--source-state qemu`/`changelog`/`index-blobs`。

## 完成区

**测试结果**：证据脚本 32/32 PASS、`EXIT=0`（运行期证据目录内 `run.log`）。
**修改文件**：`components/qemu/patches/target/dadao/{cpu.h,cpu.c,helper.c}.patch`、`components/qemu/patches/hw/dadao/dadao-machine.c.patch`（`make_patch` 重导出，`series` 72 不变）；`components/qemu/{README.md,changelog.md}`；本任务书。
**验收结果**：
- 静态：4 份补丁 `ram_guard`/`ram_guard_size` 均 0 处；`DADAO_TINY_GUARD_LO_OFF` 仅作 reserved 地址保留。
- 写读：`0x38FF8`、`0x39000` 各写 `0xdeadbeefdeadbeef`，monitor `xp` 回读一致；普通探针 rc=0。
- 可达 FAIL：恢复 `+0x38000..0x39000` 洞判定 ⇒ 写 `0x38FF8` 超时 rc=124、PC 落 BootROM/hmon、`RB[02]=0xffffff038ff8`；`cp`+md5（`94a2e7b6…`）还原重建 ⇒ rc=0。
- 回归：`trap_semihosting` 1/1（5 检查点/40 B）；inst 4/4 镜像；`arch-hart/time/pmem/cache` 4 例 rc=0。
- 门控：`check_patch_tree` 486 patches OK、`--source-state qemu` OK、`check_component_changelog`、`check_index_blobs` 均 rc=0。
**新发现/坑**：`make_patch` 会重写「存量 index 行过期」的修改类补丁（本轮 3 份 semihosting，仅 index 行）；并行任务需 `cp` 还原以免冲突。
**遗留问题**：`ISS-m19-004` 根因已消除；按「只动 components/qemu」分片约束未写 `.tao/knowledge`，请主会话 `/complete` 置 closed（建议 `resolved_by=m19-qemu-004`）。
**返工记录（reviewer Needs Revision）**：注入段单快照 PC/RB 断言非确定 ⇒ 改为 5×1 s 有界轮询，任一样本同时满足 `PC ∈ {BootROM,hmon}` 且 `RB[02]=0xffffff038ff8` 即 PASS（绿态已退出、无样本 ⇒ FAIL 仍可达）。连续两次全绿：`run-rework-1.log`/`run-rework-2.log` 均 32/32 PASS、rc=0；每次内部注入仍红（rc=124 + 故障样本）、还原后 rc=0。仅改 `run.sh` 该断言，其余未动。
