# m20-chipyard-005: Vast BootROM hex 与固件同步（重出 64 KiB hex 对齐 028 规范产物）

**模块**：chipyard
**项目里程碑**：M20
**依赖**：`m20-testcases-028`（64 KiB BootROM 固件 + `build_step5_bootrom.py --hex-out` 规范产物，合入后派单）；`m20-chipyard-004`（已合入，64 KiB `bootrom.vast.hex` + RTL 多窗口装载基线）
**可并行分片**：否（同改 `bootrom.vast.hex.patch` + `build.sbt.patch` 解码 + changelog，单组件单写者；且依赖 028 产物，须串行）
**预估**：≤1 h
**档位**：小改（复核 ≤20 min）
**状态**：待开始
**执行环境**：本地（主控机私有树 `tools/infra/private_source.sh chipyard m20-chipyard-005`）

## 背景

`m20-chipyard-004` 已合入的 `components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`（build.sbt 构建期解码为 `bootrom.vast.img`）由该件自带的 `build_vast_rom_64k.py` 生成（Tiny `cfx_hmon_tiny.S` + 只读源 overlay），与 `m20-testcases-028` 的规范产物（`build_step5_bootrom.py --hex-out`，用 `hmon_vast.S`/`smon_vast.S`/`power_vast.S`）有**两处差异**：**power rbsp 立即数**（power 段 `set.rb rb1, SP` 的 SP 值不同）、**smon 链接地址**（smon ELF 链接/载荷源不同）。本件用 028 落定的 canonical 生成器重出 hex，使 chipyard 与 qemu/gem5 三平台 boot 同一份固件字节。

## 范围

1. `components/chipyard/patches/generators/dadao-wuming/src/main/resources/dadao/bootrom/bootrom.vast.hex.patch`：用 `tools/testcases/arch/build_step5_bootrom.py --hex-out` 重出 hex 正文。
2. 该 patch 的 `index <hash>..` 行（new-file blob hash）随新 hex 更新（`check-index-blobs` 校验；`--fix` 或现场重算）。
3. `components/chipyard/changelog.md`：追加/修正一条（BootROM hex 与 028 固件同步）。

## 接口规范

64 KiB BootROM 内部布局（照 028 与 `spec/Kaiwu §6.1`，**实现选择、待裁定**）：`power@0x0000`、`hmon@0x2800`、`smon@0x4420`、索引表 `@0xE000`。`build.sbt.patch` 解码尺寸 `64 * 1024` 不变；hex 稀疏格式（`@<offset>` + 字节行）与 `build_step5_bootrom.py --hex-out` 一致。

## 验收标准

1. 重出的 hex 解码后与 028 的 `bootrom_step5.bin`（`make build-bootrom` 产出）**逐字节一致**（或给出可解释差异并修正到一致，贴 `build_step5_bootrom.py --check-hex` rc）。
2. Vast sim 用重出 hex 重 elaborate（**删 `.classpath_cache/chipyard.jar`** 防假绿）+ 最小 ELF（`e_entry` = mode SRAM `base+0x2000`）跑通，贴 rc + 签名/readback 证据。
3. 门控 rc=0：`check-index-blobs`、私有 `check-patch-tree` chipyard 段 0 problem、`check-component-changelog`。
4. **注入**（可达 FAIL + 还原回绿）：换回旧 hex（`build_vast_rom_64k.py` 产物）⇒ 「hex 解码 vs 028 `bootrom_step5.bin` 逐字节一致」断言红 / sim 探针红；`cp`+md5 还原 ⇒ 回绿（贴三态 md5）。
5. **证据**：运行期证据目录内固定名 `run.sh`（不写运行期路径），逐条断言真实命令 + 退出码，禁转述；每条断言有可达 FAIL。

## 约束

独立 worktree（分支 = `m20-chipyard-005`）；不提交 git；只动 `components/chipyard/**`（上述 3 项）；组件补丁按 `docs/Process-01`（私有树改补丁 → 删源树 → fetch → apply_series → 重建 → `install-host`）；还原一律 `cp`+md5；术语 bank = 寄存器组。

## 待裁定

1. **64 KiB BootROM 内部布局**（power@0/hmon@0x2800/smon@0x4420/表@0xE000）为实现选择、待 `spec/Kaiwu §6.1` 裁定（与 028/004 同源），本件照此重出并登记。
2. **若 `--hex-out` 产物与 028 `bootrom_step5.bin` 仍有差异**（根因在固件侧未收敛，如 power rbsp 立即数 / smon 链接地址），差异归口到 028 修正还是本件就地对齐，需用户裁定，不自行改 028 产物。

## 完成区

**测试结果**：
**修改文件**：
**验收结果**：
**新发现/坑**：
**遗留问题**：

## 审阅记录

#### 第 1 轮 engineer 自审

#### 第 1 轮 reviewer 验收
