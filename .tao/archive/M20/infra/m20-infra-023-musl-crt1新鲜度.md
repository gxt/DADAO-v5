# m20-infra-023: musl `crt1.o` 新鲜度根因修复（ISS-511）

**模块**：infra
**项目里程碑**：M20
**依赖**：当前使用共享 musl 的内核/引擎测试空窗（重建会动 `.work/source/musl` 与 sysroot）；与 `testcases-046`、`qemu-008`、`gem5-014` 串行
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**执行环境**：本地

## 背景

`ISS-m20-511`：L1 的 `check-musl-freshness` 会红在 `lib/crt1.o`“陈旧”：

- `build_musl.py` 在 `config.mak`/`version.h`/源 stamp 更新后不会重建 `crt1.o`（musl 的 Makefile 不把生成的 config 当 crt 依赖）；
- `check_musl_freshness.py` 把生成的 `config.mak` 当“源输入”，判 `crt1.o` 早于源树；
- 门控提示写 `make build-musl-shared`，但 shared 目标**不产出** `crt1.o`，照提示修不好；
- 当前是删 `lib/crt1.o` + `make build-musl JOBS=8` 强制重建绕过，未根治。

## 目标

1. **构建侧**：`tools/infra/build_musl.py` 在 `config.mak`/`version.h`/source stamp 变化时，显式重建 `crt1.o`/`crti.o`/`crtn.o`（例如把生成的 config/version 加入这些目标的依赖，或在脚本里检测 stamp 后 `rm -f` 再 make）；不得每次无谓全量重建。
2. **门控侧**：`tools/infra/check_musl_freshness.py` 的 `_newest_source_mtime` 排除生成的 `config.mak`（以及其它生成文件）；失败提示改为能真正修好的命令（`make build-musl JOBS=...`，不是 shared）。
3. **自测/注入**：
   - 改 `config.mak`/`version.h`（或 touch 源）⇒ `make build-musl` 必须重建 `crt1.o`，`check-musl-freshness` rc=0；
   - 跳过重建 ⇒ 门控红（可达 FAIL）；
   - 连续两次 `make build-musl` 幂等，第二次不产生无谓重建。
4. 关闭 `ISS-m20-511`；更新 issue 台账与锁。

## 验收

- `make check-musl-freshness` rc=0（在 replay/源变更后）；
- `make build-musl JOBS=8` 重建后 `crt1.o` mtime ≥ 源输入，`libc.a`/`crt1.o` 均新；
- `make check` L1 rc=0；
- 证据 `run.sh`（含注入→FAIL→还原→PASS）；不提交 git；完成区 ≤30 行。
- 不改 musl 语义、不改 spec/契约；不手工 `cp` 产物进安装根（除非记录理由+md5）。

## 约束

独立 worktree（分支 `m20-infra-023`）；私有/共享 musl 构建按 `tools/infra/private_source.sh`；`cp`+md5 还原；禁 `pkill -f`，按进程组收尾；号段 `ISS-m20-580`–`589`。

## 完成区

**测试结果**：通过 37/37（运行期证据 `run.sh`，0 FAIL，EXIT=0）；`check-musl-freshness --self-test` PASS（含新增 `config.mak excluded` 用例）；L1 `make check` rc=0。
**修改文件**：`tools/infra/build_musl.py`（`GENERATED_CRT_INPUTS`/`crt_stale_reason`/`drop_crt_objects`，增量前刷新 version.h 并显式重建 crt 对象）；`tools/infra/check_musl_freshness.py`（`_newest_source_mtime` 复用 `SOURCE_STAMP_SKIP_TOP` 排除 config.mak；REMEDY 拆静态/共享；新增 self-test 用例）；`.tao/knowledge/issues-m20.yaml`（ISS-m20-511 → closed/resolved_by）；`manifests/issues-counts.lock.toml`（m20 46/92/138，`check_issues --update` 重写）；本任务书状态。
**验收结果**：
- 源内容变更后不重建 ⇒ gate rc=2（source stamp FAIL，可达 FAIL）；`make build-musl` 后 newest source=1796278522、crt1.o=1796278530、libc.a=1796278531（均 ≥ 源）；`build-musl-shared` + gate rc=0。
- `touch config.mak` ⇒ `make build-musl` 日志 `config.mak is newer than lib/crt*.o ... => rebuild lib/crt*.o`；crt1.o 1796278561 → 1796278569（config.mak=1796278566）；gate rc=0。
- `touch obj/src/internal/version.h` ⇒ 同一逻辑重建；crt1.o 1796278569 → 1796278580（version.h=1796278578）；gate rc=0。
- gate 排除是承重的：临时把 config.mak 计回源输入 ⇒ gate rc=2（libc.a 陈旧 FAIL）；`cp`+md5 还原 ⇒ rc=0。
- 连续两次 `make build-musl`：crt1.o/libc.a mtime 不变（1796278588/1796278589），无 `make clean`/`rebuild lib/crt` 决策。
- L1 `make check` rc=0（16 worktree、temp/private 门控现场统计全绿）。
**复核**：第 1 轮 Accepted（2026-12-03；37/37、L1 rc=0、两路注入红/还原绿）。
**新发现/坑**：① musl 的 crt 规则只依赖 `.c`/`crt_arch.h`/GENH，不依赖`config.mak`/`version.h`，故必须在脚本侧按 mtime 显式解依赖（本次用「生成输入新于 crt ⇒ 删对象」）；② `config.mak` 内容已由 source stamp 的 `MUSL_CFLAGS` 覆盖，gate 排除它不丢语义；③ master 在派单后前进（m19-chipyard-021 补丁集），分支须 `--ff-only` 到 `d8c57337e` 否则 `check-patch-tree` 用旧补丁对共享树误报；④ L1 的 temp/private 门控会因其它已验证任务的 2 h 残留变红（本次按非活动任务清理后转绿，未用 `pkill -f`）。
**遗留问题**：非阻断（文档级）——`docs/Process-07` L1 行仍写 `make build-musl-shared`，与拆分后的 `REMEDY_STATIC`/`REMEDY_SHARED` 措辞不完全一致。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-03，自主逐行审查）

