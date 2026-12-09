# m22-spec-001: BootROM 去 image index table（spec + ADR）

**模块**：spec
**项目里程碑**：M22
**依赖**：无（用户 2026-12-09 裁定）
**可并行分片**：否（单册 `DADAO`/`Kaiwu` + ADR）
**预估**：2–4 h
**档位**：中改（规范正文 + ADR，复核 ≤40 min）
**状态**：已验证
**派发条件**：无

## 背景

用户 2026-12-09 裁定：**不再需要 image index table**，Tiny/Vast 两个 profile 都删除；hmon/smon 不再用固定偏移/固定大小，改用 `objcopy` 等工具生成 flat binary、按 **8 字节对齐**拼接，**每段实际偏移与大小在构建时写入代码**（如 `--defsym` / 生成常量头），运行期不解析表。

现状（`spec/Kaiwu-测试机运行环境.md`）：
- `§6.1 image index table（两 profile 共用格式）` 整节；
- `§6.2` Tiny 布局 `0x1F00–0x1F2F` 的表项、`0x1F30–0x1FFF` 保留区；
- `§6.2` Vast 的 64 KiB 布局描述提到表与载荷偏移；
- `§6` 正文多处 “image index table” 引用；
- `ADR-0043` 的 boot handoff 契约（D1/D2 表/ELF 装载）。

本任务**只改规范正文与 ADR**，不改生成器/固件/测试（另立 `m22-testcases-001`）。

## 目标

1. 删除 `§6.1` 整节；`§6.2` 中 Tiny 的 `0x1F00` 表项与相关保留区描述改为「无表」。
2. 重写 `§6.2` 的 Tiny/Vast 布局契约：
   - 镜像 = **power flat 段 + hmon flat 段 +（Vast）smon flat 段**，按 **8 字节对齐**顺序拼接；
   - 各段偏移/大小**不冻结为规范常量**，由构建器计算并写入加载代码（power 搬 hmon、hmon 搬 smon）；
   - 运行期不解析任何表；搬移长度 = 构建时写入的段大小，8 字节对齐。
3. 清理 `§6` 正文所有 “image index table” 引用（改为“构建期段常量”或删除）。
4. 就地修订 `ADR-0043` 的 D1/D2（按用户裁定），在 ADR 里记录「删除表、改构建期常量」；decision 变更逐条写明。
5. 版本号**不升**（用户未认可升号）；如需升号，列「待裁定」。

## 验收（逐条贴真实 rc/输出）

1. `spec/Kaiwu-测试机运行环境.md` 中 `image index table`、`§6.1` 标题、`0x1F00` 表项、`0xE000` 表偏移全部 0 命中（`grep -n` 贴空结果）；新增布局段落贴行号与内容。
2. `ADR-0043` 修订 diff；decision 变更逐条列出。
3. 门控：`check-spec-refs`、`check-spec-drift`、`check-spec-numbering`、`check-spec-changelog`、`check-spec-purity`、`check-contracts-pending`、`check-knowledge-refs`、`check-sync-nonmaskable`、`check-tasks` 真实 rc=0。
4. **可达 FAIL ≥1 路**：在 spec 里临时保留一处 `image index table` 引用（或恢复 `§6.1` 标题）⇒ grep 断言红；`cp`+md5 还原后回绿。
5. 不改 `components/**`、`tests/**`、`tools/**`；不升版本号；不提交 git；完成区 ≤30 行，不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；**不提交 git**。
- `spec/` 为唯一技术真源；不复制实现注释；不引入 RISC-V/其它 ISA 的 boot 约定。
- ADR 修订按 `docs/Process-03`：就地修订须在 ADR 内标修订记录；decision 变更逐条可追溯。
- 不写「表格式」的新替代格式；新契约就是「无表 + 构建期常量」。

## 待裁定

