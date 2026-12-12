/* Fasih 2.2: the encoders of Tools > Fasih > Convert text to audio. MP3 by shine (LGPL 2), Opus by libopus (BSD).
   Mono 16-bit samples in, encoded bytes out; the Ogg pages of an .opus file are written by the add-on in Python. */
#include <stdlib.h>
#include <string.h>
#include "shine.h"
#include "opus.h"
#ifdef _WIN32
#define X __declspec(dllexport)
#else
#define X __attribute__((visibility("default")))
#endif

X int fa_version(void) { return 1; }

X void* fa_mp3_open(int rate, int kbps, int quality)
{
  shine_config_t c;
  shine_set_config_mpeg_defaults(&c.mpeg);
  c.wave.channels = 1; c.wave.samplerate = rate;
  c.mpeg.mode = SHINE_MONO; c.mpeg.bitrate = kbps; c.mpeg.quality = quality;
  if (shine_check_config(rate, kbps) < 0) return NULL;
  return shine_initialise(&c);
}

X int fa_mp3_samples(void* s) { return shine_samples_per_pass((shine_t)s); }

static int copy_out(unsigned char* d, int w, unsigned char* out, int cap)
{
  if (w < 0 || w > cap) return -1;
  if (w) memcpy(out, d, (size_t)w);
  return w;
}

X int fa_mp3_encode(void* s, const short* pcm, unsigned char* out, int cap)
{
  int w = 0; unsigned char* d = shine_encode_buffer_interleaved((shine_t)s, (const int16_t*)pcm, &w);
  return copy_out(d, w, out, cap);
}

X int fa_mp3_flush(void* s, unsigned char* out, int cap)
{
  int w = 0; unsigned char* d = shine_flush((shine_t)s, &w);
  return copy_out(d, w, out, cap);
}

X void fa_mp3_close(void* s) { if (s) shine_close((shine_t)s); }

X void* fa_opus_open(int rate, int bitrate)
{
  int err = 0;
  OpusEncoder* o = opus_encoder_create(rate, 1, OPUS_APPLICATION_AUDIO, &err);
  if (!o || err != OPUS_OK) return NULL;
  opus_encoder_ctl(o, OPUS_SET_BITRATE(bitrate));
  opus_encoder_ctl(o, OPUS_SET_SIGNAL(OPUS_SIGNAL_VOICE));
  opus_encoder_ctl(o, OPUS_SET_COMPLEXITY(10));
  return o;
}

X int fa_opus_lookahead(void* o)
{
  opus_int32 la = 0; opus_encoder_ctl((OpusEncoder*)o, OPUS_GET_LOOKAHEAD(&la)); return (int)la;
}

X int fa_opus_encode(void* o, const short* pcm, int frame, unsigned char* out, int cap)
{
  return opus_encode((OpusEncoder*)o, (const opus_int16*)pcm, frame, out, cap);
}

X void fa_opus_close(void* o) { if (o) opus_encoder_destroy((OpusEncoder*)o); }
