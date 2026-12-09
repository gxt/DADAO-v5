# m22-testcases-001: BootROM 无表生成链与 power/hmon/smon 固件

**模块**：testcases
**项目里程碑**：M22
**依赖**：`m22-spec-001`（已验证；`spec/Kaiwu §6.1/§6.2` 已改为无表 + 构建期段常量）、`ADR-0043` rev. 2026-12-09
**可并行分片**：否（生成链 + 固件 + 三平台镜像，单写者）
**预估**：8–16 h
**档位**：大改（boot 链 + 固件 + 跨平台，复核 ≤60 min）
**状态**：已验证
**派发条件**：无（spec-001 已定稿）

## 背景

`m22-spec-001` 已删除 image index table：Tiny/Vast 的 BootROM 镜像改为 **power + hmon（+ Vast smon）flat 段、8 字节对齐顺序拼接**，每段实际偏移/大小由构建器计算并写入加载代码（`--defsym`/常量头），运行期不解析表。

本任务把 spec 契约落到生成链、固件与三平台镜像；并清掉 spec 变更留下的下游旧引用（reviewer finding 4）。历史任务书（`m20-chipyard-004/005` 等）不改写。

## 目标

1. **生成器** `tools/testcases/arch/build_step5_bootrom.py`：
   - 删除 `TABLE_OFF=0xE000`、表头/表项校验、`--check-hex` 的表期望；
   - 用 `objcopy`（或等价）把 power/hmon/smon ELF 转 flat binary；按 8 字节对齐顺序拼接；
   - 两遍计算：先链 power 得大小 → `--defsym HMON_OFF/HMON_SIZE` 重链 power；Vast 同理给 hmon 注入 `SMON_OFF/SMON_SIZE`；
   - 输出 Tiny/Vast 镜像（`bootrom.*.hex/.img`）与段常量头（或等价注入物）。
2. **固件**：`tests/ee-vast/power_vast.S`、Tiny 的 power、`tests/ee-vast/hmon_k0_vast.S`、`smon_vast.S` 去掉表读取/校验；按构建期常量搬 hmon/smon；保留 hmon 窗口的 `VERSION`（`+0x0000`）/`MAILBOX`（`+0x0100`）放核轮询（FPGA 用）。
3. **三平台镜像**：QEMU/gem5/chipyard 消费新镜像；`--check-hex`、`arch` 探针、BootROM 校验脚本同步。
4. **下游旧引用**：修 `tests/**`、`components/**`、`tools/**`、`idl/tools/idl_exec.py` 中对 `spec/Kaiwu §6.1`/`0xE000`/`0x1F00` 的旧引用（finding 4）；历史任务书不改。
5. 8 字节对齐、段大小/偏移与固件常量**现场对账**；hmon 段容量断言（Tiny ≤3 KiB，Vast 按新布局）保留。

## 验收（逐条贴真实 rc/输出）

