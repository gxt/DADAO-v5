# m20-integ-012: SYS_CLOSE 与 SYS_ELAPSED 语义（裁定 A，ISS-m20-280 / ISS-545）

**模块**：integ
**项目里程碑**：M20
**依赖**：`m20-integ-011`（SEE/SBI 0.8.3，已合入）、`m20-chipyard-013`（Kaiwu 0.4.10，合入后再升 0.4.11）
**可并行分片**：否（跨 spec + qemu/gem5 两引擎共用同一期望值与证据 `run.sh` 收口；chipyard 只测试确认）
**预估**：4–6 h（spec/契约文本小改 + gem5 ~10 行 + qemu 核验 + 三平台测试改造）
**档位**：大改（跨组件 spec+2 引擎；复核 ≤60 min）
**状态**：待开始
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
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
