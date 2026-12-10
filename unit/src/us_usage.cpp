// fasih-us-usage VOICE LIST OUT [OUT_UNITS] : LIST lines "utt_index label_file type"; each sentence is
// synthesized without its own recording; OUT gets, per recording, the samples other sentences used.
// 2.2: the table is as long as the voice has recordings (it was always 10 million doubles, written as 10,000 rows,
// so a voice with more recordings lost the rest); a missing label file or a write that fails is an error (exit 1).
#include "us_core.hpp"
#include <fstream>
#include <sstream>
#include <iostream>
int main(int c,char** v){
  if(c<4){ std::cerr<<"usage: fasih-us-usage VOICE LIST OUT [OUT_UNITS]\n"; return 2; }
  try {
    fasih_us::voice V(v[1]);
    std::ifstream L(v[2]); if(!L){ std::cerr<<"cannot open "<<v[2]<<"\n"; return 1; }
    size_t nutt=0; for(const auto& u: V.units()) nutt=std::max<size_t>(nutt,u.utt+1);
    std::vector<double> used(nutt,0); std::vector<uint32_t> uses(V.units().size(),0);
    std::string line; int k=0;
    while(std::getline(L,line)){
      // 2.2: "index<TAB>label file<TAB>type" (a path may hold spaces); the old space-separated form is still read
      int64_t ui; std::string lf; char ty='s';
      if(line.find('\t')!=std::string::npos)
        {
          size_t a=line.find('\t'), b=line.find('\t',a+1);
          try { ui=std::stoll(line.substr(0,a)); } catch(...) { continue; }
          lf=line.substr(a+1,b==std::string::npos?std::string::npos:b-a-1);
          if(b!=std::string::npos&&b+1<line.size()) ty=line[b+1];
        }
      else
        {
          std::istringstream is(line);
          if(!(is>>ui>>lf)) continue;
          is>>ty;
        }
      std::ifstream f(lf); if(!f){ std::cerr<<"cannot open "<<lf<<"\n"; return 1; }
      std::string l; std::vector<std::string> labs;
      while(std::getline(f,l)){ std::istringstream s2(l); std::string t,last; while(s2>>t) last=t; if(!last.empty()) labs.push_back(last);}
      std::vector<fasih_us::target> T;
      for(size_t i=0;i<labs.size();++i){ fasih_us::target a,b; if(V.parse_label(labs[i],ty,a,b)){T.push_back(a);T.push_back(b);} else {a.phone=-1;a.pause_ms=0;T.push_back(a);} }
      auto sel=fasih_us::select_units(V,T,ui);
      for(auto id: sel.units) if(id>=0){ ++uses[size_t(id)]; const auto& u=V.units()[id]; used[u.utt]+=double(u.end-u.start); }
      if(++k%500==0) std::cerr<<k<<"\n";
    }
    std::ofstream o(v[3]); for(double x: used) o<<x<<"\n";
    if(!o){ std::cerr<<"cannot write "<<v[3]<<"\n"; return 1; }
    if(c>4){ std::ofstream q(v[4],std::ios::binary); q.write((const char*)uses.data(),4*std::streamsize(uses.size())); if(!q){ std::cerr<<"cannot write "<<v[4]<<"\n"; return 1; } }   // OUT_UNITS: uint32 uses per unit
  } catch(const std::exception& e) { std::cerr<<e.what()<<"\n"; return 1; }
  return 0;
}
