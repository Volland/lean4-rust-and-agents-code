-- verified/RustSpec/Ring.lean (human-owned; Chapter 12)
-- The ring buffer's contract, stated over the generated `store.ring.Ring`.
import Generated.Store

open Aeneas Aeneas.Std

namespace store.ring.Ring

def cap (r : Ring) : Nat := r.buf.val.length

/-- Slots in use, oldest first: the abstraction function to a list. -/
def contents (r : Ring) : List Std.U64 :=
  (List.range r.len.val).map fun i =>
    r.buf.val[(r.head.val + i) % r.cap]!

structure Inv (r : Ring) : Prop where
  cap_pos : 0 < r.cap
  head_lt : r.head.val < r.cap
  len_le  : r.len.val ≤ r.cap
  no_ovf  : 2 * r.cap ≤ Usize.max

end store.ring.Ring
