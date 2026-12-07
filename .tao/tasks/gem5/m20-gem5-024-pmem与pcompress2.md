# m20-gem5-024: gem5 FS timing+D-cache 与 cfx_pmem DMA 不一致 / pcompress2 CFX11

**模块**：gem5
**项目里程碑**：M20
**依赖**：`m20-testcases-065`
**可并行分片**：是（与 022/023 文件不同）
**预估**：4–6 h
**档位**：大改
**状态**：已验证
**执行环境**：本地

## 背景（065 判定）

1. **pmem + caches**：同一 ELF 在 `timing+no-caches` 与 `atomic+caches` 均 PASS，仅 `timing+caches` 全 0 ⇒ gem5 FS 的 D-cache 与 `cfx_pmem` DMA 路径不一致（3 例）。
2. **pcompress2**：同一 ELF qemu 正常（82292 B），gem5 取到 CFX11/RASUF（exit 139）；机制「RA 环欠载」未定位（1 例）。

## 范围

1. pmem：查 gem5 `cfx_pmem` 的 DMA/一致性处理与 D-cache 的交互（`timing` 下是否绕 cache 或未失效），修到与 atomic/no-caches 一致；
2. pcompress2：先定位 CFX11（0x8B）触发点（`+verbose` 或 trace），再判断是 gem5 CPU 模型缺陷还是用例依赖未实现特性；
3. 两者都要给「qemu 同 ELF 对照」证据。

## 验收

- 3 个 pmem 例在 `timing+caches` 下 PASS（与 atomic 一致）；
- pcompress2：PASS，或给出明确的能力缺口结论（含 trace 证据）供 architect 标 not-applicable；
- 证据 `run.sh` 正例 PASS + 注入 FAIL。

## 约束

不改 `spec/`、契约；日志 `<任务ID>-<purpose>.log`；不提交 git。

## 完成区

**测试结果**：证据脚本 20/20 检查 PASS（正例 PASS → 注入 FAIL → 还原回绿）。`arch-pmem-001`(48)/`002`(10, smon+umon)/`003`(26) 在 gem5 `timing+caches` 全 PASS；同 ELF 的 qemu 对照 4 次全 PASS；`atomic+caches` 4 次全 PASS、`timing+cache-model=off` 的 `001` PASS（四配置一致）。回归 `arch-cache-001`/`arch-hart-001`/`arch-power-001`/`arch-time-001`（`timing+caches`）全 PASS。pcompress2：gem5 SE 仍 exit 139（见遗留）。
**修改文件**：`components/gem5/patches/src/arch/dadao/semihosting.hh.patch`（1 份补丁，`series` 110 不变）、`components/gem5/changelog.md`、本任务书。未动 `spec/`/契约。证据与 `run.sh` 在运行期证据目录内。
**验收结果**：`run.sh: PASS (20 checks)`；`CHECK PASS: run1/run2 gem5+qemu ...`、`CHECK FAIL: injected tree makes at least one pmem case FAIL`（注入后 4 个 pmem 运行 rc=1 FAIL）、`CHECK PASS: restore md5`；`check-patch-tree` rc=1：gem5 仅 ⑥/⑨ 两条（共享源树尚未由 merge 动作更新），另 18 条为 chipyard 共享树漂移（本次未触及 chipyard），补丁集在 base 上 `git apply` 110/110、`semihosting.hh` 与私有树逐字节一致。
**新发现/坑**：① FS semihosting 用 `system->physProxy` 读，`--caches` 时看不到 D-cache 脏行 ⇒ 测试签名/`SYS_WRITE` 读到旧内存（pmem 全 0 的真因）；② `cfx_pmem` SRAM 在 timing FS 的 CPU 访存本就经 `inst.cc::functionalFsAccess()` 走 `physProxy`（与 DMA 同路径），DMA 一致性无需改动，软件 `clean`/`invalidate` 语义保留；③ pcompress2 的 “CFX11” 是驱动把 `128+11` 误映射成故障码：真因是 `stat` 旧布局 `st_size=4096<<32` ⇒ `unsigned filesize=0` ⇒ `.compr` 6 B ⇒ `derle+orgpos` 越界；④ 注入/还原只改私有树 `semihosting.hh` + 两次增量重建，未动共享树。
**遗留问题**：pcompress2 待 `m20-gem5-022` 的 `struct stat` 修复后复跑（本次已给 trace/stat 探针/fseek 往返 PASS 证据，判为上游缺陷而非能力缺口）；`check-patch-tree` ⑥/⑨ 待合并动作更新共享源树后重跑；全量 82 KB 的 fseek 诊断已在 gem5 SE 上 exit 0、stdout 82292 B 与参考 sha256 相同（约 19 min；正式复跑 `--gem5-timeout` 须 ≥3600），待 `m20-gem5-022` 修 `stat` 后用正式 oracle 复跑。

## 审阅记录

### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| 最初把 “DMA/D-cache 不一致” 当作根因，加了 `node_tlb` 的 SRAM `UNCACHEABLE`；注入去掉它后 pmem 仍 PASS，证明 timing FS 的 SRAM 访存已是功能旁路，该改动非必要 | ✅已修 | 从私有树撤回 `node_tlb.cc` 改动并重导出补丁，只保留 `semihosting.hh` 1 份 | 注入 `semihosting.hh`（而非 node_tlb）后 4 个 pmem 运行全 FAIL；还原后全 PASS（run.sh 20 checks） |
| `setFlags` 语义核对 | ✅已确认 | 无（最终未使用 flag 改动） | `src/mem/request.hh` 注释：`setFlags()` 为 OR 入 |
| 单 hart 假设（`portProxy` 用首个 `tc` 的 data port） | ✅已确认 | 注释说明 FS 单 hart；SE 路径不变 | `timing+cache-model=off` 与 qemu 对照均 PASS |
| pcompress2 是否 CPU 模型缺陷 | ✅已确认 | 无代码 | 同一源码用 `fseek/ftell` 绕开 `stat` 后在 gem5 SE 上 2000 B 往返 md5 相同；`stat` 探针 qemu 82292 / gem5 4096<<32 |

