# m20-integ-011: SYS_ISTTY 底层 isatty（裁定 B，ISS-m20-281）

**模块**：integ
**项目里程碑**：M20
**依赖**：无（落实 `ISS-m20-281`；spec/契约先行，引擎随之）
**可并行分片**：否（跨 spec + qemu/gem5 两引擎共用同一期望值与证据 `run.sh` 收口；chipyard 只测试确认）
**预估**：6–8 h（spec/契约文本小改 + qemu 20–40 行 + gem5 ~10 行 + 三平台×两环境冒烟）
**档位**：大改（跨组件 spec+2 引擎；复核 ≤60 min）
**状态**：已验证
**执行环境**：本地（组件补丁在私有树 apply/导出/构建，共享树只读；三平台冒烟按需派节点）

## 背景（用户 2026-12-03 裁定 B）

`ISS-m20-281`：semihosting 未打开标准句柄的 `SYS_ISTTY(1/2)` 三平台不一致——QEMU 对 `GuestFDConsole` 硬编码返回 1；chipyard RTL 用 `isatty(fileno(console))`（`+semiout=<file>` 时为 0）；QEMU 自己 `SYS_OPEN(":tt")` 后的句柄走 `host_isatty`。契约 `contract-semihosting §3` 现只规定「有效句柄」返回 `1/0`，未规定标准句柄 0/1/2 未打开时的取值，属契约缺口。

用户裁定（B）：**未打开的标准句柄 0/1/2 应返回底层设备/宿主 tty 的真实 isatty 结果**（不硬编码 1）。批准 `DADAO-22` **0.8.2 → 0.8.3**、`contract-semihosting` 同步 **0.8.3**。

## 范围

1. **spec/契约**：
   - `spec/Kaiwu-测试机运行环境.md §5.3` 服务表 `SYS_ISTTY (0x09)` 行补语义：有效句柄 → 该文件 isatty；**未打开的标准句柄 0/1/2 → 底层设备（宿主控制台/chardev）的真实 isatty**；已打开普通文件恒 0；句柄无效/未打开标准句柄时按底层设备判定。（注：semihosting 服务表在 `Kaiwu §5.3`，不在 `DADAO-22 §1`；`DADAO-22` 只承担版本锚。）
   - `contract-semihosting.md §3` `SYS_ISTTY (0x09)` 行同步上述语义。
   - 版本 **0.8.3**：`spec/DADAO-22` 头 + 附录新 `0.8.3` 段；`contract-semihosting` 头 + 附录 B 新条目。**SEE↔SBI 互锁**与 `Kaiwu` 册自身版本见「待裁定」。
   - `spec/.manifests.toml` 重算 `DADAO-22`、`Kaiwu`（及互锁涉及册，见待裁定）的 sha256。

2. **qemu**：`components/qemu/patches/semihosting/arm-compat-semi.c.patch`（或等价）把 `SYS_ISTTY` 接到 console chardev 的 `host_isatty`（20–40 行），去掉 `common_semi_std_out(1/2)` 的硬编码 `1`（现补丁第 245–254 行）。

3. **gem5**：`components/gem5/patches/src/arch/dadao/semihosting.{cc,hh}.patch` 或 `se_workload` 里按句柄映射宿主 fd，标准句柄 0/1/2 返回 `isatty(0/1/2)`（~10 行）。

4. **chipyard**：`WumingSemi.cc` 已是 `::isatty(::fileno(f))`，**0 改动**；只需测试确认。

5. **测试确定性**：钉死两种环境——pty（`script`/`openpty`，isatty=1）与普通文件重定向（isatty=0），三平台都按环境给确定结果，不依赖「当前终端碰巧是什么」。

## 验收

1. 三平台在 pty / 普通文件两种环境下的 `SYS_ISTTY(0/1/2)` 真值（pty ⇒ 1、普通文件 ⇒ 0；已打开普通文件句柄 ⇒ 0）。
2. 注入：把某平台改回硬编码/常量 ⇒ 对应环境红；`cp`+md5 还原 ⇒ 绿。
3. `check-contract-spec-facts` / `check-spec-drift` / `check-spec-changelog` / `check-manifests-guard` rc=0。
4. 证据 `run.sh`（固定写「运行期证据目录内的 run.sh」，自带注入→FAIL→还原→回绿并对账 md5）。

