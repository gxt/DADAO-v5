# m23-gem5-002: gem5 cfx_blk 设备模型（FS / Kaiwu-Vast）

**模块**：gem5
**项目里程碑**：M23
**依赖**：`m23-spec-001`（cfx_blk 契约）、`m23-gem5-001`（`cfxAllocated[33]=true`）、`m23-qemu-001`（QEMU 参考语义与探针期望）
**可并行分片**：否（单组件；与 `m23-linux-*`/`m23-userland-*` 文件不交集）
**预估**：16–24 h
**档位**：大改/组件（复核 ≤60 min）
**状态**：待开始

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