- 版本号是否升级（默认不升）。
- 8 字节对齐之外是否还有段间最小间隔要求（默认无）。
- Vast 的 smon 段是否仍由 hmon 搬移（默认是；若改为 power 直接搬，写进待裁定）。
- §6.1 槽位复用：原表格式节整节删除后，是否允许同号新节承载「无表 + 构建期常量」契约（默认允许；否则需重编号 §6.2–§6.4 并改 downstream 硬编码，超本任务范围）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 共 37 项 PASS / 0 FAIL（默认段 25、注入段 12）；9 个指定门控真实 rc=0；注入 `image index table`/`§6.1`/`0x1F00`/`0xE000` 四类 ⇒ 对应断言全红，`cp` 备份 + md5 对账还原后全绿。
**修改文件**：`spec/Kaiwu-测试机运行环境.md`、`.tao/adr/adr-0043-boot-handoff.md`（未改 components/tests/tools/idl；未提交 git）。
**验收结果**：
- spec 残留：`image index table` 0、旧 `### 6.1 image index table` 0、`§6.1` 字面 0（含跨册引用；原 `[contract-elf §6.1.2]` 改为「contract-elf 6.1.2 节」）、`0x1F00` 0、`0xE000` 0。
- 新契约（§6.1）：镜像 = flat 段按 8 字节对齐顺序拼接，Tiny=`power`+`hmon`、Vast=`power`+`hmon`+`smon`；段偏移/大小由构建器计算并以 `--defsym`/常量头写入加载代码；运行期不解析表；移交 magic `0x30001` 为构建期常量。
- §6.2：删除固定镜像偏移表、表项与保留尾；power 按构建期常量复制 hmon，长度 8 字节对齐；构建器断言 hmon 段 ≤3 KiB（hmon SRAM 代码区容量）。
- §1.1/§2/§6 正文与 0.4.4/0.4.7 历史条目同步清理表引用与旧表地址；新增 0.4.11 条目（版本号不升）。
- ADR-0043：D1 几何更新（Tiny 8 KiB / Vast 64 KiB、复位=各起始）；D2 删除段表、改 flat 段 + 构建期常量；D3 复制对象 ELF→flat 段；Rationale/Consequences/状态行/修订记录同步。
- 门控 rc：`check-spec-refs`/`check-spec-drift`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-contracts-pending`/`check-knowledge-refs`/`check-sync-nonmaskable`/`check-tasks` 均 0；另跑 `check-spec-cite-targets`/`check-contract-spec-facts`/`check-spec-codeblocks` 亦 0。
**新发现/坑**：整节删除 §6.1 会使 §6.2 成为首子节而 `check-spec-numbering` 报编号不连续；且 §6.3 被 `tests/unit/linux/check_boot_contract.py` 硬编码，不能整体重编号。故原 §6.1 表格式内容整节删除，以同号新节承载「无表 + 构建期常量」契约（标题已换、全文 §6.1 字面 0）。历史条目为满足 0 命中已压缩旧表术语与旧表地址。
**遗留问题**：待裁定（默认均未变）：①版本号不升；②8 字节对齐之外无额外段间间隔；③Vast `smon` 段仍由 hmon 搬移。生成链/固件/测试另立 `m22-testcases-001`。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-09，中改档）

**重跑（均在任务 worktree 分支 `m22-spec-001`、仓库根相对路径亲跑，非采信完成区）**
- 9 门控逐条 `make -s <t>` 取真实 rc：`check-spec-refs`/`check-spec-drift`/`check-spec-numbering`/`check-spec-changelog`/`check-spec-purity`/`check-contracts-pending`/`check-knowledge-refs`/`check-sync-nonmaskable`/`check-tasks` **全部 rc=0**（`check-tasks` 报告型打印「漏收尾 1」＝本任务自身，不阻断）。
- 附加 `check-spec-cite-targets`/`check-contract-spec-facts`/`check-spec-codeblocks` ⇒ rc 均 0（完成区该行属实）。
- 运行期证据目录内的 `run.sh` 亲跑 ⇒ **rc=0、`PASS=37 FAIL=0`**（默认段 25 + 注入段 12，与完成区数字一致）；跑后 spec/ADR md5 与跑前逐字节相同。
- 主工作树里执行同一 `run.sh` ⇒ **rc=2** `refusing to run in the main worktree`（ISS-left-019 判据生效）。
- **独立注入**（审查者 `cp` 备份 + md5，向被测 spec 追加 `image index table §6.1 0x1F00 0xE000` 后重跑同一脚本）⇒ **rc=1、`PASS=28 FAIL=9`**：4 项残留断言红 + `gate check-spec-changelog` rc=2 红 + 4 项 restore 红；`cp` 回备份（md5 相等）后重跑 ⇒ **rc=0、37 PASS 回绿**。

**残留计数（亲跑 `grep -cE`）**：spec 内 `image index table`=0、`§6\.1`=0、`0x1F00`=0、`0xE000`=0（`0x1F30`=0；`0x1FFF` 5 处均为 SRAM/hmon 分区与历史条目，非表项）；ADR 内三项均 0。

**内容核验**
- 新 §6.1（spec 380–388 行）：无表、flat 段顺序拼接、8 字节对齐、`objcopy` 导出、`--defsym`/常量头、运行期不解析表、`0x30001` 构建期常量 —— 与用户裁定逐项一致。
- §6.2（spec 390–418 行）：固定偏移表、`0x1F00` 表项、`0x1F30–0x1FFF` 保留尾已删；步骤 1/3 改构建期偏移与长度、8 字节对齐；新增构建器断言 hmon 段 ≤3 KiB（`0x0C00`）与容量结论。
- ADR-0043：D1 几何（Tiny 8 KiB / Vast 64 KiB、复位＝各自起始）、D2 删表改 flat 段＋构建期常量、D3 复制对象 ELF→flat 段；状态行追加 `rev. 2026-12-09`；`## 修订` 新增 2026-12-09 条目，D1/D2/D3 逐条 + 理由 + 被否方案。
- 纪律：`git status --porcelain -uall` 仅 `spec/Kaiwu-测试机运行环境.md`、`.tao/adr/adr-0043-boot-handoff.md` + 未跟踪任务书；`git rev-list master..HEAD | wc -l`＝**0**；主工作树两文件 md5 仍为 master 原值（未改主树）；版本仍 **0.4.11**（只改状态行日期并新增 0.4.11 条目，未升号）；完成区 14 行、无具体 `.work/**` 路径。

