# m19-qemu-003: Tiny 装载路径写 SRAM 握手字（VERSION/MAILBOX）

**模块**：qemu
**项目里程碑**：M19
**依赖**：`m19-fpga-005`（`cfx_power` 轮询放核）
**可并行分片**：否
**预估**：2–4 h
**档位**：小改
**状态**：已验证
**派发条件**：qemu 组件写者空闲时派（与 M20 的 qemu 任务串行）

## 背景

`m19-fpga-005` 让 `cfx_power` 按 spec §6.2.1 轮询 `VERSION`（`SRAM+0x0000`，8 B=1）与 `MAILBOX`（`SRAM+0x0100`，8 B=`0xDADA_0000_0000_ADAD`）才放核。QEMU 的 `dadao_machine_init` 目前**不写头区**，且旧 mailbox 常量还停在 `0x0020` ⇒ 一合入就停在轮询。

用户 2026-12-03 裁定：三个仿真平台装载器都写握手字。

## 目标

1. `hw/dadao/dadao-machine.c` 的 `dadao_machine_init`：在 Tiny 两个分支返回前，各调用一次新增的 `dadao_tiny_release_handshake(prof)`：
   - 用 `dadao_wr_be64`（或等价大端写）向 `SRAM+0x0000` 写 1、向 `SRAM+0x0100` 写 `0xDADA_0000_0000_ADAD`
   - **顺序**：先 `VERSION` 后 `MAILBOX`
2. `target/dadao/cpu.h` 里旧的 `0x0020` mailbox 常量改正为 `0x0100`（若无人使用则删除或注明退役）。
3. 不影响 Vast/K0 路径与其他机器。

## 验收（逐条贴真实 rc/输出）

1. Tiny 上跑一个应用（`tests/inst` 某例）**不带预置**：能放核并跑完（`SYS_EXIT`），给 rc 与签名。
2. 读回验证：测试里读 `SRAM[0x00]=1`、`[0x100]=magic`（或 `qemu` 的 monitor 读取）。
3. Vast/K0 不变：既有 Vast 用例 rc 与签名不变。
4. **可达 FAIL ≥2**：① mailbox 改一字节 ⇒ 停在轮询（超时、无 `SYS_EXIT`）；② 顺序颠倒 ⇒ 同样停；均 `cp`+md5 还原回绿。
5. 门控：`check-patch-tree`（qemu 段）、`--source-state`、`check-component-changelog`、`check-index-blobs`、`check-knowledge-refs` rc=0。
6. 不改 spec/契约、不升版本号；证据脚本 §5a' 两态；完成区 ≤30 行。

## 约束

独立 `git worktree`；**不提交 git**；私有 qemu 树（`tools/infra/private_source.sh qemu m19-qemu-003`），共享树只读。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` 全绿 `PASS=42 FAIL=0`、`EXIT=0`（日志 `run.log`）。Tiny 单例 `ld.o_rrii_ra` 无预置放核跑完：rc=0、签名 224 B（= 现场统计 28 检查点 × 8）；monitor 读回 `SRAM+0x0000=0x…01`、`+0x0100=0xdada00000000adad`、旧 `+0x0020=0`。
**修改文件**：`hw/dadao/dadao-machine.c`（私有树）、`target/dadao/cpu.h`（私有树）→ 导出 `components/qemu/patches/hw/dadao/dadao-machine.c.patch`、`components/qemu/patches/target/dadao/cpu.h.patch`；`components/qemu/changelog.md`；本任务书。私有树 HEAD `32a3d19`（base `c3d48b7d1e89` +1、clean），共享树未写。
**验收结果**：Vast `arch-umon-001` 新旧二进制均 rc=0，`(rc, signature_count, signature_applicable, verdict)` 逐项相同（该 asm 载体无签名流，`False/0/PASS`）；K0 `--only main` 新旧均 `36 passed, 0 failed`；注入①magic 改 1 字节、②MAILBOX 两半写反 ⇒ 均超时 rc=1、签名 0 B、无 `SYS_EXIT`；`cp`+md5 还原后各回绿（224 B）。门控 rc=0：`check-patch-tree`（qemu 70 patch，“12 patch set(s), 475 patches OK”）、`--source-state qemu`（clean、count=1）、`check-component-changelog`（11 文件×4）、`check-index-blobs`（362 new-file OK）、`check-knowledge-refs`（悬空 0）。§5a' 两态：任务 worktree cwd `EXIT=0`；主工作树 cwd 打印 `refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、`EXIT=2`。
**新发现/坑**：① QEMU 在 CPU 启动前一次写完握手，故“两半写序颠倒”本身不可观测；可达 FAIL② 取“两半放反”（低半→`+0x100`、高半→`+0x104`，终值 `0x0000ADAD_DADA0000`）。② master 的 `cfx_power_tiny.S` 仍不轮询，证据用 `m19-fpga-005` 工作树快照（存于证据目录 `firmware/cfx_power_tiny_poll.S`）构建 BootROM；`m19-fpga-005` 合入后脚本会自动改用仓库内轮询固件。③ QEMU monitor `xp` 输出带 `\r`，比较前须 `tr -d '\r'`。
**遗留问题**：无（实现/门控/两路注入均完成）；证据脚本对 `m19-fpga-005` 未合入态依赖上述快照。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `dadao_tiny_release_handshake` 与两处调用：写序 payload（调用点已在装载之后）→`VERSION`→低半→高半，与 §6.2.1 一致；PA 用 `prof->ram_base` + Tiny 偏移，monitor 读回证明落点正确；`address_space_write` 三个失败分支均 `error_report`+`exit(1)`，无静默成功；仅 `bootrom_required`（Tiny）分支调用，Vast/K0 未触；`cpu.h` 旧 `0x0020` 已订正并新增 magic 常量。发现并修 3 项：① readback 断言初版未去 `\r` 导致三条假 FAIL（加 `tr -d '\r'`）；② 完成区写了具体 `.work/**` 路径，`check-knowledge-refs` 判红（改为“运行期证据目录内的 `run.sh`”）；③ 补 K0 `--only main` 新旧 36 passed/0 failed 对比。复验 42/42 绿、`EXIT=0`。

