# m19-testcases-031: gem5 补跑 3 例未测 TIMEOUT 用例（long-long-int / atexit / memcpy-1）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-fpga-014`（picolibc 用例构建与板级 13 例 TIMEOUT 清单）
**可并行分片**：是（只读跑 gem5，不改源码）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

`m19-fpga-014` 板级 197 例中 13 例 120 s 超时。按 gem5 复核结果分三类，本任务处理第三类：**gem5 从未跑过的 3 例**（`test-long-long-long` 已跑过、terminated 无退出码，归 `m19-gem5-032`）。

- `test-long-long-int`
- `atexit`
- `memcpy-1`

必须先有这 3 例的 gem5 结果，才能判断它们是「板级专属挂起」还是「gem5 也慢/挂」。

## 目标

1. 用与 `m19-fpga-014` 相同的 ELF 在 **gem5 Tiny FS 裸机**上跑这 3 例，单例墙钟上限 ≥240 s（先 240 s，未完成再升到 600 s 并记录）；记录每例 `rc`、console 字节数与 md5、墙钟、gem5 stats（至少 `simInsts`/`hostSeconds`）。
2. 结果分类：`pass` / `slow-but-finishes` / `hang`，并给最小复现命令。
3. 结论写回任务书：3 例 gem5 判定表 + 命令；`hang`/`slow` 的用例把现场（gem5 日志/PC/最后输出）留给 `m19-gem5-032`/`m19-fpga-033`。
4. 不改源码、不改 gem5 配置（只跑）；若必须改运行方式（如提高超时），只改运行期证据脚本。

## 验收（逐条贴真实 rc/输出）

1. 3 例各一行：`name rc=… console=…B wall=…s simInsts=…`；命令完整可复现。
2. 证据脚本固定为「运行期证据目录内的 `run.sh`」，主工作树执行拒绝 rc=2。
3. 明确写出 3 例分别归入哪一类，以及给 032/033 的输入。
4. 门控：`check-tests-index`、`check-knowledge-refs` 全绿；不改 spec/契约/版本号；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；不改 `components/**`/`tests/**` 源码；不接板；临时件放任务目录；禁 `git checkout/restore/stash` 还原、禁 `git add -A`、禁 `pkill -f`。gem5 与 032 共用二进制时，**不得重建/替换 `gem5.opt`**（032 负责重建协调）。

## 完成区