## 约束

跨组件（spec + qemu/gem5 引擎）：改 `components/**` 补丁在私有树 apply/导出/构建（`tools/infra/private_source.sh`）；独立 worktree（分支 `m20-integ-011`）、**不提交 git**（由 architect 收尾显式 staging 提交）；还原 `cp`+md5；完成区 ≤30 行、审阅记录每轮 ≤40 行；无运行期路径；新 issue 用 `ISS-m20-700`–`709`。

## 待裁定（由主会话转达用户）

1. **服务表位置**：父会话范围写「`DADAO-22 §1` 服务表」，但 semihosting 服务表实际在 `spec/Kaiwu-测试机运行环境.md §5.3`（`SYS_ISTTY 0x09` 行）。本件按事实落 `Kaiwu §5.3` + `contract-semihosting §3`。
2. **SEE↔SBI 互锁**：根 `README.md`「当前版本号」要求「SEE ↔ SBI 组内版本必须一致」；`check-spec-drift` 校验 `contract-semihosting`/`contract-see` 版本头 == README「SEE / SBI」已发布版本（现 0.8.2）。仅升 `DADAO-22`+`contract-semihosting` 到 0.8.3 会打破互锁、`check-spec-drift` 红。**需确认是否整组升 0.8.3**：`spec/DADAO-12`、`spec/DADAO-22`、`contract-see.md`、`contract-semihosting.md`、根 `README.md`「SEE / SBI」列（本件推荐此方案，保证门控全绿）。
3. **Kaiwu 册自身版本**：语义变更落在 `Kaiwu §5.3`（该册 0.4.8-rc，Machine 组）。按册内「有影响的小改 z+1」应升 0.4.9-rc 并记附录；用户未提及，待确认。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 矩阵 6/6 PASS（三平台 × file/pty）；五门控 rc=0；`--inject` 把 QEMU 标准句柄改回常量 1 ⇒ qemu-file 红（`[1,1,1,0,0]` vs `[0,0,0,0,0]`），`cp`+md5（`6d238d07…`）还原并 `touch` 重建 ⇒ 回绿；**默认段 `matrix/` 与注入段 `matrix-inj/` 独立**：注入前默认 6 目录，注入后仍 6（`inject-default-dirs expected=6 actual=6`），重跑默认再次 6/6；`min_rom_probe_046t` 25 服务 PASS；qemu/gem5 全补丁反向 apply 自检 OK。
**修改文件**：`spec/DADAO-12`、`spec/DADAO-22`、`spec/Kaiwu`、`spec/.manifests.toml`；`.tao/contracts/contract-see.md`、`contract-semihosting.md`、`contract-cache.md`、`contract-tlb.md`；`README.md`；`components/qemu/patches/semihosting/arm-compat-semi.c.patch`、新增 `semihosting/console.c.patch` 与 `include/semihosting/console.h.patch`、`components/qemu/series`；`components/gem5/patches/src/arch/dadao/semihosting.cc.patch`、`semihosting.hh.patch`；本任务书。chipyard 0 改动。
**验收结果**：真值表（槽 = ISTTY(0)/ISTTY(1)/ISTTY(2)/ISTTY(已打开普通文件)/SYS_WRITE 返回值）——file：qemu/gem5/chipyard 均 `[0,0,0,0,0]`；pty：三者均 `[1,1,1,0,0]`。目录计数：默认 `matrix/` 6 个 case 目录，注入 `matrix-inj/` 1 个；注入前后默认 6→6，先注入再跑默认仍 6/6。版本现场：DADAO-12/22 `0.8.3`、contract-see/semihosting/cache `0.8.3`、README SEE/SBI `0.8.3`；Kaiwu `0.4.9-rc`、README Machine 在研 `0.4.9-rc`。门控：`check-spec-drift`/`check-manifests-guard`/`check-spec-numbering`/`check-spec-changelog`/`check-contract-spec-facts` 均 rc=0。
**新发现/坑**：① QEMU arm-compat 的 guestfd 表为空、`SYS_OPEN` 从 1 分配，打开文件后 handle 1 不再指向 console——证据改把结果写入独立 `result.bin`，不依赖 console 捕获。② `cp -p` 还原保留旧 mtime，make 会跳过重编造成假绿；还原后必须 `touch` 再重建。③ `contract-cache` 也带 SEE/SBI 版本头，只升点名的四文件会令 `check-spec-drift` 红，故一并升 0.8.3。④ Kaiwu 升 0.4.9-rc 须把原 0.4.8-rc 段改为 `0.4.8（未发布，被取代）`，否则 changelog 的 rc 关系门控红。⑤ chipyard 的 handle 0/2 是宿主 stdin/stderr，pty 环境须把进程 stdio 也接到 pty，`+semiout` 只覆盖 handle 1。⑥ 证据脚本默认段与注入段必须用独立 phase 目录（`ISS-m20-161`）：`matrix.py` 每次 `rmtree` 自己的工作目录，共用会把默认段落盘现场清掉。
**遗留问题**：无。QEMU 的 isatty 识别覆盖 `file`/`stdio`/`pty` chardev；`mux`/`null` 按非 tty 处理（现有 semihosting console 配置未使用）。
**复核**：第 1 轮 Needs Revision（phase 目录）→ 第 2 轮 Accepted（2026-12-03；默认 6/6、注入红/还原绿、注入后默认仍 6/6）

