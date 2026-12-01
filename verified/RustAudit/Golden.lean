-- verified/RustAudit/Golden.lean (human-owned; G4). One line per key theorem.
import RustAudit.Statements
import RustProofs

example : RustGolden.push_full := RustProofs.push_full
example : RustGolden.push_spec := RustProofs.push_spec
example : RustGolden.pop_spec := RustProofs.pop_spec
example : RustGolden.pop_masked_not_fifo := RustProofs.pop_masked_not_fifo
example : RustGolden.mid_spec := RustProofs.mid_spec
example : RustGolden.mid_progress := RustProofs.mid_progress
example : RustGolden.mid_agent_no_progress := RustProofs.mid_agent_no_progress
