# m20-gem5-028: gem5 SE 回归（popen/spawn 子进程 SIGSEGV、fcntl 锁失效）

**模块**：gem5
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否
**预估**：3–5 h（含多次私有树重建）
**档位**：大改
**状态**：待开始
**执行环境**：本地

## 背景（第八轮 longrace，2026-12-09-21）

同一批用例在第七轮（2026-12-08，gem5 二进制 18:56 版）全 PASS，第八轮（2026-12-09，二进制 22:49 版）全红：

- `libc-test functional/popen`：gem5 atomic/timing 均 FAIL；子进程 `/bin/sh` 被 **signal 11** 打死，父进程随后 SIGPIPE（`fgets` 失败）；
- `libc-test functional/spawn`：同因 FAIL；
- `libc-test functional/fcntl`：guest exit 1，`fcntl.c:36: status==0 failed: lock failed to work`（本机复现；长跑记 BLOCKED）。

QEMU 侧同用例全 PASS；`/bin/sh`、`/bin/echo` 是 069 提供的最小静态 DADAO 程序，qemu 下运行正常 ⇒ **是 gem5 SE 侧回归**。

## 候选提交（第七轮之后合入的 gem5 变更）

- `m20-gem5-025`（SE timing 数据读改 `translateAtomic`，改 `inst.cc::accessMem`）
- `m21-gem5-012`（SE `statvfs` + `syscallRetry`，改 `se_workload.cc`）
- `m21-gem5-013`（SE 未对齐 MALIGN 投 SIGBUS，改 `faults.hh`/`process.hh`）
- `m21-gem5-014`（FS semihosting 写方向 + `SyscallRetry`，改 `inst.cc`/`semihosting.cc`）

## 范围

1. 用私有树 + `make_patch` 逐个回退/前进补丁集（至少二分出第一个引入回归的提交），每次重建跑这 3 例（各 3–5 s）；
2. 修根因（或确认是 M21 语义变更导致、需要对齐用例/引擎）；不得用「把用例标 known-fail」掩盖；
3. 覆盖验证：3 例在 gem5 atomic/timing PASS；`check-inst-asm` 275/275 不回归；抽 5 例 libc（basename/stat/fdopen/utime/lseek-large）两引擎 PASS。

## 验收

- 3 例两引擎 PASS，附修前/修后日志与 rc；
- 根因说明 + 最小复现（能单独触发 SIGSEGV/锁失效的探针）；
- 注入：回退修复 ⇒ 复现原失败；`cp`+md5 还原后回绿；
- `check-patch-tree --source-state gem5`、`check-component-changelog` PASS。

## 约束

组件补丁按 `docs/Process-01`（私有树）；不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。
