# m22-chipyard-014: 规格按裁定更新（取指 0 项 / cs 两情形 / 时间源待定）

**模块**：chipyard
**项目里程碑**：M22
**依赖**：`m22-chipyard-006`（规格基线，已验证）
**可并行分片**：是（只改 `docs/`，与 007 的 chipyard 补丁文件不相交）
**预估**：4–8 h
**档位**：中改（文档修订，复核 ≤40 min）
**状态**：已验证
**派发条件**：无（006 已合入）

## 背景

用户 2026-12-12 对 `docs/core-gewu-machine-state.md` 的初稿给出裁定，文档需按裁定收敛：

- 取指：选 **0 项（无缓冲、每指令直接取指）**，Tiny 2 拍/条、Vast 3 拍/条；1 项/2 项/8-beat 只作对照。
- `cs.*` 不能笼统写「3 读 ⇒ +1 拍」：
  - `cs.n/z/p`：先读条件寄存器，再读被选源（两次单读，2 拍；不需要同拍两个读口）；
  - `cs.eq/ne`：先同拍读两个条件，再读源（2 拍；源与条件重合时 1 拍；也可能无需加拍）。
- `rd` **2R1W**：`rrrr` 仅当两个目的都非 `rd0` 时多一拍（通常一个为 `rd0` ⇒ 1 拍）。
- `rf` **2R1W**：`ftfma`/`fofma` 三源读多一拍。
- `MemUnit`：**stall 到 `resp`**。
- `GewuUart`/`GewuBlk`/`GewuLlc`：本期**只定义端口**（TSI 可加载 kernel/initramfs，时间约 6–25 分钟，用户接受）。
- `ADR-0069` D3：就地修订（已改）。
- **时间源未裁定**：现实现是核 `cycles`；备选 `GewuTime` 专用计数器。文档不得把任一方写成已定，只列差异与影响。

## 目标

1. 更新 `docs/core-gewu-machine-state.md`：
   - 第 3 节取指缓冲行改为「0 项（已定）」；
   - 第 4 节保留四方案对照，但明确**选 0 项**；删除「1 项/2 项为默认推荐」的表述；分支代价按 0 项；
   - 第 5.1/5.2 节按 `cs.n/z/p` 与 `cs.eq/ne` 两种情形重写读写数；端口结论改为 `rd`/`rf` 均 **2R1W**；`rrrr` 条件性多一拍；删除 3R2W/3R1W 推荐与第二写口估算；
   - 第 7 节拍数表按 0 项（单条=稳态=Tiny 2 / Vast 3），`cs.*`/`rrrr` 写「1 或 2 拍（按上述情形）」；`ftfma` +1；
   - 第 6 节写实「stall 到 `resp`」；
   - 第 10 节时间基改为「**未定**：现实现核 `cycles`；备选专用计数器；影响列清」，删除「GewuTime 是唯一计数器/不再由核提供」的既成事实措辞；
   - 第 14 节按裁定更新（已定项标已定，时间源与 PTE 缓存保留待定）；
   - 附录 A 的时间基确认项改为「tick 源未定；Gewu 只拥有时间状态与接口」。
2. 与 `ADR-0069` D3 修订文本保持一致（D3 已写「tick 源参数化」）。
3. 不新增/删除章节结构；不做与裁定无关的改写。
4. **可达 FAIL ≥1 路**：把第 4 节稳态改回 1 项/2 项的 1.5/2 或把 `cs.*` 写成「一律 +1 拍」⇒ 文档一致性检查红；还原后绿（`cp`+md5）。
5. 门控：`check-knowledge-refs`、`check-dirs`、`check-index-blobs`、`check-no-residue`、`check-tasks` rc=0；`run.sh`（文档存在/引用/对账/注入）rc=0。

## 验收（逐条贴真实 rc/输出）

1. 第 3/4/5/6/7/10/14 节与附录 A 的修订位置；`grep` 证明旧推荐（3R2W、1 项默认、GewuTime 唯一计数器）已无残留。
2. 4 个裁定点的文字与用户原话一致：0 项；cs 两情形；rd/rf 2R1W；stall；uart/blk/llc 只定义。
3. 时间源明确标「未定」，两种方案影响列清，不偏向任一方。
4. 可达 FAIL（见目标 4），注入/还原 `cp`+md5。
5. 门控 rc=0；不改 RTL/spec/contracts；不提交 git；完成区 ≤30 行；不写运行期路径。

## 约束

