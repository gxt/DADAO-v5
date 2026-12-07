# m19-fpga-037: fread-fwrite 预算递进测试（1800 s → 3600 s）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-fpga-033`（13 例分类）、`m19-chipyard-036`（新 bitstream）
**可并行分片**：否（板级单通道）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无

## 背景（用户 2026-12-05 裁定）

`test-fread-fwrite` 在 600/900 s 下均未完成，但 console 45 B == oracle 头行、文件在推进，判「semihost 文件 I/O 慢」而非挂死。用户要求：**先跑 1800 s；若仍在推进，再翻倍到 3600 s** 测一次，据此定性。

## 目标

1. 用 036 的 bitstream（md5 `bdbf49413acb974a3285d8d699089575`）与 host，单例 `test-fread-fwrite`，预算 **1800 s** 跑一次；记录 rc、wall、console（应为 45 B，md5 对齐 oracle 头行）、文件 mtime/大小推进、tohost/fromhost 状态。
2. 若 1800 s 仍未结束且文件/console 仍在推进 ⇒ 预算翻倍 **3600 s** 再跑一次；同样记录。
3. 若在 3600 s 内完成 ⇒ 记 PASS（备注实际墙钟）；若仍不完成但确认推进 ⇒ 记 `SLOW >3600 s` 并给每 60 s 的进度采样。
4. 结论写回任务书（含是否建议缩 `repeat` 变体），状态置「待验收」。

## 验收（逐条贴真实 rc/输出）

1. 1800 s（必要时 3600 s）单例结果：rc/wall/console md5/文件进度/tohost 状态。
2. 证据脚本固定「运行期证据目录内的 `run.sh`」，主树执行 rc=2；**可达 FAIL**：把 console 期望翻 1 字节 ⇒ 红，还原回绿。
3. 不改源码/spec/版本号；不提交 git；不上下电、`--max-reburn 3`；完成区 ≤30 行。

## 约束

独立 `git worktree`；板级单通道；证据与临时件放任务目录；禁 `git checkout/restore/stash` 还原、`git add -A`、`pkill -f`。

## 完成区

**测试结果**：`board_app_run --list`（036 bit `bdbf49…`、035 host、033 同源 case；单例；`--max-reburn 3`；无上下电）：
- **1800 s**：runner rc=1/TIMEOUT、wall **1819.9 s**、attempts=2、console **45 B / md5 `a8b5ffee`** == oracle 头行；test file 2048 B（30 采样：28×2048、1×2046、1×512 写中），mtime 01:11:57→01:41:00；syscr 1,170→84,062、syscw 1,926→153,589；**test_basic 84/84 全跑完**（内容反解见 gen 83 @01:36:44），其后 ~286 s 在 repeat 循环；杀死后 VERSION=1、MAILBOX=`dada…`、EXIT_BLOCK=0、tohost=`ff00ffffff000140`（在途）、fromhost=0。
- **3600 s**：**PASS**、runner rc=0、guest exit=0、wall **3469.5 s**（预算 3600，余 **130 s / 3.6%**）、attempts=2、console 45 B / md5 `a8b5ffee`；test_basic 84/84 @02:07:56（~1513 s，占 44%），repeat **10000 代 ~1935 s ≈ 5.2 gen/s**（占 56%）；syscr 882→159,851、syscw 1,410→276,465；EXIT_BLOCK reason **0x20026**（ADP_Stopped_ApplicationExit）code=0，`test-fread-fwrite.txt` 由 guest 删除。
**分类**：**PASS**（实际墙钟 3469.5 s）。1800 s 档为「未完成但持续推进」（console/文件内容代/syscw 均前进，非 hang），据此翻倍 3600 s 后完成。
**repeat 结论**：**3600 s 预算下不必缩 repeat**（10000 已过，余量仅 130 s，偏紧）；若要把预算压到 1800 s 或留安全余量，建议 **repeat ≤ 1000–1500**（test_basic 固定 ~1513 s + mixed ~5.2 gen/s）。
**修改文件**：仅本任务书；运行期证据目录（`run.sh`/`verify.py`/`phase_probe.py`/`mixed_gen.py`/`sampler*.sh`/`cases`/`run{1800,3600}.*`/`progress{,2,3,4,5}-*`/`state1800`/`phase*`/`board*`/`classification.txt`）。未改源码/spec/契约/bitstream，未提交 git。
**验收结果**：运行期证据目录 `run.sh` **rc=0**（verify 47 checks + 5 相注入）；主工作树执行 **rc=2**；4 相注入（console 期望翻 1 字节 / 冻结进度 / 改 provenance md5 / 改 verdict）各 rc=1、baseline 回绿；证据 md5 注入前后一致。
**新发现/坑**：① `board_app_run` 超时返回 **rc=1**（不是远端 `timeout` 的 124，124 只在 host 内部）；② 两次运行首烧均遇 `no openable hw_target`、第 2 次成功（attempts=2 ≤3）；③ test_basic 每轮文件 = `test_value(off,gen)`，md5 可反解 gen（84 轮）；④ console（45 B）与文件大小（2048 B）恒定，判推进必须看内容代/mtime/syscw；⑤ 板级 semihost 受 USB-UART 往返限制（~85 syscw/s），test_basic ~1513 s 是固定底；⑥ mixed 代计数用 mod-256 众数展开会偏高 ~10%（基址/滞后），只用其 **速率**。
**遗留问题**：`ISS-m19-006` 保持 open（fread 已 PASS 但需按新预算口径回填）；是否需要 repeat 缩减变体由后续任务/用户决定。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-06）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 只看 console/文件大小判推进不可靠（两者恒定） | ✅已修 | 加 gen 内容反解 + 15/20 s md5、内容采样 + syscw 增速三路证据 | 1800：gen 22→83、syscw +151,663；3600：gen 5→83、syscw +275,055 |
| verify 初稿按 124 断言超时，而 runner rc 实为 1 | ✅已修 | 断言 runner rc=1；PASS 分支按 rc=0/exit=0 | verify 1800/3600 段全 PASS |
| mixed 阶段无单一 gen，朴素 decode 会误报小 gen | ✅已修 | 单代需 ≥68% 覆盖；mixed 用 residue 众数单调展开，仅取速率 | phase1800 mode 25%；mixed3600 rate_median 5.25 gen/s |
| 20 s 采样含 test_basic 中段样本，混入 mixed 计数 | ✅已修 | 以最后一个 fill 样本（gen 83）为锚，只计其后样本 | mixed 样本 96（窗口 1901 s） |
| 主树 `.work` 软链会让脚本按 $0 推根而误判 | ✅已修 | run.sh 先按 cwd `git rev-parse`，再定 EV | 任务树 rc=0 / 主树 rc=2 |
| 注入阶段共用目录会覆盖现场 | ✅已修 | 每相独立 `.inject/<phase>/`，md5 前后对账 | selftest 5/5、证据 md5 不变 |

