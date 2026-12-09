# m23-gem5-002: gem5 cfx_blk 设备模型（FS / Kaiwu-Vast）

**模块**：gem5
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-gem5-001`（`cfxAllocated[33]=true`）、`m23-qemu-001`（QEMU 参考语义与探针期望）
**可并行分片**：否（单组件；与 `m23-linux-*`/`m23-userland-*` 文件不交集）
**预估**：16–24 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待验收

## 背景

`spec/DADAO-12 §4.12` 定义 `cfx_blk`（cfxha 33）：`cg8` INFO/几何、`cg15` 命令/DMA/状态、`cg16` 中断；`INFO/READ/WRITE/FLUSH`；自带 DMA（PA 56 位、8 字节对齐）；`ERROR` + `ERR_CODE` 双位段。QEMU 侧已实现并通过 9 例探针（`m23-qemu-001`），gem5 侧现状：

- gem5 FS 的 cfx 模型在 `src/arch/dadao/{node_cfx.cc,tiny_cfx.cc}`，`NodeState` 保存 cfx 寄存器；`cfx_pmem` 的 DMA 用 `system->physProxy` 读写 PA + `NodeDmaEvent` 异步完成（`node_cfx.cc`）。
- `DadaoNodeCPU`（Vast）与 `cfxAllocated[33]=true`（`m23-gem5-001`）；但 `node_cfx` 尚未实现 cfx33 的寄存器与后端，访问会落 `CFXREG`。
- gem5 FS 配置 `configs/dadao/fs.py` 当前无块设备参数。

## 目标

1. `NodeState` 增加 cfx_blk 状态（`cg8` 几何、`cg15` 命令/参数/状态/错误、`cg16` irq），`node_cfx` 对 cfxha 33 的 `cfx2rd`/`cfx2rc` 按 `§4.12` 分派；Tiny 不实现（访问 ⇒ 未实现 cfx 语义）。
2. **后端**：gem5 FS 增加原始镜像参数（`configs/dadao/fs.py` 的 `--sd-image=<raw>`，plumb 到 `DadaoNodeCPU`/platform）；无参数 ⇒ `exist=0`、`INFO` 完成（`total=0`/`removable`），命令按 §4.12 判序报错。
3. `INFO`：从镜像文件大小派生扇区数（512 B 扇区）、flags（只读/可移除/写保护）、`max_transfer`；`READ`/`WRITE` 用 `physProxy` 在镜像与 PA 间搬 `count×512`，异步完成置 `DONE`/`ERROR`（复用 `NodeDmaEvent` 模式，新事件）。
4. `FLUSH`：完成后 `DONE`（无写缓存直接完成）。
5. `cg16`：完成置 pending bit0，按 `mask` 与现有异步源路径（`kAsync*Bit`/`cfx_hart`）通知；`BUSY=1` 期间 cg15 写忽略、`DONE/ERROR` W1C 规则按 spec。
6. 错误：请求错误（`BAD_CMD`/`BAD_COUNT`/`LBA_RANGE`/`DMA_ALIGN`/`PA_RANGE`/`PA_FAULT`）在 START 判定且不启动；介质错误（`MEDIA_FAULT`/`WRITE_PROTECT`/`NO_MEDIA`）；`ERR_CODE` W1C。
7. 探针：优先复用 `m23-qemu-001` 的 guest 语义（同一条 `min_rom_probe_m23qemu001` 的 ARM/ELF 载体）在 gem5 FS 上跑同一 9 类检查；若载体不可复用，新增最小 gem5 FS 探针（落 `tools/gem5/`），覆盖 INFO/READ/WRITE/FLUSH/BUSY/错误/irq/Tiny 对照。

## 接口规范

- 输入：`DADAO-12 §4.12`、`m23-qemu-001` 的实现与探针（语义参考，不复制实现）、`node_cfx` 的 cfx_pmem DMA/中断模式、`configs/dadao/fs.py`。
- 输出：gem5 组件补丁（私有树 `make_patch` 导出）、配置参数、探针、changelog。
- 约束：只改 gem5（`components/gem5`）；不改 spec/契约/qemu/chipyard/内核/userland；不改 `cfxAllocated` 内容（已由 `m23-gem5-001` 生成）。

## 验收标准（逐条贴真实 rc/输出）

1. 私有树构建 rc=0；`check-patch-tree DADAO_SOURCE_ROOT=<私有>` 0 problem，`series` 变化有据。
2. gem5 FS（Vast）用 `--sd-image=` 跑探针：`INFO` 几何、`READ` 读回与镜像逐字节一致、`WRITE` 后读回、`FLUSH`、`BUSY` 写忽略、六类请求错误、无后端、`cg16` mask/异步进入、Tiny 无 33。
3. 与 QEMU 同语义：同一条探针在两平台期望值一致（贴两侧输出）；差异（若有）逐条解释。
4. `cfxAllocated[33]=true`/`[34]=false`（静态/编译期）；`check-gem5-decode`、`check_b6` rc=0。
5. **可达 FAIL ≥2 路**：① 去掉 `node_cfx` 的 33 分派 ⇒ 探针 `info` 红；② DMA 长度算错 1 扇区 ⇒ 读回比对红；均 `cp`+md5 还原后回绿。
6. `check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-case-ledger` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树 `private_source.sh gem5 m23-gem5-002`；不写共享源树；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-gem5-002/`。
- `configs/dadao/fs.py` 新增参数的默认值必须保持现有行为（无 `--sd-image` 时与今天一致）。

