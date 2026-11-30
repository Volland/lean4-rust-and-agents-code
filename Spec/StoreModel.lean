-- Spec/StoreModel.lean: the executable reference model (Chapter 3).
-- Human-owned. Slow and obvious on purpose.
import Spec.Store

namespace Spec

def render (ts : Array Triple) : String :=
  " ".intercalate (ts.toList.map fun t =>
    s!"{t.s}:{t.p}:{t.o}")

def step (st : Array Triple) :
    List String → Array Triple × String
  | ["add", s, p, o] =>
    match s.toNat?, p.toNat?, o.toNat? with
    | some s, some p, some o => (st.push ⟨s, p, o⟩, "ok")
    | _, _, _ => (st, "error: bad number")
  | ["scan", lo, hi] =>
    match lo.toNat?, hi.toNat? with
    | some lo, some hi =>
      if lo > hi then (st, "error: empty range")
      else (st, render (st.filter (inRange lo hi)))
    | _, _ => (st, "error: bad number")
  | _ => (st, "error: unknown command")

/-- Chapter 3's tokenizer. Lean 4.36 renamed `String.trim`
    to `trimAscii`, which returns a `String.Slice`. -/
def words (line : String) : List String :=
  (line.splitOn " ").map (·.trimAscii.toString)
    |>.filter (· ≠ "")

end Spec
