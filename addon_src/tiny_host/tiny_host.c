/* tiny_host.c - runs Fasih's Tiny-voca voices (3.2) in a process of its own, never inside NVDA.
 *
 * Tiny-voca (github.com/n4ze3m/tiny-voca, Apache 2.0) is a very small speech model: a list of sounds in, 24 kHz sound out.
 * onnxruntime is the copy Fasih's Neural voices use (downloaded); eSpeak NG is NVDA's own copy, or the downloaded one, and
 * only turns the text of languages other than Arabic into IPA. Nothing here is linked to either: both are loaded.
 *
 * usage: tiny_host <onnxruntime library> <model.onnx> <threads> <background 0|1> [<espeak library> <folder that holds
 *        espeak-ng-data> <espeak voice>]
 * First it writes a uint32: 1 ready, 2 ready without eSpeak, 0xFFFFFFFF failed (stderr says why). Then, on stdin:
 *   'S' uint32 size, payload, 7 floats   speak: tempo, pitch, gain, three tone corrections (dB), the longest pause (s)
 *       payload: int32 n, int32 ids[n], int32 stress[n], int32 voice, float speed, float pitch_shift, float pitch_range
 *       reply: blocks of uint32 samples + int16 samples, then uint32 0 (0xFFFFFFFF: it could not be spoken)
 *   'C'                                  stop what is being spoken (nothing when idle)
 *   'P' uint32 size, utf-8 text          reply: uint32 size + utf-8 IPA, its sounds kept apart by _ (0xFFFFFFFF: no eSpeak)
 *   'N' the same, in eSpeak's own names for the sounds (Chinese: they tell the four tones apart, its IPA does not)
 *   'Q'                                  quit
 * The sound chain (pitch, Sonic, silence, tone, level) is phonon_host's.
 *
 * Riad Assoum. GPL v3, as Fasih. */
#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#endif
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <math.h>
#include "onnxruntime_c_api.h"
#include "../sonic/sonic.h"
#ifdef _WIN32
#include <windows.h>
#include <io.h>
#include <fcntl.h>
#include <direct.h>
#else
#include <dlfcn.h>
#include <poll.h>
#include <time.h>
#include <unistd.h>
#include <sys/resource.h>
#endif

#define RATE 24000
#define MAX_TOKENS 512
#define MAX_TEXT 16384
#define MAX_IN 12
#define API_VERSION 16      /* onnxruntime 1.16 or newer */

static FILE *in_f, *out_f;
static int rd(void *p, size_t n) { return fread(p, 1, n, in_f) == n; }
static void wr_u32(uint32_t v) { fwrite(&v, 4, 1, out_f); }

static void *xmalloc(size_t n) {
    void *p = malloc(n ? n : 1);
    if (!p) { fprintf(stderr, "tiny_host: out of memory\n"); exit(70); }
    return p;
}
static void *xrealloc(void *old, size_t n) {
    void *p = realloc(old, n ? n : 1);
    if (!p) { free(old); fprintf(stderr, "tiny_host: out of memory\n"); exit(70); }
    return p;
}

static int pending(void) {
#ifdef _WIN32
    DWORD avail = 0;
    if (!PeekNamedPipe(GetStdHandle(STD_INPUT_HANDLE), NULL, 0, NULL, &avail, NULL)) return 0;
    return avail > 0;
#else
    struct pollfd p = {0, POLLIN, 0};
    return poll(&p, 1, 0) > 0 && (p.revents & POLLIN);
#endif
}
static double now_s(void) {
#ifdef _WIN32
    LARGE_INTEGER f, c; QueryPerformanceFrequency(&f); QueryPerformanceCounter(&c);
    return (double)c.QuadPart / (double)f.QuadPart;
#else
    struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
#endif
}

/* ---- growable float buffer ---- */
typedef struct { float *d; int64_t n, cap; } Buf;
static void buf_push(Buf *b, const float *x, int64_t n) {
    if (n <= 0) return;
    if (b->n + n > b->cap) { b->cap = (b->n + n) * 2 + 4096; b->d = xrealloc(b->d, sizeof(float) * b->cap); }
    memcpy(b->d + b->n, x, sizeof(float) * n);
    b->n += n;
}

