# m20-linux-004: Linux Vast RAM 2 GiB → 1 GiB（ram_size / boot info / 设备树 / 启动契约 / K6-kselftest）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-spec-003`（Vast 几何 1 GiB + `contract-linux-boot`/`linux-boot.yaml` 几何已随 spec 改 1 GiB）
**可并行分片**：否（同改 `arch/dadao` 内核 patch + 启动契约/镜像布局，单组件单写者）
**预估**：4–8 h
**档位**：中改（内核几何 + 契约一致性，复核 ≤40 min）
**状态**：已验证
**执行环境**：本地（私有源树 `private_source.sh linux` + 私有安装根 + 对应门控）

## 背景

Vast PA RAM 由 2 GiB 降为 1 GiB（`m20-spec-003`）。Linux 侧需同步：`arch/dadao` 的 `ram_size`/boot info/设备树（`/proc/iomem`、`memory` 节点、initramfs 落点）仍按 2 GiB 生成。`contract-linux-boot.md`/`linux-boot.yaml` 的几何已由 spec 侧改 1 GiB，本件负责内核代码 + `check-linux-boot-contract` 与 K6/kselftest 镜像布局的一致性复核。

## 范围（据实盘点，凡写 Vast 2 GiB 几何处）

- `components/linux/patches/arch/dadao/` 内 `ram_size`/boot info/设备树/initramfs 落点（`kernel/setup.c.patch`、`mm/init.c.patch`、`include/asm/setup.h.patch` 等，现场 grep 派生，不写死）。
- 启动契约一致性：`check-linux-boot-contract`、`check-config-pins` 的期望几何与 1 GiB 对齐；`contract-linux-boot`/`linux-boot.yaml` 若仍有未改的 Vast 2 GiB 残留（spec 侧遗漏）则本件收口。
- K6/kselftest 镜像布局（若按 2 GiB 铺开，迁 1 GiB 内）。

## 接口规范

- `ram_size` = `0x4000_0000`（1 GiB），三处声明（内核 boot info、设备树 `memory` 节点、启动契约）**一致**；`/proc/iomem` 反映 1 GiB。
- initramfs 落点仍在 1 GiB 内、不越界。

## 验收标准

