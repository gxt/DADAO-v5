# m20-infra-040: gem5 输出目录约定（禁止仓库根 m5out）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-038`（仓库根条目门控，已合入 `96258be4d`）
**可并行分片**：否（一处流程文档 + 台账）
**预估**：10 min
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（只改文档与台账，不动代码/门控）

## 背景（2026-12-05）

一条手工试跑在**仓库根**执行：

```bash
cd <repo> && .work/source/gem5/build/DADAO/gem5.opt \
  .work/source/gem5/configs/dadao/fs.py --profile tiny --dump-geometry
```

gem5 默认把输出写到 `<cwd>/m5out/`，于是仓库根多出 `m5out/`（只有 0 字节 `stats.txt`）。当时无人报错：git 不跟踪空目录，旧门控也不看仓库根这一层。手工删除后，`m5out` 这类「运行期产物落在仓库根」的做法仍未成文禁止。

## 改动

`docs/Process-07-门控分层规范.md` 新增 **§5e 外部仿真器的输出目录（MUST）**：

- gem5 等默认写 cwd 的仿真器**必须**显式 `--outdir <运行期目录>`；
- 禁止在仓库根直接跑仿真器（`cd` 到运行期目录或给 `--outdir`，缺一即违规）；
- 机械兜底指向 L1 `check-root-entries`（`m20-infra-038`）：根上出现 `m5out/` 直接红，**不得**把 `m5out` 加进白名单。

## 验收（真实输出）

1. **门控确实会抓**（`m20-infra-038` 已实现的检查器，本任务只引用）：
   - 注入：`mkdir m5out` ⇒ `python3 tools/infra/check_root_entries.py` **rc=1**，
     报 `ERROR untracked root entry 'm5out': not in 'git ls-files' and not in manifests/repo-root-allow.toml`；
   - 还原：`rmdir m5out` ⇒ **rc=0**（`check-root-entries: PASS`）。
2. `python3 tools/infra/check_root_entries.py --self-test` ⇒ `self-test: PASS`。
3. `make check-root-entries` 在 L1 成员列表内（`_locked-check` 依赖行已含该目标）。
4. `make check-knowledge-refs` rc=0（新增文档无具体 `.work/**` 硬编码、无悬空引用）。

## 完成区

- **改动文件**：`docs/Process-07-门控分层规范.md`（新增 §5e，8 行）；本任务书；`milestones-m20.md` 一行。
- **门控证据**：`mkdir m5out` ⇒ `check_root_entries.py` rc=1（错误行点名 `m5out`）；`rmdir m5out` ⇒ rc=0 PASS；`--self-test` PASS；`make check-knowledge-refs` rc=0；`make check-milestones-fresh` PASS。
- **未做**：未改 `m20-infra-038` 的检查器与白名单（该门控已足够覆盖本场景，且白名单明确不放 `m5out`）。
