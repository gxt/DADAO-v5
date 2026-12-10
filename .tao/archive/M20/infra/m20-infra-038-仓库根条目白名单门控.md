# m20-infra-038: 仓库根条目白名单门控（防远端路径本地落地）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（一个检查器 + `Makefile` 一行 + 一份白名单数据 + 一处文档；同改 `Makefile` 的任务须串行）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地（主控机；不碰组件源树、不重建任何东西）

## 背景（2026-12-04 事故）

`m20-linux-020` 的会话在同一条远端同步脚本里混用了两种路径语义：

```bash
H=<节点别名>; R=<节点上的仓库根>
rsync -a ... $H:$R/.work/<目录>/          # 正确：rsync 认识 host:path
mkdir -p $H:$R/.work/<目录>/              # 错误：mkdir 只认本地路径
```

`mkdir` 把 `zzx202:<节点仓库根>/.work/...` 当成本地相对路径，于是在**仓库根**建出一个**名字字面为 `zzx202:`** 的目录树（全空，28 K，2026-12-04 20:41 已由主会话手工删除）。

**没有人报错**：git 不跟踪空目录 ⇒ `git status` 干净；`check-dirs` 只校验 `manifests/install-dirs.lock.toml` 里的安装目录；`check-temp-dirs` 只看 `/tmp/opencode`；`check-no-residue` 也不覆盖仓库根条目。同类事故可以无声重演。

## 目标

新增 L1 门控 `check-root-entries`：**仓库根的直接条目**必须来自「git 跟踪集合 ∪ 运行期白名单」，且名字含 `:` 的一律失败。

## 范围（逐条）

### 1. 新检查器 `tools/infra/check_root_entries.py`

- **跟踪集合（机械派生，不手写）**：`git ls-files -z` 取顶层组件；根下的跟踪文件也计入。
- **白名单**：`manifests/repo-root-allow.toml`，只放**运行期**条目（预期：`.work`、`.cache`、`.dadao`、`.tao`、`.opencode`、`.git` 等），每项必须带一行理由；白名单自身缺文件 ⇒ 明确报错（不 vacuous PASS）。
- **断言**：
  1. 根下每个条目 ∈ 跟踪集合 ∪ 白名单，否则 FAIL 并点名；
  2. 条目名含 `:` 或 `/` ⇒ **无条件 FAIL**（远端路径误落的特征），即使出现在白名单里也不例外；
  3. 白名单里列出但磁盘上不存在的条目 ⇒ 报告（提示白名单过期），不阻断或按 `--strict` 阻断（实现时二选一并写进 help）。
- **只报告不删除**（清理由主会话按用户裁定执行）。
- **`--self-test`** 至少覆盖：未跟踪目录 ⇒ FAIL；含冒号名字 ⇒ FAIL；白名单目录 ⇒ PASS；白名单缺文件 ⇒ 报错。

### 2. `Makefile`

- 新增 `check-root-entries:` 目标，并**挂进 `_locked-check` 的依赖列表**（与 `check-dirs` 并列，即进 L1）。
- `help` 加一行说明。

### 3. 文档

- `docs/Process-07` 的 L1 分层表补一行（与 `check-dirs` 同格措辞）。
- `manifests/repo-root-allow.toml` 头部注释写明：**新增运行期目录必须先加白名单，否则 L1 红**。

### 4. 先核重叠（避免第二套检查）

实施前确认 `check-dirs` / `check-no-residue` / `check-temp-dirs` 是否已覆盖「仓库根条目集合」这一面；若有重叠，在任务书完成区写明**为什么不扩展既有检查器而是新增**（不重叠就不写）。

## 验收（逐条贴真实 rc）

1. 注入：`mkdir "zzx202:"` ⇒ `make check-root-entries` **FAIL** 且点名该条目；
2. 删除后 ⇒ **PASS**；
3. 白名单目录（`.work`）存在时不误报；把某白名单项改名/删除 ⇒ 按第 1 条 3）的口径报告（写明选了哪种）；
4. `--self-test` rc=0，覆盖上述四类；
5. 该成员在 `make check`（L1）里 rc=0；`make check-knowledge-refs` rc=0；
6. 证据脚本落**运行期证据目录内的 `run.sh`**，必须含「注入 → FAIL → `cp`+md5 还原 → 回绿」四段的真实输出。

