# m23-qemu-001: QEMU cfx_blk 设备模型（Kaiwu-Vast）

**模块**：qemu
**项目里程碑**：M23
**依赖**：`m23-spec-001`（已验证：`DADAO-12 §4.12` 定义 cfx_blk，cfxha 33，SEE/SBI 0.8.5-rc）
**可并行分片**：否（单组件；与 `m23-gem5-002`（待立）文件不交集）
**预估**：12–20 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：已验证

## 背景

`spec/DADAO-12 §4.12` 已定义 `cfx_blk`（cfxha 33）：块设备层、`cg8` INFO/几何、`cg15` 命令/DMA/状态、`cg16` 中断；`INFO/READ/WRITE/FLUSH`；自带 DMA（PA 56 位、8 字节对齐）；`ERROR` + `ERR_CODE` 单寄存器双位段。现有 QEMU：

- cfx 寄存器统一在 `target/dadao` 的 `env->cfx[]` 紧凑数组（`dadao_cfxha_map` / `DADAO_NUM_CFX`），`cfx2rd`/`cfx2rc`/`trap`/`escape` 走 `helper.c` 的寄存器读写与权限/异常路径；
- `Kaiwu-Vast` profile 当前实现 cfx `{0,2,3,4,5,15,32,61,62,63}`，无 33；
- 机器为自定义 `hw/dadao/dadao-machine.c`，无 PCI；块设备应以 **QEMU BlockBackend（`-drive`）** 为后端。

**关键结论（设计前提，任务内不得改）**：`cfx_blk` 的寄存器面通过 **`cfx2rd`/`cfx2rc`** 访问（cfx 寄存器文件），**不需要 cfx 核内 SRAM 窗口**、不改 `spec/Kaiwu` 几何；数据由设备 DMA 直接读写 PA。因此本任务**不改 spec/契约**。

## 目标

1. 在 QEMU `Kaiwu-Vast` profile 实现 cfxha 33：
   - 加入 `dadao_cfxha_map`/`DADAO_NUM_CFX` 与 profile 的 implemented 集合；`Tiny` 不实现（访问 ⇒ 未实现 cfx 语义）。
   - `cfx2rd`/`cfx2rc` 读写 `cg8`/`cg15`/`cg16` 按 `§4.12`：RO/RW、保留 rc ⇒ `CFXREG`、`BUSY=1` 期间 cg15 写忽略、`DONE/ERROR` W1C、`INFO` 刷新 `cg8`。
2. 块设备后端：`-drive if=none,file=<raw 镜像>,format=raw,id=<id>` + 机器属性/`-device` 选入；无后端时 `exist=0`（或按未实现处理，任务内定并记录）。
3. `INFO`：从 BlockBackend 取扇区大小/总扇区数/flags/最大传输（值由后端能力派生，不写死）。
4. `READ`/`WRITE`：`START` 后用 QEMU DMA（`dma_memory_read`/`dma_memory_write` 对 PA）搬 `count × sector_size`，异步完成（`QEMUBH`/定时器）置 `DONE`/`ERROR`；`BUSY` 期间新 `START` 忽略。
5. `FLUSH`：`blk_flush`（或等价）完成后 `DONE`；无写缓存直接完成。
6. 错误：请求错误（`BAD_CMD`/`BAD_COUNT`/`LBA_RANGE`/`DMA_ALIGN`/`PA_RANGE`/`PA_FAULT`）在 `START` 判定且不启动；介质错误（`MEDIA_FAULT`/`WRITE_PROTECT`/`NO_MEDIA`）按后端结果置位；`ERR_CODE` W1C 规则按 spec。
7. `cg16` 中断：完成时置 `pending.bit0`，按 `mask` 与现有 `cfx_hart` 异步路径通知 CPU（与 `cfx_pmem`/`cfx_uart` 同构；复用现有机制，不新造中断模型）。
8. 探针：新增/扩展最小 bare-metal 探针，覆盖：`exist`/`INFO` 几何、RAW 读回、写后读、FLUSH、`BUSY` 写入忽略、`BAD_CMD`/`LBA_RANGE`/`DMA_ALIGN`、`ERR_CODE` W1C、33 = 已分配（非 reserved）、Tiny 无 33。

