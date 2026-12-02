# m20-infra-023: musl `crt1.o` 新鲜度根因修复（ISS-511）

**模块**：infra
**项目里程碑**：M20
**依赖**：当前使用共享 musl 的内核/引擎测试空窗（重建会动 `.work/source/musl` 与 sysroot）；与 `testcases-046`、`qemu-008`、`gem5-014` 串行
**可并行分片**：否
**预估**：2–4 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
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
