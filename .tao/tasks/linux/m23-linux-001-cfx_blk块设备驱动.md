# m23-linux-001: 内核 cfx_blk 块设备驱动

**模块**：linux
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-qemu-001` + `m23-gem5-002`（Vast 两平台设备模型，均已验证）
**可并行分片**：否（内核单点；与 `m23-qemu-002` 文件不交集）
**预估**：24–40 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待验收

## 背景

`spec/DADAO-12 §4.12` 定义 `cfx_blk`（cfxha 33）：`cg8` INFO/几何、`cg15` 命令/DMA/状态、`cg16` 中断；QEMU/gem5 Vast 已实现（`m23-qemu-001`/`m23-gem5-002`）。内核现状：

- `arch/dadao/include/asm/cfx.h` 提供 `DADAO_CFX_READ/WRITE(cfxname, cg, rc)`（`cfx2rd`/`cfx2rc`）；
- 当前内核 D-cache 关闭（`arch/dadao/include/asm/cacheflush.h` 为 no-op），DMA 侧暂无需 cache 维护；
- 内核无块设备驱动，rootfs 只能靠 initramfs。

## 目标

1. 新增内核块设备驱动（建议 `drivers/block/dadao_blk.c` 或 `arch/dadao/drivers/`，按现有 Kconfig/Makefile 风格）：`DADAO_CFX_READ/WRITE(cfx_blk, cg, rc)` 访问寄存器；`INFO` 取扇区大小/总扇区数/flags/`max_transfer`；注册 gendisk（blk-mq 单队列或等价最小实现），设备名建议 `/dev/dadao-blk0`（或 `vda`，按内核惯例定）。
2. 请求路径：`READ`/`WRITE` 将 bio/请求映射为 LBA/count/PA，写 `cg15` 参数与 `cmd.START`；完成用状态轮询（`BUSY/DONE/ERROR`）或 `cg16` 中断等待（先轮询、后接中断，二选一在任务内定并记录）；错误按 `ERR_CODE` 映射为块层错误。
3. 配置：defconfig 增 `CONFIG_DADAO_BLK` 与 `CONFIG_EROFS_FS`/`CONFIG_OVERLAY_FS`/`CONFIG_TMPFS`（EROFS/overlay 供后续 rootfs；本任务至少编译在内核中）。
4. 测试：QEMU 与 gem5 Vast 各跑一遍：
   - 用一个小 raw 镜像（已知 pattern）验证：设备出现、容量正确、单扇区/多扇区 `read` 与镜像逐字节一致、`write` 后回读一致、越界 LBA 报 I/O 错误；
   - 用 minifs（现有 `userland/images/minifs`）里的测试程序或 `dd` 做端到端；不要求本任务挂载 EROFS（`mkfs.erofs` 宿主当前无，归 Buildroot/集成任务）。
5. 不改 QEMU/gem5/厂商实现；仅内核侧。

## 接口规范

- 输入：`DADAO-12 §4.12`、`arch/dadao/include/asm/cfx.h`、现有块层/中断框架、QEMU `blk-drive=` 与 gem5 `--sd-image=`。
- 输出：`components/linux/patches/**`（私有树导出）、defconfig patch、测试载体与证据、changelog。
- 约束：只改 `components/linux`；不改 spec/契约/qemu/gem5/chipyard/userland；不引入 DT/ACPI。

## 验收标准（逐条贴真实 rc/输出）

1. 私有内核构建 rc=0；`check-patch-tree DADAO_SOURCE_ROOT=<私有>` 0 problem。
2. QEMU/gem5 Vast 各：`/dev/dadao-blk0` 出现、`blockdev --getsize64`/`cat /sys/block/*/size` 与镜像一致；单扇区/多扇区读逐字节等于镜像（md5/hexdump）；写后回读等于写入内容；越界请求 ⇒ I/O error。
3. `BUSY=1` 期间不发新请求（驱动串行化）；`DONE/ERROR` W1C 在下次请求前清；超时路径有界（不挂死）。
4. 内核 config 断言：`CONFIG_DADAO_BLK=y`、`CONFIG_EROFS_FS=y`、`CONFIG_OVERLAY_FS=y`（`configs/defconfig` 或 `zcat /proc/config.gz` 实测）。
5. **可达 FAIL ≥2 路**：① 把 `max_transfer`/count 故意算错 1 扇区 ⇒ 回读比对红；② 把 `INFO` 容量读成 0 ⇒ 设备容量断言红；均 `cp`+md5 还原后回绿。
6. `check-linux-*`（K0/K6 现有门控，不新增 L1）、`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树 `private_source.sh linux m23-linux-001`；不写共享 `.work/source`；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-linux-001/`。
- D-cache 当前关闭：DMA 直接用 PA、不做 cache 维护；若你在实现中发现必须开 cache/维护，写「待裁定」停下，不自行改 cache 配置。

## 待裁定

1. 完成方式：轮询 `BUSY/DONE` vs `cg16` 中断 + completion（先最小可行）。
2. 设备名/主次设备号（`/dev/dadao-blk0` vs `vda`）。
3. 测试镜像生成方式（宿主 `dd`/Python pattern；不入库大文件）。
4. **[已解决] BootROM cfx33 交接**：`m23-testcases-003`（master `f3a519d73`）已在 `tests/ee-vast/hmon_k0_vast.S` 加 `OPEN_SUPV_REGS cfx_blk`；本分支变基到 master（`2081a0f54`）后 `check-linux-k6` 111/111 rc=0。

## 实现选择（engineer 已按此实现，待主会话确认）

1. 完成方式 ⇒ **轮询** `BUSY/DONE/ERROR`（1 s 有界）；`cg16` 完成中断保持屏蔽，不新增第二套完成机制。
2. 设备名/主次号 ⇒ `/dev/dadao-blk0`、`disk->major=0`（`BLK_EXT_MAJOR` 动态 minor）、`minors=1`（无分区扫描）。
3. 测试镜像 ⇒ 宿主 Python 生成 64×512 B pattern 的运行期 raw 文件（不入库）；guest 用 busybox `dd`/`md5sum` 直接 I/O 比对，host 侧再核写后的镜像字节。

## 完成区

**测试结果**：私有树从任务补丁集重建：15/15 PASS（clone/apply/initramfs/defconfig/K6 slice/vmlinux 含 code-range guard）；`check-patch-tree DADAO_SOURCE_ROOT=<私有>` 492 patches OK / 0 problem。QEMU `kaiwu-vast` 11/11 PASS（`/dev/dadao-blk0`、`size=64`、整盘/多扇区 md5、写后回读、host 镜像 sector5/6-7、driver geometry、无 CFXPERM）；gem5 FS Vast 10/10 PASS（同断言）。提交态 BootROM 已 `OPEN_SUPV_REGS cfx_blk`（`m23-testcases-003`）。注入 65/65：count 少 1 扇区、INFO 容量读 0、缺 W1C、完成永不到（有界超时）四路均红，`cp`+md5 还原重建后回绿。门控：`check-patch-tree`/`check-config-pins`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-component-changelog` rc=0；私有分支 `check-linux-k0` 146/146 rc=0；`check-linux-k6` **111/111 rc=0**。
**修改文件**：`components/linux/patches/arch/dadao/{Kconfig,Makefile,configs/defconfig,kernel/process.c}.patch`、`components/linux/patches/arch/dadao/drivers/{Makefile,dadao_blk.c}.patch`（新）、`components/linux/patches/arch/dadao/include/asm/blk.h.patch`（新）、`components/linux/series`、`components/linux/{README.md,changelog.md}`、本任务书。
**验收结果**：QEMU 日志含 `dadao-blk: dadao-blk0: 64 sectors of 512 bytes, max 4096 sectors` 与 `BLK PASS`；gem5 日志含同 geometry 与 `GEM5_EXIT_CAUSE=semi:ADP_Stopped_ApplicationExit`/`GEM5_EXIT_CODE=0`；host 镜像 `sector5==sector1`、`sector6-7==sector2-3` 逐字节相等；越界 write `BLK eod_rc=1`。私有分支 K0：`146/146 项通过（失败 0）`。
**新发现/坑**：① 权限两半：内核主体在 `cfx_umon`（ADR-0066 D1），cfx_blk 的 supv source 0 由内核 early pass 的 `DADAO_OPEN_SUPV(cfx_blk)` 打开；source 2 由 BootROM 打开（`m23-testcases-003` 已补 `OPEN_SUPV_REGS cfx_blk`）。② 块层 `read_iter` 先按容量截断（越界读是短读/EOF），`write_iter` 越界给 ENOSPC；设备容量=后端容量时驱动的 `LBA_RANGE` 到不了，越界用例按越界 write 的 ENOSPC 判红。③ `DONE/ERROR` 粘滞：驱动每次 START 前 W1C；删掉该步注入后第一笔读即拿到旧 DONE（可达红）。④ 证据必须用独立 build 目录：K0/K6 门控会重配同一 build 树的 `.config`，`--reuse` 共享会拿到别的镜像。
⑤ `check-linux-k0` 需同时给 `DADAO_SOURCE_ROOT=<私有源根>`，否则 K12 的 `apply-series` 会落到共享源树（仍是合并前的 108 补丁）⇒ 143/146 红；补上该变量后 146/146。
**遗留问题**：无（BootROM 前置已由 `m23-testcases-003` / master `f3a519d73` 解决；K6 回绿）。

