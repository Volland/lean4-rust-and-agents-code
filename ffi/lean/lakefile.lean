-- ffi/lean/lakefile.lean -- links the Rust static library into a Lean
-- executable. Build code needs lakefile.lean; lakefile.toml cannot do this.
import Lake
open Lake DSL System

package «ffi-lean»

/-- The C shim, compiled against the pinned toolchain's lean.h. -/
target shim.o pkg : FilePath := do
  let oFile := pkg.buildDir / "c" / "shim.o"
  let srcJob ← inputTextFile <| pkg.dir / "c" / "shim.c"
  let weakArgs := #["-I", (← getLeanIncludeDir).toString]
  buildO oFile srcJob weakArgs #["-fPIC"] "cc" getLeanTrace

/-- The Rust static library, built by Cargo. -/
target libstore_ffi pkg : FilePath := do
  let crate := pkg.dir / ".."
  let lib := crate / "target" / "release" / "libstore_ffi.a"
  proc { cmd := "cargo", args := #["build", "--release", "--lib"], cwd := crate }
  return Job.pure lib

@[default_target]
lean_exe «fnv-ffi» where
  root := `Main
  moreLinkObjs := #[shim.o, libstore_ffi]