## 审阅记录

### 第 1 轮 engineer 自审

审查范围：qemu `console.c/h` + `arm-compat-semi.c`、gem5 `semihosting.cc/hh`、spec/契约文本、`run.sh`/`matrix.py`。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| F1 初版 qemu 分支会改变 gdb 模式 1/2 的既有回答与 linux-user 的 handle 0 | ✅已修 | gdb 保留历史回答；新分支包在 `#ifndef CONFIG_USER_ONLY` | 矩阵 6/6；`min_rom_probe_046t` PASS |
| F2 `cp -p` 还原后 mtime 变旧，make 跳过重编 ⇒ 假绿 | ✅已修 | `run.sh` 还原后 `touch` 再重建 | 注入红→还原 md5 对账→重建回绿，真实 rc=0 |
| F3 用 handle 1 输出签名会被 `SYS_OPEN` 占用的 handle 1 改道到打开文件 | ✅已修 | 探针把 5 槽写入独立 `result.bin` | 三平台两环境均可解析 40 B |
| F4 chipyard pty 的 console 字节与 trace 日志混在同一 pty，无法稳定解析 | ✅已修 | 结果走 `result.bin`，pty 只作 isatty 设备并排空 | chipyard pty `[1,1,1,0,0]` PASS |
| F5 仅升点名的 SEE/SBI 合约，`contract-cache` 0.8.2 触发 spec-drift 红 | ✅已修 | `contract-cache` 与来源行同步 0.8.3 | `check-spec-drift` rc=0 |
| F6 Kaiwu 新增 rc 段使 0.4.8-rc 变成非首位 | ✅已修 | 旧段改为 `0.4.8（未发布，被 0.4.9-rc 取代）` | `check-spec-changelog` rc=0 |
| F7 注入后源码若与补丁漂移，后续合并会带错误 | ✅已修 | 私有树 amend 后 `make_patch` 重导出；三处无关 index 行恢复 | qemu/gem5 全 series 反向 apply OK；git 状态仅预期文件 |

判决：全部 finding 已修并有实测，无未修阻断项 → 置「待验收」。

### 第 1 轮 reviewer 验收（2026-12-03）

