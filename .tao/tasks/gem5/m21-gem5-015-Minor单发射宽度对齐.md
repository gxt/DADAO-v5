# m21-gem5-015: Minor 单发射宽度对齐（`*Width`/`*Limit` 设 1）

**模块**：gem5
**项目里程碑**：M21
**依赖**：`m21-gem5-002`（`DadaoMinorCPU` 类）+ `m21-chipyard-024`（wuqing 规格，同源表 S2 标 ⏳）
**可并行分片**：否（`DadaoCPU.py`/Minor 配置单写者）
**预估**：2–4 h（无同类、粗估）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有 gem5 树 + 275 FS + SE 337 复跑）

## 背景（024 同源表 S2）

`m21-chipyard-024` 的 `docs/core-wuqing-microarch.md` §7 同源表 **S2（发射/提交宽度）** 标 ⏳：gem5 `BaseMinorCPU` 上游默认 decode/execute 宽 2、issue/commit 2，`DadaoMinorCPU`（`m21-gem5-002`）未覆盖这些参数 ⇒ Minor 实际 **2**，与 `ADR-0069` D2「单发射宽度 1」冲突。

## 范围

1. `DadaoMinorCPU`（`components/gem5/patches/src/arch/dadao/DadaoCPU.py.patch`）设 `decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` = 1。
2. 补同源断言（Minor 侧宽度现场 = 1）或依赖 024 门控 S2 转 PASS。
3. 不改 `spec/`、`contracts/`、`.tao/contracts/`；只改 `components/gem5/patches/**` + 本任务书。

## 接口规范

- 输入：`DadaoCPU.py.patch`、`docs/core-wuqing-microarch.md` §7 S2、`m21-gem5-002` 的 `DadaoMinorCPU`。
- 输出：Minor 宽度=1 + 回归证据。
- 约束：不改 `spec/`、`contracts/`、`.tao/contracts/`、版本号；只改 `components/gem5/patches/**` + 本任务书。

## 验收标准（含「注入 → FAIL → 还原 → 回绿」）

1. Minor 宽度现场 = 1（读 `m5out/config.ini` 或等效，`decodeInputWidth`/`executeInputWidth`/`executeIssueLimit`/`executeCommitLimit` 均 1）。
2. `docs/core-wuqing-microarch.md` 同源表 S2 转 PASS（或本件补同源断言）。
3. 不回归：275 FS + SE 337（重点原子 `atomic_rmw`、两阶段 `statvfs`、Minor 全量）——宽度 1 后行为不变（或明确差异并归因）。
4. **注入**：把宽度改回 2 ⇒ S2 FAIL / 现场宽度=2；`cp`+md5 还原 ⇒ 回绿。

## 约束

只改 `components/gem5/patches/**` + `docs/core-wuqing-microarch.md`（S2 行/§7/§7.2/§9 四处，**验收标准 2「S2 转 PASS」的必要文档改动**）（+ 本任务书）；私有 gem5 树构建，共享树只读；任务树 `.work`/`.dadao` 软链；`cp`+md5 还原；完成区 ≤30 行、无运行期路径；日志 `<TASK-ID>-<purpose>.log`。

## 待裁定

