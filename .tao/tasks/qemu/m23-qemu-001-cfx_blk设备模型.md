# m23-qemu-001: QEMU cfx_blk 设备模型（Kaiwu-Vast）

**模块**：qemu
**项目里程碑**：M23
**依赖**：`m23-spec-001`（已验证：`DADAO-12 §4.12` 定义 cfx_blk，cfxha 33，SEE/SBI 0.8.5-rc）
**可并行分片**：否（单组件；与 `m23-gem5-002`（待立）文件不交集）
**预估**：12–20 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始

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
6. Tiny 上访问 33 ⇒ 按未实现 cfx 处理（`CFXREG`），`trap/escape cfx33` 不再 ILLI；reserved 34 仍 ILLI（对照）。
7. **可达 FAIL ≥2 路**：① 把 `kCfxAllocated`/implemented 集合去掉 33 ⇒ 33 行为红；② 把 DMA 长度算错 1 扇区 ⇒ 读回/写回字节比对红；均 `cp`+md5 还原后回绿。
8. `check-qemu-forms`、`check-component-changelog`、`check-isa-coverage`、`check-tasks`/`check-knowledge-refs`/`check-dirs` rc=0；完成区 ≤30 行、不写运行期路径。

## 约束

- 私有树 `private_source.sh qemu m23-qemu-001`；不写共享 `.work/source`；共享重放由主会话合并后做。
- 不 commit、不 push；失败保留现场继续推进；临时目录 `/tmp/opencode/m23-qemu-001/`。
- 不改 `spec/Kaiwu` 几何（cfx_blk 无核内 SRAM 窗口）；不改 `contract-see §3`（实现落地后的契约补列另立任务）。

## 待裁定

（本任务内若出现以下选择，写清选项与影响，由主会话转达；不自行拍板）
1. 无后端时 `exist=0` 还是「已实现但无介质（`NO_MEDIA`）」。
2. 设备选入方式：机器属性 `sd-image=` vs `-device`（QOM）。
3. 单次 DMA 的最大长度是否直接取 `blk_get_iovec`/`blk_getlength` 派生，还是另设上限。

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
