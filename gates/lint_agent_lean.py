#!/usr/bin/env python3
"""G1/G5 helper: agent-owned Lean may not change the language.

Usage: lint_agent_lean.py DIR [DIR ...]      (e.g. Impl Proofs)

Flags declarations that change what symbols or text mean, or that run
code at build time: instances, notation, macros, syntax, elaborators,
initialize blocks, build-time commands (#eval, run_cmd, run_elab,
run_meta, #exit), and attributes that swap implementations or mark
instances. Specs and golden statements must be read with Lean's meaning,
not one an agent introduced (Chapters 5, 8 and 13).

This is a text check: it is cheap and errs on the side of flagging.
A flagged line needs a human decision, not an automatic exception.
"""
import pathlib
import re
import sys

FORBIDDEN = re.compile(
    r"^\s*(?:@\[[^\]]*\]\s*)*"
    r"(?:(?:private|protected|scoped|local|noncomputable)\s+)*"
    r"(instance|notation|infix|infixl|infixr|prefix|postfix|macro|"
    r"macro_rules|syntax|elab|elab_rules|initialize|builtin_initialize|"
    r"axiom|attribute\s*\[|#eval|#exit|run_cmd|run_elab|run_meta)"
)
ATTRS = re.compile(r"@\[[^\]]*\b(implemented_by|extern|instance|csimp)\b")


def lint(dirs):
    hits = []
    for d in dirs:
        for f in sorted(pathlib.Path(d).rglob("*.lean")):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                code = line.split("--", 1)[0]
                m = FORBIDDEN.match(code) or ATTRS.search(code)
                if m:
                    hits.append(f"{f}:{n}: {m.group(1)}: {line.strip()}")
    return hits


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: lint_agent_lean.py DIR [DIR ...]")
    hits = lint(sys.argv[1:])
    for h in hits:
        print(f"lint: {h}")
    sys.exit(1 if hits else 0)
