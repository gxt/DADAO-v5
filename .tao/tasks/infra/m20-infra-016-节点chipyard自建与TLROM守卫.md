# m20-infra-016: 节点 chipyard 自建能力（JDK）与 TLROM 守卫（ISS-429 A+B）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪基座）、`m20-infra-015`（节点 gem5 重同步，可并行）
**可并行分片**：是（repo 侧 / 逐节点）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：已验证
**执行环境**：主控机 + 7 节点

## 背景（用户 2026-12-01 裁定：A 与 B 都要）

`ISS-429`：节点上的 chipyard 模拟器在固件/hex 变更后不会自动失效，`generated-src/.../TLROM.sv` 仍内嵌旧固件 ⇒ 三平台跑批给**假红**（server207 实测 37/235，chipyard 报点号、qemu/gem5 报 `0xF1`）。现码 `run_inst_tiny.py` 无任何 TLROM/bootrom md5 校验；节点无 JDK。

用户裁定：**A（同步已验证二进制 + 跑批入口 TLROM 守卫）与 B（节点装 JDK、具备自建能力）都要支持。**

## 目标

**A（必做，机械判据）**
1. `tools/infra/sync_node_artifacts.sh` 补齐：chipyard `WumingTinyConfig`/`WumingVastConfig` 两个仿真器 + 其运行库（`libriscv.so`/`libdramsim.so`，见 `ISS-m20-140`），按 md5 同步。
2. **TLROM 守卫**：`run_inst_tiny.py`（及 `run_asm_suite` 若共用入口）启动时解析 `TLROM.sv` 内嵌镜像，断言其 md5 == `bootrom_tiny.bin`（Vast 对应 `bootrom_vast.bin`）；**不等即 rc≠0 并打印两者 md5 与路径**，不得静默继续。
3. 注入：把节点 `TLROM.sv` 换成旧固件（或改 1 字节）⇒ 守卫必须红；同步后回绿。

**B（能力建设，按节点执行）**
4. 给 7 台节点安装 JDK（`ics*` 走内网 apt 镜像；`server207/208/zzx-NF5280` 按各自可用源），验证 `java -version` 与 `javac -version` 可用。
5. **单台验证自建**：在一台非 Vivado 节点（建议 `ics150`）上按 `m19-chipyard-013` 的流程 elab + Verilator 构建 `WumingTinyConfig`，**与主控机预构建二进制做等价性验证**（md5 或 1 例冒烟逐字节），并记录**单台构建耗时**。
6. 文档：`nodes.md` 补「节点 JDK 与 chipyard 自建流程/耗时」；写明「优先用 A 的同步二进制；只有不可用时才走 B 自建」。

## 验收

1. 7 节点 `java -version` 均可用；逐节点记录安装方式与版本。
2. `sync_node_artifacts.sh` 同步后，7 节点的 Tiny/Vast 仿真器与两库 md5 == 主控机；`ISS-m20-140` 的缺口被这条覆盖（在完成区引用）。
3. TLROM 守卫：正常跑 `run_inst_tiny.py` rc=0；注入旧固件 ⇒ rc≠0 且打印 md5 差异；还原回绿。
4. `ics150` 自建产物与主控机等价（md5 或冒烟），记录耗时（≥30 min 必须后台 + PID/日志）。
5. 不改 `components/**`、spec/契约零改动；主控机 `git status` 干净；节点只读主控机产物（B 自建只写节点自己的 `.work`）；日志走 `.work/`，禁 `/tmp`。
6. 清理只按自己的 PID/进程组，**禁 `pkill -f` / `pgrep -f | xargs kill`**。

## 约束

独立 worktree（分支 = `m20-infra-016`）；不提交 git；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue 用 `ISS-m20-200`–`209`。Vivado 三台安装/自建时**只避 chipyard 产物冲突**，不等空闲。

## 完成区

