"""随机差分的「腿」实现（`m21-testcases-010` 起）。

一条腿 = 「同一份随机镜像 → 逐指令 trace」：
`idl.py`（IDL 执行器，语义 golden）、`qemu.py`（QEMU system，DUT；含 IDL↔QEMU
两方差分与 known-diff 登记）、`gem5.py`（gem5 SE，DUT；复用 QEMU 腿的 known-diff
登记与 `m21-gem5-003` 的字段 producer）、`rtl.py`（wuming RTL，DUT；复用
`m21-chipyard-025` 的字段 producer）。
共用的 trace 形状校验与按 `seq` 对齐的比较口径在 `idl.py`（`qemu.py` / `gem5.py`
直接复用，不造第二份）。
"""
