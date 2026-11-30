-- Spec/StoreMain.lean: the effects shell around Spec.step.
-- Built as `store-model`; the G2 harness (store/tests/diff_model.rs)
-- drives it with MODEL=../.lake/build/bin/store-model.
import Spec.StoreModel
open Spec

partial def loop (stdin : IO.FS.Stream)
    (st : Array Triple) : IO Unit := do
  let line ← stdin.getLine
  if line.isEmpty then return   -- end of input
  let (st', out) := step st (words line)
  IO.println out
  loop stdin st'

def main : IO Unit := do
  loop (← IO.getStdin) #[]
