# m20-linux-008: 内核 wedge 组（die 0x82 / 页故障风暴 / cause 0x100）

**模块**：linux
**项目里程碑**：M20
**依赖**：无（本册为「llvm-ts night 复核」的前置：内核 wedge 修复后重跑 night 档才能作绿色基线）
**可并行分片**：否（linux 组件单写者；三例共享异常/页故障路径）
**预估**：2–3 天
**档位**：大改（复核 ≤60 min）
**状态**：待开始
**执行环境**：本地（私有 linux 源树 + `run_llvm_ts_system.py` 复现）

## 背景

qemu-system 上 llvm-test-suite 计算型用例偶发内核终止/卡死，三种签名同属内核异常/页故障路径：`die mode=2 code=0x82`、用户页故障风暴、`cause 0x100` supv 通道裁决缺口。三者均为偶发（retry 可回绿），非用例不适用。

## 范围（逐个失败例）

1. `ISS-m20-110`【P1】`die mode=2 code=0x82` 偶发：console 打 `dadao: die mode=2 code=0x82` 后 hart 停住（QEMU rc=192 或维持不死），同例换一次启动可复跑通过；命中 `MultiSource/Benchmarks/BitBench/drop3`、`Fhourstones-3.1`、`Applications/lemon`。现码证据：`components/linux/patches/arch/dadao/kernel/**` die 路径 + `tests/ee-system/system_lib.py` 的 `kernel_die` 分支（宿主已按 die 行杀并重试一次）。
2. `ISS-m20-111`【P1】用户页故障风暴卡死内核：console 连续数千条 `K3 pf: … cause=PTWFAULT … result=fill-zero|replace-zero` 后不再有 `SYS ALIVE`，宿主 watchdog 杀 QEMU 组；命中 `VersaBench/dbms`（n=4559）、`MiBench/consumer-typeset`（n=4213）、`Shootout/lists`（K4 umon->smon cause=0x8000）。三者 qemu-user 基线均 pass（0.5–17 s）。
3. `ISS-m20-112` `mandel-2` cause 0x100 wedge：console 打 `K4 umon->smon: cause 0x100 is not a page-table cause; the supv channel has no verdict for it` 后停住；同例另一轮完整 PASS。现码证据：`components/linux/patches/arch/dadao/kernel/**` supv 通道裁决路径。

## 验收

1. `ISS-m20-110`：复现 `die mode=2 code=0x82` 的触发路径（mode=2 = supv）并定位根因；修复后 drop3/Fhourstones/lemon 多轮启动不再 die（贴真实 rc 与轮数）。
2. `ISS-m20-111`：定位用户页故障回填/COW 在 `vma≈0xaaaaab0000` 区间的自旋；修复后 dbms/consumer-typeset/lists 在 qemu-system 上完成（`SYS ALIVE` 心跳不中断、签名 PASS）。
3. `ISS-m20-112`：补 `cause=0x100` 的 supv 通道裁决；mandel-2 多轮不再 wedge。
4. 三例均给「注入 → 红 → `cp`+md5 还原 → 回绿」真实证据；偶发例用「多轮复现 + 修复后多轮 0 复现」支撑（禁单次通过即判修好）。
5. **回归**：`make check-linux-k6` rc=0；`m20-testcases-040` 的 night 档至少对 drop3/Fhourstones/dbms 等命中例复跑不 die（本册只做内核侧修复，night 全量复核由主会话另排，本册完成区记「night 复核前置已就绪」）。
6. 范围对账：改动仅限 `components/linux/patches/arch/dadao/kernel/**` 与本任务书；合入时 `replay_source.sh linux` → 重建 → `install-host`。

## 约束

独立 worktree（分支 `m20-linux-008`）；不提交 git；不改 `spec/`/契约/其它引擎；还原 `cp`+md5；完成区 ≤30 行、无运行期路径；证据脚本 = 运行期证据目录内固定名 `run.sh`；新 issue 用预留号段 `ISS-m20-113`–`119`；`JOBS` 按本机核数 × 3/4；长跑前报预计耗时。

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