1. 生成器跑通：Tiny/Vast 镜像生成 rc=0；每段偏移/大小与镜像实际字节现场比对一致（8 字节对齐）；`--check-hex` 无表版本 PASS。
2. 固件：power 搬 hmon、hmon 搬 smon 的常量与镜像一致；三平台启动（QEMU/gem5/chipyard）到预期移交点；`arch` 代表集 PASS。
3. **可达 FAIL ≥2 路**：① 故意把 `HMON_OFF` 改错 ⇒ 启动失败/签名不符；② 去掉 8 字节对齐 ⇒ 构建器断言红。
4. 下游旧引用：`grep -rn "0xE000\|0x1F00\|image index table"` 在 `tests/**`/`components/**`/`tools/**`/`idl/**` 只剩历史任务书/归档（列出白名单）；非历史命中 0。
5. 门控：`check-patch-tree`（相关组件段 0 problem）、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` 真实 rc=0。
6. 不提交 git；完成区 ≤30 行；不写运行期路径；数字现场派生。

## 约束

- 独立 `git worktree`（分支 = 任务号）；`components/chipyard` 用 `private_source.sh chipyard m22-testcases-001` 私有树；补丁只由私有树 `make_patch` 导出。
- 不改 `spec/`/ADR（已定稿）；不改历史任务书/归档。
- 不接板；板上冒烟留给平台任务。
- 与 `m22-fpga-001` 的 `power_vast.S` 候选改动**不合并**：本任务以 master 为基线，fpga-001 的该文件候选由本任务接管（收尾时在完成区说明）。

## 待裁定

- 段常量注入用 `--defsym` 还是生成 `.inc`/头文件：默认 `--defsym`，若 objcopy/链接器限制则改用生成头，写完成区。
- Vast smon 是否仍由 hmon 搬移（spec-001 默认是）；若改 power 直搬，先写待裁定。

## 完成区

**测试结果**（返工后）：运行期证据目录内 `run.sh` rc=0、PASS=24/FAIL=0（默认段 13 + 注入段 5 + 门控 6）；`make check-arch-smoke` **rc=0**（[2/3] 25-service PASS、[3/3] 36/36）。QEMU arch smoke 11/11、step5 链探针 8/8、PTW carrier 36/36；gem5 Tiny hmon 304 项、gem5 arch smoke 3/3；chipyard Vast **2/2**（arch-ptw-006、arch-hart-004，私有树仿真器）；K0 99/99、integ007t 75/75、Tiny 握手 27/27、re-arm 17/17、inst-exit 9/9。
**修改文件**：`Makefile`；`tools/testcases/arch/{build_step5_bootrom,build_tiny_bootrom,min_rom_probe_integ046t,min_rom_probe_integ007t}.py` + `README.md`；`tests/ee-tiny/{cfx_power_tiny.S,cfx_power_tiny.lds}`；`tests/ee-vast/{power_vast.S,power_vast.lds,hmon_k0_vast.S,smon_vast.S,README.md}`；`tests/unit/{gem5/check_tiny_hmon.py,gem5/tiny_hmon/expected.yaml,gem5/tiny_hmon/tiny_hmon.S,host/check_board_rearm.py,linux/check_k1.py}`；`tools/qemu/k0_boot_probe.py`；`idl/tools/{idl_exec.py,idl_qemu_trace.py}`；`components/chipyard/README.md` + bootrom hex/build.sbt/DadaoConfigs/WumingParams/DadaoSparseBootROM/WumingDecoder 补丁；`components/gem5/patches/.../fs_workload.hh.patch`（均从私有树 `make_patch` 重导出）。
**验收结果**：
- 镜像现场对账：Tiny power@0(1080)/hmon@0x438(1568)；Vast step5 power@0(128)/hmon@0x80(344)/smon@0x1d8(1016)；RTL Vast power@0(204)/hmon@0xd0(1568)/smon@0x6f0(1016)；段偏移 8 字节对齐、尾部零；Tiny/Vast `--check-hex` PASS；按 layout 常量独立重链**无掩码**逐字节相等。
- 固件：Vast power 按 `HMON_*`/`SMON_*` 复制 hmon/smon，K0 hmon 按 `SMON_*` 复制 smon；表读取/校验/ELF loader 删除；Tiny `VERSION(+0)`/`MAILBOX(+0x100)` 放核握手保留。
- **B1**：`Makefile` 的 `[2/3]` 删除本任务新增的 `--bootrom-image`，恢复 master 形式（脚本自建/默认 canonical ROM）；`make check-arch-smoke` 亲跑 **rc=0**。
- **B2**：清掉活补丁注释中的旧表表述（chipyard `build.sbt`/`DadaoConfigs`/`WumingParams`/`DadaoSparseBootROM`/`WumingDecoder`、gem5 `fs_workload.hh`），从私有树重导出。`grep -rni "0xE000|0x1F00|image index table" tests components tools idl` 现场 **25 行** = changelog 历史 5 + 无关算术/opcode/PTW 载荷/syscall 20；BootROM 表相关**非历史命中 0**。
- 门控 rc=0：`check-patch-tree`（`DADAO_SOURCE_ROOT`=私有 chipyard+gem5 树）、`check-tests-index`、`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks`；另 `check-index-blobs`/`check-idl-parse`/`check-idl-sync`/`check-idl-exec-anchor`/`check-component-changelog` 均 0。
- 注入：`--inject-power-hmon-off-delta 256` ⇒ 镜像可建、QEMU 链 FAIL；`--inject-unaligned` ⇒ 构建器 rc=1 且点名 `spec/Kaiwu §6.1`；恢复默认后链 PASS。
**新发现/坑**：注入常量改变段长（K0 hmon 592→600），两遍/定点重链必须迭代；RTL power 也消费 `SMON_*`，漏注入会导致 smon 复制长度 0 死循环（已修）；`objcopy` flat 段长度不必 8 对齐，构建器补零到下一段对齐偏移；`min_rom_probe_046t` 不消费外部镜像，`[2/3]` 不应传 `--bootrom-image`。
**遗留问题**：F2 默认共享 chipyard 仿真器（未重 elab）对 canonical 新镜像漂移，`make check-arch-smoke-chipyard` rc=2（ISS-429）；私有树重建仿真器 2/2 PASS，合并后须按主会话流程重 elab/Verilator。`power_vast.S` 由本任务接管，`m22-fpga-001` 候选未合并；历史 changelog 仍保留旧表表述（白名单）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| RTL power 也消费 `SMON_*`，builder 只给 hmon 注入 ⇒ smon 复制长度 0 死循环 | ✅已修 | `build_step5_bootrom.py` 的 power defsym 加 `SMON_OFF/SIZE/TARGET` | chipyard Vast 3/3 PASS；`power_copy_smon` 前 size=0x3f8 |
| 段尺寸误要求 8 对齐；power 204 B 时下一段偏移 208 被拒 | ✅已修 | 只要求段**偏移** 8 对齐（非 power 段尺寸补零对齐） | 全镜像构建 + 证据 `layout_check` |
| Tiny/K0 相关测试用未注入常量的 power ELF 取 `boot_magic_trap` 符号 ⇒ IP 差 4 | ✅已修 | `check_tiny_hmon`/`integ007t` 用 layout 常量重链 power 取符号 | gem5 304 项、integ007t 75/75 |
| `idl_exec` 去掉表解析时误删 hmon 预装，直接 ELF 入口的板级用例失 hmon | ✅已修 | 改为按 `<image>.layout.json` 预装 hmon flat 段 | `check_board_inst_exit` 9/9、re-arm 17/17 |
| 两遍链常量跨立即数宽度会改段长（592→600） | ✅已修 | step5 定点迭代 `(hmon_off,hmon_size,smon_off)`；Tiny 加收敛断言 | K0 构建/99 项探针 PASS |
| `make check-arch-smoke` 复合目标读到探测脚本旧文件视图 | ⏸延后（环境） | 不改脚本；证据 `run.sh` 按三组子命令分别跑 | 11/11 + 8/8 + 36/36 直跑 PASS |

### 第 1 轮 reviewer 验收

**重跑记录**（均仓库根、相对路径；证据取自运行期证据目录内的 `run.sh` 及其日志）
- 主工作树执行 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`，退出 2（ISS-left-019 判据成立）。
- 任务 worktree 执行 `run.sh` ⇒ `PASS=24 FAIL=0`、`RC=0`（16:28:37→16:29:06），与完成区 24/0 一致。
- 镜像独立核：Tiny power@0(1080)/hmon@0x438(1568)；Vast power@0(128)/hmon@0x80(344)/smon@0x1d8(1016)；offset 全 8 对齐、段连续、尾部全零；`--check-hex` 两侧 rc=0。
- 独立重链（直调 llvm-mc/ld.lld/objcopy、**不套 trap 掩码**）：Tiny power/hmon + Vast power/hmon/smon 共 5 段 `exact_equal=True diffs=0`。
- 三平台：QEMU smoke 11/11、step5 探针 8/8、PTW carrier 36/36、gem5 Tiny hmon 304 项、integ007t 75/75 全 rc=0；chipyard 指私有树仿真器 `check-arch-smoke-chipyard` ⇒ `PASS (2 case(s); Vast RTL)` rc=0。
- 注入：`--inject-power-hmon-off-delta 256` ⇒ 镜像可建 + 探针 `FAIL chain_basic`（0/1 passed）；`--inject-unaligned` ⇒ `FAIL: hmon offset 0x84 is not 8-byte aligned (spec/Kaiwu §6.1)`；回默认 ⇒ `PASS chain_basic`（1/1）。
- 纪律：`git rev-list master..HEAD`=0；`git status -uall` 25 行 = 完成区 24 交付文件 + 任务书（逐项相符）；`spec/` 与 ADR 零改动；任务书无运行期路径；`power_vast.S` 接管成立（m22-fpga-001 的该文件候选仍是其工作树内未提交改动，master 无此改动）。

