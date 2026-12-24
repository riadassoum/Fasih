/* Fasih unit-selection core (concatenative, non-neural).
   Copyright (C) 2026 Riad Assoum.  GPL-2.0-or-later, like RHVoice. */
#ifndef FASIH_US_CORE_HPP
#define FASIH_US_CORE_HPP
#include <cstdint>
#include <string>
#include <vector>
#include <unordered_map>
#include <functional>
#include <memory>
#include <mutex>
#include <list>
#include <atomic>
#include <cstdio>

namespace fasih_us
{
  // 2.23: where the engine's timings go: stderr with FASIH_PROFILE, or appended to the file FASIH_PROFILE_FILE names
  // (set by the driver when Fasih-config holds a file named "profile"); nullptr when neither is set
  std::FILE* prof_out();
  double prof_ms();     // milliseconds on a steady clock, for timings that span calls

  constexpr int JD_MAX=14;
  constexpr int NC_MAX=24;
  float half_to_float(uint16_t h);

  // 2.2: a read-only memory mapping that owns its handles: released when the voice goes away, and also when its
  // constructor fails half way (a member is destroyed then, while the voice's own destructor is not called)
  struct mapped_file
  {
    const unsigned char* p{nullptr};
    size_t size{0};
    void* fh{nullptr};
    void* mh{nullptr};
    mapped_file()=default;
    mapped_file(const mapped_file&)=delete;
    mapped_file& operator=(const mapped_file&)=delete;
    void open(const std::string& path);
    void release();
    ~mapped_file(){release();}
  };

  // 2.2: one test for "b plays straight on from a" (same recording, b starts where a ends), used by the search, the
  // streaming join and both renderers
  struct unit;
  bool contiguous(const std::vector<unit>& U,int64_t a,int64_t b);

  // 2.2: how a streamed piece meets its neighbours: open_start, it carries straight on from the previous piece (no
  // onset fade, no pause); open_end, the next piece carries straight on from it (no release, no fade)
  // carry (3.1): hiss (ms) left out at the end of a phrase, given back to the pause before the next one
  struct seam {bool open_start{false}, open_end{false}; double* carry{nullptr};};

  // 2.2: the join network (after Google's unit embeddings and Apple's learned join costs, trained the way recent
  // contrastive methods are). Once per voice, the engine measures each unit's real sound (log-mel spectra 12 ms in
  // from its start, at its middle and 12 ms before its end, with its pitch at the edges). Two small encoders turn a
  // unit into a code of 12 numbers as the unit before a join (from its middle and end) and as the unit after one (from
  // its start and middle); a predictor takes the first code and which sound comes next, and says where the code of a
  // natural continuation lies. Trained on the voice's own recordings: the unit that really followed must score
  // better than 7 other recordings' units of the same sound. The unit codes and the predictor are kept in a file
  // next to the voice (join.fasihnet), so this happens once.
  class join_net
  {
  public:
    static const int NM=24, NZ=12, NH=48, NP=6;     // mel bands, code size, hidden units, phone vector size
    struct mlp { int ni{0},nh{0},no{0}; std::vector<float> w1,b1,w2,b2; };
    // ready to use: the predictor's guess for what follows unit a when the next sound is (phone, half)
    void predict(uint32_t a,int phone,int half,float* z) const;
    // 3.1.2: the codes stay in memory as they are in the file, in half precision, and are widened where they are used
    void start_code(uint32_t b,float* z) const {const uint16_t* q=&zs[size_t(b)*NZ]; for(int i=0;i<NZ;++i) z[i]=half_to_float(q[i]);}
    bool ready() const {return ok.load();}
    double scale{1.0};
    double acc_raw{0}, acc_net{0};      // held-out: real successor ranked first among 8, by plain mel distance / by the net
    bool load(const class voice& v,const std::string& file);
    // progress(fraction) is called now and then; returning false stops the work (nothing is written)
    void build(const class voice& v,const std::string& file,const std::function<bool(double)>& progress={});
  private:
    mlp pred;
    std::vector<float> pbias;           // per (phone, half): the predictor's first layer for everything but the unit's code
    void prep();
    std::vector<float> phone_vec;       // phones x NP
    std::vector<uint16_t> ze, zs;       // per unit: code as the unit before a join, and after one
    int nphones{0};
    std::atomic<bool> ok{false};
  };

