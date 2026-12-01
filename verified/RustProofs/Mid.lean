-- verified/RustProofs/Mid.lean (agent-owned; Chapters 1 and 12)
import Generated.Store
import RustSpec.Mid
import RustProofs.Ring

/-!
# The Chapter 1 midpoint, proved on the Rust function itself

`store.mid` and `store.mid_agent` are the Charon + Aeneas translation of
`store/src/lib.rs`. Unlike Chapter 1, these theorems are about machine
`usize` arithmetic: every `-`, `/` and `+` in the generated code fails
(models a panic) on underflow or overflow, so proving `ok` proves that no
arithmetic overflow occurs, in any build profile.
-/

open Aeneas Aeneas.Std Result WP

namespace RustProofs
open store

/-- No overflow or underflow, and the same value as Chapter 1's `Nat` model. -/
theorem mid_spec (lo hi : Std.Usize) (h : lo.val ≤ hi.val) :
    ∃ m, mid lo hi = ok m ∧ m.val = RustSpec.natMid lo.val hi.val := by
  have hs : mid lo hi ⦃ m => m.val = RustSpec.natMid lo.val hi.val ⦄ := by
    unfold mid
    step*
    simp only [RustSpec.natMid]
    scalar_tac
  exact exists_ok_of_spec hs

/-- The progress property the search loop needs (Chapter 1's `mid_lt`),
    now for the Rust function on `usize`. -/
theorem mid_progress (lo hi : Std.Usize) (h : lo.val < hi.val) :
    ∃ m, mid lo hi = ok m ∧ lo.val ≤ m.val ∧ m.val < hi.val := by
  obtain ⟨m, hm, hv⟩ := mid_spec lo hi (by omega)
  refine ⟨m, hm, ?_, ?_⟩ <;> simp only [RustSpec.natMid] at hv <;> omega

/-- Outside the precondition, `hi - lo` underflows: the translation fails,
    which is a panic in a build with overflow checks (debug) and a
    wrapped, wrong midpoint in a release build without them. -/
theorem mid_underflow (lo hi : Std.Usize) (h : hi.val < lo.val) :
    ∃ e, mid lo hi = fail e := by
  unfold mid
  have : hi - lo = fail .integerOverflow := by
    simp [HSub.hSub, UScalar.sub, h]
  simp [this]

/-- The agent's rounded-up midpoint returns the upper bound itself
    on the one-candidate interval `[0, 1)`: the search cannot progress. -/
theorem mid_agent_stuck_spec :
    mid_agent 0#usize 1#usize ⦃ m => m.val = 1 ⦄ := by
  unfold mid_agent
  step*
  simp_all [Nat.ceilDiv_eq_add_pred_div]

theorem mid_agent_stuck :
    ∃ m, mid_agent 0#usize 1#usize = ok m ∧ m.val = 1 :=
  exists_ok_of_spec mid_agent_stuck_spec

/-- So the progress property is false for the agent's midpoint:
    no proof of it exists, and `[0, 1)` is the counterexample. -/
theorem mid_agent_no_progress :
    ¬ ∀ lo hi : Std.Usize, lo.val < hi.val →
      ∃ m, mid_agent lo hi = ok m ∧ m.val < hi.val := by
  intro h
  obtain ⟨m, hm, hlt⟩ := h 0#usize 1#usize (by simp)
  obtain ⟨m', hm', h1⟩ := mid_agent_stuck
  rw [hm] at hm'
  have hmm : m = m' := by simpa using hm'
  subst hmm
  simp at hlt
  omega

end RustProofs
