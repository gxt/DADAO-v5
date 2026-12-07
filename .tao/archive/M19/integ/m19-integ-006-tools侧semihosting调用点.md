# m19-integ-006: `tools/` 侧 semihosting 调用点收口（`cfx0` → `cfx_hmon`）

**模块**：integ
**项目里程碑**：M19
**依赖**：`m19-spec-007`（semihosting 限定 `cfxha==3`）、`m19-chipyard-024`（RTL 已收紧）
**可并行分片**：是（只动 `tools/`，与 components 写者不相交）
**预估**：1–2 h
**档位**：小改（复核 ≤20 min）
**状态**：已验证
**派发条件**：无（`tools/` 与 `tests/`、`components/` 不相交）

## 背景（`m19-chipyard-027` 实测暴露）

024 合入后 semihosting 必须是 `trap cfx_hmon, 0x3FFxx`（`cfxha==3`）。但 `tools/` 侧仍有旧写法：

- `tools/chipyard/fma/tiny_probe.py`、`tools/chipyard/div/gen_div_probe.py` 的探针尾部仍是 `trap cfx0, 0x3FF18` ⇒ **这两个 helper 生成的镜像在 master 上永不退出**（024 的证据脚本靠临时 sed 改 `cfx_hmon` 才跑出计数，属掩盖）
- 全仓 `tools/` 统计（含 `__pycache__` 二进制命中）：文本 `cfx0, 0x3FF` 10 处、Python API `trap(0, …)` 22 处

## 目标

1. **逐条分类**（不是全局替换）：对每处 `trap(0, …)` / `cfx0, 0x3FF` 判定「semihosting（immu18[17:8]==0x3FF）」还是「一般 trap」；只改 semihosting 的，一般 trap 保留并说明。
2. 输出「文件 + 行 + 原 cfxha + 判定」完整表；`tools/` 内 semihosting 调用点 0 残留（给 grep 模式与输出）。
3. 修完后 `tools/chipyard/fma/tiny_probe.py`、`tools/chipyard/div/gen_div_probe.py` 生成的镜像**能正常退出**：跑一次 `check_fma`/`check_div`（或它们的最小 helper）证明计数恢复。
4. 清理 `__pycache__` 误命中：给「排除 pyc 的统计口径」。

## 验收（逐条贴真实 rc/输出）

1. 分类表 + 0 残留 grep。
2. 两个 helper 的镜像在 master 上正常退出（给退出码/计数）。
3. **可达 FAIL**：把一处改回 `cfx0` ⇒ grep 断言红 / helper 超时；还原回绿。
4. 门控：`check-tests-index`/`check-case-ledger`/`validate-vectors`/`check-knowledge-refs` rc=0。
5. 不改 components/RTL/spec；不升版本号；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；与 `m19-integ-004`（components 侧）分开，不重复其范围。

## 完成区

**测试结果**：`check_fma` **630 PASS / 0 FAIL**（2 class × 152 槽 + 14 inst + atomicity 8）；`check_div` **784 PASS / 0 FAIL**（16 class × 48 + 16 inst）；两 helper 生成镜像在 master 共享 chipyard sim 上 `SYS_EXIT(0x18) code=0x0`，签名槽 **152 / 48**；证据脚本 **28/28 PASS**。
**修改文件**：`tools/` **35 文件**（文本/asm 10 处 + Python/API 35 处，见分类表 A 段）；无 components/RTL/spec、无版本号改动。
**验收结果**：A1 `tools/` 非 hmon semihosting 残留 **0**（6 条 grep 模式，`--exclude-dir=__pycache__` + `-I`）；A2 hmon 调用点现场派生 56 行；B 39 个解码 trap 字全为 `cfxha=3 / tag=0x3ff`；D `check-tests-index`/`check-case-ledger`/`validate-vectors`/`check-knowledge-refs` 逐条 **rc=0**；E 注入一处回 `cfx0` ⇒ 残留=1、helper 镜像 **rc=255 且无 SYS_EXIT**；`cp`+md5 还原（`54c20070f6761e4cbe74c943c551b540`）⇒ 残留=0、rc=0。证据脚本在主工作树执行 **rc=2** 拒绝。
**判定表**：运行期证据目录内 `classification.md` —— 45 处 semihosting 全列「文件+行+原 cfxha」；9 处一般 trap（`immu18<0x3FF00` / `trap cfx0, 0` syscall）保留并给理由。
**新发现/坑**：背景“Python 22 处”低估——`trap(0,` 只覆盖直发形态，另有 `trap_ciii`/`trap_sys_exit`/`encode_oiii`/`encode_riii` 等形式，实际 Python 35 处；`046t::semihost_cfxha_agnostic` 断言旧“与 cfxha 无关”语义，已改 `semihost_cfx_hmon`（反向槽交 `m19-integ-005`）。pyc 口径：grep 排除 `__pycache__`，生成/解码用 `PYTHONDONTWRITEBYTECODE=1`。
**遗留问题**：无（components 侧由 `m19-integ-004`；仿真侧收紧由 `m19-integ-005`）。