- **T1**：宽度 1 是否会影响 `m21-gem5-010`/`-014` 的 pending-store overlay 语义（单发射下 store buffer 时序）——按回归结果判定，若有差异归因并登记。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 默认段 **rc=0（51/51 PASS，561 s）**：S2 链全绿——补丁文本 4×1、doc S2 行=1 且无 ⏳、Minor 现场 `config.ini` 4×1（上游默认并排 dump 为 2）、`m21-chipyard-024` 门控 S2 PASS；275 镜像 **minor/atomic/timing 各 275/275**（`fail_sig0=0`、`blocked=0`、`timeout=0`）；`ld.o_rrii_rd` minor/atomic 均 **176 B**、`atomic_rmw` 三引擎均 **120 B**；SE libc **337/337** 两引擎各跑满（statvfs 双 pass，Minor 308 pass / Atomic 328 pass，Minor 侧 20 例差异均为既有 SE syscall/线程/内存池限制）；two-phase 对 Minor 固定（显式 `--two-phase` ⇒ rc=2）。`run.sh --inject` **rc=0（28/28 PASS，500 s）**：四宽度回 2 重建 ⇒ `width_phase failed=8`（4 个 patch + 4 个 live 全 2）且 S2 FAIL；同二进制 width=2 的 SE 337 **pass 集与 width=1 相同**（`pass_diff=0`，唯一 class 差 `raise-race` blocked↔fail，两侧均非 pass）；`cp`+md5 还原重建 ⇒ S2 回绿、私有树 base+1 干净。
**修改文件**：`components/gem5/patches/src/arch/dadao/DadaoCPU.py.patch`（`DadaoMinorCPU` 增 4 个宽度=1；`DadaoFsMinorCPU` 继承，无独立改动）；`docs/core-wuqing-microarch.md`（S2 行/对齐状态/§7.2/§9 四处，**披露的规格文档改动**）；本任务书。运行期证据目录：`run.sh`/`classify.py`/`se_minor_wrapper.py` 等。
**验收结果**：`check-gem5-decode`、`check_b1`–`check_b7`、`check-index-blobs`、`check-knowledge-refs` 全 rc=0；`check-patch-tree`（`DADAO_SOURCE_ROOT=<私有 source 根>`）rc=0 / **0 problem**（12 patch set、499 patch）；`spec/`、`contracts/`、`.tao/contracts/` 未改；构建 `JOBS=32` PASS；证据脚本在**主工作树**实跑 rc=2 拒绝。共享源树按规则未写（合并动作负责），预合并直跑该门控会报 ⑥/⑨ 两 problem，属预期。
**新发现/坑**：① FS `--cpu-type minor` 走 `DadaoFsMinorCPU`，但 `config.ini` 的 `type=` 仍打印 `BaseMinorCPU`（SimObject `type` 随基类）⇒ 宽度断言按参数名 + `[system.cpu]` 取值，不能按类名判。② 宽度只影响时序：同二进制 width1 vs width2 的 SE 337 **pass 集一致**；`raise-race` 由 fail 变 180 s timeout（blocked）、两侧均非 pass，是单发射变慢的墙钟效应（012 基线在 width2 亦为 blocked）。③ `decodeCycleInput`/`executeCycleInput` 留上游默认 True：输出宽度已限 1 条/拍；取指宽度不动（`fetch1LineWidth` 计字节，S11）。④ 证据脚本两处自伤：driver JSON 键是 `case` 非 `cid`、SE wrapper 需 `DADAO_REPO_ROOT`（否则 337 全 blocked），均当场红出后修。⑤ 注入期与还原段都必须删 `width-run` 缓存 `config.ini`，否则复用注入期现场会假红。
**遗留问题**：T1 无差异（275 FS 全绿 + SE width A/B pass 集相同，pending-store overlay 语义不受宽度影响）；`ISS-m21-020` 待主会话按本结果关闭。

## 审阅记录

#### 第 1 轮 engineer 自审

逐行审查 4 行参数补丁、4 处文档改动与证据脚本：参数值与 `ADR-0069` D2 / S2 共享值一致，四个都是 `Param.Unsigned` 类属性覆盖（上游默认 2，现场 1）；只动 `DadaoMinorCPU`，FS/SE 两条路径均继承同一类；S2 行保留 `executeIssueLimit` 等参数名（024 门控 `MINOR_TOKEN` 依赖它），实跑 024 门控 PASS；每条断言有可达 FAIL（默认段上游默认 2 vs 现场 1 双 dump；注入段实测 8 条 FAIL）。未提交、未 push、未写共享树。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| E1 还原段复用注入期 `config.ini` 假红 | ✅已修 | `width_phase` 每次删 `width-run` 重跑 | `width-phase-PASS-after-restore` rc=0 |
| E2 A/B 用 klass 全等判据，`raise-race` blocked↔fail 误红 | ✅已修 | 改判 **pass 集**（`pass_diff`），klass 差仅记录 | `inj/se-width-ab-pass-set-identical` actual=0 |
| E3 SE driver JSON 键误用 `cid` | ✅已修 | 键改 `case` | 默认段 SE 检查全 PASS |
| E4 SE wrapper 缺 `DADAO_REPO_ROOT` 致 337 全 blocked | ✅已修 | 脚本头 export（含私有 `se.py` 路径） | 337 跑满、statvfs 双 pass |

> F1（已知限制，不改验证逻辑）：`run.sh` 的 `run_libc` 把 `writer-busy retry` 提示打进命令替换，重试后 `rc` 成多行串 ⇒ `se/*-run-ran` 判假红（**只可能假红、不会假绿**），属证据脚本已知限制；本轮还原后复跑即触发（外部 `m20-llvm-012` 持有 llvm writer），SE 段绿证据取自同字节输入的两次完整实跑（默认段/注入段，均早于外部 writer 出现）。

