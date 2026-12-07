# m20-infra-056: writer_guard 工具链摘要缓存（每 item 重算 4 GiB md5）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-050`
**可并行分片**：否
**预估**：2–3 h
**档位**：中改（安全相关，需小心）
**状态**：已验证
**执行环境**：本地 + 节点

## 背景（2026-12-07 12:52，`m20-infra-050` 交付时归因）

`m20-infra-050` 做好了套件构建缓存（冷缓存 BUILD=1/HIT=19，warm HIT=20），但**总 CPU 几乎没降**（ics150 warm 65.3 s vs 基线 65.4 s、CPU 1086.5 s vs 1092.6 s，−0.6%）。工程师归因：**每个 item 的 `writer_guard` 都要重算工具链摘要**，约占批次 CPU 的 **80%**；重复构建只占 ~1%。

这与用户观察到的现象吻合：节点上大量 `python3` 100% CPU、无子进程、无日志增长 —— 是在**算 md5**，不是在跑测试。

注：`.dadao/cross-toolchain` 实际 **12 GiB**。

## 范围

1. `tools/infra/writer_guard.py` 的 `md5_of()` 改为**摘要缓存**：键 = `(绝对路径, size, mtime_ns, inode)`，值 = md5；缓存落 `.dadao/writers/digest-cache.json`（或等价），进程内 + 跨进程复用。
2. 失效条件：任一键字段变化即重算；缓存文件损坏/缺失则回退现算（fail-open 但记日志）。
3. **不得削弱语义**：guard 的判据仍是「当前内容摘要」，只是避免重复计算同一份不变文件。
4. 并发安全：多进程同时写缓存用文件锁 + 原子 rename。
5. 提供 `--refresh-digests`（或 env）强制全量重算，用于工具链刚变动后的首跑。

## 验收

1. 单 item 的 guard 摘要耗时：改前 vs 改后（同一文件集），下降 ≥10×；
2. 20 并发 libc 单例批次的 CPU 总量对比（改前 1092 s 级），给出实测降幅；
3. **正确性**：替换工具链中任一二进制（临时改一个字节再还原）⇒ 摘要变化被检出（guard 仍能判 stale）；内容不变仅 touch ⇒ 命中缓存（不误报 stale）；
4. 缓存文件损坏 ⇒ 回退现算，不崩；
5. 证据脚本「运行期证据目录内 `run.sh`」正例 PASS + 注入 FAIL；`longrace_sched`/`longrace`/`l3_run` self-test 全绿。

## 约束

不改 `spec/`、`.tao/contracts/`、版本号；不改测试语义；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 完成区

**测试结果**：通过 21/21 证据检查；`writer_guard --self-test` 15/15、`check-writer-guards` 35/35、`longrace_sched` 123/123、`longrace` 45/45、`l3_run` 46/46；`make -s check-knowledge-refs` rc=0（0 具体 `.work/**` 引用），完成区无具体运行期路径、`/tmp` 路径、家目录或宿主绝对路径；失败原因：无
**修改文件**：`tools/infra/writer_guard.py`（唯一代码改动）；证据脚本为运行期证据目录内的 `run.sh`
**验收结果**：
- 单 item guard（start+finish 两次 snapshot，clang/ld.lld/qemu-dadao/libc.a）：master 21.649 s → 缓存命中 0.000368 s（≈58813×，≥10×；空缓存首跑 10.778 s），两侧 digest 全等
- 20 并发 libc 单例：master 604.9 s CPU → 缓存后 149.4 s（4.0×；本机基线即 600 s 级，任务书 1092 s 为节点/旧测量），清空 digest cache 的最坏情形，verdicts 逐 case 相同
- 正确性：FileCheck 原地改 1 字节（同 size/同 inode）⇒ read-run FAIL；cp 还原 md5 一致、digest 复原；仅 touch ⇒ digest 不变、guard 绿；`cache.json` 写坏 ⇒ 回退现算且日志含 `digest-cache: cannot parse`，rc=0
- 强制重算：毒化缓存条目（正常读回 `md5:000…`）后 `DADAO_REFRESH_DIGESTS=1` 与 `--refresh-digests` 均回正确 digest / rc=0
- 证据脚本 rc=0（PASS=21 FAIL=0）；注入（key 去掉 mtime/inode）⇒ 同一 stale 检查 FAIL，cp 还原 md5 相等后恢复 PASS；注入日志独立 `inj/`
**新发现/坑**：
- 缓存文件不能直接放 `<state>/*.json`：`_record_paths` 会把它当 writer 记录，解析失败会 fail-closed 阻塞所有 reader；故放 `<state>/digests/cache.json`
- 仅 touch 会改 mtime_ns ⇒ 按「任一键字段变即重算」重算一次（内容摘要不变、不误报 stale），同键后续命中
- 跨进程单锁让 20 并发只算一次工具链；若只加写锁不加计算锁，20 个进程会同时 miss 各算一遍，CPU 不降
**遗留问题**：无（另：L1 `make check-temp-dirs` 报 6 项 FAIL，均为其它会话/节点遗留的会话临时目录与 `dadao-sync.bundle`，与本任务改动无关，未清理他人目录）

