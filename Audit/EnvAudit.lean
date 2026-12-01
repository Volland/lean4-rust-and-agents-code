-- Audit/EnvAudit.lean (human-owned; run by G1 and G5)
-- The semantic counterpart of gates/lint_agent_lean.py. The lint reads text,
-- so a comment or a line break can hide a declaration from it. This file asks
-- Lean instead: it loads the compiled agent-owned modules and inspects every
-- declaration they added to the environment, however it was written.
--
-- Fails (non-zero exit from `lake env lean`) if an agent-owned module declares:
--   an axiom; an instance; a declaration with @[implemented_by], @[extern] or
--   an [init] hook; or a metaprogram (parser, macro, elaborator, tactic),
--   which is what `notation`, `macro`, `syntax` and `elab` compile to.
--
-- It does not see options such as `debug.skipKernelTC` (they leave no
-- declaration behind); G5's replay is the defence against what they allow.
-- Importing a module runs its `initialize` blocks, so run this in the same
-- sandbox as the agent build.
import Lean
import Proofs

open Lean Meta Elab Command

namespace EnvAudit

/-- Module prefixes whose declarations are agent-owned. -/
def agentPrefixes : List Name := [`Proofs, `Impl]

def isAgentModule (m : Name) : Bool :=
  agentPrefixes.any (·.isPrefixOf m)

/-- Types whose presence marks a declaration as a metaprogram. -/
def metaTypeHeads : List Name :=
  [``Lean.ParserDescr, ``Lean.TrailingParserDescr, ``Lean.Parser.Parser,
   ``Lean.Parser.TrailingParser, ``Lean.Macro, ``Lean.Elab.Term.TermElab,
   ``Lean.Elab.Command.CommandElab, ``Lean.Elab.Tactic.Tactic,
   ``Lean.PrettyPrinter.Delaborator.Delab, ``Lean.PrettyPrinter.Unexpander]

def findings (env : Environment) : Array String := Id.run do
  let mut out := #[]
  for (n, ci) in env.constants.toList do
    let some idx := env.getModuleIdxFor? n | continue
    let mod := env.header.moduleNames[idx.toNat]!
    unless isAgentModule mod do continue
    let flag (why : String) := s!"{mod}: {n}: {why}"
    if ci matches .axiomInfo _ then out := out.push (flag "axiom")
    -- The compiler gives every structure and inductive a `SizeOf`
    -- instance named `T._sizeOf_inst`; it only feeds termination proofs.
    let autoSizeOf := n.toString.endsWith "._sizeOf_inst" &&
      ci.type.getForallBody.getAppFn.constName? == some ``SizeOf
    if isInstanceCore env n && !autoSizeOf then out := out.push (flag "instance")
    if (Compiler.implementedByAttr.getParam? env n).isSome then
      out := out.push (flag "@[implemented_by]")
    if isExtern env n then out := out.push (flag "@[extern]")
    if isIOUnitInitFn env n || (getInitFnNameFor? env n).isSome then
      out := out.push (flag "[init] / initialize")
    if metaTypeHeads.any (fun h => ci.type.getUsedConstants.contains h) then
      out := out.push (flag "metaprogram (notation, macro, syntax or elab)")
  return out

end EnvAudit

run_cmd do
  let fs := EnvAudit.findings (← getEnv)
  for f in fs do logInfo m!"envaudit: {f}"
  if fs.isEmpty then logInfo "envaudit: OK, no forbidden declarations in agent-owned modules"
  else throwError "envaudit: {fs.size} forbidden declaration(s) in agent-owned modules"
