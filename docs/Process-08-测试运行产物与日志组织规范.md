# 测试运行产物与日志组织规范

> **状态**：生效（2026-10-19）｜**上位依据**：无——属**工程过程规范**（可逆、单项目、无外部契约，不命中 ADR 判据，见 `docs/Process-03`）。
> **缘起**：用户 2026-10-19 当场质问「`.work/log` 乱成这样，还有文件是公用的」，见 `ISS-278`。
> **关键词**：**必须**（MUST）／**应当**（SHOULD）／**可以**（MAY）。
> **分工**：门控的**层归属**见 `docs/Process-07`「门控登记：契约口径与里程碑收尾」；本规范只定**产物与日志的组织规矩**。`check-run-artifacts` 的实现真源 = `tools/infra/check_run_artifacts.py`。

---

## 1. 规矩（7 条，MUST）

### 1.1 每次测试跑 = 一个独立目录

每次驱动调用**必须**新建独立运行目录：

```
<--work-dir>/<YYYYMMDDTHHMMSSZ>-<套件>-<档>/
    run.json   逐例结果记录（与 --json-out 同一对象）
    run.log    人读日志（与 --report-out 同一文本）
    meta.json  命令行 / UTC 起止时间 / 工具链摘要
```

- 目录名时间戳 = **UTC**，格式 `YYYYMMDDTHHMMSSZ`；档 = `static` / `dynamic` / `both` 轮次中的单档。
- `meta.json` **必须**含：`command`（非空）、`started_utc`、`finished_utc`、`toolchain`；`toolchain` 的 `clang` / `qemu` / `libc` **必须**各带**非空** `sha256`（或 `md5`），`lld` 与 `libc.a` / `libc.so` 两味一并记录。
- **禁止**两次跑写同一目录。同秒碰撞由驱动等待到下一秒，**不得**复用目录或改目录名形状。
- 运行期失败现场与结果同目录：qemu RSS 超限时写 `<TASK-ID>-rss-limit.smaps.txt`（`smaps_rollup` 全文 + `status` 的 `VmRSS`/`RssAnon` 等摘要；`m20-infra-039`）。
- 默认 `--work-dir` = `manifests/install-dirs.lock.toml` 的 `test_artifacts_dir`（当前 `.dadao/tests`）下的套件子目录；`--json-out` 相对路径按**调用者 CWD** 解析。

### 1.2 权威跑

权威跑**只**写：

```
.work/tests/authoritative/<YYYYMMDDTHHMMSSZ>-<套件>-<档>/
```

- 各次权威跑**并列、永不覆盖**；`authoritative/latest` 指向最新权威跑目录（符号链接或内容为目录路径的文本文件）。
- **子集跑**（`--filter` / `--only` / `--limit`）**不得**写 `authoritative/`。带子集参数的驱动（`tests/ee-user/run_libc_test_user.py` 的 `--filter`；`tests/ee-user/run_llvm_ts_user.py` 的 `--only`/`--limit`）在组合命中时**显式拒绝**（`rc=2` + 提示，`run_artifacts.subset_authoritative_error()`），拒绝发生在建目录之前。
- 当前三个驱动默认把运行目录建在 `--work-dir` 下；把 `--work-dir` 指向 `authoritative/` 即构成权威跑，由调用者负责选择（子集组合除外，见上一条）。

### 1.3 驱动约束

三个 user-mode 驱动（`tests/ee-user/run_{libc_test_user_suite,llvm_ts_user,embench_user_suite}.py`；`m15-testcases-012` 迁入，`tools/testcases/run_*.py` 为薄 wrapper、命令行等价）：