## 待裁定

1. 后端实现方式：`DiskImage`/`SimpleDisk` SimObject vs `node_cfx` 内直接以文件 IO + `physProxy`（最小可行）；若选后者，`fs.py` 只传路径。
2. 探针载体：复用 QEMU guest ELF vs 新增 gem5 FS 最小探针。
3. `max_transfer` 的 gem5 侧取值（文件大小/固定上限）。

## 完成区

**测试结果**：私有树 `build_gem5.py --jobs 32` rc=0；gem5 FS 探针 9/9 PASS，QEMU 参考同一 9 个 guest 镜像 9/9 PASS（INFO 几何 / READ 逐字节 / WRITE+READ+FLUSH / BUSY 写忽略 / 六类请求错误 / 无后端 / cg16 mask+异步进入 / Vast trap+escape cfx33 / Tiny cfx33）；`check-patch-tree`（私有源根）489 patches OK、0 problem；`check-gem5-decode` 263/263 + 391/391 + 30/30 + 2/2 rc=0；`check_b6` 30/30 rc=0；`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-case-ledger` rc=0。
**修改文件**：`components/gem5/patches/{configs/dadao/fs.py,src/arch/dadao/{DadaoFsWorkload.py,fs_workload.cc,fs_workload.hh,isa.cc,node_cfx.cc,node_cfx.hh,tiny_cfx.cc}}.patch`（私有树 `make_patch.py` 重导出，`series` 113 不变）、`components/gem5/{README.md,changelog.md}`、`tools/gem5/check_cfx_blk_m23gem5002.py`（新）、`tools/gem5/check_node_cfx_m20.py`（cfx33 已实现，删去「33 ⇒ CFXREG」旧断言）、`.tao/tasks/gem5/m23-gem5-002-cfx_blk设备模型.md`。
**验收结果**：运行期证据目录内的 `run.sh` rc=0：默认段 9/9；注入①去掉 `kCfxhaMap` 的 33 ⇒ `info` 红（PROBE rc=1）；注入②DMA 长度少 1 扇区 ⇒ `read_matches` 红（exit=0x41）；两路均 `cp`+md5 还原重建后回绿（`info`/`read_matches` rc=0），私有源 `git status --porcelain` 为空。
**新发现/坑**：① 去掉 33 分派后 `cfx2rd` 升 CFXREG，重入 hmon prelude 未到达断言，探针以超时判红（仍是可达 FAIL，restore 回绿证明因果）。② `.work` 是主工作树软链，SCons 以 cwd 字符串作签名：证据脚本须 `realpath` 私有源路径，否则全量重建（本次踩到并修复）。③ `min_rom_probe_integ049t.py::unimpl_cfx` 仍以 cfx33 作「未实现 cfx」对照（m23-qemu-001 遗漏），33 现已在 QEMU/gem5 实现；该探针不在当前自动门控，建议另立 follow-up 改 cfx1。④ 无后端 READ 依 §4.12 判序先报 `LBA_RANGE`（非 `NO_MEDIA`），gem5 与 QEMU 同口径。
**遗留问题**：三条「待裁定」按最小可行实现、待主会话确认（见下）；`integ049t` 陈旧对照建议另立任务。

