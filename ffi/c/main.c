/* Calls the Rust function through the C ABI, as Lean's
   generated C code will. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

uint64_t store_fnv1a_raw(const uint8_t *ptr, size_t len);

int main(void) {
    const char *s = "a";
    uint64_t h = store_fnv1a_raw((const uint8_t *)s, strlen(s));
    printf("%016llx\n", (unsigned long long)h);
    return h == 0xaf63dc4c8601ec8cULL ? 0 : 1;
}
