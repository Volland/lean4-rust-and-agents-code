-- verified/RustSpec/Mid.lean (human-owned; Chapters 1 and 12)
-- The Chapter 1 midpoint model on unbounded `Nat`, unchanged.
-- The bridge theorems in RustProofs/Mid.lean relate it to the
-- generated `store.mid`, which works on machine `usize`.
namespace RustSpec

def natMid (lo hi : Nat) : Nat := lo + (hi - lo) / 2

end RustSpec
