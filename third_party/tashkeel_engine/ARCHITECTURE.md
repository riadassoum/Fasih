# BARQ Architecture & Model Format

This document describes the internal execution pipeline, the `TZSH`/`TASH` binary model format, and the `LightningBiIrab` neural model used by BARQ.

---

## 1. Execution Pipeline

The C++ entry points are `Diacritizer::diacritize` and `Diacritizer::diacritize_lines` (`cpp/include/tashkeel/diacritizer.hpp`), backed by a persistent lock-coordinated `WorkerPool` for multi-threaded batch calls. The C API (`cpp/include/tashkeel/tashkeel.h`) exposes `barq_diacritize`, `barq_diacritize_into`, and `barq_diacritize_batch`, plus per-call thread-safe variants `barq_diacritize_ex`, `barq_diacritize_into_ex`, and `barq_diacritize_batch_ex` accepting `BarqOptions` (`BARQ_OPT_RESTORE_SPELLING`, `BARQ_OPT_PRESERVE_INPUT_DIAC`, and orthography `style_flags`), alongside `tashkeel_*` aliases and `14` verified Android JNI exports (`cpp/src/jni_bridge.cpp`). Inference is stateless with respect to the loaded model, using thread-local scratch buffers and process-wide monotonic cache epochs (`next_global_cache_epoch()`) to prevent ABA cache aliasing across recreated engine instances.

```text
UTF-8 Input Text
   |
   v
[1. Lexer & Symbol Mapper]  (arabic_utf8.hpp)
   |  - Strict UTF-8 continuation-byte & <= 0x10FFFF validation
   |  - Strips/normalizes transient marks; captures optional input harakat
   |    for preserve_input_diac; tracks punctuation boundaries (BK_HARD,
   |    BK_COMMA, BK_OPEN, BK_CLOSE, BK_OTHER) and digit context
   |  - Maps Arabic base letters (0..36, plus 37 for non-standard) -> uint8_t[]
   v
[2. Surface & Particle Analyzer]  (arabic_grammar.hpp + particles_table.inc)
   |  - 1,024-slot open-addressing FNV-1a table -> 28 particle classes (NUM_PARTICLES = 28)
   |  - Proclitic segmentation and verb-prefix heuristics
   v
[3. Dual-FST & Morphological Lattice Builder]  (bit_fst.hpp + diacritizer.cpp)
   |  - Lookup across Primary FST (348,291 words) + Overlay FST (+24,441 words,
   |    372,732 total) using unrolled 256-bit superblock popcount (rank256_popcnt)
   |  - WordMeta3B (WordMetaV9Compact: 32-word block base + 3 B/word metadata)
   |  - Relaxed Alef/Hamza/Teh-Marbuta fallback with compact 2-way 4,096-set
   |    lazy-grown bulk-copied candidate cache (words <= 20 chars)
   |  - Morphological analyzer: proclitics + 12 attached suffixes (SUFFIXES[12])
   |  - Lazily initialized Split-BFS compact GBDTs: OOV (1,275 trees) + Morph (384 trees)
   |  - Syntactic case-ending expansion (MAX_CANDS = 24 -> pruned to beam_k_lim = 10)
   v
[4. Neural I'rab Inference (LightningBiIrab)]  (neural_irab.hpp)
   |  - Sparse word-to-row bitmap lookup (16,383 nonzero rows over 372,732 vocab
   |    via rank256_popcnt) + 4x hash_emb[32] + proj(dense[48]+part[16]+pos[16])[32]
   |  - 3 x (fused Dilated Depthwise Conv1D + quantize, fused Bi-GLRU + quantize,
   |    fused FFN + ReLU6/quantize) in O(L) time, chunks <= 256 tokens
   |  - Scores end[15], fam[5], tan[2], pron[4] log-probabilities & CRF transitions
   v
[5. Syntactic Viterbi, Pass-2 Core2 & Separated Grammar/Post-Rules]  (diacritizer.cpp)
   |  - Evaluates structural transitions (24-role matrix, CoreBg8B 2-level bucketed
   |    split-alt table with inline bit-15 has_alt flag, ValencyDict, ExtraCore,
   |    Arabic grammar constraints)
   |  - Tracks structural SynState hypotheses (depth, idafa, pp, head/prev NP family)
   |  - Pass-2 Core2 GBDT refinement (410 trees, 80 features, lockstep branch-and-bound
   |    pruning + within-group stem ranking + AVX2/NEON SIMD traversal)
   |  - Separated BARQ_NOINLINE apply_pass2_grammar and apply_post_rules (early last_s
   |    pre-gates; morphological/syntactic invariants applied without perturbing trained
   |    model features)
   |  - Emission-stage harakat hygiene, default lunar-lam sukun (opt-out via
   |    BARQ_STYLE_LUNAR_SUKUN_STRIP), preserve_input_diac, style_flags & UTF-8 output
   v
Diacritized UTF-8 Output
```

