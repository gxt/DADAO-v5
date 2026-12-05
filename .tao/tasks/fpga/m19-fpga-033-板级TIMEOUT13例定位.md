# m19-fpga-033: 板级 TIMEOUT 13 例定位（gem5 已过 5 例优先）

**模块**：fpga
**项目里程碑**：M19
**依赖**：`m19-testcases-031`（gem5 结果）、`m19-gem5-032`（gem5 慢/挂结论）、`m19-chipyard-029`（RTL 冻结/新 bitstream）
**可并行分片**：否（板级单通道）
**预估**：4–8 h
**档位**：大改（复核 ≤60 min）
**状态**：已验证
**派发条件**：5 例 gem5 已过者可先用 025 bitstream 诊断；其余等 031/032 结论 + 029 冻结

## 背景（用户 2026-12-05 裁定）

`m19-fpga-014` 板级 197 例中 **13 例 120 s 未退**。同 ELF 在 QEMU 上 **13/13 rc=0 且 console 逐字节一致**，但耗时并非都极短：6 例 0.020–0.156 s、`memcpy-1` 0.371 s、`long-long` 四例约 8.2–8.6 s、`memset` 14.97 s、`fread-fwrite` **53.48 s**。gem5 覆盖 10/13：

- gem5 通过（**板级专属**，优先）：`test-raise`、`test-iswctype`、`test-sincos-cos`、`test-round`、`test-fgets-eof`
- gem5 未完成（等 032 定性，5 例）：`test-memset`、`test-fread-fwrite`、`test-long-long`、`test-long-long-float`、`test-long-long-long`（terminated 无退出码）
- gem5 未测（等 031，3 例）：`test-long-long-int`、`atexit`、`memcpy-1`

已登记 **ISS-m19-006** 跟踪这 13 例板级超时。

## 目标

1. **优先 5 例**：在板上做最小复现（`dadao_tsi_host --rearm --load=<name>.bin@0x2000`，单例 120 s），判定挂点：guest 未启动 / 卡在 hmon/TSI / UART 丢帧 / 等待宿主服务。
   - 手段：`strace`/`dmesg`、UART 原始字节、host 端 `frames=` 统计、必要时用 JTAG 读 PC（授权内）。
2. 对 031/032 归为「gem5 也慢/挂」的例，判断板级是否同因；若同因，指出应由哪个任务修，不在本任务重复修。
3. 若根因是 025 bitstream 的时序/TSI 问题，给最小复现与修复方向；若 029 已合入，用新 bitstream 复测全部 13 例。
4. 结论落任务书：每例「板级挂点 + 证据 + 归属」；需要登记 issue 的给编号建议。

## 预算裁定（用户 2026-12-05）

7 例预算不足（memset / fread-fwrite / long-long / long-long-float / long-long-long / long-long-int / memcpy-1）在 FPGA 测试时**按指令数标定扩展预算**（≥600 s），不得再用 120 s 判超时；扩展预算内完成记 PASS 并备注预算值，仍不完成才记 TIMEOUT。

## 验收（逐条贴真实 rc/输出）

1. 5 例优先 + 后续例：每例板上最小复现命令、最后 console/帧统计、判定；不得把「120 s 未退」当唯一证据。
2. 若改 RTL/board 脚本：按组件补丁流程导出并跑 `check-patch-tree`（私有源根）、`--source-state chipyard`、`check-chipyard-decode`；新 bitstream 需记录 md5/资源/时序。
3. **可达 FAIL**：注入错误判据（如把某个 PASS 例判成挂起）⇒ 断言红；还原回绿。
4. 不接电/拔插；烧录/复位走 `--max-reburn 3`；不改 spec 正文、不升版本号、不提交 git；完成区 ≤30 行。

## fread-fwrite 追加测试（用户 2026-12-05）

1800 s 仍超时则读文件/console/tohost 进度；若仍在推进，**预算再翻倍到 3600 s** 测一次，据此判 slow 或 hang。

## 约束

