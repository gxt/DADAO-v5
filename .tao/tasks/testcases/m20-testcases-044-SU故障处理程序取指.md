# m20-testcases-044: S/U 故障处理程序不可取指（env 统一清源位）

**模块**：testcases
**项目里程碑**：M20
**依赖**：无
**可并行分片**：否（同文件 `tests/arch/common/env-{smon,umon}/env.S`，单写者）
**预估**：3–5 h
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

arch 的 S/U 载体 body 与故障处理程序都住在 `cfx_hmon` SRAM；同步异常进入 smon/umon 后当前 cfx 变 2/0，取指/写签名区/读 hmon cg4 按 cfx_hmon 对应模式行判权 ⇒ 不放开就 `CFXPERM`、失败路径自身死循环。`m20-testcases-034` 已按模式清源位修好 ptw，但 cache/time 等其它 S/U 载体仍有同类隐患。

## 范围（逐个失败例）

1. `ISS-m20-060`：S/U 故障处理程序不可取指的同类隐患——`tests/arch/ptw/ptw_carrier_tlb.py:_mode_prelude` 已修（`hmon_reset & ~src_bits`：smon `src_bits=(1<<0)|(1<<2)`、umon `1<<0`），但 `tests/arch/cache/`、`tests/arch/time/` 等其它 S/U 载体仍沿用旧式。现码证据：`tests/arch/common/env-{smon,umon}/env.S` 未统一清源位/放宽失败处理程序取指与签名区权限。

## 验收

1. 把「清源位/放宽失败处理程序取指与签名区权限」下沉到 `tests/arch/common/env-{smon,umon}/env.S`，使 cache/time（及同族其它 S/U 载体）的 smon+umon 故障处理路径可正常取指、写签名、读 hmon cg4。
2. 受影响 S/U 用例（cache-001..004、time-001/002 等，据现场枚举）在 qemu 上 smon+umon 全 PASS；gem5 atomic 同步核验，chipyard 腿不可跑则写明原因。
3. 注入：还原旧 env.S（不清源位）⇒ 对应 S/U 用例 `CFXPERM`/死循环红；`cp`+md5 还原 ⇒ 回绿（贴真实 rc）。
4. 范围对账：改动仅限 `tests/arch/common/env-{smon,umon}/env.S`（及必要的 per-carrier 调用点）与本任务书。

## 约束

独立 worktree（分支 `m20-testcases-044`）；不提交 git；不改 `spec/`/契约/引擎/RTL；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`。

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
