-- Spec/SortMain.lean  (the executable the G2 gate calls)
import Spec.Sort
import Spec.StoreModel

def main : IO Unit := do
  let stdin ← IO.getStdin
  let line ← stdin.getLine
  let toks := Spec.words line
  let xs := toks.map String.toNat!
  IO.println (" ".intercalate ((Spec.isort xs).map toString))
