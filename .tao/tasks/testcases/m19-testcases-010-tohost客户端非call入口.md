# m19-testcases-010: tohost 客户端收尾改用非 `call` 入口（ISS-549）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（tohost 客户端）、`m19-fpga-007`（板级发现）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：待验收
**方案**：已定 A（客户端改非 `call` 入口，用户 2026-12-03）

## 背景

`ISS-549`：板上 `call_iiii_ra`/`call_rrii_ra` 的签名与 sim **逐字节一致**（18/18、14/14），但 guest **不退出**——这两例的 RASOF 故障链把返回地址栈打满（`RACNT=63`、`MRPTR=0`），而收尾的 tohost semihosting 入口用 `call`（`tests/shared/asm/signature.inc`），再次触发 RASOF，形成死循环。仿真侧不暴露（DPI/trap 无此路径）。

## 目标

1. 把 tohost 客户端的**进入方式**改为不依赖 RAS 的路径：直接跳转 + 手工保存返回点（或先清/恢复 RAS 状态再 `call`，需说明哪种更安全）。
2. 保持 ABI 与语义不变：`trap` 路径（仿真默认）不受影响；只有 `DADAO_SEMIHOST_TOHOST=1` 的板级路径改变进入方式。
3. 在板上验证两例（`call_iiii_ra`、`call_rrii_ra`）：签名仍与 sim 一致**且能退出**（退出码符合用例期望）。

## 验收（逐条贴真实 rc/输出）

1. 两例在板上跑完：退出码正确、签名与 sim 逐字节一致（贴日志）。
2. 其它抽样例（含一条普通例与一条 swym 例）不回归。
3. **可达 FAIL**：把进入方式改回 `call` ⇒ 这两例超时（贴现场），还原回绿。
4. 门控：`check-tests-index`、`check-case-ledger`、`check-inst-macro-scope`、`check-knowledge-refs` rc=0。
5. **签名数据联动**：本任务改 `tests/shared/asm/signature.inc`（tohost 入口），改完必须跑一次 `make inst-signature-data` 并 `check_inst_sig.py --data-only` rc=0；**注意 `tests/inst` 正被 M20 任务（`m20-testcases-050/051`）改动**——合入前 rebase，若数据再过期由 `m19-testcases-012` 统一收口。
6. 关闭 `ISS-549`；不改 RTL/spec/契约；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级验证按 §5d（自动重烧 ≤3 次，上下电须用户在場）。

## 完成区

**测试结果**：板级 4/4 PASS；`run.sh` 默认 51/51、`--inject` 27/27；门控 3 项 rc=0（`check-knowledge-refs` 基线红，见下）；`check_inst_sig.py --data-only` rc=0。
**修改文件**：`tests/shared/asm/semihost_tohost.inc`（`SEMI_TOHOST` 宏 + 两处返回）、`tests/shared/asm/signature.inc`、`tests/inst/macros/inst_test.inc`、`tests/ee-tiny/crt0_tiny_freestanding.S`、`tests/unit/host/semihost_tohost_probe.S`（共 8 个调用点）、`tests/data/inst-signature/{expected.tsv,inputs.sha256}`（重生成）、`.tao/knowledge/issues-m19.yaml`（关闭 ISS-549）。
**验收结果**：
```
[PASS] call_iiii_ra.S checks=18 exit=0 sig=144B console=144B md5=9b9354bd   (原挂死例)
[PASS] call_rrii_ra.S checks=14 exit=0 sig=112B console=112B md5=f51d88b6   (原挂死例)
[PASS] ld.o_rrii_ra.S checks=28 exit=0 sig=224B md5=ad08a9f5   (普通例)
[PASS] swym_oiii_imm.S checks=11 exit=0 sig=88B   md5=79893035  (swym 例)
[FAIL] call_iiii_ra exit=None | guest did not finish within 120s; signature matches oracle   (注入回 call)
[FAIL] call_rrii_ra exit=None | guest did not finish within 120s; signature matches oracle
[PASS] client restored byte-for-byte ac9c1fa723eccf7a86e7dbbab72145cd；regreen 两例 PASS 且 md5 同 oracle
```
另：HEAD vs 工作树的 sim（trap）`.text` md5 相同（`dd25b32e…` / `bc657365…`）；`check_semihost_tohost` 21/21、`check_board_inst_exit` 9/9。
**新发现/坑**：① 板上 `call` 只影响收尾退出，签名仍与 oracle 一致（注入时两例都是「超时 + 签名正确」）；② runner 默认 `--load-timeout-ms 60000` 偏紧（逐字节 tohost dump 每字节一次请求，实测 45–73 s/例）；③ 烧录后 `/dev/ttyUSB0` 需 ~12 s 稳定（`payload/program_settle.tcl` 包 `program.tcl` + `after 12000`，不改仓库 tcl）；④ 同一 Vivado 会话连开两次 `open_hw_target` 会 `No devices detected` ⇒ 一例一次 invocation + SetupError 重试 ≤3；⑤ `expected.tsv` 的 67 行漂移来自已合入的 `m20-testcases-051`（旧数据未重生成），本次一并刷新。
**遗留问题**：`check-knowledge-refs` **master 已 rc=0**（上游 02:13 去掉 `m20-gem5-018` 任务书的运行期私有树路径）；本分支未含该提交，仍 rc=2，唯一命中即该旧任务书（与本任务无关，复验见返工记录）。本分支落后 master **14 个提交**（复核时 12，`git rev-list --count HEAD..master` 现场值），合入前由主会话合并；若合入前 M20 再改 `tests/inst`/`signature.inc`，签名数据由 `m19-testcases-012` 统一收口（本任务不再重生成）。runner 的「`cd` 后 `mkdir`（目录须预建）」与 60 s 默认 load 超时为既有工具缺陷，未改（超范围）。