/* ---- pitch: cubic (Catmull-Rom) resampling by p; p > 1 raises the pitch and shortens the sound ---- */
static struct { double p, pos; Buf in; int64_t base; } rs;
static void rs_start(double p) { rs.p = p; rs.pos = 1.0; rs.in.n = 0; rs.base = 0; }
static float rs_at(int64_t i) { i -= rs.base; return (i >= 0 && i < rs.in.n) ? rs.in.d[i] : 0.0f; }
static void rs_run(const float *x, int64_t n, int final, Buf *out) {
    if (rs.p == 1.0) { buf_push(out, x, n); return; }
    buf_push(&rs.in, x, n);
    int64_t last = rs.base + rs.in.n;
    for (;;) {
        int64_t i = (int64_t)rs.pos;
        if (i + 2 >= last && !final) break;
        if (i >= last) break;
        double t = rs.pos - i;
        float y0 = rs_at(i - 1), y1 = rs_at(i), y2 = rs_at(i + 1), y3 = rs_at(i + 2);
        float a = -0.5f * y0 + 1.5f * y1 - 1.5f * y2 + 0.5f * y3, b = y0 - 2.5f * y1 + 2.0f * y2 - 0.5f * y3;
        float c = -0.5f * y0 + 0.5f * y2, v = ((a * (float)t + b) * (float)t + c) * (float)t + y1;
        buf_push(out, &v, 1);
        rs.pos += rs.p;
    }
    int64_t keep = (int64_t)rs.pos - 2;
    if (keep > rs.base) {
        int64_t drop = keep - rs.base; if (drop > rs.in.n) drop = rs.in.n;
        memmove(rs.in.d, rs.in.d + drop, sizeof(float) * (rs.in.n - drop));
        rs.in.n -= drop; rs.base += drop;
    }
}

/* ---- speed: Sonic, quality 1 (2.23; it replaced WSOLA) ---- */
/* 2.23: the speed changed with Sonic (as Fasih's own voices are, quality 1), which drops or repeats whole pitch periods
 * and stays smooth at a screen reader's faster rates; the 30 ms slices of the WSOLA it replaces were heard as a choppy,
 * broken-up voice there (reported by Abdulmajeed Almarzoqi) */
static struct { double tempo; sonicStream so; } ws;
static void ws_start(double tempo) {
    ws.tempo = tempo;
    if (ws.so) sonicDestroyStream(ws.so);
    ws.so = NULL;
    if (tempo > 0.99 && tempo < 1.01) return;
    ws.so = sonicCreateStream(RATE, 1);
    if (!ws.so) exit(70);
    sonicSetSpeed(ws.so, (float)tempo);
    sonicSetQuality(ws.so, 1);
}
static void ws_run(const float *x, int64_t n, int final, Buf *out) {
    if (!ws.so) { buf_push(out, x, n); return; }
    while (n > 0) {
        int k = n > 65536 ? 65536 : (int)n;
        if (!sonicWriteFloatToStream(ws.so, (float *)x, k)) exit(70);
        x += k; n -= k;
    }
    if (final) sonicFlushStream(ws.so);
    float tmp[4096];
    int got;
    while ((got = sonicReadFloatFromStream(ws.so, tmp, 4096)) > 0) buf_push(out, tmp, got);
}