**重跑（本 worktree 仓库根执行；证据 = 运行期证据目录内的 `run.sh`，下同）**
1. `run.sh` ⇒ `MATRIX PASS (6/6)`、五门控 `expected=0 actual=0`、`EVIDENCE: PASS`、退出码 **0**；file：qemu/gem5/chipyard 均 `[0,0,0,0,0]`；pty：三者均 `[1,1,1,0,0]`。
2. `run.sh --inject` ⇒ 注入 `qemu_semihosting_console_isatty() ? 1 : 0`→`1` 后 `qemu-file [1,1,1,0,0]` 红、`inject-qemu-file-red expected=1 actual=1`；`cp`+md5 `6d238d07…` 相等、`touch` 重建回绿，`EVIDENCE: INJECT PASS`、退出码 **0**。
3. reviewer 独立注入（抽 gem5 路，非 engineer 自检）：私有树 `src/arch/dadao/semihosting.cc` 的 `callDadaoIsTTY` 改 `return retOK(1);` → scons 重建 rc=0 → 跑**同一** `run.sh` ⇒ `gem5-file [1,1,1,0,0]`、`MATRIX FAIL (5/6)`、`EVIDENCE: FAIL`、**退出码 1**；`cp -p` 还原 + md5 `b4236fa0…` 与注入前相等 + `touch` → 重建 rc=0 → 同一脚本 `MATRIX PASS (6/6)`、`EVIDENCE: PASS`、退出码 0；`*.preinject`/`*.injbak` 残留 0。
4. 主工作树执行 `run.sh` ⇒ `run.sh: refusing to run in the main worktree`、**退出码 2**（仓库根判据有效）。
5. 五门控独立逐条重跑：`check-spec-drift`/`check-spec-changelog`/`check-manifests-guard`/`check-contract-spec-facts`/`check-spec-numbering` 全 `rc=0`。
6. 回归：`min_rom_probe_046t` 用安装根 qemu 与本分支私有构建 qemu 各跑一次 ⇒ `service coverage: all 25 service ids exercised`、`RESULT: PASS`、退出码 0；qemu series 72/72、gem5 series 109/109 反向 `apply --dry-run` OK（正序+反序；gem5 在注入还原后再跑一次仍 109/109）。
7. 确定性：`setsid` + `</dev/null`（无控制终端）整轮重跑 ⇒ 仍 `MATRIX PASS (6/6)`、`EVIDENCE: PASS`；矩阵六例均显式指定 stdio（`DEVNULL`/日志文件/自建 `pty.openpty()`），不继承当前终端；chipyard pty 例把进程 stdio 与 `+semiout` 接到同一 pty，槽 0/2 得 1 即证非仅 `+semiout`。
8. 版本组现场：DADAO-12/22、contract-see/semihosting/cache `0.8.3`，README SEE/SBI `0.8.3`；Kaiwu `0.4.9-rc`、README Machine `0.4.9-rc`；`.manifests.toml` 全部条目 sha256 独立重算 0 失配。
9. 语义：`contract-semihosting §3` 与 `Kaiwu §5.3` 同文（仅「chardev/console chardev」措辞差）；`contract-see`/`contract-tlb` 来源行已同步；全仓 grep 无「标准句柄恒 1」残留（唯一「恒 1」命中为 `contract-see` cg3 bit3，无关）；qemu 补丁已无 `common_semi_cb(cs, 1, 0)`。
10. 快照对账：验收前后 `git status --porcelain -uall` 逐行相同（16 行，md5 `9c6d445c…`）＝ 任务书「修改文件」声明 16 项；目标文件 md5 `md5sum -c` 全 OK；chipyard 0 改动。

**约束核验**：独立 worktree 分支 `m20-integ-011`、未提交 git ✓；还原只用 `cp`+md5+`touch`，无 `git checkout/restore/stash`、无 `pkill -f` ✓；补丁只在私有树 apply/构建 ✓；本记录与任务书无运行期路径 ✓；完成区 ≤30 行、本记录 ≤40 行 ✓。

**判决：Needs Revision** —— 唯一失败项（`ISS-m20-161` 注入阶段目录核验）：`run.sh` 的 `--inject` 段与默认段**共用同一 phase 目录**——`matrix()` 固定 `--work $EV/matrix`，默认段 6 例与注入段 `qemu-file` 都写 `matrix/qemu-file`，且 `matrix.py` 每次整树 `rmtree`——我方实测：仅跑一次 `--only qemu-file`（注入段同款调用）就把 6 个 case 目录清成 1 个，注入段跑完默认段落盘证据即被覆盖。**修改建议**：`matrix()` 增可选 work 目录参数，`--inject` 段改用独立目录（如 `matrix-inj`），默认段仍用 `matrix`；改后重跑默认 `run.sh` 与 `run.sh --inject` 各一次，贴两段真实输出与退出码。其余 9 项核验全部通过，spec/契约/引擎无需再动。

