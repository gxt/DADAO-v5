# m20-idl-001: IDL 的 cfx 语义/cause 名称/向量迁移

**模块**：idl
**项目里程碑**：M20
**依赖**：`m20-spec-002`（契约冻结）；M16/M17 收口后派发
**可并行分片**：否（IDL 单写者）
**预估**：2–4 h
**档位**：中改
**状态**：已验证

## 背景

执行 `m20-spec-001` 已决口径中的 IDL 投影：cg4/5/6/7、PTWFAULT/PTWACCERR、cfx 编号、UART32/33、每 cfx 五种原因、cause 名称迁移。

## 范围

- `idl/SimRISC-*.idl` 中 cfx 寄存器/异常原因/escape 相关语义与名称；
- IDL 向量/夹具、`idl/data` 中受影响条目；
- `check-idl-parse`/`check-idl-exec-anchor`/`check-idl` 的期望与锁（按生成器）。

## 验收

1. IDL 与 `m20-spec-002` 的正文/契约一致；旧名称/旧 cg/旧编号残留 0。
2. `check-idl-parse`、`check-idl-exec-anchor`、`check-idl`（或最小代表集）真 rc；锁按生成器更新。
3. 不改引擎/QEMU/gem5/RTL；需要语义解释的偏离写入「待裁定」。
4. 证据落运行期证据目录内 `run.sh`。

## 约束

独立 worktree（分支 = `m20-idl-001`）；不提交 git；不改 `components/**`、`spec/`、契约、`Makefile`。

## 完成区