  // 2.2: the pitch a stretch of chosen units is played at: per selected unit, the wanted change of log F0 at its
  // start and at its end (0 = as recorded), and the pitch setting as a factor (1 = the voice's own)
  struct prosody
  {
    double scale{1.0};
    std::vector<float> d;        // 2 per selected unit
    bool learned{false};         // reserved: the join bends are added unless a planner says it handled the joins
  };

  struct unit
  {
    uint16_t phone;
    uint8_t half;
    uint8_t quality;                // quality cost * 20 (0 = typical unit)
    uint32_t utt;
    uint64_t start, end;      // global sample positions
    uint8_t ctx[NC_MAX];
    uint16_t jl[JD_MAX];            // join features at the start (half precision)
    int32_t own_end;                // 3.1.2: the features at the end are the next unit's at its start (-1), or a row of voice::jr_own
    float lf0l, lf0r;               // log F0 at the edges (<=0: unvoiced)
    float logdur;                   // log length in samples
  };

  struct target
  {
    int phone;       // -1 = pause
    int half;
    int neighbour;   // prev phone for a left half, next phone for a right half
    uint8_t ctx[NC_MAX];
    bool known[NC_MAX];
    double pause_ms; // for pauses
    bool pred{false};            // statistical targets available
    float pdur, plf0, pspec[JD_MAX];
  };

  struct weights
  {
    double ctx[NC_MAX];
    double join_base_stop=4.0, join_creak=2.5, join_spec=1.0, join_energy=1.0, join_pace=3.0, join_register=4.0, level_db=0.0, join_smooth=1.0, rate=1.0, join_f0=6.0, join_vuv=2.0, join_base_mid=0.6, join_base_edge=1.2;
    double target=1.0, join=1.0;
    int max_cands=60;
    int preselect=400;    // candidates given the full acoustic target cost
    int first_piece=6;    // half-phones before the first piece of a phrase may be cut off and played
    double vocoder=0;   // 1: neural smoothing when installed
    double ling=0.5, dur=1.0, f0=1.0, spec=1.0, quality=1.0;   // hybrid target cost
    double melody=0.3;         // 3.1: how much a unit's pitch should follow the pitch the voice's tree predicts
    double join_f0_free=0.03;  // 3.1: a pitch step at a join below this (log F0, about half a semitone) costs nothing
  };