### 第 1 轮 reviewer 验收（2026-12-06）

**重跑记录**（本人执行，未复跑 3469 s 板上运行）
- 仓库根执行「运行期证据目录内的 `run.sh`」→ **rc=0**；`verify: PASS (0 failure(s), 47 checks)`；注入段 `console-flip / four faults / baseline green / evidence unchanged` 四项均 PASS。
- 同命令在主工作树执行 → **rc=2**，输出 `run.sh: refusing to run in the main worktree`。
- **独立注入**（非 engineer 自检）：翻转证据目录内 `run3600-console.bin` 首字节（md5 `a8b5ffee…`→`3d0ab7eb…`）后重跑同一脚本 → **rc=1**，`[FAIL] 3600s console == 45 B header`、`verify: FAIL (1 failure(s), 47 checks)`、`run.sh: rc=1`；`cp` 备份还原 + md5 对账 `RESTORE OK` → 重跑 **rc=0**；证据目录 39 个非日志文件 md5 与注入前快照**逐行相同**（`diff` 空）。
- 门控：`make check-tests-index` **rc=0**（PASS 515 条）；`make check-knowledge-refs` **rc=0**（悬空 0、具体 `.work/**` 引用 0）；`make check-milestones-fresh` 任务树 **rc=1**，唯一 VIOLATION 指 `m20-infra-043` —— 该行由**另一会话** 01:37 派单、其台账更正在 master（d9dbeff11）而本分支基线在前，`git worktree list` 全仓可见；同命令主树 **rc=0 PASS**、`--file` 单跑 m19 册 **rc=0** ⇒ 非本任务引起，**合并前 rebase 即消**（记 finding，不阻断）。

**事实核验**（本人重算）
- 1800 s：runner rc=1/TIMEOUT、wall **1819.9 s**、console 45 B md5 `a8b5ffee…` == oracle 头行；采样 syscr 1,170→84,062、syscw 1,926→153,589、28×2048 + 1×2046 + 1×512、mtime 01:11:57→01:41:00；dense 采样 max_gen=83 ⇒ **84/84 @01:36:44（起算 ~1514 s）**；寄存器 tohost `ff00ffffff000140` 在途、EXIT_BLOCK=0、fromhost=0 ⇒ 非 hang。
- 3600 s：**PASS**、guest exit=0、wall **3469.48 s**（余 **130.5 s / 3.6%**）、console 同 md5；max_gen=83 @02:07:56；末两次采样 `file=[none none]` ⇒ 测试文件由 guest 删除；EXIT reason `0000000000020026…0000000000000000`（0x20026 / code 0）；repeat 窗口 02:07:56→02:40:07 ≈ **1931 s**（完成区写 ~1935 s，差 4 s，文档级可接受）。
- bitstream / host / case / oracle 四个 md5 实测与 provenance 逐个一致；`attempts=2 ≤3`、无上下电。

**约束核验**：`git status` 仅一项 = 本任务书（状态 待验收 + 完成区 + 自审表），分支无新提交；源码/spec/契约/bitstream 未动；完成区 9 行（≤30）；证据与临时件均在运行期证据目录与临时目录；注入用独立 `<相>/` 子目录；未用 `checkout/restore/stash` 还原。

**判决：Accepted**。附 finding：`check-milestones-fresh` 在本任务树红系并发基线（见上），请 architect 合并前 rebase 到 master 后复跑。
