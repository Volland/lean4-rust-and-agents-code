-- verified/RustProofs/Ring.lean (agent-owned; Chapter 12)
import Generated.Store
import RustSpec.Ring

/-!
# Chapter 12: the ring buffer's contract, proved against Charon + Aeneas output

`Generated/Store.lean` is generated, unedited, by Charon and Aeneas from
`store/src/ring.rs` (G4 regenerates it; see `translation.lock.json`).
The contract (`Ring.cap`, `Ring.contents`, `Ring.Inv`) is human-owned, in
`RustSpec/Ring.lean`. This file proves it against the generated
`store.ring.Ring.push`, `pop` and `pop_masked` with the Aeneas Lean library's
`step*` tactic and `scalar_tac`. No `sorry`.
-/

open Aeneas Aeneas.Std Result WP


namespace RustProofs

open store ring

/-- Below `2 * c`, `% c` subtracts `c` at most once. -/
theorem mod_of_lt_two_mul {n c : Nat} (h : n < 2 * c) :
    n % c = if n < c then n else n - c := by
  split
  · exact Nat.mod_eq_of_lt ‹_›
  · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]

/-- Distinct offsets below `cap` land in distinct slots. -/
theorem slot_ne {h i j c : Nat} (hh : h < c) (hi : i < c) (hj : j < c)
    (hij : i ≠ j) : (h + i) % c ≠ (h + j) % c := by
  rw [mod_of_lt_two_mul (n := h + i) (by omega),
      mod_of_lt_two_mul (n := h + j) (by omega)]
  split <;> split <;> omega

/-- A total-correctness triple gives a concrete `ok` result. -/
theorem exists_ok_of_spec {α} {m : Result α} {p : α → Prop} (h : spec m p) :
    ∃ v, m = ok v ∧ p v := by
  cases m with
  | ret v => exact ⟨v, rfl, by simpa using h⟩
  | vis i k => simp at h
  | div => simp at h

theorem push_full (r : Ring) (x : Std.U64)
    (hfull : r.len.val = r.cap) :
    r.push x = ok (false, r) := by
  have : r.len = alloc.vec.Vec.len r.buf := by
    apply UScalar.eq_of_val_eq; simpa [Ring.cap] using hfull
  simp [Ring.push, this]

theorem push_spec (r : Ring) (x : Std.U64) (h : r.Inv)
    (hfree : r.len.val < r.cap) :
    ∃ r', r.push x = ok (true, r') ∧ r'.Inv ∧
      r'.contents = r.contents ++ [x] := by
  have hspec : r.push x ⦃ b r' => b = true ∧ r'.Inv ∧
      r'.contents = r.contents ++ [x] ⦄ := by
    obtain ⟨cap_pos, head_lt, len_le, no_ovf⟩ := h
    simp only [Ring.cap] at *
    unfold Ring.push
    have hne : ¬ r.len = alloc.vec.Vec.len r.buf := by
      intro e; have := congrArg UScalar.val e; simp at this; scalar_tac
    simp only [hne, ↓reduceIte]
    step*
    have hval : (alloc.vec.Vec.len r.buf).val = r.buf.val.length := by simp
    have htail : tail.val = (r.head.val + r.len.val) % r.buf.val.length := by
      rw [tail_post, i_post, hval]
    have htail_lt : tail.val < r.buf.val.length := by
      rw [htail]; exact Nat.mod_lt _ cap_pos
    subst index_mut_back_post
    have hset : (r.buf.set tail x).val = r.buf.val.set tail.val x := by simp
    refine ⟨⟨?_, ?_, ?_, ?_⟩, ?_⟩ <;> simp only [Ring.cap, Ring.contents, hset, List.length_set]
    · exact cap_pos
    · exact head_lt
    · rw [i1_post]; omega
    · exact no_ovf
    · rw [i1_post, List.range_succ, List.map_append]
      congr 1
      · apply List.map_congr_left
        intro j hj
        simp only [List.mem_range] at hj
        have hslot := slot_ne (c := r.buf.val.length) head_lt
          (by omega : j < r.buf.val.length) hfree (by omega : j ≠ r.len.val)
        rw [← htail] at hslot
        simp [List.getElem!_eq_getElem?_getD, List.getElem?_set_ne hslot.symm]
      · simp only [List.map_cons, List.map_nil, ← htail]
        simp [htail_lt]
  obtain ⟨⟨b, r'⟩, heq, hb, hinv, hc⟩ := exists_ok_of_spec hspec
  subst hb
  exact ⟨r', heq, hinv, hc⟩