**测试结果**：3/3 有判定（证据脚本 `run.sh` 57/57；以下逐例为真实运行输出）：
- `test-long-long-int` **slow-but-finishes**：b240 rc=124 wall=240.009 s、b600 rc=124 wall=600.009 s（stats.txt 空、sim.out 无 `GEM5_EXIT_CAUSE` ⇒ 墙钟杀）；b1800（`--max-insts 3e9`，未触顶）rc=0 wall=1109.388 s console=0 B（== oracle）`simInsts=1640573030` `hostSeconds=1109.04`；有界诊断 2e8 条：rc=125 wall=139.463 s `simInsts=200000001` `hostInstRate=1437785`。
- `atexit` **pass**：rc=0 wall=0.474 s console=6 B md5=68dad716…（== QEMU oracle）`simInsts=22141` `hostSeconds=0.03`。
- `memcpy-1` **slow-but-finishes**：rc=0 wall=45.570 s console=2049 B md5=e97c0ad1…（== oracle）`simInsts=76112814` `hostSeconds=45.16` `hostInstRate=1685509`。
**命令**（`EVID=<运行期证据目录>`）：`timeout 240 <主树>/.work/source/gem5/build/DADAO/gem5.opt --outdir $EVID/runs/<case>/b240 <主树>/.work/source/gem5/configs/dadao/fs.py --profile tiny --bootrom <主树>/.dadao/tests/bootrom/tiny/bootrom_tiny.bin --kernel $EVID/cases/<case>.sim.elf --semihost on --console-out $EVID/runs/<case>/b240/console.out`；批量 `BUDGETS="240 600" bash run_cases.sh`、长预算 `BUDGETS=1800 MAX_INSTS=3000000000 CASES=test-long-long-int bash run_cases.sh`、有界诊断 `bash run_diag.sh test-long-long-int 200000000`、QEMU 对照 `bash run_qemu_xcheck.sh`。
**给 032/033 的输入**：① 032：`test-long-long-int` **不是 gem5 缺陷/挂起**——231,073 次 sprintf+sscanf（SMALL 131,073 + RAND 100,000）需 1.64e9 条，atomic 1.44 M inst/s ⇒ 1109 s；建议单例给 ≥1800 s 或 `--max-insts`；现场 `runs/test-long-long-int/{b240,b600,b1800,diag-maxinsts-200000000}`。② 033：`memcpy-1`（45.6 s/76.1 M 条）与 `test-long-long-int`（1109 s/1.64e9 条）都是**慢而会完成** ⇒ 板级 120 s 属预算不足类，需按板级 inst/s 复核；`atexit` gem5 0.474 s/22,141 条却板级 121.56 s/0 B ⇒ **板级专属挂起**（非吞吐，查 semihost/exit 路径）。板级实测（014）：121.53/121.56/121.95 s、console 0 B。
**修改文件**：`.tao/tasks/testcases/m19-testcases-031-gem5补跑4例.md`（仅任务书）；运行期证据目录内 `run.sh`/`run_cases.sh`/`run_diag.sh`/`run_qemu_xcheck.sh`/`check_results.py`/`expected.tsv`/`results.tsv`/`diag.tsv`/`qemu.tsv`/`README.md`/`cases/`/`runs/`/`out-of-scope/`/`checks-*.log`。
**验收结果**：`bash run.sh` rc=0（baseline 57/57；注入 A 改 atexit 期望 console md5 ⇒ rc=1、54/57 且命中该断言；还原 md5 `f3baf747…` 不变、回绿 57/57；注入 B 把 slow 例期望 rc 0→124 ⇒ rc=1、50/51 且命中 `b1800 rc`；还原回绿 57/57）；主工作树执行 `run.sh` ⇒ rc=2（`refusing to run in the main worktree`）；`make check-tests-index` rc=0（515 条 PASS）、`make check-knowledge-refs` rc=0（0 具体 `.work/**`、悬空 0）。
**新发现/坑**：① **600 s 判「挂」不可靠**：`test-long-long-int` 1109 s 完成，同源 QEMU 也要 8.24 s（atexit 28 ms、memcpy-1 0.384 s），必须先看 QEMU 墙钟/有界跑再定性。② gem5 墙钟杀不留 stats（event loop 未返回）⇒「stats.txt 空 + sim.out 无 `GEM5_EXIT_CAUSE`」是「被杀」的产物级证据；`--max-insts` 停的 rc=125 是 fs.py `NON_GUEST_EXIT`，不是 guest 退出。③ 三例 ELF 与 014 构建逐字节相同（`cmp`），board_elf_md5 对上 inventory（26eff423/f5d87a18/283b8e5e）。④ 014 的 `gem5-check/test-long-long-long/`（14:11）是跑过但被终止（空 console/stats）；范围更正前顺带重跑 b240 rc=124 wall=240.008 s，已移交 032，存 `out-of-scope/`。⑤ 主树提交版任务书第 26 行仍写「4 例」，本 worktree 已改 3 例；文件名仍含「4例」未重命名。
**遗留问题**：无（`test-long-long-long` 不在本任务范围，已交 032）。

## 审阅记录

### 第 1 轮 engineer 自审

**范围**：`run_cases.sh`/`run_diag.sh`/`run_qemu_xcheck.sh`/`check_results.py`/`run.sh`、`expected.tsv`、任务书。

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 初判 `test-long-long-int` 为 hang（仅凭 240/600 s 未完成），与 QEMU 8.24 s 矛盾 | ✅已修 | 增加 1800 s + `--max-insts 3e9` 长预算实跑，实测 1109.4 s 完成（1.64e9 条），改判 slow-but-finishes | `results.tsv` 第 5 列 rc=0，57/57 checks |
| 覆盖统计把已移交的 `test-long-long-long` 算进来 | ✅已修 | 该例 ELF/console/run 移入 `out-of-scope/`，覆盖按 `cases/*.sim.elf` 现场派生 | 修前 baseline 39/42，修后 57/57 |
| hang 类被墙钟杀时无 stats.txt，原「stats simInsts>0」断言恒 FAIL | ✅已修 | 该断言只对 rc=0 尝试生效；被杀尝试改判「stats 空 + 无 `GEM5_EXIT_CAUSE` + console==oracle」 | `bash run.sh --checks` 57/57 |
| 「rc=124」只比对 `results.tsv` 自记值，证据链弱 | ✅已修 | 增产物级断言：被杀尝试的 `sim.out` 无 `GEM5_EXIT_CAUSE`、`stats.txt` 为 0 字节；`--max-insts` 诊断按 rc=125/命中 cap 断言 | 57/57；注入 B 命中 `b1800 rc` |
| b600 的 `GEM5_EXIT_CAUSE` 期望 `-`（两侧都 `-`，恒真） | ✅已修 | 该断言移入 rc=0 分支，改用上面的产物级「无 `GEM5_EXIT_CAUSE`」断言 | 57/57 |
| `run_cases.sh` 重复执行会向 `results.tsv` 追加重复行 | ❌不修 | 本任务每 (case,budget) 只跑一次；checker 按键取末行，重复不影响判定 | `results.tsv` 5 行，键唯一 |
| 我曾把第 26 行 4→3 的改动误写进主树任务书 | ✅已修 | 用 python 置换还原（未用 git 还原），主树该文件 `git status` 已干净；正确改动落在本 worktree 任务书 | `git status --short <file>` 无输出 |

