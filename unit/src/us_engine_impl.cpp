#include <atomic>
#include <chrono>
#include <thread>
#include <cstdio>
/* Fasih unit-selection backend for RHVoice.
   Copyright (C) 2026 Riad Assoum.  GPL-2.0-or-later, like RHVoice. */
#include <cmath>
#include <stdexcept>
#include <map>
#include <mutex>
#include <vector>
#include "core/us_engine_impl.hpp"
#include "core/us_core.hpp"
#include "core/voice.hpp"
#include "core/path.hpp"
#include "core/item.hpp"
#include "core/relation.hpp"
#include "core/utterance.hpp"
#include "sonic.h"
#include "core/us_vocoder.hpp"
#include <cstdlib>
#include <sys/stat.h>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <dlfcn.h>
#endif

namespace RHVoice
{
  namespace
  {
    std::mutex cache_mutex;
    std::map<std::string,std::weak_ptr<const fasih_us::voice>> cache;

    // 2.2: UTF-16 on Windows (a user name in Arabic), as the core opens its files
    bool exists(const std::string& p)
    {
#ifdef _WIN32
      int n=MultiByteToWideChar(CP_UTF8,0,p.c_str(),-1,nullptr,0);
      std::wstring w(n>0?n:1,0); if(n>0) MultiByteToWideChar(CP_UTF8,0,p.c_str(),-1,&w[0],n);
      return GetFileAttributesW(w.c_str())!=INVALID_FILE_ATTRIBUTES;
#else
      struct stat st; return stat(p.c_str(),&st)==0;
#endif
    }

    // 2.2: Sonic owned, so a stop or an exception never leaks the stream
    struct sonic_owner
    {
      sonicStream s{nullptr};
      ~sonic_owner(){ if(s) sonicDestroyStream(s); }
    };

    // the vocoder folder: FASIH_VOCODER_DIR (tests), else the fasihVocoder add-on installed with the first
    // premium voice (addons/fasihVocoder/vocoder), else a "vocoder" folder inside Fasih itself.
    // The library sits in addons/<fasih>/synthDrivers/fasih/lib/x64.
    std::string vocoder_dir(std::string& ort)
    {
      if(const char* d=std::getenv("FASIH_VOCODER_DIR"))
        { const char* o=std::getenv("FASIH_ORT_LIB"); ort=o?o:""; return d; }
      std::string here;
#ifdef _WIN32
      const char sep='\\'; const char* lib="fasih_ort.dll";
      HMODULE m=nullptr;
      if(GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,(LPCWSTR)&vocoder_dir,&m))
        {
          wchar_t buf[2048]; DWORD n=GetModuleFileNameW(m,buf,2048);
          int len=WideCharToMultiByte(CP_UTF8,0,buf,int(n),nullptr,0,nullptr,nullptr);
          here.assign(len,0); WideCharToMultiByte(CP_UTF8,0,buf,int(n),&here[0],len,nullptr,nullptr);
        }
#else
      const char sep='/'; const char* lib="libfasih_ort.so";
      Dl_info info;
      if(dladdr((void*)&vocoder_dir,&info)&&info.dli_fname) here=info.dli_fname;
#endif
      auto up=[&](std::string p,int k)->std::string{ for(int i=0;i<k;++i){ size_t s=p.find_last_of("\\/"); if(s==std::string::npos) return ""; p.resize(s);} return p; };
      std::string driver=up(here,3), addons=up(here,6);
      for(const std::string& d: {addons.empty()?std::string():addons+sep+"fasihVocoder"+sep+"vocoder", driver.empty()?std::string():driver+sep+"vocoder"})
        if(!d.empty()&&exists(d+sep+"vocos_core.onnx")){ ort=d+sep+lib; return d; }
      return "";
    }

