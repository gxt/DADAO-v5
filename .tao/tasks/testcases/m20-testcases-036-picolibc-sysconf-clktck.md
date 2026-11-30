# m20-testcases-036: picolibc 的 `sysconf(_SC_CLK_TCK)` 与 `times()` 单位对齐

**模块**：testcases
**项目里程碑**：M20
**依赖**：无（组件补丁 + 重建）
**可并行分片**：否（改 `components/picolibc/**`，需重建安装根）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 问题（`ISS-506`）

`m15-infra-010` 修好 `times()` 后，`sysconf(_SC_CLK_TCK)` 仍返回 `SYS_TICKFREQ`（1e9），而 `times()` 的 `CLOCKS_PER_SEC` 是 1e6 ⇒ **两个单位不一致**（`ADR-0058 D2` 第 2 条后半未落地）。程序用 `times()` 的返回值除以 `sysconf(_SC_CLK_TCK)` 会算错 1000 倍。

## 目标

1. 在 `components/picolibc/patches/**` 里给 `sysconf` 的 `_SC_CLK_TCK` 分支一个与 `times()` 一致的常量（1e6），或让它读与 `times()` 同一真源；**不要**再引入第二个硬编码值。
2. 若 `SYS_TICKFREQ` 的语义就是 1e9（纳秒），则在注释里写明「`times()` 用 1e6 是本机约定，`sysconf` 必须跟随」并给出依据。

## 验收（逐条贴真实 rc）