/* ---- silence: none before speech, none after it, and no pause inside longer than max_pause ---- */
#define BLK 240                                     /* 10 ms */
static struct { int started; Buf quiet, part; double max_pause; float thr; int64_t sent; } sg;
static void sg_start(double max_pause) {
    sg.started = 0; sg.quiet.n = 0; sg.part.n = 0; sg.max_pause = max_pause; sg.thr = 0.006f;   /* about -44 dBFS */
    sg.sent = 0;
}
static void sg_block(const float *b, Buf *out) {
    double e = 0; for (int i = 0; i < BLK; i++) e += (double)b[i] * b[i];
    int loud = sqrt(e / BLK) > sg.thr;
    if (!sg.started) {
        if (!loud) { sg.quiet.n = 0; buf_push(&sg.quiet, b, BLK); return; }   /* keeps the 10 ms before the onset */
        sg.started = 1;
        buf_push(out, sg.quiet.d, sg.quiet.n); sg.quiet.n = 0;
        buf_push(out, b, BLK); return;
    }
    int64_t cap = (int64_t)(sg.max_pause * RATE), fade = RATE / 25;
    if (!loud) {
        /* the first 40 ms after a word (where it fades) go out at once: a pause or the end of the sentence, they are
         * heard either way, and the end no longer waits for the model to finish */
        buf_push(&sg.quiet, b, BLK);
        int64_t lim2 = fade < cap / 2 ? fade : cap / 2;
        if (sg.sent < lim2) {
            int64_t k = sg.quiet.n < lim2 ? sg.quiet.n : lim2;
            buf_push(out, sg.quiet.d + sg.sent, k - sg.sent);
            sg.sent = k;
        }
        return;
    }
    if (sg.quiet.n > cap) {
        /* a long pause: its start and its end are kept (where the sound fades and comes back), its middle goes */
        int64_t h = cap / 2;
        if (h > sg.sent) buf_push(out, sg.quiet.d + sg.sent, h - sg.sent);
        buf_push(out, sg.quiet.d + sg.quiet.n - (cap - h), cap - h);
    } else buf_push(out, sg.quiet.d + sg.sent, sg.quiet.n - sg.sent);
    sg.quiet.n = 0; sg.sent = 0;
    buf_push(out, b, BLK);
}
static void sg_run(const float *x, int64_t n, int final, Buf *out) {
    buf_push(&sg.part, x, n);
    int64_t k = 0;
    for (; k + BLK <= sg.part.n; k += BLK) sg_block(sg.part.d + k, out);
    memmove(sg.part.d, sg.part.d + k, sizeof(float) * (sg.part.n - k)); sg.part.n -= k;
    if (final && sg.started) {
        /* after the last word: its fading has gone out already; the rest of the trailing silence goes */
        sg.quiet.n = 0; sg.sent = 0;
    }
}

/* ---- tone: RBJ biquads ---- */
typedef struct { double b0, b1, b2, a1, a2, z1, z2; int on; } Bq;
static Bq eq[3];
static void bq_set(Bq *f, int kind, double fc, double db, double q) {
    f->z1 = f->z2 = 0; f->on = fabs(db) > 0.05;
    if (!f->on) return;
    double A = pow(10.0, db / 40.0), w = 2 * 3.14159265358979 * fc / RATE, cw = cos(w), sw = sin(w);
    double b0, b1, b2, a0, a1, a2;
    if (kind == 1) {                                /* peak */
        double al = sw / (2 * q);
        b0 = 1 + al * A; b1 = -2 * cw; b2 = 1 - al * A; a0 = 1 + al / A; a1 = -2 * cw; a2 = 1 - al / A;
    } else {                                        /* shelves, slope 1 */
        double al = sw / 2 * sqrt(2.0), sA = 2 * sqrt(A) * al;
        if (kind == 0) {
            b0 = A * ((A + 1) - (A - 1) * cw + sA); b1 = 2 * A * ((A - 1) - (A + 1) * cw); b2 = A * ((A + 1) - (A - 1) * cw - sA);
            a0 = (A + 1) + (A - 1) * cw + sA; a1 = -2 * ((A - 1) + (A + 1) * cw); a2 = (A + 1) + (A - 1) * cw - sA;
        } else {
            b0 = A * ((A + 1) + (A - 1) * cw + sA); b1 = -2 * A * ((A - 1) + (A + 1) * cw); b2 = A * ((A + 1) + (A - 1) * cw - sA);
            a0 = (A + 1) - (A - 1) * cw + sA; a1 = 2 * ((A - 1) - (A + 1) * cw); a2 = (A + 1) - (A - 1) * cw - sA;
        }
    }
    f->b0 = b0 / a0; f->b1 = b1 / a0; f->b2 = b2 / a0; f->a1 = a1 / a0; f->a2 = a2 / a0;
}
static float bq_step(Bq *f, float x) {
    if (!f->on) return x;
    double y = f->b0 * x + f->z1;
    f->z1 = f->b1 * x - f->a1 * y + f->z2;
    f->z2 = f->b2 * x - f->a2 * y;
    return (float)y;
}