- `--json-out` **运行路径必填**：发现模式（`--list-cases`）可解析但不需要它（返回枚举后 `rc=0`）；真正的运行路径上未给 ⇒ **写 stderr 后非 0 退出**（驱动内显式守卫 `if not args.json_out:`），argparse 层可用 `required=True` 或 `required=False` + 该守卫两种等价形态。**不得**存在 `DEFAULT_LOG_DIR` 一类的固定默认回落。
- `--report-out` 缺省 = 与 `--json-out` **同目录、同名换 `.log`**；不得回落到固定目录。
- `llvm-ts-user` 的 `--link-mode both` 只在调用者给定的 `--json-out` 词干后**追加一次**档后缀（`-static` / `-dynamic`），不得叠加两次。
- 驱动**必须**按第 1 条建运行目录（三件套）；即使调用者给了 `--json-out` 也不例外。

### 1.4 门控 / 手工日志命名

`.work/log/<模块>/<任务号>-<用途>.log`

- `<任务号>` = `INFRA|SPEC|LLVM|QEMU|TESTCASES|INTEG` + `-` + 三位数字 + 可选小写后缀（如 `INFRA-093t`）。
- **禁止**无任务前缀的文件名。
- 门控自身日志统一 `check-<name>.log`（连字符），**禁** `check_<name>.log`。
- 后缀允许 `.log` / `.json` / `.txt`。

### 1.5 归档

历史文件按**任务前缀**移入 `.work/tests/archive/<任务号>/`；**只移不删**，删不删由用户定。本规范只定规矩，**不执行搬迁**。

### 1.6 搬迁边界（本册不搬）

搬迁**拆两步**：

1. 本册（`INFRA-093t`）只落**驱动 / 门控 / 文档**；
2. `.work/log/testcases/` 的实际搬迁**另起一笔**，且**必须等当前动态跑结束**。

本册**不得**移动 / 删除 / 改写 `.work/log/**` 任何存量文件。

### 1.7 门控 `check-run-artifacts`（L1）

断言 A1–A3（见「门控口径」），并入 `make check`；`--self-test` 内置每条断言的可达 FAIL；真实注入一次「FAIL → `cp` 备份 + md5 还原 → 回绿」。

---

### 1.8 任务收尾清理（用户 2026-11-10 裁定）

任务置 `已验证` 后，**必须**把运行期证据目录收敛到「可审计的最小集」：

- **保留**：`run.sh`（或等价证据脚本）、汇总 JSON/Markdown、日志（三者合计 **≤10 MB**）。
- **必须删除**：逐例运行目录（`runtime/`、`review/`、`review-baseline-work/` 等），它们可重跑再生，且单任务可达数十 GB。
- **不删**：归档搬迁目录（「归档」）本身；删的只是逐例产物。
- 判据：清理前后 `du -sh <证据目录>` 与 `git` 均不受影响（证据目录在 `.work/` 内、不入库）。
- **里程碑保留政策（用户 2026-12-03 裁定）**：运行期证据根只保留**当前在跑的里程碑（M19/M20）**内容；更早的（M18 及以前）到期后由 `make clean-evidence` 清理（默认 dry-run，`APPLY=1` 真删，默认 7 天；在跑任务与无任务书目录无条件保留），无需归档。

> 背景：2026-11-10 主控机 `/mnt/tao` 达 **92%**，其中 8 个已归档任务的逐例目录占 **≈250G**；清理后回到 23%。
> 磁盘水位门控：主控机 `make check-disk`、节点 `remote.py status` 的 `disk_use_pct`/`disk_alert`，**> 90% 报警**。

### 1.9 逐例进度必须即产即落（2026-11-10）

- 大规模跑批**必须**每完成一例就追加一行到 `progress.jsonl`（字段：`case`/`status`/`exit`/`seconds`/`reason`/`fingerprint`/`utc`），**不得**只在套件结束时写汇总 JSON。
- 目的：中途可观测、可调度（空闲节点能接新活）、中断后可续跑（已完成集合去重）。
- 汇总 JSON 仍是权威结果；`progress.jsonl` 是**过程证据**，两者同目录、同期清理（「任务收尾清理」）。

### 1.10 长仿真心跳 JSONL（`m20-infra-037`，用户 2026-11-29 裁定 A+C）

