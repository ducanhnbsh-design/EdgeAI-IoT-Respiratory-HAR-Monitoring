#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>
#include <algorithm>
// Session-only references, explicitly enabled. No model retraining or sensor-axis change.
class HarReference {
  struct Pose {unsigned n=0;float mean[3]{},m2[3]{};
    void add(const float*f){++n;for(int a=0;a<3;++a){float d=f[a]-mean[a];mean[a]+=d/n;m2[a]+=d*(f[a]-mean[a]);}}} pose[2];
  int collecting=-1;bool enabled=false;const char *status="OFF";
  float variance(int a)const{return std::max(.0004f,(pose[0].m2[a]+pose[1].m2[a])/std::max(1,(int)pose[0].n+(int)pose[1].n-2));}
public:
  static bool stationary(const float*f){for(int a=0;a<3;++a)if(!std::isfinite(f[a]) || !std::isfinite(f[3+a]) || f[3+a]<0 || f[3+a]>.06f)return false;return true;}
  float separation()const{if(pose[0].n<10 || pose[1].n<10)return NAN;float d=0;for(int a=0;a<3;++a){float x=pose[0].mean[a]-pose[1].mean[a];d+=x*x/variance(a);}return std::sqrt(d);}
  bool ready()const{if(pose[0].n<10 || pose[1].n<10)return false;float d=0;for(int a=0;a<3;++a){float x=pose[0].mean[a]-pose[1].mean[a];d+=x*x;}return separation()>=5 && std::sqrt(d)>=.12f;}
  void command(const char*cmd){
    if(!std::strcmp(cmd,"CAL_RESET")){pose[0]=Pose{};pose[1]=Pose{};enabled=false;collecting=-1;status="RESET";}
    else if(!std::strcmp(cmd,"CAL_OFF")){enabled=false;collecting=-1;status="OFF";}
    else if(!std::strcmp(cmd,"CAL_ON")){collecting=-1;enabled=ready();status=enabled?"ON":"REFERENCES_OVERLAP_OR_MISSING";}
    else if(!std::strcmp(cmd,"CAL_SIT") || !std::strcmp(cmd,"CAL_STAND")){collecting=!std::strcmp(cmd,"CAL_SIT")?0:1;pose[collecting]=Pose{};enabled=false;status=collecting==0?"COLLECT_SIT":"COLLECT_STAND";}
  }
  uint8_t apply(uint8_t raw,const float*f){
    bool still=stationary(f);
    if(collecting>=0){if(still){pose[collecting].add(f);status=collecting==0?"COLLECT_SIT":"COLLECT_STAND";if(pose[collecting].n>=10){collecting=-1;status="REFERENCE_CAPTURED";}}else status="WAIT_STILL";return raw;}
    if(!enabled)return raw;
    if((raw!=1 && raw!=2) || !still){status="MODEL_OTHER_OR_MOVING";return raw;}
    float d[2]{};for(int p=0;p<2;++p){for(int a=0;a<3;++a){float x=f[a]-pose[p].mean[a];d[p]+=x*x/variance(a);}d[p]=std::sqrt(d[p]);}
    int best=d[0]<=d[1]?0:1;
    if(d[best]<=3 && d[1-best]-d[best]>=2){status="REFERENCE_APPLIED";return best+1;}
    status="AMBIGUOUS_USE_MODEL";return raw;
  }
  bool isEnabled()const{return enabled;} unsigned sitCount()const{return pose[0].n;} unsigned standCount()const{return pose[1].n;} const char*reason()const{return status;}
};
