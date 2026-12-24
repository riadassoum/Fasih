// Fasih 3.1.2: exp, log, and exp(a)*(cos b, sin b) for whole arrays, two numbers at a time (SSE2, which every 64-bit
// processor has). Within about 2 units in the last place of the C library's, and several times faster, most of all on
// Windows. Elsewhere the C library's own functions are used.
#ifndef FASIH_FASTMATH_H
#define FASIH_FASTMATH_H
#include <math.h>
#if defined(__SSE2__)
#include <emmintrin.h>
#endif

namespace fasih_math {
#if defined(__SSE2__)
inline __m128d exp2d(__m128d x) {
  x = _mm_min_pd(_mm_max_pd(x, _mm_set1_pd(-700.0)), _mm_set1_pd(700.0));
  const __m128d magic = _mm_set1_pd(6755399441055744.0);
  const __m128d t = _mm_add_pd(_mm_mul_pd(x, _mm_set1_pd(1.4426950408889634074)), magic);
  const __m128d k = _mm_sub_pd(t, magic);
  __m128d r = _mm_sub_pd(x, _mm_mul_pd(k, _mm_set1_pd(6.93145751953125e-1)));
  r = _mm_sub_pd(r, _mm_mul_pd(k, _mm_set1_pd(1.42860682030941723212e-6)));
  static const double c[] = {1.0/6227020800.0, 1.0/479001600.0, 1.0/39916800.0, 1.0/3628800.0, 1.0/362880.0, 1.0/40320.0,
    1.0/5040.0, 1.0/720.0, 1.0/120.0, 1.0/24.0, 1.0/6.0, 0.5, 1.0, 1.0};
  __m128d p = _mm_set1_pd(c[0]);
  for (int i = 1; i < 14; ++i) p = _mm_add_pd(_mm_mul_pd(p, r), _mm_set1_pd(c[i]));
  const __m128i e = _mm_slli_epi64(_mm_castpd_si128(t), 52);
  return _mm_castsi128_pd(_mm_add_epi64(_mm_castpd_si128(p), e));
}

// for positive, normal numbers
inline __m128d log2d(__m128d x) {
  const __m128i b = _mm_castpd_si128(x);
  const __m128i off = _mm_sub_epi64(b, _mm_set1_epi64x(0x3FE6A09E667F3BCDLL));       // from sqrt(1/2)
  // the exponent (an arithmetic shift by 52) as a double, through the high words
  __m128i hi = _mm_srai_epi32(_mm_shuffle_epi32(off, _MM_SHUFFLE(3, 3, 3, 1)), 20);
  const __m128d k = _mm_cvtepi32_pd(hi);
  const __m128i eb = _mm_slli_epi64(_mm_unpacklo_epi32(hi, _mm_setzero_si128()), 52);
  const __m128d m = _mm_castsi128_pd(_mm_sub_epi64(b, eb));                          // sqrt(1/2) to sqrt(2)
  const __m128d one = _mm_set1_pd(1.0);
  const __m128d f = _mm_div_pd(_mm_sub_pd(m, one), _mm_add_pd(m, one));
  const __m128d s = _mm_mul_pd(f, f);
  static const double c[] = {1.0/21.0, 1.0/19.0, 1.0/17.0, 1.0/15.0, 1.0/13.0, 1.0/11.0, 1.0/9.0, 1.0/7.0, 0.2, 1.0/3.0};
  __m128d p = _mm_set1_pd(c[0]);
  for (int i = 1; i < 10; ++i) p = _mm_add_pd(_mm_mul_pd(p, s), _mm_set1_pd(c[i]));
  const __m128d f2 = _mm_add_pd(f, f);
  const __m128d l = _mm_add_pd(f2, _mm_mul_pd(f2, _mm_mul_pd(p, s)));
  return _mm_add_pd(_mm_add_pd(l, _mm_mul_pd(k, _mm_set1_pd(1.42860682030941723212e-6))),
                    _mm_mul_pd(k, _mm_set1_pd(6.93145751953125e-1)));
}

inline void sincos2d(__m128d x, __m128d *sn, __m128d *cs) {
  const __m128d magic = _mm_set1_pd(6755399441055744.0);
  const __m128d t = _mm_add_pd(_mm_mul_pd(x, _mm_set1_pd(0.63661977236758134308)), magic);
  const __m128d k = _mm_sub_pd(t, magic);
  __m128d r = _mm_sub_pd(x, _mm_mul_pd(k, _mm_set1_pd(1.57079632673412561417e+00)));
  r = _mm_sub_pd(r, _mm_mul_pd(k, _mm_set1_pd(6.07710050650619224932e-11)));
  const __m128d z = _mm_mul_pd(r, r);
  static const double S[] = {1.0/355687428096000.0, -1.0/1307674368000.0, 1.0/6227020800.0, -1.0/39916800.0, 1.0/362880.0, -1.0/5040.0, 1.0/120.0, -1.0/6.0};
  static const double C[] = {1.0/20922789888000.0, -1.0/87178291200.0, 1.0/479001600.0, -1.0/3628800.0, 1.0/40320.0, -1.0/720.0, 1.0/24.0, -0.5};
  __m128d a = _mm_set1_pd(S[0]), b = _mm_set1_pd(C[0]);
  for (int i = 1; i < 8; ++i) {
    a = _mm_add_pd(_mm_mul_pd(a, z), _mm_set1_pd(S[i]));
    b = _mm_add_pd(_mm_mul_pd(b, z), _mm_set1_pd(C[i]));
  }
  a = _mm_add_pd(r, _mm_mul_pd(r, _mm_mul_pd(z, a)));
  b = _mm_add_pd(_mm_set1_pd(1.0), _mm_mul_pd(z, b));
  const __m128i q = _mm_castpd_si128(t);
  const __m128i odd32 = _mm_cmpeq_epi32(_mm_and_si128(q, _mm_set1_epi64x(1)), _mm_set1_epi64x(1));
  const __m128d odd = _mm_castsi128_pd(_mm_shuffle_epi32(odd32, _MM_SHUFFLE(2, 2, 0, 0)));
  __m128d s = _mm_or_pd(_mm_and_pd(odd, b), _mm_andnot_pd(odd, a));
  __m128d c = _mm_or_pd(_mm_and_pd(odd, a), _mm_andnot_pd(odd, b));
  const __m128i sign_s = _mm_slli_epi64(_mm_and_si128(q, _mm_set1_epi64x(2)), 62);
  const __m128i sign_c = _mm_slli_epi64(_mm_and_si128(_mm_add_epi64(q, _mm_set1_epi64x(1)), _mm_set1_epi64x(2)), 62);
  *sn = _mm_xor_pd(s, _mm_castsi128_pd(sign_s));
  *cs = _mm_xor_pd(c, _mm_castsi128_pd(sign_c));
}
#endif

// y[i] = exp(x[i] * scale)
inline void exp_array(const double *x, double scale, double *y, int n) {
  int i = 0;
#if defined(__SSE2__)
  const __m128d s = _mm_set1_pd(scale);
  for (; i + 2 <= n; i += 2) _mm_storeu_pd(y + i, exp2d(_mm_mul_pd(_mm_loadu_pd(x + i), s)));
  if (i < n) { _mm_store_sd(y + i, exp2d(_mm_set1_pd(x[i] * scale))); ++i; }
#endif
  for (; i < n; ++i) y[i] = exp(x[i] * scale);
}

// y[i] = log(x[i]) / 2, x positive
inline void half_log_array(const double *x, double *y, int n) {
  int i = 0;
#if defined(__SSE2__)
  const __m128d h = _mm_set1_pd(0.5), least = _mm_set1_pd(1e-300);
  for (; i + 2 <= n; i += 2) _mm_storeu_pd(y + i, _mm_mul_pd(log2d(_mm_max_pd(_mm_loadu_pd(x + i), least)), h));
  if (i < n) { _mm_store_sd(y + i, _mm_mul_pd(log2d(_mm_max_pd(_mm_set1_pd(x[i]), least)), h)); ++i; }
#endif
  for (; i < n; ++i) y[i] = log(x[i]) / 2.0;
}

// out[i] = exp(in[i][0] / size) * (cos(in[i][1] / size), sin(in[i][1] / size))
inline void polar_array(const double (*in)[2], double size, double (*out)[2], int n) {
  for (int i = 0; i < n; ++i) {
#if defined(__SSE2__)
    const int j = i + 1 < n ? i + 1 : i;
    const __m128d s = _mm_set1_pd(size), A = _mm_loadu_pd(in[i]), B = _mm_loadu_pd(in[j]);
    const __m128d e = exp2d(_mm_div_pd(_mm_unpacklo_pd(A, B), s));
    __m128d sn, cs;
    sincos2d(_mm_div_pd(_mm_unpackhi_pd(A, B), s), &sn, &cs);
    sn = _mm_mul_pd(sn, e); cs = _mm_mul_pd(cs, e);
    _mm_storeu_pd(out[i], _mm_unpacklo_pd(cs, sn));
    if (j != i) _mm_storeu_pd(out[j], _mm_unpackhi_pd(cs, sn));
    i = j;
#else
    const double e = exp(in[i][0] / size);
    out[i][0] = e * cos(in[i][1] / size); out[i][1] = e * sin(in[i][1] / size);
#endif
  }
}
}
#endif
