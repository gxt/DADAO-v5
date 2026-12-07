# m20-infra-060: 报告一致性（qemu-user libc 墙钟全 0 + embench case id 跨引擎不一致）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待验收
**执行环境**：本地

## 背景（第六轮数据缺陷，2026-12-07）

1. **`user:qemu-user:libc-test` 337 行的 `wall_s` 全是 0.0**：其余引擎（gem5 libc）有正常墙钟。导致「qemu 对照时间」不可用（例：4 个 gem5 pthread 超时例在 qemu 上标 PASS 但 wall=0）。
2. **embench 的 case id 跨引擎不一致**：chipyard 侧同时出现 `crc32` 与 `embench/aha-mont64-O2` 两种形态，qemu 侧同样混用；跨引擎对账只能模糊匹配（本次 triage 就因此先丢了 8 条）。

## 范围

1. 修 qemu-user libc 驱动的单例墙钟上报（`cases.tsv` 的 `wall_s` 必须反映真实执行时间）；
2. embench（tiny 与 user）的 case id 统一为**同一形态**（建议 `embench/<bench>-<opt>`），且 `--list-cases`、`--only/--filter`、`cases.tsv` 三者一致；
3. 加断言：同一 suite 在 qemu 与 gem5 两引擎下的 case id 集合必须相同（不等即 FAIL）。

## 验收

1. qemu-user libc 抽 5 例（含 4 个 pthread）⇒ `cases.tsv` 里 `wall_s > 0` 且与驱动日志一致；
2. embench 两侧 case id 形态一致（给出集合对比）；跨引擎 id 集合断言可失败（注入一个改名 ⇒ 红）；
3. `check-tests-index` 等静态门控与 self-test 全绿；
4. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL。

## 约束

不改测试语义/期望；不改 `spec/`、契约、版本号；不提交 git。

## 完成区

**测试结果**：证据脚本（运行期证据目录内的 `run.sh`）ALL PASS（正例 + 注入）。qemu-user libc 抽 5 例（4 pthread）`run_seconds` 全 >0：basename 0.007 / pthread_mutex 0.122 / pthread_cond 0.026 / pthread_once-deadlock 0.025 / pthread_cancel 0.018；驱动日志 `wall=`、JSON、`longrace.collect_cases`（cases.tsv）三者逐例相等。tiny/user `--list-cases` 各 19 条、集合完全相同、全为 `embench/<bench>-<opt>`；`--filter '^embench/crc32-O2$'`、tiny `--only embench/crc32-O2` 均只跑该例，artifact/`l3_run` worker/`longrace` cases.tsv 三处 id 一致。断言注入（gem5 侧改名 `-O2`→`-O3`、裸 `crc32`）⇒ FAIL。self-test：check_longrace_report 16/16、longrace 46/46、longrace_sched 130/130、check-tests-index gate+self-test PASS；check-dirs/check-root-entries PASS。
**修改文件**：`tests/ee-user/run_libc_test_user.py`、`tests/ee-user/run_embench_user.py`、`tests/ee-tiny/run_embench_tiny.py`、`tools/testcases/lib/case_ids.py`（新）、`tools/testcases/{longrace,longrace_sched,longrace_matrix,l3_run,check_longrace_report}.py`。
**验收结果**：旧报告 `2026-12-07-15` 实测 qemu-user libc 337/337 `wall_s=0`（gem5 同 suite 仅 1/337 为 0）；新断言在该旧报告上统计 46 个非规范 embench id（门控消息按前 8 个截断展示，如 `crc32`、`aha-mont64(-O2)`），对新格式正例 PASS、改名/裸名 FAIL。`run.sh` 末尾 rc=0，`run/` 下留 libc5.{json,log}、ids-{tiny,user}.txt、emb-{user,tiny}.json、src-md5.{before,after}。
**新发现/坑**：① 同一缺陷在 user embench qemu 路径也存在（`seconds` 从不赋值），已一并按 `monotonic()` 实测修复，embench cases wall 由 0.0→0.021；② 消费者原来二次拼 id（`<bench>(-<opt>)`），根因是 driver JSON 无 id，现 driver 一律产出 `case_id`、消费者不再改拼；③ longrace_sched 旧 `<bench>/<opt>` 解析改为 canonical 解析并替换已有 `--opt`；④ 旧报告 id 与新 id 不同，`_case_history` 跨轮估算首轮会 miss（只影响估算、不影响判定）；⑤ tiny qemu-system embench `seconds` 仍为 None（该引擎未计时，不在本次 libc/id 范围）。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| `_case_command` 只追加 `--opt`，tiny base 已有 `--opt O2` 时会重复且不替换 | ✅已修 | 命中即按 anchor 替换已有 `--opt` | 自测 130/130；`tbench.count("--opt")==1` |
| 首轮 longrace_sched 自测 129/130：断言假定 `--opt` 紧跟 `--only` | ✅已修 | 改为分别断言 `--only crc32`/`--opt O2`/无 `--opt O0` | 129→130 全绿 |
| `check_longrace_report` 并行编辑误把 `if rep.rows:` 并进注释行 | ✅已修 | 恢复独立 `if`（行为回到「无 manifest 行则跳过覆盖判定」） | self-test 16/16 |
| 证据脚本 `cmd | sort` 后 `$?` 取的是 sort 的退出码 | ✅已修 | 改用 `${PIPESTATUS[0]}` | run.sh ALL PASS |
| 旧报告 `_case_history` 键与新 id 不同 | ❌不修 | 仅影响跨轮墙钟估算（首轮回退默认预算），不影响判定与报告一致性 | 1049 既有设计：历史仅用于估算 |
| 断言只比 qemu/gem5 是否覆盖 chipyard 侧的裸 id | ⏸延后 | 另加「embench id 必须 canonical」独立断言，旧报告实测点名 46 条 | 旧报告 `--date 2026-12-07-15` 红行 |

