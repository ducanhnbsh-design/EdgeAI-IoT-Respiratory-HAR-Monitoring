#pragma once
#include <stdint.h>
namespace rr60net {
// Restart only the CSI receiver if UDP is demonstrably alive. No Wi-Fi reset.
class CSIRecovery {
 uint64_t attemptedAt=0;bool attempted=false;
public:
 bool due(uint64_t now,bool online,bool enabled,uint64_t enabledAt,uint64_t udpAt,uint64_t csiAt)const{
  if(!online || !enabled || now<enabledAt || now-enabledAt<3000000ULL)return false;
  if(!udpAt || now<udpAt || now-udpAt>1000000ULL)return false;
  if(csiAt && (now<csiAt || now-csiAt<3000000ULL))return false;
  return !attempted || (now>=attemptedAt && now-attemptedAt>=10000000ULL);
 }
 void mark(uint64_t now){attempted=true;attemptedAt=now;}
};
}