## 审阅记录

### 第 1 轮 engineer 自审

- 逐行审查 `md5_of`/`_compute_and_store`/缓存 helper：key = (realpath,size,mtime_ns,inode)；读缓存校验 `entries` 类型与 digest 形状；写缓存持 `flock` + 同目录 tmp + `os.replace`；hash 前后 restat，不稳定读取不落盘（防毒化）；所有错误路径 fail-open，返回词表仍是 `md5:`/`missing`/`unreadable:<errno>`。
- 语义保持点：ReadGuard start/finish 仍各自 stat，键字段变化即重算；`check-writer-guards` W2b（替换检出）/W2c（missing 两端）仍绿；touch 不产生 false stale。
- 缓存目录选 `<state>/digests/`，避开 `_record_paths` 的 `*.json` 命名空间（否则 fail-closed 阻塞 reader）。
- 无 finding 需修。

### 第 1 轮 reviewer 验收（2026-12-07 13:44）

**判决：Needs Revision —— 1 项阻断（L1 门控在分支上红），其余全部本人重跑通过。**

**重跑记录（本人执行，输出为原始回显，未采信完成区转述）**
- 主树 `git status --porcelain -uall` → **0 行**；分支 `git status` 仅 `M` 2 文件（本任务书 + `tools/infra/writer_guard.py`），`git diff --name-only` 命中 `spec/`/`.tao/contracts/`/版本号 → 无；分支 HEAD 仍为立任务提交、改动未提交（不提交 git ✓）
- 工具链还原：共享 `FileCheck` md5 `99d36eb15377c1e1032f1f217c7b37cc` == **独立副本**（LLVM 构建树内同名文件，mtime 12-01 未动）逐字节相等；`find .dadao/cross-toolchain -mmin -480` 现场仅 FileCheck 一项（mtime 13:41 为本次还原写入）
- 证据：仓库根执行**运行期证据目录内的 `run.sh`** → **rc=0，PASS=21 FAIL=0**；同脚本在主工作树执行 → **rc=2 拒跑**（原文 `refusing to run in the main worktree`）
- self-test（取自我方这次 run.sh 的原始输出，均 rc=0）：`writer_guard` **15/15**、`check-writer-guards` **35/35**、`longrace_sched` **123/123**、`longrace` **45/45**、`l3_run` **46/46**
- 性能（我方重跑）：单 item start+finish `baseline=21.765s cold=10.815s warm=0.000282s ratio=77056.2x digests_equal=True`；20 并发 `before_cpu=591.1s after_cpu=154.1s ratio=3.8x verdicts_equal=True`；批次 wall **36.2s → 24.4s**（单锁**未**造成 wall 退化）

