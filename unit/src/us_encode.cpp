#include <cstdlib>
#include <cmath>
// fasih-us-encode VOICE_DIR [kbps] [voice|celt] [sibilant_boost_db]
// sibilant_boost_db (voice mode): the 4-8 kHz band is raised by this much before encoding, because
// SILK under-codes it (س ش ص come out about 1.7 dB weak); default 2.2. CELT keeps that band but fills
// quiet regions with noise (audible hiss) at low bitrates, so voice mode with the boost is the default.
// celt: Opus's CELT mode, which keeps the 4-8 kHz band (س ش ص) at full strength; voice (SILK/hybrid)
// weakens it by about 1.7 dB at any bitrate. OPUS_MODE in train_voice.sh chooses.
// Compresses VOICE_DIR/audio.pcm into VOICE_DIR/audio.opa: every recording becomes an
// independent Opus stream of 20 ms frames, with a frame table for random access.
#include <opus.h>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <cerrno>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

// 2.2: files are opened with UTF-16 paths on Windows, offsets are 64-bit (ftell is 32-bit there), every read,
// codec call and write is checked, and the result goes to a temporary file renamed over audio.opa only when complete
namespace
{
#ifdef _WIN32
  std::wstring widen(const std::string& s)
  {
    int n=MultiByteToWideChar(CP_UTF8,0,s.c_str(),-1,nullptr,0);
    std::wstring w(n>0?n:1,0); if(n>0) MultiByteToWideChar(CP_UTF8,0,s.c_str(),-1,&w[0],n);
    if(!w.empty()&&w.back()==0) w.pop_back();
    return w;
  }
  std::FILE* uopen(const std::string& p,const char* m){ std::wstring wm(m,m+std::strlen(m)); return _wfopen(widen(p).c_str(),wm.c_str()); }
  int64_t utell(std::FILE* f){ return _ftelli64(f); }
  int useek(std::FILE* f,int64_t o){ return _fseeki64(f,o,SEEK_SET); }
  bool urename(const std::string& a,const std::string& b){ return MoveFileExW(widen(a).c_str(),widen(b).c_str(),MOVEFILE_REPLACE_EXISTING)!=0; }
#else
  std::FILE* uopen(const std::string& p,const char* m){ return std::fopen(p.c_str(),m); }
  int64_t utell(std::FILE* f){ return int64_t(ftello(f)); }
  int useek(std::FILE* f,int64_t o){ return fseeko(f,off_t(o),SEEK_SET); }
  bool urename(const std::string& a,const std::string& b){ return std::rename(a.c_str(),b.c_str())==0; }
#endif
  [[noreturn]] void die(const std::string& m){ std::cerr<<"fasih-us-encode: "<<m<<"\n"; std::exit(1); }
  void readx(std::FILE* f,void* p,size_t n,const char* what){ if(std::fread(p,1,n,f)!=n) die(std::string("truncated ")+what); }
  void writex(std::FILE* f,const void* p,size_t n){ if(n&&std::fwrite(p,1,n,f)!=n) die("cannot write audio.opa (disk full?)"); }
}


