# m20-testcases-013: Tiny 固件 cfx 槽迁移（hmon 入口/出口现场 cg4/cg5）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-spec-002`（已合入：`spec/DADAO-12` §3.5–§3.6、`.tao/contracts/contract-cfx-aliases.md` §2.1 新口径）、`m20-idl-001`（IDL cfx 语义迁移，待验收；`check-idl` 新模型由它提供）
**可并行分片**：否（单一固件源文件 + 单构建路径，改动面 ≤1 源文件）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证

## 背景

`m20-idl-001` 复核中发现 `make check-idl` 现为 265/274，根因是共享 Tiny hmon 固件 `tests/ee-tiny/cfx_hmon_tiny.S` 仍按旧口径访问 cfx 现场槽位。新模型（`m20-spec-002` 已决口径，`DADAO-12` §3.5–§3.6）下：入口记录与原因字段在 **cg4**（`rc0`–`rc5`，`rc6+` 保留），出口意图在 **cg5**（`rc0`–`rc3`，`rc4+` 保留）；任何保留位访问 ⇒ `CFXREG`。旧固件读 `cg5 rc4/rc2/rc5`、写 `cg5 rc10` 全部命中保留位 ⇒ 处理器反复陷入 `CFXREG` 死循环。idl-001 实测：新模型 + 私建新口径 bootrom ⇒ 265 绿。此固件不在 `m20-testcases-006` 范围内（006 只列 `tests/inst/11-cfx`、`tests/arch`），故需单独一件，且是 W2（qemu/gem5/chipyard）验证的前置。

## 范围

- `tests/ee-tiny/cfx_hmon_tiny.S`（主）：4 处 cfx 槽访问改新口径（见下表）；
- 同目录其它固件（`cfx_power_tiny.S` 等）经 grep 确认无同类旧槽访问 ⇒ **仅此一件**；
- 若固件改动影响 BootROM 二进制/哈希，按官方构建路径 `make build-bootrom` 重生成（需先 `install-host`）；
- 不改 `tests/inst/**`、`tests/arch/**`、`spec/`、契约、引擎、`Makefile`。

**旧→新映射（`cfx_hmon_tiny.S` 行号 70/72/74/77）**：

| 语义 | 旧口径 | 新口径 | 别名 |
| --- | --- | --- | --- |
| cause id | `cfx2rd cfx_hmon, cg5, rc4` | `cfx2rd cfx_hmon, cg4, rc4` | `cfx_hmon_excp_cause_id` |
| prev ip | `cfx2rd cfx_hmon, cg5, rc2` | `cfx2rd cfx_hmon, cg4, rc2` | `cfx_hmon_excp_cause_ip` |
| cause info | `cfx2rd cfx_hmon, cg5, rc5` | `cfx2rd cfx_hmon, cg4, rc5` | `cfx_hmon_excp_cause_info` |
| escape ip | `cfx2rc cfx_hmon, cg5, rc10` | `cfx2rc cfx_hmon, cg5, rc2` | `cfx_hmon_excp_escape_ip` |

## 验收

1. `tests/ee-tiny/**` 内旧槽（`cg5 rc4`/`rc5`/`rc10`、`cg5 rc8`–`rc11`）grep = 0；新口径 4 槽 grep = 上表 4 行，无一残留旧 `cg5 rc4/rc2/rc5/rc10`。
2. `make build-bootrom` rc=0（真实退出码，非 `tee` 吞码）；bootrom 二进制/hex 随改动重生成，哈希与改动前不同。
3. 用新 IDL 模型跑此前因 CFXREG 死循环失败的镜像集（engineer 现场盘点具体数量，写入完成区）⇒ 转绿；`make check-idl` 失败集只剩已知红（8 个 `stm.*` + `tests/inst/11-cfx` 旧向量，后者归 `m20-testcases-006`）。
4. 证据脚本落运行期证据目录内 `run.sh`，含「注入旧槽（如 `cg4 rc4` 改回 `cg5 rc4`）⇒ FAIL → `cp`+md5 还原 → 回绿」至少 1 路可达 FAIL。
5. 不改 `spec/`、契约、引擎、`Makefile`（除非 BootROM 构建路径必须，须最小改动并说明）。

## 约束

独立 worktree（分支 = `m20-testcases-013`）；不提交 git；术语 bank = 寄存器组；BootROM 生成物用官方脚本 `build_tiny_bootrom.py` 重生成，禁手改二进制/hex。

## 完成区

