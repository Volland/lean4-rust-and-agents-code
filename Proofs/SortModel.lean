-- Proofs/SortModel.lean
import Spec.Sort
open Spec

-- The proof is walked through in Chapter 4.
theorem ins_perm (x : Nat) (l : List Nat) :
    (ins x l).Perm (x :: l) := by
  induction l with
  | nil => exact List.Perm.refl _
  | cons y ys ih =>
    simp only [ins]
    split
    · exact List.Perm.refl _
    · exact (ih.cons y).trans (List.Perm.swap x y ys)

theorem ins_sorted (x : Nat) : ∀ l : List Nat,
    l.Pairwise (· ≤ ·) → (ins x l).Pairwise (· ≤ ·)
  | [], _ => by simp [ins]
  | y :: ys, h => by
    simp only [List.pairwise_cons] at h
    obtain ⟨hy, hys⟩ := h
    simp only [ins]
    split
    · next hxy =>
      simp only [List.pairwise_cons]
      refine ⟨?_, hy, hys⟩
      intro z hz
      rcases List.mem_cons.mp hz with rfl | hz
      · exact hxy
      · exact Nat.le_trans hxy (hy z hz)
    · next hxy =>
      simp only [List.pairwise_cons]
      refine ⟨?_, ins_sorted x ys hys⟩
      intro z hz
      have hz' := (ins_perm x ys).subset hz
      rcases List.mem_cons.mp hz' with rfl | hz'
      · omega
      · exact hy z hz'

theorem isort_perm : ∀ xs : List Nat, (isort xs).Perm xs
  | []      => List.Perm.refl _
  | x :: xs => (ins_perm x (isort xs)).trans
                 ((isort_perm xs).cons x)

theorem isort_sorted : ∀ xs : List Nat,
    (isort xs).Pairwise (· ≤ ·)
  | []      => List.Pairwise.nil
  | x :: xs => ins_sorted x (isort xs) (isort_sorted xs)

theorem isort_correct : SortSpec isort :=
  fun xs => ⟨isort_sorted xs, isort_perm xs⟩