---

## 2. Binary Model Format (`models/barq.tash`, `5,374,727` bytes / `5.13 MB`)

### 2.1 Outer `TZSH` Compressed Container

To reduce package and APK size and accelerate load time without requiring an external `zlib` dependency, `models/barq.tash` wraps the runtime image in a 16-byte `TZSH` container (`CompressedFileHeader` in `cpp/include/tashkeel/format.hpp`):

| Field | Type | Value in `barq.tash` | Notes |
|---|---|---|---|
| `magic` | `uint32_t` | `0x48535A54` (`"TZSH"` in little-endian) | Lossless compressed container identifier |
| `method` | `uint16_t` | `4` (`TASH_COMP_DEFLATE_PF_PAR`) | 9 section-aligned Zopfli-15 `TPF2` substreams inflated and unfiltered in parallel directly into the final buffer; backward-compatible with `3` (`TASH_COMP_DEFLATE_PF_MT`), `2` (`TASH_COMP_DEFLATE_PF`), and `1` (`TASH_COMP_DEFLATE`) |
| `flags` | `uint16_t` | `9` | Chunk count; followed by `9` x 8-byte `CompressedChunkEntry` (`comp_size`, `uncomp_size`) records |
| `uncompressed_size` | `uint32_t` | `12,503,684` bytes | Exact inner `.tash` image size |
| `crc32` | `uint32_t` | `0x3658CD07` | Verified concurrently via slice-by-8 IEEE CRC-32 overlapping tree/table binding |

At load time, chunk `0` (header and `word_meta`) is inflated and unfiltered first using `tiny_inflate_raw` (`cpp/include/tashkeel/tiny_inflate.hpp`, using `cnt < 56` bit-buffer refill and an 11-bit canonical Huffman LUT `INFLATE_LUT_BITS = 11`) and `unfilter_tash_chunk` (`cpp/include/tashkeel/tash_prefilter.hpp`). Up to 4 worker threads then decode chunks `1..8` (including sliced candidate streams `TPF_CANDS_V5_REP_LP_SLICE`, `TPF_CORE_BG_8B`, `TPF_WORD_META_3B`, `TPF_VALENCY_DICT`, and `TPF_SPARSE_W2R`) directly into the final image, each holding only one bounded scratch buffer. Immediately after workers join, BARQ unmaps the compressed file (`unload()`) and verifies `crc32_ieee(...) == ch->crc32` concurrently before finalizing. Header and section bounds are validated with `uint64_t` arithmetic for 32-bit (`armeabi-v7a`) safety. Uncompressed raw `.tash` images can also be loaded directly via read-only memory mapping (`mmap` on POSIX, `CreateFileMapping` on Windows) without extra heap allocation.

### 2.2 Inner `TASH` Section Layout (`356`-Byte `FileHeaderV9`)

Header metadata: `magic = 0x48534154` (`"TASH"`), `version = 9`, base `flags = 0x001F`, `v7_flags = 0x0140` (`V7F_VALENCY_DICT | V7F_COMPACT_CORE_BG_8B`), `v8_flags = 0x0003`, `v9_flags = 0x002F` (`V9F_COMPACT_META_3B | V9F_DUAL_FST | ...`).