## 不做

- 不自动删除任何目录、不改 `.gitignore`、不改既有检查器的判定口径；
- 不做「全仓目录白名单」（那是 `check-dirs` 的职责），本件只管**仓库根这一层**。

## 完成区

**测试结果**：
- `make check-root-entries` rc=0；检查器基线 rc=0；`--self-test` 11 例全 PASS rc=0。
- 注入 `mkdir 'zzx202:host'` ⇒ rc=1 点名该条目；删除后 rc=0。白名单注入 `root:evil` ⇒ rc=1（白名单不能洗白冒号名）；`cp`+md5 还原（`238531d8…`）后 rc=0。
- `make check-knowledge-refs` rc=0；`make check-writer-guards` rc=0（35/35 PASS）。
- 证据 `run.sh` rc=0（`EVIDENCE: PASS`），日志落证据目录并命名 `m20-infra-038-evidence.log`。
- `make -k check` rc=2：3 处 `Error 1`（run-artifacts / temp-dirs / private-dirs），逐条主树同红（本轮 `make` 实测 rc=2、同名违例）。

**修改文件**：新增 `tools/infra/check_root_entries.py`、`manifests/repo-root-allow.toml`；改 `Makefile`（target/`.PHONY`/`_locked-check`/help）、`docs/Process-07-门控分层规范.md`（1.1 登记一行）；运行期证据目录内的 `run.sh` 与 `m20-infra-038-<purpose>.log`（不入库）。

**验收结果**：真实 rc 见上；注入→FAIL→还原→回绿四段由 `run.sh` 逐项打印，`--self-test` 各分支均可达 FAIL。

**复核**：第 1 轮 Needs Revision（3 处 .work 引用）→ 第 2 轮 Accepted（2026-12-05；knowledge-refs rc=0、self-test 11/11、注入 rc=1/还原绿）。

**新发现/坑**：
- `check-writer-guards` S1b 已由 master `a709fdadb` 修复，合并后 35/35 PASS。
- `.cache`/`.vscode` 在任务 worktree 常不存在：默认只 WARN、`--strict` 才阻断（help/文档已写明）。
- 重叠核查：`check-dirs`、`check-temp-dirs`、`check-private-dirs`、`check-run-artifacts` 均不枚举仓库根条目 ⇒ 无重叠，故新增而非扩展。

**遗留问题**：3 项 KNOWN-RED，均主树同红、非本件：① run-artifacts：`m19-integ-005` 旧命名日志（`gem5/qemu-build*`、`inst-rep`）；② temp-dirs：系统临时根下 m20-close、m20-linux-018(-review)、m19-fpga-011 陈旧目录；③ private-dirs：`m19-chipyard-025/026` 四个已验证任务陈旧私有目录。本件无未修 finding。

### 第 1 轮返工处置

| reviewer finding | 处置 | 改了什么 | 复验 |
|---|---|---|---|
| 3 条具体 `.work/**` 引用致 knowledge-refs rc=2 | ✅已修 | 改为「运行期证据目录」「任务私有目录」「旧命名日志」 | `make check-knowledge-refs` rc=0 |
| KNOWN-RED 计数不符（实测 5 处、漏 milestones-fresh） | ✅已修 | 合并 master 后重跑，现 3 处；逐条主树同红 | `make -k check` rc=2（3 处 Error 1） |
| 证据日志落在系统临时根 | ✅已修 | 移至证据目录并命名 `m20-infra-038-evidence.log`；临时日志已清 | `ls` 证据目录 |

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 注释乱码「重��的」 | ✅已修 | 改为「重复」 | `py_compile` + self-test rc=0 |
| `_write_allowlist` 用 repr+replace 拼 TOML，遇引号即坏 | ✅已修 | 改 `json.dumps` | self-test 11 例 PASS |
| `run.sh` 在 `set -u` 下 `ok` 单参调用 unbound | ✅已修 | 补第二参数 | `run.sh` rc=0 |
| `run.sh` 过滤任务号过宽（worktree 路径含任务号）误判 | ✅已修 | 收窄为 `m20-infra-038[-._]` | 三项门控 PASS、无本件违例 |
| 白名单缺文件/缺 `reason` 是否 vacuous PASS | ✅已修 | rc=2 配置错误 | self-test 两例 |
| 冒号名可被白名单洗白？ | ✅已修 | 白名单侧同样无条件 FAIL | self-test colon-allowlist |