## 审阅记录 → 第 1 轮 engineer 自审

逐行审查：宏展开（`\@` 唯一标签、`set.rb` 的 `R_DADAO_ABS48` 三片、循环内每次重算返回点）；客户端所有返回点（`__semi_bad` + `__semi_send`）都改间接跳转、全文件 `ret` 归零；8 个调用点是否齐全（`grep` 0 残留）；`trap` 路径只被 `.ifdef` 隔开、`.text` 与 HEAD 逐字节相同；签名数据与 case-ledger 对账（274 镜像 / 4691 槽）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 默认 60 s load 超时对逐字节 dump 偏紧 | ✅已修 | 证据脚本统一 180 s | board seq2 四例 PASS（45–73 s） |
| 烧录后 UART tty 竞态（`tty closed`） | ✅已修 | 新增 `payload/program_settle.tcl`（只包 `source program.tcl`+`after 12000`） | w1 后立即 VERSION=0；四例 PASS |
| 同会话二次烧录 `No devices detected` | ✅已修 | 一例一次 invocation + SetupError 重试 ≤3/间隔 25 s | inject 重试后两例均达预期超时 |
| `check-knowledge-refs` 本分支 red（陈旧基线） | ❌不修（上游已修） | 未动 | master rc=0；本分支 rc=2 唯一命中 `m20-gem5-018` 旧任务书（与本任务无关） |
| `expected.tsv` 含 m20-051 漂移 | ✅已修（一次性） | `make inst-signature-data` | `--data-only` rc=0 |

## 审阅记录 → 第 1 轮 reviewer 验收

**重跑（reviewer 亲自执行；真实输出/退出码）**
- 仓库根执行运行期证据目录内的 `run.sh` → `SUMMARY: PASS=51 FAIL=0`，rc=0（形状 6 / sim 逐字节 2 / 数据 1 / 门控 4 / 参考模型 3 / 存档 35）
- `run.sh --live` → rc=0：四例各一次重烧全 PASS —— `call_iiii_ra` 18 槽 144 B `9b9354bd…`、`call_rrii_ra` 14 槽 112 B `f51d88b6…`、`ld.o_rrii_ra` 28 槽 224 B `ad08a9f5…`、`swym_oiii_imm` 11 槽 88 B `79893035…`，均 exit=0 且 sig/console == QEMU oracle；reviewer 独立 `md5sum` 存档签名字节与 `oracle_md5` 逐一致
- `run.sh --inject` → rc=0：改回 `call` ⇒ 两例 `guest did not finish within 120s; signature matches oracle`（runner rc=1）；`cp+md5` 还原 `ac9c1fa7…` 后同两例回绿
- 独立注入（非内置）：宏内返回点 `set.rb rb17` → `rb18` ⇒ C1 `FAIL exit=19 | console stream differs from oracle`（rc=1）；还原 md5 == `ac9c1fa7…` 后回绿 rc=0
- `make inst-signature-data` rc=0 且两数据文件 md5 不变（幂等）；`check_inst_sig.py --data-only` rc=0 = 274 镜像 / 4691 槽
- 门控：`check-tests-index`/`check-case-ledger`/`check-inst-macro-scope`/`check-idl`/`check-tasks` rc=0；`check-knowledge-refs` 本分支 rc=2 且与存档基线逐行相同，但 master 现 rc=0、master+本任务叠加树 rc=0 ⇒ 陈旧基线红（上游 02:13 已修 m20-gem5-018），非本任务
- **`python3 tools/infra/check_issues.py` rc=1**（master 同命令 rc=0）

