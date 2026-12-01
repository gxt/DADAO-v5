# m20-infra-016: 节点 chipyard 自建能力（JDK）与 TLROM 守卫（ISS-429 A+B）

**模块**：infra
**项目里程碑**：M20
**依赖**：`m20-infra-013`（节点就绪基座）、`m20-infra-015`（节点 gem5 重同步，可并行）
**可并行分片**：是（repo 侧 / 逐节点）
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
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
