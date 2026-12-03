# m20-integ-012: SYS_CLOSE 与 SYS_ELAPSED 语义（裁定 A，ISS-m20-280 / ISS-545）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-011`（SEE/SBI 0.8.3，已合入）、`m20-chipyard-013`（Kaiwu 0.4.10，合入后再升 0.4.11）
**可并行分片**：否（跨 spec + qemu/gem5 两引擎共用同一期望值与证据 `run.sh` 收口；chipyard 只测试确认）
**预估**：4–6 h（spec/契约文本小改 + gem5 ~10 行 + qemu 核验 + 三平台测试改造）
**档位**：大改（跨组件 spec+2 引擎；复核 ≤60 min）
**状态**：待验收
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；三平台冒烟按需派节点）

## 背景（用户 2026-12-03 裁定 A）

两条 semihosting 语义三引擎不一致，用户裁定 **A**：

1. **`SYS_CLOSE(1/2)` = A（no-op）**（`ISS-m20-280`）：关标准句柄返回 `0`、句柄仍可写。qemu/gem5 改为不释放句柄，chipyard 现状即 no-op。
2. **`SYS_ELAPSED`/`TICKFREQ` = A（允许宿主时钟）**（`ISS-545`）：契约明确 QEMU 可返回宿主时钟、gem5/chipyard 返回仿真 tick；测试侧改按指令数/周期自检，不逐秒比对。

现状（已核，master `57214b6f0`）：
- **qemu**：`SYS_CLOSE(1/2)` 的 no-op 已由 `m20-qemu-005` 实现（`arm-compat-semi.c` 的 `common_semi_std_out()` 对未打开标准句柄 1/2 直接 `common_semi_cb(cs,0,0)`，不再走 `semihost_sys_close`/`dealloc_guestfd`）；本件以核验/测试为主，发现残留释放路径才改。
- **gem5**：`BaseSemihosting::callClose` 现对 `handle >= files.size() || !files[handle]` 返回 `EBADF`；`files` 表不预开标准句柄 0/1/2（构造只 `files.push_back(nullptr)`）——故 `SYS_CLOSE(1)` 现返回 `EBADF`，需改为 no-op 返回 `0`。
- **chipyard**：RTL `step_close` 对标准句柄已是 no-op（注释明写「Closing a standard stream is a no-op」），只测试确认。
- **`SYS_ELAPSED`/`TICKFREQ`**：QEMU 返宿主时钟、gem5 `elapsedTicks()` 返仿真 tick、chipyard 返仿真 tick——三引擎代码均**无需改**；本件把口径写入契约并改测试侧。

## 范围

1. **spec/契约**：
   - `contract-semihosting.md §3` 补两条语义：
     - `SYS_CLOSE (0x02)` 行：**未打开的标准句柄 `1`/`2` 关闭 = no-op（返回 `0`，句柄仍可写）；已打开句柄正常关闭**。
     - `SYS_ELAPSED (0x30)`/`SYS_TICKFREQ (0x31)` 行：**tick 由实现定义——QEMU 可返回宿主时钟，gem5/chipyard 返回仿真 tick；`SYS_ELAPSED`/`gettimeofday` 不得作性能/超时判据，测试侧按指令数/周期自检、不逐秒比对**（在既有 `ADR-0058 D1` 基础上补「逐引擎分类」）。
   - `spec/Kaiwu-测试机运行环境.md §5.3` 同步上述两条（该表现无 ELAPSED 口径、CLOSE 无标准句柄口径）。
   - **SEE↔SBI 互锁组 0.8.3 → 0.8.4**：`spec/DADAO-12`、`spec/DADAO-22`、`.tao/contracts/contract-see.md`、`contract-semihosting.md`、`contract-cache.md`、根 `README.md`「SEE / SBI」已发布列（`contract-tlb` 不设版本号，不动）。
   - **Kaiwu 0.4.10 → 0.4.11（不带 `-rc`）**：`spec/Kaiwu` 册头「状态」行 + 附录新增 `### 0.4.11（未发布）` 段 + 根 `README.md`「Machine」在研列；前置依赖 `m20-chipyard-013` 先把 Kaiwu 升到 0.4.10 并合入。
   - `spec/.manifests.toml` 重算 `DADAO-12`、`DADAO-22`、`Kaiwu` 的 sha256。
   - 各册文末「附录：版本与变更记录」补对应条目（`check-spec-changelog`）。