  class voice
  {
  public:
    explicit voice(const std::string& dir);
    std::string folder;                 // 2.2: where the voice's files are
    uint32_t utt_count() const {return uint32_t(utts.size());}
    int phone_id(const std::string& p) const;
    // label string -> target features; returns false for pauses
    bool parse_label(const std::string& lab, char utt_type, target& left, target& right) const;
    const std::vector<unit>& units() const {return u;}
    // join features at the end of a unit (x is one of units())
    const uint16_t* end_features(const unit& x) const {return x.own_end<0?(&x+1)->jl:&jr_own[size_t(x.own_end)*jd];}
    const std::vector<uint32_t>& candidates(int phone,int half,int neighbour) const;
    // the context bytes of a candidate list, contiguous (nctx per candidate), for fast scanning
    const uint8_t* candidate_ctx(const std::vector<uint32_t>& pool) const;
    // 3.1.2: false for a unit pruned from this voice (quality 255), from a table of its own: the units themselves are far
    // apart in memory
    bool usable(uint32_t id) const {return !gone[id];}
    int16_t sample(uint64_t pos) const;
    // samples [a,b) (global positions inside recording utt) as floats in [-1,1)
    void read(uint32_t utt,uint64_t a,uint64_t b,float* out) const;
    const int16_t* samples(uint64_t pos) const;
    uint64_t total_samples() const {return n_samples;}
    int sample_rate() const {return sr;}
    int nctx() const {return nc;}
    int jdim() const {return jd;}
    const weights& get_weights() const {return w;}
    uint64_t utt_start(uint32_t i) const {return utts[i].first;}
    uint64_t utt_end(uint32_t i) const {return utts[i].first+utts[i].second;}
    // pitch marks of an utterance: positions relative to its start, *2, +1 when voiced
    // (3.1.2: kept as the distances the file holds, and added up into buf, half the memory)
    const uint32_t* marks(uint32_t i,uint32_t& n,std::vector<uint32_t>& buf) const
    {
      if(mark_off.empty()){n=0;return nullptr;}
      n=uint32_t(mark_off[i+1]-mark_off[i]); buf.resize(n+1);      // never empty: the pointer is always a real one
      const uint16_t* d=mark_data.data()+mark_off[i]; uint32_t x=mark_first[i];
      for(uint32_t j=0;j<n;++j){ if(j) x+=d[j]; buf[j]=x; }
      return buf.data();
    }
    bool has_marks() const {return !mark_off.empty();}
    // spectrum voices (mel.bin): recordings stored as 100-band log-mel frames for the vocoder
    bool has_mel() const {return mel_map!=nullptr;}
    bool has_audio() const {return pcm!=nullptr||opa!=nullptr;}
    // 2.2: an installed phone this voice has no recording of: the most similar phone it has (phonesim.txt), or -1
    int substitute_phone(int phone,int half) const;
    // frames [f0,f1) of recording utt into out (100 floats per frame); frames outside the recording repeat its edges
    void read_mel(uint32_t utt,int64_t f0,int64_t f1,float* out) const;
    const std::vector<float>& mel_silence() const {return mel_sil;}
    // in its recording, is this unit's phone preceded / followed by a pause?
    bool recorded_after_pause(uint32_t id) const {return k_prev>=0&&pau_prev>=0&&u[id].ctx[k_prev]==pau_prev;}
    bool recorded_before_pause(uint32_t id) const {return k_next>=0&&pau_next>=0&&u[id].ctx[k_next]==pau_next;}
    // 2.23: is this unit the heavy lam or long a of the name of God (a recorded "l l aa h" after a or u, not after i as
    // in lillah)? The labels give that lam the plain phone l, so the selector keeps the name's own pieces for the name
    bool name_unit(uint32_t id) const;
    bool has_name_units() const;
    ~voice();
  private:
    void load_units(const std::string& path);
    void load_audio(const std::string& path);
    void load_layout(const std::string& path);
    void load_context(const std::string& path);
    void load_weights(const std::string& path);
    void build_index();
    void restore_pitch();        // 3.1
    void load_marks(const std::string& path);
    void load_models(const std::string& path);
    void load_phonesim(const std::string& path);
    void load_mel(const std::string& path);
    mapped_file mel_file;
    const unsigned char* mel_map{nullptr}; size_t mel_size{0};
    uint32_t mel_K{0}; float mel_q{0}; std::vector<float> mel_sil, mel_idct;
    struct mel_rec{uint64_t off; uint32_t T, csize;}; std::vector<mel_rec> mel_recs;
    mutable std::mutex mel_mutex;
    mutable std::list<std::pair<uint32_t,std::shared_ptr<std::vector<float>>>> mel_cache;
    std::shared_ptr<std::vector<float>> decode_mel(uint32_t utt) const;
  public:
    struct question {int type; int field; std::unordered_map<std::string,int> set;};
    struct tree {uint32_t dim; std::vector<float> sd; std::vector<int32_t> feat,left,right; std::vector<float> thr,val;};
    std::vector<question> questions;
    std::vector<tree> trees;      // duration, pitch, spectrum
    bool has_models() const {return trees.size()==3;}
    // phonetic substitution cost for phone-name context features: sim[k] is n*n over that feature's vocabulary
    std::vector<std::vector<float>> sim; std::vector<int> sim_n;
    std::vector<int> ctx_side;
    std::vector<char> is_vowel;  // by phone id
    std::vector<char> is_stop;   // by phone id
    std::vector<char> is_closure;
    std::vector<char> is_noise;  // 3.1: by phone id, unvoiced consonants (joined with an equal-power fade)
    float creak_lf0{0};          // log F0 below which a unit counts as creaky (speaker's 10th percentile)// unvoiced stops: silent closure, safe place to cut for streaming   // -1 previous side, +1 next side, 0 other
    const float* predict(int t,const std::vector<std::string>& v,int half,char utt_type) const;
    // 2.2: the voice's join network, learned once by fasih-us-learn (Voice networks window); null until ready
    // used only when the user has switched it on for this voice (a file "join.on" in the voice's folder, set from
    // Fasih's menu); null otherwise or until ready
    const join_net* join_model() const {return (net_on.load()&&net.ready())?&net:nullptr;}
    bool join_ready() const {return net.ready();}
    // reads join.fasihnet when it is there and right for this voice (quick). 3.1.1: it never learns
    void load_join_net() const;
    // reads the switch (at most every 2 s); true when the network is on and not loaded yet
    bool update_net_switch() const;
    float mean_lf0{0};
  private:
    mutable join_net net;
    std::vector<uint8_t> gone;
    mutable std::atomic<bool> net_on{false}, net_missing_said{false};
    mutable std::atomic<long long> net_checked{-100000};
    mutable std::mutex net_mutex;
    std::vector<uint16_t> mark_data;    // the distance from the mark before; the first of a recording is in mark_first
    std::vector<uint32_t> mark_first;
    std::vector<uint64_t> mark_off;

