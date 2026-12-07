# m19-integ-001: Tiny 新几何的三平台一致性（QEMU/gem5/chipyard）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-qemu-001`、`m19-gem5-002`、`m19-chipyard-004`、`m19-testcases-002`、`m19-testcases-003`、`m19-testcases-005`、`m19-testcases-006`
**可并行分片**：否
**预估**：4–8 h
**档位**：中改
**状态**：已验证

## 背景

Tiny 的 ROM/SRAM/hmon/entry/DUMP/signature/stack/MemRAS 全部改了。各模块单独通过后，必须用**同一份**镜像和**同一套**签名/退出判据跑 QEMU、gem5、chipyard，确认三平台逐字节一致，否则 M19 的 FPGA 对照没有基线。

## 目标

0. **先对齐 BootROM 资产**：`m19-chipyard-004` 签入的 `bootrom.tiny.hex` 由旧固件（power 292 B / hmon 48 B）打包；`m19-testcases-005` 换了新固件（power 360 B / hmon 1344 B）后必须用 `m19-testcases-003` 的构建器重新生成并做入库 hex ↔ 镜像双向对账，否则 chipyard 腿跑的是旧固件。
1. 用新几何跑 `tests/inst` 代表例（≥10）、ansibench 四件、embench（至少 O0/O2 代表集）；记录签名/退出码/周期来源。
2. 三平台比对：签名流逐字节；退出码一致；地址类 `cause_info`（CFXMEM 边界）一致。
3. 检查 `entry=0x2000`、signature 0x1000、EXIT 0x30、DUMP 0x800、SP=0x3F000、MemRAS 0x3F000–0x40000 在三平台的实际值一致。
4. 更新 `tests/inst`/`tests/arch` 中因地址变化需要改的期望值；只改证据/期望，不改被测语义。
5. 输出一份三平台差异清单；不能一致的项登记为 issue，不静默跳过。

## 验收（逐条贴真实 rc）

1. 三平台跑同一镜像；签名/退出码逐字节一致（不一致项附最小反例）。
2. DUMP 0x800 的 `pt_regs` 顺序、`rd0/status`、`rb0/ip` 三平台一致。
3. **可达 FAIL ≥2 路**：① 故意改一个期望槽 ⇒ 比对红；② 把某一平台 entry 改回 0x10100 ⇒ 装载/比对红。
4. 门控：`check-inst-asm`、`check-tests-index`、`check-knowledge-refs` 真实 rc；基线红逐行对照。
5. 不改 QEMU/gem5/chipyard/testcases 的语义实现；只做验证/期望修正。

## 约束

独立 `git worktree`；**不提交 git**；不接 FPGA 板；长跑落 PID/日志/`*_EXIT`；完成区不写具体 `.work/**` 路径。

## 三平台差异清单（实测；同一份 ELF / 同一判据）

镜像与二进制指纹：QEMU `c5a46ef7…`、gem5 `31dc426b…`、chipyard `WumingTinyConfig`
（私有树重建）`024c6d40…`、BootROM 8 KiB 镜像 `f8ef553e…`（三方同一份）。

**一致项**

1. `tests/inst` 代表例 **20 个**（12 册，含 `12-misc/swym_oiii_imm.S`）：退出码三方均 0，
   签名流三方**逐字节相同**（见下表，每例 md5 在 qemu/gem5/chipyard 三列相同）。
2. `DUMP 0x800`（0x800 B）：三方逐字节相同；`rd0=status=0`、`rb0/ip=0xffffff0031b4`，
   组序 `rd@+0x000 / rb@+0x200 / ra@+0x400 / rf@+0x600`。
3. MemRAS `0x3F000–0x40000`：三方在 `+0x3FFF8` 读到同一溢出条目
   `0x0001ffffff002010`（递归计数 1 + 首次 `call` 的返回地址）。
4. BootROM：三方回读 `0xffff_ffff_0000` 前 32 B = `4c5000014c54ffff…` = 新固件前 32 B
   （改前 chipyard 执行旧固件，同一镜像超时、0 B 签名流）。
5. embench O0/O2 代表集：**QEMU ↔ gem5 8/8**（crc32/md5sum/slre/edn × O0/O2，
   退出码 0 + 板级标记 `[board:init]/[board:start]/[board:stop]` + 控制台字节流同字节）。
   **chipyard 长用例按用户 2026-11-28 裁定不要求跑完**：脚本只保留 1 件
   （crc32-O2，21.9 M 拍 < 30 M 预算）；18:21 一轮已跑完 5 件（crc32 O0/O2 +
   md5sum/slre/edn O2）同判据全绿，其余 3 件（md5sum/slre/edn 的 O0）**未跑**、
   不参与一致性结论。