1. `ram_size` 三处声明一致 = 1 GiB（现场 grep + 对照，禁写死）。
2. 门控 rc=0：`check-linux-boot-contract`、`check-config-pins`（及 `check-component-changelog`）。
3. Vast 上内核启动 + `mm-pfnmap`/`proc-iomem` 相关用例按新 1 GiB 复核（贴 rc）。
4. **注入**（可达 FAIL + 还原回绿）：`ram_size` 回 `0x8000_0000` ⇒ 契约/用例红；`cp` + md5 还原 ⇒ 回绿。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-linux-004`）；不提交 git；只动 `components/linux/**`（+ 若 spec 侧遗漏的契约几何收口，改前报备）；不改 spec 正文/RTL/引擎/qemu/gem5；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **契约几何归属**：`contract-linux-boot`/`linux-boot.yaml` 的 Vast 几何由 `m20-spec-003` 负责；本件只做内核侧 + 一致性复核。若发现 spec 侧遗漏的非几何语义（设备树字段、启动协议），**不顺手改**，登记由用户裁决。

## 完成区

**测试结果**：运行期证据目录内 `run.sh` → **30/30 PASS，rc=0**。`check-linux-boot-contract`、`check-config-pins`、`check-component-changelog`、`check-patch-tree`（私有树，106 patch 应用）均 rc=0；私有树内核构建 rc=0；QEMU `kaiwu-vast` 启动 1 GiB boot info：`K1 bootinfo/ptw ram_size=0x40000000`、`superpages=2`、`l1_index=4096..4097`、`/proc/iomem` = `00000000-3fffffff : System RAM`、zone Normal = `0-0x3fffffff`、`Total pages=16384`；K5P A5：`reserve 0x20000000-0x40000000`、`a5_alloc_bytes=0x20000000`。
**修改文件**：`components/linux/patches/arch/dadao/include/asm/vmalloc.h.patch`、`.../kernel/setup.c.patch`、`components/linux/changelog.md`、`tools/linux/config_pins.py`、`tests/unit/linux/{k5_pagesz_probe.py,check_k1.py,semihost_readc_probe.S}`、本任务书。
**验收结果**：注入内核 `dadao_ram_size = 0x80000000` ⇒ 4 项红（`ptw ram_size`、`superpages`、`l1_index`、zone），`git diff` 非空；`cp`+md5 还原（`5c6f48d9…`/`c39e9ce9…`）重建 ⇒ 30/30 回绿。
**新发现/坑**：① 1 GiB 下 K5P 的 512 MiB 整块预留原算法必败（`end-ram_size/8` 起点对齐到 0，撞内核镜像）；改为「从 RAM 顶取最高 512 MiB 对齐块、在 `mm_core_init()` 的 vmemmap 分配前 `memblock_reserve()`」，1 GiB 实测通过。② VMALLOC_START 原为 2 TiB+2 GiB，RAM 降 1 GiB 后留 1 GiB 空洞，改 2 TiB+1 GiB（直映射区上界）。③ 本端口**无设备树**（契约 §6 明确不定义 DTB），故无 `/memory` 节点；`/proc/iomem` 直接取 boot info 窗口。④ `check-interface` 与 K 系门控的 `k0.build_firmware` 在 master 即红：`tests/ee-vast/runtime.yaml` 的 `sp=0x7fff0000` 落在 1 GiB 外（`m20-testcases-028`）；QEMU master 的 boot-info 生产者仍写 `0x80000000`（`m20-qemu-004`）。
**遗留问题**：① 证据脚本用运行期 hmon 副本把 QEMU master 写的 boot info `ram_size` 改写为契约值、并以 `m20-qemu-004` 私有 QEMU 的 `info mtree`（`dadao-ram = 0x0-0x3fffffff`）证明 1 GiB 机器几何；待 qemu-004 + testcases-028/029 合入后，`check-linux-k0/k1/k2/k5/k6` 与 `check-interface` 可直接复跑。② 未新增待裁定语义。

## 审阅记录

#### 第 1 轮 engineer 自审

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 VMALLOC_START 仍按 2 GiB 直映射预留 1 GiB 空洞 | ✅已修 | `vmalloc.h.patch`：`0x2008_0000_000`→`0x2004_0000_000`，注释同步 1 GiB/1 TiB-1 GiB | K6/K5P 启动无 vfree 风暴；`run.sh` 启动 rc=0 |
| F2 1 GiB 下 K5P 的 512 MiB 预留搜索永不命中 | ✅已修 | `setup.c.patch`：改从 RAM 顶取最高 size 对齐块，在 vmemmap 分配前 reserve；移除 `ram_size/8` 下界 | K5P `reserve 0x20000000-0x40000000`、`a5_alloc_bytes=0x20000000` |
| F3 2 GiB 文档注释残留（setup/config_pins/k5p/check_k1/readc） | ✅已修 | 六处注释按 1 GiB 事实改写；`grep 0x8000_0000` 在 linux 补丁 0 命中 | `run.sh` 静态断言 + 全仓 grep |
| F4 `check-interface` 基线红 | ⏸延后 | 非本件：`tests/ee-vast/runtime.yaml`（m20-testcases-029）、QEMU 宏（m20-qemu-004） | `run.sh` 以 `[DEP] KNOWN-RED` 记录，错误行与基线逐字相同 |
| F5 无设备树 `memory` 节点是否漏改 | ❌不修 | 契约 §6/`check-linux-boot-contract` 明确「不定义 DTB」；内核无 DTB 消费点 | `run.sh` 断言补丁集 `memory@` 0 命中 |

#### 第 1 轮 reviewer 验收

**重跑**（仓库根执行运行期证据目录内的 `run.sh`，共 3 次）
- 第 1 次：`SUMMARY: 30/30 checks passed, failures=0`，rc=0（1m29s）。门控实测 rc=0：`check-linux-boot-contract`（PASS，失败项 0）、`check-config-pins`（109 项全过）、`check-component-changelog`（44 项全过）、私有 `check-patch-tree`（`linux: 106 patch(es)`、`12 patch set(s), 466 patches OK`）。`check-interface` rc=2 → `[DEP] KNOWN-RED`，真实错误行 `ProfileError: profile 'vast': sp 0x7fff0000 outside RAM [0x0, 0x3fffffff]`（源自 `tests/ee-vast/runtime.yaml`，该文件与 `contracts/machine.yaml` 均不在本件改动、== HEAD ⇒ 与本件无关）。
- **独立注入**（reviewer 自做，非脚本内建）：`cp`+md5 备份私有源树 `setup.c`（`c39e9ce9…`）→ 改 `dadao_ram_size = 0x80000000UL` → 重跑同一 `run.sh` → **EXIT=1，21/30，9 FAIL**：`kernel RAM size is the boot-info field`、`hardcoded RAM-size literal`、`check-patch-tree`（源/补丁漂移 ⑥⑦）、`boot kaiwu-vast`、`/proc/iomem`、`zone`、`K5P reserve`、`restore returns … green` → `cp` 还原 + `md5sum -c` OK → 第 3 次重跑 → **30/30，rc=0**。
- 脚本内建注入（我复跑）：4 红 `ptw ram_size 0x80000000` / `superpages 4` / `l1_index 4096..4099` / `zone 0-0x7fffffff` → `cp`+md5 还原（`5c6f48d9…`/`c39e9ce9…`，与完成区所写一致）→ 回绿。
- 快照对账：验收前后 `git status --porcelain -uall` 逐行 `diff` 无差异（8 文件），8 个目标文件 md5 前后 `diff` 无差异，无未跟踪残留。

**重点核验**
1. `VMALLOC_START`：自己按 `Kaiwu §1`（`addr[47:42]=0` 内存窗口 ⇒ 42 位 VA `[0,4 TiB)`）、`contracts/linux-boot.yaml` 的 `va_layout` 内核窗 `[2 TiB,3 TiB)`、`contracts/machine.yaml` vast `ram.size=0x4000_0000` 推：直映射 = `PAGE_OFFSET`(2 TiB)+`[0,1 GiB)` ⇒ 上界 `0x20040000000`，与改后值逐位相同；`VMALLOC_END=0x30000000000` 未动、仍为内核窗上界 ⇒ 不与直映射重叠、不留 1 GiB 空洞。✅
2. `setup.c` 预留：`PAGE_SIZE=0x10000`（`CONFIG_PAGE_SIZE_64KB=y`）× `ARCH_FORCE_MAX_ORDER=13` ⇒ `size=0x20000000`。老算法 1 GiB：`limit=0x38000000`，起点 `(0x18000000)&~0x1fffffff = 0` → 落在已 `memblock_reserve` 的内核镜像（`kernel_base` VA `0x20000100000`→PA `0x100000`、`kernel_size=0x571db0`）→ 继续即无符号下溢，永无有效块（2 GiB 同式得 `0x40000000` 命中，故老码只在 2 GiB 可用）——「对齐到 0、永不预留」我按 `end` 独立算过，属实。新算法首候选 `0x20000000-0x40000000`，与镜像区无重叠；调用点在镜像 `memblock_reserve` 之后、`paging_init`/vmemmap 分配之前；实测 `K5P reserve: max-order chunk 0x20000000-0x40000000`、`a5_alloc_bytes=0x20000000`、`buddyinfo` 14 列、order13 空闲 1。✅
3. `ram_size` 单源：全补丁 `dadao_ram_size = ` 仅 `boot_info.ram_size`；`0x40000000/0x80000000` 字面量在 `components/linux/**` 0 命中；`/proc/iomem`、`zone Normal`、`Total pages` 均由 boot info 派生。**单位核对**：`Total pages: 16384` = `0x40000000/0x10000`（64 KiB 页）✅ 正确，262144 是 4 KiB 页口径、本机不适用；`00000000-3fffffff`、`[mem 0x0-0x3fffffff]` 与 1 GiB 自洽。✅
4. 注入：见上——脚本内建 4 红 + reviewer 独立 9 红，均还原回绿。✅
5. 门控：见上 4 项 rc=0；`check-interface` 红仅由 testcases 侧 `sp=0x7fff0000`（2 GiB−64 KiB）与 1 GiB `machine.yaml` 不符引起，本件 8 个改动文件不含该文件。✅
6. 范围：`git diff --name-only` = `components/linux/**`（3）+ 本任务书 + `tools/linux/config_pins.py` + `tests/unit/linux/*`（3，**仅注释/文档行、断言零改动**，我逐行看过 diff）；无 `spec/`、`contracts/`、`components/qemu` 改动；完成区 8 行 ≤30；任务书无任何运行期路径（构建树/源码树/临时目录/家目录/宿主绝对路径）；无「银行」。✅

**findings（记录性，不阻断）**
- F-R1 `run.sh` 的「injection changed the kernel patch (git diff non-empty)」在本工作树恒真（patch 本就未提交），该条不可达 FAIL；两条 `sed` 我干跑各命中 1 处，核心「注入→红→还原→回绿」断言可达 FAIL（独立注入 9 红）。建议改为注入前后 `md5sum` 比对。
- F-R2 `VMALLOC_START` 无直接断言，仅靠启动不炸间接覆盖；可加静态断言 `VMALLOC_START == PAGE_OFFSET + ram_size`。
- F-R3 完成区与 `run.sh` 把 `tests/ee-vast/runtime.yaml` 的 `sp` 归为 `m20-testcases-029`，但 028/029 任务书内无对应字样（只确认属 testcases 侧、本件未改）；措辞请 architect 收尾时收口。

**判决：Accepted** —— 验收命令块在我自己的 3 次重跑下全部通过、独立注入证可达 FAIL 且回绿、硬约束无违反；F-R1~R3 属记录性，按「文档级小错」不阻断。
