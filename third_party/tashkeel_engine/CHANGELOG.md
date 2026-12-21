# Changelog

All notable improvements and fixes to **BARQ** are documented in this file.

## [2026-12-20] — Streaming Loader, Compact Cache & Classical Orthography

### Added
- **Parallel Streaming Model Container (`TASH_COMP_DEFLATE_PF_PAR = 4`):** Extended `cpp/include/tashkeel/tash_prefilter.hpp` and `cpp/include/tashkeel/format.hpp` with a 9-chunk section-aligned parallel streaming container (`TPF_CANDS_V5_REP_LP_SLICE` and `TPF_CORE_BG_8B`, `CRC-32 0x3658CD07`, `12,503,684` raw bytes). Chunk `0` (header and `word_meta`) decodes first, while worker threads inflate and unfilter remaining chunks directly into the final buffer before releasing the file mapping prior to concurrent IEEE CRC-32 verification; full backward compatibility is preserved for previous `.tash` containers.
- **Lossless Split-Alt Core Bigrams (`CoreBg8B`):** Added `V7F_COMPACT_CORE_BG_8B` (`8 B` aligned main entries carrying an inline bit-15 `has_alt` flag plus `4 B` sparse alternate entries indexed via `rank256_popcnt`), reducing raw image size by **`361 KB`** (`1,636,716` -> `1,275,236` bytes across `130,589` entries and `35,623` alternates) while keeping lookups bit-exact and skipping the alternate bitmap fetch on `72.7%` of hits.

### Improved
- **Memory Footprint & Load Latency:** Replaced upfront per-thread candidate pool allocation with a compact `4,096 × 2` lazy-grown bulk-copied candidate cache (`std::memcpy`), cutting standalone `barq.exe` steady working-set RAM by **`-35.2%`** (`28.07 MB` -> **`18.20 MB`**; private RAM **`-40.4%`**, `24.58 MB` -> **`14.66 MB`**), peak load RAM by **`-18.9%`** (`33.85 MB` -> **`27.46 MB`**), and warm load time by **`-18.9%`** (`30.96 ms` -> **`25.10 ms`** median).
- **CPU Throughput:** Improved multi-threaded throughput via compact L2/L3-friendly candidate caching, inline `CoreBg8B` alt-flag short-circuiting, and fast-path emission style checks — reaching **`257,894` words/s** (`4T` CLI, **`+2.99%`**) and **`329,326` words/s** (`8T` CLI, **`+2.74%`**, `85K–88K` words/s `1T`).
- **Accuracy & Orthography Consistency:**
  - **Fadel (Parquet, `43,652` words):** DER `4.683%` -> **`2.963%`**, WER `14.231%` -> **`7.791%`**, WER (No-End) `11.688%` -> **`4.893%`**, I'rab error `4.185%` -> **`4.183%`**.
  - **AliOsm Test (`107,276` words):** DER `4.016%` -> **`2.435%`**, WER `13.094%` -> **`7.286%`**, WER (No-End) `10.300%` -> **`4.119%`**, I'rab error `4.025%` -> **`4.024%`**.
  - **WikiNews 2014 (`16,206` words):** DER `3.175%` -> **`3.141%`**, WER `11.749%` -> **`11.669%`** (Multi-ref DER `3.084%` -> **`3.049%`**, WER `11.465%` -> **`11.385%`**).
  - **WikiNews 2024 (Conv-Neutral, `9,082` words):** DER `2.091%` -> **`2.064%`**, WER `8.346%` -> **`8.236%`**.
  - **I'rab Gold Test (`18,912` words, MSA + Tech):** DER `2.695%` -> **`2.630%`**, WER `10.866%` -> **`10.549%`** (MSA WER `11.110%` -> **`10.756%`**, Tech WER `10.629%` -> **`10.347%`**).
  - **Grammar Stress Suite (`757` words):** DER `2.036%` -> **`1.829%`**, WER `7.001%` -> **`6.341%`**.
  - **Tigre Val-5k / Test-5k (`BARQ_STYLE_LUNAR_SUKUN_STRIP`):** Val WER `11.766%` -> **`11.452%`** (I'rab `5.051%`), Test WER `11.969%` (I'rab `5.060%` -> **`5.058%`**).
- **Cross-Platform Builds:** Rebuilt Windows x64 (`/O2 /Ob3 /Oi /Ot /GL /arch:AVX2 /LTCG /MT`, zero external DLL dependencies), Linux x86-64 (`-march=x86-64-v3 -O3 -flto` 2-stage PGO), and Android NDK r27c (`arm64-v8a`, `armeabi-v7a`, `x86_64`, 16 KB page-aligned, `c++_static`, `14` JNI symbols) with **0 C++ compiler warnings** and bit-exact Windows/Linux `SHA-256` output parity (`999cbf052583451562de5b58b10f7d369a86dd314796523f0080247dd46b0102`).

