-- Spec/Sort.lean
namespace Spec

def ins (x : Nat) : List Nat → List Nat
  | []      => [x]
  | y :: ys => if x ≤ y then x :: y :: ys else y :: ins x ys

def isort : List Nat → List Nat
  | []      => []
  | x :: xs => ins x (isort xs)

/-- The contract: the output is ordered and
    is a rearrangement of the input. -/
def SortSpec (sort : List Nat → List Nat) : Prop :=
  ∀ xs, (sort xs).Pairwise (· ≤ ·) ∧ (sort xs).Perm xs

end Spec