**测试结果**：`make build-bootrom` rc=0；Tiny BootROM md5 `f8ef553e…`→`4d13ab54…`（hmon 段 1340 B 不变），反汇编 4 槽 = `cfx_hmon_excp_cause_id/_cause_ip/_cause_info/_escape_ip`（`7a0c413f/7a0c40bf/7a0c417f/7b0c50bf`）；Vast `bootrom_vast.bin` 亦内嵌该 hmon、随改重生成。IDL 一方 × expected.tsv（274 镜像现建 ELF）：**262 绿 / 12 红**，红 == 已知红（8 `stm.*` + 4 `tests/inst/11-cfx` 旧编号）；改前同一固件在 IDL 下 265/274 红（CFXREG 死循环）。
**修改文件**：`tests/ee-tiny/cfx_hmon_tiny.S`（头注释规范引用、行 41/42 槽说明、行 44 返回点 + 4 条 cfx 槽指令，共 8 行）；无其它源码/表格/`Makefile` 改动。BootROM 二进制/hex/hmon 由官方 `make build-bootrom` 重生成，未手改。
**验收结果**：
- 旧槽 grep（`tests/ee-tiny/**`：`cg5 rc4/rc5/rc8…rc11`）= 0；新 4 槽各 1 条。
- `make check-idl` rc=2（内层 1）：**274/274 红，红因 = 安装根 QEMU 仍为 0.8.0 槽位**（264 例 `qemu:-2` 超时、8 `stm`+`escape` 双方空、`fence` `idl:21`）。A/B：同 ELF 旧固件 BootROM → QEMU rc=0/176 B；新固件 BootROM → 20 s 超时。QEMU 迁移归 `m20-qemu-001`（已派单）。
- `make check-arch-smoke` rc=2（内层 run_arch 1）：`arch-umon-004` 装配失败（`tests/arch/umon/m5_perm_unimpl_cfxreg.S:29` 仍用已删别名 `cfx_llc`）；复刻另两步 `min_rom_probe_046t` rc=0、`ptw_carrier_tlb` rc=1（`cannot parse contract tables … contract-see §6.1/§6.1.1`）。两项均 baseline：`tests/arch`/`.tao/contracts` 与 master 逐字节相同，arch scope 走 Vast BootROM。
- `check-inst-asm` 未跑：同 BootROM 依赖，旧 QEMU 下 `TEST_FAULT` 全走 hmon ⇒ 必超时（`check-idl` 已证）；避免长占门控锁。
- 证据脚本 rc=0：5 类检查全 PASS；注入旧槽 `cg5 rc4` ⇒ 检测 FAIL；`cp`+md5 还原（源 md5 前后一致）⇒ 回绿；还原后重跑 build 产物 md5 复原 `4d13ab54…`。
**新发现/坑**：① Vast 4 MiB 镜像复用 Tiny `hmon.elf`，改 Tiny hmon 同时改 `bootrom_vast.bin`（arch/chipyard Vast 路径）；② 安装根 QEMU 未迁前，新 BootROM 使 QEMU 全量超时（`cg5 rc2` 写命中旧保留槽），check-idl/inst/arch 的 QEMU 腿不可用；③ arch smoke 的 `arch-umon-004` 与 PTW/TLB carrier 已因 M20 spec/LLVM 迁移 baseline 红（非本件）。
**遗留问题**：check-idl、check-inst-asm 回绿待 `m20-qemu-001` 合入后复跑；`tests/inst/11-cfx` 4 向量、`tests/arch` 的 `cfx_llc`、PTW carrier 契约解析归 `m20-testcases-006`/契约任务；8 个 `stm.*` 为 master 基线红。

**待裁定**：任务验收 3「check-idl 失败集只剩已知红」的前提（安装根 QEMU 已迁 0.8.1）在本件派单时未成立（`m20-qemu-001`、`m20-gem5-005` 并行在建）。是「接受本件以 IDL 262/274 + QEMU 腿待 001 复跑为验收」，还是「等 `m20-qemu-001` 合入后重跑 check-idl 再验收」，请裁定。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 4 条槽映射须合 `DADAO-12 §3.5/§3.6` | ✅已修（实现即新口径） | cg4 rc4/rc2/rc5（cause_id/cause_ip/cause_info）+ cg5 rc2（escape_ip） | IDL 262/274；反汇编别名与 4 槽逐条对齐 |
| 头注释仍写旧 `cg5 rc4/rc2/rc5`、`cg5 rc10` | ✅已修 | 行 41/42 改 `cg4 …` / `cg5 rc2`；规范引用加 `DADAO-12 §3.5–§3.6` | 旧槽 grep=0 |
| 是否波及其它固件/文件 | ✅已核 | `cfx_power_tiny.S` 无槽访问 | `git status` 仅本文件；旧槽 grep=0 |
| 共享 BootROM 重生成可复现 | ✅已修 | 官方 `make build-bootrom` 两次（含还原后） | rc=0；旧/新 md5 不同、还原后复原 |
| 旧 QEMU 下 check-idl 反红 | ✅已归因（非本件逻辑） | 不改引擎（越界） | 旧/新 BootROM A/B：rc=0 vs 超时；IDL 262 绿 |