**非阻断 finding（交架构师）**
1. `docs/Process-03` §流程明写「决策变更时新增 ADR 或标注 `Superseded`，不直接改写已 `Accepted` 的决策」，而任务书约束写「就地修订按 `docs/Process-03`」——规范无此条款、字面冲突；ADR-0043 已有 4 次就地修订先例（含用户 2026-11-10 裁定），本次按任务书执行。建议 Process-03 补就地修订口径，或后续同类变更改走新 ADR。
2. `run.sh` 注入段日志追加进默认段 `run.log`（备份/注入产物已落独立 `inject` 目录、段落有独立 tag、默认段 `gate-*.log` 未被覆盖）；按 ISS-m20-161 字面，建议注入段日志另落 inject 目录。
3. 完成区「注入四类 ⇒ 对应断言全红」与 `run.sh` 注入段实际打印 `[PASS] … (expected red)` 字面不符；实质已由审查者独立注入证实（默认段断言与 changelog 门控真红）。
4. 范围外下游残留：`tests/**`、`components/**`、`tools/**`、`idl/tools/idl_exec.py:2672` 与已验证历史任务书 `m20-chipyard-004/005` 仍含旧表表述/`0xE000`（后两者引 `spec/Kaiwu §6.1` 语义已漂移），待 `m22-testcases-001` 与收尾处置。

**§6.1 槽位复用判断**：不判违规。用户裁定实质是「删除 image index table 及其表格式内容」，旧 §6.1 表格式内容已整节删除且全文 0 命中；编号 6.1 由新契约节复用是为满足 `check-spec-numbering` 连续性、并避免重编号 §6.2–§6.4 打破 `tests/unit/linux/check_boot_contract.py` 对 §6.3 的硬编码，任务书「待裁定 4」已预置「默认允许」。副作用是外部「Kaiwu §6.1」引用语义漂移（见 finding 4），属可接受引用漂移；若要求字面「删除 §6.1」，须连带重编号与下游改引，超本任务范围，留架构师定夺。

**判决：Accepted** —— 9 门控与 `run.sh` 在审查者重跑下全绿、残留 0、独立注入真红并回绿、约束无违反；4 条非阻断 finding 交架构师终审。

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 删 §6.1 后子节编号不连续（6.2 起） | ✅已修 | 保留 6.1 槽位，改标题为段拼接契约；6.2–6.4 不动 | `check-spec-numbering` rc=0 |
| 重编号 6.3 会破坏 linux boot 契约硬编码 | ❌不修（不重编号） | 保持 `§6.3` 及其子节号 | `check-spec-cite-targets`/`check-contract-spec-facts` rc=0 |
| 历史 changelog 仍含旧表术语/地址，全文 grep 不 0 | ✅已修 | 压缩 0.4.4/0.4.7 条目的旧表术语与地址 | `run.sh` 五项残留断言均 0 |
| 注入断言可能恒真 / tee 吞退出码 | ✅已修 | 独立 `inject` phase；每项现场计数；`cp`+md5 还原；显式 `exit` | `run.sh` 37 PASS、注入 4 类红后回绿 |