**测试结果**：`check-idl-sync`/`check-idl-parse`/`check-idl-exec-anchor`/`check-knowledge-refs`/`check-manifests-guard`/`check-spec-drift` 全 rc=0；`idl_exec.py --self-test` 216/216；render/parse/anchor 三个 `--self-test` PASS；idl/ 旧口径残留 11 类各 0 命中；IDL 一方 × `expected.tsv` 槽核对 262/274 绿（红 12 = 4 个 11-cfx 旧编号向量 + 8 个 master 基线即红的 stm）；注入 2 路均「红→cp+md5 还原→回绿」。
**修改文件**：`idl/SimRISC-11.idl`（escape 注释改 cg5 rc0–rc3）、`idl/tools/idl_exec.py`（cg4 同步现场 / cg5 出口意图 / cg6 空间 / cg7 配置+scratch 窗口 / 编号 33–34 reserved / 计数、escape、异步、load_state）、`idl/tools/idl_exec_trace.py`（计数取 cg7、帧取 cg4）、`idl/tools/idl_qemu_state.py`（字段映射注释）、`idl/docs/trace-format.md`、`idl/data/exec_anchor.toml`（`idl_check_anchor.py --update`）、`spec/SimRISC-11-核芯功能扩展指令.md`（`idl_render.py` 生成区，非手改）、`idl/.manifests.toml` + `spec/.manifests.toml`（sha256 随生成区同步）。
**验收结果**：
- 门控真 rc：sync 0 / parse 0 / exec-anchor 0 / knowledge-refs 0 / manifests-guard 0 / spec-drift 0；render/parse/anchor 三个 `--self-test` 均 PASS。
- 残留（idl/ 内）：`rc8–rc11`/`rc8-rc11`/`cg5 rc8..rc11`/`ADWBFAIL`/`PTWFAIL`/`cfx_llc`/`UART0`/`UART1` 全 0。
- `make check-idl`：rc=2（内部 target 1），265/274 例不一致。**根因非本件**：共享 Tiny BootROM 由 `tests/ee-tiny/cfx_hmon_tiny.S` 生成，该源仍按旧口径写 `cg5 rc4/rc2/rc5/rc10`，handler 读新模型已保留的槽 ⇒ CFXREG 死循环。对照实测（同一镜像集、300k 步上限）：master 模型+共享旧 BootROM **按退出码 266 绿 / 按签名槽 265 绿**（红 = 8 个 `stm.*` 退出非 0 + `cfx2rd_crrr_cfx` 0 字节；`fence_ciii_cfx` 基线 112 字节且逐槽通过）；新模型+共享旧 BootROM 按退出码 9 绿；新模型+私建新口径 BootROM 按退出码 265 绿 / 按签名槽 262 绿（差 4 个旧 cg 向量 + 8 个 stm）。
- 证据：运行期证据目录内 `run.sh`（含 `idl_only_slots.py`、私建 `fw/cfx_hmon_tiny_new.S`+BootROM、注入/还原）；还原 md5：`idl_exec.py` `6490e2cc581e416bd73b8c18dc89fdd3`、`SimRISC-11.idl` `609e69af2144ba15c0ceb65d36df1b43`（前后一致）。
**新发现/坑**：① IDL 的 cg/rc 迁移与 `tests/ee-tiny/cfx_hmon_tiny.S` 强耦合：只要固件源不迁，新版模型对新口径校验后 handler 必死循环，`check-idl` 无法回绿（归 `m20-testcases-006`）。② 8 个 `stm.*` 在 master 即红（`0xffffff7ffff8` 属旧 8 MiB Tiny 几何，QEMU rc<0），非本件引入。③ `.work` 是软链：证据脚本不能由 `__file__` 上推仓库根（会落到主仓 master 的 `idl_exec.py`），改走 `git rev-parse --show-toplevel` + `--repo`。④ `make check-idl` 的 FAIL 是包装层 rc=2（内层 1），引用须标口径。⑤ QEMU dump 的 `CFXnn ID/VER/TRAPN/…/SCRN/GIM` 字段名与 cg 编号解耦，语义已换成 `cg7 rc0–rc6`，注释须跟改。⑥ `spec/` 侧改动仅 `idl_render.py` 生成的 IDL 块 + `spec/.manifests.toml` sha 同步（spec-002 已明示该块由 idl 任务更新）。
**遗留问题**：`check-idl` 在本窗口为红：待 `m20-testcases-006` 迁移 `tests/ee-tiny/cfx_hmon_tiny.S`（cg4 rc4/rc2/rc5、cg5 rc2）与 `tests/inst/11-cfx/**` 向量后应回绿；建议登记 issue。`cfx_uart`（61；`cg16` bit32/33、`cg32/33`）未在执行器建模（Tiny 不实现、matrix not-applicable），由 qemu/gem5 任务承担。8 个 `stm.*` 基线红待向量迁移任务处置。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| cg5 旧语义混用：rc0–rc5 入口记录 + rc8–rc11 出口意图 | ✅已修 | cg5 只留 rc0–rc3 出口意图（HW/RW），rc4+ 读写均 CFXREG；入口记录整体迁 cg4 rc0–rc5（软件写 ⇒ CFXREG） | self-test `cg5_reset_exit`/`cg4_hw_ro_*`/`cg5_reserved_read_4..63` |
| cg6/cg7 内容整块错位 | ✅已修 | 空间描述迁 cg6（全只读）；配置/计数迁 cg7 rc0–rc6 | `cg6_space_block0`/`cg6_ro`/`cg7_reset_config`/`cg7_hw_ro_*` |
| cg7 scratch 窗口未建模（N=2..16，自 rc63 向下） | ✅已修 | 窗口 `rc >= 64-N` 为 RW，`rc7–47` 与窗口外 ⇒ CFXREG | `cg7_scratch_window_n2`/`cg7_scratch_rw`/`cg7_outside_window_*`/`cg7_scratch_window_n4`/`cg7_window_n4_rc59` |
| 计数/escape_num 仍写旧 cg4 | ✅已修 | trap/sync/async/escape 计数与 load_state seed 全改 cg7；trace 同步 | `sync_counters`/`escape_num_inc`/`async_num_per_entry` |
| 编号：61/62 曾被当 reserved | ✅已修 | RESERVED_CFX = 6–14/16–31/33–34/35–60；61 uart、62 time、63 power | 代码审阅 + `check-idl-parse`/self-test |
| IDL 渲染块留旧 `cg5 rc8–rc11` 注释 | ✅已修 | 改 `idl/SimRISC-11.idl` 后 `idl_render.py` 重渲染；anchor `--update` | `check-idl-sync` rc=0、`check-idl-exec-anchor` rc=0 |
| 证据脚本仓库根落到 `.work` 软链另一端（主仓 master 模型），造成 12-misc 假红 | ✅已修 | `run.sh` 用 `git rev-parse --show-toplevel` + 新模型标记守卫；`idl_only_slots.py` 加 `--repo` | 修复后 262/274、红集合 == 已知红 12 |
| 残留检查会命中说明性文字 `cfx_llc` | ✅已修 | 注释改为「33–34 归 reserved（M20 编号迁移）」 | residue grep 命中 0 |

**判决**：全部 finding 已修，状态置 `待验收`。

#### 第 1 轮 reviewer 验收

