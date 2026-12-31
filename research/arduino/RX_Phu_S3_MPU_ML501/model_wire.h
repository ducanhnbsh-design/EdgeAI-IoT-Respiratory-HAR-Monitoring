#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdio.h>
// Characteristic READ them vao service cu; khong sua packet 48 byte/CRC.
namespace mlwire {
constexpr char UUID[]="29150c14-4608-4d2e-95bd-ff29a7346901";
constexpr size_t WIRE_LENGTH=37,WIRE_SIZE=38;
inline bool hexId(const char *id){
  if(!id)return false;
  for(int i=0;i<16;++i)if(!((id[i]>='0'&&id[i]<='9')||(id[i]>='a'&&id[i]<='f')))return false;
  return id[16]==0;
}
inline bool format(char *out,size_t capacity,const char *rr,const char *har){
  if(capacity<WIRE_SIZE||!hexId(rr)||!hexId(har))return false;
  return snprintf(out,capacity,"ML1:%s:%s",rr,har)==WIRE_LENGTH;
}
struct Identity {
  char rr[17]{},har[17]{};uint32_t session=0;bool known=false,bound=false;
  void clear(){*this=Identity{};}
  bool parse(const char *text,size_t length){
    clear();
    if(!text||length!=WIRE_LENGTH||memcmp(text,"ML1:",4)||text[20]!=':')return false;
    memcpy(rr,text+4,16);memcpy(har,text+21,16);
    known=hexId(rr)&&hexId(har);if(!known)clear();return known;
  }
  void bind(uint32_t liveSession){
    if(!known)return;
    if(!bound){session=liveSession;bound=true;}
    else if(session!=liveSession)clear(); // Khong gan metadata phien truoc cho phien moi.
  }
};
}