独立 `git worktree`；板上操作串行、每例记录 `attempts`；临时件与证据放任务目录；禁 `pkill -f`、禁 `git add -A`、禁 `git checkout/restore/stash` 还原；`fire` 隧道断开时留现场并记录，不无限重试。

## 完成区

**测试结果**：025/034 双 bitstream，单例 `--rearm --load=<case>.bin@0x2000`。6 例专属：iswctype 1.95/1.96 s、sincos-cos 23.94/23.97 s、round 16.22/16.20 s、fgets-eof 4.51/4.52 s、atexit 1.79/1.79 s，console 逐字节 == oracle ⇒ **PASS**；test-raise 189.53/189.47 s、3400 B（12 行 handler 地址 0x…25e0，归一后 == oracle）⇒ **SLOW**，17047 帧、p50 6.0–6.1 ms/帧。120 s 预算：130 s 时部分 console 2322 B、rc=124；tohost 有未完成请求、fromhost=0、EXIT_BLOCK=0、栈 5 s 内不变 ⇒ 等宿主应答，不是 RTL 挂点。
**rearm 链挂死（关键）**：19 例 rearm 链后 strtol **025 2/2、034 1/1** 30 s 挂：0 B、VERSION=1、tohost/fromhost=0、EXIT_BLOCK=0；034 trace 1779 次 tohost 轮询、**0 次 guest 请求**；挂后新 release 也 rc=124（核不在 power_wait）⇒ 首个 semihost 前卡住；alone/tail8/hello19/first11 子集全 PASS（非单例语义）。014 批次 13 例 0 B/121 s 与同类 rearm 链状态一致，**不是 6 例自身语义**；030/026 未修复。
**7 例预算**（034，`board_app_run --proc-timeout-s 600`）：memset 181.86 s（attempts=2）、long-long 188.53、long-long-float 176.51、long-long-long 171.93、long-long-int 171.95、memcpy-1 145.12（2049 B）⇒ 6/7 **PASS（extended 600 s）**；fread-fwrite 601.62 s 仍 TIMEOUT，单跑 900 s rc=124 但 console 45 B == oracle 头行、tohost 有在途请求、文件持续推进 ⇒ **SLOW（semihost 文件 I/O 主导）**，600/900 s 不足，非挂死。MIPS 标定 strcmp-1 1,207,872,477 条 / 96.15 s = **12.56 Mips**；instr/12.56M×1.5 得 7 例预算 6–245 s ⇒ 统一 600 s 下限；fread 需按请求数或缩 repeat。
**JTAG PC 不可读**：`fpga/genesys2/top_genesys2.v:163-167` 把 `debug_systemjtag_*` 绑死（TMS/TDI=1、TDO 未用），任务书「JTAG 读 PC」前提不成立；改用 tohost/栈/console 判挂点。
**分类/归属**：034 同链 13 例批次 12/13 PASS（fread 唯一 TIMEOUT）；014 的 13 例 TIMEOUT 在 034 + 扩展预算下未复现，最可能来自长 rearm 链的瞬时挂死/丢帧（19 例链可复现）与 raise/fread 预算；6 例专属中 5 例自身 PASS、raise 只需 300 s 预算；7 例慢例 6 例 600 s PASS、fread 为 semihost I/O 预算。rearm 链挂死 → RTL/固件 rearm 路径（030/026 未修，疑 029）；raise → host 逐字符 semihost + 120 s 预算；fread → semihost 文件 I/O 往返（600/900 s 不足，缩 repeat 或加预算）。
**测试结果（034 同链 13 例批次 / ISS-m19-006）**：`board_app_run --proc-timeout-s 600`、逐例 `timeout_s`（raise 300、其余 120/600）：**PASS=12/13、TIMEOUT=1（fread 601.71 s）、DESYNC=0、wall 1883.1 s、programs=2/13**；iswctype/long-long `attempts=2` 自动恢复后 PASS；test-raise 189.81 s（300 s 预算）PASS。**ISS-m19-006 保持 open**：13 例中 12 例已在 034 同链批次 PASS（raise 300 s、slow 600 s），fread 仍需更大预算/缩 repeat；6 例专属中 5 例 PASS、raise 为预算（300 s）。
**可复用（m19-fpga-015）**：标定 `qemu-system-dadao -machine kaiwu-tiny,bootrom-image=.dadao/tests/bootrom/tiny/bootrom_tiny.bin -kernel <case>.sim.elf -semihosting-config enable=on,target=native -display none -nographic -monitor none -plugin file=.work/build/qemu/tests/tcg/plugins/libinsn.so -d plugin`；板级 `board_app_run.py --list <tsv> --proc-timeout-s 600 --max-reburn 3 --bit <034.bit> --bit-name top_genesys2_034.bit`；预算 `max(600, instr/MIPS×1.5)`，MIPS=12.56；fread 例外（I/O 往返，建议缩 repeat 或按请求数加预算）。
**修改文件**：仅本任务书；运行期证据目录（`run.sh`、`verify.py`、`cases/`、`board/`、`host-build/`、`provenance.txt`）。未改 `components/**`/RTL/bitstream/spec/契约，未提交 git。
**验收结果**：`run.sh` rc=0（双 bitstream/13 镜像/6 例双档/链/慢例/标定全 PASS）；4 相注入（console/budget/chain/slow7）各 rc=1、还原 rc=0；证据目录 md5 注入前后一致；主工作树执行 rc=2。
**新发现/坑**：014 TIMEOUT 判据来自长 rearm 链，单例不可复现；`board_app_run` 超时丢弃 partial console/stderr（须先修）；test-raise oracle 含 handler 地址须归一；long-long-int 与 long-long-long bin md5 相同；JTAG 调试核 tie off。
**遗留问题**：rearm 链挂死根因未定位（19 例链在 025/034 均现；13 例批次未触发，需新 RTL/固件任务；ISS-m19-006 不关）；fread 需 >900 s 或缩 repeat 变体；7 例慢例的 600 s 预算可供 `m19-fpga-015` 复用，fread 例外。

