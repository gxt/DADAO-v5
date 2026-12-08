# m20-gem5-027: `exec/cfx_alloc.inc` 生成物漂移（`make check-gem5-decode` 红）

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-gem5-026`（同组件写者，等其合入）
**可并行分片**：否
**预估**：0.5–1 h
**档位**：小改
**状态**：已验证
**执行环境**：本地

## 背景

`make check-gem5-decode` 在 master 红：

```
gen_decode_table: drift detected (regenerate with tools/gem5/gen_decode_table.py):
  stale: .work/source/gem5/src/arch/dadao/exec/cfx_alloc.inc
```

主会话已现场比对：**唯一差异是生成文件头部注释的来源措辞**（`contract-cfx-aliases.md` vs `contract-cfx-aliases.md §1`），代码体（`kCfxAllocated` 表）逐字节相同。根因是生成器/契约标题变了、补丁内生成物未重导出。

## 范围

1. 在**私有树**按 Process-01 重放 master 补丁集；
2. 用 `tools/gem5/gen_decode_table.py` 重新生成（只应改 `cfx_alloc.inc` 的注释行）；
3. 按 Process-01 重导出该文件的补丁（`components/gem5/patches/src/arch/dadao/exec/cfx_alloc.inc.patch`），`series` 行数不变；
4. 复核 `gen_decode_table --check` 无 drift、`make check-gem5-decode` rc=0（264 行断言 + 263/391/30/2 不变）。

## 验收

- 主树合并后 `make check-gem5-decode` **rc=0**；
- 除该注释行外无任何内容变化（`git diff` 证明）；
- `check-patch-tree --source-state gem5`、`check-component-changelog` PASS；`check-index-blobs` PASS（新导出补丁的 index 哈希一致）。

## 约束

不改 `spec/`、契约、版本号；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行。

## 完成区

**测试结果**：通过 27/27（运行期证据目录内 `run.sh`，含 2 处注入自检）；失败 0。
**修改文件**：
- `components/gem5/patches/src/arch/dadao/exec/cfx_alloc.inc.patch`（重导出：仅头部注释行 + 派生 `index` 哈希变）
- `components/gem5/changelog.md`（追加 m20-gem5-027 一条）
- 本任务书（状态 + 完成区）

**验收结果**：
- `gen_decode_table --check`（私有源根）：`OK (263 rows, batches …)`，无 drift。
- `make check-gem5-decode`（私有源根）rc=0：`positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`。
- `check-patch-tree`（私有源根）rc=0：gem5 110 patches、0 problem；`--source-state gem5` OK（`count=1 clean=True content=OK`）。
- `check-index-blobs` rc=0（365 new-file OK）；`check-component-changelog` PASS。
- `git diff` 证明补丁内只有注释行（旧→新）+ 派生 `index` 哈希变化，`kCfxAllocated` 表与其余行逐字节不变；`series` 110 行不变。
- 注入自检：树内注释回退 ⇒ `--check` FAIL（`stale: … cfx_alloc.inc`），`cp`+md5 还原回绿；补丁副本 `index` 哈希翻转 ⇒ `check-index-blobs` FAIL，原补丁 OK。

**新发现/坑**：
- 漂移根因：生成器注释措辞随契约标题更新（加 `§1`），补丁内生成物未重导出；生成物属确定性数据产物，逐字节比对即可（Process-01 §7.2 例外）。
- `private_source.sh` 依赖 `.cache` 镜像，任务 worktree 需补 `.cache` 软链。
- `gen_decode_table.py` 默认写共享树，任务必须显式 `--source <私有树>`。

**遗留问题**：无。

## 审阅记录

### 第 1 轮 engineer 自审

- 逻辑正确性：补丁由私有树 `git diff <base>` 导出，重放到 base 后内容与生成器输出一致（`check-patch-tree` ⑥/⑨ `content=OK`）；`kCfxAllocated` 表逐字节未变，仅注释行及其派生 `index` 哈希变。
- 边界：`series` 110 行不变；`make_patch.py` 仅重写 1 份，其余 109 份逐字节一致不替换。
- 防造假：`run.sh` 每条断言有可达 FAIL，含 2 处注入（注释回退、`index` 哈希翻转）实测红 → `cp`+md5 还原 → 绿。
- 范围：仅改补丁 + changelog + 本任务书；生成器/`spec/`/契约/版本号零改动；共享源树 clean 未触碰；主工作树 0 行。
- 未决 finding：无。

### 第 1 轮 reviewer 验收

- 重跑（本人执行，全部为本机真实输出/退出码，未采信完成区数字）：
  - 补丁还原成文件后与 master 版 `diff`：**仅 `// Source:` 一行旧→新**；剔除该行两侧 md5 同为 `66b03cbc…`，`kCfxAllocated` 至文件尾 md5 同为 `2f2d0d4b…`（表逐字节相同）。
  - `git hash-object` 新生成物 = `4ccb68b758…` == 补丁 `index 0000000..4ccb68b`；`check-index-blobs` rc=0（365 new-file OK）；`series` 110 行。
  - `gen_decode_table --check`（私有源根）rc=0：`OK (263 rows, batches …)`；`make check-gem5-decode`（私有源根）`MAKE_RC=0`，`summary: positive 263/263, negative 391/391, legality 30/30, legacy 2/2, failures 0`。
  - `check-patch-tree`（私有源根）rc=0：`12 patch set(s), 486 patches OK`（gem5 110）；`--source-state gem5` rc=0：`OK … count=1 clean=True content=OK`；`check-component-changelog` rc=0 `PASS`。
  - `make_patch.py` 在临时树真跑（先把该补丁回退为 master 版再导出）：`1 written, 109 unchanged`，产物 md5 `fb1adee7…` 与分支逐字节一致、`patches/` 与分支全同、`series` 110 行。
  - 证据脚本：仓库根执行运行期证据目录内的 `run.sh` → rc=0、27 PASS / 0 FAIL；在主工作树执行同一脚本 → rc=2 拒绝（`refusing to run in the main worktree`）。
- 独立注入（`cp`+md5 备份，未用 git checkout）：把补丁内 `// Source:` 注释回退为旧措辞 → 同一脚本 rc=1、10 项 FAIL（含 `content changed lines … actual=0`、`private_source(default) rc=1`）；`cp` 还原后 md5 `fb1adee7…` 相等 → 重跑 rc=0、27 PASS。
- 约束核验：变更集 = 补丁 / changelog / 本任务书 3 文件（`git diff --name-only master` 现场输出），无 `spec/`、契约、版本号、生成器改动；`.cache` 被 `info/exclude` 忽略、不入变更集；主工作树 `git status --porcelain -uall` 0 行（注入前后各一次）；快照 md5 对账 changelog `8a4e49eb…`、`series` `709ab185…` 与开工快照一致（任务书 md5 因本记录写入而变）。
- 判决：**Accepted**。
