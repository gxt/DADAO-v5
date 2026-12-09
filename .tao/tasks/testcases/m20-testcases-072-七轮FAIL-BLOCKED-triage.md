# m20-testcases-072: 第七轮剩余 FAIL/BLOCKED triage（test-stat、picolibc link error、gem5 libc 4 项）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-070`（向量）、`m20-gem5-025/026`（引擎修复）
**可并行分片**：是（按问题）
**预估**：3–4 h
**档位**：中改
**状态**：待开始
**执行环境**：本地（必要时节点）

## 背景（第七轮 longrace，2026-12-08-22 报告）

全 3637 条中：PASS 3347 / FAIL 2 / TIMEOUT 30 / BLOCKED 44 / EXCLUDED 134 / NA 76 / KNOWN-FAIL 4。
TIMEOUT 已分别处理（19 条 chipyard picolibc 移 marathon；14 条 gem5 长尾补 `CASE_EXCLUDE`）。本任务处理剩下的 FAIL 与 BLOCKED：

1. **FAIL 2 条**：`picolibc test-stat`，出现在 `qemu-system`（13.3 s）与 `chipyard`（57.7 s）；两端失败日志都只有 `fopen w: f != NULL`。第六轮同例 qemu-system 曾 PASS（24 s），需查是 tiny profile 的可写文件系统/工作目录口径变化，还是 driver 的 input-fingerprint 缓存复用了旧失败。
2. **BLOCKED picolibc link error（20 条）**：qemu-system 7（`test-abort-failure`、`test-atan2`、`test-ceil`、`test-cexp`、`test-math-funcs`、`test-pow`、`test-remainder`）；chipyard 13（`semihost-gettimeofday`、`semihost-times`、`test-abort-failure`、`test-atan2`、`test-cpow`、`test-fma`、`test-hypot`、`test-long-double`、`test-long-long-long`、`test-math-errhandling`、`test-pow`、`test-remainder`、`test-remquo-quo`）；reason 统一为 `link error (unclassified)`。
3. **BLOCKED gem5 libc 4 条 × 2 引擎**：`api/main`、`functional/sem_open`、`regression/flockfile-list`、`regression/sem_close-unmap`。注意 `api/main` 的 case JSON 显示 `counts.pass=1`，与长跑判 BLOCKED 不一致，需查是 timeout（driver 3600 s）还是 oracle 通道判定。
4. **BLOCKED llvm-ts（gem5 4+6、qemu-user 5）**：`lemon`、`distray`、`bison`、`adpcm`、`SimpleMOC`、`mafft` 等，多数应已有 `GEM5_ONLY_FAIL`/输出顺序依据——逐条核对「是否已声明、依据是否仍成立」，不要重复立据。

## 范围

1. 对 1–2 逐条定位：`link error (unclassified)` 的具体链接错误（从运行期证据目录的 driver log 取不截断的 stderr）；判断是 **tiny profile 能力缺口**（如 long double/semihosting 时钟/数学函数缺失）还是工具链/资产 bug；
2. 能修则修（驱动/资产/链接参数）；不能修则**落声明**：picolibc 用 `excluded`（带 reason）或 LLVM 的 `GEM5_ONLY_FAIL` 表，禁止「blocked 但无依据」；
3. `test-stat`：给出可复现的最小命令；若确属 tiny 无可写 FS，按结构不适用声明（reason 写清 `fopen w` 失败），并在 qemu/gem5/chipyard 上复验声明生效（不再出现 FAIL）；
4. gem5 libc 4 条：给出每条真实阻断原因（timeout? oracle?），能修就修，修不了就按既有 known-fail 机制声明并附依据；
5. 第 4 项只做**核对与必要修正**，不新造机制。

## 验收

- 重跑上述用例（逐 case 命令，不要整成员）：`test-stat` 不再 FAIL（PASS 或带理由 EXCLUDED）；20 条 picolibc 不再 `link error (unclassified)`（修好或带理由声明）；gem5 libc 4 条有明确 classification；
- 每类给「修了什么/为什么不能修」与证据（driver log 原始片段、命令、rc）；
- 证据脚本（运行期证据目录内 `run.sh`）正例 PASS + 注入（改坏声明/期望 ⇒ 断言红）FAIL + `cp`+md5 还原回绿；
- 相关门控：`make validate-vectors`、`check-tests-index`、`check-inst-headers`（若动 `.S`）、`check-knowledge-refs` 全 rc=0。

## 约束

不改 `spec/`、契约、版本号；不改引擎实现（引擎问题另立 gem5/qemu 任务，本任务最多给最小复现）；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
