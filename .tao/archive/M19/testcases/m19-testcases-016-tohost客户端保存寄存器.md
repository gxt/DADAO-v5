# m19-testcases-016: tohost 客户端必须保存/恢复它用到的寄存器（ABI 回归）

**模块**：testcases
**项目里程碑**：M19
**依赖**：`m19-testcases-010`（非 `call` 入口）、`m19-fpga-009`（实测暴露）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证

## 背景（`m19-fpga-009` 实测暴露）

`m19-fpga-009` 全量跑到第 55 例时出现**新的板级 FAIL**：

```
[FAIL] tests/inst/01-load-store/st.o_rrii_rb.S  checks=23 exit=0 sig=184B
       signature mismatch at byte 118      （008 时同例 PASS，md5 fc341…）
```

根因：`m19-testcases-010` 的 `SEMI_TOHOST` 客户端**使用了 `rd4–rd7`/`rb4`/`rb6`/`rb17` 等 caller-saved 寄存器但未保存**。仿真走 `trap` 路径**不碰任何寄存器**，所以三方仿真全绿；板上走 tohost 客户端 ⇒ 跨一次 `SIG_DUMP` 的中间状态被破坏。

这不是「用例写错」——板上 semihosting 是**库函数**，其可见副作用必须与仿真一致（仿真不改寄存器）。

## 目标

1. 客户端（`tests/shared/asm/semihost_tohost.inc`）在入口**保存**自己用到的全部寄存器、出口**恢复**（栈可用：`SP` 在 guest 上下文有效；注意不要破坏返回点 rb17 的使用顺序）。
2. 保证：跨一次 semihosting 调用后，**除 `rd8`（返回值）外所有寄存器与内存副作用与仿真一致**（除 §6.4 协议区）。
3. 复跑 `st.o_rrii_rb.S` 与另外两条 `st.*`/`ld.*`，板上 PASS 且签名与 oracle 一致；并抽两条会多次 `SIG_DUMP` 的用例。
4. 三方仿真保持全绿（客户端在仿真中不参与，但源码改动不得影响 `trap` 路径）。

## 验收（逐条贴真实 rc/输出）

1. 客户端入口/出口的保存/恢复清单（哪些寄存器、存哪里、栈偏移），并证明**栈平衡**（进出 `SP` 相同）。
2. 板上：`st.o_rrii_rb.S` PASS（贴签名 md5 与 oracle 对照）；≥3 例复跑 PASS。
3. **可达 FAIL**：去掉某一处保存 ⇒ `st.o_rrii_rb.S` 复现 byte 118 不一致；还原回绿。
4. 门控：`check-inst-macro-scope`、`check-tests-index`、`check-knowledge-refs` rc=0；签名数据若受影响重生成并 `--data-only` rc=0。
5. 不改 RTL/spec、不升版本号、不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级按 §5d；**注意 `m19-fpga-009` 仍在跑（板子独占）**，等它跑完再做板上验证。

## 完成区