## 接口规范

- 输入：`DADAO-12 §4.12`、`.tao/contracts/contract-cfx-aliases.md`、现有 `target/dadao` cfx 寄存器框架与 `cfx_pmem` DMA 模型、`hw/dadao/dadao-machine.c` profile。
- 输出：`components/qemu/patches/**` 的 QEMU 实现补丁（私有树 `make_patch` 导出）、探针与运行期证据、changelog。
- 约束：只改 QEMU（`components/qemu`）；不改 spec/契约、gem5/chipyard/内核/userland；不改 `series` 既有顺序（新增文件按现有规则追加）。

## 验收标准（逐条贴真实 rc/输出）

1. 私有树构建 rc=0；`make check-patch-tree DADAO_SOURCE_ROOT=<私有源根>` 0 problem，`series` 行数变化有据。
2. 探针能对 RAW 镜像完成 `INFO` + `READ` + `WRITE` + `FLUSH`，读回字节与镜像逐字节一致（贴 md5/hexdump 片段）。
3. `BUSY=1` 期间对 `cg15` 的写（含 `START`、DONE/ERROR W1C）被忽略；`BUSY=0` 后恢复（可达 FAIL 注入）。
4. 请求错误在 `START` 时判定且不启动（`BUSY` 保持 0），`ERR_CODE` 位与 `§4.12` 逐位一致；W1C 清 `ERROR` 时清 `err_code`。
5. `cg16` 完成中断可被 `mask` 屏蔽；pending 只在 ack 后清；与 `cfx_hart` 异步进入路径实测。
6. 三平台对 33 的语义按 `spec/Kaiwu §3/§4.4` 与 `DADAO-12 §5`：
   - Vast：33 已实现 ⇒ `cfx2rd`/`cfx2rc` 正常、`trap`/`escape` 进入 cfx33 向量；
   - Tiny：33 已分配但未实现 ⇒ `cfx2rd`/`cfx2rc` ⇒ `CFXREG`；`trap`/`escape` 到未实现 cfx ⇒ **`ILLI`**（Kaiwu §3/§4.4，非 reserved 专属语义）；
   - reserved 34（四类指令）仍 `ILLI`（对照）。
   > 注：本条原措辞「Tiny 不再 ILLI」有误（把「非 reserved」误当成「trap/escape 不再 ILLI」）；以 spec 原文为准。
7. **可达 FAIL ≥2 路**：① 把 `kCfxAllocated`/implemented 集合去掉 33 ⇒ 33 行为红；② 把 DMA 长度算错 1 扇区 ⇒ 读回/写回字节比对红；均 `cp`+md5 还原后回绿。
8. `check-qemu-forms`、`check-component-changelog`、`check-isa-coverage`、`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树 `private_source.sh qemu m23-qemu-001`；不写共享 `.work/source`；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-qemu-001/`。
- 不改 `spec/Kaiwu` 几何（cfx_blk 无核内 SRAM 窗口）；不改 `contract-see §3`（实现落地后的契约补列另立任务）。

## 实现选择（主会话 2026-12-09 确认，engineer 已按此实现）

1. **无后端** ⇒ `exist=0`；`INFO` 正常完成（`total=0`、`removable=1`）；命令按 `§4.12` 判序报错（该实现下先 `LBA_RANGE`）。
2. **设备选入方式** ⇒ 机器属性 `blk-drive=<id>`，引用 `-drive if=none,file=<raw>,format=raw,id=<id>`（最小可行、不引 QOM 设备类型）。
3. **`max_transfer`** ⇒ `blk_get_max_transfer()/512`，封顶 4096 扇区。

## 完成区