**阻断**
- B1 门控退出码：我亲跑 `make check-arch-smoke` ⇒ `RC=2`，`[2/3]` 行报 `min_rom_probe_046t.py: error: unrecognized arguments: --bootrom-image …`。该 `--bootrom-image` 是**本任务 Makefile 新增**（master 行无此旗标）；我单独跑 `min_rom_probe_046t.py --qemu …` ⇒ `RESULT: PASS` rc=0（25 服务全过），该脚本自建 ROM、从不消费外部镜像。
- B1 定性：**实现问题，非"make 旧文件视图/会话环境"**——确定性参数不匹配，`[1/3]` 11/11 与 `[3/3]` 36/36 我均单独跑通，唯一断点就是新增旗标；完成区该条的归因与所点脚本名（integ046t）均与实测不符。修法：删该旗标回到 master 形式，或改指真正接受 `--bootrom-image` 的探针。
- B2 验收 4「非历史命中 0」不成立：`grep -rni "0xE000|0x1F00|image index table"` 于 `tests|components|tools|idl` 现场 38 行；扣 changelog 5 行 + 算术/opcode/syscall/PTW 载荷 20 行后，**仍有 13 行落在活的组件补丁注释**（build.sbt 3、DadaoConfigs 5、DadaoSparseBootROM 1、WumingDecoder 1、WumingParams 2、fs_workload 1），另 build.sbt 换行 1 处、`min_rom_probe_integ046t.py` 文档串 1 处因换行绕过逐行 grep。
- B2 影响面：三处仍引用 m22-spec-001 已删除的 `spec/Kaiwu「image index table（两 profile 共用格式）」`；均注释、无行为影响，但完成区白名单（changelog + tests/inst 算术）未覆盖 ⇒ 白名单不完整、计数为假。

