# m20-integ-006: 签名流空/短流守卫（统一「字节数 == 槽数 × 8」判据）

**模块**：integ
**项目里程碑**：M20
**依赖**：`ISS-m20-005`（issue，非任务书）；无前置任务书依赖（只改 runner/驱动校验层，引擎已就绪）
**可并行分片**：否（共享 `tests/shared/signature.py` 单一判据 + 统一注入验收，需一个写者串行）
**预估**：2–4 h
**档位**：中改（多点校验层 + 注入证据，复核 ≤40 min）
**状态**：待开始
**执行环境**：本地（主控机；注入/还原在本地跑，`check-idl` 全量 274/274 复现可按需派节点）

## 背景

`ISS-m20-005` 的 runner 侧（P2）：chipyard 腿在 62 并发全量 `check-idl-full` 下偶发对单个镜像
输出 **0 字节签名流**且进程 rc=0（`m20-testcases-009` 首次 273/274，失败项 `ftadd_orrr_rf`；
原样重试 1 次 274/274 四方一致，槽值无差异）。影响：并发下产生假红，且空签名 + rc=0 若 runner
只看 rc，会反向掩盖真红。处置分两半——本件只做 **runner/驱动的校验层加固**；RTL 侧签名 dump 的
flush/竞争窗口是另一半，**另立**（本件不改引擎/RTL/探针固件）。

## 盘点结论（先盘点再改，别一处改一处漏）

判据单一真源：`tests/shared/signature.py` 的 `parse(blob, count)` 已 fail-closed
（`len(blob) != count*8` ⇒ `SignatureError`）。本件的活 = 让所有消费签名流的路径都走该判据、
补齐 `count==0` /「未接线」边缘、并对手写等长校验路径逐一确认/对齐。

- **A 类 · 经共享 `signature.parse`（等长已 fail-closed）** —— 逐条注入测试确认，`count==0` 边缘复核：
  - `tests/ee-tiny/run_inst_tiny.py`（`check_variant`）
  - `idl/tools/idl_four_way.py`（`compare_case`）
  - `tools/testcases/inst/check_inst_sig.py`（`_slot_report`，旧诊断路径非门控）
  - `tests/arch/run_arch.py`（跨平台比较）
  - `tests/arch/common/platform.py`（`_collect`）
  - `tests/arch/cache/check_cache.py`、`check_cache_rtl.py`
  - `tests/arch/umon/umon_fence.py`、`check_fence_rtl.py`
  - `tests/arch/ptw/check_ptw_walk.py`、`check_ptw_tlb.py`、`check_ptw_regs.py`、`check_ptw_rtl.py`、`ptw_carrier_tlb.py`
  - `tests/arch/power/power_vast.py`、`check_power_rtl.py`
  - `tests/arch/time/check_time.py`、`check_time_rtl.py`
  - `tests/arch/common/check_mode_env.py`
- **B 类 · 手写等长校验（非共享 parse，需逐条确认/对齐）**：
  - `tools/integ/cfx3/run_probe.py`（`parse_slots`：`len != slots*8` 抛，已守卫）
  - `tools/chipyard/div/check_div.py`、`fma/tiny_probe.py`（`slots()`：`len != 8*count` 抛）
  - `tools/chipyard/mul/check_mul.py`（走 `tiny_probe.probe` + `sig.read_bytes().hex()` 逐字节）
  - `tools/chipyard/dcache/check_vastdcache.py`（`parse_stream` 截断到 8 的倍数 + `len(records)!=len(exp)`）
  - `tools/chipyard/cfx/check_m20cfx.py`（`len(raw) != SIG_SLOTS*8` 判 FAIL）
- **C 类 · `oracle.unpack` 归一化签名驱动（等长守卫在 oracle 模块内，需确认）**：
  - `tests/arch/{pmem,hart,cache,time,ptw,umon}` 的 `*_oracle.py` / `check_*.py`（`unpack` + `check`）