**待裁定（已按最小可行实现，待确认）**：① 后端 = `node_cfx` 内文件 IO + `physProxy`（非 SimObject），`fs.py` 只传 `--sd-image` 路径；② 探针载体 = 复用 `m23-qemu-001` 的 9 个 guest 构造（`check_cfx_blk_m23gem5002.py` 只换启动路径），未另写 guest；③ `max_transfer` = 固定 4096 扇区（与 QEMU 后端硬上限一致，不随镜像大小变）。

## 审阅记录

#### 第 1 轮 engineer 自审
自主逐行审查 `node_cfx.{hh,cc}`、`tiny_cfx.cc`、`isa.cc`、`fs_workload.*`、`fs.py`、探针与 `run.sh`：
- 逻辑：START 判序（请求段先、介质段后）、`BUSY` 写忽略、DONE/ERROR 粘滞 W1C、`INFO` 刷新几何、无介质各命令行为均对照 `§4.12` 与 QEMU 实现逐项核对；边界（count=0/超 max、LBA 溢出、PA 56 位上界、非对齐、RAM 外）均实测。
- 设计：`NodeBlkState` 只加一成员，`cfx` 表末位追加 33 不改固定 9 行 trace；异步源 bit33 与既有 TIMER/PMEM/UART 同一仲裁路径；fd 生命周期在 reset/free 关闭，无泄漏。
- 防造假：证据为真实 rc/输出，注入↔还原用 `cp`+md5（基线 `3fb3a558…`）且 restore 后私有源干净。
- 发现并修：`blkConfigure` 误写 `s.*`（应是 `s.blk.*`）→ 首次编译失败，已修；`backendRo` 在 INFO 刷新后保留；`check_node_cfx_m20.py` 的旧 33 断言已更新。
判决：所有 finding 已修，探针/门控/注入全绿，任务置「待验收」。

#### 第 1 轮 reviewer 验收

