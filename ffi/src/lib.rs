//! Chapter 9: a Rust function with a C ABI, for Lean to call
//! through a small C shim. Pure: same bytes, same hash.

/// FNV-1a, 64-bit. The raw entry point takes a pointer and a
/// length, which is what the C shim extracts from a Lean
/// `ByteArray`.
///
/// # Safety
/// `ptr` must point to `len` readable bytes.
#[no_mangle]
pub unsafe extern "C" fn store_fnv1a_raw(
    ptr: *const u8,
    len: usize,
) -> u64 {
    let bytes = if len == 0 {
        &[][..]
    } else {
        std::slice::from_raw_parts(ptr, len)
    };
    fnv1a(bytes)
}

pub fn fnv1a(bytes: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf2_9ce4_8422_2325;
    for &b in bytes {
        h ^= u64::from(b);
        h = h.wrapping_mul(0x0000_0100_0000_01b3);
    }
    h
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_vectors() {
        assert_eq!(fnv1a(b""), 0xcbf2_9ce4_8422_2325);
        assert_eq!(fnv1a(b"a"), 0xaf63_dc4c_8601_ec8c);
    }
}
