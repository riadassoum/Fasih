// fasih-us-learn VOICE_DATA_DIR: learns a Premium voice's join network now (2.2), for Fasih's Voice networks window,
// which shows its progress and can stop it. Writes join.fasihnet in the folder. Prints "progress P" (0..1) lines,
// then "done ACCURACY_NET ACCURACY_PLAIN" or "failed REASON". Exit code 0 when the network was written.
#include "us_core.hpp"
#include <cstdio>
#include <string>
#ifdef _WIN32
#include <windows.h>
#include <shellapi.h>
#endif

int main(int argc,char** argv)
{
  std::string dir;
#ifdef _WIN32
  // the folder in UTF-8 whatever the code page (a user name in Arabic)
  int n=0; wchar_t** w=CommandLineToArgvW(GetCommandLineW(),&n);
  if(w&&n>=2){ int len=WideCharToMultiByte(CP_UTF8,0,w[1],-1,nullptr,0,nullptr,nullptr); dir.resize(len>0?len-1:0); WideCharToMultiByte(CP_UTF8,0,w[1],-1,&dir[0],len,nullptr,nullptr); }
  SetPriorityClass(GetCurrentProcess(),BELOW_NORMAL_PRIORITY_CLASS);
#else
  if(argc>=2) dir=argv[1];
#endif
  (void)argc; (void)argv;
  if(dir.empty()){ std::printf("failed usage: fasih-us-learn VOICE_DATA_DIR\n"); return 2; }
  try
    {
      fasih_us::voice v(dir);
      fasih_us::join_net net;
      const std::string file=dir+(dir.back()=='/'||dir.back()=='\\'?"":"/")+"join.fasihnet";
      int last=-1;
      net.build(v,file,[&](double f){ int p=int(f*1000); if(p!=last){ last=p; std::printf("progress %.3f\n",f); std::fflush(stdout); } return true; });
      if(!net.ready()){ std::printf("failed the network did not learn better than the plain join cost\n"); return 1; }
      std::printf("done %.3f %.3f\n",net.acc_net,net.acc_raw); std::fflush(stdout);
      return 0;
    }
  catch(const std::exception& e){ std::printf("failed %s\n",e.what()); return 1; }
}