**非阻断观察**：安装根 qemu 仍是合入前构建（缺 `qemu_semihosting_console_isatty` 符号），`min_rom_probe_046t` 默认跑的是旧二进制；reviewer 已用本分支私有构建 qemu 复跑 25 服务 PASS，合入后由主会话 `install-host` 刷新即可。

### 第 2 轮 reviewer 验收（2026-12-03）

**重跑（仓库根，运行期证据目录内的 `run.sh`，我方自己的输出）**：① 默认 ⇒ `MATRIX PASS (6/6)`、`default-phase-dirs expected=6 actual=6`、`EVIDENCE: PASS`、**rc=0**；② `--inject` ⇒ 注入后 `qemu-file [1,1,1,0,0]` 红（`inject-qemu-file-red expected=1 actual=1`）、`cp`+md5 `6d238d07…` 对账相等、`touch` 重建回绿 `[0,0,0,0,0]`、`inject-default-dirs expected=6 actual=6`、`EVIDENCE: INJECT PASS`、**rc=0**，且我方独立计数注入后 `matrix/` 仍 **6** 个、`matrix-inj/` 只有 `qemu-file`（phase 已分离）；③ 注入后再跑默认 ⇒ `MATRIX PASS (6/6)`、`default-phase-dirs expected=6 actual=6`、`EVIDENCE: PASS`、**rc=0**。
**范围对账**：`git status --porcelain -uall` 路径集合与第 1 轮逐行 `diff` 无差异（16 行）；第 1 轮记录的全部生产文件 `md5sum -c` 无任何非 OK 行 ⇒ 本轮只改证据脚本 `run.sh` 与本任务书，spec/契约/qemu/gem5/README 零改动；`*.injbak`/`*.preinject` 残留 0、私有树源码 md5 `6d238d07…` 已还原。
**约束核验**：默认 `matrix/` 与注入 `matrix-inj/` 分离 ✓；红/绿断言仍可达 FAIL 且实测红 ✓；目录计数现场 `find | wc -l` 派生 ✓；未提交 git、无 `checkout/restore/stash`、无 `pkill -f` ✓；本记录无运行期路径、≤10 行 ✓。
**判决：Accepted** —— 第 1 轮唯一阻断项（`ISS-m20-161` 注入阶段复用默认 phase 目录）已修，经我方三段重跑证实；其余 9 项第 1 轮已验，本轮无回归。

### 第 2 轮 engineer 自审（返工 `ISS-m20-161`，仅证据脚本 + 任务书）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| R1 默认段与 `--inject` 段共用 `matrix/`；`matrix.py` 整树 `rmtree` 会清掉默认段 6 例现场 | ✅已修 | `matrix()` 改为 `matrix <phase-workdir> [only]`；默认段 `matrix/`、注入段 `matrix-inj/` | 见下三段真实输出 |
| R2 修复后需证明注入不影响默认段落盘目录 | ✅已修 | `run.sh --inject` 记录 `default_dirs_before/after` 并输出 CHECK | `inject-default-dirs expected=6 actual=6 -> PASS` |
| R3 默认段需显式断言 6 个 case 目录 | ✅已修 | 默认段新增 `default-phase-dirs expected=6 actual=6` | 两次默认跑均 PASS |

**重跑顺序与结果**：① 默认 `run.sh` ⇒ `MATRIX PASS (6/6)`、`default-phase-dirs expected=6 actual=6`、`EVIDENCE: PASS`、rc=**0**，`matrix/` 内 6 目录（`chipyard-file/chipyard-pty/gem5-file/gem5-pty/qemu-file/qemu-pty`）。② `run.sh --inject` ⇒ 注入红 `qemu-file [1,1,1,0,0]`、还原 md5 `6d238d07…` 相等、回绿、`inject-default-dirs expected=6 actual=6`、`EVIDENCE: INJECT PASS (red -> restore -> green; default phase untouched)`、rc=**0**；`matrix/` 仍 6 目录、`matrix-inj/` 1 目录。③ 再跑默认 `run.sh` ⇒ `MATRIX PASS (6/6)`、`default-phase-dirs expected=6 actual=6`、`EVIDENCE: PASS`、rc=**0**，`matrix/` 6 目录、`matrix-inj/` 1 目录。spec/契约/三引擎语义未动。

判决：R1–R3 已修并有实测，无未修项 → 保持「待验收」。
