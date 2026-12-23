#include "tashkeel/diacritizer.hpp"
#include "tashkeel/tashkeel.h"
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#ifdef _WIN32
#define BARQ_API __declspec(dllexport)
#else
#define BARQ_API __attribute__((visibility("default")))
#endif

namespace {

inline tashkeel::Diacritizer::RunOptions resolve_run_options(
    const tashkeel::Diacritizer* engine, const BarqOptions* opts) {
    tashkeel::Diacritizer::RunOptions ro = engine->default_run_options();
    if (opts && opts->struct_size >= sizeof(BarqOptions)) {
        ro.restore_spelling = (opts->opt_flags & BARQ_OPT_RESTORE_SPELLING) != 0u;
        ro.preserve_input_diac = (opts->opt_flags & BARQ_OPT_PRESERVE_INPUT_DIAC) != 0u;
        ro.style_flags = opts->style_flags;
    }
    return ro;
}

} // namespace

extern "C" {

BARQ_API void* barq_create(const char* model_path) {
    if (!model_path) return nullptr;
    auto* engine = new tashkeel::Diacritizer();
    if (!engine->load(model_path)) {
        delete engine;
        return nullptr;
    }
    return static_cast<void*>(engine);
}

BARQ_API void barq_destroy(void* handle) {
    delete static_cast<tashkeel::Diacritizer*>(handle);
}

BARQ_API char* barq_diacritize(void* handle, const char* utf8_text, size_t len, size_t* out_len) {
    return barq_diacritize_ex(handle, utf8_text, len, nullptr, out_len);
}

BARQ_API char* barq_diacritize_ex(void* handle, const char* utf8_text, size_t len,
                                   const BarqOptions* opts, size_t* out_len) {
    if (!handle || (!utf8_text && len > 0)) {
        if (out_len) *out_len = 0;
        return nullptr;
    }
    auto* engine = static_cast<tashkeel::Diacritizer*>(handle);
    std::string out = engine->diacritize(utf8_text ? utf8_text : "", len, resolve_run_options(engine, opts));
    char* buf = static_cast<char*>(std::malloc(out.size() + 1));
    if (!buf) {
        if (out_len) *out_len = 0;
        return nullptr;
    }
    if (!out.empty()) std::memcpy(buf, out.data(), out.size());
    buf[out.size()] = '\0';
    if (out_len) *out_len = out.size();
    return buf;
}

BARQ_API int barq_diacritize_into(void* handle, const char* utf8_text, size_t len,
                                  char* out_buf, size_t out_cap, size_t* out_len) {
    return barq_diacritize_into_ex(handle, utf8_text, len, nullptr, out_buf, out_cap, out_len);
}

BARQ_API int barq_diacritize_into_ex(void* handle, const char* utf8_text, size_t len,
                                     const BarqOptions* opts, char* out_buf, size_t out_cap, size_t* out_len) {
    if (!handle || (!utf8_text && len > 0)) {
        if (out_len) *out_len = 0;
        return 0;
    }
    auto* engine = static_cast<tashkeel::Diacritizer*>(handle);
    thread_local std::string tls_out;
    tls_out = engine->diacritize(utf8_text ? utf8_text : "", len, resolve_run_options(engine, opts));
    if (out_len) *out_len = tls_out.size();
    if (!out_buf || tls_out.size() + 1 > out_cap) {
        return 0;
    }
    if (!tls_out.empty()) {
        std::memcpy(out_buf, tls_out.data(), tls_out.size());
    }
    out_buf[tls_out.size()] = '\0';
    return 1;
}

BARQ_API char* barq_diacritize_batch(void* handle, const char* utf8_lines, size_t len,
                                     int num_threads, size_t* out_len) {
    return barq_diacritize_batch_ex(handle, utf8_lines, len, num_threads, nullptr, out_len);
}

BARQ_API char* barq_diacritize_batch_ex(void* handle, const char* utf8_lines, size_t len,
                                        int num_threads, const BarqOptions* opts, size_t* out_len) {
    if (!handle || (!utf8_lines && len > 0)) {
        if (out_len) *out_len = 0;
        return nullptr;
    }
    if (len == 0) {
        char* empty = static_cast<char*>(std::malloc(1));
        if (empty) empty[0] = '\0';
        if (out_len) *out_len = 0;
        return empty;
    }
    auto* engine = static_cast<tashkeel::Diacritizer*>(handle);
    std::vector<std::string> in_lines;
    size_t start = 0;
    for (size_t i = 0; i < len; ++i) {
        if (utf8_lines[i] == '\n') {
            in_lines.emplace_back(utf8_lines + start, i - start);
            start = i + 1;
        }
    }
    in_lines.emplace_back(utf8_lines + start, len - start);

    const size_t n = in_lines.size();
    std::vector<std::string> out_lines(n);
    engine->diacritize_lines(in_lines.data(), out_lines.data(), n, num_threads, resolve_run_options(engine, opts));

    size_t total = (n > 0) ? (n - 1) : 0;
    for (const auto& s : out_lines) total += s.size();
    char* buf = static_cast<char*>(std::malloc(total + 1));
    if (!buf) {
        if (out_len) *out_len = 0;
        return nullptr;
    }
    size_t off = 0;
    for (size_t i = 0; i < n; ++i) {
        if (i > 0) buf[off++] = '\n';
        if (!out_lines[i].empty()) {
            std::memcpy(buf + off, out_lines[i].data(), out_lines[i].size());
            off += out_lines[i].size();
        }
    }
    buf[off] = '\0';
    if (out_len) *out_len = off;
    return buf;
}

BARQ_API void barq_free_str(char* str) {
    std::free(str);
}

BARQ_API uint32_t barq_vocab_size(void* handle) {
    if (!handle) return 0;
    return static_cast<tashkeel::Diacritizer*>(handle)->vocab_size();
}

BARQ_API int32_t barq_get_weight(void* handle, uint32_t id) {
    if (!handle) return 0;
    return static_cast<tashkeel::Diacritizer*>(handle)->weight(id);
}

BARQ_API int barq_set_weight(void* handle, uint32_t id, int32_t value) {
    if (!handle) return 0;
    return static_cast<tashkeel::Diacritizer*>(handle)->set_weight(id, value) ? 1 : 0;
}

BARQ_API void barq_set_restore_spelling(void* handle, int enabled) {
    if (!handle) return;
    static_cast<tashkeel::Diacritizer*>(handle)->set_restore_spelling(enabled != 0);
}

BARQ_API void barq_set_preserve_input_diac(void* handle, int enabled) {
    if (!handle) return;
    static_cast<tashkeel::Diacritizer*>(handle)->set_preserve_input_diac(enabled != 0);
}

BARQ_API void barq_set_core_only(void* handle, int enabled) {
    static_cast<tashkeel::Diacritizer*>(handle)->set_core_only_overrides(enabled != 0);
}

BARQ_API void barq_set_style_flags(void* handle, uint32_t style_flags) {
    if (!handle) return;
    static_cast<tashkeel::Diacritizer*>(handle)->set_style_flags(style_flags);
}

BARQ_API uint32_t barq_get_style_flags(void* handle) {
    if (!handle) return 0;
    return static_cast<tashkeel::Diacritizer*>(handle)->style_flags();
}

BARQ_API uint16_t* barq_diacritize_utf16(void* handle, const uint16_t* in_utf16, size_t code_units, size_t* out_code_units) {
    if (!handle || (!in_utf16 && code_units > 0)) {
        if (out_code_units) *out_code_units = 0;
        return nullptr;
    }
    auto* engine = static_cast<tashkeel::Diacritizer*>(handle);
    thread_local std::string tls_in_u8;
    thread_local std::string tls_out_u8;
    thread_local std::vector<uint16_t> tls_u16;
    tashkeel::utf16_to_utf8_into(in_utf16, code_units, tls_in_u8);
    if (tls_in_u8.empty()) {
        tls_u16.clear();
    } else {
        tls_out_u8 = engine->diacritize(tls_in_u8);
        tashkeel::utf8_to_utf16_into(tls_out_u8, tls_u16);
    }
    uint16_t* buf = static_cast<uint16_t*>(std::malloc((tls_u16.size() + 1) * sizeof(uint16_t)));
    if (!buf) {
        if (out_code_units) *out_code_units = 0;
        return nullptr;
    }
    if (!tls_u16.empty()) std::memcpy(buf, tls_u16.data(), tls_u16.size() * sizeof(uint16_t));
    buf[tls_u16.size()] = 0;
    if (out_code_units) *out_code_units = tls_u16.size();
    return buf;
}

BARQ_API void barq_free_utf16(uint16_t* str) {
    std::free(str);
}

BARQ_API void* tashkeel_create(const char* model_path) { return barq_create(model_path); }
BARQ_API void tashkeel_destroy(void* handle) { barq_destroy(handle); }
BARQ_API char* tashkeel_diacritize(void* handle, const char* utf8_text, size_t len, size_t* out_len) {
    return barq_diacritize(handle, utf8_text, len, out_len);
}
BARQ_API char* tashkeel_diacritize_ex(void* handle, const char* utf8_text, size_t len,
                                      const BarqOptions* opts, size_t* out_len) {
    return barq_diacritize_ex(handle, utf8_text, len, opts, out_len);
}
BARQ_API int tashkeel_diacritize_into(void* handle, const char* utf8_text, size_t len,
                                       char* out_buf, size_t out_cap, size_t* out_len) {
    return barq_diacritize_into(handle, utf8_text, len, out_buf, out_cap, out_len);
}
BARQ_API int tashkeel_diacritize_into_ex(void* handle, const char* utf8_text, size_t len,
                                          const BarqOptions* opts, char* out_buf, size_t out_cap, size_t* out_len) {
    return barq_diacritize_into_ex(handle, utf8_text, len, opts, out_buf, out_cap, out_len);
}
BARQ_API char* tashkeel_diacritize_batch(void* handle, const char* utf8_lines, size_t len,
                                         int num_threads, size_t* out_len) {
    return barq_diacritize_batch(handle, utf8_lines, len, num_threads, out_len);
}
BARQ_API char* tashkeel_diacritize_batch_ex(void* handle, const char* utf8_lines, size_t len,
                                            int num_threads, const BarqOptions* opts, size_t* out_len) {
    return barq_diacritize_batch_ex(handle, utf8_lines, len, num_threads, opts, out_len);
}
BARQ_API void tashkeel_free_str(char* str) { barq_free_str(str); }
BARQ_API uint32_t tashkeel_vocab_size(void* handle) { return barq_vocab_size(handle); }
BARQ_API int32_t tashkeel_get_weight(void* handle, uint32_t id) { return barq_get_weight(handle, id); }
BARQ_API int tashkeel_set_weight(void* handle, uint32_t id, int32_t value) { return barq_set_weight(handle, id, value); }
BARQ_API void tashkeel_set_restore_spelling(void* handle, int enabled) { barq_set_restore_spelling(handle, enabled); }
BARQ_API void tashkeel_set_preserve_input_diac(void* handle, int enabled) { barq_set_preserve_input_diac(handle, enabled); }
BARQ_API void tashkeel_set_core_only(void* handle, int enabled) { barq_set_core_only(handle, enabled); }

BARQ_API void tashkeel_set_style_flags(void* handle, uint32_t style_flags) { barq_set_style_flags(handle, style_flags); }
BARQ_API uint32_t tashkeel_get_style_flags(void* handle) { return barq_get_style_flags(handle); }
BARQ_API uint16_t* tashkeel_diacritize_utf16(void* handle, const uint16_t* in_utf16, size_t code_units, size_t* out_code_units) {
    return barq_diacritize_utf16(handle, in_utf16, code_units, out_code_units);
}
BARQ_API void tashkeel_free_utf16(uint16_t* str) { barq_free_utf16(str); }

}
