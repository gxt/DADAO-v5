# m20-linux-005: Linux 门控的 BootROM 表解析迁 0xE000

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-testcases-028`（64 KiB BootROM，索引表 `@0xE000`）、`m20-testcases-030`（K0 侧已迁）
**可并行分片**：否（同改 `tests/unit/linux/`）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景（L2 `check-modules` 现被它挡住）

`make check-modules` → `check-linux-k1` 崩在：

```
File "tests/unit/linux/check_k1.py", line 242, in bootrom_table
    (elf_entry,) = struct.unpack(">Q", img[offset + 24:offset + 32])
struct.error: unpack requires a buffer of 8 bytes
```

根因：`bootrom_table()`（`tests/unit/linux/check_k1.py:234`）仍从**镜像偏移 0** 读索引表头，并按 32 B/项遍历；而 `m20-testcases-028` 已把 64 KiB BootROM 的索引表移到 **`0xE000`**（`m20-testcases-030` 只迁了 `tools/qemu/k0_boot_probe.py` 与 `min_rom_probe_integ046t.py`，漏了 `tests/unit/linux/`）。

`check_k2.py:835` 复用 `k1gate.bootrom_table(...)`，同一处修复即同时覆盖。

## 目标

1. `bootrom_table()` 从 **`TABLE_OFF = 0xE000`** 读表头（magic/version/count/boot_magic/reserved），表项仍 32 B/项，`entries` 的 `offset/size/entry` 语义不变。
2. 偏移**不要写死成第二份真源**：优先从 `tools/testcases/arch/build_step5_bootrom.py` 的常量派生（或与 `tools/qemu/k0_boot_probe.py` 的 `TABLE_OFF` 共用一个导入），并在注释里指明真源。
3. 表头 magic 校验失败时给**显式错误**（不是 `struct.error`），含实际 magic 与期望值。

## 验收（逐条贴真实 rc）

1. `make check-linux-k1` rc=0（改造前贴崩栈原文）。
2. `make check-linux-k2` rc=0。
3. 注入：把 `TABLE_OFF` 改回 `0` ⇒ 两条门控都以**显式错误**红（不是 traceback）；`cp`+md5 还原 ⇒ 回绿。
4. `run_arch --self-test`、`check-tests-index`、`check-knowledge-refs` rc=0。
5. 证据：运行期证据目录内固定名 `run.sh`（含注入/还原，`cp`+md5）。

## 约束

独立 worktree（分支 = `m20-linux-005`）；不提交 git；不改 spec/契约/RTL/引擎；只动 `tests/unit/linux/**`（必要时一个共享常量导入）；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径。

## 完成区

**测试结果**：`make check-linux-k1` rc=0（113/113）；`make check-linux-k2` rc=0（170/170，需 `DADAO_SOURCE_ROOT` 指向私有 linux 源树，否则 K2 的 R 组跑 K0 时 `apply-series` 拒绝写共享树）；`check_k1 --selfcheck` 19/19、`check_k2 --selfcheck` 8/8；`check-arch-self-test` / `check-tests-index` / `check-knowledge-refs` rc=0。
**修改文件**：`tests/unit/linux/check_k1.py`（`TABLE_OFF = k0.TABLE_OFF`，注释指明真源为 `tools/testcases/arch/build_step5_bootrom.py::TABLE_OFF`；`bootrom_table()` 从 `TABLE_OFF` 读表头/表项并显式校验 magic；selfcheck 的 K3/K4 注入点同步迁到 `TABLE_OFF`，K3 显式报错按翻转计）。
**验收结果**：改造前复跑旧 `bootrom_table` 得原崩栈 `struct.error: unpack requires a buffer of 8 bytes`（rc=2）。注入 `TABLE_OFF=0`：k1 rc=2、k2 rc=2，均为 `no BootROM index table at 0x0: expected magic 0x44424f54, got 0x...`，无 `Traceback`；`cp`+md5 还原（md5 一致）后 k1/k2 均回绿。证据：运行期证据目录内固定名 `run.sh`，最终 rc=0（0 failed）。
**新发现/坑**：K2 的 R 组会以子进程跑 `check_k0.py`，其 K12 调 `apply-series --component linux`；任务进程须 `DADAO_SOURCE_ROOT=<私有 linux source>`，否则 writer guard 拒绝写共享源树（K0 143/146）。仅导出 `DADAO_SOURCE_ROOT` 即可，**不要**同时导出 `DADAO_LINUX_SOURCE`（私有源 + 共享 build 树会在增量构建中翻车）。
**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `tests/unit/linux/check_k1.py` 改动；发现项与处置：

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| selfcheck 的 K3 仍把 magic 改在镜像偏移 0（`rom_raw[0:4]`），解析迁到 `0xE000` 后不会翻转 | ✅已修 | 改为 `rom_raw[TABLE_OFF:TABLE_OFF+4]`；`flipped()` 捕获该显式 `SystemExit` 并按 K3 翻转计 | `check_k1.py --selfcheck` 19/19，K3 打印 `no BootROM index table at 0xe000 ... got 0xdeadbeef` |
| selfcheck 的 K4 仍从 `16+8` 读 hmon 表项 offset | ✅已修 | 改为 `struct.unpack_from(">Q", raw2, TABLE_OFF+16+8)` | 同上，K4 翻转（hmon 入口不在 SRAM） |
| K2 的 R 组跑 K0 时 `apply-series` 拒绝写共享源树 | ✅处置 | 证据脚本只导出 `DADAO_SOURCE_ROOT=<私有 linux source>`（不同时导出 `DADAO_LINUX_SOURCE`） | `run.sh` 最终 rc=0，K2 170/170 |
| magic 显式错误仅在 `bootrom_table()` 内抛 `SystemExit`，K2 已捕获并返回 2 | ✅确认 | 无额外改动 | 注入 `TABLE_OFF=0` 两门控 rc=2、无 Traceback |

判决：所有 finding 已修/已处置；状态置「待验收」。

### 第 1 轮 reviewer 验收

**重跑（本人执行，`DADAO_SOURCE_ROOT` 指私有 linux 源树；贴结论行 + rc）**
- `make check-linux-k1` rc=0 → `check-linux-k1: PASS (113/113)`
- `make check-linux-k2` rc=0 → `check-linux-k2: PASS (170/170)`
- `make check-arch-self-test` rc=0（`self-test: PASS`）；`check-tests-index` rc=0（509 条）；`check-knowledge-refs` rc=0（0 具体 `.work/**` 引用）
- 证据固定名 `run.sh` 重跑 rc=0：`17 PASS / 0 FAIL`，`== summary: 0 failed check(s)`

**改造前崩栈复现**：`git show HEAD:` 逐字提取旧 `bootrom_table` 跑当前 64 KiB 镜像（`magic@0=0x4e053fff`、`magic@0xE000=0x44424f54`、`count=2`）→ `struct.error: unpack requires a buffer of 8 bytes`（HEAD 版 `check_k1.py:242`），与任务书背景一致。

**独立注入**：`cp`+md5（`ab646629bdea7baf01c150f972a2ab35`）→ 改 `TABLE_OFF = 0` → k1 rc=2 / k2 rc=2，均 `no BootROM index table at 0x0: expected magic 0x44424f54, got 0x4e053fff`，`grep -c Traceback` = 0；`cp` 还原 md5 相等 → k1 113/113、k2 170/170 回绿。

**真源**：`TABLE_OFF = k0.TABLE_OFF`；`check_k1.py` 内无第二份 `0xE000` 字面量（仅注释指真源）；`check_k2.py:835` 复用 `k1gate.bootrom_table`。注：`k0_boot_probe.py` 自身仍是字面量 `0xE000`（m20-testcases-030 引入，早于本任务且约束禁改），按任务书「或与 k0_boot_probe 共用一个导入」口径合规，该冗余留上游。

**约束**：`git status -uall` 前后均仅 `tests/unit/linux/check_k1.py` + 本任务书；无 spec/契约/RTL/引擎改动；未提交（HEAD 仍为立册 commit）；完成区 9 行；任务书与本记录无运行期路径。

**判决：Accepted**