| Section | Offset (Bytes) | Size / Count | Encoding & Structural Notes |
|---|---|---|---|
| `fst_blob` | `360` | `2,730,349` B | Dual-FST: Primary FST (`348,291` words, `2,376,245` B) + Overlay FST (`+24,441` words, `354,093` B); 38-symbol bitmask + unrolled `rank256_popcnt` superblocks |
| `word_meta` | `2,730,712` | `1,164,788` B (`11,648` x `4` B bases + `372,732` x `3` B) | `WordMetaV9Compact` (`WordMeta3B`: 32-word block `cand_start` bases + `local_off`, packed `word_len`/`cand_count`, `role_flags`) |
| `candidates` | `3,895,504` | `804,664` x `5` B (`4,023,320` B) | `WordCandidateV5` (`20`-bit `core_offset`, `4`-bit `ending_id`, `4`-bit `flags`, `12`-bit `log_prob_q`; sliced repeat-core/delta-`log_prob_q` pre-filtered on disk) |
| `core_pool` | `7,918,824` | `144,968` B | 4-bit nibble-packed deduplicated core diacritic sequences (`DIAC_NONE..DIAC_SHADDA_KASRATAN`) |
| `trans_matrix` | `8,063,792` | `129,600` x `int16_t` (`259,200` B) | First-order `(24 prev_role x 15 prev_end) x (24 curr_role x 15 curr_end)` transition matrix |
| `oov_trees` | `8,322,992` | `616,368` B (`1,275` trees) | Split-BFS compact GBDT (`15` classes, `152,813` nodes, lazy fast-tree build on first OOV, AVX2/NEON batched traversal) |
| `morph_trees` | `8,939,360` | `95,248` B (`384` trees) | Compact 4-byte packed stem morphology GBDT (`12` `MorphClass` classes, `23,424` nodes, lazy fast-tree build on first morphological fallback) |
| `weights` | `9,034,608` | `13` x `int32_t` (`52` B) | `[900, 800, 1475, 1200, 0, 300, 400, 200, 450, 250, 2400, 1000, 400]` |
| `valency` | `9,034,664` | `558,208` B | `ValencyDict`: sparse 64-bit bitmap + `rank256_popcnt` superblocks + `19,054`-entry 32-bit `ValencyInfo` dictionary + `214,776` x `uint16_t` indices |
| `core_bg` | `9,592,872` | `1,275,236` B (`130,589` entries, `35,623` alt) | `CoreBg8B`: 2-level bucket index (`1,025` x `uint32_t` super-offsets + `65,537` x `uint8_t` local offsets) + `8`-byte aligned `CompactCoreBgMain8` (`key32` + `best_core_h` + `best_bonus` with inline bit-15 `has_alt`) + sparse `rank256_popcnt` bitmap + `4`-byte `CompactCoreBgAlt4` |
| `v7_weights` | `10,868,112` | `12` x `int32_t` (`48` B) | `[700, 1675, 1900, 950, 800, 900, 925, 0, 300, 6450, 0, 50]` |
| `extra_core` | `10,868,160` | `68,682` B (`2,162` entries) | Sparse bitmap + `rank256_popcnt` superblocks + packed alternate core stem forms across `1,780` multi-reading words |
| `core2_trees` | `10,936,848` | `414,224` B (`410` trees, `103,142` nodes) | Pass-2 `80`-feature Core disambiguation GBDT (`2` classes, lockstep branch-and-bound pruned) |
| `v8_weights` | `11,351,072` | `3` x `int32_t` (`12` B) | `[1000, 0, 0]` |
| `neural_irab` | `11,351,104` | `1,152,580` B | `NRAB` v2 binary weights (`1,018,427` trainable params, 64-byte aligned tensors, `NRAB_FLAG_SPARSE_W2R = 1` sparse word-to-row bitmap) |
| `v9_weights` | *(inline in hdr)* | `8` x `int32_t` (`32` B) | `[3800, 2400, 700, 1200, 800, 0, 200, 900]` |

---

## 3. `LightningBiIrab` Neural Architecture

