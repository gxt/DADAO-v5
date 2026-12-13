# m22-infra-001: fesvr 独立补丁树（`fpga/fesvr/`，不依赖 riscv-tools 的 dual-endian）

**模块**：infra
**项目里程碑**：M22
**依赖**：无（用户 2026-12-10 裁定：选 A，fesvr 放 `fpga/`、按补丁树维护、脚本不放 `tools/`）
**可并行分片**：否（单一构建/链接链）
**预估**：8–16 h
**档位**：大改（构建链 + 链接替换，复核 ≤60 min）
**状态**：已验证
**派发条件**：无

## 背景

Vast 要与 Rocket 同构：仿真用 `ExtMem + SimDRAM`、`+loadmem` 走 fesvr/SimDRAM。但 conda 的 `riscv-tools` 未开 `RISCV_ENABLE_DUAL_ENDIAN`（`strings libfesvr.a` 明确提示需 `configure --enable-dual-endian`），大端 ELF 的 `load_elf` 会抛。`SimDRAM.cc` 已支持 `+loadmem_be` 与 `get_target_endianness()=big`，缺的只是 fesvr 的 `load_elf` 大端支持。

用户裁定：**不重编整个 riscv-tools，也不 vendor 源码入库**；把 fesvr 单独作为 `fpga/fesvr/` 下的补丁树维护，脚本也放 `fpga/`，不依赖 `components/` 与 `tools/`。

## 目标

1. **建 `fpga/fesvr/` 补丁树**（只存补丁/脚本/说明，不入库上游源码）：
   - `README.md`：来源、版本锁、构建/链接方式、许可；
   - `NOTICE`：riscv-isa-sim fesvr 的 BSD/许可声明；
   - `upstream.lock`：引用 `manifests/chipyard-submodules.lock.toml:369` 的 `riscv-isa-sim` commit（不复制 URL/commit 两份）；
   - `patches/` + `series`：fesvr 的大端/dual-endian 改动；
   - `apply.sh`：从锁定的 riscv-isa-sim 源树（chipyard `toolchains/riscv-tools/riscv-isa-sim/fesvr`，节点由 fetch/sync 保证）取 `fesvr/` 子树 → 应用 `patches/` → 输出构建树；
   - `build.sh`：构建 `libfesvr.a`（可只编 fesvr，不必编整个 riscv-isa-sim）；
   - `link.sh`：把仿真器链接从 conda `-lfesvr` 切到本目录产物。
2. **补丁内容**：`elfloader.cc` 的大端 ELF 支持（或等价 `--enable-dual-endian` 的最小实现）；不改 RISC-V 核代码；只借 fesvr 的 host 库。
3. **构建/链接**：`build.sh` rc=0；`link.sh` 后仿真器 `nm`/`ldd` 证明用了自建 `libfesvr`（不是 conda 的）；Tiny/TinyFPGA/Vast 仿真仍能构建。
4. **验证**：Vast `+loadmem` 大端 ELF 写入 `SimDRAM`（`+loadmem_be`）成功；Tiny 的 `WumingLoadMem` 路径不变；不依赖 conda 的 dual-endian。

## 验收（逐条贴真实 rc/输出）

1. `fpga/fesvr/apply.sh` + `build.sh` 真实 rc=0；产物 `libfesvr.a` 存在，`nm` 有 `load_elf`/`memif` 符号。
2. `link.sh` 后仿真器链接使用自建库：`ldd`/`nm -D` 或链接命令行证明；conda `libfesvr.a` 未被链接（或用 `-L` 顺序证明）。
3. Vast `+loadmem_be` 大端 ELF：桩/真实 ELF 写入 SimDRAM 成功（贴 `load_elf` 返回、`entry`、回读字节）；Tiny `+loadmem` 仍走 `WumingLoadMem`、行为不变。
4. **可达 FAIL ≥1 路**：回退大端补丁（或去掉 `+loadmem_be`）⇒ 大端 ELF 加载失败；`cp`+md5 还原后回绿。
5. 门控：`check-dirs`、`check-no-residue`、`check-knowledge-refs`、`check-tasks` rc=0；`check-patch-tree` 若动 chipyard 组件补丁须 0 problem。
6. 不提交 git；完成区 ≤30 行；不写运行期路径；上游源码不入库。