    int sr{24000}, jd{13}, nc{0};
    std::vector<unit> u;
    std::vector<uint16_t> jr_own;       // jd per unit whose end is not the start of the next one
    std::vector<std::pair<uint64_t,uint32_t>> utts;
  public:
    std::vector<float> utt_pace, utt_lf0;   // log phones per second, log median F0
  private:
    std::vector<std::string> phones;
    std::unordered_map<std::string,int> phone_ids;
    mutable std::vector<uint8_t> name_mark; mutable std::once_flag name_once; mutable bool name_any{false};
    void mark_name_units() const;
    struct field {std::string name,left,right;};
    std::vector<field> layout;
    struct ctxdef {std::string name; int clip; std::unordered_map<std::string,int> vals; int field;};
    std::vector<ctxdef> ctxdefs;
    int f_name{-1}, f_prev{-1}, f_next{-1};
    int k_prev{-1}, k_next{-1}, pau_prev{-1}, pau_next{-1};
    std::unordered_map<uint64_t,std::vector<uint32_t>> index;      // phone,half,neighbour
    std::unordered_map<uint64_t,std::vector<uint32_t>> index_wide; // phone,half (sampled)
    std::vector<uint32_t> empty;
    std::unordered_map<const std::vector<uint32_t>*,std::vector<uint8_t>> pool_ctx;
    weights w;
    // audio: memory-mapped or read into memory
    mapped_file audio_file;
    const int16_t* pcm{nullptr};
    uint64_t n_samples{0};
    size_t map_size{0};
    bool opus{false};
    const unsigned char* opa{nullptr};
    uint32_t opa_frame{480}, opa_la{0};
    struct opa_utt{uint64_t off; uint32_t frames, samples; uint64_t first_off;};
    int opa_version{1};
    std::vector<uint32_t> opa_offs;   // compact audio: packet offsets rebuilt at load
    std::vector<opa_utt> opa_utts;
  };

  struct select_result
  {
    std::vector<int64_t> units;   // -1 = pause
    std::vector<double> pause_ms;
    double cost{0};
    int substituted{0};           // 2.2: half-phones read with a similar phone (the voice has none of the phone asked for)
    int unsupported{0};           // and half-phones it has nothing close to
  };

  // prev_unit: the unit already spoken just before t[0] (chunked streaming), or -1
  // 3.1: how much the half-phones are a letter's name or a very short word said by itself (1 up to five sounds, 0 from seven);
  // the predicted length of its inner consonants is kept to what the voice usually says
  double mark_lone(const voice& v,std::vector<target>& t);
  select_result select_units(const voice& v,const std::vector<target>& t,int64_t exclude_utt=-1,int64_t prev_unit=-1);

  // concatenate the selected units into 16-bit samples (pauses scaled by pause_scale); pr: the pitch to play them at
  void concatenate(const voice& v,const select_result& sel,std::vector<float>& out,double pause_scale=1.0,std::vector<size_t>* joins=nullptr,seam sm=seam(),const prosody* pr=nullptr);

  // 2.2: plan the pitch of the selected units: the pitch setting, and the end of a phrase shaped by what ends it: ending 'q' (a question) rises, 's' (a statement) falls, 'c' (a pause
  // inside the sentence) rises slightly, 0 (the phrase goes on in the next piece) nothing
  // 2.2 (measuring): when set, concatenate adds where the units' own boundaries inside pieces land in its output
  extern thread_local std::vector<size_t>* natural_boundaries;

  void plan_pitch(const voice& v,const select_result& sel,int64_t prev_unit,char phrase_end,double scale,prosody& pr);

  // spectrum voices: the selected units as 100-band log-mel frames (hop 256) for the vocoder;
  // joins gets the frame index of every join
  void concatenate_mel(const voice& v,const select_result& sel,std::vector<float>& frames,std::vector<size_t>& joins,double pause_scale=1.0);

  // convenience: labels -> samples
  void synthesize(const voice& v,const std::vector<std::string>& labels,char utt_type,std::vector<float>& out,double pause_scale=1.0);
}
#endif