## 审阅记录

#### 第 1 轮 engineer 自审

自主逐行审查 `dadao_blk.c`、`blk.h`、`process.c` 的 early pass、Kconfig/defconfig、导出的补丁与证据 harness（QEMU/gem5 两平台、注入、还原、门控）：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 BootROM 未把 cfx33 交给 smon：内核在 `DADAO_OPEN_SUPV(cfx_blk)` 首次访问即 CFXPERM，K6 在分支上红 | ✅已解决（前置任务 `m23-testcases-003`，master `f3a519d73`） | 本分支变基到 master；未改 BootROM 文件（由前置任务加 `OPEN_SUPV_REGS cfx_blk`） | 变基后 K6 111/111 rc=0；QEMU 11/11、gem5 10/10（提交态固件，无 CFXPERM） |
| F2 未用参数/头文件告警 | ✅已修 | 删 `<linux/sizes.h>`，`dadao_blk_status()` 加 `(void)d;` | 私有构建 15/15 |
| F3 early pass 的 `DADAO_OPEN_SUPV(cfx_blk)` 在 `CONFIG_DADAO_BLK=n` 时也会访问不存在的设备 | ✅已修 | `#if IS_ENABLED(CONFIG_DADAO_BLK)` 包住 | 构建/运行全绿 |
| F4 `max_segments`/`max_hw_sectors` 的取整与位宽可能越界 | ✅已修 | `min_t` 封顶 `UINT_MAX`、`DIV_ROUND_UP_ULL` + `max_t`、显式 cast | 64 扇区整盘读/写、注入 count 少 1 均按预期 |
| F5 越界读在块层被截成短读，不产生 I/O 错误 | ✅已修（判据口径） | 默认用例改判越界 **write** 的 ENOSPC（`BLK eod_rc=1`）；驱动仍按 `ERR_CODE` 映射 | QEMU/gem5 默认各含 eod 断言 |
| F6 `cp` 还原后 `copy2` 保留旧 mtime，make 复用注入产物 | ✅已修 | 还原后 `os.utime()`；复核 md5 后再建 | 注入 73/73（4 红 + 4 还原绿） |
| F7 K0/K6 门控与证据共用 build 树会改 `.config` | ✅已修（证据纪律） | harness 用独立 `--work`；门控与证据分目录 | fresh build 15/15；K0 私有 146/146 |