// zero-phase 4-8 kHz band-pass (one second-order band-pass section, run forward then backward), for the sibilant boost
static void bandpass_zero_phase(const std::vector<double>& x,std::vector<double>& y,double sr)
{
  auto run=[&](std::vector<double>& v,double f0,double q){
    const double w=2*3.14159265358979*f0/sr, al=std::sin(w)/(2*q), a0=1+al;
    const double b0=al/a0, b2=-al/a0, a1=-2*std::cos(w)/a0, a2=(1-al)/a0;
    double x1=0,x2=0,y1=0,y2=0;
    for(auto& s: v){ double o=b0*s+b2*x2-a1*y1-a2*y2; x2=x1; x1=s; y2=y1; y1=o; s=o; }
    x1=x2=y1=y2=0;
    for(auto it=v.rbegin();it!=v.rend();++it){ double s=*it; double o=b0*s+b2*x2-a1*y1-a2*y2; x2=x1; x1=s; y2=y1; y1=o; *it=o; }
  };
  y=x; run(y,5657,0.71);   // centre sqrt(4000*8000), about one octave wide
}
int main(int argc,char** argv)
{
  if(argc<2){std::cerr<<"usage: fasih-us-encode VOICE_DIR [kbps]\n";return 1;}
  std::string dir=argv[1];
  int kbps=argc>2?atoi(argv[2]):24;
  const bool celt=argc>3&&std::string(argv[3])=="celt";
  const double boost_db=argc>4?atof(argv[4]):(celt?0.0:2.2);
  std::FILE* u=uopen(dir+"/units.bin","rb");
  if(!u) die("cannot open "+dir+"/units.bin");
  char magic[8]; readx(u,magic,8,"units.bin");
  uint32_t hdr[5]; readx(u,hdr,20,"units.bin");
  uint32_t nutt=hdr[1], jd=hdr[2], sr=hdr[4];
  if(jd>64||sr<8000||sr>96000) die("units.bin: bad header");
  if(std::fseek(u,long(4*jd),SEEK_CUR)!=0) die("truncated units.bin");
  std::vector<std::pair<uint64_t,uint32_t>> utts(nutt);
  for(auto& x: utts){ readx(u,&x.first,8,"units.bin"); readx(u,&x.second,4,"units.bin"); float pf[2]; readx(u,pf,8,"units.bin"); }
  // audio no unit can reach (pauses, leading and trailing silence) is encoded as digital silence
  uint32_t nu=hdr[0], nc=hdr[3];
  std::vector<std::vector<std::pair<uint32_t,uint32_t>>> keep(nutt);
  {
    // 165 ms around every unit (FASIH_KEEP_MS): joins, ramps, releases, onsets and the decoder's pre-roll stay intact
    // (2.2: 125 left the start of the pre-roll silent); units marked removed by prune_voice.py (quality 255) keep nothing
    const uint32_t M=uint32_t(sr*(std::getenv("FASIH_KEEP_MS")?std::atoi(std::getenv("FASIH_KEEP_MS")):165)/1000);
    // FSUV0002: every unit has both edges (4*(jd+1) bytes after its context); FSUV0003 (a finished,
    // compacted voice): a bitmap of shared right edges, then records with only the left edge
    const bool compact=std::string(magic,8)=="FSUV0003";
    if(compact&&std::fseek(u,long((nu+7)/8),SEEK_CUR)!=0) die("truncated units.bin");
    const long tail=compact?2*(jd+1):4*(jd+1);
    for(uint32_t i=0;i<nu;++i)
      {
        char rec[16]; readx(u,rec,16,"units.bin");
        uint32_t ut,a0,b0; std::memcpy(&ut,rec+4,4); std::memcpy(&a0,rec+8,4); std::memcpy(&b0,rec+12,4);
        if(std::fseek(u,long(nc)+tail,SEEK_CUR)!=0) die("truncated units.bin");
        if(ut<nutt&&uint8_t(rec[3])!=255) keep[ut].push_back({a0>M?a0-M:0,b0+M});
      }
  }
  std::fclose(u);
  std::FILE* a=uopen(dir+"/audio.pcm","rb");
  if(!a) die("cannot open "+dir+"/audio.pcm");
  uint64_t zeroed=0, totals=0;
  int err=0;
  OpusEncoder* enc=opus_encoder_create(sr,1,OPUS_APPLICATION_AUDIO,&err);
  if(err!=OPUS_OK){std::cerr<<"encoder: "<<opus_strerror(err)<<"\n";return 1;}
  auto ctl=[&](int r,const char* what){ if(r!=OPUS_OK) die(std::string(what)+": "+opus_strerror(r)); };
  ctl(opus_encoder_ctl(enc,OPUS_SET_BITRATE(kbps*1000)),"bitrate");
  ctl(opus_encoder_ctl(enc,OPUS_SET_VBR(1)),"vbr");
  ctl(opus_encoder_ctl(enc,OPUS_SET_COMPLEXITY(10)),"complexity");
  if(celt) ctl(opus_encoder_ctl(enc,11002,1002),"celt mode");   // OPUS_SET_FORCE_MODE(MODE_CELT_ONLY)
  else ctl(opus_encoder_ctl(enc,OPUS_SET_SIGNAL(OPUS_SIGNAL_VOICE)),"signal");
  opus_int32 la=0; ctl(opus_encoder_ctl(enc,OPUS_GET_LOOKAHEAD(&la)),"lookahead");
  const int FR=sr/50;
  const std::string out_path=dir+"/audio.opa", tmp_path=out_path+".part";
  std::FILE* o=uopen(tmp_path,"wb");
  if(!o) die("cannot create "+tmp_path);
  writex(o,"FSOP0001",8);
  uint32_t h2[4]={nutt,sr,uint32_t(FR),uint32_t(la)}; writex(o,h2,16);
  // table placeholder: per utterance u64 data offset, u32 frames, u32 samples
  const int64_t table=utell(o);
  std::vector<uint64_t> uoff(nutt); std::vector<uint32_t> ufr(nutt);
  std::vector<char> zero(16*size_t(nutt),0); writex(o,zero.data(),zero.size());
  std::vector<int16_t> x; std::vector<unsigned char> pkt(4000);
  uint64_t total=0;
  for(uint32_t i=0;i<nutt;++i)
    {
      ctl(opus_encoder_ctl(enc,OPUS_RESET_STATE),"reset");
      x.assign(utts[i].second,0);
      if(useek(a,int64_t(utts[i].first)*2)!=0) die("audio.pcm is shorter than units.bin says");
      readx(a,x.data(),2*x.size(),"audio.pcm");
      {
        std::vector<char> k(x.size(),0);
        for(auto& r: keep[i]) for(uint32_t p=r.first;p<std::min<uint32_t>(r.second,x.size());++p) k[p]=1;
        for(size_t p=0;p<x.size();++p) if(!k[p]){ x[p]=0; ++zeroed; }
        totals+=x.size();
      }
      if(!celt&&boost_db>0)
        {
          std::vector<double> d(x.begin(),x.end()), bp; bandpass_zero_phase(d,bp,sr);
          const double g=std::pow(10.0,boost_db/20.0)-1.0;
          for(size_t p=0;p<x.size();++p){ double v=d[p]+g*bp[p]; x[p]=int16_t(std::max(-32768.0,std::min(32767.0,std::lround(v)*1.0))); }
        }
      size_t need=x.size()+la; size_t nf=(need+FR-1)/FR;
      x.resize(nf*FR,0);
      // per-utterance block: u32 frame offsets (relative to the block, nf+1 of them), then packets
      std::vector<uint32_t> offs(nf+1); std::vector<unsigned char> data;
      for(size_t f=0;f<nf;++f)
        {
          offs[f]=data.size();
          int n=opus_encode(enc,x.data()+f*FR,FR,pkt.data(),pkt.size());
          if(n<0) die(std::string("encode: ")+opus_strerror(n));
          data.insert(data.end(),pkt.begin(),pkt.begin()+n);
        }
      offs[nf]=data.size();
      uoff[i]=uint64_t(utell(o)); ufr[i]=uint32_t(nf);
      writex(o,offs.data(),4*offs.size());
      writex(o,data.data(),data.size());
      total+=data.size();
      if(i%2000==0) std::cerr<<i<<"/"<<nutt<<"\n";
    }
  if(useek(o,table)!=0) die("cannot write audio.opa");
  for(uint32_t i=0;i<nutt;++i){ writex(o,&uoff[i],8); writex(o,&ufr[i],4); writex(o,&utts[i].second,4); }
  if(std::fclose(o)!=0) die("cannot write audio.opa (disk full?)");
  std::fclose(a);
  opus_encoder_destroy(enc);
  if(!urename(tmp_path,out_path)) die("cannot replace audio.opa");
  std::cerr<<"silenced "<<100.0*zeroed/std::max<uint64_t>(totals,1)<<"% of the audio (never used)\n";
  std::cerr<<"done: "<<total/1048576.0<<" MB of packets, lookahead "<<la<<"\n";
}