> 判决：finding 全部已修，任务更新为 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑（我自己的输出，不采信完成区）**：仓库根执行运行期证据目录内 `run.sh` 默认段 ⇒ `== finished: checks=51 failed=0 ==`、`DEFAULT_RC=0`、`ELAPSED=561s`；关键行 `fs/{minor,atomic,timing}-pass 275/275`、`fail_sig0/blocked/timeout 0`、`atomic_rmw 三引擎 120`、`se/two-phase-refused-for-minor expected=2 actual=2 rc=2`、`se/{minor,atomic}-total 337`、`minor_pass=308 atomic_pass=328 common=337 atomic_pass_minor_not_pass=20`、`gate/check-patch-tree 0`（日志 `12 patch set(s), 499 patches OK`）、decode/b1–b7/index/knowledge `rc=0`、`gate/spec-contracts-untouched` 空。
`run.sh --inject` ⇒ `checks=28 failed=0`、`INJECT_RC=0`、`ELAPSED=506s`；注入期 `FAIL s2/patch-*`×4 + `FAIL s2/live-*`×4、`width_phase: failed=8`、`different=1 pass_diff=0`（唯一 `regression/raise-race a=blocked b=fail`，两侧非 pass）、`inj/restore-md5-patch bdcad68b…`、`inj/width-phase-PASS-after-restore failed=0`。
**主工作树实跑**：`run.sh: refusing to run in the main worktree`（主树路径已略）+ `MAIN_RC=2` ⇒ `ISS-left-019` 仓库根判据成立。
**独立注入（我改被测产物，非采信 engineer 自检）**：`docs/core-wuqing-microarch.md` S2 行共享值 `1→2`（md5 `d36629f3…`→`ad1eaaf6…`）⇒ 默认段 `checks=51 failed=3`、`DOCINJ_RC=1`，FAIL 精确落在 `s2/doc-shared expected=1 actual=2`、`s2/gate-024-rc expected=0 actual=1`、`s2/width-phase rc=2` ⇒ doc 与 024 门控断言有可达 FAIL；`cp`+md5 还原 ⇒ `d36629f3370a558c812a0568154dcfae` 与注入前快照逐字节相等。
**还原后复跑**：`checks=51 failed=2`、`GREEN_RC=1`——仅 `se/{minor,atomic}-run-ran` 红（`writer-busy retry 6/6`）；根因是**并行会话** `m20-llvm-012` 自 09:33 起持有 `llvm` 组件 writer（登记 `expires 2026-12-10T05:53:15Z`、`make _locked-build-lld` 进程存活），SE driver `start_guard` 按设计拒跑 ⇒ **环境红、非本件缺陷**；该轮 `width_phase: failed=0`、FS 275×3、全部门控仍 PASS；SE 段绿证据取自同字节输入的两次完整实跑（默认段 09:02、注入段 09:13，均早于外部 writer 出现）。
**参数/范围**：`git diff` 仅 3 文件；4 个 `=1` 只落 `DadaoMinorCPU`（`DadaoFsMinorCPU(DadaoMinorCPU)`、`se.py` 的 `system.cpu = DadaoMinorCPU(...)` 同源继承、无独立覆盖）；补丁全树 `grep fetch1LineWidth|decodeCycleInput|executeCycleInput` 无命中 ⇒ 取指未动；上游默认现场核 `BaseMinorCPU.py` 四项 `Param.Unsigned(2,…)`；现场 4×1 由 `[system.cpu]` 段取值 + 上游默认并排断言；S2 ⏳→PASS 的现场依据 = 补丁文本 + `config.ini` + 024 门控（`MINOR_TOKEN` 仍命中 `executeIssueLimit`）。
**回归归因**：Minor 308 与 `m21-gem5-012` 完成区 308 逐字相同、Atomic 328（012 记 300）系既有修复 ⇒ 20 例差异为既有 SE syscall/线程限制；width1 vs width2 `pass_diff=0` ⇒ 与宽度无关；`--two-phase` rc=2 来自 `se.py.patch` 的 `parser.error`，该补丁本件未改（`git log` 至 `m21-gem5-003`）⇒ 预期行为。
**约束核验**：`spec/`/`contracts/`/`.tao/contracts` `git status` 空；未提交、未 push、共享源树未写（私有树 base+1 clean、patch/src md5 复原）；完成区 9 行 ≤30、自审 13 行 ≤40、任务书无具体运行期路径；审查前后工作区快照一致（3 个 `M`，patch/doc md5 与注入前相等）。
**findings（均不阻断）**：F1 `run.sh` 的 `run_libc` 把 `writer-busy retry` 提示打进命令替换，重试后 `rc` 成多行串 ⇒ `se/*-run-ran` 判假红（只可能假红、不会假绿，本轮实测），建议提示改 `>&2`；F2 任务书「约束」行未列 `docs/core-wuqing-microarch.md`，与验收标准 2「S2 转 PASS」相冲突（改动已披露，建议收尾补一句）；F3 `discussing.md` 仍写「S2 标 ⏳ …→ m21-gem5-015」，关 `ISS-m21-020` 时按 §6.5 一并改（主会话）；F4 width=1 使 `regression/raise-race` 落 180 s 超时（两侧非 pass），建议关 issue 时在 MEMORY 记一句性能影响。
**判决：Accepted**——验收标准 1–4 在我自己的重跑下全部成立（默认 51/51、注入 28/28、独立 doc 注入 rc=1、还原字节相等、还原后除外部 writer 外全绿），约束无违反；`ISS-m21-020` 证据齐备可关闭；`m21-chipyard-024` 任务书无需同步（其遗留① 已指向本件，审阅记录属历史不改写）。