**非阻断 finding**
- F1 完成区「chipyard Vast 代表集 3/3」：`smoke_platforms` 含 chipyard 者现场派生为 **2** 例（arch-ptw-006、arch-hart-004），我跑得 2/2 ⇒ 应改 2/2。
- F2 默认共享仿真器下 `check-arch-smoke-chipyard` rc=2（ISS-429 内嵌 BootROM 与 canonical 漂移 4635 B；共享树单写者，须合并后重 elab），完成区未披露该默认路径为红。
- F3 `run.sh` 的 power 对比对**全部 trap 指令**打掩码（不只 trap magic）；实测不打掩码亦逐字节相等 ⇒ 掩码可收窄。
- F4 `min_rom_probe_integ046t.py` 文档串仍称期望取自 INTEG-046t「image index table, ELF checks」，与无表现状不符。

**判决：Needs Revision** —— B1（门控退出码，本任务引入、确定性复现）、B2（验收计数 + 完成区数字不实）。

### 第 2 轮 engineer 返工

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| B1 `make check-arch-smoke` rc=2 | ✅已修 | `Makefile` `[2/3]` 删除本任务新增的 `--bootrom-image`（恢复 master 形式）；`[3/3]` 同步去掉新增 `--bootrom` | 亲跑 `make check-arch-smoke` **rc=0**（25-service PASS、36/36） |
| B2 活补丁注释 13 处旧表表述 | ✅已修 | chipyard `build.sbt`/`DadaoConfigs`/`WumingParams`/`DadaoSparseBootROM`/`WumingDecoder`、gem5 `fs_workload.hh` 从私有树改注释并 `make_patch` 重导出 | `grep -rni` 25 行 = changelog 5 + 无关算术/opcode/PTW 载荷/syscall 20；BootROM 表相关非历史 **0** |
| F1 chipyard 3/3 应为 2/2 | ✅已修 | 完成区改为 2/2（arch-ptw-006、arch-hart-004） | 私有仿真器 2/2 PASS |
| F2 默认共享仿真器红 | ⏸披露 | 不改共享树（单写者）；私有树重建后 2/2 | 默认 `check-arch-smoke-chipyard` rc=2（ISS-429 漂移 4635 B），已写入完成区遗留 |
| F3 run.sh 掩码过宽 | ✅已修 | 删除 power 段掩码，改为 `assert a == b` 逐字节比 | `run.sh` 24 PASS/0 FAIL |
| F4 探针文档串旧表 | ✅已修 | 文档串改为 flat 段/构建期常量、0xB7，删除表/ELF 描述 | grep 0；`--help` 正常 |

