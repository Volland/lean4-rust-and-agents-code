-- ffi/lean/Main.lean -- Chapter 9 end to end: Lean calls Rust in-process.
@[extern "store_fnv1a"]
opaque fnv1a (data : @& ByteArray) : UInt64

/-- The pure-Lean reference the Rust function is tested against. -/
def fnv1aSpec (data : ByteArray) : UInt64 := Id.run do
  let mut h : UInt64 := 0xcbf29ce484222325
  for b in data.toList do
    h := (h ^^^ b.toUInt64) * 0x100000001b3
  return h

def hex16 (n : UInt64) : String :=
  let s := String.ofList (Nat.toDigits 16 n.toNat)
  "".pushn '0' (16 - s.length) ++ s

def main : IO UInt32 := do
  -- A small differential test: Rust (via the FFI) against fnv1aSpec.
  let inputs := ["", "a", "foobar", "store", "the spec layer"]
  let mut ok := true
  for s in inputs do
    let d := s.toUTF8
    if fnv1a d != fnv1aSpec d then
      IO.eprintln s!"mismatch on {repr s}"
      ok := false
  IO.println (hex16 (fnv1a "a".toUTF8))
  return if ok then 0 else 1