**重跑记录（均 reviewer 自跑，workdir=本工作树，相对路径）**
1. `make check-idl-sync check-idl-parse check-idl-exec-anchor check-manifests-guard check-spec-drift check-knowledge-refs` ⇒ **rc=0**（render 263/263 逐字节、parse 16/16、anchor 263/263、manifests 89 文件 sha 全符、drift 12 合约 0 错、knowledge-refs 0 悬空）。
2. `python3 idl/tools/idl_exec.py --self-test` ⇒ rc=0 **216/216**；`idl_render/idl_parser/idl_check_anchor --self-test` 三个 ⇒ rc=0 PASS。
3. 生成幂等：`idl_render.py`（更新 0 册）+ `idl_parser.py --update` + `idl_check_anchor.py --update` 后，`spec/SimRISC-11-*.md` `25898133…`、`idl/SimRISC-11.idl` `609e69af…`、`idl/data/exec_anchor.toml` `989b4b74…` **与重跑前逐字节相同**；两份 `.manifests.toml` 的 sha256 与现场 `sha256sum` 一致；spec 改动仅落在 `<!-- IDL:escape_ciii_cfx BEGIN/END -->` 生成块内。
4. 残留 grep（`idl/` 11 类）**全 0**；`rc(8|9|10|11)` 仅 2 处且均为 cg3 rc4–rc11 保留（正确）。
5. 模型探针（reviewer 自写、直调 `Cfx.access`）：cg4 rc0–rc5 写⇒CFXREG、rc6+ 读⇒CFXREG；cg5 rc4/rc63 读写⇒CFXREG、rc0–3 RW（rc3 复位全 1）；cg6 写⇒CFXREG、读=空间块值；cg7 rc0–6 写⇒CFXREG、N=3 ⇒ rc61 可写而 rc60/rc48 ⇒ CFXREG、N=16 ⇒ rc48 可读、N 越界全 CFXREG；`RESERVED_CFX` = 6–14/16–31/33–34/35–60，61/62/63 非保留 —— 与 `DADAO-12 §3.5–3.8`、`contract-see` 逐条相符。
6. `make check-idl` ⇒ **EXIT=2（内层 1），`check_four_way: 9/274` ⇒ 265 红 / 9 绿**，与完成区「265/274 例不一致」一致；失败例日志 `ExecError: step limit … at ip 0xfff00000508`。
7. 归因（reviewer 独立对照）：新模型 + 共享旧 bootrom ⇒ **绿 9 / 红 265**；master 模型（临时树、`git show HEAD:` 覆盖）+ 同一 bootrom ⇒ **绿 264 / 红 10**（8 stm `rc=1` + `cfx2rd`/`fence_ciii` rc=0 但签名 0 字节，退出码口径即 266）；单例 PC 日志：旧 bootrom 下 hmon `0x500–0x510` 各 33290 次死循环，换私建新 bootrom ⇒ `exit_code=0 steps=917`；按 `contracts/opcodes.yaml` 位域解码共享旧 bootrom `7a0c513f/7a0c50bf/7a0c517f/7b0c52bf` = cg5 rc4/rc2/rc5/rc10 ⇒ 撞新模型保留槽。**归因成立（根因 = `tests/ee-tiny/cfx_hmon_tiny.S` 未迁，非模型）**。
8. `bash <运行期证据目录>/run.sh` ⇒ **`evidence: PASS`、EXIT=0**：6 门控 0、自检 216/216、残留 11 类 0、私建 BootROM PASS、`idl-only: 镜像 274，绿 262，红 12` + `PASS（红集合 == 已知红 12）`、注入 2 路红→`cp`+md5 还原→回绿。
9. reviewer 独立注入：cg5 rc4 改为可读 ⇒ `FAIL cg5_reserved_read_4`、215/216、rc=1；`cp` 还原后 md5 `6490e2cc…` 一致、216/216 rc=0。

**约束核验**：`git status -uall` 恰 10 文件、与完成区「修改文件」对齐；无 `components/`、`contracts/`、`Makefile`、`tests/` 改动；主仓 `git status` 干净（共享源树未写）；任务书无 `.work/`/运行期绝对路径；未提交 git。

**发现（文档级、不阻断，交 architect 收尾改）**：① `idl/docs/trace-format.md:55` 与 `idl_qemu_state.py` 注释把 JSON 键写成 `scratch_regs_num`，实际键为 `scratch_num`（`_CFX_FIELDS` / `load_state`）；② 完成区「master+旧 bootrom 266 绿」未标口径（退出码 266 / 槽 264）；③ 证据 `fw/cfx_hmon_tiny_new.S` 头注释仍写 `cg5 rc4/rc2/rc5`、`cg5 rc10`（正文已改 cg4/cg5 rc2）。

**判决：Accepted**（验收命令块在 reviewer 自跑下全过、硬约束无违反、`check-idl` 红已归因并经独立对照/解码证实为共享旧 BootROM 未迁，遗留交 `m20-testcases-006`）。