**约束核验**
- 宏 = `set.rb rb17,<返回点>` + `jump [rb0, __semi_tohost]`；返回 `jump [rb17, rd0, 0]` ×2；全文件无 `ret`、不碰 `ra0`/`ra63`/栈；`trap` 分支未动 —— 以 **master** 为基准比 `.text` md5：`dd25b32e…`/`bc657365…` 相同（完成区原以 HEAD 为基准，偏弱）
- 8 个调用点全改（signature×2、inst_test×2、crt0×1、probe×3），全仓无 `call [rb0, __semi_tohost]` 残留
- `expected.tsv` 67 行漂移 100% 归基线已含的 `m20-testcases-051`（3 个 `.S` 行号 + 3 新槽 + rf2rf 两槽索引顺移），**本任务语义值 0 变化**；`inputs.sha256` 仅 5 行（本任务 2 个 `.inc` + 051 的 3 个 `.S`），与现场 sha256 逐一致
- `HEAD..master` 现 12 提交（完成区写「1」已过期）；master 侧 `tests/` 零改动、与本任务 9 文件零交集 ⇒ 无需 rebase（结论仍成立）
- 未改 spec/契约/版本号；9 个变更文件与完成区声明一致；完成区 18 行；主工作树与分支工作树前后 `git status` 均空；未提交 git
- 证据脚本：仓库根守卫在主工作树实跑 → `refusing to run in the main worktree` rc=2；注入用独立 phase/板目录，断言有可达 FAIL 路径，还原走 `cp`+md5

**判决：Needs Revision**
- 阻断项：`check_issues.py` rc=1 —— 关单后 `manifests/issues-counts.lock.toml` 的 `issues-m19` `open=3/closed=9` 与实际 `2/10` 不符；该脚本在 L1 `make check` 的 `_locked-check` 配方内 ⇒ 合入后 master L1 变红
- 修法：仓库根 `python3 tools/infra/check_issues.py --update`（沙盒实测只改 `open = 2` / `closed = 10` 两行）→ 随本任务提交，复跑 rc=0
- 非阻断 finding（architect 收尾改完成区）：①「HEAD..master 仅 1 提交」现为 12；②「check-knowledge-refs master 基线红」现为 master rc=0

## 返工记录（第 1 轮 reviewer Needs Revision）

- 计数锁：`python3 tools/infra/check_issues.py --update` 仅改 `issues-m19.yaml` 的 `open 3→2` / `closed 9→10`（total 不变），复跑 rc=0。
- 更正「`HEAD..master` 仅 1 提交」→ 现场 **14** 个（复核时 12，master 持续推进；`git rev-list --count HEAD..master`）。
- 更正「`check-knowledge-refs` 基线红」→ **master 已 rc=0**；本分支 rc=2 系陈旧（唯一命中 `m20-gem5-018` 旧任务书，上游 02:13 已修，与本任务无关）。
- 返工复验：`run.sh` 51/51、`--inject` 27/27；`check-tasks` rc=0；`check-knowledge-refs` 本分支 rc=2（同上）。

## 审阅记录 → 第 2 轮 reviewer 验收

- **计数锁（第 1 轮阻断项）**：本工作树 `python3 tools/infra/check_issues.py` → **rc=0**（49 open / 142 closed）；`git diff a3fc2236e..3f956087b -- manifests/issues-counts.lock.toml` 只有 `open 3→2`、`closed 9→10` 两行，`total = 12` 与 m20 段未动；两提交只动任务书 + 锁 2 个文件。
- **回归**：仓库根执行运行期证据目录内 `run.sh` → rc=0 `SUMMARY: PASS=51 FAIL=0`；`run.sh --inject` → rc=0 `SUMMARY: PASS=27 FAIL=0`（改回 `call` 两例 120 s 超时且签名仍 == oracle，还原 md5 `ac9c1fa7…` 后两例回绿）；8 个源/数据文件 md5 与 `a3fc2236e` 逐一致（源码未动）。
- **门控**：`check-tasks` rc=0、`check-idl` rc=0、`check-tests-index`/`check-case-ledger`/`check-inst-macro-scope` rc=0（含于 `run.sh`）；`check-knowledge-refs` 本分支 rc=2，唯一命中 `m20-gem5-018` 旧任务书第 76 行，与存档基线**逐行 diff 为空**、无本任务命中（master rc=0）。
- **完成区更正**：krefs 表述已改为「master rc=0、本分支系上游未合入」✓；`HEAD..master` 现场（2026-12-04 03:47，master tip 03:31）`git rev-list --count` = **20**，完成区写「14」且未注明取值时刻 ⇒ 文档级笔误，记 finding 由 architect 收尾改，**不阻断**。
- **新增硬约束（AGENTS）**：`.work`/`.dadao` 均为指向主工作树的软链（`readlink` → 主树同名目录）✓；主工作树 `git status` 空、分支工作树无残留，未提交 git。
- **判决：Accepted** —— 第 1 轮阻断项已消除，其余验收命令在本轮我自己的重跑下全部通过，约束无违反。
