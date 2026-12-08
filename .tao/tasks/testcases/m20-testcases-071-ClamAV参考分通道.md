# m20-testcases-071: ClamAV 参考 per-channel split 不完整（LibClamAV 警告落在 stdout）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-gem5-026`（合入后派；参考物变更与用它的验收必须串行）
**可并行分片**：否
**预估**：1.5–2.5 h
**档位**：中改
**状态**：待验收
**执行环境**：本地

## 背景

`llvm-ts MultiSource/Applications/ClamAV` 在 qemu-user 与 gem5-SE **都判 BLOCKED**：真实的 6 行 `LibClamAV Warning:` 写在 **stderr**，但参考 `tests/tset/llvm-ts/refs/MultiSource_Applications_ClamAV.ref.stdout` 把它们算进 **stdout**（`ref.stderr` 为 0 字节）。

`tests/ee-user/gem5se_ref_split_user.py --check` 目前 PASS（158 例在同步），说明**分通道规则本身漏掉了这类警告的来源**（ClamAV 的 `cli_warnmsg` 走 libclamav 源码，未被 pattern 检出），不是文件没生成。

## 范围

1. 定位 `LibClamAV Warning:` 的写出路径（libclamav 的 `cli_warnmsg`/`fprintf(stderr,…)`），让 `gem5se_ref_split_user.py` 的 stderr pattern 派生覆盖它（扫描范围/宏解析两者之一）；
2. `--write` 重生成参考，**只允许 ClamAV 的 stdout/stderr 归属变化**；其它 158 例字节不得变（逐文件 hash 对比，变了必须解释）；
3. 不改变「单一上游参考 + 确定性切分」的独立 oracle 原则；不得拿 gem5/qemu 的实测输出去「对齐」参考（那是同源自比）；
4. `--check` 仍 PASS；`ref_split` 的 partition 断言（stdout+stderr 行数 == 原参考行数）仍成立。

## 验收

- `ClamAV` 在 **qemu-user 与 gem5-SE** 均 PASS（stdout/stderr 逐字节对参考）；
- 其它 158 例参考文件 hash 与改动前**逐字节相同**（除 ClamAV 两份）；
- 抽 3 例受 ClamAV 改动影响的近邻（同样是 libclamav 或同目录）实跑两引擎 PASS；
- 注入：把某条警告重新算回 stdout ⇒ ClamAV 重新 BLOCKED（证明断言可达），还原回绿；
- 证据脚本（运行期证据目录内 `run.sh`）正例 PASS + 注入 FAIL；`make check` 相关门控 rc=0。

## 约束

不改 `spec/`、契约、版本号；不改驱动判定逻辑（只改参考派生工具与参考数据）；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

## 完成区

**测试结果**：`ref_split --check` PASS（158 例同步；1 例声明不可拆、52 例哈希型）；ClamAV 在 qemu-user 与 gem5-SE 均 **PASS**（stdout 37697 B / stderr 368 B，两通道逐字节，sha256 与参考一致）；近邻 Burg/spiff/treecc 两引擎 6/6 PASS；参考哈希比对：除 ClamAV 两份 `ref.*` 外 314 个文件逐个与分叉点一致（`ls-tree` blob vs `hash-object`，0 变更），`index.tsv` 仅 ClamAV 行变化（`reference_sha256` 不变）。

**修改文件**：`tests/ee-user/gem5se_ref_split_user.py`（新增 printf 包装器/stderr 前缀汇的源码派生，接入 `stderr_formats`）；`tests/tset/llvm-ts/refs/MultiSource_Applications_ClamAV.ref.stdout`、`…ref.stderr`；`tests/tset/llvm-ts/refs/index.tsv`（仅 ClamAV 行）。

**验收结果**：运行期证据目录内 `run.sh` 一键复跑：`run.sh: ALL CHECKS PASS`（rc=0）——正例含 `ref_split --check`、警告归属/行数分区、314 文件 hash 不变、ClamAV 两引擎逐字节、近邻两引擎；注入段把 6 行警告重新算回 stdout（stderr 置空、index 同步）⇒ 驱动 `blocked=1`、reason 含 `empty stderr channel`（rc=1），`cp` 备份 + md5 还原后 `--check` 与 qemu 复跑回绿。`make check-tests-index`、`make check-knowledge-refs` rc=0。

**新发现/坑**：① 警告来源是 `libclamav_others.c` 的 `MSGCODE`/`cli_warnmsg`（`vsnprintf` 组装缓冲 + `fputs(buff, stderr)` + 字面前缀），旧规则只认 `fprintf(stderr,…)`/字面 `fputs`，故整类漏检；② gem5.opt 必须含 `m20-gem5-026` 的 `fsync(82)`：未重建的旧二进制报 `syscall 82 not implemented` ⇒ ClamAV blocked，重建后两引擎逐字节一致；③ 同目录 `aha`、`viterbi` 在 gem5-SE 900–1800 s 内超时（与本次改动无关，SE 性能），近邻改选 Burg/spiff/treecc。

