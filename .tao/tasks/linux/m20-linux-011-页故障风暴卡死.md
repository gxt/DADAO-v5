# m20-linux-011: 用户态页故障风暴卡死内核（ISS-m20-111）

**模块**：linux
**项目里程碑**：M20
**依赖**：`m20-linux-008`（110/112 已修）、`m20-linux-012`（模型迁移；本件在其分支之后/合并后开工，linux 单写者）
**追加范围（2026-12-02，046 kselftest 迁移暴露）**：`FUTEX_WAIT`/`timers` 用户态等待 HOST_TIMEOUT（`futex-wait-timeout`、`timers-nanosleep`、`timers-nsleep-lat`），与 111/512 的 wait/wake 路径疑同源；`m20-testcases-046` 保留为 KNOWN-RED 并转本件，先判是否同一唤醒缺陷。不通过把 `suite.yaml expect` 改成 HOST_TIMEOUT 来“修绿”。
**追加范围（2026-12-02，M20 收口）**：并入 `ISS-m20-110`（qemu-system 计算型用例偶发 `dadao: die mode=2 code=0x82`）与 `ISS-m20-112`（mandel-2 偶发 `K4 umon->smon: cause 0x100 is not a page-table cause`）；先判它们与 111 风暴/umon 通道是否同源，再统一修。
**追加范围（2026-12-02）**：`ISS-m20-512` 用户态 `wait4(-1)` 挂死并入本件——固定复现 `sh -c 'true & wait'`；旧/新内核**同样挂**（timeout 124，`K4 umon->smon` + `K3 pf` 风暴），先判“唤醒链失败”与“111 风暴”是同一现场还是两因。
**可并行分片**：否
**预估**：1–2 天
**档位**：中改（复核 ≤40 min）
**状态**：待开始
**执行环境**：本地

## 背景

`ISS-m20-111`（P1）：qemu-system 上用户态页故障风暴（`K3 pf` 连续 `PTWFAULT sub=MISSDGP/NWPERM`）把内核卡死。`m20-linux-008` 已定位但未修：
- guest 时间远慢于墙钟：600 s 仅 **156 条 user tick**、**0 条 `SYS ALIVE`**；
- `-d exec` 尾部是内核 `memcpy` 长拷贝；
- 尚未定位到具体自旋点。

## 目标

1. **定位自旋点**：用 `-d exec`/`-d int` **限窗**（`-D` 控制 dump 大小）抓到进入卡死前的最后 N 条内核/用户记录，确定是「页故障风暴循环」「内核 `memcpy` 无界」还是「信号投递路径重入」。
2. **修根因**：按定位结果修（内核侧），不许靠 watchdog/超时把用例「救活」。
3. **复现用例**：能按固定输入稳定触发（llvm-ts 的 `SingleSource` 某例或 `039` 的 libc-test 例，以及 `sh -c 'true & wait'`），修复后连跑 ≥5 次全绿。
4. 若根因属 PTW/页表语义（引擎侧），只登记待裁、不擅自改 spec。

## 验收

- 复现用例修前稳定红、修后 ×5 全绿（贴 console 与 `cfx_time`/tick 证据）；
- `make check-linux-k0/k2/k5/k6`、`check-suite`、`make check`、`make check-modules` rc=0；
- 注入（回退修复）⇒ 复现红；
- 证据 `run.sh`。

## 约束

独立 worktree（分支 = `m20-linux-011`）；不提交 git；组件补丁走私有源树 + 导出；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；新 issue `ISS-m20-330`–`339`。

## 追加（2026-12-02，来自 m20-testcases-046）

046 在迁移 K5 timer/futex 测试到 kselftest 时命中三条 `HOST_TIMEOUT`，与 `ISS-m20-111`/`ISS-m20-512`（用户态 wait/wake/页故障风暴）同现场，046 不改内核定时器/futex，移交本件：

- 命令（私有树，`SUITE_HOST_TIMEOUT=90`）：
  - `python3 tools/linux/suite/run_suite.py --suite kselftest --only futex-wait-timeout`
  - `python3 tools/linux/suite/run_suite.py --suite kselftest --only timers-nanosleep`
  - `python3 tools/linux/suite/run_suite.py --suite kselftest --only timers-nsleep-lat`
- 结果：三者均 `verdict=HOST_TIMEOUT status=not-finished`，`run_suite` rc=1（`suite.yaml` 基线仍为 PASS）；详见 `triage.yaml` 三行（KERNEL_BUG，issue 指向本件）。
- 现场：
  - futex：`global.waitv_abi` 在 `va=0xaaaaaffff8`/`ip=0x25ccc` 反复 `PTWFAULT MISSDGP fill-zero → NWPERM replace-zero`，无 `SUITE CASE END`。
  - nanosleep/nsleep-lat：TAP `1..12` 后无 `SUITE CASE END`，`clock_nanosleep` 永不唤醒。
- 046 侧另证：`signal-mangle-uc-sigmask` 与 `mm-pfnmap` 同一 suite 镜像 PASS；K5 S/T/P、K2、K6、S2、ra0 全绿，故不是测试架子/入口帧问题。
