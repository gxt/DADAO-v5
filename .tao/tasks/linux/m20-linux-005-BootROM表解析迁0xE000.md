# m20-linux-005: Linux 门控的 BootROM 表解析迁 0xE000

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-testcases-028`（64 KiB BootROM，索引表 `@0xE000`）、`m20-testcases-030`（K0 侧已迁）
**可并行分片**：否（同改 `tests/unit/linux/`）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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