| finding | 处置 | 改了什么 | 复验证据 |
| --- | --- | --- | --- |
| 证据脚本首版用不存在的 `src/stdio/stdio.c`，`>>` 创建了未跟踪文件并污染共享树 | ✅已修 | 改用已跟踪的 `src/stdio/__stdio_exit.c`；删未跟踪件并以 `build-musl-shared` 收敛 | 证据 37/37 PASS；`git -C .work/source/musl status` 0 行 |
| 门控失败经 `make` 包装返回 rc=2，而非直接 Python 的 1 | ✅已修 | 证据三条红色断言期望值改 2 | 运行期 `run.sh` 三处 `expected=2 actual=2` |
| 增量路径每次多一次 `make -s version.h`，需确认无副作用/可失败 | ✅已修 | 失败即返回 1；仅在非 clean 路径执行，成功后 mtime 触发 crt 重建 | version.h 用例 crt1.o 1796278569→1796278580；L1 rc=0 |
| 门控排除 `config.mak` 后，纯 LDFLAGS 配置变更不再由 mtime 判红 | ❌不修（有据） | 该变更不影响 crt/libc.a 内容；MUSL_CFLAGS 变更仍由 source stamp 判红，crt 由 build 侧显式绑定 | `crt_stale_reason` 单测态在证据 §4–6；self-test 注入用例可达 FAIL |

**判决**：未修 finding 均给出依据；状态置 `待验收`。

### 第 1 轮 reviewer 验收（2026-12-03，判决仅基于本人执行）

**重跑记录**：仓库根执行运行期证据目录内的 `run.sh`（无参数）。
- 首跑（未注入）：36/37 PASS，唯一红 `make check` rc=2，根因 = `check-temp-dirs` 报非活动任务 `m20-linux-011` 陈旧临时目录 2.1 h > 2 h（目录清单/体积留档）⇒ 按非活动任务清理；清理后两次全量的 L1 均 rc=0。
- 还原后最终全量重跑：**37/37 PASS、`EVIDENCE: PASS`、`EXIT=0`**；L1 `make check` rc=0（`check-temp-dirs`/`check-private-dirs` PASS，`check_issues` 81 open/99 closed）；判决以本次为准。
- 逐项实测：源内容变更未重建 ⇒ gate rc=2；重建后 newest source=1796279777 < crt1.o=1796279786 < libc.a=1796279787 ⇒ gate rc=0；`touch config.mak` ⇒ 日志 `config.mak is newer than lib/crt*.o … => rebuild lib/crt*.o`，crt1.o 1796279817→1796279825（config.mak=1796279822）⇒ gate rc=0；`touch version.h` ⇒ crt1.o 1796279825→1796279836（version.h=1796279835）⇒ gate rc=0；连续两次 build，crt1.o/libc.a mtime 不变且无 rebuild 决策；把 config.mak 计回源输入 ⇒ gate rc=2（libc.a 陈旧）⇒ `cp`+md5 还原（`dc8a87d0…`）⇒ rc=0。
- **独立注入（reviewer，非脚本自带）**：① 禁用 `build_musl.crt_stale_reason` ⇒ 同一 `run.sh` 32/37、6 项 FAIL（config/version.h 用例）、`EVIDENCE: FAIL` `EXIT=1`，而 L1 仍 rc=0（红只由注入引起）；`cp`+md5 还原（`1eade6d3…`）⇒ 全量重跑回绿 37/37。② 门控回退排除集 ⇒ `--self-test` rc=1、`config.mak excluded` 实际=2；`cp`+md5 还原（`dc8a87d0…`）⇒ rc=0。
- 代码审读：musl `clean` = `rm -rf obj lib` ⇒ 全量路径不重复；crt 规则确无 config.mak/version.h 依赖 ⇒ 脚本侧解依赖成立、`version.h` 先刷新后判旧顺序正确；门控排除集 = `SOURCE_STAMP_SKIP_TOP`（`.git`/`obj`/`lib`/`config.mak`），较改前仅多 `config.mak`，musl 顶层无其它生成文件、未排除其它真源；REMEDY_STATIC/SHARED 与实际可修命令一致；self-test 新用例可达 FAIL（上②）。
- issue：`ISS-m20-511` closed / M20 / resolved_by=`m20-infra-023`；本人现场重数 138 条 = 92 closed + 46 open，与锁一致；`check_issues` rc=0。
- 约束：变更集恰 5 文件、无未提交外产物、musl 源树 `git status` 0 行；未用 `git checkout/restore/stash`、未用 `pkill -f`；还原一律 `cp`+md5（三处 md5 均与注入前相等）。
- **finding（非阻断，交 architect）**：`docs/Process-07` L1 行仍称门控提示为 `make build-musl-shared`，与拆分后的 `REMEDY_STATIC`/`REMEDY_SHARED` 措辞不完全一致（文档级小错）。

**判决：Accepted**（验收命令块本人重跑全绿，约束无违反；主会话仍需终审）。