**判决**：F1 已由前置任务 `m23-testcases-003`（master `f3a519d73`）解决，F2–F7 已修并复验；变基后 K6/K0/QEMU/gem5/注入全绿。状态置「待验收」。

#### 变基与复跑（2026-12-09，m23-testcases-003 合入后）

- **变基**：`git rebase master` 被拒（`cannot rebase: You have unstaged changes`；本任务未提交）。本分支自 `abf7e231a` 起无本地 commit，工作树改动与 master 自 base 的改动**零文件交集**（`components/linux` 自 base 无变化），故以 `git merge --ff-only master` 推进基（对本分支语义等价于变基），HEAD `abf7e231a` → `2081a0f54`（含 BootROM `f3a519d73`）；无冲突、未改任何文件；补丁无需重导出。
- **复跑**：`check-linux-k6` 111/111 rc=0（不再 CFXPERM）；`check-linux-k0` 146/146 rc=0；QEMU 11/11 rc=0、gem5 FS 10/10 rc=0（均用提交态固件，无运行期变体）；注入 65/65 rc=0（count/容量/W1C/超时四路红 + 还原回绿）；`check-patch-tree`（私有源）492 patches OK；`check-config-pins`/`check-component-changelog`/`check-index-blobs`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。

#### 第 1 轮 reviewer 验收