### Fixed
- Unified default lunar-lam sukun (`الْ`) consistency across classical and modern registers at emission while preserving `BARQ_STYLE_LUNAR_SUKUN_STRIP` opt-out.
- Added high-precision `مِنْ` -> `مَنْ` disambiguation after `أَوَّل / وَأَوَّل / فَأَوَّل` and before `لَا / لَيْسَ / لَيْسَتْ / قَدْ / لَنْ` without altering broader verb heuristics.

## [2026-12-02]

### Added
- **Parallel Multi-Chunk Model Container (`TASH_COMP_DEFLATE_PF_MT = 3`):** Extended `cpp/include/tashkeel/tash_prefilter.hpp` with 4-chunk Zopfli-compressed payloads decoded in parallel across CPU cores, alongside lossless compact representations (`WordMeta3B`, dictionary-coded valency, 2-level bucketed 32-bit core bigrams, sparse neural word-to-row bitmap, and candidate repeat/delta-logprob coding) with concurrent IEEE CRC-32 (`0xC11B2CCF`) verification and full backward compatibility with previous `.tash` containers.
- **Per-Call Thread-Safe Options API:** Added `BarqOptions` (`barq_diacritize_ex`, `barq_diacritize_into_ex`, `barq_diacritize_batch_ex`) supporting `preserve_input_diac`, `restore_spelling`, and orthography `style_flags` per call across C, Python (`python/tashkeel_py.py`), and Android JNI (`android/barq.java`, expanding verified JNI exports from `9` to `14` symbols).
- **Expanded Lexicon & Regression Test Suite:** Expanded total indexed vocabulary by **`+17,645` entries** (`355,087` -> **`372,732`** words) and expanded `tests/test_barq.py` from `5` to **`10` tests** covering per-call thread safety, UTF-16/emoji parity, `style_flags`, diptotes, `preserve_input_diac`, and morphological/syntactic regression guards.

### Improved
- **Model Footprint, Memory & Load Latency:**
  - Shrank `models/barq.tash` to **`5.12 MB`** (`5,373,121` bytes, **`-2.55%`** vs `5.26 MB` despite `+17,645` new vocabulary entries) with lossless bit-exact inference.
  - Cut warm model load time by **`2.20×`** (`61.5 ms` -> **`27.95 ms`** median; `28.53 ms` first load) via parallel 4-chunk decompression and lazy OOV/morphology tree initialization.
  - Reduced steady working-set RAM by **`-38.7%`** (`30.77 MB` -> **`18.87 MB`**) and peak load RAM by **`-39.6%`** (`58.62 MB` -> **`35.41 MB`**).
- **CPU Throughput:** Added a persistent worker thread pool for multi-threaded batch calls, fused neural activation/quantization kernels, unrolled 256-bit superblock popcount rank (`rank256_popcnt`), and separated cold post-pass routines (`BARQ_NOINLINE`) with early surface pre-gates — reaching **`201,292` words/s** (`8T` CLI, 534K corpus), **`229,067` words/s** (`8T` CLI, mixed Arabic), and **`304,253` words/s** (`8T` Python DLL, mixed Arabic; **`78,626` words/s** `1T`).
- **Accuracy:**
  - **Unified 5-Set (`157,866` words):** DER `3.881%` -> **`3.740%`**, WER `13.539%` -> **`13.053%`**, I'rab error `6.034%` -> **`5.575%`**.
  - **Unified 6-Set (`201,518` words):** DER `4.062%` -> **`3.930%`**, WER `13.756%` -> **`13.308%`**, I'rab error `5.696%` -> **`5.274%`**.
  - **MSA 3-Set:** DER `4.483%` -> **`4.176%`**, WER `17.856%` -> **`16.653%`** (`-1.203`), I'rab error `8.078%` -> **`7.032%`** (`-1.046`).
  - **WikiNews 2014 (`16,206` words):** DER `3.496%` -> **`3.175%`**, WER `13.045%` -> **`11.749%`**, I'rab error `8.830%` -> **`7.695%`**.
  - **I'rab Gold Test (`18,912` words, MSA + Tech):** DER `2.798%` -> **`2.695%`**, WER `11.210%` -> **`10.866%`**, I'rab error `3.395%` -> **`3.093%`**.
  - **Grammar Stress Suite:** DER `2.626%` -> **`2.036%`**, WER `8.322%` -> **`7.001%`**, I'rab error `5.020%` -> **`3.831%`**.
- **Cross-Platform Builds:** Rebuilt Windows x64 (`/O2 /Ob3 /Oi /Ot /GL /arch:AVX2 /LTCG /MT`, zero external DLL dependencies), Linux x86-64 (`-march=x86-64-v3 -O3 -flto` 2-stage PGO), and Android NDK r27c (`arm64-v8a`, `armeabi-v7a`, `x86_64`, 16 KB page-aligned, `c++_static`, `14` JNI symbols) with **0 C++ compiler warnings** and bit-exact Windows/Linux `SHA-256` output parity.

