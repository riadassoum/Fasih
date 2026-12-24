#include <chrono>
#include <complex>
/* Fasih unit-selection core (concatenative, non-neural).
   Copyright (C) 2026 Riad Assoum.  GPL-2.0-or-later, like RHVoice. */
#include "us_core.hpp"
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <map>
#include <array>
#include <cstdio>
#include <cstdlib>
#include <random>
#include <thread>
#include <exception>
#include "miniz/miniz.h"
#ifdef FASIH_US_OPUS
#include <opus.h>
#endif
#if defined(__SSE2__)
#include <emmintrin.h>
#endif
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#else
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#endif

namespace fasih_us
{
  std::FILE* prof_out()
  {
    static std::FILE* f=[]()->std::FILE*{
      if(std::getenv("FASIH_PROFILE")) return stderr;
      char path[1024]={0};
#ifdef _WIN32
      // the process's own environment (NVDA sets it from Python), not this library's C runtime copy
      DWORD n=GetEnvironmentVariableA("FASIH_PROFILE_FILE",path,sizeof path);
      if(n==0||n>=sizeof path) return nullptr;
#else
      const char* e=std::getenv("FASIH_PROFILE_FILE");
      if(!e||std::strlen(e)>=sizeof path) return nullptr;
      std::strcpy(path,e);
#endif
      std::FILE* o=std::fopen(path,"a");
      // 3.0: unbuffered (each line is written whole): Windows treats a line buffer as a full one, so lines reached the
      // log in 4 KB lumps cut in the middle, mixed with the driver's lines
      if(o) std::setvbuf(o,nullptr,_IONBF,0);
      return o;
    }();
    return f;
  }
  double prof_ms(){ return std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

  namespace
  {
    std::string join_path(const std::string& a,const std::string& b)
    {
      if(a.empty()) return b;
      char c=a.back();
      return (c=='/'||c=='\\')?a+b:a+"/"+b;
    }

    std::vector<std::string> split_tabs(const std::string& s)
    {
      std::vector<std::string> r; std::string cur;
      for(char c: s){ if(c=='\t'){r.push_back(cur);cur.clear();} else if(c!='\r') cur+=c; }
      r.push_back(cur);
      return r;
    }

    std::vector<std::string> split_spaces(const std::string& s)
    {
      std::vector<std::string> r; std::istringstream is(s); std::string t;
      while(is>>t) r.push_back(t);
      return r;
    }

    uint64_t key3(int p,int h,int n){return (uint64_t(uint32_t(p))<<24)^(uint64_t(h)<<20)^uint64_t(uint32_t(n+1));}

#ifdef _WIN32
    std::wstring widen(const std::string& s)
    {
      int n=MultiByteToWideChar(CP_UTF8,0,s.c_str(),-1,nullptr,0);
      std::wstring w(n,0); MultiByteToWideChar(CP_UTF8,0,s.c_str(),-1,&w[0],n);
      if(!w.empty()&&w.back()==0) w.pop_back();
      return w;
    }
#endif

    // 2.2: UTF-16 paths on Windows with every compiler (the add-on's own build is zig/libc++, where the narrow path
    // failed for a user name in Arabic), and one test for existence that agrees with opening
    std::ifstream open_try(const std::string& p,std::ios::openmode m=std::ios::in)
    {
#ifdef _WIN32
      return std::ifstream(widen(p).c_str(),m);
#else
      return std::ifstream(p,m);
#endif
    }

    bool file_exists(const std::string& p){ return bool(open_try(p,std::ios::binary)); }

    std::ifstream open_in(const std::string& p,std::ios::openmode m=std::ios::in)
    {
      std::ifstream f=open_try(p,m);
      if(!f) throw std::runtime_error("fasih_us: cannot open "+p);
      return f;
    }
  }

  namespace
  {
    struct half_table
    {
      float t[65536];
      half_table()
      {
        for(uint32_t h=0;h<65536;++h)
          {
            uint32_t sg=(h&0x8000u)<<16, e=(h>>10)&0x1f, m=h&0x3ff, r;
            if(e==0){ if(m==0) r=sg; else { e=127-15+1; while(!(m&0x400)){m<<=1;--e;} m&=0x3ff; r=sg|(e<<23)|(m<<13);} }
            else if(e==31) r=sg|0x7f800000u|(m<<13);
            else r=sg|((e+112)<<23)|(m<<13);
            std::memcpy(&t[h],&r,4);
          }
      }
    };
    const half_table& halves(){ static const half_table t; return t; }
  }
  float half_to_float(uint16_t h){ return halves().t[h]; }

  bool contiguous(const std::vector<unit>& U,int64_t a,int64_t b)
  {
    return a>=0&&b==a+1&&size_t(b)<U.size()&&U[a].utt==U[b].utt&&U[a].end==U[b].start;
  }

  void mapped_file::open(const std::string& path)
  {
    release();
#ifdef _WIN32
    HANDLE f=CreateFileW(widen(path).c_str(),GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL|FILE_FLAG_RANDOM_ACCESS,nullptr);
    if(f==INVALID_HANDLE_VALUE) throw std::runtime_error("fasih_us: cannot open "+path);
    fh=f;
    LARGE_INTEGER sz; if(!GetFileSizeEx(f,&sz)) throw std::runtime_error("fasih_us: cannot size "+path);
    if(sz.QuadPart==0) return;
    HANDLE m=CreateFileMappingW(f,nullptr,PAGE_READONLY,0,0,nullptr);
    if(!m) throw std::runtime_error("fasih_us: cannot map "+path);
    mh=m;
    p=(const unsigned char*)MapViewOfFile(m,FILE_MAP_READ,0,0,0);
    if(!p) throw std::runtime_error("fasih_us: cannot map "+path);
    size=size_t(sz.QuadPart);
#else
    int fd=::open(path.c_str(),O_RDONLY);
    if(fd<0) throw std::runtime_error("fasih_us: cannot open "+path);
    struct stat st;
    if(fstat(fd,&st)!=0){ ::close(fd); throw std::runtime_error("fasih_us: cannot size "+path); }
    if(st.st_size==0){ ::close(fd); return; }
    void* q=mmap(nullptr,st.st_size,PROT_READ,MAP_SHARED,fd,0);
    ::close(fd);
    if(q==MAP_FAILED) throw std::runtime_error("fasih_us: cannot map "+path);
    p=(const unsigned char*)q; size=size_t(st.st_size);
#endif
  }

  void mapped_file::release()
  {
#ifdef _WIN32
    if(p) UnmapViewOfFile(p);
    if(mh) CloseHandle((HANDLE)mh);
    if(fh) CloseHandle((HANDLE)fh);
#else
    if(p&&size) munmap((void*)p,size);
#endif
    p=nullptr; size=0; fh=mh=nullptr;
  }

  voice::voice(const std::string& dir)
  {
    folder=dir;
    for(int i=0;i<NC_MAX;++i) w.ctx[i]=0;
    load_layout(join_path(dir,"layout.txt"));
    {
      auto f=open_in(join_path(dir,"phones.txt")); std::string l;
      while(std::getline(f,l)){ if(!l.empty()&&l.back()=='\r') l.pop_back(); if(l.empty()) continue; phone_ids[l]=phones.size(); phones.push_back(l);}
    }
    load_context(join_path(dir,"context.txt"));
    load_units(join_path(dir,"units.bin"));
    bool mel=file_exists(join_path(dir,"mel.bin"));
#ifdef FASIH_US_OPUS
    opus=file_exists(join_path(dir,"audio.opa"));
#endif
    if(mel) load_mel(join_path(dir,"mel.bin"));
    // a spectrum voice needs no audio; one with both keeps the audio for speaking without the vocoder
    if(opus||!mel||file_exists(join_path(dir,"audio.pcm")))
      { try { load_audio(join_path(dir,opus?"audio.opa":"audio.pcm")); } catch(...) { if(!mel) throw; audio_file.release(); pcm=nullptr; opa=nullptr; opus=false; } }
    // 2.2: the units must lie inside the recordings, and (uncompressed audio) the recordings inside the file: the
    // corpus's own lengths no longer widen what may be read
    for(auto& x: utts) n_samples=std::max<uint64_t>(n_samples,x.first+x.second);
    if(pcm&&n_samples>map_size/2) throw std::runtime_error("fasih_us: audio.pcm is shorter than units.bin says");
    if(file_exists(join_path(dir,"weights.txt"))) load_weights(join_path(dir,"weights.txt"));
    try{ load_marks(join_path(dir,"marks.bin")); } catch(...) {mark_off.clear();}
    try{ load_models(join_path(dir,"models.bin")); } catch(...) {trees.clear(); questions.clear();}
    try{ load_phonesim(join_path(dir,"phonesim.txt")); } catch(...) {sim.clear();}
    // 2.1: avoid.txt lists stretches of the recordings never to use, one per line: recording number, start and end
    // in seconds. For words the speaker said differently from their spelling, such as a foreign name or loanword
    // (Haytham's "argan" written with ghayn but said with g); the voice's recordings and models stay untouched.
    {
      std::ifstream af(join_path(dir,"avoid.txt")); std::string l;
      while(std::getline(af,l))
        {
          std::istringstream is(l); uint32_t ut; double a0,a1;
          if(l.empty()||l[0]=='#'||!(is>>ut>>a0>>a1)||ut>=utts.size()) continue;
          // 2.2: an interval must be finite, in order and inside its recording
          if(!std::isfinite(a0)||!std::isfinite(a1)||a0<0||a1<=a0||a0*sr>double(utts[ut].second)) continue;
          a1=std::min(a1,double(utts[ut].second)/sr);
          const uint64_t b=utts[ut].first+uint64_t(a0*sr), e=utts[ut].first+uint64_t(a1*sr);
          for(auto& x: u) if(x.utt==ut&&x.end>b&&x.start<e) x.quality=255;
        }
    }
    restore_pitch();        // before build_index(), which takes the creak limit from the units' pitch
    build_index();
    {
      // 2.2: the speaker's average log F0, the centre the join network's pitch inputs work around
      double sum=0; size_t cnt=0;
      for(const auto& x: u){ if(x.lf0l>0){sum+=x.lf0l;++cnt;} if(x.lf0r>0){sum+=x.lf0r;++cnt;} }
      mean_lf0=cnt?float(sum/cnt):std::log(120.0f);
    }
  }

  // 3.1: voice packs store each unit edge's log F0 inside a 256-entry codebook shared with two spectral numbers, which
  // puts it about 1.5 semitones off (median). The pitch marks are exact, so the pitch at every edge is measured again
  // from them: the median period within 15 ms of the edge, or unvoiced (-1) when most marks there are unvoiced.
  void voice::restore_pitch()
  {
    if(!has_marks()) return;
    {
      // a voice trained on this computer and never packed has its own exact numbers: far more than 256 of them
      std::unordered_map<float,char> seen;
      for(const auto& x: u){ seen[x.lf0l]=1; if(seen.size()>256) return; }
    }
    const int64_t W=sr*15/1000;
    std::vector<double> P;
    std::vector<uint32_t> mb; uint32_t marked=~0u, nm=0;       // the marks of the recording being measured
    auto measure=[&](uint32_t ut,uint64_t at,float old)->float{
      if(ut!=marked){ marks(ut,nm,mb); marked=ut; }
      const uint32_t* M=mb.data(); if(nm<3) return old;
      const int64_t c=int64_t(at-utts[ut].first);
      const uint32_t* q=std::lower_bound(M,M+nm,uint32_t(std::max<int64_t>(0,c-W))*2);
      P.clear(); size_t total=0;
      for(;q+1<M+nm&&int64_t(*q>>1)<=c+W;++q)
        {
          ++total;
          if(!(q[0]&1)||!(q[1]&1)) continue;
          const double d=double((q[1]>>1)-(q[0]>>1));
          if(d>=sr/500.0&&d<=sr/50.0) P.push_back(d);
        }
      if(P.empty()||P.size()*2<total) return -1.0f;
      std::nth_element(P.begin(),P.begin()+P.size()/2,P.end());
      return float(std::log(sr/P[P.size()/2]));
    };
    for(size_t i=0;i<u.size();++i)
      {
        unit& x=u[i];
        // neighbouring units share an edge: measured once
        const bool same=i>0&&u[i-1].utt==x.utt&&u[i-1].end==x.start;
        x.lf0l=same?u[i-1].lf0r:measure(x.utt,x.start,x.lf0l);
        x.lf0r=measure(x.utt,x.end,x.lf0r);
      }
  }

  voice::~voice()
  {
    // the mappings release themselves (mapped_file); the audio mapping was not released for an Opus voice, nor the
    // spectrum file ever
  }

  void voice::load_layout(const std::string& path)
  {
    auto f=open_in(path); std::string l;
    while(std::getline(f,l))
      {
        if(!l.empty()&&l.back()=='\r') l.pop_back();
        if(l.empty()) continue;
        auto p=split_tabs(l);
        while(p.size()<3) p.push_back("");
        layout.push_back({p[0],p[1],p[2]});
      }
    for(size_t i=0;i<layout.size();++i)
      {
        if(layout[i].name=="name") f_name=i;
        else if(layout[i].name=="prev_name") f_prev=i;
        else if(layout[i].name=="next_name") f_next=i;
      }
    if(f_name<0) throw std::runtime_error("fasih_us: layout without name");
  }

  void voice::load_context(const std::string& path)
  {
    auto f=open_in(path); std::string l;
    while(std::getline(f,l))
      {
        if(!l.empty()&&l.back()=='\r') l.pop_back();
        if(l.empty()) continue;
        auto p=split_tabs(l);
        while(p.size()<3) p.push_back("");
        ctxdef d; d.name=p[0]; d.clip=p[1].empty()?-1:std::stoi(p[1]); d.field=-1;
        auto vals=split_spaces(p[2]);
        for(size_t i=0;i<vals.size();++i) d.vals[vals[i]]=i;
        for(size_t i=0;i<layout.size();++i) if(layout[i].name==d.name) d.field=i;
        ctxdefs.push_back(d);
      }
    nc=ctxdefs.size();
    for(int k=0;k<int(ctxdefs.size());++k)
      {
        auto it=ctxdefs[k].vals.find("pau");
        if(ctxdefs[k].name=="prev_name"){k_prev=k; pau_prev=(it==ctxdefs[k].vals.end())?-1:it->second;}
        if(ctxdefs[k].name=="next_name"){k_next=k; pau_next=(it==ctxdefs[k].vals.end())?-1:it->second;}
      }
    ctx_side.assign(nc,0);
    for(int k=0;k<nc;++k)
      {
        const std::string& n=ctxdefs[k].name;
        if(n=="prev_name"||n=="prev_prev_name"||n=="prev_syl_stress") ctx_side[k]=-1;
        if(n=="next_name"||n=="next_next_name"||n=="next_syl_stress") ctx_side[k]=1;
      }
    if(nc>NC_MAX) throw std::runtime_error("fasih_us: too many context features");
    // default target weights
    for(int k=0;k<nc;++k)
      {
        const std::string& n=ctxdefs[k].name;
        double v=0.3;
        if(n=="prev_name"||n=="next_name") v=2.0;
        else if(n=="prev_prev_name"||n=="next_next_name") v=0.5;
        else if(n=="syl_stress") v=1.5;
        else if(n=="syl_pos_in_phrase_bw") v=1.5;
        else if(n=="word_pos_in_phrase_bw"||n=="phrase_pos_in_utt_bw") v=1.0;
        else if(n=="syl_pos_in_phrase_fw"||n=="syl_pos_in_word_bw") v=0.6;
        else if(n=="next_syl_stress"||n=="pos_in_word_bw") v=0.5;
        else if(n=="pos_in_syl_fw"||n=="pos_in_syl_bw") v=0.4;
        else if(n=="utt_type") v=1.5;
        w.ctx[k]=v;
      }
  }

  void voice::load_weights(const std::string& path)
  {
    // 2.2: each line on its own: a value that is not a finite number, or a cost below zero, is skipped (a warning on
    // stderr) instead of stopping the file half way with the rest at their defaults; unknown or retired keys are fine.
    // level_db may be negative. f0 and target are read but the search scores no pitch target (retired, see README).
    auto f=open_in(path); std::string l;
    while(std::getline(f,l))
      {
        auto p=split_spaces(l);
        if(p.size()<2||p[0][0]=='#') continue;
        double v;
        try { size_t used=0; v=std::stod(p[1],&used); if(used!=p[1].size()) throw std::invalid_argument(p[1]); }
        catch(...) { std::fprintf(stderr,"fasih_us: weights.txt: %s is not a number\n",p[0].c_str()); continue; }
        if(!std::isfinite(v)||(v<0&&p[0]!="level_db")) { std::fprintf(stderr,"fasih_us: weights.txt: %s out of range\n",p[0].c_str()); continue; }
        bool done=false;
        for(int k=0;k<nc;++k) if(ctxdefs[k].name==p[0]){w.ctx[k]=v;done=true;}
        if(done) continue;
        if(p[0]=="join_spec") w.join_spec=v;
        else if(p[0]=="join_f0") w.join_f0=v;
        else if(p[0]=="join_f0_free") w.join_f0_free=v;
        else if(p[0]=="melody") w.melody=v;
        else if(p[0]=="join_energy") w.join_energy=v;
        else if(p[0]=="join_pace") w.join_pace=v;
        else if(p[0]=="level_db") w.level_db=v;
        else if(p[0]=="join_smooth") w.join_smooth=v;
        else if(p[0]=="rate") w.rate=v;
        else if(p[0]=="join_register") w.join_register=v;
        else if(p[0]=="join_vuv") w.join_vuv=v;
        else if(p[0]=="join_base_mid") w.join_base_mid=v;
        else if(p[0]=="join_base_edge") w.join_base_edge=v;
        else if(p[0]=="join_base_stop") w.join_base_stop=v;
        else if(p[0]=="join_creak") w.join_creak=v;
        else if(p[0]=="target") w.target=v;
        else if(p[0]=="join") w.join=v;
        else if(p[0]=="max_cands") w.max_cands=int(v);
        else if(p[0]=="preselect") w.preselect=int(v);
        else if(p[0]=="first_piece") w.first_piece=int(v);
        else if(p[0]=="ling") w.ling=v;
        else if(p[0]=="vocoder") w.vocoder=v;
        else if(p[0]=="dur") w.dur=v;
        else if(p[0]=="f0") w.f0=v;
        else if(p[0]=="spec") w.spec=v;
        else if(p[0]=="quality") w.quality=v;
      }
    // 2.1: every join costs four times more in the search, so a sentence is built from longer stretches of
    // recording and fewer splices. Measured on Samar, Jana and Haytham Premium: higher naturalness (UTMOS)
    // for all three, the same clarity, and the same time to first sound.
    w.join*=4.0;
    // 3.1: with exact pitch, half the weight is enough, and leaves more room for the spectrum and the melody
    w.join_f0*=0.5;
  }

  void voice::load_units(const std::string& path)
  {
    auto f=open_in(path,std::ios::binary);
    char magic[8]; f.read(magic,8);
    int uver=0;
    if(std::memcmp(magic,"FSUV0002",8)==0) uver=2;
    else if(std::memcmp(magic,"FSUV0003",8)==0) uver=3;
    else throw std::runtime_error("fasih_us: bad units.bin");
    uint32_t hdr[5]; f.read((char*)hdr,sizeof(hdr));
    uint32_t nu=hdr[0], nutt=hdr[1]; jd=hdr[2]; uint32_t nc_file=hdr[3]; sr=hdr[4];
    if(!f||jd<1||jd>JD_MAX||int(nc_file)!=nc) throw std::runtime_error("fasih_us: units.bin does not match context.txt");
    // 2.2: a header that cannot be right is refused before anything is allocated from it
    if(sr<8000||sr>96000) throw std::runtime_error("fasih_us: units.bin: bad sample rate");
    {
      std::streampos here=f.tellg(); f.seekg(0,std::ios::end); const uint64_t fsize=uint64_t(f.tellg()); f.seekg(here);
      const uint64_t per_unit=(uver==3)?uint64_t(16+nc+2*(jd+1)):uint64_t(16+nc+4*(jd+1));
      if(nu==0||uint64_t(nutt)*20>fsize||uint64_t(nu)*per_unit>fsize) throw std::runtime_error("fasih_us: units.bin is truncated");
    }
    std::vector<float> sd(jd); f.read((char*)sd.data(),4*jd);
    utts.resize(nutt); utt_pace.resize(nutt); utt_lf0.resize(nutt);
    for(uint32_t i=0;i<nutt;++i)
      {
        uint64_t b; uint32_t n; float pace,lf; f.read((char*)&b,8); f.read((char*)&n,4); f.read((char*)&pace,4); f.read((char*)&lf,4);
        if(!f||!std::isfinite(pace)||!std::isfinite(lf)||b>(uint64_t(1)<<40)) throw std::runtime_error("fasih_us: units.bin: bad recording table");
        utts[i]={b,n}; utt_pace[i]=std::log(std::max(pace,1.0f)); utt_lf0[i]=lf;
      }
    auto h2f=[](uint16_t h)->float{
      uint32_t s=(h&0x8000u)<<16, e=(h>>10)&0x1f, m=h&0x3ff, r;
      if(e==0){ if(m==0) r=s; else { e=127-15+1; while(!(m&0x400)){m<<=1;--e;} m&=0x3ff; r=s|(e<<23)|(m<<13);} }
      else if(e==31) r=s|0x7f800000u|(m<<13);
      else r=s|((e+112)<<23)|(m<<13);
      float x; std::memcpy(&x,&r,4); return x;
    };
    u.resize(nu);
    std::vector<uint16_t> hb(jd+1);
    if(uver==3)
      {
        // compact form: a bitmask of shared right edges, the fixed part of every unit, then unshared right edges
        std::vector<uint8_t> mask((nu+7)/8); f.read((char*)mask.data(),mask.size());
        const size_t fixed=16+nc+2*(jd+1);
        std::vector<char> rec(fixed);
        std::vector<std::array<uint16_t,JD_MAX+1>> left(nu);
        for(uint32_t i=0;i<nu;++i)
          {
            unit& x=u[i]; f.read(rec.data(),fixed);
            uint16_t p; uint8_t h,pad; uint32_t ut,a,b;
            std::memcpy(&p,&rec[0],2); h=rec[2]; pad=rec[3]; std::memcpy(&ut,&rec[4],4); std::memcpy(&a,&rec[8],4); std::memcpy(&b,&rec[12],4);
            if(ut>=nutt||a>b||b>utts[ut].second||h>1) throw std::runtime_error("fasih_us: units.bin: a unit outside its recording");
            x.phone=p; x.half=h; x.utt=ut; x.quality=pad; x.start=utts[ut].first+a; x.end=utts[ut].first+b;
            x.logdur=float(std::log(double(std::max<uint32_t>(b>a?b-a:1,1))));
            std::memset(x.ctx,0,sizeof(x.ctx)); std::memcpy(x.ctx,&rec[16],nc);
            std::memcpy(left[i].data(),&rec[16+nc],2*(jd+1));
            for(uint32_t k=0;k<jd;++k) x.jl[k]=left[i][k]; x.lf0l=h2f(left[i][jd]);
          }
        for(uint32_t i=0;i<nu;++i)
          {
            unit& x=u[i];
            bool shared=(mask[i>>3]>>(i&7))&1;
            // 2.23: the last unit has no next unit to share its edge with: a damaged file is refused, not read past its end
            if(shared&&i+1>=nu) throw std::runtime_error("fasih_us: units.bin: the last unit shares an edge");
            if(shared) for(uint32_t k=0;k<=jd;++k) hb[k]=left[i+1][k];
            else f.read((char*)hb.data(),2*(jd+1));
            x.own_end=-1; x.lf0r=h2f(hb[jd]);
            if(!shared){ x.own_end=int32_t(jr_own.size()/jd); jr_own.insert(jr_own.end(),hb.begin(),hb.begin()+jd); }
          }
      }
    else
    for(auto& x: u)
      {
        uint16_t p; uint8_t h,pad; uint32_t ut,a,b;
        f.read((char*)&p,2); f.read((char*)&h,1); f.read((char*)&pad,1); f.read((char*)&ut,4); f.read((char*)&a,4); f.read((char*)&b,4);
        if(!f||ut>=nutt||a>b||b>utts[ut].second||h>1) throw std::runtime_error("fasih_us: units.bin: a unit outside its recording");
        x.phone=p; x.half=h; x.utt=ut; x.quality=pad;
        x.logdur=float(std::log(double(std::max<uint32_t>(b>a?b-a:1,1)))); x.start=utts[ut].first+a; x.end=utts[ut].first+b;
        std::memset(x.ctx,0,sizeof(x.ctx));
        f.read((char*)x.ctx,nc);
        f.read((char*)hb.data(),2*(jd+1)); for(uint32_t i=0;i<jd;++i) x.jl[i]=hb[i]; x.lf0l=h2f(hb[jd]);
        f.read((char*)hb.data(),2*(jd+1)); x.own_end=int32_t(jr_own.size()/jd); jr_own.insert(jr_own.end(),hb.begin(),hb.begin()+jd); x.lf0r=h2f(hb[jd]);
      }
    jr_own.shrink_to_fit();
    if(!f) throw std::runtime_error("fasih_us: truncated units.bin");
  }

  void voice::load_audio(const std::string& path)
  {
    audio_file.open(path);
    pcm=(const int16_t*)audio_file.p; map_size=audio_file.size;
    if(!pcm) throw std::runtime_error("fasih_us: empty audio");
    if(!opus){ n_samples=map_size/2; return; }
    opa=(const unsigned char*)pcm; pcm=nullptr;
    if(map_size>=24&&std::memcmp(opa,"FSOP0002",8)==0) opa_version=2;
    else if(map_size<24||std::memcmp(opa,"FSOP0001",8)!=0) throw std::runtime_error("fasih_us: bad audio.opa");
    uint32_t h[4]; std::memcpy(h,opa+8,16);
    if(h[0]!=utts.size()||int(h[1])!=sr) throw std::runtime_error("fasih_us: audio.opa does not match units.bin");
    if(h[2]==0||h[2]>uint32_t(sr/10)||h[3]>uint32_t(sr)||24+16*uint64_t(h[0])>map_size) throw std::runtime_error("fasih_us: bad audio.opa header");
    opa_frame=h[2]; opa_la=h[3];
    opa_utts.resize(h[0]);
    for(uint32_t i=0;i<h[0];++i)
      {
        std::memcpy(&opa_utts[i].off,opa+24+16*size_t(i),8); std::memcpy(&opa_utts[i].frames,opa+32+16*size_t(i),4); std::memcpy(&opa_utts[i].samples,opa+36+16*size_t(i),4);
        // 2.2: every recording's packet table inside the file
        const uint64_t table=(opa_version==2?2:4)*(uint64_t(opa_utts[i].frames)+(opa_version==2?0:1));
        if(opa_utts[i].off>map_size||table>map_size-opa_utts[i].off) throw std::runtime_error("fasih_us: audio.opa is truncated");
      }
    for(auto& x: utts) n_samples=std::max<uint64_t>(n_samples,x.first+x.second);
    if(opa_version==1)
      {
        // 2.23: version 1 keeps 32-bit packet offsets: each recording's must rise and stay inside the file, as version 2's
        for(auto& x: opa_utts)
          {
            const unsigned char* tab=opa+x.off; const uint64_t data=x.off+4*(uint64_t(x.frames)+1);
            uint32_t prev=0;
            for(uint32_t i=0;i<=x.frames;++i)
              {
                uint32_t o; std::memcpy(&o,tab+4*size_t(i),4);
                if(o<prev||data+o>map_size) throw std::runtime_error("fasih_us: audio.opa is truncated");
                prev=o;
              }
          }
      }
    if(opa_version==2)
      {
        // packet offsets from the 16-bit sizes, once
        size_t total=0; for(auto& x: opa_utts) total+=x.frames+1;
        opa_offs.resize(total); size_t k=0;
        for(auto& x: opa_utts)
          {
            x.first_off=k; const uint16_t* sz=(const uint16_t*)(opa+x.off); uint32_t o=0;
            for(uint32_t i=0;i<x.frames;++i){ opa_offs[k++]=o; uint16_t z; std::memcpy(&z,sz+i,2); o+=z; }
            opa_offs[k++]=o;
            if(x.off+2*uint64_t(x.frames)+o>map_size) throw std::runtime_error("fasih_us: audio.opa is truncated");
          }
      }
  }

  void voice::read(uint32_t utt,uint64_t a,uint64_t b,float* out) const
  {
    if(b<=a) return;
    if(!opus)
      {
        for(uint64_t p=a;p<b;++p) out[p-a]=sample(p)/32768.0f;
        return;
      }
#ifdef FASIH_US_OPUS
    const uint64_t base=utts[utt].first;
    const opa_utt& U=opa_utts[utt];
    const int64_t ra=int64_t(a-base)+opa_la, rb=int64_t(b-base)+opa_la;   // positions in the decoded stream
    const int FR=opa_frame;
    const int PRE=4;                                                       // 80 ms of decoder pre-roll
    int64_t fa=ra/FR-PRE; if(fa<0) fa=0;
    int64_t fb=(rb+FR-1)/FR; if(fb>int64_t(U.frames)) fb=U.frames;
    int err=0;
    OpusDecoder* dec=opus_decoder_create(sr,1,&err);
    if(err!=OPUS_OK) throw std::runtime_error("fasih_us: opus decoder");
    const uint32_t* offs; const unsigned char* data;
    if(opa_version==2){ offs=opa_offs.data()+U.first_off; data=opa+U.off+2*size_t(U.frames); }
    else { offs=(const uint32_t*)(opa+U.off); data=opa+U.off+4*(size_t(U.frames)+1); }
    std::vector<float> fr(FR);
    std::fill(out,out+(b-a),0.0f);
    for(int64_t f=fa;f<fb;++f)
      {
        uint32_t o0,o1; std::memcpy(&o0,offs+f,4); std::memcpy(&o1,offs+f+1,4);
        int n=opus_decode_float(dec,data+o0,int(o1-o0),fr.data(),FR,0);
        if(n<=0) continue;
        int64_t p0=f*FR;
        for(int j=0;j<n;++j)
          {
            int64_t q=p0+j;
            if(q>=ra&&q<rb) out[q-ra]=fr[j];
          }
      }
    opus_decoder_destroy(dec);
#endif
  }

  void voice::load_mel(const std::string& path)
  {
    mel_file.open(path);
    mel_map=mel_file.p; mel_size=mel_file.size;
    if(!mel_map) throw std::runtime_error("fasih_us: empty mel.bin");
    if(mel_size<28||std::memcmp(mel_map,"FSMEL001",8)!=0) throw std::runtime_error("fasih_us: bad mel.bin");
    uint32_t n,K,hop; float q;
    std::memcpy(&n,mel_map+8,4); std::memcpy(&K,mel_map+12,4); std::memcpy(&q,mel_map+16,4); std::memcpy(&hop,mel_map+20,4);
    if(n!=utts.size()||hop!=256||K==0||K>100||!std::isfinite(q)) throw std::runtime_error("fasih_us: mel.bin does not match units.bin");
    if(424+16*uint64_t(n)>mel_size) throw std::runtime_error("fasih_us: mel.bin is truncated");
    mel_K=K; mel_q=q;
    mel_sil.resize(100); std::memcpy(mel_sil.data(),mel_map+24,400);
    mel_recs.resize(n);
    for(uint32_t i=0;i<n;++i)
      {
        const unsigned char* r=mel_map+424+16*size_t(i); std::memcpy(&mel_recs[i].off,r,8); std::memcpy(&mel_recs[i].T,r+8,4); std::memcpy(&mel_recs[i].csize,r+12,4);
        if(mel_recs[i].off>mel_size||mel_recs[i].csize>mel_size-mel_recs[i].off||mel_recs[i].T>(1u<<22)) throw std::runtime_error("fasih_us: mel.bin is truncated");
      }
    // orthonormal inverse DCT (DCT-III) of the first K coefficients onto 100 bands
    mel_idct.resize(size_t(K)*100);
    for(uint32_t k=0;k<K;++k)
      for(int b=0;b<100;++b)
        mel_idct[size_t(k)*100+b]=float((k==0?std::sqrt(1.0/100):std::sqrt(2.0/100))*std::cos(3.14159265358979323846*(b+0.5)*k/100));
  }

  std::shared_ptr<std::vector<float>> voice::decode_mel(uint32_t utt) const
  {
    {
      std::lock_guard<std::mutex> lock(mel_mutex);
      for(auto it=mel_cache.begin();it!=mel_cache.end();++it)
        if(it->first==utt){ mel_cache.splice(mel_cache.begin(),mel_cache,it); return mel_cache.front().second; }
    }
    const mel_rec& r=mel_recs[utt];
    const size_t ncoef=size_t(r.T)*mel_K;
    std::vector<unsigned char> raw(ncoef*5+16);
    mz_ulong rl=raw.size();
    if(mz_uncompress(raw.data(),&rl,mel_map+r.off,r.csize)!=MZ_OK) throw std::runtime_error("fasih_us: damaged mel.bin");
    auto out=std::make_shared<std::vector<float>>(size_t(r.T)*100,0.0f);
    std::vector<int32_t> prev(mel_K,0);
    size_t p=0;
    for(uint32_t t=0;t<r.T;++t)
      {
        float* row=out->data()+size_t(t)*100;
        for(uint32_t k=0;k<mel_K;++k)
          {
            uint32_t v=0; int sh=0;
            while(p<rl){ unsigned char b=raw[p++]; v|=uint32_t(b&127)<<sh; sh+=7; if(!(b&128)) break; }
            int32_t d=int32_t(v>>1)^-int32_t(v&1);
            prev[k]+=d;
            float c=prev[k]*mel_q;
            const float* basis=&mel_idct[size_t(k)*100];
            for(int b=0;b<100;++b) row[b]+=c*basis[b];
          }
      }
    std::lock_guard<std::mutex> lock(mel_mutex);
    mel_cache.emplace_front(utt,out);
    if(mel_cache.size()>64) mel_cache.pop_back();
    return out;
  }

  void voice::read_mel(uint32_t utt,int64_t f0,int64_t f1,float* out) const
  {
    auto m=decode_mel(utt); const int64_t T=mel_recs[utt].T;
    if(T<=0||!m||m->size()<size_t(T)*100)
      { if(f1>f0) std::fill(out,out+size_t(f1-f0)*100,0.0f); return; }    // 2.23: a recording with no frames is silence
    for(int64_t f=f0;f<f1;++f)
      {
        int64_t g=std::min<int64_t>(std::max<int64_t>(f,0),T-1);
        std::memcpy(out+size_t(f-f0)*100,m->data()+size_t(g)*100,400);
      }
  }

  void voice::load_marks(const std::string& path)
  {
    auto f=open_in(path,std::ios::binary);
    char magic[8]; f.read(magic,8);
    if(std::memcmp(magic,"FSPM0002",8)!=0) throw std::runtime_error("bad marks");
    uint32_t n; f.read((char*)&n,4);
    if(n!=utts.size()) throw std::runtime_error("marks do not match");
    mark_off.assign(1,0); mark_first.assign(n,0);
    f.seekg(0,std::ios::end); const uint64_t fsize=uint64_t(f.tellg()); f.seekg(12);
    mark_data.reserve(size_t(fsize/2));
    for(uint32_t i=0;i<n;++i)
      {
        uint32_t c=0; f.read((char*)&c,4);
        if(!f||uint64_t(c)*2>fsize) throw std::runtime_error("truncated marks");
        const size_t o=mark_data.size(); mark_data.resize(o+c);
        if(c)
          {
            f.read((char*)&mark_first[i],4); mark_data[o]=0;
            f.read((char*)(mark_data.data()+o+1),2*std::streamsize(c-1));
          }
        mark_off.push_back(mark_data.size());
      }
    mark_data.shrink_to_fit();
    if(!f) throw std::runtime_error("truncated marks");
  }

  void voice::load_models(const std::string& path)
  {
    auto f=open_in(path,std::ios::binary);
    char magic[8]; f.read(magic,8);
    if(std::memcmp(magic,"FSUM0001",8)!=0) throw std::runtime_error("bad models");
    uint32_t nq; f.read((char*)&nq,4);
    if(!f||nq>(1u<<20)) throw std::runtime_error("bad models");
    questions.resize(nq);
    for(auto& q: questions)
      {
        uint8_t t; uint16_t fi; f.read((char*)&t,1); f.read((char*)&fi,2);
        q.type=t; q.field=fi;
        if(t==0)
          {
            uint16_t n; f.read((char*)&n,2); std::string s(n,0); f.read(&s[0],n);
            for(auto& x: split_spaces(s)) q.set[x]=1;
          }
      }
    uint32_t nt; f.read((char*)&nt,4);
    trees.resize(nt);
    for(auto& t: trees)
      {
        uint32_t n; f.read((char*)&n,4); f.read((char*)&t.dim,4);
        if(!f||n==0||n>(1u<<24)||t.dim==0||t.dim>64) throw std::runtime_error("bad models");
        t.sd.resize(t.dim); f.read((char*)t.sd.data(),4*t.dim);
        t.feat.resize(n); t.thr.resize(n); t.left.resize(n); t.right.resize(n); t.val.resize(size_t(n)*t.dim);
        f.read((char*)t.feat.data(),4*n); f.read((char*)t.thr.data(),4*n);
        f.read((char*)t.left.data(),4*n); f.read((char*)t.right.data(),4*n);
        f.read((char*)t.val.data(),4*size_t(n)*t.dim);
        if(!f) throw std::runtime_error("truncated models");
        // 2.2: a tree must be a tree: children after their parent and inside it, questions that exist, finite values
        for(uint32_t k=0;k<n;++k)
          {
            if(t.left[k]>=0&&(uint32_t(t.left[k])<=k||uint32_t(t.left[k])>=n||t.right[k]<0||uint32_t(t.right[k])<=k||uint32_t(t.right[k])>=n||uint32_t(t.feat[k])>=nq))
              throw std::runtime_error("bad models");
          }
        for(float x: t.val) if(!std::isfinite(x)) throw std::runtime_error("bad models");
        for(float x: t.sd) if(!std::isfinite(x)||x<=0) throw std::runtime_error("bad models");
      }
    if(!f) throw std::runtime_error("truncated models");
  }

  void voice::load_phonesim(const std::string& path)
  {
    auto f=open_in(path); std::string a,b; float c;
    std::map<std::pair<std::string,std::string>,float> m;
    is_vowel.assign(phones.size(),0); is_stop.assign(phones.size(),0); is_closure.assign(phones.size(),0); is_noise.assign(phones.size(),0);
    for(const char* n: {"f","th","s","sh","S","H","x","h","t","k","q","T","Q"}){ int id=phone_id(n); if(id>=0) is_noise[id]=1; }
    std::string line;
    while(std::getline(f,line))
      {
        std::istringstream is(line);
        if(line.rfind("#vowels",0)==0){ is>>a; while(is>>a){ int id=phone_id(a); if(id>=0) is_vowel[id]=1; } continue; }
        if(line.rfind("#closures",0)==0){ is>>a; while(is>>a){ int id=phone_id(a); if(id>=0) is_closure[id]=1; } continue; }
        if(line.rfind("#stops",0)==0){ is>>a; while(is>>a){ int id=phone_id(a); if(id>=0) is_stop[id]=1; } continue; }
        if(is>>a>>b>>c) m[{a,b}]=c;
      }
    sim.assign(nc,{}); sim_n.assign(nc,0);
    for(int k=0;k<nc;++k)
      {
        const std::string& n=ctxdefs[k].name;
        if(n!="prev_name"&&n!="next_name"&&n!="prev_prev_name"&&n!="next_next_name") continue;
        int N=ctxdefs[k].vals.size(); sim_n[k]=N;
        std::vector<std::string> inv(N);
        for(auto& kv: ctxdefs[k].vals) inv[kv.second]=kv.first;
        sim[k].assign(size_t(N)*N,1.0f);
        for(int i=0;i<N;++i) for(int j=0;j<N;++j)
          {
            if(i==j){sim[k][size_t(i)*N+j]=0; continue;}
            auto it=m.find({inv[i],inv[j]});
            if(it!=m.end()) sim[k][size_t(i)*N+j]=it->second;
          }
      }
  }

  const float* voice::predict(int ti,const std::vector<std::string>& v,int half,char utt_type) const
  {
    const tree& t=trees[ti];
    int node=0;
    while(t.left[node]>=0)
      {
        const question& q=questions[t.feat[node]];
        float x=0;
        if(q.type==0) x=(q.field<int(v.size())&&q.set.count(v[q.field]))?1.0f:0.0f;
        else if(q.type==1)
          {
            const std::string& s=(q.field<int(v.size()))?v[q.field]:std::string("x");
            char* e=nullptr; long n=std::strtol(s.c_str(),&e,10);
            x=(e==s.c_str())?-1.0f:float(n);
          }
        else if(q.type==2) x=float(half);
        else x=(utt_type=='q')?1.0f:(utt_type=='e')?2.0f:0.0f;
        node=(x<=t.thr[node])?t.left[node]:t.right[node];
      }
    return t.val.data()+size_t(node)*t.dim;
  }

  void voice::build_index()
  {
    gone.resize(u.size()); for(size_t i=0;i<u.size();++i) gone[i]=u[i].quality==255;
    {
      std::vector<float> f;
      for(size_t i=0;i<u.size();i+=7) if(u[i].lf0l>0&&u[i].lf0r>0) f.push_back(0.5f*(u[i].lf0l+u[i].lf0r));
      if(!f.empty()){ std::nth_element(f.begin(),f.begin()+f.size()/10,f.end()); creak_lf0=f[f.size()/10]; }
    }
    for(uint32_t i=0;i<u.size();++i)
      {
        const unit& x=u[i];
        // neighbour phone for the half: left half -> prev phone, right half -> next phone
        int kfeat=-1;
        for(int k=0;k<nc;++k)
          if(ctxdefs[k].name==(x.half==0?"prev_name":"next_name")) kfeat=k;
        int nb=-1;
        if(kfeat>=0)
          {
            // ctx holds the vocabulary id; map back to the phone id
            for(auto& kv: ctxdefs[kfeat].vals) if(kv.second==x.ctx[kfeat]){ auto it=phone_ids.find(kv.first); nb=(it==phone_ids.end())?-1:it->second; break;}
          }
        index[key3(x.phone,x.half,nb)].push_back(i);
        auto& wide=index_wide[key3(x.phone,x.half,-2)];
        wide.push_back(i);
      }
    // keep the wide lists short: an even sample (contiguous context copies are made below)
    for(auto& kv: index_wide)
      {
        auto& v=kv.second;
        if(v.size()>400)
          {
            std::vector<uint32_t> s; double step=double(v.size())/400.0;
            for(int i=0;i<400;++i) s.push_back(v[size_t(i*step)]);
            v.swap(s);
          }
      }
    for(auto* m: {&index,&index_wide})
      for(auto& kv: *m)
        {
          kv.second.shrink_to_fit();
          auto& c=pool_ctx[&kv.second]; c.resize(kv.second.size()*size_t(nc));
          for(size_t i=0;i<kv.second.size();++i) std::memcpy(&c[i*nc],u[kv.second[i]].ctx,nc);
        }
  }
  const uint8_t* voice::candidate_ctx(const std::vector<uint32_t>& pool) const
  {
    auto it=pool_ctx.find(&pool);
    return it==pool_ctx.end()?nullptr:it->second.data();
  }

  // 2.23: the heavy lam of the name of God has no phone of its own, so it is found in the recordings by its sounds
  void voice::mark_name_units() const
  {
    name_mark.assign(u.size(),0);
    const int L=phone_id("l"),A=phone_id("a"),UU=phone_id("u"),AA=phone_id("aa"),HH=phone_id("h");
    if(L<0||A<0||AA<0||HH<0) return;
    const int pat[8]={L,L,L,L,AA,AA,HH,HH};
    for(size_t i=1;i+8<=u.size();++i)
      {
        if(u[i].phone!=uint32_t(L)||u[i].half!=0) continue;
        bool ok=true;
        for(int k=0;k<8&&ok;++k) ok=u[i+k].phone==uint32_t(pat[k])&&u[i+k].half==(k&1)&&u[i+k].utt==u[i].utt&&(k==0||contiguous(u,int64_t(i+k-1),int64_t(i+k)));
        const unit& pv=u[i-1];
        ok=ok&&pv.utt==u[i].utt&&contiguous(u,int64_t(i-1),int64_t(i))&&(pv.phone==uint32_t(A)||(UU>=0&&pv.phone==uint32_t(UU)));
        if(!ok) continue;
        bool usable=true;
        for(int k=0;k<6;++k) usable=usable&&u[i+k].quality!=255;    // 2.23: a pruned piece cannot be played
        if(!usable) continue;
        for(int k=0;k<6;++k) name_mark[i+k]=1;
        name_any=true;
      }
  }

  bool voice::name_unit(uint32_t id) const
  {
    std::call_once(name_once,[this]{ mark_name_units(); });
    return id<name_mark.size()&&name_mark[id];
  }

  bool voice::has_name_units() const
  {
    std::call_once(name_once,[this]{ mark_name_units(); });
    return name_any;
  }

  int voice::phone_id(const std::string& p) const
  {
    auto it=phone_ids.find(p);
    return it==phone_ids.end()?-1:it->second;
  }

  int voice::substitute_phone(int phone,int half) const
  {
    if(phone<0||phone>=int(phones.size())||k_prev<0||sim.empty()||!sim_n[k_prev]) return -1;
    const auto& vals=ctxdefs[k_prev].vals;
    auto it=vals.find(phones[phone]);
    if(it==vals.end()) return -1;
    const int N=sim_n[k_prev]; float best=0.999f; int arg=-1;      // only phones phonesim.txt calls similar
    for(auto& kv: vals)
      {
        int p=phone_id(kv.first);
        if(p<0||p==phone||kv.second>=N||it->second>=N) continue;
        float c=sim[k_prev][size_t(it->second)*N+kv.second];
        if(c<best&&!candidates(p,half,-2).empty()){ best=c; arg=p; }
      }
    return arg;
  }

  const std::vector<uint32_t>& voice::candidates(int phone,int half,int neighbour) const
  {
    auto it=index.find(key3(phone,half,neighbour));
    if(it!=index.end()&&it->second.size()>=8) return it->second;
    auto jt=index_wide.find(key3(phone,half,-2));
    if(it!=index.end()&&!it->second.empty()&&(jt==index_wide.end())) return it->second;
    return jt==index_wide.end()?empty:jt->second;
  }

  const int16_t* voice::samples(uint64_t pos) const {return pcm+pos;}
  int16_t voice::sample(uint64_t pos) const {return pos<n_samples?pcm[pos]:0;}

  bool voice::parse_label(const std::string& lab,char utt_type,target& left,target& right) const
  {
    std::vector<std::string> v(layout.size());
    size_t pos=0;
    for(size_t i=0;i<layout.size();++i)
      {
        const field& fd=layout[i];
        if(i==0&&!fd.left.empty()&&lab.compare(0,fd.left.size(),fd.left)==0) pos+=fd.left.size();
        if(fd.right.empty()){ v[i]=lab.substr(std::min(pos,lab.size())); pos=lab.size(); continue;}
        size_t e=lab.find(fd.right,pos);
        if(e==std::string::npos){ v[i]=lab.substr(std::min(pos,lab.size())); pos=lab.size(); continue;}
        v[i]=lab.substr(pos,e-pos); pos=e+fd.right.size();
      }
    const std::string& name=v[f_name];
    left=target(); right=target();
    if(name=="pau"||phone_id(name)<0)
      {
        left.phone=-1; left.pause_ms=0;
        return false;
      }
    for(int h=0;h<2;++h)
      {
        target& t=(h==0)?left:right;
        t.phone=phone_id(name); t.half=h; t.pause_ms=0;
        int nf=(h==0)?f_prev:f_next;
        t.neighbour=(nf>=0)?phone_id(v[nf]):-1;
        for(int k=0;k<nc;++k)
          {
            const ctxdef& d=ctxdefs[k];
            t.known[k]=true;
            if(d.name=="utt_type"){ t.ctx[k]=(utt_type=='q')?1:(utt_type=='e')?2:0; continue;}
            if(d.field<0){t.known[k]=false;t.ctx[k]=0;continue;}
            const std::string& s=v[d.field];
            if(d.clip>=0)
              {
                char* endp=nullptr; long x=std::strtol(s.c_str(),&endp,10);
                if(endp==s.c_str()) x=0;
                t.ctx[k]=uint8_t(std::max(0L,std::min<long>(x,d.clip)));
              }
            else
              {
                auto it=d.vals.find(s);
                if(it==d.vals.end()){t.known[k]=false;t.ctx[k]=255;}
                else t.ctx[k]=uint8_t(it->second);
              }
          }
        if(has_models())
          {
            t.pred=true;
            t.pdur=predict(0,v,h,utt_type)[0];
            t.plf0=predict(1,v,h,utt_type)[0];
            const float* ps=predict(2,v,h,utt_type);
            for(int i=0;i<jd&&i<int(trees[2].dim);++i) t.pspec[i]=ps[i];
          }
      }
    return true;
  }

  namespace
  {
    // 3.1: the cost of a pitch step at a join (log F0): free when too small to hear, then growing with its size
    inline double pitch_step(const weights& w,double a,double b)
    {
      return w.join_f0*std::max(0.0,std::fabs(a-b)-w.join_f0_free)*10.0;
    }

    // cost of one context feature of a unit (value val) against a target whose feature k is known
    double feature_cost(const voice& v,const target& t,int k,uint8_t val)
    {
      const weights& w=v.get_weights();
      if(w.ctx[k]==0||t.ctx[k]==val) return 0;
      double side=1.0;
      if(v.ctx_side[k])
        {
          bool vowel=!v.is_vowel.empty()&&t.phone>=0&&t.phone<int(v.is_vowel.size())&&v.is_vowel[t.phone];
          side=vowel?1.25:(((v.ctx_side[k]<0)==(t.half==0))?1.5:0.5);
        }
      double m=1.0;
      if(!v.sim.empty()&&v.sim_n[k]&&t.ctx[k]<v.sim_n[k]&&val<v.sim_n[k]) m=v.sim[k][size_t(t.ctx[k])*v.sim_n[k]+val];
      return w.ctx[k]*side*m;
    }

    // the cost of a context feature whose value the target does not know
    double unknown_cost(const voice& v,const target& t,int k)
    {
      double side=1.0;
      if(v.ctx_side[k]){ bool vowel=!v.is_vowel.empty()&&t.phone>=0&&t.phone<int(v.is_vowel.size())&&v.is_vowel[t.phone];
        side=vowel?1.25:(((v.ctx_side[k]<0)==(t.half==0))?1.5:0.5);}
      return v.get_weights().ctx[k]*side;
    }

    // td (3.1.2): the context costs of this target already worked out for every value (the same numbers, added in the same order)
    double target_cost(const voice& v,const target& t,const unit& x,bool ling_only=false,const double* td=nullptr)
    {
      const weights& w=v.get_weights();
      double c=0;
      int nc=v.nctx();
      if(td) for(int k=0;k<nc;++k){ if(w.ctx[k]!=0) c+=td[size_t(k)*256+x.ctx[k]]; }
      else for(int k=0;k<nc;++k)
        {
          if(w.ctx[k]==0) continue;
          if(!t.known[k])
            {
              c+=unknown_cost(v,t,k); continue;
            }
          c+=feature_cost(v,t,k,x.ctx[k]);
        }
      if(!t.pred||ling_only) return c;
      // hybrid: distance to the statistical predictions, in units of the models' own spread
      const auto& T=v.trees;
      double d=c*w.ling;
      d+=w.dur*std::fabs(x.logdur-t.pdur)/T[0].sd[0];
      double e=0; int n=std::min<int>(v.jdim(),T[2].dim); const uint16_t* xr=v.end_features(x);
      for(int i=0;i<n;++i){ double z=(0.5*(half_to_float(x.jl[i])+half_to_float(xr[i]))-t.pspec[i])/T[2].sd[i]; e+=z*z; }
      d+=w.spec*std::sqrt(e/std::max(n,1));
      d+=w.quality*x.quality/20.0;
      if(w.melody>0&&x.lf0l>0&&x.lf0r>0) d+=w.melody*std::fabs(0.5*(x.lf0l+x.lf0r)-t.plf0)/T[1].sd[0];   // 3.1
      // 2.1: a consonant that is both stretched (over 1.4 times the predicted length) and flagged as poor is a sound held
      // and devoiced before a pause; mid-phrase it is heard as an extra vowel (Khaled's مَرْحَبًا as مَرِ... حَبًا): a last resort
      { bool vow=t.phone>=0&&t.phone<int(v.is_vowel.size())&&v.is_vowel[t.phone];
        if(!vow&&x.quality>20&&x.logdur-t.pdur>0.34) d+=10.0; }
      return d;
    }

    // 2.2: join_cost() is gone: nothing called it (the search computes its joins inline, below)
  }

  namespace
  {
    double target_cost_base(const voice& v,const target& t)
    {
      const weights& w=v.get_weights(); double c=0;
      for(int k=0;k<v.nctx();++k) if(w.ctx[k]!=0&&!t.known[k]){ double side=1.0;
          if(v.ctx_side[k]){ bool vowel=!v.is_vowel.empty()&&t.phone>=0&&t.phone<int(v.is_vowel.size())&&v.is_vowel[t.phone];
            side=vowel?1.25:(((v.ctx_side[k]<0)==(t.half==0))?1.5:0.5);}
          c+=w.ctx[k]*side; }
      return c;
    }
  }

  double mark_lone(const voice& v,std::vector<target>& T)
  {
    size_t sounds=0, phrases=0, first=T.size(), last=0;
    for(size_t k=0;k<T.size();++k)
      if(T[k].phone>=0){ ++sounds; if(k==0||T[k-1].phone<0) ++phrases; first=std::min(first,k); last=k; }
    if(phrases!=1||v.is_vowel.empty()) return 0;
    const double lone=std::max(0.0,std::min(1.0,(14.0-double(sounds))/4.0));
    if(lone<=0) return 0;
    for(size_t k=first;k<=last;++k)
      {
        target& t=T[k];
        if(size_t(t.phone)>=v.is_vowel.size()) continue;
        // a consonant inside the word is not twice as long as the voice usually says it: the l of أَلِف was predicted, and said,
        // three times as long in Khaled (heard as اللف)
        const bool inside=T[k].phone!=T[first].phone&&T[k].phone!=T[last].phone;
        if(inside&&!v.is_vowel[t.phone]&&t.pred)
          {
            std::vector<float> d;
            for(uint32_t id: v.candidates(t.phone,t.half,-1)) d.push_back(v.units()[id].logdur);
            if(d.size()<20) continue;
            std::nth_element(d.begin(),d.begin()+d.size()/2,d.end());
            if(t.pdur>d[d.size()/2]+0.69f) t.pdur=d[d.size()/2]+0.18f;      // only when over twice as long
          }
      }
    return lone;
  }

  namespace
  {
    // 3.1.2: what is known cheaply about the previous candidates of a step of the search, dearest last
    struct low_parts { std::vector<float> ca,lf0,creak,pace,reg,utt,low; };

    // a cost no path through these candidates can be under: everything a join costs but its spectra and its network. In
    // single precision, so a ten-thousandth is taken off: the exact cost is worked out for whatever is not clearly dearer
    void low_joins(const weights& w,low_parts& L,size_t from,size_t to,double base_,float lf0,float creak,float pace,float reg,float utt)
    {
      const float base=float(base_), jf=float(w.join_f0*10.0), free_=float(w.join_f0_free), jv=float(w.join_vuv), jc=float(w.join_creak),
        jp=float(w.join_pace), jr=float(w.join_register), jw=float(w.join);
      const float *ca=L.ca.data(), *lf=L.lf0.data(), *cr=L.creak.data(), *pa=L.pace.data(), *rg=L.reg.data(), *ut=L.utt.data();
      float* low=L.low.data();
      const float vb=lf0>0?1.0f:0.0f, rb=reg>0?1.0f:0.0f;
      size_t q=from;
#if defined(__SSE2__)
      {
        const __m128 zero=_mm_setzero_ps(), pos=_mm_castsi128_ps(_mm_set1_epi32(0x7fffffff));
        const __m128 VB=vb>0?_mm_castsi128_ps(_mm_set1_epi32(-1)):zero, RB=rb>0?_mm_castsi128_ps(_mm_set1_epi32(-1)):zero;
        const __m128 LF=_mm_set1_ps(lf0), CR=_mm_set1_ps(creak), PA=_mm_set1_ps(pace), RG=_mm_set1_ps(reg), UT=_mm_set1_ps(utt);
        const __m128 B=_mm_set1_ps(base), JF=_mm_set1_ps(jf), FR=_mm_set1_ps(free_), JV=_mm_set1_ps(jv), JC=_mm_set1_ps(jc), JP=_mm_set1_ps(jp), JR=_mm_set1_ps(jr), JW=_mm_set1_ps(jw);
        const __m128 one=_mm_set1_ps(1.0f), eps=_mm_set1_ps(1e-4f);
        for(;q+4<=to+3;q+=4)                     // the arrays have room for a last group of four
          {
            const __m128 l=_mm_loadu_ps(lf+q), va=_mm_cmpgt_ps(l,zero), both=_mm_and_ps(va,VB), lone=_mm_xor_ps(va,VB);
            const __m128 d=_mm_max_ps(_mm_sub_ps(_mm_and_ps(_mm_sub_ps(l,LF),pos),FR),zero);
            __m128 j=_mm_add_ps(_mm_mul_ps(JF,d),_mm_and_ps(_mm_cmpneq_ps(_mm_loadu_ps(cr+q),CR),JC));
            j=_mm_add_ps(_mm_and_ps(j,both),_mm_and_ps(JV,lone));
            const __m128 g=_mm_loadu_ps(rg+q), rr=_mm_and_ps(_mm_cmpgt_ps(g,zero),RB);
            __m128 o=_mm_mul_ps(JP,_mm_and_ps(_mm_sub_ps(_mm_loadu_ps(pa+q),PA),pos));
            o=_mm_add_ps(o,_mm_and_ps(rr,_mm_mul_ps(JR,_mm_and_ps(_mm_sub_ps(g,RG),pos))));
            j=_mm_add_ps(_mm_add_ps(B,j),_mm_and_ps(_mm_cmpneq_ps(_mm_loadu_ps(ut+q),UT),o));
            const __m128 c=_mm_add_ps(_mm_loadu_ps(ca+q),_mm_mul_ps(j,JW));
            _mm_storeu_ps(low+q,_mm_sub_ps(c,_mm_mul_ps(_mm_add_ps(_mm_and_ps(c,pos),one),eps)));
          }
        return;
      }
#endif
      for(;q<to;++q)
        {
          const float va=lf[q]>0?1.0f:0.0f, ra=rg[q]>0?1.0f:0.0f;
          const float both=va*vb, one=va+vb-2.0f*both;
          const float d=std::fabs(lf[q]-lf0)-free_;
          const float other=ut[q]!=utt?1.0f:0.0f;
          const float j=base+both*(jf*(d>0?d:0.0f)+(cr[q]!=creak?jc:0.0f))+one*jv+other*(jp*std::fabs(pa[q]-pace)+ra*rb*jr*std::fabs(rg[q]-reg));
          const float c=ca[q]+j*jw;
          low[q]=c-(std::fabs(c)+1.0f)*1e-4f;
        }
    }
  }

  select_result select_units(const voice& v,const std::vector<target>& T,int64_t exclude_utt,int64_t prev_unit)
  {
    const auto& U=v.units();
    const weights& w=v.get_weights();
    select_result res;
    size_t n=T.size();
    std::vector<std::vector<uint32_t>> cand(n);
    std::vector<std::vector<double>> cost(n);
    std::vector<std::vector<int>> back(n);
    const double INF=std::numeric_limits<double>::infinity();
    static std::FILE* const PROF=prof_out();
    double ms_tab=0,ms_scan=0,ms_tc=0,ms_vit=0; auto now=[]{ return std::chrono::steady_clock::now(); };
    auto el=[](auto a,auto b){ return std::chrono::duration<double,std::milli>(b-a).count(); };
    // 2.23: the name of God in the text (l l aa h after a or u): its lam and long a come only from the voice's own
    // recordings of the name, so a thin lam from another word (al-, li-llah) is never put in it
    std::vector<uint8_t> tname(n,0);
    if(v.has_name_units())
      {
        const int L=v.phone_id("l"),A=v.phone_id("a"),UU=v.phone_id("u"),AA=v.phone_id("aa"),HH=v.phone_id("h");
        const int pat[8]={L,L,L,L,AA,AA,HH,HH};
        for(size_t i=1;i+8<=n;++i)
          {
            bool ok=T[i-1].phone==A||(UU>=0&&T[i-1].phone==UU);
            for(int k=0;k<8&&ok;++k) ok=T[i+k].phone==pat[k]&&T[i+k].half==(k&1);
            if(ok) for(int k=0;k<6;++k) tname[i+k]=1;
          }
      }
    // 2.23: stage 1 of every half-phone (the context scan of its whole pool, the acoustic cost of the best few hundred,
    // the best few kept) depends on that half-phone alone, so on a long piece the half-phones are shared out among the
    // processor's cores: the same candidates, in the same order, chosen sooner
    using scored_t=std::vector<std::pair<double,uint32_t>>;
    auto stage1=[&](size_t i,scored_t& scored,double& ms_tab,double& ms_scan,double& ms_tc){
        const target& t=T[i];
        auto q0=now();
        const auto& pool=v.candidates(t.phone,t.half,t.neighbour);
        scored.reserve(pool.size()+64);
        // stage 1: context only, over the whole pool; stage 2: full acoustic cost for the best few hundred
        // the context cost depends only on the target: one table per half-phone, then lookups per candidate
        static thread_local std::vector<float> tab; tab.assign(size_t(v.nctx())*256,0.0f);
        static thread_local std::vector<double> tabd; tabd.assign(size_t(v.nctx())*256,0.0);
        for(int k=0;k<v.nctx();++k)
          if(t.known[k]) for(int val=0;val<256;++val){ const double f=feature_cost(v,t,k,uint8_t(val)); tabd[size_t(k)*256+val]=f; tab[size_t(k)*256+val]=float(f); }
          else if(v.get_weights().ctx[k]!=0) std::fill_n(&tabd[size_t(k)*256],256,unknown_cost(v,t,k));
        auto q1=now(); ms_tab+=el(q0,q1);
        const int NCX=v.nctx();
        const uint8_t* pc=v.candidate_ctx(pool);
        static const int PE=std::getenv("FASIH_PRE")?std::atoi(std::getenv("FASIH_PRE")):0;
        const size_t PRE=PE>0?size_t(PE):size_t(w.preselect);
        const double base=target_cost_base(v,t);
        // (an exact branch-and-bound version of this scan was tried: same result, but slower than this
        //  plain table-lookup loop, so the plain loop stays)
          // 2.23: the name's own pieces first; when none of them can be used (excluded, pruned), every lam and long a
          // again, rather than nothing, which made the voice read another phone in its place
          for(int pass=tname[i]?0:1;pass<2&&scored.empty();++pass)
            {
            // 3.1.2: 256 candidates at a time, one feature after the other: each candidate's sum is made of the same terms in
            // the same order, but the processor adds up many candidates side by side instead of waiting for each addition
            static thread_local std::vector<float> sums; sums.resize(pool.size());
            for(size_t p0=0;p0<pool.size();p0+=256)
              {
                const size_t m=std::min<size_t>(256,pool.size()-p0);
                float* c=&sums[p0];
                std::fill(c,c+m,0.0f);
                for(int k=0;k<NCX;++k)
                  {
                    if(!t.known[k]) continue;          // its table is all zeros
                    const float* tk=&tab[size_t(k)*256];
                    if(pc){ const uint8_t* cx=pc+p0*NCX+k; for(size_t q=0;q<m;++q) c[q]+=tk[cx[q*NCX]]; }
                    else for(size_t q=0;q<m;++q) c[q]+=tk[U[pool[p0+q]].ctx[k]];
                  }
              }
            // only the best few hundred go on: the rest are left out by their sum before anything is copied
            float limit=std::numeric_limits<float>::infinity();
            const bool plain=pass==1&&exclude_utt<0;
            if(plain&&t.pred&&pool.size()>PRE*2)
              {
                static thread_local std::vector<float> kth; kth.clear();
                for(size_t pi=0;pi<pool.size();++pi) if(v.usable(pool[pi])) kth.push_back(sums[pi]);
                if(kth.size()>PRE){ std::nth_element(kth.begin(),kth.begin()+(PRE-1),kth.end()); limit=kth[PRE-1]; }
              }
            for(size_t pi=0;pi<pool.size();++pi)
              {
                if(sums[pi]>limit) continue;
                uint32_t id=pool[pi];
                if(exclude_utt>=0&&int64_t(U[id].utt)==exclude_utt) continue;
                if(!v.usable(id)) continue;   // pruned from this voice (its audio is gone)
                if(pass==0&&!v.name_unit(id)) continue;
                scored.push_back({double(sums[pi])+base,id});
              }
            }
        if(t.pred&&scored.size()>PRE)
          {
            std::nth_element(scored.begin(),scored.begin()+PRE,scored.end());
            scored.resize(PRE);
          }
        auto q2=now(); ms_scan+=el(q1,q2);
        if(t.pred)
          for(size_t q=0;q<scored.size();++q)
            {
#if defined(__GNUC__)
              if(q+6<scored.size()){ const char* z=reinterpret_cast<const char*>(&U[scored[q+6].second]); __builtin_prefetch(z); __builtin_prefetch(z+64); }
#endif
              scored[q].first=target_cost(v,t,U[scored[q].second],false,tabd.data());
            }
        ms_tc+=el(q2,now());
        static const int MC=std::getenv("FASIH_MAX_CANDS")?std::atoi(std::getenv("FASIH_MAX_CANDS")):0;
        size_t K=std::min<size_t>(MC>0?size_t(MC):size_t(w.max_cands),scored.size());
        std::partial_sort(scored.begin(),scored.begin()+K,scored.end());
        scored.resize(K);
      };
    std::vector<scored_t> pre(n);
    {
      std::vector<size_t> todo; for(size_t i=0;i<n;++i) if(T[i].phone>=0) todo.push_back(i);
      static const unsigned hw=std::thread::hardware_concurrency();
      static const int SEL_THREADS=std::getenv("FASIH_SELECT_THREADS")?std::atoi(std::getenv("FASIH_SELECT_THREADS")):-1;
      unsigned nt=SEL_THREADS>=0?unsigned(std::max(1,SEL_THREADS)):(hw>2?std::min(4u,hw-1):1u);
      if(todo.size()<16) nt=1;                         // a short piece: starting threads would cost more than it saves
      nt=std::min<unsigned>(nt,unsigned(todo.size()));
      std::vector<std::array<double,3>> msx(nt,{0,0,0});
      std::atomic<size_t> next{0};
      std::vector<std::exception_ptr> err(nt);
      auto worker=[&](unsigned id){
        try {
          for(size_t k;(k=next.fetch_add(1))<todo.size();)
            stage1(todo[k],pre[todo[k]],msx[id][0],msx[id][1],msx[id][2]);
        } catch(...) { err[id]=std::current_exception(); next=todo.size(); }
      };
      if(nt<=1) worker(0);
      else
        {
          std::vector<std::thread> th;
          try { for(unsigned id=1;id<nt;++id) th.emplace_back(worker,id); } catch(...) {}
          worker(0);
          for(auto& x: th) x.join();
        }
      for(auto& e: err) if(e) std::rethrow_exception(e);
      for(auto& m: msx){ ms_tab+=m[0]; ms_scan+=m[1]; ms_tc+=m[2]; }
    }
    for(size_t i=0;i<n;++i)
      {
        const target& t=T[i];
        if(t.phone<0) continue;
        scored_t scored; scored.swap(pre[i]);
        if(i==0&&prev_unit>=0)
          {
            uint32_t q=uint32_t(prev_unit)+1;
            if(contiguous(U,prev_unit,q)&&U[q].phone==uint32_t(t.phone)&&U[q].half==t.half&&U[q].quality!=255)
              scored.push_back({target_cost(v,t,U[q]),q});
          }
        // continuations of the previous step's candidates keep natural runs available
        if(i>0&&T[i-1].phone>=0)
          for(uint32_t p: cand[i-1])
            {
              uint32_t q=p+1;
              if(contiguous(U,p,q)&&U[q].phone==uint32_t(t.phone)&&U[q].half==t.half&&U[q].quality!=255&&(!tname[i]||v.name_unit(q)))
                scored.push_back({target_cost(v,t,U[q]),q});
            }
        std::sort(scored.begin(),scored.end(),[](auto& a,auto& b){return a.second<b.second;});
        scored.erase(std::unique(scored.begin(),scored.end(),[](auto& a,auto& b){return a.second==b.second;}),scored.end());
        if(scored.empty())
          {
            // 2.2: the voice has no recording of this phone. The most similar phone it has is read instead (its context
            // still counts), and counted; only when it has nothing close is any unit of the same half used, as before
            int sp=v.substitute_phone(t.phone,t.half);
            if(sp>=0)
              {
                target ts=t; ts.phone=sp;
                for(uint32_t id: v.candidates(sp,t.half,t.neighbour))
                  if(U[id].quality!=255&&(exclude_utt<0||int64_t(U[id].utt)!=exclude_utt)) scored.push_back({target_cost(v,ts,U[id],true)+20.0,id});
                if(scored.size()>size_t(w.max_cands)){ std::partial_sort(scored.begin(),scored.begin()+w.max_cands,scored.end()); scored.resize(w.max_cands); }
                std::sort(scored.begin(),scored.end(),[](auto& a,auto& b){return a.second<b.second;});
                if(!scored.empty()) ++res.substituted;
              }
            if(scored.empty())
              {
                ++res.unsupported;
                for(uint32_t id=0;id<U.size()&&scored.size()<1;++id) if(U[id].half==t.half&&U[id].quality!=255) scored.push_back({100.0,id});
              }
          }
        for(auto& s: scored){cand[i].push_back(s.second); cost[i].push_back(s.first*w.target);}
        back[i].assign(cand[i].size(),-1);
      }
    auto qv=now();
    // Viterbi. Join features of every candidate are unpacked once per step; previous candidates are
    // visited cheapest first, and since a join never costs less than nothing, the scan stops as soon as
    // a path is already dearer than the best one found: same result as the full search, much faster.
    const int jd=v.jdim();
    // 2.2: when the voice's join network is ready, it adds to each join's cost how unlike this speaker the sound
    // after the join goes, from codes of each candidate as the unit before a join (er) and after it (el)
    // (FASIH_JOIN_NET=0 leaves it out)
    static const char* jenv=std::getenv("FASIH_JOIN_NET");
    const join_net* jn=(jenv&&std::string(jenv)=="0")?nullptr:v.join_model();
    const int NE=join_net::NZ;
    static const double jweight=std::getenv("FASIH_JOIN_NET_WEIGHT")?std::atof(std::getenv("FASIH_JOIN_NET_WEIGHT")):1.0;
    const double jscale=jn?jn->scale*jweight:1.0;
    struct step_feats {std::vector<float> l,r,el,er; std::vector<float> lf0l,lf0r,pace,reg; std::vector<uint32_t> utt; std::vector<uint8_t> half,stop,creakl,creakr,has_er; int nph{-1}, nh{0};};
    std::vector<step_feats> F(n);
    auto unpack=[&](size_t i){
      step_feats& S=F[i]; size_t c=cand[i].size();
      S.l.resize(c*jd); S.r.resize(c*jd); S.lf0l.resize(c); S.lf0r.resize(c); S.pace.resize(c); S.reg.resize(c); S.utt.resize(c); S.half.resize(c); S.stop.resize(c); S.creakl.resize(c); S.creakr.resize(c);
      for(size_t k=0;k<c;++k)
        {
          const unit& x=U[cand[i][k]];
          const uint16_t* xe=v.end_features(x);
          for(int d=0;d<jd;++d){ S.l[k*jd+d]=half_to_float(x.jl[d]); S.r[k*jd+d]=half_to_float(xe[d]); }
          S.l[k*jd]*=float(w.join_energy); S.r[k*jd]*=float(w.join_energy);
          S.lf0l[k]=x.lf0l; S.lf0r[k]=x.lf0r; S.utt[k]=x.utt; S.half[k]=x.half;
          S.stop[k]=(!v.is_stop.empty()&&x.phone<v.is_stop.size()&&v.is_stop[x.phone])?1:0;
          S.creakl[k]=(x.lf0l>0&&x.lf0l<v.creak_lf0)?1:0; S.creakr[k]=(x.lf0r>0&&x.lf0r<v.creak_lf0)?1:0;
          S.pace[k]=v.utt_pace[x.utt]; S.reg[k]=v.utt_lf0[x.utt];
        }
      if(jn)
        {
          // the start code of each candidate; what a candidate predicts for the next step's sound is worked out only
          // when the search reaches it as the unit before a join (2.2: most candidates never are)
          S.el.resize(c*NE); S.er.resize(c*NE); S.has_er.assign(c,0);
          if(i+1<n&&T[i+1].phone>=0){ S.nph=T[i+1].phone; S.nh=T[i+1].half; }
          for(size_t k=0;k<c;++k) jn->start_code(uint32_t(cand[i][k]),&S.el[k*NE]);
        }
    };
    for(size_t i=0;i<n;++i) if(T[i].phone>=0) unpack(i);
    const float inv_jd=1.0f/jd;
    if(prev_unit>=0&&n>0&&T[0].phone>=0)
      {
        // the first step continues from the unit already spoken
        const unit& x=U[prev_unit];
        const step_feats& Q=F[0];
        for(size_t b=0;b<cand[0].size();++b)
          {
            double j=0;
            if(!contiguous(U,prev_unit,cand[0][b]))
              {
                float d=0; const uint16_t* xe=v.end_features(x);
                for(int k=0;k<jd;++k){ float xr=half_to_float(xe[k])*(k==0?float(w.join_energy):1.0f); float e=xr-Q.l[b*jd+k]; d+=e*e; }
                j=w.join_spec*std::sqrt(d*inv_jd);
                if(x.lf0r>0&&Q.lf0l[b]>0) j+=pitch_step(w,x.lf0r,Q.lf0l[b]); else if((x.lf0r>0)!=(Q.lf0l[b]>0)) j+=w.join_vuv;
                if(jn)
                  {
                    float ea[join_net::NZ]; jn->predict(uint32_t(prev_unit),T[0].phone,T[0].half,ea);
                    float dn=0; for(int k=0;k<NE;++k){ float e=ea[k]-Q.el[b*NE+k]; dn+=e*e; }
                    j+=jscale*dn;
                  }
                j+=(Q.half[b]==1)?(Q.stop[b]?w.join_base_stop:w.join_base_mid):(Q.stop[b]?w.join_base_mid:w.join_base_edge);
                j*=w.join;
              }
            cost[0][b]+=j;
          }
      }
    int prev=-1;
    std::vector<int> order;
    low_parts lp;
    for(size_t i=0;i<n;++i)
      {
        if(T[i].phone<0) continue;
        if(prev>=0&&size_t(prev)==i-1)
          {
            step_feats& P=F[prev]; const step_feats& Q=F[i];
            order.resize(cand[prev].size());
            for(size_t a=0;a<order.size();++a) order[a]=a;
            std::sort(order.begin(),order.end(),[&](int x,int y){return cost[prev][x]<cost[prev][y];});
            std::vector<double> nc(cand[i].size(),INF);
            // 3.1.2: the previous candidates in that order, side by side, for low_joins()
            const size_t np=order.size();
            for(auto* z: {&lp.ca,&lp.lf0,&lp.creak,&lp.pace,&lp.reg,&lp.utt,&lp.low}) z->resize(np+16);
            for(size_t q=0;q<np;++q)
              {
                const int a=order[q];
                lp.ca[q]=float(cost[prev][a]); lp.lf0[q]=P.lf0r[a]; lp.creak[q]=float(P.creakr[a]); lp.pace[q]=P.pace[a]; lp.reg[q]=P.reg[a]; lp.utt[q]=float(P.utt[a]);
              }
            for(size_t b=0;b<cand[i].size();++b)
              {
                double best=INF; int arg=-1;
                const float* yl=&Q.l[b*jd];
                // inside a stop: expensive (two bursts or none); entering a stop's closure: as cheap as a mid-phone join
                const double base=(Q.half[b]==1)?(Q.stop[b]?w.join_base_stop:w.join_base_mid):(Q.stop[b]?w.join_base_mid:w.join_base_edge);
                // 2.2: the one candidate that carries straight on (the recording's own previous unit) costs no join, so it
                // is tried first; every other join costs at least its base, so the scan stops as soon as a path plus that
                // base is already dearer than the best found. Same choice as the full search, far fewer joins measured
                // (most of all with a voice network, whose part of each join costs the most to work out)
                int cont=-1;
                {
                  if(cand[i][b]>0)
                    {
                      const uint32_t want=cand[i][b]-1;
                      auto it=std::lower_bound(cand[prev].begin(),cand[prev].end(),want);
                      if(it!=cand[prev].end()&&*it==want&&contiguous(U,want,cand[i][b])){ cont=int(it-cand[prev].begin()); best=cost[prev][cont]; arg=cont; }
                    }
                }
                const double floor_j=std::max(0.0,base*w.join);
                for(size_t oi=0;oi<np;++oi)
                  {
                    if(oi%32==0)
                      {
                        if(cost[prev][order[oi]]+floor_j>=best) break;
                        // 3.1.2: the parts of a join that cost next to nothing to work out come first, for 32 candidates at
                        // once: when they alone make the path dearer than the best one, the spectra (and the network) are
                        // not compared
                        low_joins(w,lp,oi,std::min<size_t>(np,oi+32),base,Q.lf0l[b],float(Q.creakl[b]),Q.pace[b],Q.reg[b],float(Q.utt[b]));
                      }
#if defined(__SSE2__)
                    // four that are all dearer are passed over together
                    if(oi%4==0&&!_mm_movemask_ps(_mm_cmplt_ps(_mm_loadu_ps(&lp.low[oi]),_mm_set1_ps(std::nextafter(float(best),std::numeric_limits<float>::infinity()))))){ oi+=3; continue; }
#endif
                    if(double(lp.low[oi])>=best) continue;
                    const int a=order[oi];
                    double ca=cost[prev][a];
                    if(ca+floor_j>=best) break;
                    if(a==cont) continue;
                    double j;
                    if(contiguous(U,cand[prev][a],cand[i][b])) j=0;
                    else
                      {
                        bool va=P.lf0r[a]>0, vb=Q.lf0l[b]>0;
                        {
                          const float* xr=&P.r[a*jd];
                          float d=0; for(int k=0;k<jd;++k){ float e=xr[k]-yl[k]; d+=e*e; }
                          j=w.join_spec*std::sqrt(d*inv_jd);
                        }
                        if(jn)
                          {
                            if(!P.has_er[a]){ jn->predict(uint32_t(cand[prev][a]),P.nph,P.nh,&P.er[a*NE]); P.has_er[a]=1; }
                            const float* ea=&P.er[a*NE]; const float* eb=&Q.el[b*NE];
                            float dn=0; for(int k=0;k<NE;++k){ float e=ea[k]-eb[k]; dn+=e*e; }
                            j+=jscale*dn;
                          }
                        if(va&&vb)
                          {
                            j+=pitch_step(w,P.lf0r[a],Q.lf0l[b]);
                            if(P.creakr[a]!=Q.creakl[b]) j+=w.join_creak;   // creaky against clear voice: heard as a stutter
                          }
                        else if(va!=vb) j+=w.join_vuv;
                        j+=base;
                        if(P.utt[a]!=Q.utt[b])
                          {
                            j+=w.join_pace*std::fabs(P.pace[a]-Q.pace[b]);
                            if(P.reg[a]>0&&Q.reg[b]>0) j+=w.join_register*std::fabs(P.reg[a]-Q.reg[b]);
                          }
                        j*=w.join;
                      }
                    double c=ca+j;
                    if(c<best){best=c;arg=a;}
                  }
                nc[b]=best+cost[i][b]; back[i][b]=arg;
              }
            cost[i].swap(nc);
          }
        else if(prev>=0)
          {
            double best=*std::min_element(cost[prev].begin(),cost[prev].end());
            for(auto& c: cost[i]) c+=best;
          }
        prev=i;
      }
    res.units.assign(n,-1);
    res.pause_ms.assign(n,0);
    for(size_t i=0;i<n;++i) if(T[i].phone<0) res.pause_ms[i]=T[i].pause_ms;
    // backtrack, segment by segment
    int i=int(n)-1;
    while(i>=0)
      {
        if(T[i].phone<0){--i;continue;}
        int b=std::min_element(cost[i].begin(),cost[i].end())-cost[i].begin();
        if(i==int(n)-1||T[i+1].phone<0) res.cost+=cost[i][b];
        while(i>=0&&T[i].phone>=0)
          {
            res.units[i]=cand[i][b];
            int a=back[i][b];
            --i;
            if(a<0) break;
            b=a;
          }
      }
    if(PROF){ ms_vit=el(qv,now()); std::fprintf(PROF,"  %zu targets: context table %.1f ms, pool scan %.1f ms, target cost %.1f ms, viterbi+rest %.1f ms\n",n,ms_tab,ms_scan,ms_tc,ms_vit); }
    return res;
  }

  namespace
  {
    // A stretch of one recording, copied into a buffer with margins on both sides,
    // whose pitch may be bent near its edges to meet its neighbours.
    struct piece
    {
      uint64_t a,b;          // the selected range (global samples)
      uint64_t A;            // global position of buf[0]
      uint32_t utt;
      bool after_pause;
      double pause;
      double f0a,f0b;        // Hz at the edges (0 = unvoiced)
      double ga{1},gb{1};    // pitch scale wanted at the start / end
      std::vector<std::pair<size_t,uint32_t>> us;   // 2.2: the selected units it holds (index in the selection, id)
      std::vector<float> buf;
      float at(uint64_t p) const
      {
        if(p<A||p>=A+buf.size()) return 0;
        return buf[p-A];
      }
    };

    // TD-PSOLA over buf[z0,z1) (local indices) with a pitch scale curve sc(local index).
    // 3.1: from_end walks from the last pitch mark back to the first. Used where the bend starts at the join and must
    // meet the untouched recording at z1: the grains are then in step with it there, instead of drifting out of phase
    template<class F> void psola(const voice& v,piece& s,int64_t z0,int64_t z1,F sc,bool from_end=false)
    {
      if(z1<=z0) return;
      const int sr=v.sample_rate();
      uint32_t nm; std::vector<uint32_t> mb; const uint32_t* M=v.marks(s.utt,nm,mb);
      if(!M||nm<3) return;
      const int64_t ubase=int64_t(v.utt_start(s.utt))-int64_t(s.A); // utterance start, local
      std::vector<int64_t> mk; std::vector<char> vo;
      for(uint32_t i=0;i<nm;++i)
        {
          int64_t p=ubase+int64_t(M[i]>>1);
          if(p<z0-sr/40||p>z1+sr/40) continue;
          mk.push_back(p); vo.push_back(M[i]&1);
        }
      if(mk.size()<3) return;
      const int64_t n=z1-z0;
      std::vector<float> o(n,0.0f), ws(n,0.0f);
      const int UV=sr/200;
      auto period=[&](size_t k)->int{
        int64_t d=0;
        if(k+1<mk.size()&&vo[k+1]) d=mk[k+1]-mk[k];
        else if(k>0&&vo[k-1]) d=mk[k]-mk[k-1];
        if(d<sr/500||d>sr/50) d=UV;
        return int(d);
      };
      size_t k=from_end?mk.size()-1:0;
      double t=double(mk[k]);
      const int64_t L=int64_t(s.buf.size());
      while(from_end?t>double(z0-sr/40):t<double(z1))
        {
          while(k+1<mk.size()&&std::fabs(mk[k+1]-t)<=std::fabs(mk[k]-t)) ++k;
          while(from_end&&k>0&&std::fabs(mk[k-1]-t)<=std::fabs(mk[k]-t)) --k;
          // 3.1: a creaky end of a word has periods longer than 20 ms: such a mark was redrawn as one 5 ms slice repeated
          // until the next mark (a buzz on the last n or m of a word). It is copied as it is, like unvoiced sound
          auto paired=[&](size_t a,size_t b){ const int64_t d=mk[b]-mk[a]; return vo[a]&&vo[b]&&d>=sr/500&&d<=sr/50; };
          const bool voiced=vo[k]&&((k>0&&paired(k-1,k))||(k+1<mk.size()&&paired(k,k+1)));
          int P=voiced?period(k):UV;
          // 2.2: a voiced grain spans exactly from the previous pitch mark to the next one (each side its own half
          // window), so two grains never mix parts of periods of different lengths, which was heard as a slight noise
          int Pl=P, Pr=P;
          if(voiced)
            {
              if(k>0&&vo[k-1]){ int64_t d=mk[k]-mk[k-1]; if(d>=sr/500&&d<=sr/50) Pl=int(d); }
              if(k+1<mk.size()&&vo[k+1]){ int64_t d=mk[k+1]-mk[k]; if(d>=sr/500&&d<=sr/50) Pr=int(d); }
            }
          int64_t src=voiced?mk[k]:int64_t(t);
          int64_t dst=int64_t(std::lround(t));
          for(int j=-Pl;j<Pr;++j)
            {
              int64_t si=src+j, di=dst+j;
              if(si<0||si>=L||di<z0||di>=z1) continue;
              const int H=j<0?Pl:Pr;
              float w=float(0.5+0.5*std::cos(3.14159265358979323846*j/H));
              o[di-z0]+=w*s.buf[si]; ws[di-z0]+=w;
            }
          if(voiced) P=from_end?Pl:Pr;
          double g=voiced?sc(dst):1.0;
          if(g<0.5) g=0.5; if(g>2.0) g=2.0;
          t+=from_end?-P/g:P/g;
        }
      // write back, blending with the original where the window sum is weak and at both ends
      const int X=std::min<int64_t>(sr/200,n/4);
      for(int64_t i=0;i<n;++i)
        {
          float raw=s.buf[z0+i];
          // 3.1: where the periods hardly overlap the recording comes in gradually: switching to it at one sample was a click
          const float a=std::max(0.0f,std::min(1.0f,(ws[i]-0.2f)/0.4f)), al=a*a*(3-2*a);
          float y=al>0?al*(o[i]/ws[i])+(1-al)*raw:raw;
          float bl=1.0f;
          if(i<X&&z0>0) bl=float(i)/X;          // fade in from the original
          if(n-1-i<X&&z1<L) bl=std::min(bl,float(n-1-i)/X);
          s.buf[z0+i]=bl*y+(1-bl)*raw;
        }
    }
  }


  namespace
  {
    double rms(const piece& s,int64_t a,int64_t b)
    {
      double e=0; int64_t n=0;
      for(int64_t p=a;p<b;++p){ double x=s.at(uint64_t(p)); e+=x*x; ++n;}
      return n?std::sqrt(e/n):0.0;
    }

    // multiply buf by a gain going from g (at edge) to 1 over r samples
    void gain_ramp(piece& s,int64_t edge,int64_t r,double g,bool head)
    {
      int64_t n=int64_t(s.buf.size());
      if(head)
        {
          for(int64_t i=0;i<n;++i)
            {
              int64_t d=i-edge; double w=(d<=0)?1.0:(d>=r?0.0:0.5+0.5*std::cos(3.14159265358979323846*d/r));
              s.buf[i]*=float(std::pow(g,w));
            }
        }
      else
        {
          for(int64_t i=0;i<n;++i)
            {
              int64_t d=edge-i; double w=(d<=0)?1.0:(d>=r?0.0:0.5+0.5*std::cos(3.14159265358979323846*d/r));
              s.buf[i]*=float(std::pow(g,w));
            }
        }
    }
  }


  // ---- spectral-envelope smoothing at joins (in the waveform domain, no vocoder) ----
  // Joins inside a phone are where two recordings meet with slightly different formants. Around each such
  // join, both sides' spectral envelopes are moved towards each other (meeting halfway at the join, fading
  // out over W) by a smooth gain on each short-time spectrum; magnitudes change, phases are kept, so the
  // waveform stays the recording's own. Envelopes are cepstrally smoothed log spectra (no pitch harmonics).
  namespace
  {
    const double JS_PI=3.14159265358979323846;
    // 2.23: the twiddle factors of each size, made once with the very same recurrence (w*=wl from 1 at the start of
    // each block), and multiplied without the library's NaN checks: the same numbers to the last bit, about twice as fast
    struct js_twiddles
    {
      std::vector<std::complex<double>> w;    // stage len starts at offset len/2-1
      js_twiddles(size_t n,bool inv)
      {
        w.reserve(n);
        for(size_t len=2;len<=n;len<<=1)
          {
            double ang=2*JS_PI/double(len)*(inv?1:-1); std::complex<double> wl(std::cos(ang),std::sin(ang));
            std::complex<double> x(1); for(size_t j=0;j<len/2;++j){ w.push_back(x); x*=wl; }
          }
      }
    };
    const js_twiddles& js_tw(size_t n,bool inv)
    {
      static const js_twiddles f512(512,false), i512(512,true);
      if(n==512) return inv?i512:f512;
      thread_local std::vector<std::pair<size_t,js_twiddles>> other;
      for(auto& o: other) if(o.first==(n<<1|size_t(inv))) return o.second;
      other.emplace_back(n<<1|size_t(inv),js_twiddles(n,inv));
      return other.back().second;
    }
    void fft(std::vector<std::complex<double>>& a,bool inv)
    {
      const size_t n=a.size();
      for(size_t i=1,j=0;i<n;++i){ size_t bit=n>>1; for(;j&bit;bit>>=1) j^=bit; j^=bit; if(i<j) std::swap(a[i],a[j]); }
      const js_twiddles& tw=js_tw(n,inv);
      double* p=reinterpret_cast<double*>(a.data());
      for(size_t len=2;len<=n;len<<=1)
        {
          const std::complex<double>* w=tw.w.data()+(len/2-1); const size_t h=len/2;
#if defined(__SSE2__)
          // 3.1.2: the same sums, real and imaginary part side by side
          const double* wp=reinterpret_cast<const double*>(w);
          const __m128d neg=_mm_set_pd(0.0,-0.0);
          for(size_t i=0;i<n;i+=len)
            {
              double* u=p+2*i; double* v=u+2*h;
              for(size_t j=0;j<h;++j)
                {
                  const __m128d V=_mm_loadu_pd(v+2*j), X=_mm_loadu_pd(u+2*j), W=_mm_loadu_pd(wp+2*j);
                  const __m128d a1=_mm_mul_pd(V,_mm_unpacklo_pd(W,W)), a2=_mm_mul_pd(_mm_shuffle_pd(V,V,1),_mm_unpackhi_pd(W,W));
                  const __m128d Y=_mm_add_pd(a1,_mm_xor_pd(a2,neg));
                  _mm_storeu_pd(u+2*j,_mm_add_pd(X,Y)); _mm_storeu_pd(v+2*j,_mm_sub_pd(X,Y));
                }
            }
          continue;
#endif
          for(size_t i=0;i<n;i+=len)
            for(size_t j=0;j<h;++j)
              {
                double* u=p+2*(i+j); double* v=p+2*(i+j+h);
                const double wr=w[j].real(), wi=w[j].imag();
                const double vr=v[0]*wr-v[1]*wi, vi=v[0]*wi+v[1]*wr, ur=u[0], ui=u[1];
                u[0]=ur+vr; u[1]=ui+vi; v[0]=ur-vr; v[1]=ui-vi;
              }
        }
      if(inv) for(auto& x: a) x/=double(n);
    }
    // cepstrally smoothed log-magnitude envelope of x[c-N/2, c+N/2)
    bool envelope(const std::vector<float>& x,long c,int N,int ncep,std::vector<double>& env)
    {
      if(c-N/2<0||c+N/2>long(x.size())) return false;
      std::vector<std::complex<double>> a(N); double e=0;
      static thread_local std::vector<double> win;       // 3.1.2: made once, not for every envelope
      if(win.size()!=size_t(N)){ win.resize(N); for(int i=0;i<N;++i) win[i]=0.5-0.5*std::cos(2*JS_PI*(i+0.5)/N); }
      for(int i=0;i<N;++i){ double v=x[size_t(c-N/2+i)]*win[i]; a[i]=v; e+=v*v; }
      if(e<1e-8) return false;
      fft(a,false);
      // 3.1.2: the spectrum of a real signal is the same on both sides
      for(int k=0;k<=N/2;++k){ const double g=std::log(std::sqrt(a[k].real()*a[k].real()+a[k].imag()*a[k].imag())+1e-6); a[k]=g; if(k>0&&k<N/2) a[N-k]=g; }
      fft(a,true);
      for(int i=ncep;i<=N-ncep;++i) a[i]=0;
      fft(a,false);
      env.resize(N/2+1); for(int k=0;k<=N/2;++k) env[k]=a[k].real();
      return true;
    }
  }

  void smooth_joins(std::vector<float>& out,const std::vector<size_t>& joins,int sr,double strength)
  {
    if(strength<=0) return;
    const int N=512, HOP=N/4, NC=40;
    const long W=long(sr)*30/1000, D=long(sr)*12/1000;
    std::vector<double> win(N); for(int i=0;i<N;++i) win[i]=std::sqrt(0.5-0.5*std::cos(2*JS_PI*(i+0.5)/N));
    for(size_t jj: joins)
      {
        const long j=long(jj);
        std::vector<double> eL,eR;
        if(!envelope(out,j-D,N,NC,eL)||!envelope(out,j+D,N,NC,eR)) continue;
        std::vector<double> d(N/2+1); double md=0;
        for(int k=0;k<=N/2;++k){ d[k]=std::max(-1.4,std::min(1.4,eR[k]-eL[k])); md+=std::fabs(d[k]); }   // at most +-12 dB
        md/=(N/2+1);
        if(md<0.06) continue;   // under about 0.5 dB on average: nothing to smooth
        const long a=j-W-N, b=j+W+N;
        if(a<0||b>long(out.size())) continue;
        std::vector<double> y(size_t(b-a),0.0);
        std::vector<std::complex<double>> F(N);
        for(long t=a;t+N<=b;t+=HOP)
          {
            for(int i=0;i<N;++i) F[i]=out[size_t(t+i)]*win[i];
            fft(F,false);
            const long c=t+N/2; const double r=double(c-j)/double(W);
            double w=(std::fabs(r)<1.0)?0.5*strength*(0.5+0.5*std::cos(JS_PI*r)):0.0;   // smooth bell, 0.5 at the join
            if(w>0)
              {
                const double sgn=(c<j)?1.0:-1.0;
                for(int k=0;k<=N/2;++k){ double g=std::exp(sgn*w*d[k]); F[k]*=g; if(k>0&&k<N/2) F[N-k]*=g; }
              }
            fft(F,true);
            for(int i=0;i<N;++i) y[size_t(t-a+i)]+=F[i].real()*win[i];
          }
        // sqrt-Hann analysis and synthesis at 75% overlap sum to 2: the untouched parts come back exactly
        for(long p=j-W;p<j+W;++p) out[size_t(p)]=float(y[size_t(p-a)]/2.0);
      }
  }

  namespace
  {
    // 3.1: the best place to cut a join inside a phone. Both sides are tried up to 12 ms either way in 4 ms steps, and
    // the pair whose spectral envelopes agree best wins. Changing the length of the sound, and moving far from the
    // middle, cost a little, so short and long vowels keep their length. Moves p.b and q.a.
    void best_cut(piece& p,piece& q,int sr)
    {
      const int G=3, NB=200, step=sr*4/1000;
      const int64_t lim=std::min<int64_t>(int64_t(p.b-p.a),int64_t(q.b-q.a))/2;   // never past half of either piece
      std::vector<double> ep[2*G+1], eq[2*G+1]; std::vector<float> t(512);
      auto env=[&](const piece& s,int64_t c,std::vector<double>& e){
        for(int j=0;j<512;++j) t[j]=s.at(uint64_t(c-256+j));
        if(!envelope(t,256,512,40,e)) e.clear();
      };
      for(int g=-G;g<=G;++g)
        if(std::abs(g)*int64_t(step)<=lim){ env(p,int64_t(p.b)+g*step,ep[g+G]); env(q,int64_t(q.a)+g*step,eq[g+G]); }
      double best=1e30; int bx=0,by=0;
      for(int x=-G;x<=G;++x) for(int y=-G;y<=G;++y)
        {
          const auto& a=ep[x+G]; const auto& b=eq[y+G];
          if(a.empty()||b.empty()) continue;
          double d=0; for(int k=0;k<NB;++k){ double z=a[k]-b[k]; d+=z*z; }
          d=std::sqrt(d/NB)+0.01*4*std::abs(x-y)+0.003*4*(std::abs(x)+std::abs(y));
          if(d<best){ best=d; bx=x; by=y; }
        }
      p.b+=int64_t(bx)*step; q.a+=int64_t(by)*step;
    }
  }

  thread_local std::vector<size_t>* natural_boundaries=nullptr;

  void concatenate(const voice& v,const select_result& sel,std::vector<float>& out,double pause_scale,std::vector<size_t>* joins,seam sm,const prosody* pr)
  {
    const auto& U=v.units();
    const int sr=v.sample_rate();
    const int H_MID=sr/100;      // half cross-fade inside a phone: 10 ms (20 ms fade)
    const int H_EDGE=sr/250;     // at a phone boundary: 4 ms (8 ms fade)
    const int H_MIN=sr/1000;     // never shorter than 1 ms on each side
    const int M=sr/200;          // +-5 ms search for the best waveform match
    const int R=sr*45/1000;      // pitch / loudness ramps on each side of a join
    const int EXT_OUT=sr*35/1000;// a phrase ends with the recording's own release (up to 35 ms)
    const int EXT_IN=sr*15/1000; // and starts with its own onset (up to 15 ms)
    const int PAD=H_MID+M+EXT_OUT+sr/100;
    std::vector<piece> segs;
    std::vector<size_t> mid_joins;
    std::vector<uint32_t> first_u,last_u;
    const int h_phone=v.phone_id("h");
    double pending_pause=0; bool pause_flag=!sm.open_start;
    for(size_t i=0;i<sel.units.size();++i)
      {
        int64_t id=sel.units[i];
        if(id<0){pending_pause+=sel.pause_ms[i]; pause_flag=true; continue;}
        const unit& x=U[id];
        if(!segs.empty()&&!pause_flag&&i>0&&contiguous(U,sel.units[i-1],id))
          {segs.back().b=x.end; segs.back().f0b=x.lf0r>0?std::exp(x.lf0r):0; last_u.back()=id; segs.back().us.emplace_back(i,uint32_t(id)); continue;}
        piece p; p.a=x.start; p.b=x.end; p.utt=x.utt; p.after_pause=pause_flag; p.pause=pending_pause; p.us.emplace_back(i,uint32_t(id));
        p.f0a=x.lf0l>0?std::exp(x.lf0l):0; p.f0b=x.lf0r>0?std::exp(x.lf0r):0; p.A=0;
        segs.push_back(p); first_u.push_back(id); last_u.push_back(id);
        pending_pause=0; pause_flag=false;
      }
    double tail_pause=pending_pause;
    const size_t n=segs.size();
    if(sm.carry&&n>0&&segs[0].after_pause){ segs[0].pause+=*sm.carry; *sm.carry=0; }
    // which joins are inside a phone (next piece starts with a right half)
    std::vector<char> mid(n,0), joined(n,0);
    for(size_t i=1;i<n;++i){ joined[i]=!segs[i].after_pause; mid[i]=joined[i]&&U[first_u[i]].half==1; }
    // 2.2: a piece that carries straight on from the previous streamed piece starts as written (no onset fade), and one
    // the next piece carries on from ends as written (no release, no fade), so a cut the listener did not pause at is
    // not heard
    const bool cont_start=sm.open_start&&n>0&&!segs[0].after_pause;
    const bool cont_end=sm.open_end&&n>0&&tail_pause<=0;
    // pitch meeting points (2.2: unless a pitch plan says it handled the joins)
    const bool planned=pr&&pr->learned&&pr->d.size()==2*sel.units.size();
    for(size_t i=1;i<n&&!planned;++i)
      {
        if(!joined[i]) continue;
        piece& p=segs[i-1]; piece& q=segs[i];
        if(p.f0b<=0||q.f0a<=0) continue;
        double r=std::log(q.f0a/p.f0b);
        if(std::fabs(r)<0.015||std::fabs(r)>0.45) continue;
        double m=std::sqrt(p.f0b*q.f0a);
        p.gb=m/p.f0b; q.ga=m/q.f0a;
      }
    // buffers with margins, pitch bent near the joins
    for(piece& s: segs)
      {
        uint64_t us=v.utt_start(s.utt), ue=v.utt_end(s.utt);
        s.A=(s.a>us+PAD)?s.a-PAD:us;
        uint64_t B=std::min<uint64_t>(ue,s.b+PAD);
        s.buf.resize(B-s.A);
        v.read(s.utt,s.A,B,s.buf.data());
        if(!v.has_marks()) continue;
        int64_t la=int64_t(s.a-s.A), lb=int64_t(s.b-s.A), nb=int64_t(s.buf.size());
        int64_t r=std::min<int64_t>(R,(lb-la)/2);
        // 2.2: the planned pitch. A pitch setting other than the voice's own moves the whole piece (with the join bends
        // in the same pass); otherwise the recording is left exactly as it is except the few milliseconds of each join
        // bend (below) and the end of a phrase, where the intonation bends it
        int64_t span_a=-1, span_b=-1;
        struct span{double a,b,dl,dr;};
        std::vector<span> sp;
        double base=0;
        if(pr&&pr->d.size()==2*sel.units.size())
          {
            base=std::log(pr->scale);
            for(const auto& e: s.us)
              {
                const unit& x=U[e.second];
                span z{double(int64_t(x.start)-int64_t(s.A)),double(int64_t(x.end)-int64_t(s.A)),pr->d[2*e.first],pr->d[2*e.first+1]};
                if(std::fabs(z.dl)>0.003||std::fabs(z.dr)>0.003)
                  {
                    if(span_a<0) span_a=int64_t(z.a);
                    span_b=int64_t(z.b);
                  }
                sp.push_back(z);
              }
            if(sp.empty()) span_a=-1;
          }
        size_t j=0;
        auto contour=[&](int64_t i)->double{
          double c;
          if(i<=sp.front().a) c=sp.front().dl;
          else if(i>=sp.back().b) c=sp.back().dr;
          else
            {
              while(j+1<sp.size()&&i>=sp[j].b) ++j;
              while(j>0&&i<sp[j].a) --j;
              const span& z=sp[j];
              c=z.b>z.a?z.dl+(z.dr-z.dl)*(double(i)-z.a)/(z.b-z.a):z.dl;
            }
          return std::exp(base+c);
        };
        if(!sp.empty()&&std::fabs(base)>0.003)
          {
            const bool bends=r>=sr/200;
            psola(v,s,0,nb,[&](int64_t i)->double{
              double g=contour(i);
              if(bends&&s.ga!=1.0){ if(i<=la) g*=s.ga; else if(i<la+r) g*=std::pow(s.ga,double(la+r-i)/r); }
              if(bends&&s.gb!=1.0){ if(i>=lb) g*=s.gb; else if(i>lb-r) g*=std::pow(s.gb,double(i-(lb-r))/r); }
              return g;
            });
            continue;
          }
        if(span_a>=0)
          {
            // the end of the phrase only, from 10 ms before the first bent unit
            const int64_t pad=sr/100;
            j=0;
            const int64_t za=std::max<int64_t>(0,span_a-pad), zb=std::min<int64_t>(nb,span_b+pad);
            psola(v,s,za,zb,contour);
            if(std::FILE* po=prof_out()) std::fprintf(po,"intonation: %.0f ms redrawn of a %.0f ms piece\n",1000.0*(zb-za)/sr,1000.0*nb/sr);
          }
        if(r<sr/200) continue;
        if(s.ga!=1.0)
          { double g=s.ga; psola(v,s,0,std::min(nb,la+r+sr/200),[&](int64_t i){ if(i<=la) return g; if(i>=la+r) return 1.0; return std::pow(g,double(la+r-i)/r);},true); }
        if(s.gb!=1.0)
          { double g=s.gb; psola(v,s,std::max<int64_t>(0,lb-r-sr/200),nb,[&](int64_t i){ if(i>=lb) return g; if(i<=lb-r) return 1.0; return std::pow(g,double(i-(lb-r))/r);}); }
      }
    // 3.1: the last sound of a phrase, when it is voiced (سين، السلام), sometimes ends with a breath or the start of the
    // recording's next sound: a hiss much louder than the sound's own, cut off at the end (heard as a crackle). The phrase
    // ends where that hiss begins.
    std::vector<char> trimmed(n,0);
    for(size_t i=0;i<n;++i)
      {
        if((i+1<n&&joined[i+1])||(i+1==n&&cont_end)) continue;
        piece& s=segs[i];
        const unit& e=U[last_u[i]];
        if(size_t(e.phone)>=v.is_noise.size()||v.is_noise[e.phone]||v.is_stop[e.phone]) continue;
        int64_t from=int64_t(e.start);
        for(size_t j=s.us.size();j-->0;){ const unit& x=U[s.us[j].second]; if(x.phone!=e.phone) break; from=int64_t(x.start); if(x.half==0) break; }
        const int fr=sr/250;                                       // 4 ms
        const int64_t a=from-int64_t(s.A), b=int64_t(s.b-s.A); const int nf=int((b-a)/fr);
        if(a<2||nf<10) continue;
        // the sound itself, and the release written after it when the recording has a pause there
        const int64_t rel=v.recorded_before_pause(last_u[i])?std::min<int64_t>(EXT_OUT,int64_t(s.buf.size())-b):0;
        const int nt=nf+int(rel/fr);
        std::vector<double> hs(nt);
        for(int f=0;f<nt;++f)
          {
            double x=1e-12; const int64_t p0=b-int64_t(nf-f)*fr;
            for(int64_t p=p0;p<p0+fr;++p){ double d=s.buf[p]-2*s.buf[p-1]+s.buf[p-2]; x+=d*d; }
            hs[f]=std::sqrt(x/fr);
          }
        std::vector<double> body(hs.begin()+nf/5,hs.begin()+std::max(nf/5+1,nf*6/10));
        std::nth_element(body.begin(),body.begin()+body.size()*3/4,body.end());
        const double lim=2.0*body[body.size()*3/4]+1e-5;           // twice the sound's own hiss
        // a long breath fills part of that measure too: six frames running (24 ms) are held against the quiet part instead
        std::nth_element(body.begin(),body.begin()+body.size()*35/100,body.end());
        const double quiet=4.0*body[body.size()*35/100]+1e-5;
        // it begins where three frames running (12 ms: longer than the pulse of a creaky voice) are over that
        int start=-1;
        for(int f=nf*4/10;f+2<nt&&start<0;++f) if(hs[f]>lim&&hs[f+1]>lim&&hs[f+2]>lim) start=f;
        for(int f=nf*4/10,run=0;f<nt;++f){ run=hs[f]>quiet?run+1:0; if(run==6){ const int at=f-5; if(start<0||at<start) start=at; break; } }
        if(start<0&&nt==nf&&hs[nf-1]>lim){ start=nf-1; if(hs[nf-2]>lim) start=nf-2; }      // or in its very last frames
        if(start<0) continue;
        const int64_t cut=std::min(b,b-int64_t(nf-start)*fr-fr/2);
        if(cut<=a+sr/50) continue;
        s.b=s.A+uint64_t(cut); trimmed[i]=1;
        // the pause inside the sentence keeps its place (after the last sound of all there is only a short silence)
        if(i+1<n) segs[i+1].pause+=1000.0*(b-cut)/sr; else if(sm.carry) *sm.carry=1000.0*(b-cut)/sr;
        if(std::FILE* po=prof_out()) std::fprintf(po,"phrase end: %.0f ms of hiss left out\n",1000.0*(b-cut)/sr);
      }
    // loudness: inside a phone both sides meet at the same level
    for(size_t i=1;i<n;++i)
      {
        if(!mid[i]) continue;
        piece& p=segs[i-1]; piece& q=segs[i];
        int w=sr/50;
        double ep=rms(p,int64_t(p.b)-w,int64_t(p.b)), eq=rms(q,int64_t(q.a),int64_t(q.a)+w);
        if(ep<1e-4||eq<1e-4) continue;
        double r=eq/ep;
        if(r<0.5||r>2.0) continue;
        double gp=std::sqrt(r), gq=1.0/std::sqrt(r);   // p's end up, q's start down (or the reverse)
        int64_t rp=std::min<int64_t>(R,int64_t(p.b-p.a)), rq=std::min<int64_t>(R,int64_t(q.b-q.a));
        gain_ramp(p,int64_t(p.b-p.A),rp,gp,false);
        gain_ramp(q,int64_t(q.a-q.A),rq,gq,true);
      }
    // join geometry: half cross-fade h and lag k for every join
    std::vector<int> h(n,0), k(n,0);
    std::vector<double> match(n,0.0);     // 3.1: how alike the two sides are at the chosen lag (-1..1)
    for(size_t i=1;i<n;++i)
      {
        if(!joined[i]) continue;
        piece& p=segs[i-1]; piece& q=segs[i];
        if(mid[i]) best_cut(p,q,sr);
        int64_t lp=int64_t(p.b-p.a), lq=int64_t(q.b-q.a);
        int hi=mid[i]?H_MID:H_EDGE;
        hi=int(std::min<int64_t>(hi,std::min(lp,lq)/2));
        if(hi<H_MIN) hi=H_MIN;
        h[i]=hi;
        int Mi=int(std::min<int64_t>(M,std::max<int64_t>(lq/4,1)));
        double best=-1e30; int bk=0;
        uint64_t r0=p.b-hi;
        for(int kk=-Mi;kk<=Mi;++kk)
          {
            int64_t q0=int64_t(q.a)+kk-hi;
            double xy=0,yy=1e-9,xx=1e-9;
            for(int j=0;j<2*hi;j+=2){ double x=p.at(r0+j), y=q.at(uint64_t(q0+j)); xy+=x*y; yy+=y*y; xx+=x*x;}
            double c=xy/std::sqrt(xx*yy);
            if(c>best){best=c;bk=kk;}
          }
        k[i]=bk; match[i]=best;
      }
    // render
    const double PI=3.14159265358979323846;
    for(size_t i=0;i<n;++i)
      {
        const piece& s=segs[i];
        bool jn=(i+1<n)&&joined[i+1];
        int64_t begin=joined[i]?int64_t(s.a)+k[i]+h[i]:int64_t(s.a);
        int64_t end=jn?int64_t(s.b)-h[i+1]:int64_t(s.b);
        if(i==0&&cont_start)
          for(int64_t p=begin;p<end;++p) out.push_back(s.at(uint64_t(p)));
        else if(!joined[i])
          {
            // phrase start: pause, then the recording's own onset when it had a pause there
            int64_t ext=0;
            if(v.recorded_after_pause(first_u[i])) ext=std::min<int64_t>(EXT_IN,int64_t(s.a-s.A));
            double ms=s.pause*pause_scale;
            int64_t np=int64_t(ms*sr/1000.0)-ext; if(np<0){ext=std::max<int64_t>(0,ext+np); np=0;}
            out.insert(out.end(),size_t(np),0.0f);
            int64_t f=std::max<int64_t>(ext,sr/400);
            begin=int64_t(s.a)-ext;
            for(int64_t p=begin;p<end;++p)
              {
                double g=(p-begin<f)?0.5-0.5*std::cos(PI*double(p-begin)/f):1.0;
                out.push_back(float(s.at(uint64_t(p))*g));
              }
          }
        else
          for(int64_t p=begin;p<end;++p) out.push_back(s.at(uint64_t(p)));
        if(natural_boundaries)
          {
            // 2.2 (measuring): where this piece's own unit boundaries land in the output
            const size_t o0=out.size()-size_t(end-begin);
            for(const auto& e: s.us)
              {
                int64_t ub=int64_t(U[e.second].end);
                if(ub>begin&&ub<end) natural_boundaries->push_back(o0+size_t(ub-begin));
              }
          }
        if(jn)
          {
            const piece& q=segs[i+1];
            int hh=h[i+1];
            int64_t r0=int64_t(s.b)-hh, q0=int64_t(q.a)+k[i+1]-hh;
            if(joins) joins->push_back(out.size()+hh);
            if(mid[i+1]) mid_joins.push_back(out.size()+hh);   // a join inside a phone (2.2: as classified, not guessed from the fade length)
            // 3.1: two unrelated noises (s, sh, f, h) lose up to 3 dB halfway through an ordinary cross-fade: there the
            // fade is scaled to keep the power, by how alike the two sides are; elsewhere (c=1) it is as before
            const uint16_t jph=U[first_u[i+1]].phone;
            const double c=(jph<v.is_noise.size()&&v.is_noise[jph])?std::max(0.0,std::min(1.0,match[i+1])):1.0;
            for(int j=0;j<2*hh;++j)
              {
                double w=0.5-0.5*std::cos(PI*(j+0.5)/(2*hh));
                out.push_back(float((s.at(uint64_t(r0+j))*(1-w)+q.at(uint64_t(q0+j))*w)/std::sqrt((1-w)*(1-w)+w*w+2*c*w*(1-w))));
              }
          }
        else if(i+1==n&&cont_end)
          {
            // the next streamed piece carries straight on from here: nothing to fade
          }
        else
          {
            // phrase end: the recording's own release when a pause followed it there
            int64_t ext=(v.recorded_before_pause(last_u[i])&&!trimmed[i])?std::min<int64_t>(EXT_OUT,int64_t(s.A+s.buf.size()-s.b)):0;
            if(ext>0)
              {
                // only a real release: the recording must fade after the unit, not carry on (a drawn-out vowel)
                double before=rms(s,int64_t(s.b)-sr/100,int64_t(s.b)), after=rms(s,int64_t(s.b)+ext/2,int64_t(s.b)+ext);
                if(before<1e-4||after>0.35*before) ext=0;
              }
            int64_t f=ext?ext:std::min<int64_t>(trimmed[i]?sr/50:sr/100,int64_t(s.b-s.a)/2);   // no release: a 10 ms fade, gentle on fricatives
            if(!ext&&h_phone>=0&&v.units()[last_u[i]].phone==h_phone)
              {
                // 2.23: a pausal h (the ة or ه of a word said with a pause after it) taken from inside a word (أنّهُ) is
                // voiced and loud there; cut in 10 ms it is heard as a hamza (نُقْطَأ). It dies away over the whole h, as
                // a breath does.
                const auto& U=v.units()[last_u[i]];
                f=std::max<int64_t>(f,std::min<int64_t>(int64_t(s.b-s.a),2*int64_t(U.end-U.start)));
              }
            if(f<1) f=1;
            int64_t a=int64_t(s.b)-(ext?0:f);
            if(ext==0)
              { // no release available: fade the last (up to 10 ms) already written
                size_t m=std::min<size_t>(out.size(),size_t(f));
                for(size_t j=0;j<m;++j){ double g=0.5+0.5*std::cos(PI*double(j+1)/m); out[out.size()-m+j]*=float(g);} }
            else
              for(int64_t p=a;p<int64_t(s.b)+ext;++p)
                {
                  double g=0.5+0.5*std::cos(PI*double(p-a)/ext);
                  out.push_back(float(s.at(uint64_t(p))*g));
                }
            // the release counts towards the following pause
            if(i+1<n) segs[i+1].pause=std::max(0.0,segs[i+1].pause-1000.0*ext/sr/std::max(pause_scale,1e-3));
            else tail_pause=std::max(0.0,tail_pause-1000.0*ext/sr/std::max(pause_scale,1e-3));
          }
      }
    out.insert(out.end(),size_t(std::max(0.0,tail_pause*pause_scale)*sr/1000.0),0.0f);
    {
      double st=v.get_weights().join_smooth;
      if(const char* e=std::getenv("FASIH_JOIN_SMOOTH")) st=std::atof(e);
      smooth_joins(out,mid_joins,sr,st);
    }
    if(v.get_weights().level_db!=0.0)
      {
        float g=float(std::pow(10.0,v.get_weights().level_db/20.0));
        for(auto& x: out) x*=g;
      }
  }

  void concatenate_mel(const voice& v,const select_result& sel,std::vector<float>& frames,std::vector<size_t>& joins,double pause_scale)
  {
    const auto& U=v.units();
    const double hop=256.0;
    struct run{int64_t first,last; bool after_pause; double pause;};
    std::vector<run> runs;
    double pending=0; bool pflag=true;
    for(size_t i=0;i<sel.units.size();++i)
      {
        int64_t id=sel.units[i];
        if(id<0){ pending+=sel.pause_ms[i]; pflag=true; continue; }
        if(!runs.empty()&&!pflag&&i>0&&contiguous(U,sel.units[i-1],id)){ runs.back().last=id; continue; }
        runs.push_back({id,id,pflag,pending}); pending=0; pflag=false;
      }
    const std::vector<float>& sil=v.mel_silence();
    auto silence=[&](double ms){ size_t n=size_t(std::lround(std::max(0.0,ms*pause_scale)*24000.0/1000.0/hop)); for(size_t k=0;k<n;++k) frames.insert(frames.end(),sil.begin(),sil.end()); };
    std::vector<float> buf;
    for(size_t r=0;r<runs.size();++r)
      {
        const run& R=runs[r];
        const unit& a=U[R.first]; const unit& b=U[R.last];
        const uint64_t base=v.utt_start(a.utt);
        int64_t fa=std::llround(double(a.start-base)/hop), fb=std::llround(double(b.end-base)/hop);
        bool ends_phrase=(r+1==runs.size())||runs[r+1].after_pause;
        if(R.after_pause&&v.recorded_after_pause(R.first)) fa-=1;       // the recording's own onset
        if(ends_phrase&&v.recorded_before_pause(R.last)) fb+=2;         // and its own release
        if(fb<=fa) fb=fa+1;
        if(R.after_pause) silence(R.pause);
        else joins.push_back(frames.size()/100);
        buf.resize(size_t(fb-fa)*100);
        v.read_mel(a.utt,fa,fb,buf.data());
        frames.insert(frames.end(),buf.begin(),buf.end());
      }
    silence(pending);
    if(frames.empty()) frames.insert(frames.end(),sil.begin(),sil.end());
    // the voice's level: a gain is a constant added to the log-magnitude spectrum
    if(v.get_weights().level_db!=0.0)
      {
        float g=float(v.get_weights().level_db/20.0*std::log(10.0));
        for(auto& x: frames) x+=g;
      }
  }

  void synthesize(const voice& v,const std::vector<std::string>& labels,char utt_type,std::vector<float>& out,double pause_scale)
  {
    std::vector<target> T;
    for(size_t i=0;i<labels.size();++i)
      {
        target l,r;
        if(v.parse_label(labels[i],utt_type,l,r)){T.push_back(l);T.push_back(r);}
        else
          {
            l.phone=-1;
            l.pause_ms=(i==0)?30:(i+1==labels.size())?60:180;
            T.push_back(l);
          }
      }
    select_result s=select_units(v,T);
    concatenate(v,s,out,pause_scale);
  }

  // ---------------------------------------------------------------- 2.2: join network
  namespace jnet
  {
    using mlp=join_net::mlp;

    void init(mlp& m,int ni,int nh,int no,std::mt19937& rng)
    {
      m.ni=ni; m.nh=nh; m.no=no;
      std::normal_distribution<float> g(0.0f,1.0f);
      m.w1.resize(size_t(nh)*ni); m.b1.assign(nh,0); m.w2.resize(size_t(no)*nh); m.b2.assign(no,0);
      for(auto& a: m.w1) a=g(rng)*std::sqrt(1.0f/ni);
      for(auto& a: m.w2) a=g(rng)*std::sqrt(1.0f/nh);
    }

    // forward; h receives the hidden layer (tanh)
    void fwd(const mlp& m,const float* x,float* h,float* y)
    {
      for(int i=0;i<m.nh;++i){ const float* w=&m.w1[size_t(i)*m.ni]; float a=m.b1[i]; for(int j=0;j<m.ni;++j) a+=w[j]*x[j]; h[i]=std::tanh(a); }
      for(int o=0;o<m.no;++o){ const float* w=&m.w2[size_t(o)*m.nh]; float a=m.b2[o]; for(int i=0;i<m.nh;++i) a+=w[i]*h[i]; y[o]=a; }
    }

    struct grad { std::vector<float> w1,b1,w2,b2; void zero(const mlp& m){ w1.assign(m.w1.size(),0); b1.assign(m.b1.size(),0); w2.assign(m.w2.size(),0); b2.assign(m.b2.size(),0);} };

    // backward: adds to g; writes the input gradient to gx when given
    void bwd(const mlp& m,const float* x,const float* h,const float* gy,grad& g,float* gx)
    {
      float gh[256];
      for(int i=0;i<m.nh;++i) gh[i]=0;
      for(int o=0;o<m.no;++o){ float* gw=&g.w2[size_t(o)*m.nh]; const float* w=&m.w2[size_t(o)*m.nh]; for(int i=0;i<m.nh;++i){ gw[i]+=gy[o]*h[i]; gh[i]+=gy[o]*w[i]; } g.b2[o]+=gy[o]; }
      for(int i=0;i<m.nh;++i) gh[i]*=1-h[i]*h[i];
      if(gx) for(int j=0;j<m.ni;++j) gx[j]=0;
      for(int i=0;i<m.nh;++i)
        {
          if(gh[i]==0) continue;
          float* gw=&g.w1[size_t(i)*m.ni]; const float* w=&m.w1[size_t(i)*m.ni];
          for(int j=0;j<m.ni;++j){ gw[j]+=gh[i]*x[j]; if(gx) gx[j]+=gh[i]*w[j]; }
          g.b1[i]+=gh[i];
        }
    }

    struct adam
    {
      std::vector<float> m,v; int t{0};
      void step(std::vector<float>& w,std::vector<float>& g,float lr,float scale)
      {
        if(m.empty()){ m.assign(w.size(),0); v.assign(w.size(),0); }
        const float b1=0.9f,b2=0.999f;
        const float c1=1-std::pow(b1,float(t)), c2=1-std::pow(b2,float(t));
        for(size_t i=0;i<w.size();++i)
          {
            float gi=g[i]*scale;
            m[i]=b1*m[i]+(1-b1)*gi; v[i]=b2*v[i]+(1-b2)*gi*gi;
            w[i]-=lr*(m[i]/c1)/(std::sqrt(v[i]/c2)+1e-8f);
          }
      }
    };
    struct opt { adam w1,b1,w2,b2; void step(mlp& m,grad& g,float lr,float scale,int t){ w1.t=b1.t=w2.t=b2.t=t; w1.step(m.w1,g.w1,lr,scale); b1.step(m.b1,g.b1,lr,scale); w2.step(m.w2,g.w2,lr,scale); b2.step(m.b2,g.b2,lr,scale);} };

    // log-mel analysis of one 512-sample window (Hann), NM bands between 60 Hz and 8 kHz
    struct melbank
    {
      int sr, N{512};
      std::vector<std::vector<std::pair<int,float>>> bands;
      std::vector<float> win;
      std::vector<std::complex<float>> tw;
      explicit melbank(int sr_):sr(sr_)
      {
        win.resize(N); for(int i=0;i<N;++i) win[i]=float(0.5-0.5*std::cos(2*3.14159265358979323846*i/(N-1)));
        auto mel=[](double f){return 2595*std::log10(1+f/700);}; auto hz=[](double m){return 700*(std::pow(10,m/2595)-1);};
        const int K=join_net::NM; double lo=mel(60), hi=mel(std::min(8000.0,sr/2.0));
        std::vector<double> c(K+2); for(int k=0;k<K+2;++k) c[k]=hz(lo+(hi-lo)*k/(K+1));
        bands.resize(K);
        for(int k=0;k<K;++k)
          for(int b=1;b<N/2;++b)
            {
              double f=double(b)*sr/N, w=0;
              if(f>c[k]&&f<=c[k+1]) w=(f-c[k])/(c[k+1]-c[k]); else if(f>c[k+1]&&f<c[k+2]) w=(c[k+2]-f)/(c[k+2]-c[k+1]);
              if(w>0) bands[k].emplace_back(b,float(w));
            }
        tw.resize(N/2); for(int i=0;i<N/2;++i) tw[i]=std::polar(1.0f,float(-2*3.14159265358979323846*i/N));
      }
      void fft(std::vector<std::complex<float>>& a) const
      {
        const int n=N;
        for(int i=1,j=0;i<n;++i){ int bit=n>>1; for(;j&bit;bit>>=1) j^=bit; j^=bit; if(i<j) std::swap(a[i],a[j]); }
        for(int len=2;len<=n;len<<=1)
          for(int i=0;i<n;i+=len)
            for(int j=0;j<len/2;++j){ auto u=a[i+j], v=a[i+j+len/2]*tw[size_t(j)*(n/len)]; a[i+j]=u+v; a[i+j+len/2]=u-v; }
      }
      // x: N samples centred on the point
      void frame(const float* x,float* out) const
      {
        std::vector<std::complex<float>> a(N);
        for(int i=0;i<N;++i) a[i]=std::complex<float>(x[i]*win[i],0.0f);
        fft(a);
        for(size_t k=0;k<bands.size();++k){ float e=1e-7f; for(const auto& bw: bands[k]) e+=bw.second*std::norm(a[bw.first]); out[k]=std::log(e); }
      }
    };

    const uint32_t MAGIC=0x314E4A46;   // "FJN1"
    const uint32_t VERSION=3;          // 3.1: exact pitch at the edges; a network learned before is learned again

    uint64_t stamp(const voice& v)
    {
      const auto& U=v.units(); uint64_t h=1469598103934665603ULL;
      auto mix=[&](uint64_t x){ h^=x; h*=1099511628211ULL; };
      mix(U.size()); mix(v.utt_count()); mix(uint64_t(v.sample_rate()));
      for(size_t i=0;i<U.size();i+=97){ mix(U[i].start); mix(U[i].end); mix(U[i].phone); }
      return h;
    }
  }

  namespace
  {
    // tanh as a ratio of two polynomials, within about a millionth of std::tanh and several times faster
    inline float quick_tanh(float x)
    {
      x=std::min(7.90531110763549805f,std::max(-7.90531110763549805f,x));
      const float x2=x*x;
      float p=-2.76076847742355e-16f;
      p=p*x2+2.00018790482477e-13f; p=p*x2-8.60467152213735e-11f; p=p*x2+5.12229709037114e-08f;
      p=p*x2+1.48572235717979e-05f; p=p*x2+6.37261928875436e-04f; p=p*x2+4.89352455891786e-03f;
      float q=1.19825839466702e-06f;
      q=q*x2+1.18534705686654e-04f; q=q*x2+2.26843463243900e-03f; q=q*x2+4.89352518554385e-03f;
      return x*p/q;
    }
  }

  // the part of the predictor's first layer that depends only on the next sound is worked out once per sound, so a
  // prediction only has to weigh the unit's own code
  void join_net::prep()
  {
    const int ni=NZ+NP+1, nk=std::max(nphones,0)+1;   // the last row is for an unknown sound
    pbias.assign(size_t(nk)*2*NH,0.0f);
    for(int ph=0;ph<nk;++ph)
      for(int hf=0;hf<2;++hf)
        {
          const float* pv=(ph<nphones)?&phone_vec[size_t(ph)*NP]:nullptr;
          float* o=&pbias[(size_t(ph)*2+hf)*NH];
          for(int i=0;i<NH;++i)
            {
              const float* w=&pred.w1[size_t(i)*ni];
              float a=pred.b1[i];
              for(int k=0;k<NP;++k) a+=w[NZ+k]*(pv?pv[k]:0.0f);
              a+=w[NZ+NP]*(hf?1.0f:-1.0f);
              o[i]=a;
            }
        }
  }

  void join_net::predict(uint32_t a,int phone,int half,float* z) const
  {
    const int ni=NZ+NP+1;
    const int ph=(phone>=0&&phone<nphones)?phone:nphones;
    const float* c=&pbias[(size_t(ph)*2+(half?1:0))*NH];
    float x[NZ]; { const uint16_t* q=&ze[size_t(a)*NZ]; for(int j=0;j<NZ;++j) x[j]=half_to_float(q[j]); }
    float h[NH];
    for(int i=0;i<NH;++i)
      {
        const float* w=&pred.w1[size_t(i)*ni];
        float s=c[i];
        for(int j=0;j<NZ;++j) s+=w[j]*x[j];
        h[i]=quick_tanh(s);
      }
    for(int o=0;o<NZ;++o)
      {
        const float* w=&pred.w2[size_t(o)*NH];
        float s=pred.b2[o];
        for(int i=0;i<NH;++i) s+=w[i]*h[i];
        z[o]=s;
      }
  }

  bool join_net::load(const voice& v,const std::string& file)
  {
    std::ifstream f=open_try(file,std::ios::binary);
    if(!f) return false;
    uint32_t hd[4]; uint64_t st=0; double sc=0, a0=0, a1=0;
    f.read((char*)hd,sizeof hd); f.read((char*)&st,8); f.read((char*)&sc,8); f.read((char*)&a0,8); f.read((char*)&a1,8);
    if(!f||hd[0]!=jnet::MAGIC||hd[1]!=jnet::VERSION||hd[2]!=v.units().size()||st!=jnet::stamp(v)) return false;
    nphones=int(hd[3]);
    auto rd=[&](std::vector<float>& x,size_t n){ x.resize(n); f.read((char*)x.data(),std::streamsize(n*sizeof(float))); };
    pred.ni=NZ+NP+1; pred.nh=NH; pred.no=NZ;
    rd(pred.w1,size_t(NH)*pred.ni); rd(pred.b1,NH); rd(pred.w2,size_t(NZ)*NH); rd(pred.b2,NZ);
    rd(phone_vec,size_t(nphones)*NP);
    ze.resize(v.units().size()*NZ); zs.resize(ze.size());
    f.read((char*)ze.data(),std::streamsize(ze.size()*2));
    f.read((char*)zs.data(),std::streamsize(zs.size()*2));
    if(!f) return false;
    for(float x: pred.w1) if(!std::isfinite(x)) return false;
    scale=sc; acc_raw=a0; acc_net=a1;
    prep();
    ok.store(true);
    return true;
  }

  namespace
  {
    uint16_t float_to_half(float f)
    {
      uint32_t x; std::memcpy(&x,&f,4);
      uint32_t sign=(x>>16)&0x8000; int32_t e=int32_t((x>>23)&0xff)-127+15; uint32_t m=x&0x7fffff;
      if(e<=0) return uint16_t(sign);
      if(e>=31) return uint16_t(sign|0x7c00);
      return uint16_t(sign|(uint32_t(e)<<10)|(m>>13));
    }
  }

  void join_net::build(const voice& v,const std::string& file,const std::function<bool(double)>& progress)
  {
    auto said=[&](double f)->bool{ return !progress||progress(f); };
    const auto& U=v.units();
    const size_t n=U.size();
    const int sr=v.sample_rate();
    if(n<2000) return;
    const bool prof=std::getenv("FASIH_PROFILE")!=nullptr;
    auto t0=std::chrono::steady_clock::now();
    // 1. measure each unit: log-mel 12 ms in from its start (S), at its middle (M), 12 ms before its end (E)
    jnet::melbank mb(sr);
    const int N=mb.N, off=sr*12/1000;
    std::vector<int8_t> F(n*3*NM);           // quantised log-mel, 0.25 nepers a step around a running centre
    std::vector<float> fr(NM);
    size_t measured=0;
    {
      std::vector<float> buf;
      for(uint32_t ut=0;ut<v.utt_count();++ut)
        {
          if(ut%20==0&&!said(0.6*ut/v.utt_count())) return;     // measuring: the first 60%
          const uint64_t a=v.utt_start(ut), b=v.utt_end(ut);
          buf.assign(size_t(b-a)+N,0.0f);
          v.read(ut,a,b,buf.data()+N/2);
          // the units of this utterance
          auto lo=std::lower_bound(U.begin(),U.end(),a,[](const unit& q,uint64_t x){return q.start<x;});
          for(auto it=lo;it!=U.end()&&it->start<b;++it)
            {
              const unit& q=*it; size_t id=size_t(it-U.begin()); ++measured;
              int64_t len=int64_t(q.end-q.start), o=std::min<int64_t>(off,len/3);
              int64_t pts[3]={int64_t(q.start)+o,int64_t(q.start)+len/2,int64_t(q.end)-o};
              for(int k=0;k<3;++k)
                {
                  int64_t c=pts[k]-int64_t(a);       // centre, local; buf is offset by N/2
                  if(c<0) c=0; if(c>int64_t(b-a)) c=int64_t(b-a);
                  mb.frame(&buf[size_t(c)],fr.data());
                  for(int m=0;m<NM;++m) F[(id*3+k)*NM+m]=int8_t(std::max(-127.0f,std::min(127.0f,std::round((fr[m]+9.0f)*4.0f))));
                }
            }
        }
    }
    if(prof) std::fprintf(stderr,"join net: %zu of %zu units measured in %.0f s\n",measured,n,std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count());
    if(measured!=n) return;     // units not in recording order: leave the voice as it is
    // inputs of the two encoders, normalised: end side (M, E, pitch at the end), start side (S, M, pitch at the start)
    const int NI=2*NM+2;
    std::vector<float> mean(NI,0), sd(NI,0);
    auto raw=[&](size_t id,int side,float* x){
      const int8_t* f=&F[id*3*NM];
      const int8_t* p=side?f+NM:f;              // end side: M then E; start side: S then M
      const int8_t* q=side?f+2*NM:f+NM;
      for(int m=0;m<NM;++m){ x[m]=p[m]*0.25f; x[NM+m]=q[m]*0.25f; }
      float lf=side?U[id].lf0r:U[id].lf0l;
      x[2*NM]=lf>0?(lf-v.mean_lf0)*4.0f:0.0f; x[2*NM+1]=lf>0?1.0f:-1.0f;
    };
    {
      float x[2*NM+2]; size_t c=0;
      for(size_t i=0;i<n;i+=5) for(int side=0;side<2;++side){ raw(i,side,x); for(int j=0;j<NI;++j){ mean[j]+=x[j]; sd[j]+=x[j]*x[j]; } ++c; }
      for(int j=0;j<NI;++j){ mean[j]/=c; sd[j]=std::sqrt(std::max(1e-4f,sd[j]/c-mean[j]*mean[j])); }
    }
    auto input=[&](size_t id,int side,float* x){ raw(id,side,x); for(int j=0;j<NI;++j) x[j]=(x[j]-mean[j])/sd[j]; };
    // 2. training material: units that follow each other in one recording, and for each, 7 units of the same sound
    // as the real successor from other recordings
    nphones=0; for(const auto& q: U) nphones=std::max(nphones,int(q.phone)+1);
    std::unordered_map<uint32_t,std::vector<uint32_t>> same;
    for(uint32_t i=0;i<n;++i) same[uint32_t(U[i].phone)*2+U[i].half].push_back(i);
    std::vector<uint32_t> pairs;
    for(uint32_t i=0;i+1<n;++i) if(contiguous(U,i,i+1)&&same[uint32_t(U[i+1].phone)*2+U[i+1].half].size()>8) pairs.push_back(i);
    if(pairs.size()<2000) return;
    std::mt19937 rng(20261211);
    std::shuffle(pairs.begin(),pairs.end(),rng);
    const int K=7;
    auto others=[&](uint32_t b,uint32_t* o){
      const auto& L=same[uint32_t(U[b].phone)*2+U[b].half];
      for(int k=0;k<K;++k){ uint32_t c=b; for(int t=0;t<16&&(c==b||U[c].utt==U[b].utt);++t) c=L[std::uniform_int_distribution<size_t>(0,L.size()-1)(rng)]; o[k]=c; }
    };
    const size_t n_test=std::min<size_t>(4000,pairs.size()/10);
    mlp enc[2]; jnet::init(enc[0],NI,NH,NZ,rng); jnet::init(enc[1],NI,NH,NZ,rng);
    jnet::init(pred,NZ+NP+1,NH,NZ,rng);
    phone_vec.resize(size_t(nphones)*NP); { std::normal_distribution<float> g(0.0f,0.3f); for(auto& a: phone_vec) a=g(rng); }
    jnet::grad ge[2], gp; ge[0].zero(enc[0]); ge[1].zero(enc[1]); gp.zero(pred);
    std::vector<float> gpv(phone_vec.size(),0);
    jnet::opt oe[2], op; jnet::adam opv;
    // 2.23: four passes over the voice's joins, up to 3 million examples (was 300,000: under one pass for every Premium
    // voice). Measured on Khaled Premium: the real next unit is picked first among 8 in 95.0% of held-out joins, against
    // 92.2% before; learned once, in the background, in about four minutes on a laptop.
    const size_t steps_total=std::min<size_t>(3000000,(pairs.size()-n_test)*4);
    const int B=32;
    float lr=0.002f;
    int t=0;
    for(size_t step=0;step<steps_total;++step)
      {
        if(step%4000==0&&!said(0.6+0.37*double(step)/steps_total)) return;   // learning: up to 97%
        uint32_t a=pairs[n_test+step%(pairs.size()-n_test)], b=a+1;
        uint32_t neg[K]; others(b,neg);
        float xa[NI], ha[NH], za[NZ];
        input(a,1,xa); jnet::fwd(enc[1],xa,ha,za);
        float xp[NZ+NP+1], hp[NH], p[NZ];
        std::copy(za,za+NZ,xp); const float* pv=&phone_vec[size_t(U[b].phone)*NP]; for(int k=0;k<NP;++k) xp[NZ+k]=pv[k]; xp[NZ+NP]=U[b].half?1.0f:-1.0f;
        jnet::fwd(pred,xp,hp,p);
        float xb[K+1][NI], hb[K+1][NH], zb[K+1][NZ], d[K+1];
        uint32_t ids[K+1]; ids[0]=b; for(int k=0;k<K;++k) ids[k+1]=neg[k];
        float mx=-1e30f;
        for(int c=0;c<=K;++c){ input(ids[c],0,xb[c]); jnet::fwd(enc[0],xb[c],hb[c],zb[c]); float s=0; for(int o=0;o<NZ;++o){ float e=p[o]-zb[c][o]; s+=e*e; } d[c]=-s; mx=std::max(mx,d[c]); }
        // softmax over the 8 candidates (score = minus the squared distance); loss = -log p(real successor)
        float sum=0, pr[K+1]; for(int c=0;c<=K;++c){ pr[c]=std::exp(d[c]-mx); sum+=pr[c]; }
        for(int c=0;c<=K;++c) pr[c]/=sum;
        float gpo[NZ]={0};
        for(int c=0;c<=K;++c)
          {
            float gd=pr[c]-(c==0?1.0f:0.0f);          // dLoss/dscore
            float gz[NZ];
            for(int o=0;o<NZ;++o){ float e=p[o]-zb[c][o]; gpo[o]+=gd*(-2*e); gz[o]=gd*(2*e); }
            jnet::bwd(enc[0],xb[c],hb[c],gz,ge[0],nullptr);
          }
        float gxp[NZ+NP+1];
        jnet::bwd(pred,xp,hp,gpo,gp,gxp);
        for(int k=0;k<NP;++k) gpv[size_t(U[b].phone)*NP+k]+=gxp[NZ+k];
        jnet::bwd(enc[1],xa,ha,gxp,ge[1],nullptr);
        if((step+1)%B==0)
          {
            ++t;
            if(step>steps_total*2/3) lr=0.0007f;
            const float sc=1.0f/B;
            oe[0].step(enc[0],ge[0],lr,sc,t); oe[1].step(enc[1],ge[1],lr,sc,t); op.step(pred,gp,lr,sc,t);
            opv.t=t; opv.step(phone_vec,gpv,lr,sc);
            ge[0].zero(enc[0]); ge[1].zero(enc[1]); gp.zero(pred); std::fill(gpv.begin(),gpv.end(),0.0f);
          }
      }
    // 3. every unit's two codes
    ze.resize(n*NZ); zs.resize(n*NZ);
    {
      float x[NI], h[NH], z[NZ];
      for(size_t i=0;i<n;++i)
        {
          input(i,1,x); jnet::fwd(enc[1],x,h,z); for(int k=0;k<NZ;++k) ze[i*NZ+k]=float_to_half(z[k]);
          input(i,0,x); jnet::fwd(enc[0],x,h,z); for(int k=0;k<NZ;++k) zs[i*NZ+k]=float_to_half(z[k]);
        }
    }
    prep();
    // 4. held-out: the real successor ranked first among 8, by the net and by the plain mel distance (E of a to S of b)
    const weights& w=v.get_weights();
    const int jd=v.jdim();
    auto base_cost=[&](uint32_t a,uint32_t b)->double{
      const uint16_t* ae=v.end_features(U[a]);
      float d=0; for(int k=0;k<jd;++k){ float e=(half_to_float(ae[k])-half_to_float(U[b].jl[k]))*(k==0?float(w.join_energy):1.0f); d+=e*e; }
      double j=w.join_spec*std::sqrt(d/jd);
      if(U[a].lf0r>0&&U[b].lf0l>0) j+=pitch_step(w,U[a].lf0r,U[b].lf0l);
      return j;
    };
    size_t okn=0, okr=0; double sb=0, sn=0; size_t cnt=0;
    for(size_t i=0;i<n_test;++i)
      {
        uint32_t a=pairs[i], b=a+1, neg[K]; others(b,neg);
        float p[NZ]; predict(a,U[b].phone,U[b].half,p);
        auto dn=[&](uint32_t c){ float q[NZ]; start_code(c,q); double s=0; for(int o=0;o<NZ;++o){ double e=p[o]-q[o]; s+=e*e; } return s; };
        auto dr=[&](uint32_t c){ double s=0; for(int m=0;m<NM;++m){ double e=0.25*(F[(size_t(a)*3+2)*NM+m]-F[(size_t(c)*3+0)*NM+m]); s+=e*e; } return s; };
        double tn=dn(b), tr=dr(b); bool bn=true, br=true;
        for(int k=0;k<K;++k){ double x=dn(neg[k]); if(x<=tn) bn=false; sn+=x; sb+=base_cost(a,neg[k]); ++cnt; if(dr(neg[k])<=tr) br=false; }
        okn+=bn; okr+=br;
      }
    acc_net=n_test?double(okn)/n_test:0; acc_raw=n_test?double(okr)/n_test:0;
    scale=sn>0?0.5*sb/sn:1.0;
    const bool good=acc_net>acc_raw&&std::isfinite(scale);
    if(prof) std::fprintf(stderr,"join net: held-out, the real next unit ranked first among 8 of the same sound: %.1f%% by plain mel distance, %.1f%% by the network%s (%.0f s in all)\n",100*acc_raw,100*acc_net,good?"":" (not used)",std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count());
    if(!good) return;
    if(!said(0.98)) return;
    // 5. keep it next to the voice (written to a temporary name, then renamed, so a half-written file is never read)
    try
      {
        const std::string tmp=file+".part";
        {
#ifdef _WIN32
          std::ofstream o(widen(tmp).c_str(),std::ios::binary);
#else
          std::ofstream o(tmp,std::ios::binary);
#endif
          uint32_t hd[4]={jnet::MAGIC,jnet::VERSION,uint32_t(n),uint32_t(nphones)}; uint64_t st=jnet::stamp(v);
          o.write((const char*)hd,sizeof hd); o.write((const char*)&st,8); o.write((const char*)&scale,8); o.write((const char*)&acc_raw,8); o.write((const char*)&acc_net,8);
          auto wr=[&](const std::vector<float>& x){ o.write((const char*)x.data(),std::streamsize(x.size()*sizeof(float))); };
          wr(pred.w1); wr(pred.b1); wr(pred.w2); wr(pred.b2); wr(phone_vec);
          o.write((const char*)ze.data(),std::streamsize(ze.size()*2));
          o.write((const char*)zs.data(),std::streamsize(zs.size()*2));
          if(!o) throw std::runtime_error("write");
        }
#ifdef _WIN32
        MoveFileExW(widen(tmp).c_str(),widen(file).c_str(),MOVEFILE_REPLACE_EXISTING);
#else
        std::rename(tmp.c_str(),file.c_str());
#endif
      }
    catch(...) {}
    said(1.0);
    prep();
    ok.store(true);
  }

  bool voice::update_net_switch() const
  {
    const long long now=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
    if(now-net_checked.load()<2000) return false;
    net_checked.store(now);
    const bool on=file_exists(join_path(folder,"join.on"));
    net_on.store(on);
    return on&&!net.ready();      // learned while the voice is loaded: found within two seconds
  }

  // 3.1.1: a voice only reads the network it has learned. It learns when the user says so (Voice networks, which runs
  // fasih-us-learn), never by itself while it speaks
  void voice::load_join_net() const
  {
    std::lock_guard<std::mutex> lock(net_mutex);
    if(net.ready()) return;
    const std::string file=join_path(folder,"join.fasihnet");
    try
      {
        const bool ok=net.load(*this,file);
        std::FILE* po=prof_out();
        if(po&&ok) std::fprintf(po,"voice network of %s loaded: picks the right piece %.1f%% of the time, %.1f%% without it\n",folder.c_str(),100*net.acc_net,100*net.acc_raw);
        else if(po&&!net_missing_said.exchange(true)) std::fprintf(po,"voice network of %s: %s\n",folder.c_str(),file_exists(file)?"learned by an older Fasih or for other recordings, not used":"not learned yet");
      }
    catch(...) {}
  }

  void plan_pitch(const voice& v,const select_result& sel,int64_t prev_unit,char phrase_end,double scale,prosody& pr)
  {
    const auto& U=v.units();
    const size_t n=sel.units.size();
    pr.scale=scale; pr.d.assign(2*n,0.0f); pr.learned=false;
    if(!v.has_marks()) return;
    // the end of the phrase: a question rises to about 4 semitones over the phrase's level on its last two
    // vowels, a statement ends at least a semitone under it, a pause inside the sentence rises a little. Only what
    // the chosen units do not already do is added, so a recorded rise is not doubled.
    static const char* ienv=std::getenv("FASIH_INTONATION");
    if(ienv&&std::string(ienv)=="0") return;
    if(phrase_end!='q'&&phrase_end!='s'&&phrase_end!='c') return;
    std::vector<size_t> vow;
    double sum=0; int cnt=0;
    for(size_t k=0;k<n;++k)
      {
        int64_t id=sel.units[k];
        if(id<0) continue;
        const unit& q=U[id];
        if(q.lf0l>0){ sum+=q.lf0l+pr.d[2*k]; ++cnt; }
        if(q.lf0r>0){ sum+=q.lf0r+pr.d[2*k+1]; ++cnt; }
        if(size_t(q.phone)<v.is_vowel.size()&&v.is_vowel[q.phone]&&q.lf0r>0) vow.push_back(k);
      }
    if(vow.empty()||cnt<4) return;
    const double level=sum/cnt;
    const size_t last=vow.back();
    // the last two vowels' units (a vowel is two half-phone units): from the start of the earlier one
    size_t from=vow.size()>=4?vow[vow.size()-4]:vow.front();
    const double want=phrase_end=='q'?0.24:(phrase_end=='c'?0.06:-0.07);
    const double has=U[sel.units[last]].lf0r+pr.d[2*last+1]-level;
    double add=phrase_end=='s'?std::min(0.0,want-has):std::max(0.0,want-has);
    if(std::fabs(add)<0.01) return;
    // a ramp over the vowels from 0 at `from`'s start to `add` at the end of the last vowel; held after it
    std::vector<size_t> ks;
    for(size_t k=from;k<n;++k) if(sel.units[k]>=0) ks.push_back(k);
    double total=0; for(size_t k: ks){ const unit& q=U[sel.units[k]]; total+=double(q.end-q.start); if(k==last) break; }
    if(total<=0) return;
    double pos=0;
    for(size_t k: ks)
      {
        const unit& q=U[sel.units[k]];
        double a=std::min(1.0,pos/total), b=std::min(1.0,(pos+double(q.end-q.start))/total);
        pr.d[2*k]+=float(add*a); pr.d[2*k+1]+=float(add*b);
        pos+=double(q.end-q.start);
      }
  }
}
