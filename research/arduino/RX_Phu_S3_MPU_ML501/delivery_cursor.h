#pragma once
#include <stdint.h>
#include <string.h>
namespace tele {
// ACK ranges avoid losing acknowledgements more than 64 sequence positions away.
// Fixed RAM. A full range table is reported; the SD replay can retry that ACK.
class DeliveryCursor {
 struct Range{uint32_t first,last;};Range range[24]{};unsigned n=0;uint32_t at=0;
public:
 void reset(uint32_t cursor){at=cursor;n=0;}
 uint32_t cursor()const{return at;}
 bool contains(uint32_t seq)const{
  if(int32_t(seq-at)<=0)return true;
  for(unsigned i=0;i<n;++i)if(uint32_t(seq-at)>=uint32_t(range[i].first-at) && uint32_t(seq-at)<=uint32_t(range[i].last-at))return true;
  return false;
 }
 bool mark(uint32_t seq){
  if(contains(seq))return true;
  if(seq==at+1){at=seq;while(n && range[0].first==at+1){at=range[0].last;--n;memmove(range,range+1,n*sizeof(Range));}return true;}
  Range r{seq,seq};unsigned i=0;
  while(i<n && uint32_t(range[i].last-at)+1<uint32_t(r.first-at))++i;
  unsigned begin=i;
  while(i<n && uint32_t(range[i].first-at)<=uint32_t(r.last-at)+1){
   if(uint32_t(range[i].first-at)<uint32_t(r.first-at))r.first=range[i].first;
   if(uint32_t(range[i].last-at)>uint32_t(r.last-at))r.last=range[i].last;
   ++i;
  }
  unsigned removed=i-begin;if(!removed && n==24)return false;
  memmove(range+begin+1,range+i,(n-i)*sizeof(Range));range[begin]=r;n=n-removed+1;
  while(n && range[0].first==at+1){at=range[0].last;--n;memmove(range,range+1,n*sizeof(Range));}
  return true;
 }
};
}