**判决**：固件迁移与证据全过；`check-idl` 的 QEMU 腿受 `m20-qemu-001` 阻塞，已在「待裁定/遗留」披露，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录**（命令均在仓库根执行、取被检命令自身退出码；证据脚本 = 运行期证据目录内的 `run.sh`）
1. 首跑 `run.sh` → `evidence: PASS`，rc=0，11 条 CHK 全 PASS：旧槽 grep=0、新 4 槽各 1、`build-bootrom` rc=0、BootROM `f8ef553e…`→`4d13ab54…`、IDL-only 现场派生 274 → 绿 262/红 12（红集 == 8 个 `stm.*` + 4 个 `tests/inst/11-cfx`）、注入→检出→`cp`+md5 还原→重建复原。
2. **reviewer 独立注入**（改被测产物 `cfx2rc … cg5, rc2`→`cg5, rc10`，md5 `018eb8d3…`→`aa363b19…`）后重跑同一脚本 → rc=1、**断言级 FAIL 5 条**（`old-slot-grep`/`new-slot-map`/`idl-only-slots` 绿 9 红 265、还原后 `restored-old-slot-grep`/`restored-new-slot-map`）；复查 md5 后 `cp` 备份还原（回 `018eb8d3…`）再跑 → rc=0、绿 262/红 12、BootROM 复原 `4d13ab54…`。
3. `make check-idl` → rc=2（内层 1）、`0/274 例四方一致`，与完成区一致；本次与 `m20-qemu-001` 并发写同一运行期日志（其 guard 报「二进制在跑批期间被替换」）⇒ **子计数不可归因**（见 finding 1）。
4. 构建/反汇编：hmon `.text`=0x53c（1340 B，与改前安装根同值）；4 条字节 `7a0c413f/7a0c40bf/7a0c417f/7b0c50bf` 按 `contracts/opcodes.yaml` 手工解码 = cfxha3 + `(cg4,rc4)/(cg4,rc2)/(cg4,rc5)/(cg5,rc2)`、dst=rd63；tiny 与 vast BootROM 各**只差这 4 字节**，vast 旧字节残留 0。
5. 改前对照：同一 IDL-only 脚本 + 改前 BootROM → 绿 9/红 265，与完成区「265 红」一致。

**约束核验**
- 4 槽与 `spec/DADAO-12 §3.5/§3.6`、`.tao/contracts/contract-cfx-aliases.md §2.1` 逐条对上（cause_id cg4 rc4、cause_ip cg4 rc2、cause_info cg4 rc5、escape_ip cg5 rc2）；头注释无 `rc10`/`cg5 rc4` 残留，规范引用已补 §3.5–§3.6。
- 旧槽 grep（`tests/ee-tiny/**`）=0；`cfx_power_tiny.S` 未动；`git status -uall` 只有 `cfx_hmon_tiny.S` + 任务书；`tests/inst`/`tests/arch`/`spec/`/契约/`Makefile` 改动数 0。
- 分支 tip `507a458c6` 单父、`master..HEAD`=0 ⇒ 该次 `merge --ff-only` **未产生合并提交**。
- **QEMU 归因（同一 ELF `ld.o_rrii_ra`）**：共享安装根 QEMU（`c5a46ef7…`）+ 新 BootROM → `rc=-2` 20 s 超时；共享根 QEMU + 改前 BootROM（`f8ef553e…`）→ `rc=0`/224 B；`m20-qemu-001` 私装新 QEMU（`6f212191…`）+ 新 BootROM → `rc=0`/224 B ⇒ 红 100% 归因共享根仍是 0.8.0 槽位，**固件没改错**。
- `arch-umon-004` 红核为 baseline：失败点是 `tests/arch/umon/m5_perm_unimpl_cfxreg.S` 仍用已删别名 `cfx_llc`，该目录与 master 逐字节相同（本件未跑 arch/inst 门控，采信其完成区记录）。

**验收口径裁定**：接受本轮以 **IDL-only 262/274 + `build-bootrom`** 验收，QEMU 腿挂起，待 `m20-qemu-001` 合入后由主会话复跑 `make check-idl`（判据：失败集 == 8 个 `stm.*` + 4 个 `tests/inst/11-cfx`，不得静默丢弃）。理由：① 新固件在**新 QEMU 下已实测通过**，红全归共享根未迁，QEMU 腿对本件已无增量信息；② IDL 走独立 oracle `expected.tsv`，262/274 vs 改前 9/274 的 delta 正是本件改动；③ `m20-qemu-001` 大改 4–8 h 在跑，W1 小改阻塞 W2 属串行空转；④ 任务书验收 3 的前提（QEMU 已迁 0.8.1）派单时不成立，已由「待裁定」披露。

**findings（文档级，不阻断，architect 收尾改）**
1. 完成区子计数「264 例 `qemu:-2`」与我复跑（226 `qemu:-2`、35 `qemu:-9`、8 双方空）不一致，且共享运行期日志被并发写 ⇒ 子计数不可归因，建议改写为「全红 + 归因」口径。
2. 完成区「A/B …176 B」未注明镜像 id；同图我实测 224 B（id 不同，不构成矛盾）。
3. `run.sh` 顶部守卫使「注入 `cg4 rc4`→`cg5 rc4`」的整脚本重跑以 rc=2 提前退出（守卫先于断言）；断言级 FAIL 需保留 `cg4 rc4` 的注入（已证可达）⇒ 建议守卫降级为警告。

**判决：Accepted**
