#include <jni.h>
#include "tashkeel/diacritizer.hpp"
#include "tashkeel/tashkeel.h"
#include <string>
#include <vector>

#ifndef BARQ_JNI_EXPORT
#define BARQ_JNI_EXPORT extern "C" __attribute__((visibility("default"))) JNIEXPORT
#endif

namespace {

inline bool jstring_to_utf8(JNIEnv* env, jstring s, std::string& out) {
    out.clear();
    if (!s) return false;
    jsize len = env->GetStringLength(s);
    if (len <= 0) return true;
    const jchar* chars = env->GetStringChars(s, nullptr);
    if (!chars) return false;
    tashkeel::utf16_to_utf8_into(reinterpret_cast<const uint16_t*>(chars),
                                 static_cast<size_t>(len), out);
    env->ReleaseStringChars(s, chars);
    return true;
}

inline jstring utf8_to_jstring(JNIEnv* env, const std::string& utf8,
                               std::vector<uint16_t>& tmp_u16) {
    if (utf8.empty()) {
        const jchar empty_jc = 0;
        return env->NewString(&empty_jc, 0);
    }
    tashkeel::utf8_to_utf16_into(utf8, tmp_u16);
    return env->NewString(reinterpret_cast<const jchar*>(tmp_u16.data()),
                          static_cast<jsize>(tmp_u16.size()));
}

} // namespace

