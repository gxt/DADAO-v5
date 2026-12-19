; An sret function must return with rb16 still holding the hidden return
; pointer; a tail call cannot bypass the restore, so it is demoted.
target triple = "dadao-unknown-elf"

%Big = type { [10 x i64] }

declare void @clobber_sret(ptr)

define void @sret_tail(ptr sret(%Big) %out) {
entry:
  tail call void @clobber_sret(ptr %out)
  ret void
}