**测试结果**：私有树 `make build-qemu` rc=0；新增探针 9/9 PASS（INFO 几何、READ 逐字节比对、WRITE+READ+FLUSH、BUSY 写忽略、六类请求错误、无后端、cg16 mask+异步进入、Vast trap/escape cfx33、Tiny cfx33 四类访问）；`check-patch-tree`（私有源根）489 patches OK / 0 problem；`check-qemu-forms`/`check-component-changelog`/`check-isa-coverage`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-case-ledger` 全 rc=0。
**修改文件**：`components/qemu/patches/{hw/dadao/dadao-machine.c,target/dadao/{cpu.c,cpu.h,helper.c}}.patch`（由私有树 `make_patch.py` 重导出，`series` 72 不变）、`components/qemu/{README.md,changelog.md}`、`tools/testcases/arch/min_rom_probe_m23qemu001.py`（新）、`tools/testcases/arch/min_rom_probe_044t.py`、`tools/testcases/arch/min_rom_probe_integ050t.py`。
**验收结果**：运行期证据目录内的 `run.sh` rc=0：默认段 9/9 PASS；注入①去掉 Vast implemented 的 33 ⇒ `info` FAIL、`cp`+md5 还原后回绿；注入②DMA 长度少 1 扇区 ⇒ `read_matches` FAIL、还原后回绿；注入后私有源 `git status --porcelain` 为空。Tiny `escape cfx33` ⇒ `ILLI`、`cfx2rc cfx33` ⇒ `CFXREG`；Vast `trap cfx33` 进向量并 `escape cfx33` 返回、`escape cfx1` ⇒ `CFXESC`（与 Tiny 双侧对照）；reserved 34 读/写/trap/escape 均 `ILLI`。
**新发现/坑**：① 块层 `blk_is_inserted`/`blk_getlength` 是 coroutine 包装，只能在主循环调用；vCPU 线程（`cfx2rc` helper）调用 `blk_is_inserted` 会空指针崩溃 ⇒ 介质/几何缓存在机器初始化与 INFO 完成时刷新（`dadao_blk_configure`）。② `-drive if=none` 未被设备 claim 时自动只读，`blk_pwrite` 断言 `BLK_PERM_WRITE` ⇒ 机器初始化 `blk_set_perm` 取 `CONSISTENT_READ|WRITE`。③ 无后端时 total=0，按 `§4.12` 判序请求段先于介质段 ⇒ READ 报 `LBA_RANGE` 而非 `NO_MEDIA`（spec 判序如此）。④ **`DADAO-12 §5.4` 步骤 0（`cfxha != 当前 cfx ⇒ CFXESC`）需要补「Kaiwu-Tiny 测试机例外」注记**（Tiny 对已分配未实现 cfx 的 `trap`/`escape` ⇒ `ILLI`，见 `spec/Kaiwu §3/§4.4`）；本任务按要求**不改 spec**，另立 spec 任务。⑤ 044t/integ050 原以 cfx33 作「未实现 cfx」对照，已改 cfx1。
**遗留问题**：无（待裁定三选见下，均已按最小可行实现并请主会话确认）。

**待裁定（已按最小可行实现，待确认）**：① 无后端 ⇒ `exist=0` + INFO 正常完成（total=0/removable）+ 命令按请求段判序报错；② 选入方式 = 机器属性 `blk-drive=<id>` 引用 `-drive if=none,file=...,format=raw,id=<id>`（非 QOM `-device`）；③ `max_transfer` = `blk_get_max_transfer()/512` 再封顶 4096 扇区（防超大分配）。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| BF-1 vCPU 线程调用 `blk_is_inserted` 崩溃 | ✅已修 | 新增 `blk_inserted`/`dadao_blk_configure`，块层查询只在机器初始化与 INFO 完成（主循环）执行 | 注入前 probe 从 SIGSEGV 变 8/8 PASS |
| BF-2 `-drive if=none` 未 claim 写权限，`blk_pwrite` 断言 | ✅已修 | 机器初始化 `blk_set_perm(CONSISTENT_READ|WRITE)` | `write_then_read` PASS，宿主机镜像 sector9 比对一致 |
| BF-3 无后端 READ 期望 `NO_MEDIA` 与 spec 判序冲突 | ✅已修 | 探针改断言 `LBA_RANGE`（total=0 时请求段先判） | `no_backend` PASS |
| BF-4 reset 清掉介质缓存 | ✅已修 | reset 只清寄存器，保留机器配置的 `blk_inserted` | probe 8/8 PASS |
| BF-5 探针 bit 测试破坏 status 寄存器 | ✅已修 | 位测试改用 rd22 作目的，保留源 | `busy_ignores_writes`/`err_request` PASS |
| BF-6 Tiny 探针误用 Vast EXIT_BLOCK | ✅已修 | 新增 `tiny_exit_seq`（Tiny runtime.yaml 退出槽） | `tiny_no_cfx33` 从 TIMEOUT 变 PASS |
| BF-7 044t/integ050 仍以 cfx33 作未实现对照 | ✅已修 | 改 cfx1（jmon，allocated-unimplemented），注释同步 | 两文件仅语义对照改动，code path 其它用例不变 |

**判决**：全部 finding 已修，无未修项；状态置「待验收」。

#### 第 2 轮 engineer 订正（注释/描述）

| 项 | 改动 | 复验 |
|----|------|------|
| 私有树 `helper.c` 头注释 | 「无后端 ⇒ 命令 NO_MEDIA」改为「INFO 完成 total=0；READ/WRITE 先命中请求段 `LBA_RANGE`，FLUSH 报 `NO_MEDIA`」 | `make_patch.py` 2 written / 70 unchanged；`series` 72 不变 |
| 私有树 `cpu.h` `blk_bb` 字段注释 | 同上口径订正 | `check-patch-tree`（私有源根）rc=0，489 patches OK |
| 探针 `no_backend` @case 描述 | 「READ=NO_MEDIA」改「READ=LBA_RANGE」，与断言一致（不动行为） | 探针 8/8 PASS，rc=0；`check-case-ledger` rc=0；`check-tasks`/`check-knowledge-refs`/`check-qemu-forms` rc=0 |

状态保持「待验收」。

#### 第 1 轮 reviewer 验收

**重跑记录（reviewer 独立执行，命令均在仓库根、相对路径）**
- 运行期证据目录内的 `run.sh`（无参数）⇒ rc=0：`build/default 0`；`probe/default 0` 且 8/8 PASS（info / read_matches / write_then_read / busy_ignores_writes / err_request / no_backend / irq_mask_and_entry / tiny_no_cfx33）；注入① `probe/inj1(info must fail) 1` → 还原 md5 `db4ba96d…` 相等 → 回绿 `0`；注入② `probe/inj2(read must fail) 1` → 还原 md5 `f83a39f1…` 相等 → 回绿 `0`；`source/clean empty`。
- 独立注入①（私有源 `cpu.c` 去掉 `DADAO_CFX_IMPL_VAST` 的 33，`cp` 备份、注入后 md5 `00cc647e…`）：私有构建 rc=0，探针 `--only info` **rc=1（TIMEOUT）**；`cp` 还原后 md5 `db4ba96d…` 与注入前一致，重建 rc=0，`--only info` rc=0。
- 独立注入②（私有源 `helper.c` `blk_lat_len = len` → `len - sec`，md5 `30330cf9…`）：构建 rc=0，`--only read_matches` **rc=1（exit=0x41）**；`cp` 还原 md5 `f83a39f1…` 一致，重建 rc=0，`--only read_matches` rc=0；私有源 `git status --porcelain` 为空。
- 门控：`check-patch-tree DADAO_SOURCE_ROOT=<私有 source>` rc=0（`qemu: 72 patch(es)`、`12 patch set(s), 489 patches OK`）；`check-qemu-forms` / `check-component-changelog` / `check-isa-coverage` / `check-tasks` / `check-knowledge-refs` / `check-dirs` / `check-case-ledger` / `check-private-dirs` 全 rc=0。
- 补丁来源：4 份改动补丁体与私有源树对应文件逐字节比对 `ALL_MATCH`（`make_patch.py --dry-run` 只列清单不比对，故改用比对法）；`components/qemu/series` 72 行、`git diff BASE..HEAD -- series` 为空 ⇒ 由 `make_patch` 导出、无手改、顺序未变。
- 验收 6 补充实测（reviewer 自建最小 guest，未改仓库任何文件）：Vast `trap cfx33` 进入 cfx33 向量 + `escape cfx33` 返回 ⇒ **exit 0x00**；Tiny `cfx2rd 33` ⇒ CFXREG（exit 0x00）、`trap cfx33` ⇒ ILLI（exit 0x61）、**`escape cfx33`（自 power 与自 hmon 两处各测一次）⇒ `CFXESC`（exit 0x62），非 ILLI**。

**约束核验**
- 不 commit / 不 push / 不改实现：任务工作树 `git status -uall` 审前审后均为空，6 个目标文件（4 补丁 + 新探针 + run.sh）md5 前后 `ALL_MD5_IDENTICAL`；私有源树干净；我的注入构建目录已删除。
- 文件集 10 项与完成区一致（4 补丁 + `README.md`/`changelog.md` + 3 探针 + 本任务书 = `git diff BASE..HEAD --stat` 的 10 行）；完成区 11 行 ≤30、无运行期路径；「实现选择」三条与实现逐条对上（无后端 exist=0/INFO total=0、removable=1、先 `LBA_RANGE`；机器属性 `blk-drive=<id>`；`blk_get_max_transfer()/512` 封顶 4096）。
- 内容核验：`cg8` 全 RO、`cg15` RO/RW 与 `cg16` rc16/17/18 面、保留 rc ⇒ `CFXREG`、`cg15 rc7` 直写忽略、BUSY 期 rc0–rc7 写全忽略、`ERROR` W1C 连带清 `err_code`、INFO 刷新 `cg8`、64 位 rc「低 rc 存低 32 位」、判序 `BAD_CMD→BAD_COUNT→LBA_RANGE→DMA_ALIGN→PA_RANGE→PA_FAULT` 后才判介质段（`NO_MEDIA` 优先）、8 字节对齐、长度=count×sector、PA 56 位、`cg16` mask/pending/ack 与 `cfx_hart` 仲裁（源 bit33 并入）均与 `DADAO-12 §4.12` 一致。
- 044t/integ050t 的 cfx33→cfx1 对照：cfx1 已分配、非 reserved（6–14/16–31/34–60）、两 profile 均未实现 ⇒ `CFXREG`，作为「已分配未实现」对照合理（cfx33 已在 Vast 实现，不能再作对照）。

**finding**
- **F1（阻断）验收 6 的 Tiny `escape` 腿不成立**：实测 `escape cfx33` ⇒ `CFXESC`（exit 0x62），而验收 6 与 `spec/Kaiwu §3`/`§4.4` 要求 `ILLI`；交付探针没有 `escape` 断言；完成区「新发现/坑 ④」写「`trap`/`escape` …仍是 ILLI … 实现按 spec（已加探针断言）」与实测不符。根因是两册冲突（`DADAO-12 §5.4` 步骤 0：`cfxha ≠ 当前 cfx ⇒ CFXESC`；`Kaiwu §3/§4.4`：未实现 cfx 的 `trap`/`escape ⇒ ILLI`），QEMU 走 DADAO-12，且 `helper_cfx_escape` 本任务未改（pre-existing）。⇒ 请架构师/主会话裁定：改验收文本（并补 `escape` 断言）或改实现；无论哪种，探针须有可达断言。
- F2 探针未覆盖验收 6 的 Vast `trap`/`escape` 进入 cfx33 向量腿（reviewer 实测 exit 0x00 通过），建议补断言。
- F3 验收 6「reserved 34（四类指令）」探针只测了 `cfx2rd`；Tiny `cfx2rc 33` 未测（代码路径与 `cfx2rd` 同，静态判 `CFXREG`）。
- F4 044t/integ050t 当前因 ISS-465 守卫（`-d cpu -D` 无 `-dfilter`）跑不起来，未改动的 045t 同样失败 ⇒ 既有问题、非本任务引入；这两处改动只能静态核验。
- F5 `contract-see` 的 Vast 实现集合尚未列入 cfx33（任务书已注明契约补列另立任务），仅提示。

**判决：Needs Revision**（仅 F1；F2–F5 为建议/提示）

#### 第 2 轮 engineer 返工（F1–F3）

- **实现**：`helper_cfx_escape` 在 reserved 判定之后、`cfxha != inner_cfx_code` 之前新增判定：profile 的 `unimpl_cfx_trap_illi`（Tiny）且 `cfx_idx(cfxha) < 0` ⇒ `ILLI`。Vast 该标志为 false，维持 `DADAO-12 §5.4`（未实现目标 ⇒ `CFXESC`）；`cfx2rd`/`cfx2rc` 未动。
- **探针**：Tiny 增 `cfx2rc 33 ⇒ CFXREG`、`escape 33 ⇒ ILLI`，reserved 34 增 `cfx2rc`/`trap`/`escape`（原 `cfx2rd` 保留）；新增 Vast `vast_escape_vector`：`trap 33` 进 cfx33 向量并 `escape 33` 返回（handler 写 marker `0x33`），`escape cfx1 ⇒ CFXESC`（hmon handler 读 cause id）；全量 9/9 PASS。
- **复跑**：私有构建 rc=0；`run.sh` rc=0（默认 9/9、注入①/②红→md5 还原→回绿、私有源 clean）；`check-patch-tree`（私有源根）rc=0（489 OK、`series` 72 不变）；`check-qemu-forms`/`check-isa-coverage`/`check-case-ledger`/`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0。
- 状态恢复「待验收」。