## 审阅记录

### 第 1 轮 engineer 自审

- 逐条核对 60 个删除行：45 处 semihosting（10 文本 + 35 Python/API）改 ha=3；15 行仅注释/命名同步；9 处一般 trap 保留（classification B）。
- 字节级：`gen_check.py` 39 项全 PASS，均为 `0x7f0fffxx`；`check_fma`/`check_div` 全绿。
- 证据脚本：失败非零、逐项打印期望/实际/rc、注入用独立 phase 目录、`cp`+md5 还原、主工作树 rc=2。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 背景统计低估调用点（22 vs 35） | ✅已修 | 按 6 类编码形态全量清点 | A2=56 行、B=39 项 |
| 046t 旧“cfxha 无关”用例与新合约冲突 | ✅已修 | 改 `cfx_hmon` 正例并更名 | gen_check `sh_call` PASS |
| 注入断言最初漏匹配源码里的字面 `\t` | ✅已修 | 残留模式增 `trap\\tcfx0`，注入改 raw string | E4 残留=1 红；E9 回 0 |

### 第 1 轮 reviewer 验收

- **重跑证据脚本**（任务 worktree 内执行运行期证据目录内的 `run.sh`）：`RESULT: PASS`、`rc=0`；A1 残留=0、A2 hmon 行=56、B2 解码=39、C 阶段 ftfma/div.uo 均 `sim rc=0` + `SYS_EXIT(0)` + 签名槽 152/48、D 四门控 `rc=0`、E 阶段 E4 残留=1、E6 `rc=255`、E7 `SYS_EXIT` 0 行、E8 还原 md5 `54c20070f6761e4cbe74c943c551b540`、E9–E11 回绿。同一脚本在主工作树执行实跑 `rc=2` 拒绝。
- **分类抽查（reviewer 独立解码 13 处，覆盖四类）**：asm 文本 `tiny_probe.py` 与 `gen_probe.py` 6 处全为 `cfx_hmon, 0x3FFxx`；`trap(3, SEMIHOST_TAG)`（022t/042t/049t/061t/prelude）、`trap_ciii(3,…)`（034t）、`encode_oiii/encode_riii/encode_trap/enc_trap`（006t/030t/`build_test_binary`/`inst_sweep`）、`(3<<18)` pack（013t）、`sh_call` 默认 ha（046t）逐个解码得 `cfxha=3`、`immu18=0x3ff00/0x3ff18`，`semihosting=True`，`RESULT: ALL-SEMI rc=0`。
- **计数核对**：父提交 `git grep` semihosting 非 hmon 43 处 + `046t` `sh_call(cfxha=0/7)` 2 处 = **45**（文本 10 + Python/API 35）；父提交 `trap(0,` 共 22 行 = semihosting 13 + 一般 trap 9，与判定表 A/B 段逐条对上。
- **残留 grep（`--exclude-dir=__pycache__` + `-I`，6 类模式）**：`trap cfx0|cfx_umon|cfx_smon, 0x3FF`（含字面 `\ttrap\tcfx0` 形态）、`trap(N≠3, SEMIHOST_TAG|TAG)`、`trap_ciii(0,`、`encode_*(0x7F, (0x00|0), …SEMIHOST|TAG)`、`(0x7F<<24) | (SEMIHOST_TAG`、`def sh_call(…cfxha=0` —— 全部 `rc=1` 无命中（0 残留）。
- **helper 真退出（无临时补丁）**：`check_fma` `630 PASS / 0 FAIL rc=0`、`check_div` `784 PASS / 0 FAIL rc=0`、另抽 `check_mul` `968 PASS / 0 FAIL rc=0`；三者跑共享 master 仿真，工作树除任务书外与 HEAD 一致。
- **可达 FAIL（reviewer 独立注入，不复用 engineer 脚本）**：`tiny_probe.py` 一行改回 `cfx0` ⇒ 残留 grep 命中 1、镜像 `sim rc=255`、`SYS_EXIT` 0 行；`cp` 还原后 md5 与开审值相等 ⇒ 残留 0、`sim rc=0`、`SYS_EXIT(0x18) reason=0x20026 code=0x0 … host exit status 0`。
- **范围/门控**：变更集 = `git status` ∪ `d8ba3bb45..HEAD` = `tools/` 35 文件 + 任务书，非 `tools/` 仅任务书；无 `components/`/`tests/`/`spec/` 改动，diff 无版本号行；四门控 reviewer 自跑 `rc=0`；主树开审/收审快照一致（主树未被改动）。
- **finding（文档级，不阻断）**：判定表 A 段 `046t` 行号口径混用——`148/279` 为父提交行、`304/319` 为改后行（父提交为 `305/320`），请 architect 收尾时统一为父提交行号。
- **判决：Accepted**（分类、0 残留、helper 计数、可达 FAIL、范围与门控全部由 reviewer 亲自重跑证实，退出码见上）。
