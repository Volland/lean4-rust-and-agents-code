/* ffi/lean/c/shim.c -- the Chapter 9 shim: Lean object layout stays in C,
   compiled against the lean.h of the pinned toolchain. */
#include <lean/lean.h>
#include <stdint.h>
#include <stddef.h>

uint64_t store_fnv1a_raw(const uint8_t *p, size_t n);

uint64_t store_fnv1a(b_lean_obj_arg data) {
    return store_fnv1a_raw(lean_sarray_cptr(data),
                           lean_sarray_size(data));
}