1. 构建：`make build-picolibc`（或等价目标）+ `make install-host` rc=0；
2. 语义：写一个最小测试（`times()` 与 `sysconf(_SC_CLK_TCK)` 一致）在三平台（qemu 至少）跑通，贴 rc；
3. `check-picolibc-tests`（或等价）rc=0，`uncategorized=0`；
4. 注入：把 `sysconf` 改回 1e9 ⇒ 该最小测试红；`cp`+md5 还原 ⇒ 回绿；
5. 私有 `check-patch-tree` picolibc 段 0 problem、`check-component-changelog` rc=0；
6. 证据：运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-testcases-036`）；不提交 git；不改 spec/契约/RTL/引擎；组件补丁走 `private_source.sh picolibc` + 导出；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。

## 审阅记录

### 第 1 轮 engineer 自审

**逐行核过**：`sysconf.c` 的 `_SC_CLK_TCK` 分支（返回 `CLOCKS_PER_SEC` 而非 `tickfreq`、无第二硬编码）、注释依据（`contract-semihosting.md §3` + `ADR-0058 D2`）、补丁导出与 `series` 计数、探针链接顺序、注入/还原路径（`cp -p` 后 `touch` + 删 `sysconf.o` 强制按内容重建；md5 对账 `libsemihost.a`）。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 探针把 `libc.a` 放在 `libsemihost.a` 前 ⇒ 链接到 libc 的弱 `sysconf` 兜底（返回 -1），基线即红 | ✅已修 | 链接顺序改为 `libsemihost.a` → `libc.a` → `libm.a`，并 `llvm-nm` 断言最终 ELF 的 `sysconf` 为 `T` | 基线 `tck=1000000`、rc=0 |
| `cp -p` 还原保留旧 mtime，ninja 跳过 `sysconf.o` ⇒ 还原后仍跑注入库 | ✅已修 | 每次构建前删 `.../common_sysconf.c.o`；还原后 `touch` 源文件 | 还原后 `libsemihost.a` md5 回到修前值、探针回绿 |
| 用 `libc.a` md5 证明还原（sysconf 实际在 `libsemihost.a`）⇒ 断言无效 | ✅已修 | 改对 `libsemihost.a` md5（`libc.a` 同时保留） | 注入前后 `libsemihost.a` md5 不同、还原后相同 |
| `check-picolibc-tests` fast 为 `excluded=3`（历史记录 2） | ❌不修 | `test-strfmon` 在 `-Dio-float-exact=false` 下按上游 `__IO_FLOAT_EXACT` 缺失返回 77（源码 `test/test-monetary/test-strfmon.c`），与本笔无关 | 自测 `pass=17 fail=0 excluded=3 blocked=0 skipped=0`，uncategorized=0 |

**判决**：所有 finding 已处置，状态 → `待验收`。

### 第 1 轮 reviewer 验收

**重跑（任务 worktree 仓库根执行运行期证据目录内的 `run.sh`，`REPO` 取 cwd 的 toplevel）**
- 基线：`evidence: PASS=32 FAIL=0`、`EXIT=0`；`probe tck=1000000 clocks_per_sec=1000000 delta=243732 times=0.243732 wall=0.244037 rel=-0.0012 PASS`；`stage=fast total=20 pass=17 fail=0 excluded=3 blocked=0 skipped=0`（uncategorized 现场派生 = 0）；`make install-host rc=0`、私有树等价 build `rc=0`、`check-patch-tree rc=0` + `picolibc: 18 patch(es)` + `12 patch set(s), 469 patches OK`、`check-component-changelog rc=0`（我另在任务树单独重跑两者，rc 同为 0）。
- **独立注入**（改私有源 `sysconf.c`：`return CLOCKS_PER_SEC;` → `return sys_semihost_tickfreq();`，md5 `37a57088…`）后重跑**同一脚本**：`PASS=25 FAIL=7`、`EXIT=1`；基线探针 `tck=1000000000 … rel=-0.9990 FAIL`、`restored probe exit (expect green) expected=0 actual=1`、`check-patch-tree rc=1`（源树漂移被抓）。
- **还原**（`cp` + md5 `4a9a8787…` 相等）后重跑：`PASS=32 FAIL=0`、`EXIT=0`，`libsemihost.a` md5 回 `ffb3b2ea…`、`libc.a` 回 `eceebd5f…`；私有源 md5 与注入前一致。

**约束核验**
- 单一真源 ✅：补丁里唯一的 `+` 返回是 `return CLOCKS_PER_SEC;`，无 `1000000`/`tickfreq` 硬编码；注释与 ADR-0058 D2 第 2 条（`sysconf(_SC_CLK_TCK)` 与 `CLOCKS_PER_SEC` 同步）及「禁止改 `CLOCKS_PER_SEC`」原文一致。
- 弱符号披露 ✅ 实测：`nm` → `libc.a` 为 `W sysconf`（`libos/fallback/sysconf.c`，`_SC_CLK_TCK` 走 default 返 -1）、`libsemihost.a` 为 `T sysconf`；我用同一组 probe 对象按 **`libc.a` 在前**重链 → `W sysconf`、`tck=-1`、qemu `rc=1` ⇒ 「`libsemihost.a` 前置 + `llvm-nm` 断言 `T sysconf`」必要且有效（该步 FAIL 即 `build_probe` rc=7）。
- 范围 ✅：`git status -uall` 仅 4 项（任务书 / `series` / `changelog.md` / 新补丁），无越界、无提交；完成区 21 行、任务书与完成区无运行期路径。

**发现（不阻断，交 architect）**：① 证据脚本第 5 步 python 注入器未断言自身 rc（注入失效时靠后续 `grep` 兜住，实测仍会红）；② 基线断言字面量 `tck=1000000` 写死（属语义期望值、非计数，可留）。③ **合并后须 `replay_source.sh picolibc` 再重建**：共享源树仍是 17 补丁，而 `build_picolibc.py` 写死共享 `SOURCE`，当前安装根已由私有树（18 补丁）覆盖 ⇒ 任何 `make build-picolibc`/`check-picolibc-tests` 会用「未重放补丁」的共享树覆盖安装根；现无门控断言 `sysconf`，故不致假红/假绿，但产物与 `components/picolibc/patches` 不一致，replay 是唯一一致路径。

**判决：Accepted**（验收命令块在我自己的重跑下全部通过，注入→FAIL→还原→回绿均已复现，约束无违反）。

## 完成区

**测试结果**：
1. 构建：`make install-host` rc=0；私有树等价 `build-picolibc`（与 `make build-picolibc` 同参数，`SOURCE`/`BUILD` 指向私有树）rc=0，`libc.a` 2102746 B、`libsemihost.a` 74444 B。
2. 语义（qemu Tiny）：探针 `tck=1000000 clocks_per_sec=1000000 delta=330757 times=0.330757 wall=0.331150 rel=-0.0012` ⇒ rc=0、PASS（`times()` 与 `sysconf` 一致，5% 内）。
3. 注入：`sysconf` 改回 `sys_semihost_tickfreq()`（1e9）⇒ `tck=1000000000`、`rel=-0.9990`、`FAIL`、探针 rc=1；`cp -p` + md5 还原 ⇒ `libsemihost.a` md5 回到 `ffb3b2…`、探针 rc=0、PASS。
4. 自测（fast；`make check-picolibc-tests` 的等价驱动，因 make 目标会从共享树重建库）：`total=20 pass=17 fail=0 excluded=3 blocked=0 skipped=0`，rc=0；`uncategorized`（现场派生 = total−各桶）=0。
5. 门控：私有 `check-patch-tree` rc=0、picolibc 段 0 problem、18 patch == series 18 行；`check-component-changelog` rc=0。
6. 运行期证据目录 `run.sh`：**32/32 PASS、rc=0**（含注入→FAIL→还原→回绿自检）。

**修改文件**：新增 `components/picolibc/patches/libos/semihost/common/sysconf.c.patch`；改 `components/picolibc/series`、`components/picolibc/changelog.md`；本任务书。（探针/证据脚本在运行期证据目录，不入库。）

**验收结果**：同「测试结果」第 1–6 条，均为真实命令输出/退出码（日志在运行期证据目录）。

**新发现/坑**：
- `libc.a` 自带**弱** `sysconf`（`libos/fallback/sysconf.c`，返回 -1）；静态链接顺序为 `libc.a` 在前时弱符号先满足引用，`libsemihost.a` 的强 `sysconf` 不会被拉入 ⇒ 自测/探针若按「libc 前、semihost 后」链接，测的是兜底而非 semihost 实现。本任务探针改为 `libsemihost.a` 在前，并 `llvm-nm` 断言 `T sysconf`。
- 用 `cp -p` 还原源码会保留旧 mtime，ninja 会跳过对应对象；还原后必须按内容强制重建（删对象或 `touch`），否则「还原」只是文件层面、库仍是注入版。
- picolibc 构建固定 `-Dio-float-exact=false`，`test-strfmon` 因此按上游约定返回 77（`excluded`），故 fast 档为 `pass=17/excluded=3`；`fail/blocked/skipped` 全 0 才是判据。
- 本机 `build_picolibc.py` 仍写死共享源/构建路径（`m20-infra-003` 未覆盖 picolibc），任务用私有树时以同脚本 + 覆盖 `SOURCE`/`BUILD` 等价构建；`make build-picolibc` 会用共享树覆盖安装根，故证据直接跑自测驱动。
- **合并后必须 `replay_source.sh picolibc` + 重建 + `install-host`**（复核确认：共享源树仍 17 补丁，而安装根已由私有树 18 补丁覆盖；`build_picolibc.py` 写死共享 `SOURCE`）。

**遗留问题**：① 永久回归用例仍只在运行期证据目录（未入库）；若需 L2/L3 常驻，建议另立任务把 `times()`/`sysconf` 一致性断言并入 picolibc 自测驱动（注意上述弱符号链接顺序）。② 探针依赖 `libsemihost` 前置链接，项目自测 harness 的 `libc.a` 前置顺序未改（超本任务范围）。
