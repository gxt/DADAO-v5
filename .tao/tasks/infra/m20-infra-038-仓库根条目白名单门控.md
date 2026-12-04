# m20-infra-038: 仓库根条目白名单门控（防远端路径本地落地）

**模块**：infra
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（一个检查器 + `Makefile` 一行 + 一份白名单数据 + 一处文档；同改 `Makefile` 的任务须串行）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（主控机；不碰组件源树、不重建任何东西）

## 背景（2026-12-04 事故）

`m20-linux-020` 的会话在同一条远端同步脚本里混用了两种路径语义：

```bash
H=zzx202; R=/home/ubuntu/DADAO-v5
rsync -a ... $H:$R/.work/source/          # 正确：rsync 认识 host:path
mkdir -p $H:$R/.work/evidence/...         # 错误：mkdir 只认本地路径
```

`mkdir` 把 `zzx202:/home/ubuntu/DADAO-v5/.work/...` 当成本地相对路径，于是在**仓库根**建出一个**名字字面为 `zzx202:`** 的目录树（全空，28 K，2026-12-04 20:41 已由主会话手工删除）。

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