    std::shared_ptr<const fasih_us::voice> open_db(const std::string& dir)
    {
      std::lock_guard<std::mutex> lock(cache_mutex);
      auto& w=cache[dir];
      auto p=w.lock();
      if(!p){ p=std::make_shared<const fasih_us::voice>(dir); w=p; }
      return p;
    }
  }

  bool is_unit_voice(const voice_info& info)
  {
    return path::isfile(path::join(info.get_data_path(),"units.bin"));
  }

  // 2.23: engines alive; when the last one goes (the engine is closed), the background learning threads are stopped
  static std::atomic<int> g_engines{0};

  us_engine_impl::us_engine_impl(const voice_info& info_):
    hts_engine_impl("unit",info_)
  {
    ++g_engines;
  }

  us_engine_impl::~us_engine_impl()
  {
    if(--g_engines==0) fasih_us::voice::stop_background_nets();
  }

  hts_engine_impl::pointer us_engine_impl::do_create() const
  {
    return pointer(new us_engine_impl(info));
  }

  bool us_engine_impl::supports_quality(quality_t) const
  {
    return true;
  }

  sample_rate_t us_engine_impl::get_sample_rate_for_quality(quality_t) const
  {
    return sample_rate_24k;
  }

  void us_engine_impl::do_initialize()
  {
    db=open_db(data_path);
    sample_rate=static_cast<sample_rate_t>(db->sample_rate());
    // 2.2: the voice's join network, when the user switched it on for this voice (Fasih menu, Voice networks):
    // loaded, or learned from its recordings in the background the first time; until it is ready, units are chosen
    // with the plain spectral and pitch distance
    start_net_if_wanted();
    // neural smoothing: on for voices that ask for it (weights.txt "vocoder 1"), when the vocoder is installed
    if(db->get_weights().vocoder>0||db->has_mel())
      {
        std::string ort, dir=vocoder_dir(ort);
        if(!dir.empty()&&exists(dir+"/vocos_core.onnx")&&!ort.empty()&&exists(ort))
          { try { voc=fasih_us::vocoder::shared(ort,dir); } catch(...) { voc.reset(); } }
      }
    // 2.2: a spectrum voice with no recordings of its own cannot speak without the vocoder: it is refused here (the
    // driver says so) instead of speaking silence; one that also has its recordings speaks from them
    if(db->has_mel()&&!db->has_audio()&&!voc)
      throw std::runtime_error("fasih_us: this voice needs Fasih's vocoder, which is not installed");
  }

  void us_engine_impl::do_reset()
  {
  }

  void us_engine_impl::start_net_if_wanted()
  {
    if(!db||!db->update_net_switch()) return;
    // 2.2: a network already learned (the Voice networks window learns it) is loaded here, so the sentence being
    // said already uses it; only a missing one is learned in the background
    db->train_join_net(false);
    if(db->join_ready()) return;
    try { fasih_us::voice::start_background_net(db); }
    catch(...) {}
  }

  bool us_engine_impl::vocoder_off() const
  {
    if(const char* e=std::getenv("FASIH_VOCODER")) return std::string(e)=="0";
    std::string ort, dir=vocoder_dir(ort);
    return dir.empty()||exists(dir+"/off");
  }

  void us_engine_impl::do_synthesize()
  {
    const double t_msg=fasih_us::prof_ms();
    start_net_if_wanted();       // 2.2: the switch can change while the voice is loaded
    const double t_net=fasih_us::prof_ms();
    const auto& utt=input->lbegin()->get_segment().get_relation().get_utterance();
    const std::string& ut=utt.get_utt_type();
    char type=(ut.find('q')!=std::string::npos&&ut!="whq")?'q':(ut=="e"?'e':'s');
    // 2.2: what ends the sentence, for the pitch of its last phrase: every question rises, whq included
    const char sentence_end=(ut.find('q')!=std::string::npos)?'q':'s';
    static const bool prosody_on=!(std::getenv("FASIH_PROSODY")&&std::string(std::getenv("FASIH_PROSODY"))=="0");
    std::vector<fasih_us::target> T;
    std::vector<int> first_target;  // per label
    std::size_t nlab=0;
    for(auto it=input->lbegin();it!=input->lend();++it) ++nlab;
    std::size_t i=0;
    double ms_name=0, ms_parse=0;
    for(auto it=input->lbegin();it!=input->lend();++it,++i)
      {
        first_target.push_back(T.size());
        fasih_us::target l,r;
        const double tn0=fasih_us::prof_ms();
        const std::string& lname=it->get_name();
        const double tn1=fasih_us::prof_ms();
        const bool parsed=db->parse_label(lname,type,l,r);
        ms_name+=tn1-tn0; ms_parse+=fasih_us::prof_ms()-tn1;
        if(parsed){T.push_back(l);T.push_back(r);}
        else
          {
            l.phone=-1;
            double ms=(i==0)?30:(i+1==nlab)?60:180;
            const auto& seg=it->get_segment();
            if(seg.has_feature("break_time"))
              {
                int b=seg.get("break_time").as<int>();
                if(b>0) ms=b;
              }
            l.pause_ms=ms;
            T.push_back(l);
          }
      }
    first_target.push_back(T.size());
    // 3.1: a letter's name or a very short word by itself (up to five sounds; fading out by seven): said at the pace it was
    // recorded at, not at the faster one that brings the voice's sentences to the pace of Fasih's other voices, which hurried it
    const double lone=fasih_us::mark_lone(*db,T);
    // label of every target
    std::vector<int> lab_of(T.size());
    for(std::size_t l=0;l+1<first_target.size();++l)
      for(int k=first_target[l];k<first_target[l+1];++k) lab_of[k]=l;
    std::vector<label_sequence::iterator> labs;
    for(auto it=input->lbegin();it!=input->lend();++it) labs.push_back(it);
    // the voice's own rate factor (weights.txt "rate"), so premium voices speak at the same pace as the others
    const double own=db->get_weights().rate>0?db->get_weights().rate:1.0;
    const double speed=((rate>0)?rate:1.0)*(own>1.0?std::pow(own,1.0-lone):own);
    // 2.2: a voice with pitch marks changes pitch by PSOLA, period by period, so its timbre stays the speaker's;
    // the speed changer then only changes the speed (it resampled, moving the timbre with the pitch)
    const bool psola_pitch=prosody_on&&db->has_marks()&&!db->has_mel();
    const double pitch_setting=std::exp(pitch_shift);
    const double pitch=psola_pitch?1.0:pitch_setting;
    const bool mod=std::fabs(speed-1.0)>1e-3||std::fabs(pitch-1.0)>1e-3;
    sonic_owner sonic;
    sonicStream& sn=sonic.s;
    if(mod)
      {
        sn=sonicCreateStream(db->sample_rate(),1);
        if(!sn) throw std::runtime_error("fasih_us: cannot change the speed");
        sonicSetSpeed(sn,float(speed)); sonicSetPitch(sn,float(pitch)); sonicSetQuality(sn,1);
      }
    std::vector<float> rd(4096);
    double out_pos=0;   // samples before speed change
    auto emit=[&](const float* x,std::size_t n)->bool{
      const std::size_t block=1024;
      for(std::size_t a=0;a<n;a+=block)
        {
          if(output->is_stopped()) return false;
          std::size_t m=std::min(block,n-a);
          std::vector<double> d(x+a,x+a+m);
          if(eq) for(auto& v: d) v=eq->apply(v);
          try { output->process(d.data(),m); }
          catch(...) { output->stop(); return false; }
        }
      return true;
    };
    auto pass=[&](const float* x,std::size_t n,bool flush)->bool{
      if(!sn) return emit(x,n);
      if(output->is_stopped()) return false;            // 2.2: a stop is noticed before the next stage, not only at output
      if(n&&!sonicWriteFloatToStream(sn,const_cast<float*>(x),int(n))) return false;
      if(flush&&!sonicFlushStream(sn)) return false;
      int got;
      while((got=sonicReadFloatFromStream(sn,rd.data(),int(rd.size())))>0)
        if(!emit(rd.data(),got)) return false;
      return true;
    };
    // phrase by phrase: a pause cuts the search anyway, so each phrase is spoken as soon as it is ready
    std::size_t c0=0;
    bool ok=true;
    double hiss_ms=0;
    if(std::FILE* po=fasih_us::prof_out()) std::fprintf(po,"premium: %zu half-phones, ready to choose %.0f ms into the message (network check %.0f ms, labels %.0f ms: making them %.0f ms, reading them %.0f ms)\n",T.size(),fasih_us::prof_ms()-t_msg,t_net-t_msg,fasih_us::prof_ms()-t_net,ms_name,ms_parse);
    // 2.22: the sound starts once what is ready covers the time the next piece will take to choose. The engine times its
    // own pieces (choosing, joining and smoothing, per half-phone looked at), so on a fast computer the first piece is
    // played at once, and on a slower one the first pieces wait for each other instead of the voice saying a syllable
    // or two, stopping while it chooses the next piece, and going on. FASIH_SLOW=n makes every piece take n times as
    // long (to try this on a fast computer).
    bool started=false;
    std::vector<float> waiting;          // sound kept until the start
    double spent_ms=0, looked=0;         // time spent on the pieces so far, and the half-phones they looked at
    static const double SLOW=std::getenv("FASIH_SLOW")?std::atof(std::getenv("FASIH_SLOW")):0;
    std::vector<int> timed(labs.size(),0);
    while(ok&&c0<T.size())
      {
        std::size_t c1=c0+1;
        while(c1<T.size()&&T[c1].phone>=0) ++c1;
        while(c1<T.size()&&T[c1].phone<0&&c1+1<T.size()&&T[c1+1].phone<0) ++c1; // keep runs of pauses together
        // a long phrase is cut where an unvoiced stop's (silent) closure begins, so it starts playing at once:
        // a short first piece, then longer ones; each is chosen with a look-ahead and continues from the unit
        // spoken last, so the choice is practically that of the whole phrase
        std::vector<std::size_t> cuts{c0};
        {
          static const int FP=std::getenv("FASIH_FIRST")?std::atoi(std::getenv("FASIH_FIRST")):0;
          std::size_t last=c0, minlen=FP>0?std::size_t(FP):(voc?8:std::size_t(db->get_weights().first_piece));
          for(std::size_t k=c0+1;k+8<c1;++k)
            {
              const auto& t=T[k];
              if(t.phone<0||t.half!=0||db->is_closure.empty()) continue;
              // later pieces start at the silent closure of an unvoiced stop; the first may also start at a
              // voiced stop, whose closure is a quiet voice bar, so the first sound comes sooner
              const bool first=cuts.size()==1;
              if(!db->is_closure[t.phone]&&!(first&&!db->is_stop.empty()&&db->is_stop[t.phone])) continue;
              if(k-last<minlen) continue;
              // 2.2: the pieces after the first grow step by step (about twice the one before, up to 40 half-phones),
              // so each is chosen while the one before is still playing: with a single long second piece, a long
              // sentence waited for that whole piece before its second block of sound, and a slower computer heard
              // a stop at the start of the sentence
              cuts.push_back(k); minlen=std::min<std::size_t>(40,std::max<std::size_t>(12,2*(k-last))); last=k;
            }
        }
        cuts.push_back(c1);
        int64_t spoken=-1;
        // 2.2: the last few milliseconds of a streamed piece wait until the next piece is chosen: when it carries straight
        // on from it (the same recording), both are played as written; otherwise the held part is faded as before
        std::vector<float> held;
        const std::size_t HOLD=db->sample_rate()/100;
        std::vector<float> spoken_audio;   // context for the vocoder across streamed pieces
        std::vector<float> spoken_mel;     // the same for spectrum voices
        for(std::size_t ci=0;ok&&ci+1<cuts.size();++ci)
          {
            std::size_t a0=cuts[ci], a1=cuts[ci+1];
            // 2.2: the first piece looks 4 half-phones past its end (the others 10): it is cut at a silent closure, and
            // the piece after it carries on from it, so the shorter look only makes the first sound come sooner
            std::size_t la=std::min<std::size_t>(c1,a1+(ci+2<cuts.size()?(ci==0?4:10):0));
            std::vector<fasih_us::target> sub(T.begin()+a0,T.begin()+la);
            auto tp0=std::chrono::steady_clock::now();
            fasih_us::select_result sel=fasih_us::select_units(*db,sub,-1,spoken);
            auto tp1=std::chrono::steady_clock::now();
            sel.units.resize(a1-a0); sel.pause_ms.resize(a1-a0);
            int64_t first_new=-1; for(auto id: sel.units) if(id>=0){ first_new=id; break; }
            const bool carries_on=ci>0&&!held.empty()&&fasih_us::contiguous(db->units(),spoken,first_new)&&sel.units.size()&&sel.units[0]>=0;
            const int64_t prev_spoken=spoken;
            for(auto id: sel.units) if(id>=0) spoken=id;
            const bool more=ci+2<cuts.size();
            std::vector<float> out; std::vector<size_t> jn, nat;
            double pitch_plan_ms=0;
            if(std::getenv("FASIH_JOINLOG")) fasih_us::natural_boundaries=&nat;
            // spectrum frames only with the vocoder; a voice that also has its recordings uses them otherwise (2.2)
            const bool use_mel=db->has_mel()&&(voc||!db->has_audio());
            if(use_mel)
              {
                // spectrum voice: the units' mel frames, made audible by the vocoder (always on for these voices)
                std::vector<float> frames;
                fasih_us::concatenate_mel(*db,sel,frames,jn);
                if(voc){ try { voc->process_mel(frames,jn,spoken_mel,out); } catch(...) { out.assign(frames.size()/100*256,0.0f); } }
                else out.assign(frames.size()/100*256,0.0f);   // no vocoder installed: silence rather than noise
                spoken_mel.insert(spoken_mel.end(),frames.begin(),frames.end());
                if(spoken_mel.size()>2400) spoken_mel.erase(spoken_mel.begin(),spoken_mel.end()-2400);
              }
            else
              {
                fasih_us::seam sm; sm.open_start=carries_on; sm.open_end=more; sm.carry=&hiss_ms;
                if(psola_pitch)
                  {
                    // the end of this piece: the phrase goes on (0), a pause inside the sentence ('c'), or its end
                    bool last_phrase=true;
                    for(std::size_t z=c1;z<T.size();++z) if(T[z].phone>=0){ last_phrase=false; break; }
                    const char end=more?0:(last_phrase?sentence_end:'c');
                    fasih_us::prosody pr;
                    const auto tpp=std::chrono::steady_clock::now();
                    fasih_us::plan_pitch(*db,sel,ci>0?prev_spoken:-1,end,pitch_setting,pr);
                    pitch_plan_ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-tpp).count();
                    fasih_us::concatenate(*db,sel,out,1.0,&jn,sm,&pr);
                  }
                else fasih_us::concatenate(*db,sel,out,1.0,&jn,sm);
              }
            auto tp2=std::chrono::steady_clock::now();
            // neural smoothing (can be switched off without restarting: a file named "off" in the vocoder folder)
            if(!use_mel&&voc&&!vocoder_off())
              {
                std::vector<float> y;
                try { voc->process(out,jn,spoken_audio,y,db->get_weights().vocoder>=2||(std::getenv("FASIH_VOCODER_JOINS")&&std::string(std::getenv("FASIH_VOCODER_JOINS"))=="1")); out.swap(y); } catch(...) {}
              }
            if(std::FILE* po=fasih_us::prof_out())
              {
                const auto tp3=std::chrono::steady_clock::now();
                auto ms=[](auto a,auto b){ return std::chrono::duration<double,std::milli>(b-a).count(); };
                std::fprintf(po,"piece %zu units, %.0f ms into the message: select %.1f ms, joining %.1f ms (of which intonation plan %.1f ms), neural smoothing %.1f ms%s%s\n",a1-a0,fasih_us::prof_ms()-t_msg,ms(tp0,tp1),ms(tp1,tp2),pitch_plan_ms,ms(tp2,tp3),psola_pitch?", PSOLA on":", PSOLA off",
                             db->join_model()?", voice network used":(db->join_ready()?", voice network learned but off":", no voice network"));
              }
            spoken_audio.insert(spoken_audio.end(),out.begin(),out.end());
            if(spoken_audio.size()>8192) spoken_audio.erase(spoken_audio.begin(),spoken_audio.end()-8192);
            double tot=0; std::vector<double> len(sel.units.size());
            for(std::size_t k=0;k<sel.units.size();++k)
              {
                if(sel.units[k]>=0){ const auto& u=db->units()[sel.units[k]]; len[k]=double(u.end-u.start);}
                else len[k]=sel.pause_ms[k]*db->sample_rate()/1000.0;
                tot+=len[k];
              }
            double scale=(tot>0)?out.size()/tot:1.0;
            double pos=out_pos;
            for(std::size_t k=0;k<sel.units.size();++k)
              {
                int l=lab_of[a0+k];
                if(!timed[l]){ labs[l]->set_time(int(pos/speed)); labs[l]->set_duration(0); timed[l]=1;}
                labs[l]->set_duration(labs[l]->get_duration()+int(len[k]*scale/speed));
                pos+=len[k]*scale;
              }
            out_pos+=out.size();
            {
              // 2.2: FASIH_JOINLOG=file appends where every join lands in the emitted audio (sample index), to measure
              // what can be heard at joins (tools/join_jumps.py)
              static std::FILE* jl=std::getenv("FASIH_JOINLOG")?std::fopen(std::getenv("FASIH_JOINLOG"),"a"):nullptr;
              static uint64_t emitted=0;
              if(jl)
                {
                  // the mismatch each join was chosen with: pitch (semitones) and energy (log units) between the two sides
                  const auto& U=db->units();
                  for(std::size_t k=0;k+1<sel.units.size();++k)
                    {
                      int64_t a=sel.units[k], b=sel.units[k+1];
                      if(a<0||b<0||fasih_us::contiguous(U,a,b)) continue;
                      double st=(U[a].lf0r>0&&U[b].lf0l>0)?12.0/std::log(2.0)*(U[b].lf0l-U[a].lf0r):999;
                      double en=fasih_us::half_to_float(U[b].jl[0])-fasih_us::half_to_float(U[a].jr[0]);
                      std::fprintf(jl,"m %.3f %.3f %d %d\n",st,en,int(U[a].phone),int(U[b].phone));
                    }
                }
              if(jl){ for(auto x: jn) std::fprintf(jl,"%llu\n",(unsigned long long)(emitted+x)); for(auto x: nat) std::fprintf(jl,"n%llu\n",(unsigned long long)(emitted+x)); std::fflush(jl); }
              fasih_us::natural_boundaries=nullptr;
              emitted+=out.size();
            }
            if(!use_mel)
              {
                if(!held.empty()&&!carries_on)
                  {
                    // the next piece does not carry on: the held end gets the fade the piece would have had
                    const std::size_t m=held.size();
                    for(std::size_t j=0;j<m;++j) held[j]*=float(0.5+0.5*std::cos(3.14159265358979323846*double(j+1)/m));
                  }
                std::vector<float> both; both.swap(held);
                both.insert(both.end(),out.begin(),out.end());
                out.swap(both);
                if(more&&out.size()>HOLD){ held.assign(out.end()-HOLD,out.end()); out.resize(out.size()-HOLD); }
              }
            {
              const double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-tp0).count();
              if(SLOW>1) std::this_thread::sleep_for(std::chrono::duration<double,std::milli>(ms*(SLOW-1)));
              spent_ms+=ms*(SLOW>1?SLOW:1); looked+=double(la-a0);
            }
            if(!started)
              {
                waiting.insert(waiting.end(),out.begin(),out.end());
                const bool last=a1>=T.size();
                // the half-phones the next piece will look at: the rest of this phrase's cuts, or a first piece of the next
                std::size_t next=12;
                if(more){ std::size_t b1=cuts[ci+2]; next=std::min<std::size_t>(c1,b1+(ci+3<cuts.size()?10:0))-a1; }
                const double next_ms=looked>0?spent_ms/looked*double(next):0;
                // the silence before the first sound is not played (the driver cuts it), so it does not count
                std::size_t quiet=0;
                while(quiet<waiting.size()&&std::fabs(waiting[quiet])<0.002f) ++quiet;
                const double ready_ms=double(waiting.size()-quiet)*1000.0/double(db->sample_rate())/speed;
                // a margin for pieces that take longer per half-phone than the ones timed so far (measured: up to about
                // twice as long after the short first piece alone, less once more has been timed)
                const double margin=ci==0?2.0:1.5;
                if(last||ready_ms>=margin*next_ms+30) started=true;
                if(output->is_stopped()) ok=false;
                else if(started)
                  {
                    if(std::FILE* po=fasih_us::prof_out()) std::fprintf(po,"engine passes its first sound %.0f ms into the message, with %.0f ms of sound ready (next piece about %.0f ms)\n",fasih_us::prof_ms()-t_msg,ready_ms,next_ms);
                    ok=pass(waiting.data(),waiting.size(),last);
                    std::vector<float>().swap(waiting);
                  }
              }
            else ok=pass(out.data(),out.size(),a1>=T.size());
          }
        c0=c1;
      }
  }
}