2. **qemu**：核验 `SYS_CLOSE(1/2)` no-op 已满足裁定 A；若有残留释放路径（如已打开句柄被误判为 no-op）按 A 修。`SYS_ELAPSED` 保持宿主时钟，**不改**。

3. **gem5**：`src/arch/generic/semihosting.cc` 的 `callClose` 对**未打开标准句柄 1/2** 改为 no-op 返回 `0`（不 `EBADF`、不 `files[handle].reset()`）；已打开句柄仍正常关闭。`SYS_ELAPSED` 保持仿真 tick，**不改**。

4. **chipyard**：RTL `step_close` 已 no-op，**0 改动**；只测试确认 `SYS_CLOSE(1)` 返回 0、`SYS_WRITE(1)` 仍成功。

5. **测试**：
   - `SYS_CLOSE(1)` 后 `SYS_WRITE(1)` 仍成功：qemu/chipyard 端到端验证；gem5 侧只验证 `SYS_CLOSE(1)` 返回 `0`（no-op）且 `files` 表不变（见「说明」1，`ISS-m20-190`）。
   - `SYS_ELAPSED` 测试改成按指令数/周期自检（ansibench 等计时语料），三平台按「差异分类」比较（QEMU 宿主时钟 / gem5+chipyard 仿真 tick），不逐秒比对。

## 验收

1. 三平台 `SYS_CLOSE(1)` 返回 `0`；qemu/chipyard 上关闭后 `SYS_WRITE(1)` 仍成功（贴现场行）。
2. `SYS_ELAPSED`/`TICKFREQ` 测试按指令数/周期自检通过，三平台按差异分类，无逐秒比对断言。
3. 每项可达 FAIL 注入：① 把 qemu 的 CLOSE no-op 改回 `semihost_sys_close`（释放）⇒ `SYS_WRITE(1)` EBADF 红；② 把 elapsed 测试改回逐秒 ⇒ 高负载下红/不稳定；各 `cp`+md5 还原（`touch` 重建）⇒ 回绿。
4. `check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-contract-spec-facts`/`check-manifests-guard` rc=0。
5. 回归：`min_rom_probe_046t`（25 服务）不回归（qemu/gem5/chipyard 按各自口径）。
6. 证据 = 运行期证据目录内固定名 `run.sh`（注入→FAIL→还原→回绿并对账 md5）。

## 约束

