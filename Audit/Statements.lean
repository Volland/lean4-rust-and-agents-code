-- Audit/Statements.lean (human-owned). Imports only Spec
-- (and Impl, where statements need it), never Proofs.
import Spec.Sort
namespace Golden
def isort_correct : Prop := Spec.SortSpec Spec.isort
end Golden
