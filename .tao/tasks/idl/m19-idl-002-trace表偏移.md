# m19-idl-002: `idl_qemu_trace.py` BootROM 表偏移 0xE000 → 0x1F00（ISS-543）

**模块**：idl
**项目里程碑**：M19
**依赖**：`m19-testcases-003`（8 KiB BootROM 迁移）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改
**状态**：待验收

## 背景

`ISS-543`：`idl/tools/idl_qemu_trace.py` 的 BootROM 表偏移仍是旧值 `0xE000`（约 L201），未随 8 KiB BootROM 迁到 `0x1F00`（power `0x0000–0x07FF`、hmon `0x0800–0x13FF`、table `0x1F00`）。用该工具加载新 BootROM 会读错偏移。`idl_exec.py` 已在 `m19-idl-001` 改为 `0x1F00`，本任务同口径修 trace 工具。

## 目标

1. 把常量改为 `0x1F00`，并确认没有其它硬编码旧偏移（grep `0xE000`/`57344`）。
2. 用新 BootROM 镜像跑一次 `idl_exec_trace`（或等价路径）与 `idl_four_way`，确认表项解析正确（power/hmon 段大小与 offset 对得上）。

## 验收（逐条贴真实 rc/输出）

1. grep 结果：仓库内该工具不再有旧偏移。
2. 用新镜像跑通 trace 与 four-way，给关键输出（表项 offset/size）。
3. **可达 FAIL**：把偏移改回 `0xE000` ⇒ trace 读错（给出错误现象）；还原回绿。
4. 门控：`check-idl-sync`、`check-idl-parse`、`check-dead-refs`、`check-knowledge-refs` rc=0。
5. 关闭 `ISS-543`；不改 RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**。

## 完成区

**测试结果**：18 项 CHK 全 PASS（运行期证据目录内 `m19-idl-002/run.sh` rc=0）：旧偏移计数/表解析/代码侧命中分类/four_way 1 例/trace/注入 FAIL/还原回绿/三门控/台账。
**修改文件**：`.tao/knowledge/issues-m19.yaml`（ISS-543 → closed，closed_in M19）、`manifests/issues-counts.lock.toml`（`check_issues.py --update`）、本任务书（状态/完成区）；代码零改动——`idl/tools/idl_qemu_trace.py:201` 已是 `0x1F00`（随 `m20-integ-008` aac7768b0 先行合入，本任务复验+关单）。
**验收结果**：
- 表解析：image `0x2000`；hdr@0x1F00 `magic=0x44424f54 version=1 count=1`；表项 `type=1 offset=0x800 size=0x548`（hmon.elf PT_LOAD `0x544` 按 8 字节对齐 + 4 B 零填充，逐字节相同）。
- trace：`idl_qemu_trace.py` rc=0，`instructions=774 duplicates=0 unresolved=0`。
- four_way：`--platforms qemu --only add.st_orrr_rd` rc=0 → `[PASS] 槽 17 / rc {idl:0,qemu:0}`。
- 可达 FAIL（独立 `inj/` 段）：`table_off=0xE000` ⇒ rc=1、`struct.error: ... offset 57344 (actual buffer size is 8192)`；`cp` 还原后 md5 `2d17b16e…` 相同，rc=0 且记录数 774 不变。
- 门控：`check-idl-sync` rc=0、`check-idl-parse` rc=0、`check-knowledge-refs` rc=0。**`check-dead-refs` 无 Makefile 目标**（M15 裁定「先出脚本不接门控」）；`check_dead_refs.py` 在 master 基线即 rc=1（7 条既有死常量，如 `tests/__pycache__`、`tests/probe/log.c`，与本任务无关），本树与基线输出 `diff` 为空 ⇒ 按 AGENTS §4「基线红判据」记 KNOWN-RED（未伪造成 rc=0）。
- grep：`idl/` 内 `0xE000`/`57344` = 0；代码侧 7 处命中全属 Vast 64 KiB（`build_step5_bootrom.py`/`min_rom_probe_integ046t.py`/`k0_boot_probe.py`，`ptw_carrier_tlb.py`/`check_k1.py` 为注释）；ADR/台账/任务书命中属历史事实，未改。
**新发现/坑**：① `idl_check_trace.py` 在 master 即红——`idl_exec_trace.py:59` 仍引用已删的 `idl_exec.CG4_PREV_IP`（`m20-spec-010` 0dbb8757d 改 cg4 布局未跟改），与本任务无关，需另立 M20 issue（未写 `issues-m20.yaml`，避免跨会话抢写）。② 任务书把 `check-dead-refs` 当成 Makefile 门控，实际未注册。③ `idl_qemu_trace` 的 hmon 段是平坦二进制，不可按 ELF 魔数断言。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

