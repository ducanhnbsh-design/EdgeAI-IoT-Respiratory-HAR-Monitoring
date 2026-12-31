#pragma once
#include <cstdint>
namespace rr60net {
enum class Recovery {NONE,BIND_UDP,RECONNECT_WIFI};
class RecoveryPolicy {
  bool active=false,bound=false,attempted=false;uint64_t onlineSince=0,lastPacket=0,lastBind=0,lastForced=0;unsigned repairs=0;
public:
  void connected(uint64_t now){active=true;bound=attempted=false;onlineSince=now;lastPacket=lastBind=0;repairs=0;}
  void disconnected(){active=bound=false;}
  void packet(uint64_t now){lastPacket=now;repairs=0;}
  void bindAttempt(uint64_t now,bool ok){lastBind=now;bound=ok;attempted=true;++repairs;}
  void forced(uint64_t now){lastForced=now;disconnected();}
  Recovery due(uint64_t now)const{
    if(!active)return Recovery::NONE;
    uint64_t silence=now-(lastPacket?lastPacket:onlineSince);
    if(silence>=30000000ULL && repairs>=2 && (!lastForced || now-lastForced>=60000000ULL))return Recovery::RECONNECT_WIFI;
    if(!attempted)return Recovery::BIND_UDP;
    if(!bound && now-lastBind>=2000000ULL)return Recovery::BIND_UDP;
    // Repair a silent UDP socket first; this does NOT reset Wi-Fi/CSI filters.
    if(bound && silence>=2000000ULL && now-lastBind>=2000000ULL)return Recovery::BIND_UDP;
    return Recovery::NONE;
  }
};
inline bool txShouldStream(unsigned stations,bool bound){return stations>0 && bound;}
}