#### 第 2 轮 reviewer 验收

**重跑记录（reviewer 独立执行，仓库根、相对路径）**
- 实现核验：`helper_cfx_escape` 判定顺序 = `imms18≠0` ⇒ `ILLI` → `reserved` ⇒ `ILLI` → **新增** `unimpl_cfx_trap_illi && cfx_idx(cfxha)<0` ⇒ `ILLI` → `cfxha != inner_cfx_code` ⇒ `CFXESC`；Tiny 该标志 true、Vast false；`cfx2rd`/`cfx2rc` 路径未动（本轮 `helper.c.patch` 仅此一段 + 头部 index/行数变化）。
- 私有源 `helper.c` md5 `da8e483c…`，`make build-qemu`（私有源根 + 私有构建）rc=0；补丁体 vs 私有源文件逐字节 `MATCH（185194B/185194B）` ⇒ 由 `make_patch` 导出、无手改。
- 探针（私有 bin）**9/9 PASS、rc=0**：info / read_matches / write_then_read / busy_ignores_writes / err_request / no_backend / irq_mask_and_entry / **vast_escape_vector** / **tiny_no_cfx33**（`--list` 9 例）。
- 新腿断言（读码 + 实测均成立、非恒真）：Tiny `cfx2rd 33` 与 `cfx2rc 33` ⇒ cause `CFXREG`；`trap 33`、`escape 33` ⇒ cause `ILLI`；reserved 34 的读/写/`trap`/`escape` 四类 ⇒ `ILLI`；Vast `trap 33` 进 cfx33 向量（handler 写 marker `0x33`，否则 `eq_const` 必红）+ `escape 33` 返回、`escape cfx1` ⇒ cause `CFXESC`。
- 独立注入（reviewer，只用 `cp`+md5）：删掉私有源 `helper.c` 新增的 Tiny-ILLI 块（md5 `da8e483c…` → `f83a39f1…`）⇒ 构建 rc=0、`--only tiny_no_cfx33` **rc=1（TIMEOUT，`escape` 退回 `CFXESC` 落到 power 向量循环）**；`cp` 还原 md5 `da8e483c…` ⇒ 构建 rc=0、全量 **9/9 rc=0**；私有源 `git status --porcelain` 为空。
- 证据脚本：运行期证据目录内的 `run.sh` ⇒ **rc=0**：默认段 9/9；注入① `info` rc=1 → md5 `db4ba96d…` 还原 → 回绿；注入② `read_matches` rc=1 → md5 `da8e483c…` 还原 → 回绿；`source/clean empty`（注入段用独立 build 目录与 `inj1`/`inj2` 日志目录，未与默认段混写）。
- 回归门控：`check-patch-tree DADAO_SOURCE_ROOT=<私有 source>` rc=0（`qemu: 72 patch(es)`、`12 patch set(s), 489 patches OK`）；`check-qemu-forms` / `check-isa-coverage` / `check-case-ledger` / `check-tasks` / `check-knowledge-refs` / `check-dirs` / `check-component-changelog` 全 rc=0；`components/qemu/series` 72 行、对上一 WIP 无 diff。
- 文件集：本轮 5 项（本任务书 + `README.md`/`changelog.md` + `helper.c.patch` + `min_rom_probe_m23qemu001.py`）与 `git diff <上一 WIP>..HEAD --name-only` 及提交审计逐项一致；完成区 11 行 ≤30、无运行期路径；`**状态**` = 待验收、台账有行。