**测试结果**：证据脚本 `run.sh` **104 PASS / 0 FAIL（rc=0）**（18 项守卫自检 + 7 节点 + 主控/ics150 两次注入 + Tiny/Vast 两次自建）。L1 `make -k check` rc=2，仅 2 处红且均外部：① `check-milestones-fresh` 3 条 R1（`m20-infra-017`/`m20-spec-004`/`m20-spec-005` 有 worktree 未入台账——本任务基线台账无这 3 行、master 已补）；② `check-temp-dirs` 报 `/tmp/opencode/qemu-gem5-parity` 陈旧（09:28 由别的会话的 parity 运行创建，本任务未使用）。其余检查全过。

**修改文件**：`tools/infra/sync_node_artifacts.sh`（清单补 Vast 仿真器、两运行库、TLROM 源、两个 canonical 固件；逐节点探测 chipyard env 根；md5 逐件校验）· `tools/testcases/lib/bootrom_guard.py`（新增：解析内嵌镜像 + **按 ROM 有效窗口**比较，三态判定，fail-closed）· `tests/ee-tiny/run_inst_tiny.py`（chipyard 开跑前守卫，不等即 rc=2）· `tools/testcases/lib/chipyard_engine.py`（`evaluate()` 守卫判 FAIL、`bootrom=` 覆盖、窗口外统计只打一次；`run()` 保持原始观测）· `.tao/knowledge/nodes.md`（§11.8）

**验收结果**：
1. JDK 7 台可用：ics150/160/170/180 与 server207/208 装 `openjdk-17-jdk-headless`（ics 走内网镜像），zzx-NF5280 原已装；全部 `java/javac 17.0.21.1`。
2. 同步 7 台 **PASS**：Tiny `cc197a0d…`、Vast `3e80e4b5…`、TLROM `f7b35dd6…`、SparseTLROM `ba69652f…`、两个 bootrom、`libriscv 398cfd3e…`、`libdramsim 3f7960fd…` 与主控机逐件相同（覆盖 `ISS-m20-140`）。
3. 守卫（**按 ROM 有效窗口比较**）：Tiny 窗口 8192 B ⇒ rc=0；Vast 窗口 `0xE048` B、**窗口内真漂移 80 B ⇒ rc=2**，判词打印两侧窗口内 md5 + 窗口外 7105 B 统计；注入（主控临时树 1 字节 / ics150 副本）rc=2、还原 rc=0 且 md5 复原；7 个坏样本（改字节/删元素/改声明/缺声明/两处数组/>64 位/缺 `assign auto_in_d_bits_data`）全部 fail-closed。
4. ics150 自建 Tiny：离线 `sbt assembly` **143 s** + elab **45 s** + Verilator **35 s**；自建 sim 守卫 rc=0；semiout 与主控预构建**逐字节相同**（`ad08a9f5…`）。
5. **可达绿（F1 复验）**：ics150 私有树回灌 canonical Vast hex 后重建 ⇒ 守卫 rc=0、`diff_in_window=0`、窗口外 7105 B 仍作为结构性统计打印。
6. **主控 Vast 守卫 rc=2 是如实信号**（窗口内 80 B 真漂移），不属本件缺陷；本件已在私有树证明窗口内可全等。

**返工记录（F1）**：`rom_window()` 从 `assign auto_in_d_bits_data` 的 `address >/>= …` 与 `</<= …` 解析窗口（无上界 ⇒ 全长；缺该语句 ⇒ `GuardError`）；判定改三态（窗口内不等 ⇒ Fail；仅窗口外 ⇒ 通过 + 统计；不可判定 ⇒ `GuardError`）；`>64 位` 字面量改抛 `GuardError`。复验见验收 3/5 与 `selftest_guard.py` 18/18。

