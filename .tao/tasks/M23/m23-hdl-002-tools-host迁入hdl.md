# m23-hdl-002: `tools/host/` 迁入 `hdl/host/`

**模块**：hdl
**项目里程碑**：M23
**依赖**：`m23-tdd-001`（会改 `Makefile`/`AGENTS.md`/`docs/**` 等共享文件，须先合入）
**可并行分片**：否
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始

## 背景

`tools/host/` 是 Kaiwu-Tiny 的**宿主侧仿真/上板胶水**：`dadao_memif.{cc,h}`（Verilator DPI 内存口）、`dadao_semi.{cc,h}`（semihosting over tohost 服务）、`dadao_tsi_host.cc` / `tsi_transport.{cc,h}`（TSI 装载/放核）、`build.sh`、`README.md`。它依赖 chipyard/riscv-tools 的 `libfesvr.a`，与 `hdl/fesvr/`（同为 RTL 仿真 host 前端）职责同层，不属于仓库通用工具。

## 目标

1. `git mv tools/host hdl/host`（保留 `README.md`/`build.sh`/源码；`tools/` 下不再有 `host/`）。
2. 更新活引用：
   - `hdl/board-genesys2/uart_bringup.sh`（`host tool ... run tools/host/build.sh` 提示与任何路径）；
   - `hdl/chipyard/README.md`、`hdl/README.md`（`tools/host/...` 路径）；
   - `tests/unit/host/check_semihost_tohost.py`（注释中的 `tools/host/dadao_tsi_host`）；
   - `hdl/host/build.sh` 自指路径与 README；
   - `Makefile`/`docs`/`.opencode`/`sdd/process` 若有 `tools/host` 引用。
3. **补丁内注释不改**：`hdl/chipyard/patches/**` 里的 `tools/host/...` 属补丁正文（需重新导出才能改），按历史/provenance 豁免，逐条登记；若用户要求同步，另立补丁重导出任务。
4. 不改 `dadao_tsi_host`/memif/semi 行为。

## 验收标准（逐条贴真实 rc/输出）

1. `git diff -M --summary <BASE>` 显示 `tools/host → hdl/host` 为 rename（源码逐字节）；`tools/host` 不存在。
2. 活文件旧路径 `tools/host` 0 命中（补丁正文/历史任务/ADR 除外，逐条豁免）；`hdl/host/build.sh` 可执行、`bash -n` 通过。
3. 消费者验证：`hdl/board-genesys2/uart_bringup.sh` 的提示路径正确；`python3 tests/unit/host/check_semihost_tohost.py --help` rc=0（若需构建 host tool，至少 `--help`/静态导入通过）。
4. `check-dirs`/`check-manifests-guard`/`check-knowledge-refs`/`check-comment-refs`/`check-task-number-refs` rc=0。
5. 注入：把某消费者路径改回 `tools/host` ⇒ 断言红；`cp`+md5 还原回绿。
6. 完成区 ≤30 行、不写运行期路径。

## 约束

- 只改路径相关文件 + `hdl/host/**` + 本任务书；不改 host tool 逻辑、不改补丁、不改测试判据。
- 不 commit、不 push；临时目录 `/tmp/opencode/m23-hdl-002/`。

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