### Fixed
- Hardened 32-bit (`armeabi-v7a`) container/offset bounds checks using `uint64_t` arithmetic, fixed `tiny_inflate.hpp` bit-buffer refill (`cnt < 56`), strict UTF-8 continuation-byte and `<= 0x10FFFF` validation, process-wide monotonic cache epochs (`thread_local` ABA fix), and synchronized Android asset extraction (`ASSET_EXTRACT_LOCK`).
- Fixed Arabic morphological and syntactic invariants without perturbing trained model features: vocative `اللَّهُمَّ`, hamza-plus-pronoun vowel harmony (`ـائ/ـاؤ/ـاء` + attached pronouns), `مِنْ` vs `مَنْ` disambiguation (guarded against intervening digits, comparative `إِلَيَّ مِنْ`, and suffixed stems), sound feminine plural (`ـات`) accusative/genitive kasra including 4-letter stems (`قُوَّاتِ` / `قُوَّاتٍ`), decade (`20..90`) final fatha with foreign-word sukun guard, 31 zero-homograph proper diptotes, Form V passive `تُوُفِّيَ`, and emission-stage harakat hygiene.

## [2026-12-02]

### Added
- **Lossless Pre-Filtered Container (`TPF2`):** Added `cpp/include/tashkeel/tash_prefilter.hpp` (`TASH_COMP_DEFLATE_PF = 2`) featuring columnar Structure-of-Arrays (SoA) layout, delta-encoded Dual-FST and core-bigram keys, sparse word-ID mapping, and on-load reconstruction of derived offsets and popcount superblocks with full IEEE CRC-32 (`0x1F0F799B`) verification and zero external runtime dependencies.
- **Native Batch C API:** Added `barq_diacritize_batch` / `tashkeel_diacritize_batch` and integrated them into `python/tashkeel_py.py::diacritize_lines`.
- **Overlay Lexicon Coverage:** Added `+4,361` entries to the overlay FST (bringing total indexed vocabulary from `350,726` to `355,087` words across Classical Arabic, MSA, and technical terms).

### Improved
- **Model Footprint:** Shrank `models/barq.tash` by **`21.8%`** (`6.72 MB` -> **`5.26 MB`**, `5,513,928` bytes) bit-identically with zero accuracy change.
- **Accuracy (zero regressions across all benchmarks):**
  - **Unified 5-Set (`156,857` words):** DER `3.973%` -> **`3.882%`**, WER `13.837%` -> **`13.517%`**, I'rab error `6.287%` -> **`6.011%`**.
  - **Unified 6-Set (`200,509` words):** DER `4.150%` -> **`4.064%`**, WER `14.032%` -> **`13.739%`**, I'rab error `5.932%` -> **`5.677%`**.
  - **I'rab Gold Test (`18,912` words, MSA + Tech):** DER `3.208%` -> **`2.798%`**, WER `12.442%` -> **`11.210%`**, I'rab error `3.823%` -> **`3.395%`** (Tech subset DER `3.313%` -> **`2.765%`**).
- **CPU Throughput:** Replaced the AVX2 INT8 GEMM kernel with a zero-spill `2 × 4` tile and vectorized 4-row horizontal reduction (`hsum4_epi32`), added 4-row tiling on ARM64 NEON, and switched `Diacritizer::diacritize_lines` to dynamic atomic work-stealing — reaching **`167,816` words/s** (`8T` CLI, 534K corpus), **`157,764` words/s** (`8T` CLI, mixed Arabic), and **`158,050` words/s** (`8T` Python) with `65–80 ms` load time.
- **Cross-Platform Builds:** Rebuilt and verified Windows Hardware-PGO AVX2, Linux (`x86-64-v3 -O3 -flto`), and Android NDK r27c (`arm64-v8a`, `armeabi-v7a`, `x86_64`, 16 KB page-aligned, `c++_static`, 9 JNI symbols).

### Fixed
- Disallowed tanween on definite `الـ`-prefixed nouns and hardened grammatical invariants (`0` violations).
- Refined VSO clause tracking for Form I and geminate past verbs, direct-object protection, diptote (*mamnu' min al-sarf*) handling (`آخَرَ`, classical proper diptotes, `الآنَ`), construct-state (*idafa*) and vocative (*nida'*) case endings, `إنّ` pronoun/tanween behavior, kunya and `-wayh` guards, and Form II/IV imperfect and passive verb disambiguation.
- Corrected high-frequency technical and modern lexical priors (`وِينْدُوز`, `أَنْدْرُويْد`, `مَلَفَّات`/`الْمَلَفَّات`, `الْإِلِكْتِرُونِيّ`).
- Updated `tests/test_barq.py` for seamless Windows/Linux CLI discovery and `TPF2` container validation.

## [2026-11-28] — Initial Release
- Initial public release of BARQ (`350,726` indexed words, `LightningBiIrab` quantized neural model, `6.72 MB` `models/barq.tash`, prebuilt Linux/Windows/Android binaries, Python/Java/C/C++17 APIs, architecture documentation, and C/Python test suites).
