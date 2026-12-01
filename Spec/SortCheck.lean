-- Spec/SortCheck.lean  (human-owned: the G3 sort-certificate checker, Chapter 10)
import Spec.Sort
import Spec.StoreModel

namespace Spec

/-- Accept `out` as a sort of `inp` only if it meets SortSpec. -/
def checkSort (inp out : List Nat) : Bool :=
  decide (out.Pairwise (· ≤ ·)) && decide (out.Perm inp)

theorem checkSort_sound {inp out : List Nat}
    (h : checkSort inp out = true) :
    out.Pairwise (· ≤ ·) ∧ out.Perm inp := by
  simpa [checkSort] using h

/-- Parsing is trusted code: reject anything malformed, never guess. -/
def parseNats (line : String) : Option (List Nat) :=
  (words line).mapM String.toNat?

end Spec