theorem pop_spec (r : Ring) (h : r.Inv)
    (hne : 0 < r.len.val) :
    ∃ r', r.pop = ok (some (r.contents.head!), r') ∧
      r'.Inv ∧ r'.contents = r.contents.tail := by
  have hspec : r.pop ⦃ o r' => o = some (r.contents.head!) ∧
      r'.Inv ∧ r'.contents = r.contents.tail ⦄ := by
    obtain ⟨cap_pos, head_lt, len_le, no_ovf⟩ := h
    simp only [Ring.cap] at *
    unfold Ring.pop
    have hz : ¬ r.len = 0#usize := by
      intro e; have := congrArg UScalar.val e; simp at this; omega
    simp only [hz, ↓reduceIte]
    step*
    have hi2 : i2.val = (r.head.val + 1) % r.buf.val.length := by
      rw [i2_post, i_post]; simp
    obtain ⟨n, hn⟩ : ∃ n, r.len.val = n + 1 := ⟨r.len.val - 1, by omega⟩
    have hhead : r.contents.head! = r.buf.val[r.head.val] := by
      simp only [Ring.contents, Ring.cap, hn, List.range_succ_eq_map,
        List.map_cons, List.head!, Nat.add_zero, Nat.mod_eq_of_lt head_lt]
      exact getElem!_pos r.buf.val r.head.val head_lt
    refine ⟨by rw [hhead, x_post], ⟨?_, ?_, ?_, ?_⟩, ?_⟩ <;> try simp only [Ring.cap]
    · exact cap_pos
    · rw [hi2]; exact Nat.mod_lt _ cap_pos
    · omega
    · exact no_ovf
    · simp only [Ring.contents, Ring.cap, hn, i3_post, hi2, List.range_succ_eq_map,
        List.map_cons, List.map_map, List.tail_cons, Nat.add_sub_cancel]
      apply List.map_congr_left
      intro j _
      simp only [Function.comp, Nat.mod_add_mod, Nat.succ_eq_add_one, Nat.add_assoc,
        Nat.add_comm 1 j]
  obtain ⟨⟨o, r'⟩, heq, ho, hinv, hc⟩ := exists_ok_of_spec hspec
  subst ho
  exact ⟨r', heq, hinv, hc⟩

/-! ## The bit mask breaks FIFO at capacity 3 -/

/-- A full ring of capacity 3 holding `1, 2, 3`. -/
def full3 : Ring :=
  { buf := alloc.vec.Vec.from [1#u64, 2#u64, 3#u64] (by scalar_tac),
    head := 0#usize, len := 3#usize }

theorem full3_inv : full3.Inv := by
  constructor <;> simp [full3, Ring.cap]; scalar_tac

/-- One masked pop from `full3` returns the oldest value, `1`, but moves the
head from slot 0 to slot `(0 + 1) &&& (3 - 1) = 0`: back where it was. -/
theorem full3_pop_masked :
    full3.pop_masked ⦃ o r' => o = some 1#u64 ∧ r'.buf = full3.buf ∧
      r'.head.val = 0 ∧ r'.len.val = 2 ⦄ := by
  unfold Ring.pop_masked
  simp only [full3]
  step*
  have hi : i.val = 1 := by simp [i_post]
  have hi2 : i2.val = 2 := by simp [i2_post]
  refine ⟨by simp [x_post], ?_, by simp [i4_post]⟩
  rw [i3_post, UScalar.val_and, hi, hi2]
  decide

/-- `pop_spec` is false for `pop_masked`: at capacity 3 it does not remove
the oldest element. So no proof of it exists. -/
theorem pop_masked_not_fifo :
    ¬ ∀ r : Ring, r.Inv → 0 < r.len.val →
      ∃ r', r.pop_masked = ok (some (r.contents.head!), r') ∧
        r'.Inv ∧ r'.contents = r.contents.tail := by
  intro hspec
  obtain ⟨r', h1, _, h3⟩ := hspec full3 full3_inv (by simp [full3])
  have h := full3_pop_masked
  rw [h1, spec_ok] at h
  obtain ⟨_, hbuf, hhead, hlen⟩ := h
  -- After the masked pop the ring reads `1, 2`; FIFO demands `2, 3`.
  simp [Ring.contents, Ring.cap, hbuf, hhead, hlen, full3, List.range_succ] at h3


end RustProofs
