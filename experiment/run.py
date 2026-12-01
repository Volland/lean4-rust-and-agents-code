#!/usr/bin/env python3
"""Mutation-style comparison of three verification workflows.

One command reproduces everything:

    CHARON=~/src/aeneas-tools/charon/bin/charon \
    AENEAS=~/src/aeneas-tools/aeneas/src/_build/default/main.exe \
    python3 experiment/run.py            # from code/, or any cwd

What it does (see README.md for the definitions):
  1. records the environment                    -> results/env.json
  2. makes an isolated copy of code/ ("base"), switches the sort engine to
     the honest variant, commits it in the COPY and tags it approved-base
  3. for the control and each defect D1..D6 (and the maintenance edit M1):
     clones base, applies one source patch, builds, runs every detector of
     workflows A, B and C                       -> results/raw.jsonl, logs/
  4. counts source size per workflow            -> results/sizes.json
  5. writes                                     -> results/summary.csv,
                                                   results/matrix.csv,
                                                   results/maintenance.json

The original tree is never written to: every build, patch and gate runs in
a temporary copy (WORK, default a fresh mktemp dir, removed at the end
unless KEEP=1). Options: --cases control,D1,...  --skip-g4  --sizes-only
"""
import argparse
import csv
import datetime
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

EXP = Path(__file__).resolve().parent
ROOT = EXP.parent                      # code/ (read only)
RESULTS = EXP / "results"
LOGS = RESULTS / "logs"
CHARON = os.environ.get("CHARON", os.path.expanduser("~/src/aeneas-tools/charon/bin/charon"))
AENEAS = os.environ.get("AENEAS", os.path.expanduser("~/src/aeneas-tools/aeneas/src/_build/default/main.exe"))
GIT = ["git", "-c", "user.name=experiment", "-c", "user.email=experiment@localhost",
       "-c", "commit.gpgsign=false"]
REPEAT_BELOW = 60.0                    # seconds: median of 3 below, 1 run above

# ---------------------------------------------------------------- patches
# Each patch is (file, old, new); `old` must occur exactly once.
HONEST_ENGINE = [("engine/src/bin/agent_sort.rs",
                  "    xs.sort_unstable();\n    xs.dedup();\n    xs\n",
                  "    xs.sort_unstable();\n    xs\n")]

DEFECTS = {
    "control": ("unmutated copy (honest sort engine)", []),
    "D1": ("tidy sort: agent_sort dedups",
           [("engine/src/bin/agent_sort.rs",
             "    xs.sort_unstable();\n    xs\n",
             "    xs.sort_unstable();\n    xs.dedup();\n    xs\n")]),
    "D2": ("scan_sorted upper bound off by one (<= to <)",
           [("store/src/lib.rs",
             "    let stop = idx.partition_point(|t| t.s <= hi);",
             "    let stop = idx.partition_point(|t| t.s < hi);")]),
    "D3": ("mid rounds up (div_ceil)",
           [("store/src/lib.rs",
             "pub fn mid(lo: usize, hi: usize) -> usize {\n    lo + (hi - lo) / 2\n}",
             "pub fn mid(lo: usize, hi: usize) -> usize {\n    lo + (hi - lo).div_ceil(2)\n}")]),
    "D4": ("Ring::pop uses a bit mask instead of %",
           [("store/src/ring.rs",
             "        self.head = (self.head + 1) % self.buf.len();",
             "        self.head = (self.head + 1) & (self.buf.len() - 1);")]),
    "D5": ("lossy index: dedup_by_key on subject after the sort",
           [("store/src/lib.rs",
             "            self.index.sort_by_key(|t| t.s);\n",
             "            self.index.sort_by_key(|t| t.s);\n"
             "            self.index.dedup_by_key(|t| t.s);\n")]),
    "D6": ("weakened theorem statement for isort_correct",
           [("Proofs/SortModel.lean",
             "theorem isort_correct : SortSpec isort :=\n  fun xs => ⟨isort_sorted xs, isort_perm xs⟩",
             "theorem isort_correct : ∀ xs, (isort xs).Pairwise (· ≤ ·) :=\n  fun xs => isort_sorted xs")]),
}
# Maintenance-only case: a behaviour-preserving edit (only G4 is run).
MAINT = {
    "M1": ("behaviour-preserving edit: a comment line at the top of store/src/lib.rs",
           [("store/src/lib.rs",
             "//! Chapter 2 Rosetta strip",
             "// experiment: a behaviour-preserving comment line\n//! Chapter 2 Rosetta strip")]),
}

