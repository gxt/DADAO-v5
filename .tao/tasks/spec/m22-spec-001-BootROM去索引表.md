# m22-spec-001: BootROM 去 image index table（spec + ADR）

**模块**：spec
**项目里程碑**：M22
**依赖**：无（用户 2026-12-09 裁定）
**可并行分片**：否（单册 `DADAO`/`Kaiwu` + ADR）
**预估**：2–4 h
**档位**：中改（规范正文 + ADR，复核 ≤40 min）
**状态**：待开始
**派发条件**：无

## 背景

用户 2026-12-09 裁定：**不再需要 image index table**，Tiny/Vast 两个 profile 都删除；hmon/smon 不再用固定偏移/固定大小，改用 `objcopy` 等工具生成 flat binary、按 **8 字节对齐**拼接，**每段实际偏移与大小在构建时写入代码**（如 `--defsym` / 生成常量头），运行期不解析表。

现状（`spec/Kaiwu-测试机运行环境.md`）：
- `§6.1 image index table（两 profile 共用格式）` 整节；
- `§6.2` Tiny 布局 `0x1F00–0x1F2F` 的表项、`0x1F30–0x1FFF` 保留区；
- `§6.2` Vast 的 64 KiB 布局描述提到表与载荷偏移；
- `§6` 正文多处 “image index table” 引用；
- `ADR-0043` 的 boot handoff 契约（D1/D2 表/ELF 装载）。

本任务**只改规范正文与 ADR**，不改生成器/固件/测试（另立 `m22-testcases-001`）。

## 目标

1. 删除 `§6.1` 整节；`§6.2` 中 Tiny 的 `0x1F00` 表项与相关保留区描述改为「无表」。
2. 重写 `§6.2` 的 Tiny/Vast 布局契约：
   - 镜像 = **power flat 段 + hmon flat 段 +（Vast）smon flat 段**，按 **8 字节对齐**顺序拼接；
   - 各段偏移/大小**不冻结为规范常量**，由构建器计算并写入加载代码（power 搬 hmon、hmon 搬 smon）；
   - 运行期不解析任何表；搬移长度 = 构建时写入的段大小，8 字节对齐。
3. 清理 `§6` 正文所有 “image index table” 引用（改为“构建期段常量”或删除）。
4. 就地修订 `ADR-0043` 的 D1/D2（按用户裁定），在 ADR 里记录「删除表、改构建期常量」；decision 变更逐条写明。
5. 版本号**不升**（用户未认可升号）；如需升号，列「待裁定」。

## 验收（逐条贴真实 rc/输出）

1. `spec/Kaiwu-测试机运行环境.md` 中 `image index table`、`§6.1` 标题、`0x1F00` 表项、`0xE000` 表偏移全部 0 命中（`grep -n` 贴空结果）；新增布局段落贴行号与内容。
2. `ADR-0043` 修订 diff；decision 变更逐条列出。
3. 门控：`check-spec-refs`、`check-spec-drift`、`check-spec-numbering`、`check-spec-changelog`、`check-spec-purity`、`check-contracts-pending`、`check-knowledge-refs`、`check-sync-nonmaskable`、`check-tasks` 真实 rc=0。
4. **可达 FAIL ≥1 路**：在 spec 里临时保留一处 `image index table` 引用（或恢复 `§6.1` 标题）⇒ grep 断言红；`cp`+md5 还原后回绿。
5. 不改 `components/**`、`tests/**`、`tools/**`；不升版本号；不提交 git；完成区 ≤30 行，不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；**不提交 git**。
- `spec/` 为唯一技术真源；不复制实现注释；不引入 RISC-V/其它 ISA 的 boot 约定。
- ADR 修订按 `docs/Process-03`：就地修订须在 ADR 内标修订记录；decision 变更逐条可追溯。
- 不写「表格式」的新替代格式；新契约就是「无表 + 构建期常量」。

## 待裁定

- 版本号是否升级（默认不升）。
- 8 字节对齐之外是否还有段间最小间隔要求（默认无）。
- Vast 的 smon 段是否仍由 hmon 搬移（默认是；若改为 power 直接搬，写进待裁定）。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录