- **D 类 · `count==0` /「未接线（want is None）」边缘（本件核心缺口）**：
  - `idl/tools/idl_four_way.py` `compare_case` 的 `if not nslots:` 分支（0 检查点镜像，需显式记录）
  - `tests/arch/common/platform.py` `_collect`：`want is None` ⇒ `signature_count=0`（当前静默当 0 槽）
  - `tests/arch/run_arch.py` 跨平台 `want is None` ⇒ `sig_ok = len({blob})==1`（空流==空流 会被当一致）
  - `tests/arch/run_arch.py` 单平台 `nslots = st_size // 8`（从文件尺寸反推，非期望值）
- **E 类 · 非签名流判据（exit code / console，槽数断言不适用，记 GAP 不改造）**：
  - `tools/testcases/arch/run_m5_e2e.py`（exit code + console）
  - `tools/testcases/arch/min_rom_probe_*.py` + `node_probe_prelude.py`（BootROM 探针，console/log 判据为主）

## 接口规范（统一判据）

1. **判 PASS 三必要条件，缺一即 FAIL**：进程 rc==0 **且** 签名流解析成功（字节数 == 预期槽数 × 8，逐槽比对一致）**且** 槽数/槽值与期望一致。**禁止只看 rc 判 PASS**。
2. **预期槽数只来自期望文件 / 现场派生**（`expected.tsv` / `expected.yaml` / `scan_source` 检查点数 / 探针生成器 `plan` 的 `slots`），不写死、不从实测字节数反推。
3. **空（0 字节）或不足（< 预期槽数 × 8）⇒ 显式报错（驱动 rc≠0）并保留现场**（截断流 + 日志路径不删）。共享 `parse` 的「不等于即抛」已覆盖「不足」与「超出」，沿用即可，不放松。
4. **拿不到预期槽数的路径**（`want is None` / 未接线 / console 判据 case）：显式记为「无法断言槽数 + 理由」，**不得**把「空流==空流」当成已验证一致，**不得**造恒真断言。

## 范围

只改 runner/驱动的**校验层**；不改引擎 / RTL / 探针固件 / BootROM（那是 `ISS-m20-005` 另一半）。

- 主要改动面（D 类边缘 + B/C 类对齐）：
  - `tests/arch/run_arch.py`（跨平台 `want is None` 记 GAP/不适用；单平台 `st_size//8` 改从期望值取槽数或显式记不适用）
  - `tests/arch/common/platform.py`（`_collect`：`want is None` 显式记录；`signature.read_bytes()` 对缺失文件显式判红，不靠未捕获异常）
  - `idl/tools/idl_four_way.py`（`if not nslots:` 分支：`rec["expected"]==0` 时显式记录「0 检查点镜像，槽数无法断言」，不静默 PASS）
  - B/C 类手写校验：确认等长守卫在位；守卫缺失/可绕过的才修，不迁移共享 parse（KISS，不为了统一而改已守卫的）
- 明确不改 / 记 GAP：E 类（console/exit-code 判据）与 D 类「未接线」case——如实记「无法断言 + 理由」，不造恒真断言。

## 验收标准

1. **注入「签名流截断为 0 字节」**：每个被改路径都显式红（逐条贴 rc 与报错行；`cp`+md5 注入，还原后回绿）。
2. **注入「槽数少 1」**（截掉一个 8 字节槽）：每个被改路径显式红（`SignatureError`/手写等长校验都命中）。
3. **正常路径不回退**：`check-idl` 全绿（现场派生镜像数，基线 274/274）、`check-arch-smoke` 全绿、`run_probe` 代表组（如 `--engines qemu --machines tiny`）全绿。
4. **证据**：运行期证据目录内固定名 `run.sh` 含「注入 → FAIL → 还原 → 回绿」真实命令与退出码（捕被检命令自身退出码，禁 `cmd | tee` 吞码；还原用 `cp`+md5 对账）。
5. **完成区给清单**：改了哪几条路径、哪些路径记 GAP（含理由）。

## 约束

独立 worktree（分支 = `m20-integ-006`）；不提交 git；只动上文范围列出的 runner/驱动校验层文件；
还原一律 `cp`+md5；`git status` 干净不作还原证据；源码还原后不重建引擎（只改 Python 校验层，不触编译输入）。

## 待裁定

（无。统一判据与「拿不到槽数记 GAP」口径已由本任务书第 4 条与用户指令给定；若发现某路径的
「未接线」语义需要跨引擎统一而 spec 未明，登记后由用户裁定，不在本件擅自改判据。）

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
