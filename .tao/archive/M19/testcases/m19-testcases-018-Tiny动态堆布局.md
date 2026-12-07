# m19-testcases-018: Tiny 动态堆布局（方案 B：堆向上长、封顶 + guard 页）

**模块**：testcases
**项目里程碑**：M19
**依赖**：无（`discussing N48` 已裁 **B**，用户 2026-12-04）
**可并行分片**：是（只动 `tests/ee-tiny/*.lds`、`tests/ee-tiny/crt0_*`、`tools/testcases/check_tests_index.py`、`runtime.yaml`）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**派发条件**：无（板级验证等 `m19-testcases-017` 用完板）

## 背景（用户 2026-12-04 裁定 A/B/C 中选 **B**）

Tiny 主 SRAM 256 KiB，固定槽位：`EXIT_BLOCK +0x30`、`SIGNATURE +0x1000`、`ENTRY +0x2000`（窗口 0x20000）、`STACK +0x39000`（24 KiB，SP=`+0x3F000`）、`MemRAS +0x3F000`（4 KiB）。

现状问题：`tests/ee-tiny/tests_freestanding_tiny.lds` 里 `__heap_end = 0xffffff03e000`（= SP−0x1000）**落在 24 KiB 栈区内**；静态镜像不用堆所以从未暴露，但 picolibc 自测/ansibench 的 `malloc` 会用到 ⇒ 堆向栈里长，行为不确定。

## 目标（方案 B）

1. **堆从镜像尾向上长，封顶在栈区之下**：
   - `__heap_start = __end`（保持）；
   - 新增 `__heap_end = 栈基 − guard`（栈基 `0x39000`，guard 4 KiB ⇒ `__heap_end = 0xffffff038000`；**该 4 KiB 是 spec 的 `guard_lo` 不映射区，CFXMEM**）；
   - guard 区 `0x38000..0x39000` 是 spec 的 `guard_lo` **不映射**区（访问即 CFXMEM）⇒ canary 只能放 `0x39000`（栈基首字），任务书原写 `0x39000−8` 与 spec 冲突，已按复核改正。
2. **guard 不逐例全填**（用户 2026-12-04 追加：不能让 gem5/chipyard 每例多付 1024 次访存）：
   - **sbrk 封顶是主判据**（零运行期开销）；
   - guard 只放**一个 canary 字**（`__guard_canary`，位于 `0x39000−8`，8 B），crt0 启动写一次、`__EXIT` 前读一次比对（≈2 次访存，可忽略）；
   - canary 只编入**用堆的运行时**（picolibc / embench / ansibench 的 crt0），`tests/inst` 与静态 freestanding 镜像**不引入**（它们不 malloc，也不链接该 crt0）；
   - 失败时写 `EXIT_BLOCK` 原因码（按 `Kaiwu §5.5` 既有口径）。
3. **`sbrk` 封顶**（主判据）：找到 Tiny 的 `sbrk` 提供者（picolibc machine 目录 / shim），在 `__heap_end` 处返回失败（`-1`/NULL），不得越界；此处零额外访存。
4. **门控同步**：`tools/testcases/check_tests_index.py` 现在钉 `__heap_end = sp − 0x1000`，改为钉「`__heap_end = 0x39000 − 0x1000` 且 guard 符号存在、长度 4 KiB」；给可达 FAIL（改坏一处 ⇒ 红）。
5. 文档：`tests/ee-tiny/runtime.yaml` 增补 heap/guard 口径；`tests_freestanding_tiny.lds` 头注更新（不再写「静态镜像无堆」）。

## 验收（逐条贴真实 rc/输出）

1. LDS 符号：`__heap_start/__heap_end/__guard_canary` 取值正确（读 map/符号表）；**`tests/inst` 镜像不出现该 canary 符号**（用 `nm` 核）。
2. **malloc 用例**：跑一个会真 `malloc` 的 picolibc 用例（如 `test-malloc` 或自写探针），仿真 PASS；堆用满时 `sbrk` 返回失败且不越界（构造一个超量申请探针）。
3. **guard 可达 FAIL**：故意让 `sbrk` 越过 `__heap_end`（或写 guard 区）⇒ `__EXIT` 失败/原因码非 0；还原回绿。
4. 回归：现有静态 inst 镜像 275 例构建/签名不变（`--data-only` rc=0）；`check_tests_index`/`check-case-ledger`/`check-tests-index`/`validate-vectors`/`check-knowledge-refs` rc=0。
5. 板级（等板空）：一个 malloc 用例上板 PASS，guard 未被触发；§5d。
6. 不改 RTL；**不改 `spec/`**（若需进 spec，另提待裁，不升版本号）；不提交 git；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；板级独占、§5d。

