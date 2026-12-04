# m19-testcases-018: Tiny 动态堆布局（方案 B：堆向上长、封顶 + guard 页）

**模块**：testcases
**项目里程碑**：M19
**依赖**：无（`discussing N48` 已裁 **B**，用户 2026-12-04）
**可并行分片**：是（只动 `tests/ee-tiny/*.lds`、`tests/ee-tiny/crt0_*`、`tools/testcases/check_tests_index.py`、`runtime.yaml`）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**派发条件**：无（板级验证等 `m19-testcases-017` 用完板）

## 背景（用户 2026-12-04 裁定 A/B/C 中选 **B**）

Tiny 主 SRAM 256 KiB，固定槽位：`EXIT_BLOCK +0x30`、`SIGNATURE +0x1000`、`ENTRY +0x2000`（窗口 0x20000）、`STACK +0x39000`（24 KiB，SP=`+0x3F000`）、`MemRAS +0x3F000`（4 KiB）。

现状问题：`tests/ee-tiny/tests_freestanding_tiny.lds` 里 `__heap_end = 0xffffff03e000`（= SP−0x1000）**落在 24 KiB 栈区内**；静态镜像不用堆所以从未暴露，但 picolibc 自测/ansibench 的 `malloc` 会用到 ⇒ 堆向栈里长，行为不确定。

## 目标（方案 B）

1. **堆从镜像尾向上长，封顶在栈区之下**：
   - `__heap_start = __end`（保持）；
   - 新增 `__heap_end = 栈基 − guard`（栈基 `0x39000`，guard 4 KiB ⇒ `__heap_end = 0xffffff038000`）；
   - 新增 guard 区符号 `__guard_start/__guard_end`（`0x38000..0x39000`，4 KiB）。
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