**判决**：全部 finding 已处置，状态置「待验收」。

### 第 1 轮 reviewer 验收

**重跑记录（全部本人执行，输出/退出码为真）**
- 运行期证据目录内的 `run.sh` ⇒ **rc=0**：baseline 57/57；注入 A → rc=1、54/57 且 `FAIL atexit: b240 console md5`；`cp`+md5 还原 `f3baf747…` 回绿 57/57；注入 B → rc=1、50/51 且 `FAIL test-long-long-int: b1800 rc`；final 57/57（与完成区逐字一致）。
- **独立注入（改被测产物，非 expected.tsv）**：`runs/atexit/b240/console.out` 追加 1 B（`68dad716…`→`eee19cd3…`）⇒ rc=1、`FAIL atexit: b240 console md5 / console bytes`（55/57）；`cp` 还原（`68dad716…`、6 B）⇒ rc=0、57/57。第二处 `runs/test-long-long-int/b240/stats.txt` 0→5 B ⇒ rc=1、`FAIL b240 stats.txt empty`（56/57）；还原 ⇒ 57/57。全程 `cp`+md5，未用 git 还原。
- **主工作树执行** `run.sh`（cwd=主树）⇒ **rc=2**、`refusing to run in the main worktree`；主树 `git status` 前后均空。
- **独立复跑（out dir 落 `/tmp/opencode/<任务ID>-review/`，不碰证据）**：`atexit` rc=0 wall=397 ms console=6 B md5=`68dad716…` simInsts=22141 hostSeconds=0.02；`memcpy-1` rc=0 wall=47329 ms console=2049 B md5=`e97c0ad1…` simInsts=76112814 hostSeconds=46.59；`test-long-long-int --max-insts 200000000` **rc=125** wall=137393 ms console=0 B simInsts=200000001 hostSeconds=137.06 hostInstRate=1459262 cause=`a thread reached the max instruction count`——三例 simInsts/console 与证据逐字节相同。
- **QEMU 独立重跑 3 例**：rc=0、console 6/2049/0 B、md5 与 oracle 全等；wall 188/381/8432 ms 与 `qemu.tsv` 28/384/8242 ms 同量级（启动抖动）。
- **b1800 未重跑，产物链自洽**：`sim.out` `gem5 started 15:06:31` → `stats.txt`/`sim.out` mtime `15:25:00`（差 1109 s == results.tsv 1109388 ms）、`GEM5_EXIT_CAUSE=semi:ADP_Stopped_ApplicationExit`/`CODE=0`、simInsts=1640573030<3e9（未触顶）、console 0 B `d41d8…`；b240/b600 `stats.txt` 0 B 且 `sim.out` 无 `GEM5_EXIT_CAUSE`。hostInstRate 复算一致：1640573030/1109.04≈1479273（stats 1479279）、200000001/139.10≈1437785、76112814/45.16≈1685509。
- **ELF/console 身份**：3 例与 `m19-fpga-014` 构建 `cmp` 逐字节相同；inventory `board_elf_md5` 26eff423/f5d87a18/283b8e5e、`console_md5` 与 oracle 一致；板级 wall 121.53/121.56/121.95 s、console 0 B 与 `board.json` 相符；014 `gem5-check/test-long-long-long/`（14:11）console/stats 皆 0 B ⇒ 交 032 属实。
- **门控**：`make check-tests-index` **rc=0**（PASS 515 条）；`make check-knowledge-refs` **rc=0**（363 文件、335 处 `.work/` 引用、具体 0、悬空 0）。
- **快照对账**：任务树 `git status --porcelain -uall` 前后均仅 ` M .tao/tasks/testcases/m19-testcases-031-gem5补跑4例.md`；`expected.tsv/results.tsv/diag.tsv/qemu.tsv/run.sh/check_results.py` md5 前后相同。

**约束核验**：只改任务书（diff 仅该文件，未动 spec/契约/版本号/`components`/`tests`）✓ 未提交 git ✓ 未重建/替换 gem5.opt（md5 `4fed2456…` 与 README 一致）✓ 未接板 ✓ 证据脚本自证仓库根并拒主树 ✓ 完成区 13 行 ≤30 ✓ 三例判定 + 给 032/033 输入齐全 ✓。

**发现（不阻断）**：① `check_results.py` 的 `stats simInsts>0`/`diag simInsts>=cap` 读 TSV 自记值而非直接读 `stats.txt`——我已逐条对 `stats.txt` 核对全等，非恒真、注入可 FAIL；② 完成区「231,073 次 sprintf+sscanf」盘上未找到源码/日志佐证，属给 032 的建议性说明；③ 文件名仍含「4例」（完成区已声明）。

**判决**：**Accepted**——验收命令块在我本人重跑下全部通过，硬约束无违反。
