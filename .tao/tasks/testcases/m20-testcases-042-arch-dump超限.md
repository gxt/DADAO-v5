# m20-testcases-042: arch -d cpu dump 超 128 MiB 上限（umon-012/013 + power）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同族，共用 `runlimit.py` dump 上限与 power/umon 载体窗口）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

arch 载体 `-d cpu` 日志体积超过 `runlimit.py` 的 128 MiB 上限被 `RC_DUMP_CAPPED` 截断，签名 0 槽、无法完成比对。power 与 umon 是同族（150 条目已明确 power 两条归 061，本册合并处理）。

## 范围（逐个失败例）

1. `ISS-m20-150` `arch-umon-012/013`：`-d cpu` dump 134,427,067~135,266,304 B > 134,217,728 B（128 MiB），qemu 与 gem5 atomic/timing 均复现，签名 0 槽。现码证据：`tests/arch/common/runlimit.py` `DEFAULT_MAX_DUMP=128<<20` 超限即 `RC_DUMP_CAPPED`。
2. `ISS-m20-061` power qemu 腿：dump 134,916,594 B > 128 MiB。现码证据：`tests/arch/power/power_vast.py:708` 已用 `-dfilter 0x…+body_len` 限定窗口仍超限。

## 验收

1. 定位 dump 超限根因（power 腿 body/ROM 为何产生 ~135 MB `-d cpu` 日志：dfilter 窗口失效/指令数爆炸），并收窄窗口或修正 dfilter，使 `arch-umon-012/013` 与 `arch-power-001/002` 在 qemu（与 gem5 对应腿）上正常产出签名并 PASS。
2. dump 体积现场派生：证据脚本实测 dump 字节数 < 上限并打印（禁写死「已收窄」结论）。
3. 不依赖「调高上限」掩盖：若仅提高 `DEFAULT_MAX_DUMP` 而不查根因，须说明为何该根因可接受（经用户认可）——默认**不收窄上限**，优先收窄窗口。
4. 注入：还原旧 dfilter/窗口 ⇒ dump 超限、该例红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
5. 范围对账：改动仅限 `tests/arch/common/runlimit.py`、`tests/arch/power/**`、`tests/arch/umon/**`（如需）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-042`）；不提交 git；不改 `spec/`/契约/引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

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