/* ---- level: look-ahead limiter (neural_host's) ---- */
#define LA 240
static struct { int pos; float ring[LA], req[LA]; double g, att, rel; } lim;
static void lim_start(void) {
    lim.pos = 0; lim.g = 1.0;
    for (int k = 0; k < LA; k++) { lim.ring[k] = 0.0f; lim.req[k] = 1.0f; }
    lim.att = 1.0 - exp(-4.0 / LA); lim.rel = 1.0 - exp(-1.0 / (RATE * 0.08));
}
static int16_t lim_step(float in) {
    const float C = 0.97f;
    float delayed = lim.ring[lim.pos], a = fabsf(in);
    lim.ring[lim.pos] = in; lim.req[lim.pos] = a > C ? C / a : 1.0f;
    lim.pos = (lim.pos + 1) % LA;
    float target = 1.0f;
    for (int k = 0; k < LA; k++) if (lim.req[k] < target) target = lim.req[k];
    lim.g += (target - lim.g) * (target < lim.g ? lim.att : lim.rel);
    float y = delayed * (float)lim.g;
    if (y > C) y = C; else if (y < -C) y = -C;
    return (int16_t)lrintf(y * 32767.0f);
}

/* ---- the model ---- */
static const OrtApi *ort;
static OrtEnv *env;
static OrtMemoryInfo *cpu;
static OrtAllocator *alloc;
static OrtSession *ses;
static size_t nin;
static char *in_name[MAX_IN], *out_name;
static ONNXTensorElementDataType in_type[MAX_IN];
static size_t in_dims[MAX_IN];

static int bad(OrtStatus *st) {
    if (!st) return 0;
    fprintf(stderr, "tiny_host: %s\n", ort->GetErrorMessage(st));
    fflush(stderr);
    ort->ReleaseStatus(st);
    return 1;
}
static int load(const ORTCHAR_T *path, int threads) {
    OrtSessionOptions *so;
    if (bad(ort->CreateSessionOptions(&so))) return 0;
    if (bad(ort->SetIntraOpNumThreads(so, threads)) || bad(ort->SetInterOpNumThreads(so, 1)) ||
        bad(ort->SetSessionGraphOptimizationLevel(so, ORT_ENABLE_ALL))) return 0;
    /* the model's threads sleep between sentences instead of turning in a loop */
    if (bad(ort->AddSessionConfigEntry(so, "session.intra_op.allow_spinning", "0"))) return 0;
    if (bad(ort->CreateSession(env, path, so, &ses))) return 0;
    ort->ReleaseSessionOptions(so);
    if (bad(ort->SessionGetInputCount(ses, &nin))) return 0;
    if (nin > MAX_IN) { fprintf(stderr, "tiny_host: this is not a Tiny-voca model (%d inputs)\n", (int)nin); return 0; }
    int tokens = 0;
    for (size_t i = 0; i < nin; i++) {
        OrtTypeInfo *ti; const OrtTensorTypeAndShapeInfo *tt;
        if (bad(ort->SessionGetInputName(ses, i, alloc, &in_name[i])) || bad(ort->SessionGetInputTypeInfo(ses, i, &ti))) return 0;
        if (bad(ort->CastTypeInfoToTensorInfo(ti, &tt)) || !tt) return 0;
        if (bad(ort->GetTensorElementType(tt, &in_type[i])) || bad(ort->GetDimensionsCount(tt, &in_dims[i]))) return 0;
        ort->ReleaseTypeInfo(ti);
        const char *n = in_name[i];
        if (!strcmp(n, "tokens")) tokens = 1;
        else if (strcmp(n, "stress") && strcmp(n, "voice") && strcmp(n, "speed") && strcmp(n, "pitch_shift") &&
                 strcmp(n, "pitch_range")) {
            fprintf(stderr, "tiny_host: this model asks for something Fasih does not know (%s)\n", n);
            return 0;
        }
    }
    if (!tokens) { fprintf(stderr, "tiny_host: this is not a Tiny-voca model\n"); return 0; }
    return !bad(ort->SessionGetOutputName(ses, 0, alloc, &out_name));
}

