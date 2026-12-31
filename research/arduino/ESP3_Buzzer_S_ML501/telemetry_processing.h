#pragma once
#include "telemetry_protocol.h"
namespace tele {
// Display-only 3 Hz low-pass at 50 Hz; does not touch HAR or RR features.
struct AxisLowpass {
 double x1=0,x2=0,y1=0,y2=0;bool ready=false;
 void reset(){ready=false;}
 float push(float x){
  if(!ready){x1=x2=y1=y2=x;ready=true;return x;}
  const double b0=.027859766117136028,a1=-1.475480443592646,a2=.5869195080611902;
  double y=b0*x+2*b0*x1+b0*x2-a1*y1-a2*y2;
  x2=x1;x1=x;y2=y1;y1=y;return (float)y;
 }
};
// Candidate cycles of the filtered CSI waveform. No inhale/exhale labels.
// All extrema are confirmed using two subsequent 100 ms samples.
class Cycles {
 float x[5]{},energy[100]{},sumSq=0;uint32_t t[5]{};
 unsigned count=0,eh=0,en=0;int8_t type=0;
 float trough=0,peak=0;uint32_t troughAt=0,peakAt=0;
 uint16_t previousPeriod=0;uint32_t counter=0;Cycle latest{};
public:
 void reset(){count=eh=en=0;sumSq=0;type=0;previousPeriod=0;latest=Cycle{};}
 Cycle get(uint32_t now)const{Cycle c=latest;if(uint32_t(now-c.endMs)>10000)c.valid=0;return c;}
 void push(float value,bool good,uint32_t ms){
  if(!good || !isfinite(value) || (count && uint32_t(ms-t[count<5?count-1:4])!=100)){reset();if(!good || !isfinite(value))return;}
  if(en==100)sumSq-=energy[eh];else ++en;
  energy[eh]=value*value;sumSq+=energy[eh];eh=(eh+1)%100;
  if(count<5){x[count]=value;t[count]=ms;++count;}else{for(unsigned i=0;i<4;++i){x[i]=x[i+1];t[i]=t[i+1];}x[4]=value;t[4]=ms;}
  if(count<5 || en<15)return;
  bool high=x[2]>x[1] && x[2]>=x[0] && x[2]>=x[3] && x[2]>x[4];
  bool low=x[2]<x[1] && x[2]<=x[0] && x[2]<=x[3] && x[2]<x[4];
  if(!high && !low)return;
  float prominence=fmaxf(.02f,.35f*sqrtf(fmaxf(0,sumSq/en)));
  if(low){
   if(type==1){
    uint32_t rise=peakAt-troughAt,fall=t[2]-peakAt,period=t[2]-troughAt;
    bool amplitude=peak-trough>=prominence && peak-x[2]>=prominence;
    bool interval=rise>=300 && fall>=300 && period>=1500 && period<=10000;
    bool consistent=previousPeriod && fabsf((float)period-previousPeriod)<=.25f*previousPeriod;
    if(amplitude && interval){
     if(consistent){latest.id=++counter;latest.startMs=troughAt;latest.peakMs=peakAt;latest.endMs=t[2];latest.riseMs=(uint16_t)rise;latest.fallMs=(uint16_t)fall;latest.periodMs=(uint16_t)period;latest.valid=1;}
     previousPeriod=(uint16_t)period;
    }else {previousPeriod=0;latest.valid=0;}
    trough=x[2];troughAt=t[2];type=-1;
   }else if(type==0 || x[2]<trough){trough=x[2];troughAt=t[2];type=-1;}
  }else if(type==-1 && x[2]-trough>=prominence && uint32_t(t[2]-troughAt)>=300){peak=x[2];peakAt=t[2];type=1;}
  else if(type==1 && x[2]>peak){peak=x[2];peakAt=t[2];}
 }
};
}