extern "C" {

BARQ_JNI_EXPORT jlong JNICALL
Java_com_planetblindtech_barq_barq_nativeCreate(JNIEnv* env, jclass, jstring modelPath) {
    if (!modelPath) return 0;
    std::string path;
    if (!jstring_to_utf8(env, modelPath, path) || path.empty()) return 0;
    auto* engine = new tashkeel::Diacritizer();
    if (!engine->load(path)) {
        delete engine;
        return 0;
    }
    return reinterpret_cast<jlong>(engine);
}

BARQ_JNI_EXPORT void JNICALL
Java_com_planetblindtech_barq_barq_nativeDestroy(JNIEnv*, jclass, jlong handle) {
    delete reinterpret_cast<tashkeel::Diacritizer*>(handle);
}

BARQ_JNI_EXPORT jstring JNICALL
Java_com_planetblindtech_barq_barq_nativeDiacritize(JNIEnv* env, jclass, jlong handle, jstring text) {
    if (!handle || !text) return text;
    auto* engine = reinterpret_cast<tashkeel::Diacritizer*>(handle);
    thread_local std::string tls_in;
    thread_local std::string tls_out;
    thread_local std::vector<uint16_t> tls_u16;
    if (!jstring_to_utf8(env, text, tls_in)) return nullptr;
    if (tls_in.empty()) return text;
    tls_out = engine->diacritize(tls_in);
    return utf8_to_jstring(env, tls_out, tls_u16);
}

BARQ_JNI_EXPORT jstring JNICALL
Java_com_planetblindtech_barq_barq_nativeDiacritizeEx(JNIEnv* env, jclass, jlong handle, jstring text,
                                                      jint optFlags, jint styleFlags) {
    if (!handle || !text) return text;
    auto* engine = reinterpret_cast<tashkeel::Diacritizer*>(handle);
    thread_local std::string tls_in;
    thread_local std::string tls_out;
    thread_local std::vector<uint16_t> tls_u16;
    if (!jstring_to_utf8(env, text, tls_in)) return nullptr;
    if (tls_in.empty()) return text;
    tashkeel::Diacritizer::RunOptions ro;
    ro.restore_spelling = (static_cast<uint32_t>(optFlags) & BARQ_OPT_RESTORE_SPELLING) != 0u;
    ro.preserve_input_diac = (static_cast<uint32_t>(optFlags) & BARQ_OPT_PRESERVE_INPUT_DIAC) != 0u;
    ro.style_flags = static_cast<uint32_t>(styleFlags);
    tls_out = engine->diacritize(tls_in, ro);
    return utf8_to_jstring(env, tls_out, tls_u16);
}

BARQ_JNI_EXPORT jobjectArray JNICALL
Java_com_planetblindtech_barq_barq_nativeDiacritizeBatchThreaded(JNIEnv* env, jclass, jlong handle,
                                                                jobjectArray texts, jint numThreads) {
    if (!handle || !texts) return nullptr;
    jclass str_cls = env->FindClass("java/lang/String");
    if (!str_cls) return nullptr;
    const jsize n = env->GetArrayLength(texts);
    if (n < 0) {
        env->DeleteLocalRef(str_cls);
        return nullptr;
    }
    jobjectArray out_arr = env->NewObjectArray(n, str_cls, nullptr);
    if (!out_arr) {
        env->DeleteLocalRef(str_cls);
        return nullptr;
    }

    std::vector<std::string> in_lines;
    std::vector<size_t> orig_indices;
    in_lines.reserve(static_cast<size_t>(n));
    orig_indices.reserve(static_cast<size_t>(n));

    std::string tmp_u8;
    for (jsize i = 0; i < n; ++i) {
        auto item = static_cast<jstring>(env->GetObjectArrayElement(texts, i));
        if (!item) continue;
        jsize u16_len = env->GetStringLength(item);
        if (u16_len == 0) {
            env->SetObjectArrayElement(out_arr, i, item);
            env->DeleteLocalRef(item);
            continue;
        }
        if (!jstring_to_utf8(env, item, tmp_u8)) {
            env->DeleteLocalRef(item);
            env->DeleteLocalRef(out_arr);
            env->DeleteLocalRef(str_cls);
            return nullptr;
        }
        env->DeleteLocalRef(item);
        orig_indices.push_back(static_cast<size_t>(i));
        in_lines.push_back(std::move(tmp_u8));
    }

    if (!in_lines.empty()) {
        auto* engine = reinterpret_cast<tashkeel::Diacritizer*>(handle);
        std::vector<std::string> out_lines(in_lines.size());
        int nt = static_cast<int>(numThreads);
        if (nt < 0) nt = 0;
        engine->diacritize_lines(in_lines.data(), out_lines.data(), in_lines.size(), nt);
        std::vector<uint16_t> tmp_u16;
        for (size_t k = 0; k < out_lines.size(); ++k) {
            jstring res = utf8_to_jstring(env, out_lines[k], tmp_u16);
            if (!res) {
                env->DeleteLocalRef(out_arr);
                env->DeleteLocalRef(str_cls);
                return nullptr;
            }
            env->SetObjectArrayElement(out_arr, static_cast<jsize>(orig_indices[k]), res);
            env->DeleteLocalRef(res);
        }
    }

    env->DeleteLocalRef(str_cls);
    return out_arr;
}

BARQ_JNI_EXPORT jobjectArray JNICALL
Java_com_planetblindtech_barq_barq_nativeDiacritizeBatch(JNIEnv* env, jclass cls, jlong handle, jobjectArray texts) {
    return Java_com_planetblindtech_barq_barq_nativeDiacritizeBatchThreaded(env, cls, handle, texts, 0);
}

BARQ_JNI_EXPORT jint JNICALL
Java_com_planetblindtech_barq_barq_nativeVocabSize(JNIEnv*, jclass, jlong handle) {
    if (!handle) return 0;
    return static_cast<jint>(reinterpret_cast<tashkeel::Diacritizer*>(handle)->vocab_size());
}

BARQ_JNI_EXPORT jboolean JNICALL
Java_com_planetblindtech_barq_barq_nativeHasNeuralIrab(JNIEnv*, jclass, jlong handle) {
    if (!handle) return JNI_FALSE;
    return reinterpret_cast<tashkeel::Diacritizer*>(handle)->has_v9_neural() ? JNI_TRUE : JNI_FALSE;
}

BARQ_JNI_EXPORT jint JNICALL
Java_com_planetblindtech_barq_barq_nativeGetWeight(JNIEnv*, jclass, jlong handle, jint id) {
    if (!handle || id < 0) return 0;
    return static_cast<jint>(
        reinterpret_cast<tashkeel::Diacritizer*>(handle)->weight(static_cast<uint32_t>(id)));
}

BARQ_JNI_EXPORT jboolean JNICALL
Java_com_planetblindtech_barq_barq_nativeSetWeight(JNIEnv*, jclass, jlong handle, jint id, jint value) {
    if (!handle || id < 0) return JNI_FALSE;
    return reinterpret_cast<tashkeel::Diacritizer*>(handle)->set_weight(
               static_cast<uint32_t>(id), static_cast<int32_t>(value))
               ? JNI_TRUE
               : JNI_FALSE;
}

BARQ_JNI_EXPORT void JNICALL
Java_com_planetblindtech_barq_barq_nativeSetRestoreSpelling(JNIEnv*, jclass, jlong handle, jboolean enabled) {
    if (!handle) return;
    reinterpret_cast<tashkeel::Diacritizer*>(handle)->set_restore_spelling(enabled == JNI_TRUE);
}

BARQ_JNI_EXPORT void JNICALL
Java_com_planetblindtech_barq_barq_nativeSetPreserveInputDiac(JNIEnv*, jclass, jlong handle, jboolean enabled) {
    if (!handle) return;
    reinterpret_cast<tashkeel::Diacritizer*>(handle)->set_preserve_input_diac(enabled == JNI_TRUE);
}

BARQ_JNI_EXPORT void JNICALL
Java_com_planetblindtech_barq_barq_nativeSetStyleFlags(JNIEnv*, jclass, jlong handle, jint styleFlags) {
    if (!handle) return;
    reinterpret_cast<tashkeel::Diacritizer*>(handle)->set_style_flags(static_cast<uint32_t>(styleFlags));
}

BARQ_JNI_EXPORT jint JNICALL
Java_com_planetblindtech_barq_barq_nativeGetStyleFlags(JNIEnv*, jclass, jlong handle) {
    if (!handle) return 0;
    return static_cast<jint>(reinterpret_cast<tashkeel::Diacritizer*>(handle)->style_flags());
}

}