/* ---- one request ---- */
static int stop_seen, failed_write;
static struct { float gain; Buf a, b, c; } rq;

static void chain(const float *x, int64_t n, int final) {
    rq.a.n = rq.b.n = rq.c.n = 0;
    rs_run(x, n, final, &rq.a);
    ws_run(rq.a.d, rq.a.n, final, &rq.b);
    sg_run(rq.b.d, rq.b.n, final, &rq.c);
    int64_t tail = final ? LA : 0, m = 0;
    if (rq.c.n + tail == 0) return;
    int16_t *pcm = xmalloc(sizeof(int16_t) * (rq.c.n + tail));
    for (int64_t i = 0; i < rq.c.n; i++) {
        float v = rq.c.d[i];
        for (int f = 0; f < 3; f++) v = bq_step(&eq[f], v);
        pcm[m++] = lim_step(v * rq.gain);
    }
    for (int64_t i = 0; i < tail; i++) pcm[m++] = lim_step(0.0f);
    wr_u32((uint32_t)m);
    if (fwrite(pcm, 2, m, out_f) != (size_t)m) failed_write = 1;
    fflush(out_f);
    free(pcm);
}

/* a 'C' that has come: 1 stop, 0 nothing, -1 the driver is gone */
static int asked_to_stop(void) {
    while (!stop_seen && pending()) {
        int c = fgetc(in_f);
        if (c == EOF || c == 'Q') return -1;
        if (c == 'C') stop_seen = 1;
    }
    return stop_seen;
}