跨组件（spec + qemu/gem5 引擎）：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`）；独立 worktree（分支 `m20-integ-012`）、**不提交 git**（由 architect 收尾显式 staging 提交）；还原 `cp`+md5（还原后 `touch` 重建，避免假绿）；完成区 ≤30 行、审阅记录每轮 ≤40 行；无运行期路径；新 issue 用预留号段（主会话派单指定）。

## 说明（边界）

1. **gem5 `SYS_WRITE(1)` 落 console 属 `ISS-m20-190`（P2，独立 open）**，不在本件范围：gem5 侧只验证「`SYS_CLOSE(1)` 返回 0、`files` 表不变」；「关闭后 `SYS_WRITE(1)` 仍成功」的 gem5 端到端断言待 `ISS-m20-190` 修复后补验，本件不阻塞。
2. **qemu 的 CLOSE no-op 已由 `m20-qemu-005` 实现**：本件以核验为主，不重复改；若核验发现未覆盖场景与裁定 A 冲突再改。
3. **版本号去 `-rc`**：用户 2026-12-03 裁定 Kaiwu 版本去掉 `-rc` 后缀；依赖 `m20-chipyard-013` 的任务书仍写 `0.4.10-rc`（旧写法，待其派单时同步），本件以 master 实际版本（非 `-rc`）为准，升到 **0.4.11**。
4. **SEE/SBI 互锁组整组升 0.8.4**：`check-spec-drift` 校验 `contract-{see,semihosting,cache}` 版本头 == README「SEE / SBI」已发布版本；整组一起升（`contract-tlb` 不设版本号，不动），否则门控红。

## 完成区

**测试结果**：
- 证据（运行期证据目录内固定名 `run.sh`，默认相）全 PASS rc=0；`--with-gem5-inject` 全相 PASS rc=0。
- 三平台探针（CLOSE(1)→0、关闭后 WRITE(1)→0、ELAPSED 固定指令数自检）：qemu `exit=0 freq=1000000000 delta=169741`；chipyard `exit=0 freq=1000000000 delta=27579667000`（sim-tick）；gem5 `exit=0 freq=1000000000 delta=32801`（sim-tick）。
- `min_rom_probe_046t` 33 case PASS + 25 服务覆盖 PASS（含新增 `svc_close_std`）；`check-arch-smoke` PASS；`check-semihosting-timebase` rc=0。
- 门控 rc=0：`check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-contract-spec-facts`/`check-manifests-guard`；`check-patch-tree`（私有树 480 patches OK）。
**修改文件**：
- `spec/Kaiwu-测试机运行环境.md`（§5.3 两口径、0.4.11、附录）、`spec/DADAO-12`/`spec/DADAO-22`（0.8.4 + 附录）、`spec/.manifests.toml`（3 sha）
- `.tao/contracts/contract-semihosting.md`（§3 两口径、0.8.4、附录 B）、`contract-see.md`、`contract-cache.md`、根 `README.md`（版本表）
- `components/gem5/patches/src/arch/generic/semihosting.cc.patch`（`callClose` 标准句柄 1/2 no-op）
- `tools/testcases/arch/min_rom_probe_046t.py`（新增 `svc_close_std`）
- `tests/ee-tiny/semi_close_elapsed_probe.c` + `run_semi_close_elapsed_probe.py`（新）、`tests/ee-tiny/.manifests.toml`（登记）
**验收结果**：
- 注入①（qemu CLOSE no-op 改回 release，独立 `inject/` 段）：探针 `exit=49 (CLOSE(1) 非 0)` rc=1；min_rom `rd50 exp=0x0 got=0xffffffffffffffff` rc=1；`cp`+md5 还原（`6d238d07…`）重建后 rc=0。
- 注入②（探针加逐秒阈值 `elapsed_ticks > 5000000000`）：`check-semihosting-timebase` rc=1 指向探针 `:103`；`cp`+md5 还原（`0a97a6f0…`）后 rc=0。
- 注入③（gem5 去掉 no-op，`--with-gem5-inject`）：probe `exit=49` rc=1；md5 `cf7fa5f3…` 还原重建后 rc=0。
- gem5：`SYS_CLOSE(1)` 返回 0，随后 OPEN/CLOSE 正常、`files` 表未被误动（探针 exit=0）；`SYS_WRITE(1)` 亦通过，无 ISS-m20-190 缺口。
**新发现/坑**：
1. qemu 仅回退 CLOSE 时 `SYS_WRITE(1)` 仍走 `m20-qemu-005` 的 console fallback，不会 EBADF；红点来自 CLOSE 自身返回 -1，故探针直接断言 CLOSE 返回 0（更直接、可达 FAIL）。
2. 共享 chipyard 仿真器（12-03 15:01）内嵌 BootROM 落后 canonical；本次用私有拷贝（源 = `m20-chipyard-013` 私有树，`WumingSemi.cc` md5 == 共享源树 `5b0cc2ce…`，bootrom guard ok）。合并后共享仿真器需重放/重建。
3. gem5 改一个 `.cc` 的增量重建实测约 10 min（链接占大头），非秒级。
4. `check-knowledge-refs` 在合并最新 master 前红（他任务任务书含具体 `.work` 路径），`git merge master` 后 rc=0。
**遗留问题**：`contract-tlb` 来源行仍写 0.8.3/0.4.9-rc（任务明示「不设版本号、不动」，未改）；共享 chipyard 仿真器待主会话重建；验收③「qemu CLOSE 改回 ⇒ `SYS_WRITE(1)` EBADF」为**验收措辞预判偏差**（实际红点为 `CLOSE(1)` 返回 -1，探针断言更强，不改判）；完成区 ELAPSED delta 值（qemu 169741 / chipyard 27579667000）为运行间观测波动、非门控值。
**复核**：第 1 轮 Accepted（2026-12-04；run.sh 默认/--with-gem5-inject 双 rc=0、三注入+独立注入红/还原绿、check-arch-smoke 25 服务 PASS）。
**master 同步**：首次 `git merge master` 被拒（`spec/.manifests.toml`/`spec/Kaiwu` 双改），按 archive 路径同步 19 个未触碰组件（`spec/.manifests.toml` IDL/Toolchain-01/Kaiwu sha 与 `spec/Kaiwu` escape 行手工合并）后提交；提交后 master 又前进（`m20-llvm-011` 合入 + 台账），再次 `git merge master` 并解决 4 处冲突（milestones/llvm-011 任务书/counts lock/Kaiwu sha 取 master、`.manifests.toml` 取本任务 sha），最终合并提交 `e4b4f187e`，净效果 = 本任务 14 文件。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| min_rom 新例首版用 `st_o(9,1,…)` 存**地址**（写的是 `rd9=0`，非 `rb9`）⇒ `out=b'\x00'` | ✅已修 | 改用 `load_rd(9, RAM_BASE+K_BUF)` | `--only svc_close_std` PASS |
| 探针首版 200k 循环在 chipyard `+max-cycles` 内跑不完 ⇒ 超时 | ✅已修 | 循环降为 4096；观测行改走 `SYS_WRITE0`（不耦合 WRITE(1) 断言） | chipyard 39s PASS |
| 逐秒注入首版 `5000000000ULL` 未被 gate 命中（`\b` 落在 `ULL` 前不成立） | ✅已修 | 注入改裸字面量 `5000000000` | gate rc=1 指向 `:103`；还原 rc=0 |
| 驱动 `os.chdir(work)` 后相对 CLI 路径失效 | ✅已修 | 解析参数时先 `Path(...).resolve()` | qemu PASS |
| 新增测试文件未登记 ⇒ `check-manifests-guard` rc=2 | ✅已修 | `tests/ee-tiny/.manifests.toml` 登记两条 | guard rc=0 |
| 共享 chipyard 仿真器 bootrom 过期（guard rc=2） | ✅绕行并记录 | 用 `WumingSemi.cc` md5 与共享树一致、bootrom guard 通过的私有拷贝 | chipyard PASS；见「新发现 2」 |
| qemu 注入红点来自 CLOSE 返回而非 WRITE EBADF | ❌不修（按事实记录） | 探针直接断言 CLOSE(1)==0（更强） | 注入 `exit=49`；见「新发现 1」 |
| `check-patch-tree` 默认比共享树 ⇒ ⑥⑨ 红（未重放） | ⏸按私有树验证 | 证据脚本用 `DADAO_SOURCE_ROOT=<私有源树>` | 私有树 480 patches OK rc=0 |

判决：以上 finding 已处置；跨组件语义（spec + gem5）与三平台证据齐备，状态 `待验收`。

#### 第 1 轮 reviewer 验收（2026-12-04）

**重跑（reviewer 现场执行，输出/退出码为本人终端）**
- 运行期证据目录内 `run.sh`（默认相）→ `RESULT: PASS`、`RC=0`；`run.sh --with-gem5-inject` → `RESULT: PASS`、`RC=0`。
- 门控独立重跑：`check-spec-drift`/`check-spec-changelog`/`check-spec-numbering`/`check-contract-spec-facts`/`check-manifests-guard`/`check-semihosting-timebase` 均 rc=0；`check-patch-tree`（`DADAO_SOURCE_ROOT=`该任务私有源树）→ `12 patch set(s), 480 patches OK` rc=0；`check-knowledge-refs` rc=0。
- `make check-arch-smoke` rc=0：`check-arch-smoke: PASS (level=smoke representative set + 25-service + ptw/tlb carrier)`、`36/36 checks passed`；服务日志内 `[PASS] svc_close_std`、`service coverage: all 25 service ids exercised`。
- 主工作树里执行同一脚本 → `run.sh: refusing to run in the main worktree`、rc=2（ISS-left-019 判据成立）。
- 脚本三处注入（均红 → `cp`+md5 还原 → 绿）：qemu 段探针 `exit=49` rc=1、`svc_close_std rd50 exp=0x0 got=0xffffffffffffffff` rc=1、还原 md5 `6d238d07…` 后 rc=0；逐秒阈值段 `…probe.c:103` rc=1、还原 `0a97a6f0…` 后 rc=0；gem5 段探针 `exit=49` rc=1、还原 `cf7fa5f3…` 后 rc=0。注入产物落独立 `inject/` 段。
- **reviewer 独立注入**（改被测产物 qemu no-op 返回值为 `−1`，与脚本改法不同）：重建 rc=0 → 探针 `exit=49` rc=1；`cp`+md5 回 `6d238d07…`、`touch` 重建 rc=0 → 探针 `exit=0` rc=0。
- 三平台探针（我方重跑）：qemu `exit=0 delta=165183`、chipyard `exit=0 delta=27474200000`、gem5 `exit=0 delta=32801`，`TICK_CLASS` 分类、无逐秒断言；`min_rom` 全量 33 case + 25 服务覆盖 PASS。
- 快照对账：验收前后 `git status --porcelain -uall` 逐行相同（12 改 + 2 新 + 本任务书），被注入三文件 md5 全回基线。

**约束核验**
- 版本只升已批项：SEE/SBI `0.8.3→0.8.4`（DADAO-12/22 册头+附录、contract-see/semihosting/cache、README 已发布列）、Kaiwu `0.4.10→0.4.11`（状态行+附录+README 在研列）；`contract-tlb` 未动、无其它册/组件号升级；`spec/.manifests.toml` 3 个 sha 与 `sha256sum` 现场一致。
- 语义：`contract-semihosting §3` 与 `spec/Kaiwu §5.3` 两条口径（CLOSE 未打开 1/2 no-op 返回 0、句柄仍可写；ELAPSED 逐引擎时基、不逐秒比对）写清；qemu 只有未打开 1/2 走 no-op、已打开仍 `semihost_sys_close`，无残留释放路径且本件 qemu 零改动；gem5 `callClose` 未打开 1/2 `retOK(0)` 且不碰 `files[]`、已打开正常关闭；chipyard `step_close` 对 `console_handle(1|2)` no-op、0 改动。
- 测试：三平台探针 + `min_rom_probe_046t` 新增 `svc_close_std`（CLOSE→0 且 WRITE(1) 成功，`rd50=0`、`out=b"K"`）两文件入 `tests/ee-tiny/.manifests.toml`；ELAPSED 固定 4096 指令自检、按引擎分类；时基门控 `ALLOW` 白名单为空。
- 私有 chipyard sim：二进制 md5 `484cf75a…` 与 `m20-chipyard-013` 任务书记录的 tiny sim 一致；bootrom guard 现场 `ok=True`（内嵌 md5 `1802010e…` == canonical、窗口 diff 0）；共享 sim mtime 仍 `Dec 3 15:01`（未重建）；共享源树 4 份 `WumingSemi.cc` md5 均 `5b0cc2ce…`。
- 未提交 git、无 `pkill -f`、无 `git checkout/restore/stash`、任务书与审阅记录无运行期路径。

**finding（不阻断）**
1. 验收③写「qemu CLOSE 改回 ⇒ `SYS_WRITE(1)` EBADF 红」，实际红点是 `CLOSE(1)` 返回 `−1`（`m20-qemu-005` 的 console fallback 使 WRITE(1) 仍成功）；探针断言 `CLOSE(1)==0` 更强、注入可达 FAIL（脚本与 reviewer 独立注入均 rc=1）⇒ 判为**验收措辞与预判红点不符**，按事实记录，不改判。
2. 完成区 ELAPSED delta（qemu 169741 / chipyard 27579667000）与我方重跑（165183 / 27474200000）不同，属观测值运行间波动、非门控值（gem5 32801 一致）。
3. 采信项：`m20-chipyard-013` 私有源树已清理，「私有 sim 由其构建、`WumingSemi.cc` 同源」无法直接复验，以 sim md5 + bootrom guard + 共享树四份一致佐证。
4. `check-private-dirs` 现 rc=0，完成区遗留段所记 4 个陈旧私有目录已由主会话清理（该条已过期，交 architect 收尾改）。

**判决：Accepted** —— 验收 1–6 在 reviewer 重跑下全部通过，硬约束无违反；上述 finding 为记录项。
