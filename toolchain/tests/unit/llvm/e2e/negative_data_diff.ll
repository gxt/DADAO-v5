; A 4-byte data field holding a negative symbol difference (a - b, a before b)
; is a two's-complement value: the integrated object emitter must accept it and
; write 0xfffffffc, not reject it as an out-of-range unsigned value.
@a = global i32 1, align 4
@b = global i32 2, align 4
@d = global i32 trunc (i64 sub (i64 ptrtoint (ptr @a to i64), i64 ptrtoint (ptr @b to i64)) to i32), align 4
