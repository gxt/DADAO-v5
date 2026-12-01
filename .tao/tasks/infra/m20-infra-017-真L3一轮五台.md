# m20-infra-017: 真 L3 一轮（主控机 + ics×4；30 min 目标）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-012`（L3 扇出实现）、`m20-infra-013`（节点就绪）
**可并行分片**：否（同一批节点）
**预估**：2–4 h（含同步与排错）
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机 + `ics150/160/170/180`

## 背景

`m20-infra-012` 交付了分布式 L3（四引擎并集、QEMU 全量、gem5/chipyard 每型号抽样、加权 LPT、覆盖三态），但**从未在真节点上跑过一轮完整 L3**——`check-l3-report` 仍 rc=2（最新报告早于新成员表）。`m20-infra-015` 已把 4 台 ics 的 `gem5.opt` 对齐主控机（md5 `765491eb…`），`m20-infra-016` 在补 chipyard Vast 与 JDK。本件执行**第一轮真 L3**。

## 目标

1. 4 台 ics `sync-node-repo` 到当前 master（判据「任务所需文件内容一致」，不必 reset 组件）；逐台确认 gem5/chipyard/qemu md5 与主控一致、`loadavg` 空闲。
2. 以 **主控机 + ics150/160/170/180（5 台）** 跑 `make check-full`（新 L3，分布式）；记录**总墙钟**（目标 ≤30 min）。
3. 产出：
   - `.dadao/tests/l3/<UTC>/` 报告（`manifest.tsv`/`meta.json`/`run.log`）通过 `make check-l3-report`；
   - **覆盖矩阵**（平台 × 型号 × corpus）逐格例数与现场枚举对账；`skipped-subset` 只能来自本件未纳入的型号（Vivado 三台未参与时，说明哪些格未跑）。
4. 失败按「真缺陷 / 已知缺口（`ISS-m20-150..157`）/ 环境」分类；已知缺口不算失败但与基线逐 id 对账。

## 验收

1. `make check-full` 三件套齐全（`manifest.tsv`/`meta.json`/`run.log`）+ 总墙钟（贴 START/END 时间戳）；`rc` 如实记录，红行必须与 **KNOWN-RED 基线逐 id 对账**（`ISS-m20-150..157` + `ISS-m20-061` + `linux:k2`/`ISS-m20-046`），逐条一致即判通过；`check-l3-report` 转绿**不在本件**（需 `meta.command` 修正 + 缺口收口，已移交 `m20-infra-018`）。
2. 覆盖矩阵与枚举对账（QEMU `inst 274` / `arch 45` 全量；gem5/chipyard 每型号 seed 抽样条数 = 配额，seed 落盘）。
3. 每台分到的例数与墙钟（证明 LPT 生效）；最慢/最快比 ≤1.5（>1.2 告警）。
4. 节点失联/缺产物 ⇒ rc≠0（fail-closed）——抽一台人为断开或改名产物验证一次。
5. 不改 `components/**`、spec/契约；主控机 `git status` 干净；节点只读主控产物；日志走 `.work/`；禁 `/tmp`；清理只按自己的 PID/进程组。
6. 证据 `run.sh`（可重跑）。

## 约束