`NeuralIrabModel` (`cpp/include/tashkeel/neural_irab.hpp`) runs in $O(L)$ time over chunks of up to `256` tokens (`CHUNK_STRIDE = 224`) with model width `D = 96`:

1. **Hybrid Token Representation (`D = 96`):**
   - **Word Embedding (`D_WORD = 32`):** Sparse word-to-row lookup (`NRAB_FLAG_SPARSE_W2R`: 64-bit bitmap of `5,824` words + `1,456` superblocks + `rank256_popcnt` + `16,383` x `uint16_t` nonzero row IDs) mapping `372,732` vocab IDs into `16,384` quantized `int8` rows (`* word_emb_scale_`).
   - **4-Hash Subword Embedding (`D_HASH = 32`):** Sum of 4 morphological n-gram hash lookups over `8,192` `int8` rows (`* hash_emb_scale_`), providing fallback coverage on rare and OOV tokens.
   - **Surface & Syntactic Feature Projection (`D_FEAT = 32`):** Concatenates `48` dense features (candidate priors, distances to clause/sentence boundaries, proclitic/suffix/OOV/feminine/diptote/adjectival/particle flags, and `ValencyInfo` statistics) with `part_emb[32][16]` and `pos_emb[16][16]` (`80` dims total), projected via `FP32 Linear(80 -> 32)` + `ReLU6`.
2. **3-Layer Contextual Backbone (`n_layers = 3`, dilations `1, 2, 4`):**
   - **Local Morphological Block:** `RMSNorm` -> fused `dw_conv_dilated_quantize_u8` (`k = 5, dil in {1, 2, 4}` + `ReLU6` + `uint8` quantization) -> Pointwise `QuantLinear(96 -> 96)` + Residual.
   - **Global Syntactic Block (`Bi-GLRU`):** `RMSNorm` -> `glru_in (96 -> 192)` split into `[u_fwd(48), u_bwd(48), g_fwd(48), g_bwd(48)]` -> fused `bi_glru_sweep_quantize_u8` evaluating forward and backward gated recurrences directly in `YMM` (`AVX2`) or `Q` (`ARM64 NEON`) registers:
     - `a_t = 0.96 * (0.5 + 0.5 * g_t / (1 + |g_t|))`
     - `h_t = a_t * h_{t-1} + (1 - a_t) * u_t`
     - `y_t = ReLU6(h_t)` (quantized directly to `uint8`)
     - Followed by `glru_out (96 -> 96)` + Residual.
   - **Feed-Forward Block:** `RMSNorm` -> `QuantLinear(96 -> 192)` + fused `relu6_quantize_u8` -> `QuantLinear(192 -> 96)` + Residual.
3. **Quantization & Fused Tiled SIMD Kernels:**
   - Linear weights are QAT-clamped to `int8` `[-64, 63]` (preventing signed `pmaddubsw` 16-bit overflow on `AVX2` and executing via `vmlal_s16` on `ARM64 NEON`), with precomputed `zp_sum[r] = 128 * sum_k w[r, k]`.
   - Activations are dynamically quantized per token to `uint8` (`x_u8 = round(127 * x / max_abs) + 128`) using fused `rmsnorm_quantize_u8`, `relu6_quantize_u8`, `dw_conv_dilated_quantize_u8`, `bi_glru_sweep_quantize_u8`, and `quantize_nonneg_u8`.
   - `qlinear_batch_preq_impl` (specialized on `ACCUM_RES`) tiles `2 tokens x 4 output rows` simultaneously on AVX2 (`4 output rows` on ARM64 NEON) to eliminate register spilling and reduce weight loads, paired with `fast_log_ge1` for fast log-probability scoring.
4. **Multi-Task Heads & Linear-Chain CRF:**
   - Stack-local final `RMSNorm` projects to `end_logp[15]`, `fam_logp[5]`, `tan_logp[2]`, and conditional `pron_logp[4]` (evaluated only when `need_pron` triggers on pronoun-suffix candidates), paired with a learned `15 x 15` `crf_trans` matrix.