## 约束

- `fpga/fesvr/` 只放补丁/脚本/说明；上游源码从锁定源树取，不复制入库。
- 不改 `components/`、`tools/`、`spec/`、契约；不改 RISC-V 核；不动 conda 安装根（只切换链接）。
- 节点离线：`apply.sh` 的源码来源必须可由现有 fetch/sync 机制保证（chipyard 源树或 `.cache` 镜像），不新增外网依赖。
- 完成区不写具体运行期路径。

## 待裁定

- fesvr 的构建方式（configure `--enable-dual-endian` vs 直接改 `elfloader.cc` 的最小 patch）；默认后者，若 configure 更简单可改用。
- 链接替换的范围（只 Verilator 仿真器，还是所有 chipyard 仿真目标）。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` rc=0：PASS=76 FAIL=0（apply/build/link 均 rc=0；注入 F1–F11 全绿）。
**修改文件**：`fpga/fesvr/{README.md,NOTICE,upstream.lock,series,apply.sh,build.sh,link.sh}`、`fpga/fesvr/patches/0001-elfloader-enable-dual-endian.patch`、`fpga/fesvr/patches/0002-elf-accept-dadao-machine.patch`、本任务书；证据脚本与探针在运行期证据目录（未入库）。
**验收结果**：
1. `apply.sh` rc=0：源树 commit 与 manifest 一致（`9c190a07…`），2 补丁按 `series` 应用；只拷贝 `fesvr/`，`riscv/`、`softfloat/` 走相对软链，上游源码不入库。
2. `build.sh` rc=0（补 `-fPIC`，与上游一致）：14 个对象成 `libfesvr.a`；`nm` 有 `load_elf`/`memif_t::write`；归档内无 `Configure with --enable-dual-endian` 串，文案改为 `guard REMOVED`。
3. `link.sh` rc=0。**真实二进制绑定自建库**：Vast/Tiny 均 `nm -C` 定义 `T load_elf`（各 1），Tiny 另定义 `htif_t` 24 个、`memif_t` 18 个（基线对应符号为 `U`）；真实链接带 `ld -t` 只打开自建 `libfesvr.a`、从不打开 conda 的；`link-cmd.sh` 中自建 `-L` 在 conda `-L` 前（token 4 vs 20）、`-lfesvr` 在 `-lriscv` 前（25 vs 26）；`libriscv.so` 仍是 DT_NEEDED（riscv/ 部分未换）。
4. `LD_DEBUG=bindings`（`LD_BIND_NOW=1`）：基线把 13 个 fesvr 符号绑到 conda `libriscv.so`；新二进制 **0** 个，且 `libriscv.so` 把自己 60 个 fesvr 引用反向解析到新二进制（我方定义生效）。
5. 真大端 DADAO ELF（`llvm-mc --triple=dadao-unknown-elf` + `ld.lld`，`EM_DADAO`）：`load_elf` rc=0、`entry=0x100000`、32776 B 回读 `mismatches=0`；同一 ELF 交 conda 库 ⇒ rc=1（dual-endian 报错）或 rc=134（`e_machine` 断言中止）。
6. SimDRAM：未改动的 `SimDRAM.cc::memory_init` + `+loadmem_be` 写入 backing store，逐字节 `mismatches=0`；去掉 `+loadmem_be` 的同一 ELF ⇒ rc=1（little-endian memory）。
7. 可达 FAIL：私有树反向应用 0001 ⇒ 重建成功但 `guard PRESENT`，`load_elf` 与 SimDRAM 两路均 rc=1 命中同一上游报错；默认树 md5 不变，重放后回绿且 sha256 可复现。
8. Tiny/Vast 不变：`trap_semihosting.S` 在改前/改后 Tiny 上均 rc=0，stdout/stderr/`+semiout` 逐字节相同（`diff` rc=0），`WumingLoadMem` 回读摘要一致；Vast 同参（`+max-cycles=2000`）基线/改后输出逐字节相同、退出状态同为 134（既有 max-cycles FAIL 路径）。
9. 门控：`check-dirs`/`check-no-residue`/`check-knowledge-refs`/`check-tasks` rc=0；`components/` 未改（`check-patch-tree` 不适用）。
**新发现/坑**：conda `libriscv.so` 与 fesvr 同源、**也导出** `load_elf`/`htif_t`/`memif_t`，`-lriscv` 在前时仅加 `-L` 不会让自建 `libfesvr.a` 被取用（必须把 `-lfesvr` 移到 `-lriscv` 前；不调 `load_elf` 的配置再加 `-Wl,-u,<mangled>`）；上游 `load_elf` 先断言 `e_machine ∈ {RISCV,NONE}`，DADAO 的 `0x0DA0` 须补丁 0002；DADAO 汇编器只接受 `.dd.b08/w16/t32/o64`；`VTestDriver.mk` 记录原始构建根绝对路径，须改写后再 `make -n`；`cmd | grep -q` / `awk … exit` 在 `pipefail` 下会因 SIGPIPE 假失败。
**遗留问题**：① 未在实例化 SimDRAM 的 Vast 仿真器里跑 `+loadmem_be`（需改 components 引入 ExtMem，超出本任务；README 已记，link.sh 已让 `load_elf` 静态定义，`m22-chipyard-002` 接上即用）；② `libfesvr` 的 `SYS_statx` 依赖构建主机是否有 `struct statx`（无则显式 `ENOSYS`）；③ 未提交 git；④ `m22-chipyard-002`（不在本 worktree）依赖行现写「已验证」，主会话收尾时须改为「待验收」。

## 审阅记录

### 第 1 轮 engineer 自审（自主逐行审查）

审查范围：`fpga/fesvr/{apply.sh,build.sh,link.sh,series,upstream.lock,README.md,NOTICE}`、两份补丁、运行期证据脚本与探针；逐条对照任务书验收 1–6 与仓库门控口径。

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| 只加 dual-endian 补丁不够：上游 `load_elf` 在端序分支前先 `assert(e_machine ∈ {RISCV,NONE})`，真实 DADAO ELF（`0x0DA0`）直接 abort | ✅已修 | 新增 `0002-elf-accept-dadao-machine.patch`（`elf.h` 加 `EM_DADAO`/`IS_ELF_DADAO`，`elfloader.cc` 接受之），`series` 按序应用 | 证据 D9（conda 库 rc=134 断言）/D10；自建库 D2–D5 回绿 |
| `build.sh` 用 `nm -C \| grep -q`：`pipefail` 下 `nm` 被 SIGPIPE 杀，找得到也判失败（首跑 B3/B4 假红） | ✅已修 | 先把 `nm -C` 落 `$W/B/nm.txt` 再 grep；`strings\|grep -q` 同改 `grep -c` | 首跑 2 条 FAIL → 修正后 B3/B4 PASS |
| `link.sh` 把 `-Wl,-t` 输出当 stderr 重定向，日志为空 ⇒ C2 假红 | ✅已修 | 探针链接 `> "$log" 2>&1` | 修正后 C2/C3 PASS（日志含自建库路径、无 conda 库） |
| `link.sh` 用 `VTestDriver.mk` 里的原始 target（陈旧绝对路径）调 make ⇒ “No rule to make target”；`CONDA_LIB` 也取了陈旧路径 | ✅已修 | 先把 mk 的 `OLDROOT` 改写到当前 checkout，target/`VERILATOR_ROOT`/`CONDA_LIB` 一律取改写后的值，并校验目录存在 | 修正前 `make -n` rc=2；修正后 C1–C6 全 PASS |
| `run.sh` F1 子 shell 后漏接 `rc=$?`（沿用上一条 rc）；`[ -s ]` 的期望 rc 写成 1；`count_of` 把 `-Wl…` 当 grep 选项 | ✅已修 | 补 `rc=$?`、期望改 0、新增 `count_fixed`（`grep -F`）用于路径/`-Wl` 字面量 | 首跑 F1/B2/C6 红 → 修正后 F1–F11 全绿 |
| `build.sh` 默认系统 `g++`（13.3），与仿真器对象（conda g++ 13.2）不同源，libstdc++ ABI 有偏差风险 | ✅已修 | 默认优先取 chipyard conda `x86_64-conda-linux-gnu-c++`，回退 `g++`；打印 `cxx=` | 重建 rc=0，`run.sh` 62/62 |
| 证据里直接起 abort 子进程，控制台出现 “Aborted (core dumped)” 噪声（易被误读为脚本失败） | ✅已修 | D9 改 `sh -c` 包一层，消息落日志，外层只取 rc=134 | D9 PASS，终端无信号噪声 |
| `apply.sh` 的 PROVENANCE 用 `xargs md5sum`，遇空格文件名会拆词 | ❌不修 | 保持原样（上游 `fesvr/` 文件名无空格；改成交付清单会引入第二份源码清单，违背“只存补丁/脚本”） | 当前 14 个源文件 md5 全部生成、PROVENANCE 2 条补丁记录 |
| 任务书验收 3 期望“Vast 仿真器 `nm` 出现 `load_elf`”：Vast 自 M16 起 PA RAM 走 TileLink、生成物无 ExtMem/SimDRAM，二进制不引用 fesvr，该断言不可达 | ⏸延后 | 不改 components；以 `ld -t` 解析证明 + 未改动 `SimDRAM.cc::memory_init` 探针覆盖 `+loadmem_be`，README 与完成区披露 | C2/C3（`ld -t`）+ E1–E6；`nm` 侧以 `resolve_probe` 的 `T load_elf` 佐证 |

判决：全部可执行 finding 已修/已披露；一条 ⏸ 属 components 范围（任务书约束“不改 components/”）、一条 ❌ 有据（上游文件名无空格），实现完成，状态置「待验收」。

### 第 1 轮 reviewer 验收（2026-12-10）

**重跑记录（reviewer 亲跑，分支 m22-infra-001，`git rev-list master..HEAD`=0、仅 10 个未跟踪文件）**
- 仓库根执行运行期证据目录内的 `run.sh`：rc=0，`summary: PASS=62 FAIL=0`（与完成区 62/62 一致）；同一脚本在主工作树执行 rc=2（拒绝），`apply.sh` 在主树亦 rc=2。
- `fpga/fesvr/apply.sh` rc=0（2 补丁按 series 应用、PROVENANCE 2 条补丁记录）；`build.sh` rc=0（14 objects、`dual-endian: present`、sha256=`463ca1ac…`）；`link.sh` rc=0（Vast/Tiny 新二进制 12718512 / 8107192 B）。
- 门控单跑：`make check-dirs check-no-residue check-knowledge-refs check-tasks` rc=0。
- 大端加载：自建库 `load_elf` rc=0、`entry=0x100000`、`bytes=32776 mismatches=0`；fixture 经 `llvm-readelf` 核为 big endian / `Machine: da0` / `Entry 0x100000`。
- conda 库对照：EM_NONE fixture rc=1（`Configure with --enable-dual-endian`）、EM_DADAO rc=134（`IS_ELF_RISCV` assert）；去掉 `+loadmem_be` rc=1（`little-endian memory system`）。
- 链接证明：`ld -t` 日志只含自建 `libfesvr.a`、不含 conda 的；`link-cmd.sh` 自建 `-L` 在 conda `-L` 之前（token1 vs token17/10）；conda `libfesvr.a` mtime 仍 10-13 未动；chipyard 源树 `git status` 空；两新二进制 `ldd` 无缺库。
- Tiny 不变：baseline/relinked 日志与 `+semiout` `cmp` rc=0（各 1645 B），`readback fnv1a64=0xeaa7266d0afa46d1` 两侧一致，`WumingLoadMem] ERROR` 计数 0。
- 可达 FAIL（reviewer 独立注入：`cp` 备份 `series` + md5 后删去 0001 行）：`run.sh` rc=1、`PASS=49 FAIL=13`（A2/A5/B5/D2/E2/E5/E6/F1/F2/F10）；`cp` 还原、`md5sum -c` OK 后重跑 rc=0、62/62。脚本自带 F1–F11 注入亦全绿。
- 纪律：验收前后 `git status -uall` 逐行相同、10 个交付文件 md5 全 OK；`fpga/fesvr` 内 `.cc/.h` 计数 0；`components/ tools/ spec/ contracts` 改动 0；任务书 grep 运行期路径 rc=1；完成区 17 行 ≤30；上游源码未入库。

**阻断**
1. 自建 `libfesvr.a` 实际未被仿真器链接，`-L` 切换对仿真器无效：两新二进制 `nm -C` 中 `T load_elf|htif_t::|memif_t::` 计数 0（基线二进制同 0），`htif_t::load_program` 为 `U`，`LD_DEBUG=bindings` 显示其绑定 conda 的 `riscv-tools/lib/libriscv.so`（该 .so 导出 37 个 `load_elf`/`htif` 符号且含 dual-endian 报错串）。按仿真器自身库序（`-lriscv -lfesvr`，自建 `-L` 在前）由 reviewer 自链探针跑同一真大端 ELF ⇒ rc=134、报 conda `elfloader.cc:46 IS_ELF_RISCV` assert。`link.sh` 只在 token1 插 `-L`、未改 `-lriscv` 先于 `-lfesvr` 的顺序 ⇒ 完成区第 3 条「仿真器链接使用自建库」不成立，且 `m22-chipyard-002` 接上 SimDRAM 后 `+loadmem_be` 会绑到 conda 实现而失败。修法：`link.sh` 把 `-lfesvr` 提到 `-lriscv` 之前（或等效 `-u`/顺序方案），改用真实二进制的符号/绑定证据替换 `resolve_probe` 佐证，完成区同步改写。

**非阻断 finding**
- `+loadmem_be` 以未改动 `SimDRAM.cc::memory_init` 探针验证：验收 3 明文允许「桩」、`components/` 禁改、`m22-chipyard-002` 验收 2 已承接真机复验 ⇒ 本任务证据足够，真实 Vast 复验留 chipyard-002（须与上面阻断项一并处理）。
- `m22-chipyard-002` 依赖行写「已验证」而本任务尚待验收，收尾时改。
- `build.sh` 文案：字符串在 ⇒ 打印 `dual-endian: ABSENT`，易误读，建议对调措辞。

**判决：Needs Revision**（阻断 1：代码行为 + 完成区语义不一致；其余验收项在我方重跑下全绿）。

### 第 2 轮 engineer 自审（返工，reviewer Needs Revision 后）

| finding | 处置 | 改了什么 | 复验证据 |
|---|---|---|---|
| **阻断**：`-lriscv` 排在 `-lfesvr` 前，conda `libriscv.so` 已导出 `load_elf`/`htif_t`/`memif_t` ⇒ 只加 `-L` 时自建 `libfesvr.a` 根本不被取用（Tiny 的 `htif_t::load_program` 为 `U`，运行时绑到 conda） | ✅已修 | `link.sh`：自建 `-L` 插到最前（先于 conda `-L`）；把 `-lfesvr` 及 `-Wl,-u,<mangled load_elf>` 插到 `-lriscv` 之前；`-u` 符号从归档 `nm` 现场取，不手写 mangling | C3–C14：Vast/Tiny `T load_elf`=1；Tiny `T htif_t::`=24、`T memif_t::`=18；`ld -t` 只开自建库；LD_DEBUG 基线 13 条绑 conda→新二进制 0 条、反向 60 条 |
| 真实二进制证据缺失（只有 `resolve_probe` 探针） | ✅已修 | 删 `resolve_probe`；`run.sh` C 段改为真实二进制的 `nm -C`/真实链接 `ld -t`（`DADAO_FESVR_LINK_TRACE=1`）/`LD_DEBUG=bindings`；`link.sh` 链接后自检 `T load_elf`，缺失即 rc≠0 | C1–C14 全 PASS；基线作对照（C4 基线 `T load_elf`=0、C12 基线绑 conda） |
| `link.sh` 的 `nm … | awk … exit` 在 `pipefail` 下 SIGPIPE ⇒ rc=141、无输出 | ✅已修 | awk 去掉 `exit`，再 `sed -n '1p'` | 修正前 link rc=141；修正后 rc=0 |
| `grep … | head -1` 同因 SIGPIPE（`VTestDriver.mk` 有两处 `-L…/riscv-tools/lib`） | ✅已修 | 改 `sed -n '1p'` | 同上 |
| `build.sh` 的 present/absent 文案易误读（reviewer 建议对调） | ✅已修 | 改为 `patch state: … guard PRESENT (series not applied…)` / `guard REMOVED (series applied)` | B 段与 F4（注入后 `guard PRESENT`）实跑一致 |
| `m22-chipyard-002` 依赖行写「已验证」 | ⏸主会话 | 该文件不在本 worktree（仅 `m22-chipyard-001` 存在），不能越界改；已写入完成区遗留 ④ | 任务书遗留 ④ |

判决：阻断项已修并改用真实二进制证据；非阻断 3 项已修、1 项（依赖行）留给主会话收尾。实现完成，状态保持「待验收」。

### 第 2 轮 reviewer 验收（2026-12-10，只验返工项）

**重跑（reviewer 亲跑）**
- 仓库根执行运行期证据目录内的 `run.sh`：rc=0，`summary: PASS=76 FAIL=0`（与完成区 76/0 一致）；注入还原后再跑 rc=0、76/0。
- `DADAO_FESVR_LINK_TRACE=1 bash fpga/fesvr/link.sh` rc=0，自检打印 `ld -t: opened …/libfesvr.a only`、Vast `load_elf=1`、Tiny `load_elf=1 htif_t=24 memif_t=18`；`apply.sh`/`build.sh` 经 run.sh A1/B1 rc=0，build 文案已是 `patch state: … guard REMOVED`。
- 门控单跑 `make check-dirs check-no-residue check-knowledge-refs check-tasks` rc=0。

**第 1 轮阻断复验（已消除，独立证据）**
- 真实二进制 `nm -C`：Vast `T load_elf`=1、Tiny `T load_elf`=1 + `T htif_t::`=24 + `T memif_t::`=18；基线对照两者 `T load_elf`=0，Tiny `htif_t::load_program` 由 `U`→`T`。
- 真实链接 `ld -t`（`link.log`，我按本树路径直接 grep）：自建 `libfesvr.a` 命中 1、conda `libfesvr.a` 命中 0，两配置皆然；`link-cmd.sh` 中自建 `-L` 在 conda `-L` 前、`-lfesvr` 在 `-lriscv` 前、含 `-Wl,-u,_Z8load_elfB5cxx11PKcP7memif_tPmmj`。
- `LD_DEBUG=bindings` + `LD_BIND_NOW=1`（我自跑，非脚本转述）：基线 exe→conda `libriscv.so` 的 fesvr 符号 **13** 条；改后 **0** 条，`libriscv.so`→新二进制反向 **60** 条；与完成区 13/0/60 逐数吻合。
- `readelf -d`：两新二进制 `DT_NEEDED libriscv.so` 仍在；conda 安装根 `libfesvr.a`/`libriscv.so` mtime 仍 10-13 未动。

**其余返工项复验**
- 大端加载：自建库 `load_elf` rc=0、`entry=0x100000`、`bytes=32776 mismatches=0`；`+loadmem_be` 经未改动 `SimDRAM.cc::memory_init` rc=0 `mismatches=0`；去掉 `+loadmem_be` rc=1（`little-endian memory system`）；conda 库 EM_NONE rc=1、EM_DADAO rc=134。
- Tiny 不变：baseline/relinked 日志与 `+semiout` diff rc=0、回读摘要一致；Vast 基线/改后输出逐字节相同、退出同为 134（G7/G8）。
- 可达 FAIL（reviewer 独立注入：`cp`+md5 备份 `series` 后回退 0001）：`run.sh` rc=1、`PASS=63 FAIL=13`（A2/A5/B5/D2/E2/E5/E6/F1/F2/F10 等）；`cp` 还原、`md5sum -c` OK 后重跑 rc=0、76/0。脚本自带 F1–F11 亦全绿。
- 纪律：`git rev-list master..HEAD`=0、`git status` 仍 10 项与完成区逐项对账、`components/ tools/ spec/ contracts` 改动 0、`fpga/fesvr` 内 `.cc/.h`=0、完成区 18 行 ≤30、任务书 grep 运行期路径 rc=1；交付文件 md5 快照对账一致。

**非阻断 finding**
- 完成区 3 的 token 数「4 vs 20 / 25 vs 26」取自 Tiny（Vast 实为 4 vs 13、18 vs 19），「在前」结论两配置均成立，收尾改措辞即可。
- `m22-chipyard-002` 依赖行「已验证」仍待主会话收尾改（遗留 ④）；`+loadmem_be` 真机复验仍留 chipyard-002，探针判定维持第 1 轮「证据足够」。

**判决：Accepted**（第 1 轮阻断已修；我方独立重跑 76/0、门控 rc=0、符号/绑定/`ld -t` 证据与完成区逐数吻合）。