**约束核验**：不 commit / 不 push / 不改实现 —— 除本审阅记录外工作树无改动，私有源树全程干净；注入一律 `cp`+md5 并校验相等，我的注入构建复用默认段（证据脚本自身的注入段有独立目录，合规）。

**finding**
- F1（上轮阻断）**已闭合**：实现按用户 2026-12-09 裁定落地（Tiny `escape` ⇒ `ILLI`、Vast 维持 `DADAO-12 §5.4` ⇒ `CFXESC`），探针双侧对照断言齐全，且我独立注入 → 红 → 还原 → 绿。
- F2/F3（上轮建议）**已闭合**：Vast `trap/escape cfx33` 腿、`cfx2rc 33`、reserved 34 四类均已进探针。
- F6（文档级，不阻断）：`components/qemu/README.md`「cfx 共有寄存器 0.8.1 布局」行仍写「`33`–`34` 与 `35`–`60` … 保留（`ILLI`）」，与 33 已分配（`m23-spec-001` / `DADAO-12`）不符，该行本任务未改 ⇒ 请 architect 收尾提交顺手订正。
- F4/F5（上轮）维持不变：044t/integ050t 因 ISS-465 守卫当前不可跑（既有、非本任务引入，改动仅静态核验）；`contract-see` 的 Vast 实现集合待补列 cfx33（已注明另立任务）。

