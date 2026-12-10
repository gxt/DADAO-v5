# m20-testcases-069: gem5 SE guest root 提供 DADAO /bin 工具（修 5 例 environment 失败）

**模块**：testcases
**项目里程碑**：M20
**依赖**：`m20-testcases-065`（G 类根因）
**可并行分片**：否
**预估**：2–3 h
**档位**：中改
**状态**：已验证
**执行环境**：本地

## 背景

第六轮 longrace 与 `m20-testcases-065` 均显示：同 5 个用例在 `qemu-user` 通过、在 `gem5-se-atomic`/`gem5-se-timing` 失败：

- `libc-test functional/popen`、`functional/spawn`、`functional/vfork`、`regression/execle-env`
- `llvm-ts MultiSource/Benchmarks/Prolangs-C/unix-smail`

根因：`qemu-user -L <root>` 会重写所有绝对路径，`/bin/echo`、`/bin/sh` 落到宿主 x86 二进制上被直接执行；gem5 SE 的 `loader_args()` 只登记 `("/lib", root/lib)` 重定向，`/bin/*` 落到宿主 x86 ELF ⇒ `ENOEXEC`（`unix-smail` 的 `/bin/lmail`、`/bin/smail` 在宿主也不存在，qemu 侧走「exec 失败」分支）。

## 范围

1. 组装 gem5 SE 的 guest root：放入 **DADAO 静态 busybox**（`make build-busybox` 的产物，musl 静态）的 applet 软链，至少 `bin/sh`、`bin/echo`；
2. `tools/testcases/lib/gem5_se_engine.py::loader_args()` 增加 `("/bin", <root>/bin)` 重定向；`/dev`、`/tmp` 等仍落宿主（不得改成 `("/", root)`）；
3. 两个引擎都从同一 guest root 取工具，行为对齐（qemu `-L` 已覆盖 `/bin`，不得为 gem5 单独造语义）；
4. 若 busybox `sh` 在 SE 下不可用，退化为最小的静态 DADAO `sh`（支持 `-c` 的 `echo`/`exit`）与 `echo`，但须在完成区写明取舍与实测。

## 验收

- 上述 5 例在 `gem5-se-atomic` 与 `gem5-se-timing` 均 PASS；
- 同 5 例 `qemu-user` 仍 PASS（不得由「给 gem5 开小灶」造成两侧不一致）；
- 抽 10 例未受影响的 libc-test / llvm-ts 用例两引擎回归 PASS；
- 证据脚本（运行期证据目录内的 `run.sh`）正例 PASS，且有一处注入能 FAIL（如去掉 `/bin` 重定向 ⇒ 5 例重新失败），`cp`+md5 还原后回绿；
- `make check`（L1）与 `check-knowledge-refs` PASS。

## 约束

不改 `spec/`、契约、版本号；不改用例期望值；不提交 git；日志 `<任务ID>-<purpose>.log`；主工作树 0 行；禁 `pkill -f`。

### 收尾订正（architect，2026-12-08）

- 背景/范围里「qemu `-L` 重写所有绝对路径/已覆盖 `/bin`」**与实测不符**（reviewer 用 strace 证实 `do_execv` 直接 `safe_execve` 原路径）：qemu 侧这 5 例一直跑的是**宿主 x86 工具**，gem5 侧现在跑 guest DADAO 工具。两引擎 PASS 仅代表 oracle 同源，**不代表同语义**，后续读报告不得据此推断「两引擎等价」。
- `unix-smail` 的 timing PASS 依赖 `m20-gem5-025` 的 TLB 修复；025 合入后需单独复验该例（第七轮 longrace 会覆盖）。

## 完成区

