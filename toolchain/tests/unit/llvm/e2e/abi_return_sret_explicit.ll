;
; Explicit hidden-sret return functions (contract-abi.md, DADAO-21): the
; caller passes the result address in rb16; the callee writes the result
; through it and returns with rb16 still holding that address.  A call in the
; body clobbers rb16, so the callee must save and restore it.
;
%H2 = type { double, double }

define void @clobber_ptr(ptr %q) {
  store i64 77, ptr %q
  ret void
}

define void @sret_h2(ptr sret(%H2) %p, double %x, double %y) {
  %p0 = getelementptr %H2, ptr %p, i32 0, i32 0
  %p1 = getelementptr %H2, ptr %p, i32 0, i32 1
  store double %x, ptr %p0
  store double %y, ptr %p1
  ret void
}

define void @sret_i128(ptr sret(i128) %p, i128 %x) {
  store i128 %x, ptr %p
  ret void
}

define void @sret_clobber(ptr sret(%H2) %p, double %x, double %y, ptr %q) {
  %p0 = getelementptr %H2, ptr %p, i32 0, i32 0
  %p1 = getelementptr %H2, ptr %p, i32 0, i32 1
  store double %x, ptr %p0
  call void @clobber_ptr(ptr %q)
  store double %y, ptr %p1
  ret void
}