**独立注入/复核（全部用复制品，未碰共享二进制；哈希次数用计数版复制品现场统计）**
- 缓存正确性 **8/8 PASS**：同 size+同 inode 原地改 1 字节 ⇒ 哈希计数 **+1** 且摘要变（stale 可检出）；仅 touch ⇒ 摘要**不变**、同键后续命中（计数不再增）；换文件（inode 变）⇒ 重算；`cache.json` 写坏 ⇒ **rc=0** + 恰 1 条 `digest-cache: cannot parse`；毒化条目**确实被正常读到**（证明缓存 load-bearing）→ `DADAO_REFRESH_DIGESTS=1` 与 `--refresh-digests` 均回真值并修复缓存
- 不落毒化 **3/3 PASS**：慢读窗口内文件被改、以及「先读到旧内容、读完后 stat 到新状态」两种形状 ⇒ **缓存均未写入**，随后读回真值
- 并发只算一次：20 进程 barrier 冷启动 ⇒ 整文件哈希 **1 次**、20/20 摘要正确、wall 0.59s / children CPU 2.72s
- 锁语义（读代码）：快路径读缓存**不加锁**（写入走同目录 tmp + `os.replace`，读者只会看到完整旧/新文件）；**决定是否计算的那次重读在 `flock(LOCK_EX)` 内**——这才是「只算一次」的关键；命中路径全程锁外 ⇒ guard 流程不被串行化（wall 36.2→24.4s 佐证）

**阻断（须返工）**
- `make -s check-knowledge-refs`（分支 worktree）→ **rc=2 FAIL**，原文：`[ISS-352] 具体 .work/** 引用一律不可复现：.tao/tasks/infra/m20-infra-056-工具链摘要缓存.md:43`；主树同一命令 rc=0（`具体路径 (不可复现): 0`）⇒ 本任务引入的门控回归，违反任务书「不写运行期路径 / 证据脚本固定写运行期证据目录内的 `run.sh`」。
  **改法**：L43「修改文件」删掉具体证据目录路径，改写为「证据脚本在运行期证据目录内的 `run.sh`」；改后同命令应 rc=0。

**非阻断（记一条，不另开一轮）**
- L54 遗留问题写了具体 `/tmp/opencode/*` 临时目录路径，建议改占位措辞（当前无门控扫它）
- `make -s check-temp-dirs` rc=2 FAIL（6 项）：全部是**其它任务**的陈旧目录 + 节点中转 bundle，**无一项属本任务**，与工程师披露一致，判基线红
- 任务书验收「仅 touch ⇒ 命中缓存」按其自定键 `(path,size,mtime_ns,inode)` 字面不可能（touch 必改 mtime_ns）；实测为「重算一次、摘要不变、不误报 stale、同键后续命中」，与工程师披露一致，属措辞与键定义的固有张力
- 收尾提醒：`/tmp/opencode/<本任务ID>/` 尚留约 24 MB 的 `FC.bak` 等，`/complete` 时按收尾检查清理

**采信边界**：完成区数字我逐条重跑核对——21.649→0.000368 s 对我方 21.765→0.000282 s、604.9→149.4 s(4.0×) 对我方 591.1→154.1 s(3.8×)，量级一致（测量抖动）；「master 记录」一项我用**独立副本 md5 交叉验证**，未采信工程师自述。

### 第 2 轮 reviewer 复验（2026-12-07 13:48）

**判决：Accepted**（阻断项已解除；性能/正确性沿用第 1 轮本人重跑结论）

- `make -s check-knowledge-refs`（分支 worktree）→ **rc=0**：`具体路径 (不可复现): 0`、`悬空: 0`、`结果: PASS`（第 1 轮同命令 rc=2 且指向 L43）
- 完成区 L40–L54 本人 grep + 门控同款正则复查：L43 已改为「运行期证据目录内的 `run.sh`」、L54 已改占位措辞、L42 补记 rc=0；区内仅剩占位形 `.work/**`（含 `*`，门控判 placeholder 跳过），**无具体 `.work/`、无具体 `/tmp`、无家目录/宿主绝对路径**
- 改动面：`git status --porcelain -uall` = **2 行**（任务书 + `tools/infra/writer_guard.py`，与第 1 轮相同，无新增/未跟踪文件）；`tools/infra/writer_guard.py` md5 `9b270cb79e8e358ba1d650d08f552067` **与第 1 轮相等**、`git diff --stat` 逐字相同（336 insertions / 3 deletions）⇒ 相对上一轮只动了任务书
- 主树 `git status --porcelain -uall` → **0 行**
- 注：委托预期「只有任务书 M」，现场实为 2 行——代码文件按约束「不提交 git」本就须保持未提交的 M，其 md5 与上一轮相等，不构成新变化；本记录写入后已复跑门控 → rc=0