**测试结果**：5 例 × {qemu, gem5-se-atomic}（static 与 dynamic 两轮）全 PASS；timing 4 例 libc PASS。unix-smail timing 在共享 gem5（pre-m20-gem5-025）撞 `inst.cc:494` timing panic（KNOWN-RED，归在跑的 m20-gem5-025），换 025 私有二进制（md5 9b3c62d5…）后 timing PASS。10 例回归（libc 5 + llvm 5）× {qemu, gem5} 全 PASS。
**修改文件**：`tools/testcases/lib/gem5_se_engine.py`（`loader_args` 增 `/bin`；新增 `static_loader_args`、`provision_guest_bin`）；`tools/testcases/lib/guest_sh.c`（新，最小静态 DADAO sh/echo）；`tests/ee-user/run_libc_test_user.py`、`tests/ee-user/run_llvm_ts_user.py`（两种 link mode 都建 guest `bin/` 并传 loader 参数）。
**验收结果**：运行期证据目录内 `run.sh` → `RESULT: PASS`（16 项检查；注入去掉 static `/bin` 重定向 ⇒ 5 例 rc=1/pass=0，`cp`+md5 还原后回绿；注入/还原用独立 phase 目录与 md5 对账，两轮分别在 025 私有二进制与共享二进制上跑）。`check-knowledge-refs` PASS。
**新发现/坑**：
- busybox 在本平台全 applet 不可用：`CONFIG_FEATURE_SUID=y` 启动即 `setgid`/`setuid`（144/146 未实现）⇒ gem5 fatal（`echo`、`sh` 均实测），故按任务第 4 条退化为自编最小 sh/echo（支持所需 `;`/`&&`/`||`/`{}`/引号/`$VAR`/`$?`/`$$`、read/test/[/echo/exit/kill 内建、缺失外部命令退 127）。
- 任务书「qemu `-L` 已覆盖 `/bin`」与实测不符：qemu 的 `-L`（`util/path.c::path()`）只改写 open/openat/readlink，`do_execv` 直接 `safe_execve` 原路径；探针证明 root/bin/echo 存在时 qemu 仍执行宿主 `/bin/echo`。故 guest `/bin` 工具只改变 gem5 视图；两引擎对齐在判定层（同一 guest root 两引擎都收到，5 例两引擎均 PASS）。
- L1 `make -k check` 剩余红均为基线/他任务，已用 master 0867ca449 的干净 worktree 复跑同命令逐条核对（失败集相同）：`check-run-artifacts` A1 3 条（归在跑的 m20-infra-067）、`check-temp-dirs` 5 条与 `check-private-dirs` 5 条（他任务陈旧目录，非本任务产物）。
- `tests/ee-user/tset_matrix_user.py` 的 5 条 `GEM5_ONLY_FAIL` environment 条目暂留：committed 静态基线未重跑，先删会让 parity report 失配；下轮基线重跑时移除。
**遗留问题**：unix-smail timing 待 m20-gem5-025 合入后共享二进制回绿（本任务用其私有二进制实测 PASS）；ansibench/embench runner 未加 guest `/bin`（其语料不 exec `/bin` 工具），如后续需要再补同一处理。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 4 个改动文件（`gem5_se_engine.py` + 两个 runner + 新 `guest_sh.c`）与证据脚本，并用两引擎实跑核对。

- 逻辑：`provision_guest_bin` 编译/链接失败抛 `RuntimeError`，runner 转 `SetupError`/rc=2（不静默退化）；`static_loader_args` 只重定向 `/bin`，动态路径仍是 `/lib`+`/bin`，`/dev`/`/tmp`/`/usr` 保持宿主语义。
- 安全性：guest sh 只支持任务的 `-c` 子集，未支持即显式报错（非 `-c` rc=2；test 不支持表达式 rc=2；缺失外部命令 rc=127）；未引入外部依赖（仅 clang/ld.lld/musl，runner 已有）。
- 边界：`$?`/`$$`/`${VAR}`/单双引号/转义、`;`/`&&`/`||`/`{}`、内建 read/test/[/echo/exit/kill 均按任务用到的语义实现并由 5 例覆盖；未执行分支的 `{}` 跳过逻辑由 execle-env 覆盖。
- 防造假：证据脚本正例/注入/还原全部实跑；注入用独立 phase 目录，`cp`+md5 对账（注入前后 md5 不同、还原后相等）；未用 `git checkout`。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 词法阶段 token 接管 Word 后仍 `word_free` ⇒ 悬空指针（原型实测第二词变成首词） | ✅已修 | 删除 `word_free` 调用，token 独占 segments | 5 例全 PASS；`echo hello`/`read a; test …` 实测 |
| F2 未引号 `{`/`}` 记为可展开词 ⇒ 分组不识别（`sh: {: No such file`） | ✅已修 | 词汇阶段把独立 `{`/`}` 作为字面词 | execle-env（含 `\|\| { … }`）PASS |
| F3 busybox 全 applet 因 `CONFIG_FEATURE_SUID=y` 撞 setgid(144)/setuid(146) | ✅按任务第 4 条退化 | 新 `guest_sh.c` 最小 sh/echo，装入同一 guest root | gem5 下 `echo`/`sh` fatal 与替换后 PASS 均实测 |
| F4 任务书「qemu `-L` 覆盖 `/bin`」与源码/探针不符 | ✅记录并提供两引擎实跑证据 | docstring 写明 qemu execve 走宿主；判定层对齐 | root/bin/echo 探针 + 5 例 qemu/gem5 双 PASS |
| F5 static 轮原先不建 guest root、不传 loader 参数 | ✅已修 | 两 runner 两种 mode 都建 `bin/`，static 传 `/bin` 重定向 | static 5 例 gem5 atomic/timing PASS |

未修 finding：无。

### 第 1 轮 reviewer 验收

**重跑（均本人执行，退出码实测）**
- 仓库根执行运行期证据目录内 `run.sh` → `RESULT: PASS`、rc=0，16 项 check 全 PASS；含脚本自带注入/还原：`injection applied differs from 85ff9c2d… → 7dd99bb4…`、`inject: libc 4 go red actual=rc=1 pass=0`、`inject: unix-smail goes red actual=rc=1 pass=0`、`restore: cp+md5 equals pre-injection 85ff9c2d…=85ff9c2d…`、`restore: libc 4 green again rc=0 pass=4`、`restore: unix-smail green again rc=0 pass=1`；timing 段 `timing (libc 4) rc=0 pass=4`、`timing (unix-smail) SKIP KNOWN-RED m20-gem5-025 (inst.cc:494)`。
- 我的独立注入（改被测产物 `guest_sh.c` 追加非法 C 行，md5 `096ec88b…→9d6e36fe…`）→ 重跑同一 `run.sh` → **rc=1、`RESULT: FAIL`、10 项全红 `actual=rc=2 pass=0`**（provision 编译失败即 SetupError，不静默退化）；`cp` 还原 md5 回 `096ec88b…` 相等 → 再跑 → **rc=0、16 项全 PASS**（回绿闭环）。
- 主工作树执行同一 `run.sh` → **rc=2**（`refusing to run in the main worktree`）；主树 `git status --porcelain -uall` 改动前后均 **0 行**。
- 脚本只跑 static，dynamic 由我补跑：4 例 libc + unix-smail × {qemu, gem5-se-atomic} 全 rc=0 PASS；dynamic timing：libc 4 例 rc=0 PASS、unix-smail `BLOCKED … inst.cc:494 panic`；025 私有二进制（md5 `9b3c62d5…` 我 `md5sum` 复核一致）下 unix-smail timing rc=0 PASS。
- 回归 10 例（libc basename/dirname/fcntl/env/iconv_open + llvm uuencode/testtrie/bisect/eks/08-main）× {qemu, gem5-se} 全 rc=0 PASS（pass=5）。
- `make check-knowledge-refs` → rc=0 PASS（写入本记录后复跑：rc=0 PASS）。

**约束核验**：`git status -uall` 恰 5 项 = 完成区「修改文件」+ 新增 `guest_sh.c`；`git diff --name-only` 仅任务书 + 3 个 py，**无 `spec/`、契约、版本号**；分支 HEAD 仍 `0867ca449`（未提交）；全程 `cp`+md5 还原（未用 `git checkout/restore/stash`）；清理只按本人 PGID 精确 kill（**未用 `pkill -f`**）；注入用独立 phase 目录（ISS-m20-161）；L1 红我逐条独立复跑归因：`check-run-artifacts` rc=2 的 3 条 A1（`--json-out required=False`）在 master 同样存在（改口径归在跑的 m20-infra-067）、`check-temp-dirs` rc=2 的 3 条全属他人陈旧目录（含 069 条目 0 条）、`check-private-dirs` rc=0 PASS。

**特别判断**
- (a) **gem5 侧 PASS 有意义**：guest root 的 `bin/sh`、`bin/echo` 是运行期由 `guest_sh.c` 编译的 DADAO 静态 ELF（`unknown arch 0xda0`）；去掉 `/bin` 重定向 ⇒ 5 例 `rc=1/pass=0`（gem5 无法回退到宿主 x86 ELF）⇒ gem5 确在 guest 里跑 DADAO 工具；期望值与 oracle 两引擎同源（`t_status` / `stdout` byte-exact），非「开小灶」。
- (b) **须披露**：我独立证实 qemu `-L` 不改写 exec——`util/path.c::path()` 只被 openat/openat2/readlink/realpath 调用，`linux-user/syscall.c::do_execv` 直接 `safe_execve(原路径)`；strace 实跑见 `execve("/bin/sh", ["sh","-c","echo hello"])` 走宿主路径，且把探针 root 的 `bin/sh`、`bin/echo` 换成非 ELF 垃圾文件后 popen 仍 rc=0 ⇒ **qemu 侧这 5 例跑的是宿主 x86 GNU sh/echo**。完成区已写「只改变 gem5 视图」，建议补明「qemu 侧执行宿主工具、两引擎 PASS ≠ 同语义」（见 F3）。
- (c) `guest_sh.c` 作为测试资产可接受：落 `tools/testcases/lib/`，**无任何文件读**（唯一 I/O 是 `read(0)` 的 read 内建），echo 打印 argv、外部命令 `fork+execvp`、缺失退 127、非 `-c` 退 2，`test`/`[`/`read`/`$?` 我原生编译逐条实测 + 5 例覆盖；平台事实已由 master `ISS-m20-803` 留痕 ⇒ **无需改 `spec/`/契约**。
- **unix-smail timing**：依赖 `m20-gem5-025`（状态 `待开始`、未合入）；025 的 13 例清单**不含** unix-smail，025 合入后须单独复验该例。非本任务回归的证据：025 清单内的 `Burg` 在本分支同命令下同样 `inst.cc:494 … did not translate` panic（atomic 同例 PASS），且 068 报告（pre-069）已列该 panic。

**发现（文档级，不阻断，交 architect 收尾）**：F1 任务书「背景/范围」仍写「qemu -L 会重写所有绝对路径 / 已覆盖 `/bin`」，与实测矛盾，正文待更正；F2 证据 `run.sh` 头注释声明 `--inject` 模式但脚本无参数解析（默认已含注入/还原），注释待删或补解析；F3 完成区补一句 (b) 的显式披露。

**判决：Accepted**（验收命令在我本人重跑下全绿、注入→FAIL→还原→回绿闭环、约束无违反；F1–F3 为文档级）。
