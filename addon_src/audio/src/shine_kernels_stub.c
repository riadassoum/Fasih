/* shine's SIMD kernel sets are left out (their CPU check needs compiler-rt pieces zig does not link into a DLL):
   the plain kernels are used, fast enough for speech. */
#include <stddef.h>
#include "kernels.h"
const shine_kernels_t *shine_kernels_avx2(void) { return NULL; }
const shine_kernels_t *shine_kernels_neon(void) { return NULL; }