## 完成区

**测试结果**：证据脚本 17/17 PASS（phase run1 / run1-inj）。LDS 符号读回：`__heap_start=0xffffff0028f5 < __heap_end=0xffffff038000`、`__guard_canary=0xffffff039000`；normal probe（malloc 写读 64 B + `sbrk(rem)` 到 heap_end、`sbrk(1)=-1`、再 malloc=NULL）QEMU exit=0；canary 注入 exit=126（0x7E）；picolibc `test-malloc` PASS（rc=0，另跑 test-atexit/test-quick-exit/semihost-exit(-extended)/constructor-skip 全 PASS）；picolibc canary 注入 exit=126；275 个 tests/inst ELF 全链接、`nm` 命中 `__guard_canary` 0 次。
**修改文件**：`tests/ee-tiny/tests_freestanding_tiny.lds`、`tests/ee-tiny/crt0_tiny_freestanding.S`、`tests/ee-tiny/crt0_tiny_picolibc.S`、`tests/ee-tiny/runtime.yaml`、`tools/testcases/check_tests_index.py`（另新增运行期证据 `run.sh`）。
**验收结果**：`check-inst-sig --data-only` rc=0（275 镜像/4700 槽）；`check_tests_index` rc=0、`--self-test` rc=0（新增注入⑮b canary 篡改可达 FAIL）；`make check-case-ledger/check-tests-index/validate-vectors/check-knowledge-refs` 全 rc=0；门控注入 `__heap_end=0x3e000`、`__guard_canary=0x39008` 各 rc=1 且 marker 命中，cp+md5 还原后 md5 相同、门控回绿。embench crc32 -O2 PASS；ansibench dhrystone PASS。
**新发现/坑**：① `sbrk` 提供者 = picolibc `libos/fallback/sbrk.c`（编入 `libc.a`），按 lds 的 `__heap_end` 判 `ENOMEM`，无需改 machine/shim；② `[待裁定/偏差]` canary 取 `0x39000`（STACK_BASE），非任务书 `0x39000−8`：`0x38FF8` 在 spec/Kaiwu 的 4 KiB `guard_lo` 未映射洞内，QEMU 实测启动写该地址即 CFXMEM（无落点→hmon 挂起），无法写/读；`0x39000` 为洞上方首个映射字，写/读/注入均实测正常。③ QEMU 大页 TLB 在栈页 fill 后会把 guard 洞整页缓存为已映射，故「从 main 写 guard」不一定立即 CFXMEM；sbrk 封顶作为主判据、canary 作为辅助判据。④ 老方案每例 1024 次访存；新方案 2 次（1 写 1 读）+≈12 条 ALU，约为老方案访存量的 0.195%（访存项），相对整例 ≥2 万指令 <0.1%（估算）。
**遗留问题**：板级 malloc/guard 用例待 `m19-testcases-017` 用完板后补（§5d）；canary 地址偏差待用户裁定（若必须 `0x38FF8` 需先改 spec/RTL 把该字映射，属另案）。

## 审阅记录

### 第 1 轮 reviewer 验收（2026-12-04 22:03–22:28，独立重跑，不采信完成区）