判决：**Accepted**（下列输出/退出码全部为 reviewer 亲自重跑，非采信完成区）。
- **构建+探针**：私有源根 `build_gem5.py --jobs 32` rc=0（增量，`node_cfx.o` 与 `gem5.opt` 均重出）；`python3 tools/gem5/check_cfx_blk_m23gem5002.py --gem5 <私有 gem5.opt> --gem5-config <私有 fs.py>` → **9/9 PASS rc=0**（info / read_matches / write_then_read / busy_ignores_writes / err_request / no_backend / irq_mask_and_entry / vast_escape_vector / tiny_no_cfx33）；注入全部还原后复跑同 9 例仍 9/9 rc=0。
- **跨平台同语义**：`min_rom_probe_m23qemu001.py --qemu <QEMU>` → **9/9 PASS rc=0**；两侧 `--list` 输出逐行相同（gem5 探针直接 import 该模块的 `CASES`/`build_image`/`pattern_*`，只换启动路径 ⇒ 期望值天然同源）。
- **证据脚本审核+重跑**：逐条断言均有可达 FAIL（`check()` 期望/实测比对、注入段 `assert count==1`、还原比 md5），无恒真、无两支同结果、无 `tee` 吞码（各步 `rc=$?` 直取）；仓库根判据实测：在主工作树执行同一 `run.sh` → `refusing to run in the main worktree` **rc=2**；在任务 worktree 执行 → `ALL CHECKS PASSED` **rc=0**（31 PASS / 2 FAIL 恰为两次注入红）；注入阶段用独立目录（默认段 `probe-all`、注入段 `inj1/*`、`inj2/*`），不复用默认段 tag。
- **独立注入（reviewer 自做）**：① `kCfxhaMap` 末位 `33→5` ⇒ `info` TIMEOUT **rc=1**；`cp` 还原后 md5 `3fb3a558…` 与基线相等 ⇒ 回绿 **rc=0**。② `blkStart` 的 `latLen` 少 1 扇区 ⇒ `read_matches` **exit=0x41 rc=1**；还原 ⇒ **rc=0**。两次还原后私有源 `git status --porcelain` 空；全程未用 checkout/restore/stash。
- **门控（reviewer 重跑）**：`check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` → `12 patch set(s), 489 patches OK` rc=0；`make check-gem5-decode` → `263/263+391/391+30/30+2/2, failures 0` rc=0；`check_b6` → `30/30` rc=0；`check-component-changelog`（44 项）/`check-tasks`/`check-knowledge-refs`（0 具体引用、0 悬空）/`check-dirs`/`check-case-ledger`（5929 条）均 rc=0；`check_node_cfx_m20.py` → `checks=3 failures=0` rc=0。
- **内容核验（对 §4.12）**：cg8 rc0–5 RO、rc6+ ⇒ CFXREG、cg8 写 ⇒ CFXREG（与 QEMU `ok=false` 逐条同）；cg15 rc0–7 RW、rc8+ ⇒ CFXREG、`BUSY=1` 全写忽略（含 START 与 DONE/ERROR W1C）、DONE/ERROR 粘滞 W1C 且 ERROR 连带清 `err_code`、rc7 直写忽略；cg16 rc16/17/18 mask/RO/ack、rc17 写 ⇒ CFXREG、ack 只清 pending；64 位 rc 对（总扇区 rc2/rc3、LBA rc0/rc1、DMA rc3/rc4=`PA[55:32]`）；判序 `BAD_CMD→BAD_COUNT→LBA_RANGE→DMA_ALIGN→PA_RANGE→PA_FAULT` 先于 `NO_MEDIA→WRITE_PROTECT`、`INFO`/`FLUSH` 跳过 LBA/count/DMA 段、total=0 先出 `LBA_RANGE`（两侧同口径）；DMA 8 字节对齐、`latLen=count×512`、PA 56 位上界与溢出判据齐；`NodeBlkEvent` 异步完成 + `kAsyncBlkSrc` 走既有 `nodeDeliverAsync`（源 mask、当前模式 monitor `cg15 rc2[33]`、rc14 上界、pending 只由 rc18 清、进入不清）；`physProxy` = `System` `_systemPort` 功能访问，`cache-model=off`（默认）路径无 cache ⇒ 设备直接搬运，与既有 cfx_pmem DMA 同路径；Tiny `cfx2rd/cfx2rc` ⇒ CFXREG、`trap/escape` ⇒ ILLI（§5.4 测试机例外，reserved 34 仍先判 ILLI）、Vast `escape cfx1` ⇒ CFXESC；`kCfxAllocated[33]=true`/`[34]=false` 静态核过，该文件不在本任务改动内。
- **文件集/补丁**：`series` 113 行未变（对父提交 diff 空）；改动 13 项 = 8 补丁 + README/changelog + 新探针 + `check_node_cfx_m20.py` + 本任务书，与完成区逐项对齐；删 `f5m`/`f5n`（33 ⇒ CFXREG）合理——`trap33` 现入 cfx33 向量、`cfx2rd 33 cg8 rc0` 现回 `exist=1`，旧断言必红，且 34 ⇒ ILLI 仍留；完成区 10 行（≤30）、无运行期路径。
- **三条待裁定**：① 后端=设备侧文件 IO + physProxy（§4.12 媒质协议留设备侧）② 探针复用 QEMU guest（任务目标 7 首选）③ `max_transfer` 固定 4096（§4.12「设备硬校验上限」由设备侧定）——均 spec 合规，已在完成区声明待主会话确认。
- **约束核验**：只改 `components/gem5`/`tools/gem5`/本任务书，无 spec/契约/qemu/chipyard/内核/userland 改动；`fs.py` 仅新增 `--sd-image`（默认空）与 `sd_image` 传参，默认行为不变；不 commit、不 push、不改实现（注入仅动私有源树且已 md5 复原）；中间产物落任务指定 reviewer 临时目录。
- **findings（不阻断）**：F1 `min_rom_probe_integ049t.py::unimpl_cfx` 仍拿 cfx33 当「未实现 cfx」对照（engineer 已披露）——我核 `ARCH_CFX_PROBES` 已不被 `check-arch` 调用、`tests/arch.yaml` 无该 id ⇒ 不在自动门控；我直跑因 ISS-465 debug 窗口护栏（缺 `-dfilter`）报 `RunLimitError`，未能实测其红，请另立 follow-up 改 cfx1。F2 README「固定 dump 随之只输出这 9 行」的「这 9 行」与同句前列举的 11 个 cfx 不再对应（trace 循环 `i<9`、`kTraceCfxha[9]` 未变、cfx33 不入 trace，行为正确，属措辞）。F3 `cache-model=on` 时 physProxy 功能访问会被 L1 `functionalAccess` 命中数据阵列（默认 off 且与 cfx_pmem DMA 同路径，不改 §4.8 软件 clean/invalidate 契约），记为观察。
- **快照对账**：验收前 `git status --porcelain -uall` 空、13 项文件 md5 与 WIP `d2ae4440a` 逐项相等；本记录写入后仅本任务书一项为 M，其余 12 项 md5 不变。

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 文件集对账：完成区「修改文件」13 项（8 补丁 + `README.md`/`changelog.md` + `check_cfx_blk_m23gem5002.py` 新 + `check_node_cfx_m20.py` + 本任务书）与 `git status -uall --short` 完全一致（12 改 + 1 未跟踪探针）；显式逐项暂存后 `git diff --cached --name-only` 同为 13 项，无漏提/多提/越界。
- 重点核：`series` 113 行未变（`git diff components/gem5/series` 空）；8 补丁覆盖 cfxha 33 全链（`node_cfx.{hh,cc}` 寄存器面 cg8/cg15/cg16 + `NodeBlkEvent` 异步 + `kAsyncBlkSrc` 仲裁 + `nodeBlkAttach`/`nodeBlkComplete` 后端 + `fs.py`/`DadaoFsWorkload`/`fs_workload`/`isa.cc` 配置 plumb + `tiny_cfx.cc` Tiny 例外）；`check_node_cfx_m20.py` 删除「33 ⇒ CFXREG」旧断言合理（33 已由本任务实现，0.8.1 寄存器探针不再断言其未实现路径，34 仍 ⇒ ILLI，`f5m`/`f5n` 对应 `0x5D`/`0x5E` 一并移除）；新探针复用 `min_rom_probe_m23qemu001.py` 的 `CASES`（9 例）/`build_image`/`build_kernel_blob`/`pattern_*`/`SECTOR`，仅换 gem5 FS 启动路径，9 例与验收标准 2 逐条对应（info/read_matches/write_then_read/busy_ignores_writes/err_request/no_backend/irq_mask_and_entry/vast_escape_vector/tiny_no_cfx33）。
- 三条「待裁定」落地核验（均落在 §4.12 实现侧、不违反契约）：① 后端 = `node_cfx` 内文件 IO + `physProxy`（`fs.py` 只传 `--sd-image` 路径）——§4.12 明言介质协议「停在设备侧，不在本册定义」，DMA 经 `physProxy` 写 PA 符合「设备直接搬运」；② 探针载体复用 QEMU guest——同一 guest 镜像两平台即验收 3 的跨平台同语义证据；③ `max_transfer` = 固定 4096 扇区（与 QEMU 后端硬上限一致）——§4.12 `cg8 rc5` 为「设备硬校验上限」，取值设备侧自定。判序（请求段 `BAD_CMD→BAD_COUNT→LBA_RANGE→DMA_ALIGN→PA_RANGE→PA_FAULT` 先于介质段 `NO_MEDIA` 先于 `WRITE_PROTECT`）与 spec 逐项一致。
- 抽核门控全绿（独立重跑）：gem5 探针 9/9 PASS rc=0；`check-patch-tree`（`DADAO_SOURCE_ROOT` = 私有源根）489 patches OK rc=0；`check-gem5-decode` 263/263+391/391+30/30+2/2 rc=0；`check_b6` 30/30 rc=0；`check-component-changelog`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-case-ledger` rc=0。
- 结论：文件集与完成区一致、门控全绿、三条待裁定均 spec 合规，提交 `WIP: m23-gem5-002 gem5 FS cfx_blk 设备模型`。
- 验收后提交（正常提交，reviewer 第 1 轮 Accepted）：`7ea7ab6e5` 第 1 轮验收记录 + README trace 措辞订正（F2：`kTraceCfxha[9]` 循环 `i<9`、cfx5/cfx33 不入 trace）；交叉复核独立核实 reviewer 证据（私有源 `gem5.opt` 12:59 重建、`node_cfx.cc` md5 `3fb3a558` 还原、inj1/inj2 注入回绿、门控全绿 rc=0），F1/F3 判断正确、F2 已订正。