**新发现/坑**：
① **Vast 判据必须按 ROM 窗口（F1）**：`SparseTLROM` 的 `_GEN` 在窗口上界 `0xE048` 之外填稀疏常数 `0x0100044CFF3F054E`，硬件窗口外恒返回 0 ⇒ 整镜像 md5 比较**结构性不可达**（重建也不消失）；现只比 `[0, window)`。
② **Vast 固件确实漂移 80 B（建议 `ISS-m20-200`，P2）**：窗口内 hmon/smon ELF 元数据与 canonical 不同（两 ELF 的 `PT_LOAD` 段逐字节相同 ⇒ 行为等价；窗口外 7105 B 属 ①的结构性填充）；chipyard 树内 checked-in hex 仍旧版 ⇒ 修复需回灌 hex 到组件补丁集并重建（组件改动，超本任务范围）。
③ **无外网节点 sbt 会挂死**：卡在 maven `SYN-SENT`；`COURSIER_MODE=offline` + `-Dsbt.offline=true` 后 143 s 成功，且需把共享树 `.sbt` 拷进私有树。
④ **节点子模块镜像缺 gitlink 提交（建议 `ISS-m20-201`，P3）**：镜像无 testchipip `ca4f585`，`private_source.sh` 只能 checkout 旧提交（tree 差该 1 个 gitlink，其余 632 项相同）；本轮用主控机 checkout 补齐后构建。
⑤ 守卫的格式假设：`'{a, b, …}` 首元素是最高索引（镜像 = 反向遍历 + 每字 8 字节小端）；声明缺失/多处/元素数不符/字面量超 64 位一律 `GuardError`，不猜布局。

**遗留问题**：① 组件补丁回灌 + 主控机 Vast sim 重建（需用户批准组件改动）；② L1 的 3 条外部 R1（rebase 到 master 后应绿）；③ 节点子模块镜像根治同步。ics150 私有树留作证据，合入后可删。

## 审阅记录

### 第 1 轮 engineer 自审

逐行审查 `bootrom_guard.py` / 两处接线 / 同步脚本 / 文档，判决：无未修 finding。

| finding | 处置 | 改了什么 | 复验证据 |
|---------|------|---------|---------|
| F1 `--scan-only` 会被守卫拖入二进制读取（语义回归） | ✅已修 | 守卫条件加 `not args.scan_only` | `run_inst_tiny.py --scan-only --books-root tests/inst` rc=0 |
| F2 `verify()` 未给 bootrom 时仍解析 install 根，导致脱离仓库的副本不可用 | ✅已修 | 仅在 `bootrom is None` 时 `import paths` | 节点上带 `--bootrom` 运行 rc=0 |
| F3 同步脚本 `cp -a $S/.sbt $P/.sbt` 嵌套写错（`$P/.sbt/.sbt`） | ✅已修（手工操作侧） | 用 `.sbt/.` 形式；节点构建前已核实 `boot/scala-2.12.17` 存在 | 143 s assembly 成功 |
| F4 `libatomic.so.1` 先于目标文件同步会使 `md5sum` 跟不上 | ✅已修 | `LIBS` 顺序目标在前、链接在后 | 7 台 `verify: OK` |
| F5 节点镜像缺 testchipip gitlink ⇒ 自建 RTL 不等价 | ✅已修（运行时绕过） | 主控机 checkout rsync 进私有树；tree 差集仅剩该 gitlink | 等价冒烟 semiout md5 相同 |
| F6 sbt 无外网挂死（首跑 15 min 零进展） | ✅已修 | `COURSIER_MODE=offline` + `-Dsbt.offline=true` | 143 s 成功、脚本内断言 `success` |
| F7 nodes.md 写入具体运行期路径 ⇒ `check-knowledge-refs` 红 | ✅已修 | 改为 `<repo>/.work/conda/<env>` 形式 | `make check-knowledge-refs` rc=0 |

### 第 1 轮 reviewer 验收（2026-12-01 11:09，大改档）

**判决：Needs Revision**（阻断 F1；F2/F3/F4 不阻断）。下列每条均为 reviewer 本人执行的真实输出/退出码，非采信完成区。