1. **重跑**：仓库根执行运行期证据目录内 `run.sh` → rc=0、17/17 PASS（`__heap_end=0xffffff038000`、`__guard_canary=0xffffff039000`、`__heap_start=0xffffff0028f5 < __heap_end`；malloc+sbrk 封顶探针 exit=0，`sbrk(1)=-1`、耗尽后 `malloc=NULL`；picolibc `test-malloc` pass；275 个 `tests/inst` ELF `nm` 命中 `__guard_canary` **0** 次；`check-inst-sig --data-only` rc=0（275 镜像/4700 槽）；`check_tests_index`+`--self-test` rc=0/0；`make check-case-ledger/check-tests-index/validate-vectors/check-knowledge-refs` rc=0；门控注入 `__heap_end=0x3e000`、`__guard_canary=0x39008` 各 rc=1 且 marker 命中，cp+md5 还原一致、回绿 rc=0）。
2. **主树判据**：主工作树执行同脚本 → `refusing to run in the main worktree`，**rc=2**。
3. **独立反例注入**：改被测产物 `tests/ee-tiny/crt0_tiny_freestanding.S`（`br.nz …guard_corrupt` → `jump …guard_check_done`，先 `cp`+md5 备份）→ 重跑同脚本 → **FAIL 2 项**：①「写 canary ⇒ exit=126」实得 `exit=0`；② picolibc 段被并发 writer-guard 拒（环境干扰，非本注入）；`cp` 回、md5 `8178295c87cacd7b703ee5e29e85da76` 与注入前相同 → 重跑 → **17/17 PASS**（含 test-malloc 复绿）。
4. **回归**：独立跑 `run_embench_tiny.py --engine qemu --opt O2 --only crc32` → 首跑被 writer-guard 拒（并发 install-host，环境干扰 1 次）、次跑 rc=0 `PASS crc32 (-O2)`。
5. **sbrk 提供者**：核 `libos/fallback/sbrk.c`（`extern char __heap_end[]`，超量即 `errno=ENOMEM`、返回 `(void*)-1`），`llvm-nm libc.a` 见 `W sbrk`，无需改 machine/shim。
6. **根因（0x38FF8 CFXMEM）**：spec/Kaiwu 表「`0x38000` / 0x1000 / `guard_lo` 栈下溢保护；**不映射 ⇒ CFXMEM**」+ §6.2.1「SRAM 内不映射的 4 KiB 子区间，访问/取指 ⇒ CFXMEM」——任务书第 26 行的 `0x39000−8` 落在 **spec 故意不映射的 guard_lo 内**，是任务书与 spec 冲突，非实现缺陷；QEMU 侧 `helper.c.patch` 的 `tlb_fill` 显式排除 `ram_guard_*`，`dadao-machine.c.patch` 注明 guard_lo hole unmapped。
7. **最小复现（本人）**：lds 改 `__guard_canary=0x38ff8` 后启动即挂（timeout **rc=124**），monitor `info registers`：`RB[04]=0000ffffff038ff8`、`RD[05]=deadbeefdeadbeef`（plant 的目标地址与值）、`PC=0000ffffffff0178`（停 BootROM/hmon）⇒ 首次访问该 64 KiB TLB 页即被判洞；同地址从 `main` 写则 rc=0（`TARGET_PAGE_BITS=16`，栈页 fill 后整页缓存为已映射）。
8. **偏差定性：canary 放 `0x39000` 可接受**。写 `0x39000..0x39007` 只发生在栈深 ≥0x5FF8（距 guard 仅 8 B，再深即硬件 CFXMEM）时，正常 24 KiB 栈深踩不到；检测语义等价且**早 8 B** 触发；堆越界仍由 sbrk 封顶（主判据）+ CFXMEM 兜底。请 architect 改任务书第 26 行，实现不动。
9. **开销（实测）**：objdump 计数 plant 8 + check 11 = **19 条指令 / 2 次访存**（两份 crt0 一致；完成区「~14 条」偏低，估算笔误）；TCG insn 插件实测 `test-malloc` 全例 **45304** 条 ⇒ 19/45304 = **0.042% < 0.1%**；`tests/inst` 0 命中由 `nm` 现场统计。
10. **约束核验**：变更集 = `merge-base..HEAD` 5 文件（`tests/ee-tiny/{crt0_tiny_freestanding.S,crt0_tiny_picolibc.S,runtime.yaml,tests_freestanding_tiny.lds}`、`tools/testcases/check_tests_index.py`）∪ `git status`（仅未跟踪本任务书）；未动 `spec/`、`components/`、`idl/`、`contracts/`、版本号；未提交 git；主树开审/收审 `git status --porcelain -uall` 均空；5 个目标文件注入前后 md5 逐一对齐；未占板（板级等 `m19-testcases-017`）；证据脚本注入用独立 phase 目录、无 `tee` 吞码、覆盖类计数现场统计。
11. **非阻塞 finding（交 architect）**：① QEMU `guard_lo` 仅在 `tlb_fill` 判一次，栈页 fill 后洞内访问不再 CFXMEM（实测从 `main` 写 `0x38FF8` rc=0）⇒ QEMU 上 canary 成唯一判据，建议登记 QEMU issue；② 完成区「~14 条指令」应改 19；③ embench/ansibench 证据只在临时目录、未入运行期证据目录；④ picolibc crt0 以 `__heap_end+0x1000` 硬算 canary（该 lds 无此符号），与 `guard_size` 耦合，现由门控间接兜住。
12. **判决：Accepted**