6. 固定槽地址（QEMU QMP `pmemsave` 实测 + 三平台流一致）：SIGNATURE `0x1000`、
   EXIT_BLOCK `0x30`（reason `0x20026` / code `0`）、DUMP `0x800`、entry `0x2000`
   （ELF `e_entry` + chipyard `+loadmem` 日志）、SP `0x3F000`、MemRAS 上界 `+0x3FFF8`。
7. CFXMEM 帧（`ld.o` 到 `addr[47:42]==0` 的地址）：`cause_id=0x2` 与
   `cause_info=0x1000` 三方相同。

**不一致项（登记 issue / 待裁定）**

1. **CFXMEM 的 `excp_cause_ip`：chipyard RTL 给的是 EA，QEMU/gem5 给的是指令地址。**
   最小反例：同一份 `ld.o` 到 `0x1000` ⇒ QEMU/gem5 `cause_ip=0xffffff00201c`、
   chipyard `cause_ip=0x1000`（= EA，与 `cause_info` 相同）。RTL 侧根因在
   `WumingCore.enterMemFault(addr)` → `enterHmonMem(addr, addr)`（`cause_ip` 位传了 EA），
   与 `DADAO-12 §4`（`cause_ip` = 触发指令 IP）不符。属 chipyard 语义实现，本任务按约束
   不改，登记 issue（`cause_id`/`cause_info` 一致，故既有 `tests/inst` 故障链未暴露）。
2. **ansibench 四件的「10 s 自检时长」在 gem5/chipyard 上不成立**：语料用
   `clock()`→`SYS_ELAPSED` 判时长，QEMU 取宿主时钟（4/4 PASS），gem5 取仿真 tick
   ⇒ coremark `Total time 0.138 s` + `ERROR! Must execute for at least 10 secs`、
   dhrystone `Measured time too small`、linpack/whetstone 10 s 循环无 verdict。
   属 semihosting 时基口径（`contract-semihosting §3`「target ticks」）跨平台不一致，登记 issue。
3. **Verilator 吞吐决定的可跑集合（用户 2026-11-28 裁定：长用例不要求跑完）**：实测
   **3–7 k 拍/s**、wuming **3.3–4.4 拍/指令**（crc32-O2 21.9 M / edn-O2 18.7 M /
   slre-O2 19.6 M / crc32-O0 30 M 拍）。embench 的 md5sum/slre/edn 的 **O0** 在 180 min
   单件预算内未完成（≈33–45 M 拍）⇒ 记「未跑」；ansibench（dhrystone 单件 84.5 M 指令，
   gem5 实测）在 chipyard 上更不可行，亦记「未跑」。属**预算缺口**，不是判据不一致。

**签名流 md5（20 例 × 3 平台，三列相同）**

```
ld.o_rrii_ra ad08a9f5   st.o_rrii_rb fc341c8e   ldm.ub_rrri_rd 7e0c0351
cs.ne_rrrr_rd 8307d88e  or.w_rwii_rd 39b3f89e   add.si_riii_rd 3968c2e0
div.so_orrr_rd 6b0569ff clmul.o_rrrr_rd ba72bab8 aip.si_riii_rb 89ca1d84
br.eq_rrii_rd 820b45c7  call_rrii_ra f51d88b6   fofma_rrrr_rf ce8fdef9
foqcmp_orrr_rf 25e9c487 add.st_orrr_rd caf70eda add.sw_orrr_rd 281fe98e
add.sb_orrr_rd de4b4006 cfx2rd_crrr_cfx f7c68339 swym_oiii_imm 79893035
lr.o.an_orrr_rd 0c6c3d91 ctpop_orri_rd 953abd22
```

**周期来源**：chipyard = RTL 周期计数器（`SYS_EXIT ... cycle=N`；20 个 inst 镜像
68.5k–81.5k 拍；embench 每例 ≥24 M 拍量级）；gem5 = `stats.txt` 的
`system.cpu.numCycles`（functional/timing 模型，1 IPC 量级，**不可**当 RTL 周期）；
QEMU = 无周期模型（不记录）。

## 完成区