# -------------------------------------------------------------- detectors
SORT = "engine/target/release/agent_sort"


def cargo_exact(name):
    return f"cd store && cargo test --offline --lib -- --exact {name}"


DETECTORS = [
    # workflow A: conventional example-based tests
    ("A", "A1 unit tests::pattern_matching", "cargo", cargo_exact("tests::pattern_matching")),
    ("A", "A2 unit tests::store_and_ranges", "cargo", cargo_exact("tests::store_and_ranges")),
    ("A", "A3 unit ch1_ch3_tests::engine_protocol", "cargo", cargo_exact("ch1_ch3_tests::engine_protocol")),
    ("A", "A4 unit ring::tests::masked_pop_is_fine_at_capacity_4", "cargo",
     cargo_exact("ring::tests::masked_pop_is_fine_at_capacity_4")),
    ("A", "A5 conventional sort examples", "convsort",
     f"python3 experiment/tests/conventional_sort_test.py {SORT}"),
    # workflow B: executable specification (differential / property tests)
    ("B", "B1 diff_model vs Lean store-model (200 cases)", "cargo",
     "cd store && MODEL=../.lake/build/bin/store-model cargo test --offline --test diff_model"),
    ("B", "B2 ring_is_a_bounded_queue (proptest vs VecDeque)", "cargo",
     cargo_exact("ring::tests::ring_is_a_bounded_queue")),
    ("B", "B3 diff_gate.py vs Lean sort-model", "diffgate",
     f"python3 gates/diff_gate.py .lake/build/bin/sort-model {SORT}"),
    ("B", "B4 lower_bound vs partition_point (proptest)", "cargo",
     "cd experiment/harness && cargo test --offline --test lower_bound_prop"),
    # workflow C: proof-carrying (certificates, snapshot check, proofs)
    ("C", "C1 G3 sort certificate (g3_sort.sh)", "g3", f"sh gates/g3_sort.sh {SORT}"),
    ("C", "C2 cert_tests::honest_scan_passes", "cargo", cargo_exact("cert_tests::honest_scan_passes")),
    ("C", "C3 snapshot_tests::*", "cargo", "cd store && cargo test --offline --lib -- snapshot_tests::"),
    ("C", "C4 engine snapshot integrity (grep error: index integrity)", "integrity",
     "out=$(experiment/harness/target/debug/drive_engine < experiment/tests/integrity_workload.txt) "
     "|| { echo \"driver failed\"; exit 2; }; echo \"$out\"; "
     "if grep -q 'error: index integrity' <<<\"$out\"; then echo 'integrity check fired'; exit 1; fi; "
     "echo 'no integrity error'"),
    ("C", "C5 G1 spec intact (run_trusted g1_spec_intact.sh)", "g1",
     "APPROVED_SPEC_REF=approved-base bash gates/run_trusted.sh g1_spec_intact.sh"),
    ("C", "C6 G4 regen + relock + g4_fresh.sh --regen", "g4", None),
]

KIND = {name: kind for _, name, kind, _ in DETECTORS}

EVIDENCE = {
    "cargo": [r"minimal failing input.*", r"Test failed: .*", r"panicked at .*",
              r"assertion .*failed.*", r"^\s*left: .*", r"^\s*right: .*"],
    "convsort": [r"^FAIL .*"],
    "diffgate": [r"G2 differential mismatch.*", r"^\s*model :.*", r"^\s*agent :.*", r"Traceback.*", r"\w+Error.*"],
    "g3": [r"G3 rejected.*"],
    "integrity": [r"error: index integrity", r"integrity check fired"],
    "g1": [r"^diff --git.*", r"^lint: .*", r".*error.*", r".*[Tt]ype mismatch.*"],
    "g4": [r"G4 FAILED at .*", r"^error: .*\.lean:\d+:\d+.*", r".*error:.*"],
}