**只覆盖长跑入口**（短跑/冒烟不加：跑得慢说明有问题，应查错）：`kernel/tools/linux/suite/run_suite.py`、`kernel/tests/unit/linux/amb_window_probe.py --soak`、gem5 FS 长跑驱动（`tools/testcases/parity/qemu_gem5_shim.py`，由 `run_parity.py` 设定批次目录）。**不含** `tests/arch/run_arch.py`、`tests/ee-tiny/run_inst_tiny.py`。

- **落点/命名**：每批运行目录下 `<TASK-ID>-heartbeat.jsonl`（`<TASK-ID>` 取 `$DADAO_TASK_ID`，缺省为入口名 `suite` / `amb-soak` / `gem5-fs` / `gem5-se`）；与逐例完成行同目录、逐行即写即 flush，不写 guest stdout/console、不写共享源树/安装根。gem5 SE 写 `--outdir`（`m5.options.outdir`；`$GEM5_HEARTBEAT_DIR` 可覆盖）下的同名文件；`run_suite` 另写 `console-<N>.live.log`（boot 期间增量刷新的 guest 控制台副本，心跳 `semiout_mtime` 即取此文件 mtime）。
- **统一格式（每行一个 JSON 对象）**：
  ```
  ts  task  case  cycles_or_utime  eta
  ```
  `ts` = epoch 秒；`cycles_or_utime` = 该引擎的模拟周期（gem5 `m5.curTick()`）或宿主引擎进程 `/proc/<pid>/stat` 第 14 字段 utime；`eta` = 无可靠数据时固定 `n/a`（不猜）。可选附加 `elapsed`（已跑墙钟秒）与 `semiout_mtime`（半托管 guest 控制台文件 mtime；chipyard 的 `semi.out`，QEMU/gem5 FS 的 `--console-out`）。
- **频率**：60 s；`$DADAO_HEARTBEAT_INTERVAL` 可改（证据脚本用短间隔做注入），`DADAO_HEARTBEAT=0` 关闭（开/关降速对比）。
- **慢 vs 挂死口径**：以 60 s 为一拍，判据二选一即 `stalled`——① 最后一拍距今 > 3 拍（180 s，心跳停了）；② 最近 3 拍 `cycles_or_utime` 完全相同且跨度 ≥ 2 拍（进程还在但零进展）。否则 `running`。看板 `tools/testcases/tset/embench/progress.py` 读心跳文件并标 `!STALLED`；心跳缺失时退回 `ps` + 逐例完成行。
- **降速验证口径**：不得用「ON/OFF 两次独立运行相减」当门控（同机噪声带可达 ±2%）。A 用 `Pump` 微基准（线程起停/写出）÷ 代表用例总时长；C 用同一分块路径「K 次边界 vs 1 次边界」的 CPU 时间差 ÷ (K−1) 得每次 `m5.simulate()` 边界成本，再 × 默认 chunk 的代表用例边界数。ON/OFF 配对中位差只作 `MEASURE` 参考，并同时打印 ON/ON 对照噪声带。
- **结果不变**：心跳只写旁路 JSONL；gem5 SE 分块经配置层 `m5.simulate(chunk)`（零 C++ 改动、不重建 `gem5.opt`），块间只向 stderr 打印，guest stdout/console 与退出码不变。默认 chunk = **16×10⁹ ticks**（1 GHz 下 16 s 模拟时间），`--sim-chunk-ticks 0` 关闭（开/关对比）；实测 19.2×10⁹ tick 用例分 2 块，门控用 marginal 成本 < 1%（A ≈0.04%、C ≈0.01%），ON/OFF 配对中位差仅作参考并贴噪声带。

## 2. 门控口径（`tools/infra/check_run_artifacts.py`）

### A1 驱动无固定默认输出（源码级）

