# m20-linux-007: /dev/mem 与 devmem mmap 落地（mm-pfnmap 转 PASS）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-006`（定位结论；本件按 006 结论调整范围与预估）
**可并行分片**：否（linux 组件写者 + 套件镜像/台账，单写者）
**预估**：2–4 天（按 006 结论调整；含内核语义补齐 + 镜像 + 全量回归）
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 linux 源树 + `run_suite.py` + `make check-linux-k6` + `check_suite.py`）

## 背景

006 已定位卡死根因并给出落点清单；本件把 `mm-pfnmap` 从 SKIP 拉到 PASS。`triage.yaml:44-46`（SUITE_ENV/SKIP）与 `suite.yaml:38-42`（expect: SKIP）须在跑通后删除/改 PASS，否则 `check_suite.py` S3c「PASS 用例不得留在台账」判红。

## 范围（按 006 结论；内核 devmem 路径已排除，不再列）

1. **后端窄原子零扩展**（`components/llvm-project/patches/llvm/lib/Target/DADAO/DADAOISelLowering.cpp.patch`）：
   - `EmitInstrWithCustomInserter()` 的 `ATOMIC_CMP_SWAP_PSEUDO_{B,W,T}`：`lr` 后、`br_ne_rd`/`SETEQ` 前补 `ext.uo dst,dst,8*w-1`（或让伪指令输出已零扩展的旧值）；
   - `LowerATOMIC_CMP_SWAP_WITH_SUCCESS()` 的成功比较同步；审计所有窄 `lr` 结果进入 64 位比较的 `__atomic_*` 内建路径（kselftest harness 的 `__atomic_test_and_set` 即触发点；musl 走内联汇编 `lr.o`，不在该路径）；
   - 本件须在同一补丁内订正该函数注释的过期引用（`SimRISC-11 §4.2`/`gen_lr masks` → `SimRISC-12 §1.1` 的「窄读保持高位」）；006 不做组件改动，保持纯定位；合入时按 Process-01 对 llvm-project 执行 `replay_source.sh` 并重建。
2. **trap 入口帧**（`components/linux/patches/**`，`arch/dadao/kernel/trap.S`/`entry_common.c`，006 的 R2）：入口帧不得落在未映射页（先探测/映射，或改用 task 内核栈）；入口内二次异常须显式机器故障而非静默递归（登记/承接 ISS-m20-081；可拆独立任务，但不得与本件验收混淆）。
3. **initramfs**：`tools/linux/suite/make_image.py` `DEVICES` 增 `dev/mem`（major 1 minor 1，静态 chardev；0600 root；`CONFIG_DEVTMPFS` 未开，只能静态 mknod）。
4. **台账**：跑通后删 `triage.yaml` 的 SUITE_ENV 行、`suite.yaml` expect 改 PASS（`check_suite.py` S3c 抓 stale 行）。

## 验收（逐条贴真实 rc）

1. `mm-pfnmap` 在 qemu `-M kaiwu-vast` 上 **PASS**：贴 TAP 输出（`ok N`），`/proc/self/maps` 见 `pf` 标志、`force_read_pages` 通过。
2. 跑全量 `run_suite.py`（非 `--only`）后 `check_suite.py --latest` rc=0：S1/S2/S3 全绿、无 stale 行。
3. `make check-linux-k6` 不回归（rc=0）。
4. **安全边界**：`/dev/mem` 只允许 System RAM 窗口（`range_is_allowed`/`devmem_is_allowed` 收口），且只读访问显式说明（测试是 `PROT_READ`；若内核路径允许写，须在任务书写明并给注入反证）。
5. 注入/还原：去掉节点（或回退 devmem 路径）⇒ 回到 SKIP（`check_suite` 对应 S2 按 SKIP 判绿）；恢复 ⇒ PASS。
6. 范围对账：`git status -uall` 只含 `components/llvm-project/patches/**`（窄原子零扩展）、`components/linux/patches/**`（入口帧）、`tools/linux/suite/make_image.py`、`tests/unit/linux/suite/{triage.yaml,suite.yaml}` + 任务书；证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-linux-007`）；不提交 git；**不得改 `spec/`/`.tao/contracts/`**；若发现需改 `spec/Kaiwu`（如 1:1 `/dev/mem` 的设备约定）**只登记「待裁定」、不实现**；私有 linux 源树；还原一律 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；**新发现只能用预留号段 `ISS-m20-085`–`ISS-m20-089`（本件专用，按出现顺序取用；不得越段、不得与其它任务撞号）**。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审
（待填）

#### 第 1 轮 reviewer 验收
（待填）