**重跑记录**
- **解析正确性**：真实 `TLROM.sv` 解析 md5 `4d13ab54…` == `bootrom_tiny.bin`；另用 `bootrom.tiny.hex` **独立解码**交叉验证 0 差异。坏样本 6 例：改 1 字节 ⇒ `69adbb4a…`≠、rc=2；删元素 ⇒ `GuardError:声明 1024 实得 1023`；改声明 ⇒ `1023 vs 1024`；无 `_GEN` ⇒ `实得 0 处`；两处 ⇒ `实得 2 处`；**>64 位字面量 ⇒ `OverflowError`（非 docstring 承诺的 `GuardError`，仍 rc≠0）**。
- **接线**：`run_inst_tiny` 正常 rc=0 + `guard OK` 行；注入 rc=2 且打印两侧 md5+路径；还原 rc=0，真实树 TLROM md5 仍 `f7b35dd6…`。`evaluate` 缺 generated-src ⇒ `FAIL`；`evaluate` Vast ⇒ `FAIL`（`392a88f7…` vs `f70f1552…`）；`run()` 同缺 generated-src ⇒ rc=0 **不拦**；`run()` Vast ⇒ 正常起跑（rc=1 系 ELF 入口不属 Vast 机，非守卫）。
- **ics150 注入（用副本，节点产物未动）**：干净 rc=0 → 注入 rc=2（`eb4349ca…` vs `4d13ab54…`）→ 还原 rc=0；节点真实 TLROM 前后均 `f7b35dd6…`。
- **同步**：清单含 2 sim + `TLROM.sv`/`SparseTLROM.sv` + 两 canonical bootrom + 3 库；抽 `server208`/`zzx-NF5280` ×3 件全 SAME（zzx bootrom 已 `a5d78816…`→`4d13ab54…`）。
- **B**：抽 `ics170`/`zzx` 的 `java`/`javac` 均 17.0.21.1；等价我自跑主控 `ad08a9f5…` == ics150 自建 `ad08a9f5…`（rc 0/0）；耗时原始件 `ELAB=45 VERILATOR=35 TOTAL=80`、`sbt-probe.log` `Total time: 143 s`（与 143+45+35 一致）。
- **`COURSIER_MODE=offline` A/B**（ics150，同一条 assembly）：不带 ⇒ `SYN-SENT` 自 30 s 持续至 90 s 不结束；带 ⇒ 143 s `success`。`nodes.md` 该表述属实。
- **L1**：`gate.lock` 释放后重试 1 次，`make check` rc=2；`make -k check` rc=2，唯一红 = `check-milestones-fresh` 3 条 R1（017/spec-004/spec-005）——我的基线 `7b518e847` 台账无这 3 行、master `3a546d05c` 已补（+5 行）、我方台账改动 0 ⇒ 外部并发，非本任务。

**阻断 F1 —— Vast 判据结构性不可达，处置文案误导（必须改）**
- 窗口内 `[0,0xE048)` 差 **80 B**（hmon/smon ELF 元数据；我另验两 ELF **PT_LOAD 段逐字节相同** ⇒ 行为等价）；窗口外 `[0xE048,65536)` 差 **7105 B**：embedded 全为稀疏填充 `0x0100044CFF3F054E`，canonical 全 0。
- RTL `assign auto_in_d_bits_data = address < …E048 ? _GEN[…] : 64'h0` ⇒ 窗口外硬件恒 0、不可达；elab 输入 `bootrom.vast.img` 窗口外本就是 0，而同一次构建里 SV→sim 已变填充 ⇒ **填充由 RTL/firtool 注入、与固件内容无关，重建不会消失**。
- ⇒ `WumingVastConfig` 全镜像 md5 **永不相等**；完成区/`ISS-m20-200` 的「回灌 hex + 重建两 sim」只能修 80/7185；message「处置：`make verilog`+`make`」对结构性不等是误导。
- **改法（小）**：从 SV 的 `assign auto_in_d_bits_data` 解析有效窗口上界（Tiny 无上界 = 全长，行为不变），只比较 `[0,window)`；message 分「窗口内不等（真漂移，需重建）」/「仅窗口外（结构性，忽略）」；补**可达绿**证据（私有树回灌 Vast hex 后重建、断言窗口内全等；私有树允许，不改 `components/**`）。

**非阻断**：F2 docstring 承诺 `>64 位 ⇒ GuardError` 实为 `OverflowError`；F3 `ISS-m20-200` 文本须按 F1 订正（「差异集中在 ELF 元数据」不实，7105/7185 是窗口外填充；「判红是真实信号」仅窗口内 80 B 成立）；F4 L1 外部红 rebase 后应绿。