### 第 1 轮 reviewer 验收（2026-12-07 20:41；独立 detached 复核树，9 个改动文件 md5 与分支逐一相同）

**重跑（本人执行，输出/退出码为实测）**
- 仓库根执行运行期证据目录内的 `run.sh` → `m20-infra-060 evidence: ALL PASS`，rc=0；libc 5 例 json/log/cases.tsv 三处一致且 >0：0.007 / 0.117 / 0.025 / 0.018 / 0.017（完成区 0.122/0.026/0.025/0.018 系另一次实测，墙钟逐次有差异；判据「>0 且三处相等」成立）
- 同一脚本在主工作树执行 → `run.sh: refusing to run in the main worktree`，rc=2
- self-test：`check_longrace_report` PASS(16/16)、`longrace` PASS(46/46)、`longrace_sched` PASS(130/130)，均 rc=0
- `make check-tests-index` PASS（515 条）rc=0；`make check-dirs` rc=0；`make check-root-entries` rc=0
- embench id：tiny/user `--list-cases --opt O2` 各 19 行、`diff` 为空、19/19 匹配 `^embench/.+-[A-Za-z0-9_.]+$`；`--only embench/crc32-O2`、`--filter '^embench/crc32-O2$'` 各只回该 1 条 rc=0（裸 `crc32` 亦可选）；`--only embench/crc32-O3` → rc=2 fail-closed
- 旧报告 `2026-12-07-15`：本人独立统计 embench 唯一 id 65 个、非规范 46 个（与完成区 46 一致；门控消息按 `bad[:8]` 只列前 8 个，完成区「点名 46」措辞偏强，文档级）

**注入 → FAIL → 还原 → 回绿（各 1 次；`cp`+md5，只改报告副本，原件未动）**
- 集合断言：副本中把 gem5-se-atomic 的 `crc32(-O2)` 改成 `crc32(-O3)` → `FAIL — user:embench qemu/gem5 case id 集合不一致：gem5-se-atomic 缺 ['crc32(-O2)']，多 ['crc32(-O3)'] (qemu N=38, gem5-se-atomic N=38)`；还原后输出与基线 `diff` 为空、md5 复原
- canonical 断言：副本 id 规范化后基线静默（`embench case ids canonical (N=38)`），注入裸 `crc32` → `FAIL — cases.tsv 有非规范 embench case id（应为 embench/<bench>-<opt>）：crc32`；还原后与基线 `diff` 为空

**约束核验**
- `git diff --stat` = 9 文件 + 新 `tools/testcases/lib/case_ids.py`，与完成区「修改文件」一致；无 `spec/`、`.tao/contracts/`、版本号改动
- 无夹带：`l3_run`/`longrace` 新旧 collector 在 libc/ansibench/llvm/picolibc 产物上输出逐字段相同（唯一差异是 embench id 由 `crc32-O2(-O2)` 修成 `crc32-O2`）；`run_gem5_se_case` 的 `case.seconds = res["seconds"]` 未被 diff 触及，gem5 分支行为不变（仅日志行补 `wall=`，无消费者解析该行）
- `longrace_sched._case_command` 只改 embench 分支的 id 解析与 `--opt` 替换（幂等、单 `--opt`），调度输入来自现场 `--list-cases` 而非旧报告 id；自测 130/130
- 遗留：tiny qemu-system embench `seconds=None` 确为既有（旧报告 shard 内同为 null、HEAD 驱动同码），已记完成区⑤，不计本任务缺陷
- 主树 `git status --porcelain -uall` = 0 行（验收前后各一次）

**判决：Needs Revision（单点阻断）**
- `make check-knowledge-refs` → **rc=2**（主树基线 rc=0）：完成区第 36 行把证据脚本写成具体 `.work/**` 路径（非 `<>`/`*`/`$` 占位形），被 ISS-352 判「具体 `.work/**` 引用不可复现」。
- 修法：该处改为「运行期证据目录内的 `run.sh`」（或 `.work/evidence/<任务ID>/run.sh` 占位形），在任务工作树重跑 `make check-knowledge-refs` 须 rc=0；其余各项已全绿，改完即可 Accepted。

### 第 2 轮 reviewer 复验（2026-12-07 20:43；只验阻断项，其余沿用第 1 轮结论）

- `make check-knowledge-refs`（任务工作树）→ `结果: PASS (0 具体 `.work/**` 引用; 0 悬空小节级互指 …)`，**rc=0**（第 1 轮同命令 rc=2）
- 完成区（第 35–41 行）自查：无具体 `.work/**`、`/tmp`、`~/`、`/home/`、`/mnt/`；第 36 行已改「运行期证据目录内的 `run.sh`」，第 40 行已改「统计 46 个（门控消息按前 8 个截断展示）」
- 9 个代码文件 md5 与第 1 轮逐一相同（零改动）；分支 `git status --porcelain -uall` = 10 项，与第 1 轮原 10 项完全一致（无新增/无删除）
- 主树 `git status --porcelain -uall` = 0 行（验收前后各一次）
- **判决：Accepted**