static int speak(void) {
    uint32_t size; static int32_t raw[2 * MAX_TOKENS + 8]; float p[7];
    if (!rd(&size, 4) || size > sizeof raw || size < 5 * 4 || size % 4) return 0;
    if (!rd(raw, size) || !rd(p, sizeof p)) return 0;
    int32_t n = raw[0];
    if (n < 1 || n > MAX_TOKENS || size != (uint32_t)(4 * (2 * n + 5))) return 0;
    static int64_t ids[MAX_TOKENS], stress[MAX_TOKENS];
    for (int i = 0; i < n; i++) { ids[i] = raw[1 + i]; stress[i] = raw[1 + n + i]; }
    int64_t voice = raw[1 + 2 * n];
    float par[3];
    memcpy(par, raw + 2 + 2 * n, sizeof par);
    stop_seen = 0;
    const char *names[MAX_IN]; OrtValue *ins[MAX_IN] = {0}, *out = NULL;
    OrtStatus *st = NULL;
    int64_t seq[2] = {1, n}, one[1] = {1};
    for (size_t i = 0; i < nin && !st; i++) {
        const char *nm = names[i] = in_name[i];
        if (!strcmp(nm, "tokens") || !strcmp(nm, "stress"))
            st = ort->CreateTensorWithDataAsOrtValue(cpu, nm[0] == 't' ? ids : stress, sizeof(int64_t) * n, seq, 2,
                                                     ONNX_TENSOR_ELEMENT_DATA_TYPE_INT64, &ins[i]);
        else if (!strcmp(nm, "voice"))
            st = ort->CreateTensorWithDataAsOrtValue(cpu, &voice, sizeof voice, one, in_dims[i] ? 1 : 0,
                                                     ONNX_TENSOR_ELEMENT_DATA_TYPE_INT64, &ins[i]);
        else
            st = ort->CreateTensorWithDataAsOrtValue(cpu, &par[!strcmp(nm, "speed") ? 0 : !strcmp(nm, "pitch_shift") ? 1 : 2],
                                                     sizeof(float), one, in_dims[i] ? 1 : 0, ONNX_TENSOR_ELEMENT_DATA_TYPE_FLOAT, &ins[i]);
    }
    if (!st) st = ort->Run(ses, NULL, names, (const OrtValue *const *)ins, nin, (const char *const *)&out_name, 1, &out);
    for (size_t i = 0; i < nin; i++) if (ins[i]) ort->ReleaseValue(ins[i]);
    if (bad(st)) { wr_u32(0xFFFFFFFFu); fflush(out_f); return 1; }
    float *w; size_t count = 0; OrtTensorTypeAndShapeInfo *info;
    if (bad(ort->GetTensorMutableData(out, (void **)&w)) || bad(ort->GetTensorTypeAndShape(out, &info))) return 0;
    if (bad(ort->GetTensorShapeElementCount(info, &count))) return 0;
    ort->ReleaseTensorTypeAndShapeInfo(info);

    double pitch = p[1] > 0.3f && p[1] < 3.0f ? p[1] : 1.0, tempo = p[0] > 0.1f && p[0] < 20.0f ? p[0] : 1.0;
    rs_start(fabs(pitch - 1.0) < 0.002 ? 1.0 : pitch);
    ws_start(tempo / rs.p);
    sg_start(p[6] > 0.02f && p[6] < 5.0f ? p[6] : 0.3);
    bq_set(&eq[0], 0, 250.0, p[3], 0.7);
    bq_set(&eq[1], 1, 2500.0, p[4], 0.9);
    bq_set(&eq[2], 2, 6000.0, p[5], 0.7);
    rq.gain = p[2];
    lim_start();
    int alive = 1;
    /* the first tenth of a second goes out as soon as it is ready, the rest in larger blocks */
    for (size_t k = 0; k < count && !failed_write;) {
        int c = asked_to_stop();
        if (c) { alive = c > 0; break; }
        size_t b = k ? RATE / 4 : RATE / 5;
        if (b > count - k) b = count - k;
        chain(w + k, (int64_t)b, k + b == count);
        k += b;
    }
    ort->ReleaseValue(out);
    wr_u32(0);
    fflush(out_f);
    return alive && !failed_write;
}

/* ---- eSpeak NG: text -> IPA ---- */
static char *(*esp_to_ph)(const void **, int, int);
static int (*esp_voice)(const char *);
static int read_text(char *dst, uint32_t cap) {
    uint32_t n;
    if (!rd(&n, 4) || n >= cap) return 0;
    if (n && !rd(dst, n)) return 0;
    dst[n] = 0;
    return 1;
}
/* 'V': the language the next texts for eSpeak are in (a bilingual voice reads English, or French) */
static int language(void) {
    char name[64];
    if (!read_text(name, sizeof name)) return 0;
    if (esp_voice) esp_voice(name);
    return 1;
}

static int phonemes(int mode) {
    static char text[MAX_TEXT];
    if (!read_text(text, sizeof text)) return 0;
    if (!esp_to_ph) { wr_u32(0xFFFFFFFFu); fflush(out_f); return 1; }
    static char out[8 * MAX_TEXT];
    size_t m = 0;
    const void *p = text;
    while (p && *(const char *)p) {
        const void *was = p;
        const char *r = esp_to_ph(&p, 1 /* UTF-8 */, mode | ('_' << 8) /* sounds kept apart */);
        if (!r) break;
        size_t k = strlen(r);
        if (m + k + 2 >= sizeof out) break;
        if (m) out[m++] = ' ';
        memcpy(out + m, r, k); m += k;
        if (p == was) break;
    }
    wr_u32((uint32_t)m);
    fwrite(out, 1, m, out_f);
    fflush(out_f);
    return 1;
}