**判决**：全部 finding 已修，状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-05，本 reviewer 亲自重跑）

**重跑记录（命令 / 真实 rc）**
- `python3 tools/infra/check_root_entries.py` → rc=0（`.cache`/`.vscode` 缺席仅 WARN）；`make check-root-entries` → rc=0；`make -n check | grep -c check_root_entries.py` → 1；`.PHONY`(L92)/`help`(L395)/`_locked-check`(L1326) 均在；`docs/Process-07` L1 表已登记。
- `--self-test` → rc=0，11 例全 PASS（未跟踪目录/文件、冒号名含白名单侧、缺文件 rc=2、缺 `reason` rc=2、过期条目 WARN 与 `--strict` FAIL、还原回绿）。
- 独立注入 `mkdir 'zzx202:host'` → **rc=1** 且点名（`contains ':'` + `untracked root entry`）；`rmdir` 后 rc=0、无残留。
- 白名单注入 `root:evil` → **rc=1**（白名单侧同判，不被洗白）；`cp` 还原 md5 `238531d885dacc7e98723f30b33f602a` 前后相等 → rc=0。
- 临时树独立验：白名单缺文件 rc=2、缺 `reason` rc=2、未跟踪目录 rc=1 点名。
- 重跑运行期证据目录内的 `run.sh` → `EVIDENCE: PASS` rc=0（其内 7 段全 PASS）。
- `git merge master`（fast-forward 至 `a709fdadb`，未产生 merge commit）后 `make check-writer-guards` → **35/35 PASS rc=0**。
- `make -k check` → rc=2，`Error 1` 共 5 处：check-knowledge-refs / check-milestones-fresh / check-run-artifacts / check-temp-dirs / check-private-dirs。
- 快照对账：注入前后 `git status --porcelain -uall` 逐行 `diff` rc=0；无 `*.preinject`、无冒号目录残留。

**KNOWN-RED 逐条判定**：① `m19-integ-005` 的 `qemu-build` 旧命名日志——主工作树同红且更宽（另含 `gem5-build.*`、`qemu-build-inject.log`），非本件 ✅；② `/tmp/opencode` 4 个陈旧目录——主树同 4 项同目录，非本件 ✅；③ `m19-chipyard-025/026` 四个陈旧私有目录——主树同 4 项，非本件 ✅；④ writer-guards S1b——master 已修，合并后 35/35 PASS ✅。另测 `check-milestones-fresh` 2 项（`m19-qemu-004`/`m19-spec-009` 有 worktree 未入表）主树同样 rc=2 ⇒ 预存非本件，但完成区漏列。

**判决：Needs Revision**
- **阻断 1（门控/退出码）**：我方重跑 `make check-knowledge-refs` → **rc=2**，3 条具体 `.work/**` 引用全部来自本任务书完成区/遗留问题（`run.sh` 落点、陈旧私有目录、旧命名日志三行），主工作树同门控 rc=0 ⇒ 本件引入；完成区却写「rc=0」——其自己的 `make-check-k.log`（07:48）显示 0 条，说明该 rc=0 是**写完成区之前**测的。改法：那三行改为「运行期证据目录内的 `run.sh`」「陈旧私有目录」「旧命名日志」等不含具体 `.work/**` 的措辞，改完**重跑**该门控并贴新 rc。
- **阻断 2（计数）**：完成区 KNOWN-RED 与实测不符（实测 5 红；④ 已转绿、`check-milestones-fresh` 漏列），须按上面逐条改写。
- **非阻断 finding**：完成区称证据日志 `m20-infra-038-evidence.log` 落在运行期证据目录，盘上该文件不存在、该目录只有 `run.sh`；三份门控日志与脚本日志目录都在系统临时根（tmpfs 易失，且该目录满 2 h 后会给已红的 `check-temp-dirs` 新增一条违例）——请按真实位置改写措辞并在收尾清理。
- **其余各条均过**：检查器只读、跟踪集合由 `git ls-files -z` 现场派生、白名单每条带 `reason` 无通配、差集审计输出齐、Makefile 三处接线与 Process-07 登记属实。