### 第 2 轮 reviewer 验收（只验返工项）

**重跑记录**（仓库根、相对路径；证据取自运行期证据目录内的 `run.sh` 及其日志）
- **B1** `make check-arch-smoke` ⇒ `check-arch-smoke: PASS (level=smoke representative set + 25-service + ptw/tlb carrier)`，**RC=0**（16:52:37→16:53:44；[1/3] 11 case PASS、[2/3] `RESULT: PASS` 25 服务、[3/3] `36/36 checks passed`）。
- B1 源核：`grep -- "--bootrom-image" Makefile` ⇒ NONE；`_locked-check-arch-smoke:` 整块与 master `diff` ⇒ **IDENTICAL**；`min_rom_probe_046t.py --qemu …` 单跑 `RESULT: PASS` rc=0。`[3/3]` 去掉的 `--bootrom` 缺省即 canonical step5 镜像（`test_artifacts_dir/bootrom/step5/bootrom_step5.bin`），无行为差异、非弱化。
- **B2** 现场 `grep -rniE "0xE000|0x1F00|image[[:space:]]+index[[:space:]]+table" tests components tools idl` ⇒ **25 行** = changelog 5 + 无关 20（case-ledger 4、tests/inst 6、inst-signature 3、gem5 decode-negative 4、linux syscall 2、PTW 载荷 1）；跨行正则全量扫描 31 处命中，全部落在 changelog/算术/opcode/syscall/PTW，**BootROM 表相关非历史 0**。
- B2 点名 13 处逐文件复核 ⇒ 全 **0**；六补丁 `git diff` 被改行中**非注释行 = 0**、hunk 头行数自洽（inconsistent hunks: 0）；已删除 spec 小节名仅剩历史任务书 1 处（豁免）。白名单（changelog 历史 + 无关算术/opcode/syscall/PTW）完整合理。
- **F3** `run.sh` 的 power 比对已是 `assert a == b, "power bytes != fresh link…"`（trap 掩码已删）；亲跑 ⇒ **`PASS=24 FAIL=0`、RC=0**（16:55:52→16:56:27），含 `inject … boot chain FAILS` / `inject-unaligned … spec/Kaiwu §6.1` / `restore … PASS again` 三条真实红-还原。
- **F1** 完成区 chipyard **2/2**（arch-ptw-006、arch-hart-004）；我亲跑 `check-arch-smoke-chipyard CHIPYARD_SIM=<私有树仿真器>` ⇒ `PASS (2 case(s); Vast RTL)` **RC_PRIVATE=0**；`smoke_platforms` 含 chipyard 者现场派生确为 2 例。
- **F2** 默认共享仿真器 `check-arch-smoke-chipyard` ⇒ **RC_DEFAULT=2**，两例均 `⇒ 固件变更后未重跑 elab/Verilator`（ISS-429 内嵌 BootROM 漂移）；已写入完成区「遗留问题」。结论成立：共享树仿真器未重 elab，非新镜像功能失败（共享树单写者，合并后按主会话流程重 elab）。
- **F4** `min_rom_probe_integ046t.py` 文档串已改（`spec/Kaiwu §6.1/§6.2 … no table`、`table/ELF codes 0xB1-0xB6 were removed by m22-testcases-001`），该文件 grep 0。
- **纪律** `git rev-list master..HEAD`=0；`spec/`、ADR 零改动；`git status -uall` 31 行 = 30 交付 + 任务书，与完成区「修改文件」逐项对账 **30/30 覆盖**；未接板；`power_vast.S` 接管说明仍成立；第 1 轮审阅记录未被改写。

**阻断项**：无。**非阻断 finding**：F2 默认共享仿真器仍红（已披露，合并后重 elab 归主会话流程）；`run.sh` 内 `PRIV=` 仍写绝对路径（运行期脚本，门控不扫）。

**判决：Accepted** —— B1/B2/F1/F3/F4 我的亲跑与源核全部通过；F2 披露与定性成立。


