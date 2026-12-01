-- Spec/CheckSortMain.lean  (the executable the G3 gate calls)
-- Reads two lines on stdin: the input the gate chose, then the
-- engine's output. Exit code 0 accepts, 1 rejects.
import Spec.SortCheck
open Spec

def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let inp ← stdin.getLine
  let out ← stdin.getLine
  match parseNats inp, parseNats out with
  | some i, some o =>
    if checkSort i o then
      return 0
    IO.eprintln "G3: sort certificate rejected"
    return 1
  | _, _ =>
    IO.eprintln "G3: malformed input"
    return 1