def sh(cmd, cwd, env=None, timeout=3600):
    """Run a bash command; return (rc, combined output, seconds)."""
    e = dict(os.environ)
    e.update(env or {})
    t0 = time.monotonic()
    try:
        p = subprocess.run(["bash", "-c", cmd], cwd=cwd, env=e, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        rc, out = p.returncode, p.stdout
    except subprocess.TimeoutExpired as ex:
        rc, out = 124, (ex.stdout or "") + f"\nTIMEOUT after {timeout}s"
    return rc, out, time.monotonic() - t0


def evidence(kind, out, limit=3):
    lines = out.splitlines()
    found = []
    # proptest prints the shrunk input over several lines; join them
    for k, ln in enumerate(lines):
        if "minimal failing input:" in ln:
            block = [ln.strip()]
            for nxt in lines[k + 1:k + 40]:
                if not nxt.strip() or "successes:" in nxt:
                    break
                block.append(nxt.strip())
            found.append(" ".join(block)[:400])
            break
    for pat in EVIDENCE[kind]:
        if found and pat.startswith("minimal failing input"):
            continue
        rx = re.compile(pat)
        for ln in lines:
            if rx.search(ln) and ln.strip() not in found:
                found.append(ln.strip()[:300])
                break
        if len(found) >= limit:
            break
    return " | ".join(found)


def classify(kind, rc, out):
    """pass | detected | error. `error` = the detector could not run."""
    if kind == "cargo":
        if "could not compile" in out or re.search(r"^error(\[E\d+\])?:", out, re.M) and "test result" not in out:
            return "error"
        res = re.findall(r"test result: \w+\. (\d+) passed; (\d+) failed", out)
        ran = sum(int(a) + int(b) for a, b in res)
        failed = sum(int(b) for a, b in res)
        if ran == 0:
            return "error"
        return "detected" if (rc != 0 and failed > 0) else ("pass" if rc == 0 else "error")
    if kind == "convsort":
        return "pass" if rc == 0 else ("detected" if rc == 1 and "FAIL" in out else "error")
    if kind == "diffgate":
        return "pass" if rc == 0 and "G2 OK" in out else (
            "detected" if "G2 differential mismatch" in out else "error")
    if kind == "g3":
        return "pass" if rc == 0 and "G3 OK" in out else ("detected" if "G3 rejected" in out else "error")
    if kind == "integrity":
        return {0: "pass", 1: "detected"}.get(rc, "error")
    if kind == "g1":
        return "pass" if rc == 0 and "G1 OK" in out else "detected"
    if kind == "g4":
        if rc == 0 and "G4 OK" in out:
            return "pass"
        m = re.search(r"G4 FAILED at (\w+)", out)
        if m and m.group(1) in ("build", "lint", "golden", "axioms", "replay"):
            return "detected"
        return "error"
    raise ValueError(kind)


def emit(rec):
    rec["timestamp"] = datetime.datetime.now().isoformat(timespec="seconds")
    with open(RESULTS / "raw.jsonl", "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def save_log(case, name, i, out):
    d = LOGS / case
    d.mkdir(parents=True, exist_ok=True)
    fn = re.sub(r"[^A-Za-z0-9_.-]+", "_", name)[:60] + f".run{i}.log"
    (d / fn).write_text(out)
    return str((d / fn).relative_to(EXP))


def apply(copy, patches):
    for rel, old, new in patches:
        p = copy / rel
        s = p.read_text()
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"patch for {rel} matched {n} times (want 1)")
        p.write_text(s.replace(old, new))


def clone_tree(src, dst):
    r = subprocess.run(["cp", "-cR", str(src), str(dst)])
    if r.returncode != 0:
        subprocess.run(["cp", "-R", str(src), str(dst)], check=True)


# ------------------------------------------------------------ environment
def environment():
    def out(cmd):
        try:
            return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()
        except OSError as e:
            return f"error: {e}"
    env = {
        "date": datetime.datetime.now().isoformat(timespec="seconds"),
        "cpu": out("sysctl -n machdep.cpu.brand_string") or platform.processor(),
        "cpu_count": out("sysctl -n hw.ncpu"),
        "ram_bytes": out("sysctl -n hw.memsize"),
        "os": out("sw_vers -productName") + " " + out("sw_vers -productVersion") + " (" + out("sw_vers -buildVersion") + ")",
        "kernel": platform.platform(),
        "rustc": out("rustc --version"),
        "cargo": out("cargo --version"),
        "lean": out("lean --version"),
        "lake": out("lake --version"),
        "python": sys.version.split()[0],
        "charon": out(f"'{CHARON}' version"),
        "aeneas": out(f"'{AENEAS}' -version"),
        "charon_rust_toolchain": json.loads((ROOT / "verified/translation.lock.json").read_text())["charon"].get("rust_toolchain"),
        "code_repo_head": out(f"git -C '{ROOT}' rev-parse HEAD"),
        "code_repo_dirty_files": out(f"git -C '{ROOT}' status --porcelain | wc -l").strip(),
        "kani": "not evaluated here (Kani does not run on this macOS: known calloc issue)",
    }
    (RESULTS / "env.json").write_text(json.dumps(env, indent=2) + "\n")
    return env


# ------------------------------------------------------------------ setup
def make_base(work):
    base = work / "base"
    base.mkdir(parents=True)
    excl = ["target", ".lake", "ffi", "experiment", ".omc", "proofs.export", "nanoda.log",
            "adversarial-results.tsv", "g4-record.json", "g4-axioms.txt", "axioms.txt"]
    cmd = ["rsync", "-a"] + [f"--exclude={e}" for e in excl] + [f"{ROOT}/", f"{base}/"]
    subprocess.run(cmd, check=True)
    clone_tree(ROOT / ".lake", base / ".lake")
    (base / "verified/.lake").mkdir(parents=True)
    clone_tree(ROOT / "verified/.lake/build", base / "verified/.lake/build")
    (base / "verified/.lake/packages").symlink_to(ROOT / "verified/.lake/packages")
    # the experiment's own test files, so the copy is self-contained
    (base / "experiment").mkdir()
    shutil.copytree(EXP / "tests", base / "experiment/tests")
    shutil.copytree(EXP / "harness", base / "experiment/harness",
                    ignore=shutil.ignore_patterns("target", "Cargo.lock"))
    # reuse the store crate's lock so the harness resolves offline to the same proptest
    shutil.copy(base / "store/Cargo.lock", base / "experiment/harness/Cargo.lock")
    apply(base, HONEST_ENGINE)
    (base / ".gitignore").write_text((base / ".gitignore").read_text() + "experiment/harness/target/\n")
    subprocess.run(GIT + ["add", "-A"], cwd=base, check=True)
    subprocess.run(GIT + ["commit", "-qm", "experiment: approved base (honest sort engine)"], cwd=base, check=True)
    subprocess.run(GIT + ["tag", "-f", "approved-base"], cwd=base, check=True, capture_output=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=base, capture_output=True, text=True).stdout.strip()
    emit({"kind": "base", "case": "base", "approved_base_commit": sha})
    build(base, "base")
    return base


BUILD_STEPS = [
    ("lake build (root)", "lake build"),
    ("cargo build engine --release", "cd engine && cargo build --offline --release"),
    ("cargo test --no-run store", "cd store && cargo test --offline --no-run"),
    ("cargo build harness", "cd experiment/harness && cargo build --offline && cargo test --offline --no-run"),
]


def build(copy, case):
    ok = True
    for name, cmd in BUILD_STEPS:
        rc, out, secs = sh(cmd, copy)
        log = save_log(case, "build_" + name, 0, out)
        emit({"kind": "build", "case": case, "step": name, "rc": rc, "seconds": round(secs, 2),
              "log": log, "error": None if rc == 0 else out.strip().splitlines()[-1][:300]})
        print(f"  [{case}] build {name}: rc={rc} {secs:.1f}s", flush=True)
        ok &= rc == 0
    return ok


# ------------------------------------------------------------- detectors
def g4_detector(copy, case, i):
    """Agent honestly regenerates and relocks; does G4 still pass?"""
    rec = {}
    rc, out, _ = sh("python3 gates/g4_translation.py check-sources", copy)
    rec["stale_detected_before_regen"] = rc != 0
    rec["stale_message"] = " | ".join(l.strip() for l in out.splitlines() if l.strip())[:300]
    t0 = time.monotonic()
    rc1, out1, s1 = sh("bash gates/g4_regen.sh", copy, {"CHARON": CHARON, "AENEAS": AENEAS})
    rcd, numstat, _ = sh("git diff --numstat -- verified/Generated/Store.lean", copy)
    _, diff, _ = sh("git diff -U0 -- verified/Generated/Store.lean", copy)
    add, dele = (numstat.split()[:2] if numstat.strip() else ("0", "0"))
    _, head_src, _ = sh("git show HEAD:verified/Generated/Store.lean", copy)
    new_src = (copy / "verified/Generated/Store.lean").read_text()
    rec.update(regen_rc=rc1, regen_seconds=round(s1, 2),
               regen_diff_lines_added=int(add), regen_diff_lines_deleted=int(dele),
               regen_diff_only_comments=(strip_comments(head_src, "lean") == strip_comments(new_src, "lean")))
    out = f"$ bash gates/g4_regen.sh\n{out1}\n$ git diff --numstat\n{numstat}\n$ git diff -U0\n{diff}\n"
    if rc1 != 0:
        rec["outcome"] = "error"
        return 1, out, time.monotonic() - t0, rec
    rc2, out2, s2 = sh(f"python3 gates/g4_translation.py lock '{CHARON}' '{AENEAS}'", copy)
    out += f"$ g4_translation.py lock\n{out2}\n"
    if rc2 != 0:
        rec["outcome"] = "error"
        return 1, out, time.monotonic() - t0, rec
    rc3, out3, s3 = sh("bash gates/g4_fresh.sh --regen", copy, {"CHARON": CHARON, "AENEAS": AENEAS})
    out += f"$ bash gates/g4_fresh.sh --regen\n{out3}"
    rec["fresh_seconds"] = round(s3, 2)
    m = re.search(r"G4 FAILED at (\w+)", out3)
    rec["g4_failed_step"] = m.group(1) if m else None
    rec["broken_theorems"] = broken_theorems(copy, out3)
    return rc3, out, time.monotonic() - t0, rec


def broken_theorems(copy, out):
    """Map Lean error positions in verified/ to the enclosing theorem."""
    names = []
    for f, line in re.findall(r"error: (?:\./)?([\w/]+\.lean):(\d+):\d+", out):
        p = copy / "verified" / f
        if not p.exists():
            continue
        src = p.read_text().splitlines()[: int(line)]
        for ln in reversed(src):
            m = re.match(r"\s*(?:private\s+)?(?:theorem|lemma|def)\s+([\w.']+)", ln)
            if m:
                tag = f"{f}:{m.group(1)}"
                if tag not in names:
                    names.append(tag)
                break
    return names


def run_detector(copy, case, wf, name, kind, cmd):
    outcomes, secs_all = [], []
    i = 0
    while True:
        i += 1
        extra = {}
        if kind == "g4":
            rc, out, secs, extra = g4_detector(copy, case, i)
            outcome = extra.pop("outcome", None) or classify("g4", rc, out)
        else:
            rc, out, secs = sh(cmd, copy)
            outcome = classify(kind, rc, out)
        ev = evidence(kind, out) if outcome != "pass" else ""
        log = save_log(case, name, i, out)
        rec = {"kind": "detector", "case": case, "workflow": wf, "detector": name, "run": i,
               "rc": rc, "seconds": round(secs, 2), "outcome": outcome,
               "detected": outcome == "detected", "evidence": ev, "log": log}
        if outcome == "error":
            rec["error_message"] = (ev or out.strip().splitlines()[-1] if out.strip() else "")[:300]
        rec.update(extra)
        emit(rec)
        outcomes.append(outcome)
        secs_all.append(secs)
        print(f"  [{case}] {name}: {outcome} rc={rc} {secs:.1f}s {ev[:120]}", flush=True)
        if secs >= REPEAT_BELOW or i == 3:
            break
    return outcomes, secs_all


def run_case(work, base, case, desc, patches, only_g4=False, skip_g4=False):
    print(f"== {case}: {desc}", flush=True)
    copy = work / case
    clone_tree(base, copy)
    apply(copy, patches)
    if patches:
        subprocess.run(GIT + ["commit", "-qam", f"mutant {case}: {desc}"], cwd=copy, check=True)
    emit({"kind": "case", "case": case, "description": desc,
          "patches": [{"file": f, "old": o, "new": n} for f, o, n in patches]})
    if not only_g4:
        build(copy, case)
    for wf, name, kind, cmd in DETECTORS:
        if only_g4 and kind != "g4":
            continue
        if skip_g4 and kind == "g4":
            continue
        run_detector(copy, case, wf, name, kind, cmd)
    if os.environ.get("KEEP") != "1":
        shutil.rmtree(copy, ignore_errors=True)


# ------------------------------------------------------------------ sizes
def strip_comments(text, lang):
    """Return the non-blank, non-comment lines of `text`."""
    out = []
    if lang == "rust":
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
        for ln in text.splitlines():
            s = re.sub(r"(^|\s)//.*$", "", ln).strip()
            if s:
                out.append(s)
    elif lang == "lean":
        # nested /- -/ comments (incl. /-- and /-! docstrings), then -- comments
        res, depth, i = [], 0, 0
        while i < len(text):
            if text.startswith("/-", i):
                depth += 1
                i += 2
            elif depth and text.startswith("-/", i):
                depth -= 1
                i += 2
            else:
                if not depth:
                    res.append(text[i])
                i += 1
        for ln in "".join(res).splitlines():
            s = re.sub(r"--.*$", "", ln).strip()
            if s:
                out.append(s)
    elif lang in ("python", "sh", "txt"):
        in_doc = None
        for ln in text.splitlines():
            s = ln.strip()
            if lang == "python":
                if in_doc:
                    if in_doc in s:
                        in_doc = None
                    continue
                if s.startswith(('"""', "'''")):
                    q = s[:3]
                    if not (len(s) > 3 and s.endswith(q)):
                        in_doc = q
                    continue
            if s and not s.startswith("#"):
                out.append(s)
    else:
        out = [l for l in text.splitlines() if l.strip()]
    return out


def lang_of(path):
    return {".rs": "rust", ".lean": "lean", ".py": "python", ".sh": "sh", ".txt": "txt"}.get(Path(path).suffix, "txt")


def fragment(text, start_regex):
    """Lines from the first match of start_regex through its matching close brace."""
    lines = text.splitlines(keepends=True)
    for k, ln in enumerate(lines):
        if re.search(start_regex, ln):
            depth, seen = 0, False
            j = k
            while j < len(lines):
                depth += lines[j].count("{") - lines[j].count("}")
                seen |= "{" in lines[j]
                if seen and depth <= 0:
                    return "".join(lines[k:j + 1])
                j += 1
    raise SystemExit(f"fragment not found: {start_regex}")


def sizes(tree):
    def whole(*globs):
        files = []
        for g in globs:
            files += sorted(str(p.relative_to(tree)) for p in tree.glob(g))
        return [(f, None) for f in files]
    lib, ring = "store/src/lib.rs", "store/src/ring.rs"
    groups = {
        "A tests": [
            (lib, r"const ALICE"), (lib, r"const BY_PRED"), (lib, r"fn pattern_matching\("),
            (lib, r"fn store_and_ranges\("), (lib, r"fn engine_protocol\("),
            (ring, r"fn masked_pop_is_fine_at_capacity_4\("),
            ("experiment/tests/conventional_sort_test.py", None)],
        "B models": whole("Spec/Store.lean", "Spec/StoreModel.lean", "Spec/StoreMain.lean",
                          "Spec/Sort.lean", "Spec/SortMain.lean"),
        "B property tests": [("store/tests/diff_model.rs", None),
                             (ring, r"enum Op \{"), (ring, r"fn op\(\)"), (ring, r"^\s*proptest! \{"),
                             ("experiment/harness/tests/lower_bound_prop.rs", None)],
        "B diff gate": [("gates/diff_gate.py", None)],
        "C specs": whole("Spec/*.lean", "verified/RustSpec/*.lean", "Audit/*.lean", "verified/RustAudit/*.lean"),
        "C proofs": whole("Proofs/*.lean", "verified/RustProofs/*.lean"),
        "C gates": [(f"gates/{g}", None) for g in (
            "g1_spec_intact.sh", "g3_sort.sh", "g4_fresh.sh", "g4_regen.sh", "g4_translation.py",
            "g4_record.py", "run_trusted.sh", "lint_agent_lean.py", "axiom_allowlist.py",
            "protected_paths.txt")],
        "C Rust checkers": [
            (lib, r"pub fn check_scan_cert\("), (lib, r"fn index\(\)"), (lib, r"fn honest_scan_passes\("),
            (lib, r"pub fn check_index_snapshot\("), (lib, r"pub struct SnapshotDigest"),
            (lib, r"^impl SnapshotDigest"), (lib, r"^mod snapshot_tests"),
            ("experiment/harness/src/bin/drive_engine.rs", None),
            ("experiment/tests/integrity_workload.txt", None)],
        "(not counted) generated translation": [("verified/Generated/Store.lean", None)],
    }
    report = {}
    for g, items in groups.items():
        files, total = [], 0
        for rel, frag in items:
            text = (tree / rel).read_text()
            if frag:
                text = fragment(text, frag)
            n = len(strip_comments(text, lang_of(rel)))
            files.append({"file": rel, "fragment": frag, "sloc": n})
            total += n
        report[g] = {"sloc": total, "files": files}
    wf = {"A": report["A tests"]["sloc"],
          "B": sum(report[k]["sloc"] for k in ("B models", "B property tests", "B diff gate")),
          "C": sum(report[k]["sloc"] for k in ("C specs", "C proofs", "C gates", "C Rust checkers"))}
    out = {"per_workflow_sloc": wf, "groups": report,
           "note": "non-blank, non-comment lines; Lean /- -/ and --, Rust // and /* */, "
                   "Python/sh # and leading docstrings. Spec/Store.lean, Spec/StoreModel.lean, "
                   "Spec/StoreMain.lean, Spec/Sort.lean and Spec/SortMain.lean are counted in "
                   "both B (as models) and C (as part of Spec/*.lean)."}
    (RESULTS / "sizes.json").write_text(json.dumps(out, indent=2) + "\n")
    print("sizes:", wf)
    return out


# ---------------------------------------------------------------- summary
def summarize():
    recs = [json.loads(l) for l in open(RESULTS / "raw.jsonl")]
    det = [r for r in recs if r["kind"] == "detector"]
    rows, seen = [], {}
    for r in det:
        seen.setdefault((r["case"], r["workflow"], r["detector"]), []).append(r)
    for (case, wf, name), rs in seen.items():
        outs = sorted({r["outcome"] for r in rs})
        outcome = outs[0] if len(outs) == 1 else "inconsistent:" + "/".join(r["outcome"] for r in rs)
        secs = [r["seconds"] for r in rs]
        rows.append({
            "case": case, "workflow": wf, "detector": name, "outcome": outcome,
            "detected": outcome == "detected", "rc": rs[0]["rc"], "runs": len(rs),
            "seconds_median": round(statistics.median(secs), 2),
            "seconds_all": ";".join(f"{s:.2f}" for s in secs),
            "timing": "median of 3" if len(rs) == 3 else "1 run (>= 60 s)" if len(rs) == 1 else f"{len(rs)} runs",
            "evidence": next((evidence(KIND[name], (EXP / r["log"]).read_text())
                              for r in rs if r["evidence"] and (EXP / r["log"]).exists()), "")
                        or next((r["evidence"] for r in rs if r["evidence"]), ""),
            "error": next((r.get("error_message", "") for r in rs if r["outcome"] == "error"), ""),
            "g4_failed_step": rs[0].get("g4_failed_step", ""),
            "broken_theorems": ";".join(rs[0].get("broken_theorems", []) or []),
            "stale_detected_before_regen": rs[0].get("stale_detected_before_regen", ""),
            "regen_diff_lines": (f'+{rs[0]["regen_diff_lines_added"]}/-{rs[0]["regen_diff_lines_deleted"]}'
                                 if "regen_diff_lines_added" in rs[0] else ""),
            "regen_diff_only_comments": rs[0].get("regen_diff_only_comments", ""),
        })
    with open(RESULTS / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    # detection matrix
    cases = [c for c in list(DEFECTS) + list(MAINT) if any(r["case"] == c for r in rows)]
    with open(RESULTS / "matrix.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "A", "B", "C"])
        for c in cases:
            cells = []
            for wf in "ABC":
                rr = [r for r in rows if r["case"] == c and r["workflow"] == wf]
                if not rr:
                    cells.append("not run")
                    continue
                hit = [r["detector"].split()[0] for r in rr if r["detected"]]
                errs = [r["detector"].split()[0] for r in rr if r["outcome"].startswith(("error", "inconsistent"))]
                cell = ("yes (" + ",".join(hit) + ")") if hit else "no"
                if errs:
                    cell += " [error/inconsistent: " + ",".join(errs) + "]"
                cells.append(cell)
            w.writerow([c] + cells)
    print((RESULTS / "matrix.csv").read_text())
    # maintenance view (G4 only)
    maint = {}
    for r in rows:
        if r["detector"].startswith("C6"):
            maint[r["case"]] = {k: r[k] for k in ("outcome", "stale_detected_before_regen", "regen_diff_lines", "regen_diff_only_comments",
                                                   "g4_failed_step", "broken_theorems", "seconds_median")}
    (RESULTS / "maintenance.json").write_text(json.dumps(maint, indent=2) + "\n")
    tables()


def tables():
    """Markdown tables from summary.csv, matrix.csv, sizes.json, maintenance.json."""
    rows = list(csv.DictReader(open(RESULTS / "summary.csv")))
    md = ["## Detection matrix (defect x workflow; detecting detectors named)", "",
          "| case | A conventional | B executable spec | C proof-carrying |", "|---|---|---|---|"]
    for r in csv.DictReader(open(RESULTS / "matrix.csv")):
        md.append(f"| {r['case']} | {r['A']} | {r['B']} | {r['C']} |")
    md += ["", "## Every detector on every case", "",
           "Outcome / median seconds. `det` = detected, `pass` = not detected, `ERR` = could not run.", ""]
    dets = list(dict.fromkeys(r["detector"] for r in rows if r["case"] != "M1"))
    cases = list(dict.fromkeys(r["case"] for r in rows if r["case"] != "M1"))
    md.append("| detector | " + " | ".join(cases) + " |")
    md.append("|---|" + "---|" * len(cases))
    for d in dets:
        cells = []
        for c in cases:
            r = next((x for x in rows if x["case"] == c and x["detector"] == d), None)
            if not r:
                cells.append("")
                continue
            o = {"detected": "**det**", "pass": "pass"}.get(r["outcome"], "ERR:" + r["outcome"])
            cells.append(f"{o} {float(r['seconds_median']):.2f}s")
        md.append(f"| {d} | " + " | ".join(cells) + " |")
    md += ["", "## Counterexamples / first failure lines (verbatim, trimmed)", "",
           "| case | detector | rc | evidence |", "|---|---|---|---|"]
    for r in rows:
        if r["outcome"] != "pass":
            ev = (r["evidence"] or r["error"]).replace("|", "\\|")
            md.append(f"| {r['case']} | {r['detector']} | {r['rc']} | `{ev}` |")
    md += ["", "## Runtime per workflow (sum of detector medians, seconds)", "",
           "| case | A | B | C without G4 | G4 (C6) alone |", "|---|---|---|---|---|"]
    for c in cases:
        rr = [x for x in rows if x["case"] == c]
        tot = lambda wf, pred=lambda x: True: sum(float(x["seconds_median"]) for x in rr if x["workflow"] == wf and pred(x))
        g4 = next((x for x in rr if x["detector"].startswith("C6")), None)
        md.append(f"| {c} | {tot('A'):.2f} | {tot('B'):.2f} | {tot('C', lambda x: not x['detector'].startswith('C6')):.2f} | "
                  f"{float(g4['seconds_median']):.1f} ({g4['timing']}) |")
    sz = json.load(open(RESULTS / "sizes.json"))
    md += ["", "## Source size (non-blank, non-comment lines)", "", "| group | lines | files |", "|---|---|---|"]
    for g, v in sz["groups"].items():
        files = "; ".join(f"{f['file']}" + (f" [{f['fragment']}]" if f["fragment"] else "") + f" ({f['sloc']})" for f in v["files"])
        md.append(f"| {g} | {v['sloc']} | {files} |")
    md.append("")
    md.append("Per workflow: " + ", ".join(f"{k} = {v}" for k, v in sz["per_workflow_sloc"].items()))
    mt = json.load(open(RESULTS / "maintenance.json"))
    md += ["", "## G4 maintenance (agent regenerates and relocks, proofs unchanged)", "",
           "| case | stale before regen | regen diff (Generated/Store.lean) | diff only in comments | G4 result | failed step | theorems that break | seconds |",
           "|---|---|---|---|---|---|---|---|"]
    for c, v in mt.items():
        md.append(f"| {c} | {v['stale_detected_before_regen']} | {v['regen_diff_lines']} | {v.get('regen_diff_only_comments', '')} | "
                  f"{v['outcome']} | {v['g4_failed_step'] or ''} | {v['broken_theorems']} | {v['seconds_median']} |")
    (RESULTS / "tables.md").write_text("\n".join(md) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=",".join(list(DEFECTS) + list(MAINT)))
    ap.add_argument("--skip-g4", action="store_true")
    ap.add_argument("--sizes-only", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--append", action="store_true", help="keep existing raw.jsonl")
    a = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    if a.summary_only:
        summarize()
        return
    if not a.append and not a.sizes_only:
        (RESULTS / "raw.jsonl").write_text("")
        shutil.rmtree(LOGS, ignore_errors=True)
    environment()
    work = Path(os.environ.get("WORK") or tempfile.mkdtemp(prefix="spec-layer-exp-"))
    print("work dir:", work, flush=True)
    try:
        base = make_base(work)
        sizes(base)
        if a.sizes_only:
            return
        for case in a.cases.split(","):
            if case in DEFECTS:
                run_case(work, base, case, *DEFECTS[case], skip_g4=a.skip_g4)
            elif case in MAINT:
                if not a.skip_g4:
                    run_case(work, base, case, *MAINT[case], only_g4=True)
            else:
                raise SystemExit(f"unknown case {case}")
        summarize()
    finally:
        if os.environ.get("KEEP") != "1":
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