| # | 位置 | 发现 | 处置 |
|---|---|---|---|
| 1 | 证据脚本 §2 | 初版按 ELF 魔数断言 hmon 段（0x800 实为平坦二进制 `b'p\x00\x01@'`）⇒ 假红 | ✅已修：改为与同目录 `hmon.elf` PT_LOAD 逐字节对账 + 8 字节对齐校验；复验 rc=0 |
| 2 | 证据脚本 §6 | `check-dead-refs` 无 Makefile 目标且 master 基线 rc=1，直接判红会误归因本任务 | ✅已修：按 AGENTS §4 比较本树 vs 主树输出（`diff` 为空）；实跑 `identical=0` |
| 3 | 代码侧 grep | 全仓 `0xE000` 命中含 5 个 Vast 文件，若只看计数会误判「同类偏移未清理」 | ✅已修：脚本按文件集断言并逐条打印判定；实跑命中集 == 预期 5 文件 |
| 4 | 台账改动 | `resolved_by` 须与实测对齐、`closed_in` 格式 `M19`；不可升版本号 | ✅已核对：`check_issues.py` rc=0（109 closed 约束通过），无版本号变更 |
| 5 | 范围 | 只允许任务列出的文件；代码修复已存在，不得为「有 diff」而重复改动 | ✅已核对：`git status` 仅 issues 台账 + 计数锁 + 本任务书；trace 文件 md5 与还原前一致 |

### 第 1 轮 reviewer 验收

**重跑记录（reviewer 自跑，命令 → 真实 rc/输出）**
- 仓库根执行**运行期证据目录内的 `run.sh`**（`m19-idl-002`）⇒ `m19-idl-002 evidence: ALL PASS`，**rc=0**（18 CHK 全 PASS：idl-old-offset=0、trace-0x1F00-line=201、表解析、four_way 1/1、trace 774/unresolved=0、inject-fail、restore-md5、restore-green、三门控、check_issues、ISS-543-closed）。
- 同一脚本在主工作树执行 ⇒ `run.sh: refusing to run in the main worktree (…)`（末段为宿主绝对路径，此处按红线略去），**rc=2**（ISS-left-019 仓库根判据生效，实跑确认）。
- **独立注入（reviewer 自做，非脚本段）**：`cp -p` 备份 md5 `2d17b16e…` → 改 `table_off = 0xE000`（md5 `b0fdd120…`）→ 跑 `idl_qemu_trace` ⇒ **rc=1**，`struct.error: unpack_from requires a buffer of at least 57352 bytes for unpacking 8 bytes at offset 57344 (actual buffer size is 8192)` → `cp` 还原 md5 与备份相等（`MD5_MATCH`）→ 重跑 **rc=0** `instructions=774 duplicates=0 unresolved=0`（trace 774 行）。
- 表解析：`size=0x2000 hdr@0x1F00 magic=0x44424f54 version=1 count=1`；`entry type=0x1 offset=0x800 size=0x548`（== hmon.elf PT_LOAD `0x544` align8 + 4 B 零填充）。
- 门控（reviewer 自跑）：`make check-idl-sync` **rc=0**、`make check-idl-parse` **rc=0**、`make check-knowledge-refs` **rc=0**、`python3 tools/infra/check_issues.py` **rc=0**（74 open / 109 closed，resolved_by/closed_in 约束 OK）。
- `grep -n 'dead-refs' Makefile` 无命中 **rc=1**（非门控属实）；`check_dead_refs.py` 本树 **rc=1**、主树基线 **rc=1**、两者输出 `diff` **rc=0**，基线 `7 missing`（`tests/__pycache__`、`tools/include`、`tests/probe/{log,bad}.{c,py}` 等既有项）⇒ KNOWN-RED 属实；脚本 `DEFAULT_ROOT = Path(__file__).resolve().parents[2]`，基线跑的是主树脚本，非同源自比。

**约束核验**
- 代码现状：`idl/tools/idl_qemu_trace.py:201 table_off = 0x1F00`；`grep -rn -E '0xE000|57344' idl/` **rc=1（0 命中）**；仓内其余命中全属 Vast 64 KiB（`k0_boot_probe`/`build_step5_bootrom`/`min_rom_probe_integ046t` + 2 处注释）与 ADR/台账/任务书历史事实，无同类 Tiny 表偏移残留。
- 关单：ISS-543 `status: closed`、`closed_in: M19`、`resolved_by` 非空；`issues-m19` 实测 open 3 / closed 8 / total 11 == 计数锁。
- 披露②：`idl_exec.py` 无 `CG4_PREV_IP`（`hasattr=False`），`idl_exec_trace.py:59` 仍引用 ⇒ master 即红属实；`ISS-550`（M20、scope idl、open）已在主树登记（commit `3a9fefbe7`），本条不阻断。
- 范围：`git diff --name-only 40b9f4c2c..HEAD` 仅 3 个声明文件（issues 台账 / 计数锁 / 本任务书），无 `spec/`、无 RTL、无版本号升级；注入前后 `git status --porcelain -uall` 均为空。
- 证据脚本：逐条 CHK 有可达 FAIL、注入用独立 `inj/` 段（ISS-m20-161）、未见恒真/两支同果/同源自比。
- 快照对账：验收前 `git status --porcelain -uall` 为空；验收后仅 `M .tao/tasks/idl/m19-idl-002-trace表偏移.md`（本审阅记录），与完成区「修改文件」声明一致，无额外改动。

**判决：Accepted**——验收命令块在 reviewer 自己的重跑下全绿，硬约束无违反；`check-dead-refs` 按基线红记 KNOWN-RED 属实。