### 第 1 轮 reviewer 验收

**重跑（本 reviewer 亲跑的真实输出/退出码）**
1. 任务 worktree 内跑「运行期证据目录内的 `run.sh`」→ `run.sh: PASS (20 checks)`，`rc=0`（20 PASS / 0 FAIL）；主工作树跑同一脚本 → `run.sh: refusing to run in the main worktree (<repo 根>)`，`rc=2`。
2. 独立注入（改 FS 分支 `return *proxy;` → `return system->physProxy;`，md5 `6726d024…` → `becc79b0…`，重建 `rc=0`）后重跑同一脚本 → `run.sh: FAIL (20 checks, 8 unexpected)`，`rc=1`；8 条 CHECK FAIL 全为 run1/run2 的 gem5 pmem 4 例（actual=1），失败现场 48 槽 signature 全 `0x0`（陈旧内存）；`cp`+md5 还原 `6726d024…`、重建 `rc=0` 后重跑 → `run.sh: PASS (20 checks)`，`rc=0`。
3. 四配置/回归矩阵 12/12 `rc=0`：`atomic+caches` pmem 4 例、`timing+cache-model=off` pmem 4 例、`timing+caches` 回归 `arch-cache-001`/`arch-hart-001`/`arch-power-001`/`arch-time-001` 4 例（`timing+caches` pmem 4 例 + qemu 对照 4 例由第 1 项 20 checks 覆盖）。
4. `python3 tools/infra/check_patch_tree.py`（任务 worktree）→ `rc=1`、`24 problem(s)`；`make check-patch-tree`（主树 master）→ `rc=0`、`12 patch set(s), 486 patches OK`。
5. `sha256sum`：`pcompress2-fseek-full.stdout` 与 `tests/tset/llvm-ts/refs/MultiSource_Benchmarks_FreeBench_pcompress2.ref.stdout` 同为 `97392e62…`、均 82292 B；2000 B 往返 md5 `f356f1be…` == 输入 md5。

**代码事实（逐条核）**
- `cfx_pmem` 基址 `0x83FF_0000_0000` 不在 node RAM `0..0x4000_0000` ⇒ timing FS 的 CPU 访存走 `inst.cc::functionalFsAccess()` 的 `physProxy`；DMA（`nodeDmaComplete`）同走 `physProxy` ⇒ 二者同路径，DMA 一致性无需改（完成区②成立）。
- 修前 FS semihosting 读 `return system->physProxy`，而 `System::physProxy` 绑 `_systemPort` → `membus.cpu_side_ports`（`configs/dadao/fs.py:455`），在 L1 之外 ⇒ 读不到脏行（完成区①成立）。
- `args.caches` 才置 `isa.cfx_dtags`（`fs.py:511`）⇒ `cfxDtags() != nullptr` ⟺ `cache-model=on`；patch diff（HEAD→工作树）仅 3 个 include + FS 分支展开，`off` 回落 `return system->physProxy;` 与 SE 的 `TranslatingPortProxy` 段逐字节不变；patch 新文件体 283 行与私有树 `semihosting.hh` 逐字节相同。

**特别判断（caches 场景性能/一致性）**：`PortProxy(RequestPort&)` 走 `port.sendFunctional()`（`src/mem/port_proxy.cc`），是功能访问——不进时序队列、不计延迟、不改 wuming 计费；经 L1 tag 查询命中即返回脏行、miss 直穿不 allocate、无状态副作用。写侧同由 `physProxy` 改走 data port，反而消除「physProxy 写内存被后续脏行回写覆盖」的隐患；同款先例已有 `node_tlb.cc readPte/writePteOr`、`inst.cc functionalFsAccess`；`fs.py` 只建单个 `system.cpu`，单 hart 假设由配置保证。**判定：无性能回归、无一致性回归。**

**约束核验**：任务 worktree `git status -uall` = 3 文件，与完成区「修改文件」逐项一致；无 `spec/`/`.tao/contracts/`/版本号；分支无新提交（HEAD 仍 `1f4522ae5`）；`series` 未改（`gem5: 110 patch(es)`）；私有树复原后 `git status` 干净、md5 `6726d024…`；证据目录 `run-sh.log` md5 `a44b38ba…` 未被改写；主工作树本 reviewer 0 行（仅另一会话 `M .tao/knowledge/discussing.md`）；未用 `pkill -f`。

**findings（非阻断，交 architect 收尾改）**
- F1 归因措辞：18 条 chipyard **不是「共享树漂移」**——主树 master `rc=0/486 OK`，共享 chipyard 树与 master 一致；真因是**任务分支基线落后 master**（缺 `d1047d512` 21:26:50 改的 9 个 chipyard 补丁）。同理 gem5 现为 6 条（`40adb3850` 21:42:29 合入 023 改了 `se.py.patch`/`timing.cc.patch`），总数 20→24。合并或按 master 重建基线后自动消失、共享树无需修；061 已入 master 不受影响，022 同基线会看到同样 24 条。
- F2 回归 4 例与四配置的原始日志只在临时目录，未落运行期证据目录（本 reviewer 已独立复跑 12/12 PASS）。
- F3 证据 README 把 `uncompress+1084` 记作 fault point，但该行是 `rd2rb`（trace 中最后一条访存为 +1080 `ld.ut`），措辞宜改「trace 尾部停在 +1084」。

**判决：Accepted**