**约束核验**：`components/**`、spec/契约 0 改动；`git status -uall` = 5 交付文件 + 任务书（无未声明文件）；未提交（HEAD=基线）；日志落运行期证据目录；清理按 PID（ics150 残留 0）；节点只读主控产物、B 只写节点私有树 —— 全过。

### 第 2 轮 reviewer 验收（2026-12-01 11:45，大改档）

**判决：Accepted**（F1 处置与复验成立，无阻断 finding）。以下均为 reviewer 本人执行的真实输出/退出码。

1. **窗口解析**：真实 SV ⇒ Tiny `(0,8192)`、Vast `(0,57416)=0xE048`。4 个不可判定样本 fail-closed 且文案对得上：缺 `assign` ⇒「找不到 `assign auto_in_d_bits_data`…（不猜）」；上界越界 ⇒「窗口 [0x0,0xffff) 不在镜像长度 8192 内」；上下界矛盾 ⇒「窗口 [0x0,-0x10000) …」；`>64 位` ⇒「第 1 个字面量 … 超过 64 位，布局不认识」（**非** `OverflowError`）。
2. **三态**：①窗口内 1 B 不等 ⇒ `ok=False`，`run_inst_tiny` rc=2（判词含两侧窗口内 md5、与固件不同 1 B、窗口外 0 B）、`evaluate` ⇒ `FAIL`；②仅窗口外 1 B 不等（窗口 4096）⇒ `ok=True`+`note`，`run_inst_tiny` rc=0 **且打印统计**、`evaluate` 首次打印、**第二次调用不再打印**；③不可判定 ⇒ rc=2 / `FAIL`。
3. **可达绿**：ics150 私有树回灌 hex md5 `397f8a12…` == canonical hex；重建 `ELAB_RC=0/BUILD_RC=0`、`ELAB_SECONDS=102 VERILATOR_SECONDS=334 TOTAL=436`、sim `1c556d42…`、两日志 `%Error=0`；守卫 `ok:true / window 57416 / diff_in_window 0 / diff_out_window 7105`。`components/**`、spec/契约改动数 **0**。
4. **主控 Vast 仍 rc=2**：窗口内 80 B 全落 hmon/smon ELF 区，且两 ELF 的 `PT_LOAD` 段逐字节相同（行为等价）⇒ 是真漂移、非判据缺陷；完成区 `ISS-m20-200` 建议已订正为「**窗口内**漂移才需回灌/重建」。
5. **回归**：`selftest_guard.py` **18/18**；`run.sh` **104 PASS / 0 FAIL（rc=0）**（Tiny rc=0、ics150 副本注入 rc=2/还原 rc=0 且真实 TLROM 仍 `f7b35dd6…`、7 台 md5+守卫+JDK 全过、Tiny 自建 semiout `ad08a9f5…`、可达绿 3 项）。
6. **外部红**：L1 `make -k check` rc=2（锁被 `m20-infra-017` 的 `check-full` 占用，**重试 1 次**后跑通），3 处红均与本件无关——`check-milestones-fresh` 3 条 R1 与 `check-private-dirs`（`m20-spec-005` 私有目录）都源于**本分支基线缺 master 已补的 3 份任务书/台账行**（基线 0 → master 1；同命令 `check-milestones-fresh`@master **PASS**）；`check-temp-dirs` 的 `/tmp/opencode/qemu-gem5-parity`（09:28 创建，早于本任务首条命令 09:33）**在 master 同样 rc=2**。

**非阻断**：`note` 文案对 dense ROM 也写「稀疏填充」（仅注入窗口的构造样本会触发，真实 Vast 填充值 `0x0100044cff3f054e` 正确），建议后续按 `SV_NAMES` 区分措辞。

**约束核验**：5 交付文件 + 任务书（无未声明文件）· 未提交（HEAD=基线）· 完成区 24 行、状态 `待验收` · `check-dirs`/`check-knowledge-refs` rc=0 · 节点只读、清理按 PID（ics150 残留 0）—— 全过。