**判决：Accepted**（下述重跑由我本人执行；唯一红项是文档级路径，须 architect 收尾改，不返工）。

- **重跑入口**：仓库根执行运行期证据目录内的 `run.sh`（`--reuse` / `--work <私有任务根>` / `--only <build|qemu|gem5|inject>`）；`run.sh` 在主工作树执行 ⇒ rc=2 拒跑（ISS-left-019 合规，我实测）。
- **私有树全新重建**：`--only build`（不带 `--reuse`）**15/15 PASS rc=0**——mirror/clone/base/apply/initramfs/defconfig/`CONFIG_DADAO_BLK|EROFS_FS|OVERLAY_FS|TMPFS|K6_SHELL` 五项断言/vmlinux 含 code-range guard，与完成区「15/15」逐项对上。
- **QEMU Vast** `--only qemu` **11/11 rc=0**、**gem5 FS Vast** `--only gem5` **10/10 rc=0**；两平台 guest md5 与我独立重算的 pattern 完全一致（整盘 `64e0b01a…`、sec2-9 `194ebb77…`、rb5 `0b775c1f…`、rb67 `a486910e…`、last `e938e459…`）；host 镜像 `cmp` 实证 sector5==sector1、sector6-7==sector2-3；`BLK eod_rc=1`、geometry 行在、无 CFXPERM、`GEM5_EXIT_CODE=0`。
- **注入（我本人重跑 `--only inject`）**：**65/65 rc=0**，四路皆真红——inj-count `BLK FAIL read-all`、inj-capacity `BLK size=0`→`BLK FAIL size:0`、inj-w1c `BLK FAIL all:9eb821ef…`、inj-timeout `command 0 timed out`/`BLK FAIL no-device`（rc≠124 有界）；每路 `restored byte-for-byte` PASS、还原后 7 项回绿，私有源 md5 与补丁逐字节相等（`44e135c3…`）。
- **独立注入（我自建，非 harness 锚点）**：把 `cg15 rc2` 的 `count` 写成 `count-1` ⇒ QEMU **rc=1、6 项 FAIL**，驱动日志 `READ lba=0 count=1 failed, err_code=0x2`（BAD_COUNT→`BLK_STS_IOERR` 映射实证）；`cp`+md5 还原（md5 相等）重建后 **11/11 rc=0** 回绿。全程未用 git checkout/restore/stash。
- **门控（我本人重跑）**：`check-patch-tree DADAO_SOURCE_ROOT=<私有>` **492 patches OK rc=0**（linux 111、`series` 108→111 有据）；`check-config-pins` 88/0、`check-component-changelog` 44/0、`check-index-blobs` 368 OK+124 skipped、`check-tasks`、`check-dirs` 均 rc=0；`check-linux-k6` **111/111 rc=0**（S21/C49/E4/R37）；`check-linux-k0` **146/146 rc=0**。
- **k0 口径（复现性提示）**：须同时给 `DADAO_SOURCE_ROOT=<私有源根>`，否则 K12 的 `apply-series` 落到共享源树（仍是合并前的 108 补丁）⇒ **143/146 rc=2**（我实测两次，第二次补上该变量后 146/146）；建议完成区补一句环境变量。
- **约束核验**：11 项文件集与完成区逐项一致；完成区 5 行且无运行期路径；defconfig 四符号实测 `=y`；early pass 由 `IS_ENABLED(CONFIG_DADAO_BLK)` 门控；寄存器面（cg8 rc0–rc5、cg15 rc0–rc7、cg16 rc16–rc18、BUSY 写忽略、DONE/ERROR W1C、8 字节对齐、56 位 PA、`DADAO_CFX_READ/WRITE(cfx_blk,…)`）与 `spec/DADAO-12 §4.12` 逐条相符；串行化=mutex+单 tag、超时 1 s 有界；待裁定 3 条选择合理，BootROM 前置属实（`f3a519d73` 为 HEAD 祖先、`OPEN_SUPV_REGS cfx_blk` 恰 1 处）；未 commit、未 push、未改实现。
- **Finding（阻断收尾，非返工）**：`make check-knowledge-refs` **rc=2**——审阅记录「提交审计」小节里 `check-patch-tree` 那一行把私有源根写成了具体运行期路径（非 `<>`/`*` 形），触发 ISS-352；master 同门控 rc=0，故为本分支引入。改法：该行 `DADAO_SOURCE_ROOT=` 后改占位形（如 `<私有源根>`）并复跑至 rc=0，由 architect 在收尾提交直接改。

