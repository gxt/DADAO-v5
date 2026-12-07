# m20-infra-054: longrace 运行时正确性（孤儿模拟器 / arch 模式 / --jobs / 节点源树）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-053`
**可并行分片**：否
**预估**：3–5 h
**档位**：大改
**状态**：待开始
**执行环境**：本地 + 节点

## 背景（第四轮 2026-12-07 03:54–07:09，3655 例，PASS 3018/82.5%）

四个独立问题，都有盘上证据：

1. **超时后模拟器变孤儿**：worker 用 `start_new_session=True` 起 driver，模拟器又在自己的 session（`tests/shared/signature.py` 注释：setsid）。case 超时只 `killpg` driver 组 ⇒ **模拟器存活**。2026-12-07 07:45 在 ics150 复现：杀 8 个 driver 后留下 **8 个 qemu 秒级 100% CPU**；`server208` 上还留着 run 4 的 1 个孤儿（load 5.48）。
2. **arch 逐 case `--mode` 写死**：`run_arch: ERROR: --case arch-pmem-002 不允许 --mode hmon`（成员 base 固定 mode，用例要求别的模式）⇒ 21 例 `载体 rc=-2`。
3. **`--jobs` 对单 case 无用且有过度订阅**：实测 libc `basename` jobs=48 30.58 s vs jobs=1 27.20 s；embench `aha-mont64` jobs=8 30.60 s vs jobs=1 28.84 s。而 20 worker × jobs=48 = 960 并发对 40 核。
4. **节点缺 LTP/kselftest 源树**：`run_suite: SETUP ERROR: .work/source/ltp is not the LTP tree — run 'make fetch' first` ⇒ ltp 94 + kselftest 10 全红（环境，不是测试失败）。

## 范围

1. **杀整棵进程树**：case 超时/判死时，除 driver 进程组外，按 session/进程树清理模拟器；清理后做「遗留子进程校验」，残留即报红。验收要有「制造超时 → 无孤儿」证据。
2. **arch 模式**：逐 case 命令按用例自身模式（`tests/arch` 的 `modes`/`requires`）传 `--mode`，不得沿用成员固定值。
3. **`--jobs 1`**：逐 case 命令统一 `--jobs 1`（驱动接受该参数者），消除过度订阅。
4. **节点源树**：给出两种处理并在证据里体现——(a) 节点 `make fetch` 拉 LTP/kselftest 源树后这两类可跑；(b) 无源树节点把该成员标 `not-applicable（缺源树）`，不判红、不静默。

## 验收

1. 制造一次 case 超时（短周期注入）⇒ 超时后节点上无 qemu/gem5/sim 残留（逐节点 `ps` 证据）；
2. arch 21 例中至少 5 例（含 `arch-pmem-002`）逐 case 命令带正确 `--mode` 且 rc=0；
3. 生成命令里 `--jobs 1`；抽 libc/embench 各 1 例实跑确认；
4. LTP/kselftest：节点 fetch 后 `ltp-msgctl03` 等 3 例 rc=0；或在无源树节点输出 `not-applicable（缺源树）`；
5. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；两套 self-test 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。