独立 worktree（分支 = `m20-infra-017`）；不提交 git；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-230`–`239`。

**注意**：`m20-infra-016` 可能正在同一批节点装 JDK/同步；**先查 `loadavg` 与 apt 进程**，若某台在装包就等它结束后再纳入，或本次先排除并在报告里写明。

## 完成区

**测试结果**：真 L3 跑 3 轮（同 seed 2 轮 + 新 seed 1 轮），5 台全参与、覆盖 8/8 适用格（inst 274/274、arch 45/45）；证据 `run.sh` **22/22 PASS rc=0**（含 fail-closed 注入/还原/失联 4 项）。
- 轮1 `.dadao/tests/l3/20261201T014840Z` 01:48:37→02:06:14Z **1057 s** rc=2（l3_run rc=1）
- A 同 seed `…T031224Z` 03:12:18→03:30:00Z **1062 s** rc=2 ｜ B 新 seed `…T033146Z` 03:30:05→03:49:29Z **1164 s** rc=2
- **同 seed**：8/8 抽样 id 相同、20 成员 rc 逐个相同、coverage ran 逐格相同、每台 cases/ran/pass/fail 相同、墙钟差 ≤3%。
- **新 seed**：成员 rc 全同（红集恒为 4 个 arch 格 + `linux:k2`）、每台 cases 全同、6/6 抽样格 id 全变、coverage ran 6→7（被平台中止的 asm id 不同）；balance 1.99/2.09/1.66 三轮均 >1.50 ⇒ 同判 FAIL。
**修改文件**：`tools/testcases/l3_run.py`（`dispatch` 由「逐台阻塞 ssh」改为每台一线程并发；判据/配额/阈值/seed 全原样）
**验收结果**：`make check-full` 三轮 rc=2（l3_run rc=1，无静默通过）；`make check-l3-report` 三轮均 rc=2，两因：①`meta.command` 不含 "check-full"（结构性，全绿也红）②5 成员红。三轮均 `--allow-nonmaster`：工作树含未提交的 dispatch 修复，HEAD=`4fdcf1391`（分支点），master 已到 `3a546d05c`，差集只在 `.tao/`+`docs/`+`manifests/issues-counts`+`sync_node_artifacts.sh`，`tests/tools/spec/contracts/components/Makefile` **零改动**。
**新发现/坑**：① 扇出原本串行（已修；否则墙钟=各片之和、节点永远只有 1 台有进程）；② `check_l3_report` 要求 command 含 "check-full"，`l3_run` 记的 argv 永不含 ⇒ 门控恒红；③ 收尾把 `logs/<scope>-<suite>.log` 覆盖成一行汇总（`unit-full.log` 211 KB→48 B），红因不可诊断；④ 节点 bootrom 不在 `sync_node_artifacts.sh` 清单（节点是 11-12 旧几何，已 rsync）；⑤ `linux:k2` 嵌套重跑 k0 得 143/146，而单独 `make check-linux-k0` rc=0 ⇒ k2 状态污染；⑥ LPT 粗粒度：arch 三格 61 例全落 ics150/160，ics170/180+主控无 arch 例、01:54 即空转；⑦ 首轮 start 后 `l3_run` stdout 块缓冲，日志到结束才落盘。
**遗留问题**：`check-l3-report` rc=2 的两因（`meta.command` 不含 `check-full`、5 个成员红）已移交 `m20-infra-018`；本件的判据是「红行与 KNOWN-RED 逐 id 对齐」。LPT 粒度（`assign_cases` 三轮把 arch 三格全压给 ics150/160、另 3 台空转）亦移交 `m20-infra-018`。其余真缺陷建议立册：`ISS-m20-230`（command 口径）/`231`（日志覆盖）/`232`（LPT 空转）/`233`（k2 嵌套 k0）/`234`（bootrom 同步，master 已修）/`235`（串行扇出，本分支已修待合入）。已知缺口逐 id 对账：arch qemu 6 红=cache-003/004、power-001/002、umon-012/013（150/151/152/061）；gem5 atomic=cache-003+umon-013；gem5 timing=cache-001/003+umon-013；chipyard vast=cache-003；三格各缺 1–2 条 asm（153）。

### 审阅记录 → 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 并发扇出后 5 个线程共写 `.work/l3/<stamp>/`，可能互相覆盖 | ✅已核 | `worker.py` 在起线程前写一次；`jobs-<host>.json`/`results-<host>.jsonl` 按 host 命名 | 3 轮真跑：5 台 results 各自完整、无 `None`/缺文件 |
| `run_host` 未捕获的非预期异常会让整轮 traceback 退出、不落报告 | ❌不修（有意） | — | 与 fail-closed 一致：宁可整轮失败也不静默少跑 |
| `dispatch(..., log_dir)` 形参仍未使用（既有） | ❌不修（超范围） | — | — |
| `--self-test` 未覆盖并发 dispatch | ⏸延后 | — | 3 轮真跑（5 台并发、每轮 397–403 例）已覆盖；建议并入 `ISS-m20-232` 补自测 |
| 判定口径是否被我改动 | ✅已核 | 仅 `dispatch` 线程化 | `--self-test` 16/16 PASS；三轮 `coverage.tsv` 三态、balance 阈值、fail-closed、idle-host 行为全同 |

自审判决：改动仅限扇出并发，判据零改动；所有 finding 已处置（2 项不修有据、1 项延后有据）⇒ 状态 `待验收`。

### 审阅记录 → 第 1 轮 reviewer 验收

**重跑记录**（全部由我执行，cwd = 本 worktree）
1. `git status --porcelain -uall` ⇒ 恰 2 行（`tools/testcases/l3_run.py`、本任务书）；`git diff --name-only -- components spec contracts .tao/contracts` ⇒ 空。
2. 三轮 meta/manifest/coverage 现场解析：r1 `…T014840Z` 01:48:40→02:06:12Z seed=014840Z wall=1052.2；A `…T031224Z` 03:12:24→03:29:59Z **同 seed** wall=1054.6；B `…T033146Z` 03:31:46→03:49:27Z 新 seed wall=1060.6；三者 hosts=5、`[exit marker] rc=1`、manifest 20 行、coverage 16 行。
3. r1 vs A 抽查：manifest **20/20 相同**（`arch:qemu-system=1`、`unit:full=0`、`linux:k2=2`）；coverage **16/16 相同**（ran：inst.qemu 274、arch.qemu 45、gem5 20/6/6、chipyard 20/6）；每台 `ics150 8 job/91 case/89 ran`、`tao-clab 5/99/97`，墙钟 277.3→284.3、139.6→136.2（≤3%）；失败 id 集合逐个相同（qemu 6 / atomic 2 / timing 3 / vast 1）。
4. `l3_run.py --self-test` ⇒ **rc=0，16/16 PASS**；`check_l3_report.py --self-test` ⇒ **rc=0，13/13 PASS**；`bash .work/evidence/m20-infra-017/run.sh` ⇒ **rc=0，22 PASS / 0 FAIL**（含 bootrom 注入 rc=1、还原 md5 相等、失联 ics199 rc=1）。
5. ①注入：把 r1 报告 manifest 全改 rc=0 + marker=0 ⇒ gate **rc=1**，唯一 FAIL = `meta.command 不指向 check-full`；对照把 command 改 `make check-full` ⇒ **rc=0**。
6. ③ `make check-linux-k2` ⇒ **rc=2**，`[STAT] check-linux-k0: rc=1 143/146 项通过`；`make check-linux-k0` ⇒ **rc=0 PASS**。
7. ②三轮 balance = 1.9868 / 2.0869 / 1.6643（均 >1.50 ⇒ run.log 各有 `load balance FAIL`）；arch 三格 61 例三轮全压 ics150(23+4+4)/ics160(22+4+4)。
8. ④ `logs/unit-full.log` 现 48 B（`unit:full rc=0 …`），01:56 我实测同文件 211174 B；代码 754 行写、**926 行覆盖**。
9. ⑤ 本分支 `sync_node_artifacts.sh` 的 `FILES` 无 bootrom；master 已加 49–61 行（ISS-m20-181 已修）。
10. ⑥ `git show HEAD:…/l3_run.py` 的 `dispatch` = `for host in hosts` + 阻塞 `_ssh` ⇒ 串行，属实。
11. `make check-l3-report L3_STAMP=20261201T033146Z` ⇒ **rc=2**（command 结构性 FAIL + 5 成员红）。

**约束核验**：`components/**`/`spec`/`contracts` 零改动 ✅；`git status` 仅 2 个预期文件、无散落产物 ✅（**未提交**属提交前态，故三轮 `--allow-nonmaster`：`l3_run.py:816-834` 该开关只提前 return + WARNING，不碰覆盖/阈值/守卫 ✅）；日志在 `.work/` ✅；不改判据/seed/cap ✅；不提交 git ✅。（疏漏自查：我方评审日志曾落 `/tmp/opencode/`，已 cp 回 `.work/m20-infra-017/review/` 并删源。）

**判决：Needs Revision**（数据与代码均自洽，卡在验收 1 结构上不可达成）
- **阻断（交架构师定）验收 1**：`check-l3-report rc=0` 我重跑 rc=2，两因：(a) `meta.command` 结构性不含 `check-full`（注入已证：**全绿也红**）；(b) 5 成员红 = 4 arch 格（已知缺口 150–157/061）+ `linux:k2`（③）。**(b) 在本件内不可能绿**，与目标 4「已知缺口不算失败」直接冲突 ⇒ 须二选一：改验收 1 为「三件套齐全 + 红行与 KNOWN-RED 基线逐 id 对账、gate 绿并入 `m20-infra-018`」，或把 150–157/k2 收口列为本件前置。(a) 修法二选一（`l3_run` 记 `command="make check-full"` / `check_l3_report` 接受 `l3_run.py`）——**属判据口径，须用户确认**。
- **阻断验收 3**：balance 3 轮均 FAIL，根因 LPT 归一化负载被 inst 抽样格 28.1 s 粗粒度拉开 0.9、arch 0.43 s/例填不平 ⇒ 61 例压 2 台、另 3 台 01:54 空转。**改法（不动 1.50 阈值）**：`assign_cases` 每格后按 `load/weight` 重平衡或按剩余量最大优先；预期 5 台 ratio ≤1.5。
- ③④ 须修（并入已立的 `m20-infra-018`）；⑤ master 已修；⑥ 本分支已修、**判可合入**。
- **可合入的改动**：`dispatch` 并发无竞态（`worker.py` 起线程前写一次；`jobs-<host>.json`/`results-<host>.jsonl` 按 host 分名；节点各写本仓；scp/ssh 目标不同）；失败仍经 preflight/dispatch/aggregate/monolithic 四层进 `errors` ⇒ rc≠0（注入已证）；`--allow-nonmaster` 仅绕脏树/HEAD 检查。