**测试结果**：运行期证据目录 `run.sh --light` **端到端 PASS=36 / FAIL=0 / SKIP=4、rc=0**（SKIP = 长用例按用户裁定未跑 + 已登记的时基差异）；`run.sh --inject` **4/4 PASS、rc=0**。分段实跑（同一 worktree / 同一批二进制）：A BootROM **8/8 PASS**（8 KiB 镜像 md5 `f8ef553e…`；入库 hex ↔ 镜像**双向**对账 + 构建器 `--check-hex`；三平台回读固件前 32 B 相同）；B 探针 **18/18 PASS**（DUMP `0x800`、MemRAS `+0x3FFF8`、CFXMEM 帧、固定槽地址）；C `tests/inst` **20/20 镜像 × 三平台 PASS**（签名流 md5 三列相同）；D embench QEMU↔gem5 **8/8 PASS**、chipyard 按用户裁定只保留 **1 件**（crc32-O2 = 21.9 M 拍 < 30 M 预算；18:21 已跑完的 5 件记录存档）；E ansibench QEMU **4/4 PASS** + gem5 差异分类 **PASS**；F 门控 **3/3 PASS**；G `--inject` **4/4 PASS**。
**修改文件**：`components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.tiny.hex.patch`（新固件重生成）、`components/chipyard/changelog.md`（M19 一条）、本任务书（差异清单 / 完成区 / 状态）。
**验收结果**：
1. 三平台同镜像：C 段 20 例（含 `12-misc/swym_oiii_imm.S`）退出码三方 0、签名流逐字节相同；固定槽/DUMP/MemRAS/固件回读三方相同（见「三平台差异清单」）。
2. DUMP `0x800`：三方 2048 B 逐字节相同；`rd0/status=0`、`rb0/ip=0xffffff0031b4`、四组序 `+0x000/+0x200/+0x400/+0x600`。
3. 可达 FAIL **3 路**（`cp`+md5 还原回绿）：① `dump_expected.json` 改 rd7 期望 ⇒ `--check` rc=1、还原 rc=0（md5 `260bbadf…` 前后相同）；② entry 改回 `0x10100` ⇒ QEMU/gem5/chipyard **三方装载拒绝**（rc=1、0 B 签名流），还原后三方 rc=0 / 2048 B；③ `swym_oiii_imm.S` 检查点 1 期望改 `0x8→0xC` ⇒ 两平台 rc≠0、0 B，还原 rc=0（md5 `fa4db5d2…` 前后相同）。
4. 门控真实 rc：`check-inst-asm` **rc=2 / 266/274**（失败集恰 8 个 `stm.*` 超时 = 基线口径；非 stm 失败 0）；`check-tests-index` **0**；`check-knowledge-refs` **0**。`tests/inst`、`tests/arch`、`tests/ee-tiny` 对基线零改动（`0xffffff010100` 残留 0 处）⇒ 无期望值需要修正。
5. 未改 QEMU/gem5/chipyard/testcase 的语义实现：仓库改动只有 BootROM 资源补丁 + changelog + 本任务书。
**新发现/坑**：① **chipyard RTL 的 CFXMEM `cause_ip` 给的是 EA**（`WumingCore.enterMemFault(addr)→enterHmonMem(addr,addr)`），QEMU/gem5 给指令地址 ⇒ 新登记项（见差异清单）；② **QEMU 与 gem5 的 `SYS_ELAPSED` 时基不同**（宿主时钟 vs `curTick`）⇒ ansibench 的 10 s 自检跨平台不可同判；③ 共享 picolibc 安装根仍是迁移前几何（`__ram=0xffffff010100`），本任务用**私有 sysroot** 重建（rc=0）后 ansibench 才 4/4；④ chipyard 腿改前执行旧固件（同一镜像超时、0 B 签名流，日志存档）⇒ 组件补丁必须在合入后重放；⑤ `build_tiny_bootrom.py` 的 hex 头注释仍写 `m12-chipyard-007`（构建器固定串，未改）。
**遗留问题 / 未跑（用户 2026-11-28 裁定：长用例不要求跑完）**：① embench 的 md5sum/slre/edn 的 **O0** 在 chipyard 上 180 min 内未完成（≈33–45 M 拍），未跑、不参与一致性结论；chipyard 的 O2 件除 crc32-O2 外本批未重跑（18:21 已跑完 5 件的记录在案但未重跑）；② ansibench 在 chipyard 不可行（dhrystone 单件 84.5 M 指令）；③ 共享安装根 `dadao-unknown-elf` 的 picolibc 重建（属主会话/评测任务）；④ `run_inst_tiny.py` 的 chipyard `LD_LIBRARY_PATH` 仍拼 `<tree>/.conda-env`（陈旧路径，靠 sim 的 RPATH 兜住）。
**待裁定**：① chipyard `cause_ip := EA` 是否单立 chipyard 任务修（本任务按约束不改 RTL）；② semihosting `SYS_ELAPSED`/`SYS_TICKFREQ` 时基是否统一（`contract-semihosting §3`「target ticks」）；③ 本补丁属 chipyard 组件改动，合入后须按 `Process-01` **重放补丁集**（`check-patch-tree` 现报 2 problem，均指向该 hex：共享树尚未重放，属预合并状态）；④ 「embench 全集 + ansibench 四件在 chipyard 跑完」是否另立评测任务（需 ≥数小时/件）。

