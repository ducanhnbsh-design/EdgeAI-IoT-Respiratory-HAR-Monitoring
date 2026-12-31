#pragma once
// Chỉ điều khiển cơ cấu chấp hành; không sửa model RR/HAR hay dữ liệu RX.
// Ngưỡng do người dùng chọn để thử nghiệm, chưa xác nhận cho chăm sóc y tế.
namespace edge {
class Alarm {
 uint32_t session=0,seq=0,received=0,buzzSince=0,recoverySince=0;
 bool have=false,latched=false,on=false,recovering=false;
 uint8_t recoveryPose=255;
 const char *state="WAIT_RR_VALUE";
 void finishPulse(uint32_t now){
  if(on && uint32_t(now-buzzSince)>=5000){on=false;state="WAIT_RECOVERY";}
 }
public:
 static constexpr float limit(uint8_t action){
  return action==0?21.f:action==1?23.5f:action==2?24.5f:action==3?26.f:NAN;
 }
 void invalidate(const char *reason){on=false;recovering=false;state=reason;}
 bool accept(const Packet &p,uint32_t now){
  if(!valid(p)||p.type==HISTORY)return false;
  if(have&&p.session==session&&int32_t(p.seq-seq)<=0)return false;
  const bool gap=!have||p.session!=session||p.seq-seq!=1||uint32_t(now-received)>2000;
  if(!have||p.session!=session){on=false;latched=false;recovering=false;}
  have=true;session=p.session;seq=p.seq;received=now;
  if(p.ageMs>=3000){invalidate("STALE_RESULT");return true;}
  const float rr=decode(p.display),high=limit(p.action);
  if(!isfinite(rr)||rr<=0){invalidate("WAIT_RR_VALUE");return true;}
  if(!isfinite(high)){invalidate("POSE_UNSUPPORTED");return true;}
  finishPulse(now);
  // Tái kích cần RR về dưới ngưỡng 0.5 BPM trong 5s có gói liên tục.
  // Không dùng trạng thái CSI/profile để chặn còi, theo chính sách đã thống nhất.
  if(rr<=high){
   if(latched&&rr<=high-.5f){
    if(gap||!recovering||recoveryPose!=p.action){recovering=true;recoverySince=now;recoveryPose=p.action;}
    if(!on&&uint32_t(now-recoverySince)>=5000){latched=false;recovering=false;}
   }else recovering=false;
   if(!on)state=latched?"WAIT_RECOVERY":"BELOW_THRESHOLD";
   return true;
  }
  recovering=false;
  if(latched){state=on?"BUZZ_5S":"WAIT_RECOVERY";return true;}
  on=latched=true;buzzSince=now;state="BUZZ_5S";return true;
 }
 bool tick(uint32_t now){
  if(!have||uint32_t(now-received)>=3000){invalidate("STALE_OR_DISCONNECTED");return false;}
  finishPulse(now);return on;
 }
 bool active()const{return on;}
 bool isLatched()const{return latched;}
 const char *reason()const{return state;}
};
}
