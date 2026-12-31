#pragma once
#include <cstdint>
#include <cmath>
#include <algorithm>
// Engineering defaults: validate on the wearer's device; these are not trained thresholds.
static constexpr const char *FIRMWARE_ID="RX_ML501_HAR4_V1";
static constexpr bool RR_SMOOTH_ENABLE=true,RR_EMA_ENABLE=true;
static constexpr float RR_ALPHA_STABLE=.35f,RR_ALPHA_CHANGE=.70f;
static constexpr float RR_CHANGE_BPM=1.f,RR_CHANGE_SETTLED=.35f;
static constexpr float RR_MAX_STEP_STABLE=1.5f,RR_MAX_STEP_CHANGE=3.f;
static constexpr unsigned RR_CHANGE_CONFIRM=2,HAR_CONFIRM_WINDOWS=2,HAR_FALL_EVENT_REPORTS=2;
static constexpr uint64_t RR_HOLD_MAX_US=2000000ULL;
static constexpr uint64_t RR_MAX_CURRENT_AGE_US=3000000ULL,RR_MAX_RESULT_AGE_US=3000000ULL;
struct RRSmoothResult {
  float bpm=NAN,target=NAN,alpha=0;
  const char *status="INVALID_RESET",*method="ML_RR60_ADAPTIVE";
  unsigned count=0,changeCount=0;
  bool held=false;
  float ageMs=0;
};
class RRSmoother {
  float values[3]{},display=NAN;
  unsigned count=0,head=0,changes=0;
  int direction=0;float changeAnchor=NAN;bool following=false;
  uint64_t lastTarget=0;uint32_t lastDrop=0;
public:
  void reset(){count=head=changes=0;direction=0;display=changeAnchor=NAN;following=false;lastTarget=0;lastDrop=0;}
  RRSmoothResult update(float raw,bool valid,bool degraded,uint64_t target,uint32_t dropped){
    RRSmoothResult out;
    if(!valid || !std::isfinite(raw) || raw<=0){
      // A held display is explicitly an OLD result, never a new RR measurement.
      if(count && std::isfinite(display) && target>lastTarget &&
          target-lastTarget<=RR_HOLD_MAX_US && dropped==lastDrop){
        out.bpm=display;out.held=true;out.ageMs=(target-lastTarget)/1000.f;
        out.count=count;out.status="HOLD_LAST_VALID";out.method="LAST_VALID_RR60";
        return out;
      }
      reset();return out;
    }
    bool gap=count && (target<=lastTarget || target-lastTarget>RR_HOLD_MAX_US+1000000ULL || dropped!=lastDrop);
    if(gap)reset();
    lastTarget=target;lastDrop=dropped;
    values[head]=raw;head=(head+1)%3;if(count<3)++count;
    float median=raw;
    if(count==2)median=values[0];
    else if(count==3){float sorted[3]={values[0],values[1],values[2]};std::sort(sorted,sorted+3);median=sorted[1];}
    out.count=count;out.target=median;
    if(!RR_SMOOTH_ENABLE){display=raw;out.bpm=raw;out.status="OFF_RAW";out.method="ML_RR60";return out;}
    if(!std::isfinite(display)){display=raw;out.bpm=raw;out.alpha=1;out.status=gap?"GAP_RESET_RAW":"WARMUP_RAW";return out;}
    float delta=median-display;
    // Do not move in the opposite direction to the newest prediction while the
    // median is still carrying two older samples. Wait for confirmation instead.
    if(delta*(raw-display)<0){
      out.bpm=display;out.status="TRANSIENT_REJECT";out.changeCount=changes;return out;
    }
    // Compare confirmation to a FIXED anchor, not the EMA moving toward the target.
    // Otherwise a sustained change can lose confirmation after one EMA step.
    if(following && (std::fabs(delta)<=RR_CHANGE_SETTLED || delta*direction<=0)){
      following=false;direction=0;changes=0;
    }
    if(!following){
      if(!direction && std::fabs(delta)>=RR_CHANGE_BPM){
        direction=delta>0?1:-1;changeAnchor=display;changes=1;
      }else if(direction){
        if((median-changeAnchor)*direction>=RR_CHANGE_BPM){
          ++changes;if(changes>=RR_CHANGE_CONFIRM)following=true;
        }else{direction=0;changes=0;}
      }
    }
    bool follow=following;
    // Input quality affects validity, not an extra slow EMA over the same 60 s window.
    float alpha=follow?RR_ALPHA_CHANGE:RR_ALPHA_STABLE;
    float step=follow?RR_MAX_STEP_CHANGE:RR_MAX_STEP_STABLE;
    if(RR_EMA_ENABLE)display+=std::max(-step,std::min(step,alpha*delta));else display=median;
    out.bpm=display;out.alpha=RR_EMA_ENABLE?alpha:1;out.changeCount=changes;
    out.status=!RR_EMA_ENABLE?"MEDIAN3":(degraded?(follow?"CHANGE_FOLLOW_DEGRADED":"SMOOTH_DEGRADED"):(follow?"CHANGE_FOLLOW":"STABLE_SMOOTH"));
    return out;
  }
};
// Preserve trained class IDs. Disabled classes are UNKNOWN, never relabelled walking.
static inline uint8_t harOutputClass(uint8_t raw){return raw==5 || raw==6 || raw>7?9:raw;}
static inline bool harOutputEnabled(uint8_t label){return label!=5 && label!=6 && label<10;}
class HARStabilizer {
  uint8_t state=9,candidate=9,count=0,fallRemaining=0,previousRaw=9;
public:
  void reset(){state=candidate=previousRaw=9;count=fallRemaining=0;}
  uint8_t update(uint8_t raw){
    if(raw>=8){reset();return 9;}
    if(raw==7){state=candidate=7;count=0;fallRemaining=0;previousRaw=7;return state;}
    if(previousRaw==7 && raw==0){state=8;fallRemaining=HAR_FALL_EVENT_REPORTS;candidate=9;count=0;}
    previousRaw=raw;
    if(fallRemaining){--fallRemaining;return state=8;}
    if(state==8 || state==9){state=candidate=raw;count=0;return state;}
    if(raw==state){candidate=raw;count=0;return state;}
    if(candidate==raw)++count;else{candidate=raw;count=1;}
    if(count>=HAR_CONFIRM_WINDOWS){state=raw;count=0;}
    return state;
  }
};