- 三个驱动的 `--json-out` 必须满足**两种等价形态之一**（fail-closed，缺一即 FAIL）：
  - a) argparse `required=True`；或
  - b) `required=False` **且**运行路径有显式守卫——`if not args.json_out:` 分支内**同时**「写 stderr」与「返回非零」（AST 检出，用于 `--list-cases` 发现模式与运行路径共存）；
- 源码**不得**再出现 `DEFAULT_LOG_DIR`（固定回落已删除）；
- `--report-out` 缺省**必须**由 `--json-out` 派生（`os.path.splitext(json_out)[0] + ".log"`）；
- 驱动**必须**调用运行目录助手 `run_artifacts.create_run_dir`。

反例注入：删除运行期守卫（只剩 `required=False`）、或既非 `required=True` 又无守卫、或重新引入 `DEFAULT_LOG_DIR` ⇒ **FAIL**；`required=True` 形态、以及 `required=False` + 守卫形态 ⇒ **PASS**。

### A2 运行目录三件套

- 扫描面：`.work/tests/**`（若存在）＋ 配置的 test-artifacts 根（当前 `.dadao/tests/**`）；两者都不存在 ⇒ **SKIP**（明文打印，不 vacuous PASS）。
- 每个匹配 `^\d{8}T\d{6}Z-` 的目录**必须**同时有非空 `run.json` / `run.log` / `meta.json`；
- `meta.json` 的 `command` 非空、`started_utc` 与 `finished_utc` 存在、`toolchain.clang` / `.qemu` / `.libc` 各带非空 `sha256` 或 `md5`；
- `authoritative/` 存在时，`authoritative/latest` **必须**存在且指向存在的目录。

反例注入：删掉 `meta.json` / 去掉 `finished_utc` ⇒ **FAIL**。

### A3 `.work/log/**` 新增文件命名

- **存量豁免**：落地时在 `.work/log/` 写 `.run-artifacts-epoch`（内容 = 创建时刻 UTC）。`mtime <= epoch` 的文件豁免；落地时另写 `.run-artifacts-baseline`（当时全部相对路径的快照），快照内路径一律豁免（防止**正在被改写**的旧文件因 mtime 变新而误判）。标记不存在 ⇒ **SKIP**。
- 新增文件**必须**是 `check-<name>.log` 或 `<任务号>-<用途>.(log|json|txt)`；其余 ⇒ **FAIL**。
- 过渡豁免**已删除**（`ISS-282 ③`）：`llvm-ts-user-*` 旧固定名已于 `TESTCASES-062t` 搬入 `.work/tests/archive/ISS-282/`（26 件、逐字节不变、只移不删），门控的 `INFLIGHT_LEGACY` 与 `--legacy-status` 子命令随之移除；此后该形状的新文件按普通命名规则判定。
- 不得把豁免写成「只查某个目录」。

### 退出码

`0` = PASS（或明文 SKIP）/ `1` = FAIL；`--root DIR` 供 self-test 临时树使用；不依赖网络、不跑被测语义。

---

## 3. 迁移说明（向后兼容）

`--json-out` 由「可选」改为「必填」是**有意的破坏性收紧**。现有调用点若省略该参数，升级后立即 `rc=2` 并打印 `the following arguments are required: --json-out`。迁移方式：

```bash
# 旧（旧扁平路径仍可用：薄 wrapper 转发现路径）
python3 tools/testcases/run_libc_test_user_suite.py --link-mode static
# 新（--report-out 可省，自动同目录同名 .log）
python3 tests/ee-user/run_libc_test_user.py --link-mode static \
    --json-out .work/tests/<UTC>-libc-test-static/results.json
```

- 已带 `--json-out` 的调用（`/dispatch` 证据脚本多数如此）**行为不变**，只是额外多写一个运行目录三件套。
- 省略 `--report-out` 时不再写 `.work/log/testcases/`，改写到 `--json-out` 同目录。
- `--json-out` 为相对路径时按**调用者 CWD** 解析（与 Python `open` 一致）。
- 存量证据脚本（`.work/evidence/**`）不在本册修改范围；重跑前按上述方式补参数。