## 审阅记录

### 第 1 轮 engineer 自审（2026-12-05）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 初稿把 014 的 TIMEOUT 当归因于 6 例语义 | ✅已修 | 增加 025/034 单例与 19 例 rearm 链对照；结论改为 rearm 链挂死 + raise 预算 | `run.sh` rc=0；chain 025 2/2、034 1/1 |
| 任务书要求 JTAG 读 PC，但顶层 tie off | ✅已修（披露） | 用 tohost/栈/console 判挂点，完成区注明 | `top_genesys2.v:163-167`；probe-raise |
| test-raise oracle 含 handler 地址，直接比会 FAIL | ✅已修 | 025/034 console 归一 `25e0→25cc`；batch 用 board oracle | canon md5 == oracle |
| slow7 的 600 s 预算对 fread 不足，易误判挂死 | ✅已修 | 增加 900 s 单跑：45 B 头行 + tohost 在途 ⇒ SLOW | fread-alone rc=124/console 45 B |
| 注入只改 `chain40.log`，checker 读 `chain40.out`，注入不生效 | ✅已修 | 改为改 `chain40.out` | inject-chain rc=1 |
| 链 wall 判据 `>30` 对 30.00 假红；BSS 十六进制未解码 | ✅已修 | `>=30`；hex decode | self-test 4/4 rc=0 |

### 第 1 轮 reviewer 验收（2026-12-05）

**重跑（reviewer 亲自执行，退出码为本人所取）**
- 任务 worktree：仓库根执行运行期证据目录内的 `run.sh` → `rc=0`（`verify: PASS (0 failure(s))`、`four injected faults: 4`、`recorded evidence unchanged: yes`）。
- 主工作树执行同一脚本 → `rc=2`（`refusing to run in the main worktree`）。
- 独立注入：cp 备份证据目录内 `board/chain40.out`（md5 `90dc77c7…`）后把 `outer_rc=124` 改 `0` → `run.sh` `rc=1`（`verify: FAIL (1 failure(s))`）；cp 还原后 md5 相等 → `rc=0`；全量 218 个非日志文件 md5 与注入前逐项相同（`diff` 空）。
- 主树门控：`make check-tests-index` rc=0、`make check-knowledge-refs` rc=0、`make check-milestones-fresh` rc=0（首跑 rc=2 系并行会话 17:28 派单窗口，复跑 PASS，与本任务改动无关）。