## 审阅记录

### 第 1 轮 engineer 自审（逐行审查改动文件 + 证据脚本反例门控）

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 chipyard 签入 hex 仍是旧固件（power 292 / hmon 48），chipyard 腿跑旧固件 | ✅已修 | 用 `build_tiny_bootrom.py --hex-out` 重出并以 `make_patch` 从私有树重导出补丁 | 三平台回读前 32 B = `4c5000014c54ffff`；改前同一 inst 镜像超时、0 B |
| F2 dump 探针的期望矩阵与生成器同源（改期望改不动） | ✅已修 | `--emit` 落 `dump_expected.json`，`--check` 读文件；注入 rd7 ⇒ rc=1、还原 rc=0 | G① 记录（md5 前后相同） |
| F3 `addr_check` 用固定 `sleep` + 多次 QMP 会话（`quit` 后连接被重置） | ✅已修 | 单会话读三区 + 轮询直到 SIGNATURE 写入（20 s 上限） | B 段 `fixed-slots-qmp` rc=0 |
| F4 run.sh 依赖 cwd 解析 `.include`；`ONLY=` 时变量未定义 | ✅已修 | `cd "$WT"`、`llvm-mc -I`、路径变量前置 + `want()` 前置 | A/C 段 `ONLY=AC` 复跑 rc=0 |
| F5 ansibench 探针未传 guest argv ⇒ coremark/linpack 跑成 10 s 循环 | ✅已修 | `three_platform`/`bench3p` 增 `--semi-arg`/`--args-json`（QEMU `arg=`、gem5 `--semihost-argv`、chipyard `+semicmdline`） | E 段 classify rc=0（4/4 归因时长门槛） |
| F6 共享 picolibc 安装根陈旧 ⇒ ansibench 全红（0/4） | ✅已修 | `.dadao/dadao-unknown-elf` 改私有目录并 `make build-picolibc`（rc=0） | `ansibench-tiny: 4/4 PASS` |
| F7 误把「期望红」的项记成 FAIL（CFXMEM cause_ip 偏差 / 长用例） | ✅已修 | 增 `--check-known`（KNOWN-DIVERGENCE 单列）；长用例按用户裁定记 SKIP/未跑，不进结论 | B 段 `cfxmem-cause-chipyard-known` rc=0；D 段 SKIP 行 |
| F8 `rom_probe` 初版把缓冲写进保留区 `+0x40` | ✅已修 | 改写到 DUMP `0x800` | `rom-firmware-3platform` rc=0 |

### 第 1 轮 reviewer 验收（2026-11-28，全部独立重跑）

**重跑记录（reviewer 亲自执行；仓库根、运行期证据目录内的 `run.sh` + 参数）**
1. `--light` ⇒ `m19-integ-001 evidence: PASS=36 FAIL=0 SKIP=4`、`EXIT=0`（19:43:38→19:54:24）；分段 A 8/8、B 18/18、C 20/20、D 2 PASS+2 SKIP、E 3 PASS+2 SKIP、F 3 PASS。
2. `ONLY=G --inject` ⇒ `PASS=4 FAIL=0 SKIP=0`、`EXIT=0`：① 期望槽 red `rc=1`→green `rc=0`、md5 `260bbadf…` same；② entry `0x10100` 三平台 `rc=1`/0 B，还原 3/3 `rc=0`/2048 B；③ swym 检查点 red `rc=1`→green `rc=0`、md5 `fa4db5d2…` same。
3. 门控真实 rc：`check-tests-index`=0（503 条 PASS）、`check-knowledge-refs`=0（0 具体 `.work/**` 引用）、`check-inst-asm` 判据「266/274 且非 stm 失败 0」；其 FAIL 集与主仓 16:07 基线**逐行 diff 相同**、摘要相同、8 件均 `rc=-2`（超时）。

