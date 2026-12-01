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

/-- Parsing is trusted code: reject anything malformed, never guess.
    A token is one or more ASCII digits and fits in a `u64`, the
    engine's domain. (`String.toNat?` alone also accepts `1_0` as 10.) -/
def parseToken (t : String) : Option Nat :=
  if !t.isEmpty && t.all Char.isDigit then
    match t.toNat? with
    | some n => if n < 2 ^ 64 then some n else none
    | none => none
  else none

/-- Tokens are separated by single spaces; no tabs, no CR, no empty tokens. -/
def parseNats (line : String) : Option (List Nat) :=
  if line.isEmpty then some []
  else (line.splitOn " ").mapM parseToken

/-- The whole G3 message: exactly two lines, each ending in `\n`, and
    nothing after them. Missing, truncated or extra data is rejected,
    so a broken pipe can never look like an accepted empty sort. -/
def parseFrame (msg : String) : Option (List Nat × List Nat) :=
  match msg.splitOn "\n" with
  | [inp, out, ""] =>
    match parseNats inp, parseNats out with
    | some i, some o => some (i, o)
    | _, _ => none
  | _ => none

-- Tests of the framing (evaluated; strings do not reduce in the kernel).
#guard parseFrame "3 1 2\n1 2 3\n" == some ([3, 1, 2], [1, 2, 3])
#guard parseFrame "" == none
#guard parseFrame "4 4\n" == none
#guard parseFrame "1\n1\nx\n" == none
#guard parseFrame "1\n1" == none
#guard parseFrame "1_0\n10\n" == none
#guard parseFrame "1 2\r\n1 2\r\n" == none

end Spec