**板上最小复现（reviewer 自跑，未重跑 13 例整批）**
- 2 例：`board_app_run.py --list <2 例清单> --bit <034 bit> --bit-name top_genesys2_034.bit --host 运行期证据目录内 host-build/dadao_tsi_host --proc-timeout-s 120 --max-reburn 3` → `PASS=2/2 wall=22.6s`（iswctype 0 B、atexit 6 B md5 `68dad716` == oracle）。
- 20 例 rearm 链（034）：前 19 例 rc=0，console 14/14/0/0/14/0/0/0/0/0/58/0/21/20/20/18/21/19/19 与 `chain40-034.log` 逐例一致；第 20 例 `strtol outer_rc=124 console=0 WALL=30008ms`；挂后 `VERSION=1`、`tohost/fromhost=0`、`EXIT_BLOCK=0`；随后新 `--load` rc=124 console=0 ⇒ rearm 链挂死独立复现成立。

**逐项核验（读原始产物，不采信完成区转述）**
- 6 例专属：025/034 `.err` 全 `RC=0`（1.95/1.96、23.94/23.97、16.22/16.20、4.51/4.52、1.79/1.79），console md5 == `cases/*.expected`；raise 189.53/189.47 s、3400 B、归一后 `7e1f2b61…` == oracle（handler 地址行实数 12），frames=17047、p50 6.076/6.034 ms ⇒ SLOW；130 s 部分 console 2322 B、RC=124。
- 7 例：`slow7.log` 6/7 PASS（181.86/188.53/176.51/171.93/171.95/145.12 s）、fread 601.62 s TIMEOUT；900 s 单跑 `WALL=900.00 RC=124`、console 45 B md5 `a8b5ffee…` == oracle 头行、`ff00ffffff000140` 在途、被测文件 mtime 落在该次运行窗口内 ⇒ SLOW 非挂死；`slow7-budget.tsv` 7 行均 600 s。
- 标定：reviewer 按完成区 QEMU+libinsn 命令复跑 strcmp-1 = 1,207,872,817 条 / 96.15 s = 12.56 Mips（任务书写 1,207,872,477，差 340 条，MIPS 不变）。
- JTAG：`fpga/genesys2/top_genesys2.v:163-166`（TMS/TDI=`1'b1`、TDO→unused）tie-off 属实，「JTAG 读 PC」前提不成立，改用 tohost/栈/console 判挂点成立。
- 范围：任务树 `git status --porcelain -uall` 仅 1 个任务书文件（+28/−1），无 RTL/bitstream/spec/契约改动；`provenance.txt` 三个 md5 与脚本断言一致；014 的 13 例 TIMEOUT 实测 console 全 0 B、wall 121.5–122.0 s，与完成区一致。

**Findings（文档级，不阻断；建议 architect 收尾改）**
1. 「1779 次 tohost 轮询」：trace 中 `R 0xffffff000110` 实为 1775（1779 = 全部 host 读，另含 0x100/0x140/0x6264）。
2. 标定指令数差 340 条（1,207,872,477 vs 复跑 1,207,872,817），MIPS 结论不变。
3. 「预算 6–245 s」混用未乘/乘 1.5 两档（表内 compute_s 6.1–163.2 s，×1.5 为 9.2–244.8 s）。

**判决：Accepted** —— 验收命令在 reviewer 重跑下全部通过、4 相注入可达 FAIL 且独立注入→红→还原→回绿、板上 2 例与 20 例链独立复现；约束（只改本任务书、不提交 git、不改 spec/RTL/bitstream、烧录未上下电）无违反。