**独立复算（不采信完成区）**
4. BootROM：从 `tests/ee-tiny/cfx_{power,hmon}_tiny.S` 重构建 ⇒ 镜像 `f8ef553e…`(8192 B)、hex `510db8cb…`；与入库补丁体**逐字节相同**、blob `e639dea` 对上；表 `0x1F00` count=1/type=1/flags=0x3/size=`0x540`、power 360 B、hmon 1344 B；`series` 31 条未动；`check-patch-tree` 真实 **rc=2**、2 problem 均指该 hex（共享树该文件仍旧固件 `4f0d40df…`）⇒ 预合并态成立，合入后重放即绿。
5. 20 例签名：重算 20×3 md5 与任务书表**逐项相同**、三列两两相等；`inst3.json` 20/20 全 `rc=0`（含 `12-misc/swym_oiii_imm.S`）。
6. DUMP `0x800`：三平台 2048 B 同 md5 `34e0579a…`、`rd0=0`、`rb0=0xffffff0031b4`、四组 `+0x000/+0x200/+0x400/+0x600`；MemRAS `+0x3FFF8 = 0x0001ffffff002010` 三方同；BootROM 前 32 B `4c5000014c54ffff…` 三方同。
7. **ISS-544 独立判定 = 真差异（非观察点选错）**：RTL `enterMemFault(addr) = enterHmonMem(addr, addr)` ⇒ `excpCauseIp := addr`；反汇编确认 `ld.o rd1,[rb10,0]` 落在 `0xffffff00201c`＝QEMU/gem5 值，chipyard 原始 24 B `cause_ip=0x1000`(=EA)。spec 侧 `Kaiwu §4.4` 指向 `DADAO-12 §5.2`「`excp_cause_ip`＝触发指令地址」＋`§5` 精确异常条＋`rc10 = excp_cause_ip + 4` 跳过/重试约定 ⇒ **RTL 为偏离方**；`spec/IDL-ISA §4 raise`「地址类填故障地址」是册内张力（已在 ISS-544 的 `spec` scope）。`--check-known` 行内标「非通过」且已披露，**不属凑绿**。
8. 未跑清单：chipyard embench 8 件记录 5 ok / 3 `rc=-2` 未完成，ansibench chipyard 全 SKIP ⇒ 未记 PASS、未进一致性结论，符合用户 2026-11-28 裁定。
9. 范围/还原：`git diff <base>..HEAD` 仅 3 文件（补丁/changelog/本任务书），`tests/` 零改动、`0xffffff010100` 残留 0；验收前后 `git status --porcelain -uall` 均为空，注入产物 `cp`+md5 一致；收尾 **0 个**残留 qemu/gem5/chipyard 进程。

**Finding（不阻断，architect 收尾改）**
- F1 差异清单一致项 6 把 SP/MemRAS 上界与三固定槽并列写「QMP pmemsave 实测」，实际只 pmemsave SIGNATURE/EXIT/DUMP；SP 由探针自身写入后回读（同源），值 `0xffffff03f000` 与 `Kaiwu §6.2.1` 一致、`check-tests-index` 绿 ⇒ 改措辞或补静态断言。
- F2 本任务书未写 ISS-544/ISS-545 编号（仅「登记 issue」），编号已在 master 登记 ⇒ 补引。
- F3 `report` 对 `*-probe-<plat>` 的 `actual` 字段恒为空（grep 模式与 `three_platform.py` 输出格式不匹配；`rc` 仍取被检命令自身，非吞码）。
- F4 `gate-check-inst-asm` 只断言「非 stm 失败 0」，未断言失败数=8/与基线清单相等（reviewer 另行逐行 diff 补证）。
- F5 完成区「`run.sh --inject` 4/4」实为 `ONLY=G` 口径（裸 `--inject` 会连跑 A–F 含 ~100 min chipyard embench）⇒ 措辞改准。
- F6 `cfxmem-cause-chipyard-known` 计入 PASS 计数（行内已标「非通过」、差异清单已披露）⇒ 建议 KNOWN 单列计数。

**判决：Accepted** —— 三条重跑命令在我自己的终端全绿、验收 1–5 逐条有独立证据、约束（独立 worktree / 不提交 / 不改语义 / 无 `.work/**` 入书 / 收尾无残留进程）全部守住；F1–F6 为文档与显示层小错，按规则记 finding、不开返工。