#ifdef _WIN32
#define SYM(lib, name) ((void *)GetProcAddress((HMODULE)(lib), name))
int wmain(int argc, wchar_t **argv) {
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
#define OPEN(p) LoadLibraryExW(p, NULL, LOAD_WITH_ALTERED_SEARCH_PATH)
#define NUM(p) _wtoi(p)
#else
#define SYM(lib, name) dlsym(lib, name)
int main(int argc, char **argv) {
#define OPEN(p) dlopen(p, RTLD_NOW | RTLD_LOCAL)
#define NUM(p) atoi(p)
#endif
    /* unbuffered: whether a stop has come is asked of the pipe itself, which a buffer would have emptied */
    setvbuf(stdin, NULL, _IONBF, 0);
    in_f = stdin; out_f = stdout;
    if (argc < 5) { fprintf(stderr, "usage: tiny_host <onnxruntime> <model.onnx> <threads> <background> [<espeak> <folder> <voice>]\n"); return 2; }
    int threads = NUM(argv[3]);
    if (threads < 1) threads = 1;
    if (NUM(argv[4])) {
#ifdef _WIN32
        SetPriorityClass(GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS);
#else
        setpriority(PRIO_PROCESS, 0, 5);
#endif
    }
    void *lib = (void *)OPEN(argv[1]);
    const OrtApiBase *(*get_base)(void) = NULL;
    if (lib) *(void **)&get_base = SYM(lib, "OrtGetApiBase");
    if (!get_base || !(ort = get_base()->GetApi(API_VERSION))) {
        fprintf(stderr, "tiny_host: onnxruntime could not be loaded\n");
        wr_u32(0xFFFFFFFFu); fflush(out_f);
        return 1;
    }
    if (bad(ort->CreateEnv(ORT_LOGGING_LEVEL_ERROR, "fasih", &env)) ||
        bad(ort->CreateCpuMemoryInfo(OrtArenaAllocator, OrtMemTypeDefault, &cpu)) ||
        bad(ort->GetAllocatorWithDefaultOptions(&alloc)) || !load(argv[2], threads)) {
        wr_u32(0xFFFFFFFFu); fflush(out_f);
        return 1;
    }
    uint32_t ready = 1;
    if (argc > 7) {
        /* eSpeak's data is named relative to its folder, which becomes the current one: a user name in any script works */
        int (*init)(int, int, const char *, int) = NULL;
        int (*voice)(const char *) = NULL;
        char vname[64] = "en-us";
#ifdef _WIN32
        SetCurrentDirectoryW(argv[6]);
        WideCharToMultiByte(CP_UTF8, 0, argv[7], -1, vname, sizeof vname, NULL, NULL);
#else
        if (chdir(argv[6])) {}
        snprintf(vname, sizeof vname, "%s", argv[7]);
#endif
        void *el = (void *)OPEN(argv[5]);
        if (el) {
            *(void **)&init = SYM(el, "espeak_Initialize");
            *(void **)&voice = SYM(el, "espeak_SetVoiceByName");
            *(void **)&esp_to_ph = SYM(el, "espeak_TextToPhonemes");
        }
        if (!init || !voice || !esp_to_ph || init(2 /* synchronous */, 0, "espeak-ng-data", 0) <= 0 || voice(vname) != 0) {
            fprintf(stderr, "tiny_host: eSpeak NG could not be loaded\n");
            esp_to_ph = NULL;
            ready = 2;
        } else esp_voice = voice;
    }
    wr_u32(ready);
    fflush(out_f);
    for (;;) {
        int c = fgetc(in_f);
        if (c == EOF || c == 'Q') break;
        if (c == 'S') { if (!speak()) break; }
        else if (c == 'P' || c == 'N') { if (!phonemes(c == 'P' ? 0x02 : 0)) break; }
        else if (c == 'V') { if (!language()) break; }
        else if (c == 'C') continue;          /* a stop that came when nothing was spoken */
        else break;
    }
    fflush(out_f);
#ifdef _WIN32
    TerminateProcess(GetCurrentProcess(), 0);
#else
    _exit(0);
#endif
    return 0;
}