**遗留问题**：无（实现与验收项全部闭合）。`make check` 的环境红（与本任务改动无关、未处置）：`check-patch-tree` 在主工作树同样 2 problem（共享 gem5 源树在途写入）、`check-temp-dirs`/`check-private-dirs` 指向他任务的陈旧目录、`check-milestones-fresh` 仅剩 `m20-gem5-027` 的状态值 `待开始（实现中）` 不合法。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `gem5se_ref_split_user.py` 新增的 `_balanced_brace`/`_function_bodies`/`_function_macros`/`_assembled_stderr_write`/`_stderr_prefix_sinks` 与 `stderr_formats` 接入：

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 包装器识别过宽（任何 `fputs(非字面, stderr)` 都认） | ✅已修 | 要求宏体同时含 `vsnprintf`、写入非字面缓冲、`va_start` 的格式参数 == sink 首参 | ClamAV 只派生出 `cli_warnmsg`/`cli_errmsg` 两个 sink（现场打印） |
| F2 原型/定义声明被当作调用 | ✅已修 | 解析失败且首 token 是类型词（`const/void/…`）时静默跳过 | opaque 计数维持 15，无新增噪声项 |
| F3 派生顺序不确定会导致 `--write` 抖动 | ✅已修 | 依赖 `_include_closure` 的排序文件序 + dict 插入序，模式按长度稳定排序 | 连跑两次 `--write`，317 个参考文件 sha256 全同 |
| F4 新规则可能误伤其它 157 例 | ✅已修 | 仅在“宏组装 + 前缀汇”形状成立时新增模式 | 314 文件 hash 0 变化、index 仅 ClamAV 行 |
| F5 注入用旧参考需绕开 `git checkout` 禁令 | ✅已修 | 坏参考由上游文档现场重建（body 全归 stdout、stderr 空），index 同步 | 注入 ⇒ blocked；`cp`+md5 还原回绿 |

判决：全部 finding 已修，任务置「待验收」。

### 第 1 轮 reviewer 验收（2026-12-08，中改 ≤35 min）

**重跑（本人执行，非采信完成区）**
- 主树拒绝运行：在主工作树执行运行期证据目录内的 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`，rc=2。
- 全量重跑（worktree，22:27–22:44）：`run.sh: ALL CHECKS PASS` rc=0 —— 含本人 gem5-SE ClamAV 实跑（`m20-testcases-071-run-gem5.json` mtime 22:37:03，pass=1/blocked=0/fail=0，stdout 3374aaf1…/stderr 044ef1d2… 与参考一致）、qemu 同 PASS（22:28:05）、注入→blocked→`cp`+md5 还原→`--check`/qemu 回绿、近邻 6/6、`check-tests-index`+`check-knowledge-refs` 段 PASS。
- 第 1 次全量重跑（22:16–22:24）`run.sh: FAIL`：仅 `FAIL driver gem5-SE (ClamAV) (rc=75)`，根因=**环境红**（`writer-guard: REFUSED … pid=937421 … build-gem5`，他会话在建 gem5），非交付物缺陷；已重试 第1/3 次即绿。

**规则核验（第 1 条）**：`gem5se_ref_split_user.py` 内 `grep qemu|gem5|json|subprocess` 0 命中；新增 `_stderr_prefix_sinks` 只吃 include closure 的源码文本；`EXTRA_STDERR_FORMATS` 无 ClamAV 硬编码。运行期 spy 实测 sinks = `[('cli_warnmsg','LibClamAV Warning: '), ('cli_errmsg','LibClamAV Error: ')]`（193 个源文件），**仅 2 个**；`va_start` 格式参 == sink 首参、缓冲非字面才成立。

**只改 ClamAV（第 2 条，本人独立算）**：`git ls-tree -r fb16130f6 -- refs` 317 文件，剔 ClamAV×2+index 后逐个 `hash-object` vs blob ⇒ `compared=314 changed=0 missing=0`，`comm` 无新增文件；`index.tsv` diff 仅 ClamAV 行（`<`/`>` 各 1），case 列完全一致；ClamAV 行 `reference_sha256` 不变，stdout 37697 B / stderr 368 B 的 sha256、size、`2924+6` 与文件实测一致（2924+6=2930=body 行数）。

**注入（第 4 条，本人独立构造，非脚本内置段）**：自行把上游 body 38065 B 全写 stdout、stderr 置空、index 同步（注入态 index md5 `b7ac2bd3` == 分叉点 index，即复现修复前状态）⇒ `ref_split --check` rc=1、partition FAIL、`driver qemu-user` rc=1；json（mtime 22:26:07）`blocked=1`，reason 含 `empty stderr channel`。SIGTERM 未触发 trap 还原 ⇒ 我用 `cp` + `md5sum -c` 还原，3 文件回到交付态 md5（932cb49c/9d945511/bfa43556），`git status` 与注入前快照逐行相同。

**主树污染（第 6 条）**：开工时主树 `git status -uall` 6 行，逐个 diff 确认全为他会话 M23 立册（README/MEMORY/discussing/Makefile/README + `milestones-m23.md`），**任务相关 0 行**；主树任务书 md5 `0ebefdac…` == `git show HEAD:` 同值；主树 `tests/`、`refs/` 各 0 行。22:28 起主树 0 行（他会话已提交 71e3f0bc2/ed5fdc9f7/d980c1f5d/011079b7d）。

**范围（第 7 条）**：`git diff --name-only` = 5 个文件（任务书、splitter、ClamAV 两份 ref、index），无 `spec/`、契约、版本号；`run_llvm_ts_user.py` 驱动判定逻辑未改。

**findings**：F1 环境红 writer-guard（上，已重试）；F2 非阻断——gem5 驱动被拒时 byte-exact 步读到上一次 json（mtime 22:00:45）仍打 PASS，但 `record "driver gem5-SE"` 已 FAIL 兜底、整体无假绿，建议给该步加 json 新鲜度断言；F3 ISS-m20-161 核验：注入段与默认段共享 case 构建目录（`--work-dir` 下的 `<mode>/<slug>`），但**每次 invocation 独占 run 目录**（`create_run_dir` 契约「Two runs must never share a directory」，实测相邻各次的 UTC 时间戳目录互不相同）、每次重建、run.sh 不跨段读取该目录 ⇒ 判不复用 phase 目录，事实列出供 architect 复核。

**判决：Accepted**（验收命令块本人重跑全绿、7 条约束逐条核过；F1 环境、F2/F3 非阻断，交 architect 终审）。
