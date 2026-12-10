// fasih-us-decode VOICE_DIR : rebuilds audio.pcm from audio.opa (FSOP0001 or FSOP0002), so a finished
// audio voice can be re-encoded (for instance at another bitrate) without its training folder.
// 2.2: UTF-16 paths on Windows, 64-bit offsets, every table entry checked against the file, every write checked,
// and the result written to a temporary file renamed over audio.pcm only when complete (exit 1 on any failure).
#include <opus.h>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif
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
  int useek(std::FILE* f,int64_t o){ return _fseeki64(f,o,SEEK_SET); }
  bool urename(const std::string& a,const std::string& b){ return MoveFileExW(widen(a).c_str(),widen(b).c_str(),MOVEFILE_REPLACE_EXISTING)!=0; }
#else
  std::FILE* uopen(const std::string& p,const char* m){ return std::fopen(p.c_str(),m); }
  int useek(std::FILE* f,int64_t o){ return fseeko(f,off_t(o),SEEK_SET); }
  bool urename(const std::string& a,const std::string& b){ return std::rename(a.c_str(),b.c_str())==0; }
#endif
  [[noreturn]] void die(const std::string& m){ std::cerr<<"fasih-us-decode: "<<m<<"\n"; std::exit(1); }
  std::vector<unsigned char> slurp(const std::string& p)
  {
    std::FILE* f=uopen(p,"rb"); if(!f) die("cannot open "+p);
    std::vector<unsigned char> d; unsigned char buf[1<<16]; size_t n;
    while((n=std::fread(buf,1,sizeof(buf),f))>0) d.insert(d.end(),buf,buf+n);
    std::fclose(f); return d;
  }
}
int main(int argc,char** argv)
{
  if(argc<2){std::cerr<<"usage: fasih-us-decode VOICE_DIR\n";return 1;}
  std::string dir=argv[1];
  std::vector<unsigned char> ub=slurp(dir+"/units.bin");
  if(ub.size()<28) die("units.bin is truncated");
  uint32_t hdr[5]; std::memcpy(hdr,ub.data()+8,20);
  const uint32_t nutt=hdr[1], jd=hdr[2], sr=hdr[4];
  if(jd>64||sr<8000||sr>96000) die("units.bin: bad header");
  size_t p=28+4*size_t(jd);
  if(p+20*uint64_t(nutt)>ub.size()) die("units.bin is truncated");
  std::vector<std::pair<uint64_t,uint32_t>> utts(nutt);
  for(auto& x: utts){ std::memcpy(&x.first,ub.data()+p,8); std::memcpy(&x.second,ub.data()+p+8,4); p+=20; }
  std::vector<unsigned char> opa=slurp(dir+"/audio.opa");
  if(opa.size()<24) die("audio.opa is truncated");
  const bool v2=std::memcmp(opa.data(),"FSOP0002",8)==0;
  if(!v2&&std::memcmp(opa.data(),"FSOP0001",8)!=0) die("audio.opa: unknown format");
  uint32_t h[4]; std::memcpy(h,opa.data()+8,16);
  const uint32_t FR=h[2], la=h[3];
  if(h[0]!=nutt||h[1]!=sr||FR==0||FR>sr/10||24+16*uint64_t(nutt)>opa.size()) die("audio.opa does not match units.bin");
  const std::string out_path=dir+"/audio.pcm", tmp_path=out_path+".part";
  std::FILE* o=uopen(tmp_path,"wb");
  if(!o) die("cannot create "+tmp_path);
  int err=0; OpusDecoder* dec=opus_decoder_create(sr,1,&err);
  if(err!=OPUS_OK) die(std::string("decoder: ")+opus_strerror(err));
  std::vector<opus_int16> fr(FR);
  for(uint32_t i=0;i<nutt;++i)
    {
      uint64_t off; uint32_t nf,ns;
      std::memcpy(&off,opa.data()+24+16*size_t(i),8); std::memcpy(&nf,opa.data()+32+16*size_t(i),4); std::memcpy(&ns,opa.data()+36+16*size_t(i),4);
      const uint64_t table=v2?2*uint64_t(nf):4*(uint64_t(nf)+1);
      if(off>opa.size()||table>opa.size()-off) die("audio.opa is truncated");
      std::vector<uint32_t> offs(size_t(nf)+1); const unsigned char* data;
      if(v2){ uint32_t s=0; for(uint32_t k=0;k<nf;++k){ offs[k]=s; uint16_t z; std::memcpy(&z,opa.data()+off+2*size_t(k),2); s+=z; } offs[nf]=s; data=opa.data()+off+2*size_t(nf); }
      else { std::memcpy(offs.data(),opa.data()+off,4*(size_t(nf)+1)); data=opa.data()+off+4*(size_t(nf)+1); }
      if(uint64_t(data-opa.data())+offs[nf]>opa.size()) die("audio.opa is truncated");
      if(opus_decoder_ctl(dec,OPUS_RESET_STATE)!=OPUS_OK) die("decoder reset");
      std::vector<opus_int16> y; y.reserve(size_t(nf)*FR);
      for(uint32_t k=0;k<nf;++k)
        {
          if(offs[k+1]<offs[k]) die("audio.opa: bad packet table");
          int n=opus_decode(dec,data+offs[k],int(offs[k+1]-offs[k]),fr.data(),int(FR),0);
          if(n>0) y.insert(y.end(),fr.begin(),fr.begin()+n);
        }
      std::vector<opus_int16> seg(utts[i].second,0);
      for(size_t q=0;q<seg.size()&&q+la<y.size();++q) seg[q]=y[q+la];
      if(useek(o,int64_t(utts[i].first)*2)!=0) die("cannot write audio.pcm");
      if(!seg.empty()&&std::fwrite(seg.data(),2,seg.size(),o)!=seg.size()) die("cannot write audio.pcm (disk full?)");
    }
  opus_decoder_destroy(dec);
  if(std::fclose(o)!=0) die("cannot write audio.pcm (disk full?)");
  if(!urename(tmp_path,out_path)) die("cannot replace audio.pcm");
  std::cerr<<"audio.pcm rebuilt: "<<nutt<<" recordings\n";
  return 0;
}