### 第 2 轮 reviewer 验收（2026-12-05，本 reviewer 亲自重跑）

**重跑记录（命令 / 真实 rc）**
- `make check-knowledge-refs` → **rc=0**（`具体路径: 0`、`悬空: 0`、`结果: PASS`）；完成区/遗留问题三处措辞已改为「运行期证据目录」「陈旧私有目录」「旧命名日志」，残留 `.work/` 字样仅在背景示例与第 1 轮 finding 引述中（占位/删除语境，门控判 PASS）。
- `make -k check` → **rc=2**，`Error 1` 恰 **3 处**：`check-run-artifacts`(L1465) / `check-temp-dirs`(L1494) / `check-private-dirs`(L1504)，与完成区计数一致；违例逐条核：run-artifacts 9 条全为 `m19-integ-005` 旧命名日志、temp-dirs 4 条（`m20-close`、`m20-linux-018(-review)`、`m19-fpga-011`）、private-dirs 4 条（`m19-chipyard-025/026` 系列）。
- 主工作树同跑三门控 → 均 **rc=2** 且违例逐行相同（run-artifacts 同 9 条、temp-dirs 同 4 条、private-dirs 同 4 条）⇒ KNOWN-RED 主树同红、非本件。
- `make check-writer-guards` → **35/35 PASS**（并入 `make -k check` 输出实测）；`make check-milestones-fresh` → **rc=0**（m19/m20 两册均 `结果: PASS`）。
- `make check-root-entries` → **rc=0**（`.cache`/`.vscode` 缺席仅 WARN）；`--self-test` → **rc=0，11 例全 PASS**。
- 仓库根执行运行期证据目录内的 `run.sh` → **rc=0，`EVIDENCE: PASS`**（7 段全 PASS：基线、注入→FAIL→还原→回绿、白名单冒号注入→FAIL→`cp`+md5 还原 `238531d885dacc7e98723f30b33f602a`→回绿、self-test、make 接线与 knowledge-refs、邻近门控无本件违例、无注入残留）；同目录存在 `m20-infra-038-evidence.log`（内容同上，四段齐）。
- **独立注入（reviewer 亲做）**：① `mkdir 'zzx202:review-inject'` → `make check-root-entries` **rc=2**、检查器 **rc=1** 且点名 `contains ':'` + `untracked root entry`；`rmdir` 后 rc=0。② `mkdir stray-review-inject`（非冒号未跟踪目录）→ 检查器 **rc=1** 点名；`rmdir` 后 rc=0。③ 注入前后 `git status --porcelain -uall` diff rc=0、三目标 md5 `md5sum -c` 全 OK、无 `*preinject`/冒号残留。
- 日志落点：证据目录内 `run.sh` + `m20-infra-038-<purpose>.log`；`/tmp/opencode/m20-infra-038*` **不存在**（`ls` 无匹配）；本 reviewer 的审查临时日志已清理，未新增 temp-dirs 违例。
- 快照对账：任务书声明「修改文件」= 任务书 / `Makefile` / `docs/Process-07` / `manifests/repo-root-allow.toml` / `tools/infra/check_root_entries.py`，与 `git status --porcelain -uall` 五行逐行相符（`.work/` 内证据不入库）。

**约束核验**：只报告不删目录 ✓；跟踪集合现场派生 ✓；白名单逐条 `reason`、冒号名白名单侧亦无条件 FAIL ✓；未改既有检查器判定口径、未改 `.gitignore` ✓；Makefile 三处接线 + Process-07 登记 ✓；全程未提交 git、未用 `git checkout/restore/stash`、未用 `pkill -f` ✓。

**判决：Accepted** —— 第 1 轮两条阻断与一条非阻断 finding 均已消：knowledge-refs rc=0、KNOWN-RED 计数与主树同红逐条核实、证据日志已落运行期证据目录；其余验收项在我方重跑下全部通过。非阻断备注：dispatch 口径「3 处均为 m19-*」与实况略有出入（temp-dirs 含 `m20-close`/`m20-linux-018`），但任务书完成区第 ② 条已如实列出，属转述笔误，不影响判决。