**测试结果**：参考模型全量 274/274（板级镜像 == 仿真镜像：exit 0 + console/签名逐字节）；单元探针 28/28（含整组快照）；证据默认 14/14、`--inject` 14/14；门控 3 项 rc=0；`check_inst_sig.py --data-only` rc=0；板级 5/5 PASS（含复跑的 `fofma`，见下）。
**修改文件**：`tests/shared/asm/semihost_tohost.inc`、`tests/inst/macros/inst_test.inc`（`__EXIT` 改共享出口 `SEMI_TOHOST_EXIT`）、`tests/unit/host/semihost_tohost_probe.S`（PROBE_REGS + `regs_call`/`regs_ret`）、`tests/unit/host/check_semihost_tohost.py`（哨兵 + 整组快照）、`tests/data/inst-signature/inputs.sha256`（重生成）。
**验收结果**：
- 保存/恢复清单：每调用点桩 + 共享出口桩保存 `rd4/rd5/rd6/rb4/rb5/rb6` + 返回点 `rb7`（7 个；`rd8`=返回值），64 B 私有暂存区（段内、8 B 对齐），`.set K, sym - .` 折绝对偏移 + 逐寄存器 `st.o/ld.o`；客户端只用这 6 个 + `rb7`，`jump [rb7, rd0, 0]` 返回。
- **调用前后 `rd0:rd63`/`rb0:rb63` 与 `ra`/`rf` 全等，仅 `rd8` 变**（探针 `regs_call`/`regs_ret` 整组快照）；SP 全程不被触碰（不用栈 ⇒ 栈平衡 = SP 不变）。
- 板上（每例前重烧）：`st.o_rrii_rb` PASS（23 槽 184 B，md5 `fc341c8e` = 008 基线；byte 118 已不再差）、`stm.o_rrri_rd` 30 槽 `e5960ba1`、`ld.o_rrii_ra` 28 槽 `ad08a9f5`、`call_iiii_ra` 18 槽 `9b9354bd`、`fofma_rrrr_rf` 33 槽 264 B `ce8fdef9`（ORACLE/console/签名同 md5，exit 0；复跑第 1 次用例尝试即过，早前 DESYNC 系 UART 重枚举）。
- 可达 FAIL：010 内联入口（每检查点 +12 B）⇒ `st.o_rrii_rb` first_diff=118；去掉 rd4 保存 ⇒ 探针退出码 0xE1；`.set` 偏移 > imms12 ⇒ 汇编器 `out of range for the 12-bit byte immediate`（fail-stop）；均 cp+md5 还原回绿。
- 三种写法实测：`stm.o/ldm.o` 偏移字段是 rd 寄存器（不能带立即数）；`[rb0, sym - .]` 直接写被拒；`.set K, sym - .` 折绝对偏移可行（同段）。
**新发现/坑**：① 逐检查点内联桩会把 8 例 `.text` 顶过 0x4000（与 009 的 `.org` 构建失败同源）⇒ `__EXIT` 收敛到共享出口桩，共享后最大 `.text` 0x3fb0/0x4000；② 暂存区单份 ⇒ 客户端不支持重入（handler 内再调 semihosting 会覆盖外层帧）；③ `br.* {rbA, rbB}` 会被汇编器静默编成 rd 形式（探针改用 `rb2rd` 再比）；④ 板上 `fofma` 首次 DESYNC（`tty closed`、VERSION=`0xff00ffff…`；`/dev/ttyUSB0` 10:38 重枚举）后复跑 PASS；复跑前连续 3 次烧录失败（1 次 vivado_lab JVM 段错误 `hs_err_pid637226.log` + 2 次 `No devices detected`），用显式 `connect_hw_server -url localhost:3121` 探针重注册 target 后随即成功。
**遗留问题**：`tests/arch` 若将来板上运行且单文件 `SIG_DUMP` 站点 > ~10，`.set` 偏移会越界（汇编器 fail-stop，不静默）；板级操作提示：烧录后 `/dev/ttyUSB0` 偶发重枚举、Vivado `program.tcl` 的 `connect_hw_server`（无 `-url`）偶发命中陈旧 target，需显式 URL 探针重注册（均属环境，不改仓库脚本）。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-04；以下命令均由 reviewer 本人重跑）
- `run.sh`（仓库根执行运行期证据目录内，下同）：`SUMMARY: PASS=14 FAIL=0` rc=0；`--model`：`274/274 carriers match` rc=0；`--inject`：14/14 rc=0（010 入口⇒`first_diff=118`、去 rd4 保存⇒`actual=225`=0xE1、`.set` 越界⇒rc=1 + `out of range for the 12-bit byte immediate`），三处均 cp+md5 还原回绿、`git status` 空。
- 独立注入①（本人做）：每个调用点只加宽 12 B、**保存/恢复原封不动** ⇒ `first_diff=118` rc=1，还原 md5 一致、回绿 rc=0 ⇒ **byte 118 根因＝布局，说法成立**。
- 独立注入②（本人做）：删每调用点桩一处 `st.o rb6` 保存 ⇒ 同一脚本 rc=1（probe 26/28、`actual=230`=0xE6、`rb6:0x6666…->0x0`），还原回绿 14/14。`make check-tasks` rc=0（报告型，①＝本任务「待验收」）。
- **ABI**：`regs_call`/`regs_ret` 抓 `rd0:rd63`/`rb0:rb63`/`ra`/`rf` 整组，仅 `rd8` 变（=0）；SP 属 rb 组 ⇒ 全程不变；服务覆盖 SYS_WRITE0 + SYS_EXIT（直通/块两条派发路径）+ 白名单拒绝 + 无响应，**未覆盖 open/read/clock**（正文全部写寄存器已由静态 `check_saved_set` 6/6 覆盖 ⇒ 不阻断，记 finding）。
- **布局**：链接后调用点为单条 4 B `jump [rb0, 9100]`（PC 相对→`__semi_exit`），仿真同址是 `trap cfx_umon`、`__ck_2` 同在 `0xffffff00209c`；调用方 8980 B 内仅 53 个 4 B 字不同且**全部落在 27 个 trap 的 t/t+4**；桩＋64 B 暂存区在 `.text.semihost_tohost`，链接脚本排 `*(.text)` 之后（调用方偏移不动）；`.set` 折出立即数实测 `-64…-44` / `+56` / `-108`。
- **板级**：`st.o_rrii_rb` 23 槽 184 B `fc341c8e2c6efe81ca68810d3b96c712` ＝ 008 基线同值（008 结果 json 中 oracle/console/sig 三者同 md5）⇒ 不需改期望值；`stm.o_rrri_rd`/`ld.o_rrii_ra`/`call_iiii_ra` 均 oracle==console==sig（`e5960ba1`/`ad08a9f5`/`9b9354bd`，attempts=1）；`fofma` 复跑 `ce8fdef9…` 33 槽 264 B、exit 0、attempts=1，与完成区一致（reviewer 未占板）。
- **数据/范围**：`inputs.sha256` 仅 `inst_test.inc` 一行变，`expected.tsv`/`case-ledger.tsv` 未变（必要：改动在 `.ifdef DADAO_SEMIHOST_TOHOST` 内，仿真侧无字节）；以 master/分支两版 `inst_test.inc` 各编 3 例仿真 ELF **md5 逐一相同**；`--data-only` rc=0（274 镜像/4690 槽）；`git diff master...HEAD` 6 文件＝允许清单，未动 RTL/spec/版本号；主树开审 `git status` 空、收审仅见他会话对 `m20-spec-015` 任务书的 1 处改动（与本任务无关，master 同期前进 2 个提交），两宏 md5 开审/收审均 `b21814e2…`/`d92a0610…` 未变。
- **发现（不阻断）**：① `semihost_tohost.inc` 头注 81–85 行「故用基址寄存器＋0..56 小立即数」与 88–91 行及实际 `.set K, sym - .` 自相矛盾、74/92 行重复；② `check_saved_set.py` PASS 行的 `actual=` 为写死占位（如 `actual=missing`），易误读；③ 证据 `model-all.log` 原件是「首行 274/274＋大段 NUL＋末行 0/274」的混合体，须以本轮重跑覆盖；④ 探针未覆盖 open/read/clock。
- **判决：Accepted**