**判决：Accepted**（F1 关闭；F6 文档级记 finding，由 architect 收尾订正，不另开一轮）

#### 提交审计（architect）

- 档位：`WIP:`（reviewer 未验收，状态「待验收」）。
- 文件集对账：完成区「修改文件」10 项（4 补丁 + `README.md`/`changelog.md` + 3 探针 + 本任务书）与 `git status -uall --short` 完全一致（含未跟踪 `min_rom_probe_m23qemu001.py`）；无漏提/多提/越界。
- 验收 6 已按主会话修正落地（Tiny `trap`/`escape` 到未实现 cfx ⇒ `ILLI`、`cfx2rd`/`cfx2rc` ⇒ `CFXREG`、reserved 34 ⇒ `ILLI`），与 `spec/Kaiwu §3/§4.4`、`DADAO-12 §1/§5` 核对一致；3 项实现选择写入「实现选择（主会话已确认）」，均落在 spec 未定义（实现侧）范围。
- 抽核门控全绿：`check-patch-tree`（私有源根 489 OK）/`check-qemu-forms`/`check-component-changelog`/`check-isa-coverage`/`check-tasks`/`check-knowledge-refs`/`check-dirs`/`check-case-ledger` rc=0；独立跑 `min_rom_probe_m23qemu001.py` 8/8 PASS。
- 第 2 次 `WIP:` 提交（注释/探针描述订正）：4 文件（本任务书 + `helper.c.patch`/`cpu.h.patch` 注释 + `min_rom_probe_m23qemu001.py` `no_backend` 描述串），仅注释/描述、无行为变化；抽核探针 8/8 + `check-patch-tree` 489 OK rc=0。
- 第 3 次 `WIP:` 提交（第 2 轮返工 F1：Tiny escape 按 Kaiwu 报 ILLI）：5 文件（本任务书 + `README.md`/`changelog.md` + `helper.c.patch` escape 路径 + `min_rom_probe_m23qemu001.py` 9 例）。F1 核验：escape 路径在 reserved 判定后、`cfxha != inner_cfx_code`（CFXESC）前新增 `unimpl_cfx_trap_illi && cfx_idx(cfxha)<0 ⇒ ILLI`，Tiny true/Vast false；探针断言 Tiny escape 33 ⇒ ILLI(0x100)、Vast escape cfx1 ⇒ CFXESC(0x8)、reserved 34 四类 ILLI、cfx2rd/cfx2rc 未动（`cfx2rc 33 ⇒ CFXREG` 增断言）；抽核探针 9/9 + `check-patch-tree` 489 OK rc=0。
- 验收后提交（正常提交，reviewer 第 2 轮 Accepted）：`11aa92fcc` 第 2 轮验收记录 + README 保留集订正（F6：`cfx33 = blk`、`34–60` reserved）；交叉复核独立重跑探针 9/9 + `check-patch-tree` 489 OK rc=0。