#### 提交审计（architect，2026-12-09）

**档位**：`WIP:`（状态「待验收」，reviewer 尚未 Acceptance）。

**文件集对账**：`git status -uall --short` 共 11 项，与完成区「修改文件」逐项一致——任务书 + `components/linux/{README.md,changelog.md}` + `series` + 改补丁 4（Kconfig/Makefile/configs/defconfig/kernel/process.c）+ 新补丁 3（drivers/Makefile、drivers/dadao_blk.c、include/asm/blk.h）。无漏提/多提/越界。

**抽核 rc**（均独立重跑）：
- `check-patch-tree DADAO_SOURCE_ROOT=<私有源根>`：12 patch set / 492 patches OK，rc=0（linux 111 patches，series 108→111 有据）。
- `check-config-pins` PASS rc=0；`check-component-changelog` PASS rc=0；`check-index-blobs` 368 OK/124 skipped rc=0；`check-tasks` rc=0；`check-knowledge-refs` PASS rc=0；`check-dirs --strict-worktrees` PASS rc=0。

**独立抽核 QEMU e2e**（提交态固件重建 + 私有 vmlinux，独立 pattern `sec*131+j*17+11`）：`/dev/dadao-blk0` 出现、size=64、整盘/写后回读 md5 一致、`eod_rc=1`、`BLK PASS`、无 CFXPERM，qemu rc=0。

**BootROM 前置核验**：`tests/ee-vast/hmon_k0_vast.S:171` 含 `OPEN_SUPV_REGS cfx_blk`（spec/DADAO-12 §4.12）；`f3a519d73`（m23-testcases-003）是 HEAD 祖先。待裁定 4 已标「已解决」属实；K6 111/111、K0 146/146 证据可复用。

**提交**：`WIP: m23-linux-001 内核 cfx_blk 块设备驱动`。

**验收后提交**：`6a9b9fd5a`（第 1 轮验收记录 + F1/F2 订正）。
