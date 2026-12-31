#pragma once
#include "rr_config.h"
// Canonical counterpart of rr_ml/features60.py. RespEngine is defined by RX.
struct RR60Quality {
  const char *label="INSUFFICIENT";
  float csiFraction=0,accFraction=0,nonemptyFraction=0,motionSD=0,motionDiff=0,longestEmpty=0;
  uint16_t badFilterBins=0;
  bool accChecked=false;
};
static const char *rr60Features(RespEngine &e,uint64_t target,float f[36],RR60Quality *quality=nullptr,tele::Spectrum *visualSpectrum=nullptr) {
  for(int i=0;i<36;++i)f[i]=0;
  RR60Quality q{};
  if(target<60000000ULL){if(quality)*quality=q;return "CHUA_DU_60_GIAY";}
  uint64_t start=target-60000000ULL;
  int selected=0,usable=0,csi=0,acc=0,nonempty=0,run=0,longest=0,nd=0,bad=0;
  double ns=0,nq=0,ds=0;
  for(int j=0;j<e.count;++j) {
    const RespPoint &p=e.points[(e.head+RR_N-e.count+j)%RR_N];
    if(p.end<=start || p.end>target)continue;
    ++selected;csi+=p.csiCount;acc+=p.accCount;nd+=p.diffCount;ns+=p.normSum;nq+=p.normSqSum;ds+=p.diffSum;
    if(p.csiCount){++nonempty;run=0;}else{++run;longest=std::max(longest,run);}
    if(p.end>RR_WARMUP_US){++usable;if(!(p.flags&RR_USABLE))++bad;}
  }
  double sd=sqrt(fmax(0.,nq/std::max(1,acc)-(ns/std::max(1,acc))*(ns/std::max(1,acc))));
  double diff=ds/std::max(1,nd);
  q.csiFraction=csi/3000.f;q.accFraction=acc/3000.f;q.nonemptyFraction=nonempty/600.f;
  q.motionSD=(float)sd;q.motionDiff=(float)diff;q.longestEmpty=longest*.1f;q.badFilterBins=bad;
  q.accChecked=acc/3000.>=RR60_MIN_ACC;
  q.label=(!bad && csi/3000.>=RR60_GOOD_CSI && acc/3000.>=RR60_GOOD_ACC
     && sd<=RR60_GOOD_MOTION_SD && diff<=RR60_GOOD_MOTION_DIFF)?"GOOD":"DEGRADED";
  if(quality)*quality=q;
  if(selected!=600)return "CHUA_DU_60_GIAY";
  if(csi/3000.<RR60_MIN_CSI || nonempty/600.<RR60_MIN_NONEMPTY)return "THIEU_MAU_CSI";
  if(acc/3000.<RR60_MIN_ACC)return "THIEU_GIA_TOC";
  if(usable<100)return "THIEU_TIN_HIEU_SAU_KHOI_DONG";
  RespWorkspace &w=*e.work;
  if(w.hannLength!=usable || !w.hannCanonical){
    for(int i=0;i<usable;++i)w.hann[i]=(float)(.5-.5*cos(2*M_PI*i/(usable-1)));
    w.hannCanonical=true;
  }
  w.hannLength=usable;int valid=0;double rateSum=0,rateSq=0;
  for(int c=0;c<6;++c) {
    int n=0;float mean=0;
    for(int j=0;j<e.count;++j) {
      const RespPoint &p=e.points[(e.head+RR_N-e.count+j)%RR_N];
      if(p.end<=start || p.end>target || p.end<=RR_WARMUP_US)continue;
      if(visualSpectrum && c==rxtele::CHANNEL && !n)visualSpectrum->firstSampleMs=(uint32_t)((e.start+p.end)/1000);
      w.series[n++]=p.value[c];mean+=p.value[c];
    }
    mean/=n;double energy=0;
    for(int i=0;i<n;++i){w.series[i]-=mean;energy+=(double)w.series[i]*w.series[i];}
    if(energy/n<.0025)continue;
    int best=0;
    for(int k=0;k<RR_BINS;++k) {
      float a=0,b=0,coef=w.coef[k];
      for(int i=0;i<n;++i){float v=w.series[i]*w.hann[i]+coef*a-b;b=a;a=v;}
      w.power[k]=fmaxf(0,a*a+b*b-coef*a*b);if(w.power[k]>w.power[best])best=k;
      if(visualSpectrum && c==rxtele::CHANNEL)tele::spectralBin(*visualSpectrum,k,a,b,coef,n);
    }
    if(visualSpectrum && c==rxtele::CHANNEL)tele::spectralPower(*visualSpectrum,w.power,n);
    double noise=0;int nc=0;for(int k=0;k<RR_BINS;++k)if(abs(k-best)>8){noise+=w.power[k];++nc;}
    w.energyPrefix[0]=0;
    for(int i=0;i<n;++i)w.energyPrefix[i+1]=w.energyPrefix[i]+(double)w.series[i]*w.series[i];
    double ac[102]{};
    for(int lag=14;lag<=101;++lag) {
      double dot=0,a=w.energyPrefix[n]-w.energyPrefix[lag],b=w.energyPrefix[n-lag];
      for(int i=lag;i<n;++i){double x=w.series[i],y=w.series[i-lag];dot+=x*y;}
      ac[lag]=dot/sqrt(fmax(1e-12,a*b));
    }
    int lagBest=-1;
    for(int lag=15;lag<=100;++lag)if(ac[lag]>=ac[lag-1] && ac[lag]>=ac[lag+1]
      && (lagBest<0 || ac[lag]>ac[lagBest]))lagBest=lag;
    if(lagBest<0){lagBest=15;for(int lag=16;lag<=100;++lag)if(ac[lag]>ac[lagBest])lagBest=lag;}
    double den=ac[lagBest-1]-2*ac[lagBest]+ac[lagBest+1];
    double sub=fabs(den)>1e-6?.5*(ac[lagBest-1]-ac[lagBest+1])/den:0;sub=fmax(-.5,fmin(.5,sub));
    float rate=6+.25f*best;f[c*4]=rate;f[c*4+1]=(float)(600/(lagBest+sub));f[c*4+2]=(float)ac[lagBest];
    f[c*4+3]=(float)(w.power[best]/fmax(1e-9,noise/nc));f[30+c]=1;
    ++valid;rateSum+=rate;rateSq+=(double)rate*rate;
  }
  if(valid<3)return "IT_KENH_CO_BIEN_THIEN";
  f[24]=csi/3000.f;f[25]=longest*.1f;f[26]=valid;
  f[27]=(float)sqrt(fmax(0.,rateSq/valid-(rateSum/valid)*(rateSum/valid)));f[28]=(float)sd;f[29]=(float)diff;
  for(int i=0;i<36;++i)if(!isfinite(f[i]))return "DAC_TRUNG_KHONG_HOP_LE";
  return "OK";
}