### 第 1 轮 reviewer 验收（2026-12-03）

**重跑（全部由我执行，非采信完成区）**：
- 任务 worktree cwd `bash 运行期证据目录内的 run.sh` ⇒ `summary: PASS=42 FAIL=0`、`EXIT=0`；42 条 `[PASS]` 与完成区逐条一致（注入 md5 亦相同）。
- 主工作树 cwd 同一脚本 ⇒ `run.sh: refusing to run in the main worktree (/mnt/tao/DADAO-v5)`、`EXIT=2`（§5a' 两态）。
- reviewer 独立注入（engineer 两路之外）：私有树 `dadao_wr_be64(word, 1)`→`(word, 2)`，md5 `1b6c17de…`→`2a5e8106…` ⇒ `[FAIL] tiny_green_rc actual=1`、签名 `224→0`、readback `+0x0000 actual=0x0000000000000002`、`summary: PASS=33 FAIL=9`、`EXIT=1`；`cp`+md5 还原（`1b6c17de843c905cd2d2a6af7cf862b4` 相等、私有树 clean、备份同值）后重跑 ⇒ `PASS=42 FAIL=0`、`EXIT=0`。
- 门控我直跑 rc=0：`check-patch-tree`（`qemu: 70 patch(es)`、`12 patch set(s), 475 patches OK`）、`--source-state qemu`（`HEAD=32a3d196bcd9 count=1 clean=True`）、`check-component-changelog`（`11 文件 × 4 断言` PASS）、`check-index-blobs`（`362 new-file patch(es) OK`）、`check-knowledge-refs`（本记录写入后重跑，rc=0）。

**约束核验**：① 两处 `dadao_tiny_release_handshake(prof)` 分别在 bootrom-image 与 `-bios` 两个 Tiny 成功分支 `return;` 前；写序 `VERSION@+0x0000(8B=1)`→低半 `+0x104`→高半 `+0x100`，与 spec §6.2.1「payload→VERSION→低半→高半」一致；三处 `address_space_write` 失败均 `error_report`+`exit(1)`，无静默继续。② `cpu.h`：`DADAO_TINY_MAILBOX_OFF 0x0020→0x0100`、新增 `DADAO_TINY_MAILBOX_MAGIC 0xDADA00000000ADADULL`；`components/qemu/patches` 内已无 0x20 mailbox。③ 不回退：Vast `arch-umon-001` 新旧 `(rc,signature_count,signature_applicable,verdict)=(0,0,False,'PASS')` 逐项相同且两二进制 md5 不同；K0 `--only main` 新旧均 `36 passed, 0 failed`。④ 固件口径：证据快照 `firmware/cfx_power_tiny_poll.S` md5 `99059ce8431b8a8a42d639750f3bb953` = `m19-fpga-005` 工作树 `tests/ee-tiny/cfx_power_tiny.S`，master 同文件 `power_wait` 0 命中 ⇒说法与证据一致；脚本按 `grep -q power_wait tests/ee-tiny/…` **动态**选源（仓库有轮询即改用仓库固件，否则用快照，两者皆无则 rc=2），非硬编码过期路径。⑤ `git diff master...HEAD` 仅 4 文件（任务书、changelog、2 个 qemu 补丁），未动 spec/契约、无版本号升级；完成区 5 行 ≤30。

**Finding（文档级，不阻断）**：`components/qemu/README.md` 仍写「`MAILBOX`@0x0020」「QEMU 不实现放核握手」，本任务后已过期；另 `tests/arch/common/sram.py` 模块 docstring 亦留旧 `0x0020 MAILBOX`（既有遗留）。请 architect 收尾订正。

**判决：Accepted**（验收命令块在我重跑下全绿，硬约束无违反；注入→FAIL→还原→回绿均真实）。
