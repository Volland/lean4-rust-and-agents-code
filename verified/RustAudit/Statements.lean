-- verified/RustAudit/Statements.lean (human-owned; G4).
-- Imports only the generated translation and the human-owned spec,
-- never RustProofs, so agent code cannot change what these mean.
import Generated.Store
import RustSpec.Ring
import RustSpec.Mid

open Aeneas Aeneas.Std Result
open store store.ring

namespace RustGolden

def push_full : Prop :=
  ∀ (r : Ring) (x : Std.U64), r.len.val = r.cap → r.push x = ok (false, r)

def push_spec : Prop :=
  ∀ (r : Ring) (x : Std.U64), r.Inv → r.len.val < r.cap →
    ∃ r', r.push x = ok (true, r') ∧ r'.Inv ∧ r'.contents = r.contents ++ [x]

def pop_spec : Prop :=
  ∀ (r : Ring), r.Inv → 0 < r.len.val →
    ∃ r', r.pop = ok (some (r.contents.head!), r') ∧
      r'.Inv ∧ r'.contents = r.contents.tail

def pop_masked_not_fifo : Prop :=
  ¬ ∀ r : Ring, r.Inv → 0 < r.len.val →
    ∃ r', r.pop_masked = ok (some (r.contents.head!), r') ∧
      r'.Inv ∧ r'.contents = r.contents.tail

def mid_spec : Prop :=
  ∀ (lo hi : Std.Usize), lo.val ≤ hi.val →
    ∃ m, mid lo hi = ok m ∧ m.val = RustSpec.natMid lo.val hi.val

def mid_progress : Prop :=
  ∀ (lo hi : Std.Usize), lo.val < hi.val →
    ∃ m, mid lo hi = ok m ∧ lo.val ≤ m.val ∧ m.val < hi.val

def mid_agent_no_progress : Prop :=
  ¬ ∀ lo hi : Std.Usize, lo.val < hi.val →
    ∃ m, mid_agent lo hi = ok m ∧ m.val < hi.val

end RustGolden