- 独立 `git worktree`（分支 = 任务号）；只改 `docs/` 与任务书；不碰 `components/chipyard/patches`（与 007 并行）。
- 代码/文档正文不写任务号；不写运行期路径。
- 完成区不写运行期路径。

## 待裁定

- 时间源（核 cycle vs 专用计数器）仍待用户决定；本任务只记录，不选边。
- PTE 缓存口径按机型（Kaiwu-Tiny 无 PTW/MMU ⇒ 无；Kaiwu-Vast 的 `GewuPtw` 需要，规模/组织由实现定、按 profile 生效；核类型不改变该事实）；本期是否只留参数仍待定。

## 完成区

**测试结果**：运行期证据目录内 `bash run.sh` rc=0（一致性 91 项、4 路注入、6 门控全绿）；`bash run.sh --inject` rc=0；主工作树执行 rc=2。
**修改文件**：`docs/core-gewu-machine-state.md`、本任务书。未改 RTL/spec/contracts，未提交 git。
**验收结果**：`check-knowledge-refs`/`check-dirs`/`check-index-blobs`/`check-no-residue`/`check-tasks`/`check-run-artifacts` 均 rc=0；注入 steady（0 项稳态改 1.5/2）→ rc=1；cs（「`cs.*` 一律 +1 拍」）→ rc=1；stall（删「stall 到 `resp`」）→ rc=1；pte（`pteCacheEntries` 改回按核 0/0/MSHR）→ rc=1；四次 `cp`+md5 还原后 rc=0。
**新发现/坑**：① 0 项下第 7 节单条=稳态，1 项/2 项只作对照；② 2R1W 使 `cs.n/z/p` 走两次单读、`cs.eq/ne` 与 `rrrr` 条件性多拍，不能写「3 读一律 +1 拍」；③ 时间源未定须同步第 10/13 节，否则残留「单一来源/单一时间源」；④ PTE 缓存按机型（Tiny 无 PTW/MMU、Vast 需要）而非按核；⑤ `ADR-0069` D3 已写「tick 源参数化」，附录须同文。
**遗留问题**：时间源（核 `cycles` vs `GewuTime`）与 PTE 缓存本期是否只留参数仍待定（文档第 14 节第 4/7 项）。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F1 第 7 节定义仍写「fetch-word 方案」，与 0 项不符 | ✅已修 | 改为「0 项直接取指」 | 一致性 80 项 rc=0 |
| F2 第 14 节第 2 条「`cs.eq/ne` 通常 1 拍」夸大 | ✅已修 | 改为「源与条件重合时 1 拍、否则 2 拍」 | 同上 |
| F3 第 5.1/5.2 仍有「第二写口」否定句，grep 无法清零 | ✅已修 | 改为「不增加写口」「无额外读口与写口」 | `grep 第二写口` 无命中 |
| F4 时间源未定与第 1.2/2.11/11 节「单一来源/目标迁移」冲突 | ✅已修 | 逐处标 tick 源未定或条件化 | 一致性 time/* 全 ok |
| F5 文档/完成区禁任务号、日期、运行期路径 | ✅已验 | — | check.py forbidden 全 ok |

**判决**：F1–F5 已修/已验；3 路注入可达 FAIL 且 `cp`+md5 还原回绿；状态置 `待验收`。

### 第 2 轮 engineer 自审（reviewer Needs Revision）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| F6（阻断）`pteCacheEntries` 按核分列（wuming 0 / wuqing 0 / wuxing MSHR），与机型事实不符 | ✅已修 | 第 2.4/3/14 节与任务书待裁定改为「Kaiwu-Tiny 无 PTW/MMU ⇒ 无；Kaiwu-Vast 需要（规模/组织由实现定，按 profile 生效）；核类型不改变」 | `pte/*` 断言全 ok；pte 注入 rc=1、还原 rc=0 |
| F7 第 13 节「单一时间源」与第 10 节「未定」矛盾 | ✅已修 | 改为「时间源未定（核 `cycles` / 专用计数器）」；禁词表增「单一时间源」 | `outline/time-undecided` ok；一致性 91 项 rc=0 |
| F8 第 12 节「fetch-word 命中/未命中」在 0 项无缓冲下无对应物 | ✅已修 | 改为「取指与执行分拍（0 项无 fetch-word）」 | `trace/no-fetch-word-hit` ok |
| F9 证据脚本无执行位（直跑 rc=126） | ✅已修 | `chmod +x run.sh check.py`；完成区改「`bash run.sh` rc=0」 | `ls -l` 为 `-rwxrwxr-x`；`bash run.sh` rc=0 |
| F10 PTE 口径无注入反例 | ✅已修 | `check.py` 增 4 条 PTE 断言；`run.sh` 增 pte 注入（独立 tag/日志） | `inject/pte-red rc=1`、`restore-md5`、`inject/pte-green rc=0` |

**判决**：F6–F10 已修/已验；一致性 91 项、4 路注入、6 门控 rc=0；状态保持 `待验收`。

### 第 1 轮 reviewer 验收

**重跑记录（全部亲跑，命令在任务 worktree 仓库根执行）**
- 证据脚本：运行期证据目录内的 `run.sh` → rc=0；`consistency: ok=80 fail=0`；`scope: unexpected=none`；5 门控 PASS；三路注入 `steady/cs/stall` 各自 `red rc=1` → `cp` 还原 md5 相等 → `green rc=0`。
- 同脚本 `--inject` → rc=0（`SUMMARY-INJECT: PASS failures=0`）。
- 主工作树执行同脚本 → rc=2（`refusing to run in the main worktree`），主树 `git status` 未被污染。
- `make -s check-knowledge-refs / check-dirs / check-index-blobs / check-no-residue / check-tasks / check-run-artifacts` → 均 rc=0（`check-tasks` 另报 1 条报告型提示，不阻断）。
- **独立注入**：把第 14 节第 4 项「时间基来源（待定）」改为「（已定）」→ `FAIL ruling/14-4-pending`、`consistency: ok=79 fail=1`、`run.sh` rc=1；`cp` 备份还原后 md5 与注入前相等（`e2074dd9aa7f921bb2bb8ccee8885d0d`）→ 复跑 rc=0、`ok=80`。
- 变更集：`git status --porcelain -uall` 仅 `docs/core-gewu-machine-state.md` + 本任务书；`BASE..HEAD` 为空（`BASE=HEAD=175c8c81719f0a79cc281805e4293bd4b6fa4ea6`）⇒ 未提交、无越界改动。
- grep：文档与本任务书均无任务号、无运行期路径、无日期；文档无 `3R2W`/`3R1W`/`第二写口`/`唯一计数器`/`不再由核提供`/`默认 1 项`/`cs.* 一律 +1`。

**约束核验**：五项裁定中取指 0 项（第 3/4/7/14 节一致、第 4 节无「默认」）、`cs` 两情形、`rd`/`rf` 均 2R1W（`rrrr` 条件性多拍、`ftfma` +1、第二写口估算无残留）、`MemUnit` stall 到 `resp`、`GewuUart`/`GewuBlk`/`GewuLlc` 只定义端口 —— 逐条核过均落地；时间源在第 1.2/2.11/10/11/14 节与附录 A 均标「未定」并列两方案影响，与 `ADR-0069` D3「tick 源参数化」同文；第 7 节单条=稳态=0 项（Tiny 2 / Vast 3）、`cs.n/z/p` 执行 2 拍、`cs.eq/ne` 执行 1 或 2 拍，与第 4 节口径一致；第 14 节 7 项（5 已定 / 2 待定）与任务书一致。

**阻断（用户 2026-12-12 更正：PTE 缓存按机型，不按核）**：文档仍按核分列 —— `docs/core-gewu-machine-state.md:254`（第 3 节 `pteCacheEntries` 行按 wuming/wuqing/wuxing 三列填 `0` / `0（预留）` / `PTE 级 MSHR`）、`:114`（第 2.4 节 `pteCacheEntries=0`（默认）标 `（wuming）`）、`:512`（第 14 节第 7 项「wuming 默认 0 项；wuqing/wuxing 的 PTE 级 MSHR…」），本任务书「待裁定」第 2 条同口径。须改为：**Tiny 无 PTW/无 PTE 缓存；Vast 的 `GewuPtw` 需要 PTE 缓存（规模/组织由实现定，参数按 profile 生效）；核类型不改变该事实**。

**非阻断 finding**：① `docs/core-gewu-machine-state.md:495`（第 13 节）「`GewuTime`：单一时间源」与第 10 节「未定」矛盾（改前已有，建议收尾一并改）；② `:481`（第 12 节）「fetch-word 命中/未命中」在 0 项无缓冲下无对应物（改前已有）；③ `run.sh`/`check.py` 无执行位，须 `bash` 调用（直跑 rc=126）；④ `check.py` 无 PTE 缓存口径断言，建议补可注入 FAIL 的断言防回退。

**判决**：**Needs Revision** —— 阻断项为 PTE 缓存按核分列表述（上段三处 + 任务书待裁定第 2 条）；其余验收项在本轮重跑下全部通过。

### 第 2 轮 reviewer 验收

**重跑记录（全部亲跑，任务 worktree 仓库根执行）**
- 运行期证据目录内 `run.sh`（可直接执行）→ rc=0；`consistency: ok=91 fail=0`；`scope: unexpected=none`；6 门控 PASS；4 路注入 `steady/cs/stall/pte` 各 `red rc=1` → `cp` 还原 md5 相等 → `green rc=0`。
- 同脚本 `--inject` → rc=0（`SUMMARY-INJECT: PASS failures=0`，pte 段红字 `doc/forbidden:PTE 级 MSHR`、`pte/s3-row-machine`、`pte/s3-no-per-core-row`）；主工作树执行 → rc=2（`refusing to run in the main worktree`），主树 `git status` 未污染。
- 6 门控直跑：`check-knowledge-refs`/`check-dirs`/`check-index-blobs`/`check-no-residue`/`check-tasks`/`check-run-artifacts` **均 rc=0**。
- **独立注入 ×3**（我改被测文档、重跑同一脚本、还原）：删第 14 节第 7 项机型三短语 → `FAIL pte/s14-machine-rule`、rc=1；删 2.4 节规则短语 → `FAIL pte/s2-machine-rule`、rc=1；删第 3 节规则短语 → `FAIL pte/s3-machine-rule`、rc=1；三次 `cp` 还原 md5 均 `6dd532a970da28b684e346f625f22ad6` 相等，复跑均 rc=0、`ok=91`。
- 变更集：`git status --porcelain -uall` 仅 `docs/core-gewu-machine-state.md` + 本任务书；`BASE=HEAD=175c8c817…` ⇒ `BASE..HEAD` 空 = **未提交**；文档 md5 与验收前一致；`docs/` 无备份残留。

**阻断项复核（PTE 缓存按机型）**：已改写且四处一致 —— 2.4 节 `:114`、2.6 节 `:140`、第 3 节表行 `:254` + 规则句 `:261` + `:263` 例外、第 14 节 `:514`，与本任务书「待裁定」第 2 条同文，均为「Kaiwu-Tiny 无 PTW/MMU ⇒ 无 PTE 缓存；Kaiwu-Vast 的 `GewuPtw` 需要 PTE 缓存（规模/组织由实现定，参数按 profile 生效）；wuming/wuqing/wuxing 的核类型不改变该事实」。旧按核表述（`0（预留）`、`PTE 级 MSHR`、`pteCacheEntries=0`、`wuming 默认 0 项`、`wuqing/wuxing 的 PTE 级 MSHR`）在文档中 grep **零命中**（仅本轮审阅记录原文引用处命中）。

**PTE 断言可达性**：`check.py` 实有 **5 条** `pte/*` 断言 + 禁词 `PTE 级 MSHR`；5 条**全部在本轮亲测红过**（`s3-row-machine`/`s3-no-per-core-row`/禁词 由脚本 pte 注入触发；`s14`/`s2`/`s3-machine-rule` 由上述独立注入触发），每次还原回绿。

**非阻断修复确认**：第 12 节 `:483`「取指与执行分拍（0 项无 fetch-word）」✓；第 13 节 `:497`「时间源未定（核 `cycles` / 专用计数器）」✓；`run.sh`/`check.py` 均 `-rwxrwxr-x`、可直接执行 ✓；禁词表增 `单一时间源`/`fetch-word 命中`/`PTE 级 MSHR`/`wuming 默认 0 项` ✓。

**非阻断 finding**：第 2 轮自审 F10 与完成区写「4 条 PTE 断言」，现场为 **5 条** `pte/*` 断言（另 1 条禁词）——完成区数字笔误，收尾改一处即可。

**合并风险**：master 现停在 `decf1f3bb…`（较任务基点领先 3 个 m24 提交）；`git diff 175c8c817..master -- <两文件>` 空、`git log --all --not master -- <两文件>` 空 ⇒ 两文件**无他人改动/删除行**；但 `git merge-base --is-ancestor master HEAD` 不成立 ⇒ squash 前**必须先 rebase**，rebase 后须复跑 `run.sh` 与 6 门控（`BASE` 会变）。

**判决**：**Accepted** —— 阻断项已消除，全部验收命令在本轮重跑下通过；最终接受由架构师终审。
