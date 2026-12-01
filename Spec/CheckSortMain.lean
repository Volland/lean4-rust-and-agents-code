-- Spec/CheckSortMain.lean  (the executable the G3 gate calls)
-- Reads all of stdin: the input the gate chose, then the engine's
-- output, one line each. Exit code 0 accepts; anything else rejects.
-- Every case that is not a well-formed, correct answer rejects
-- (fails closed): empty or truncated input, extra data, bad tokens.
import Spec.SortCheck
open Spec

def main : IO UInt32 := do
  let msg ← (← IO.getStdin).readToEnd
  match parseFrame msg with
  | some (i, o) =>
    if checkSort i o then
      return 0
    IO.eprintln "G3: sort certificate rejected"
    return 1
  | none =>
    IO.eprintln "G3: malformed input (expected two LF-terminated lines of u64s)"
    return 2
