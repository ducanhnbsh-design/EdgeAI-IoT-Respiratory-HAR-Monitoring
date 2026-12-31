#pragma once
#include <IPAddress.h>
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <cerrno>
#include <fcntl.h>
#ifdef ARDUINO
#include <lwip/sockets.h>
#include <unistd.h>
#else
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <unistd.h>
#endif

// One owner task only. Fixed application buffers: no per-packet malloc/new.
// lwIP itself still allocates internal packet/socket resources.
class FixedUdp {
  int fd=-1,errorCode=0;
  uint8_t received[256]{},transmit[256]{};
  size_t receivedSize=0,readOffset=0,transmitSize=0;
  sockaddr_in peer{},destination{};
  bool packetOpen=false;
  uint32_t receiveErrors=0,sendErrors=0;
  static sockaddr_in address(const IPAddress &ip,uint16_t port){
    sockaddr_in a{};a.sin_family=AF_INET;a.sin_port=htons(port);
    uint32_t v=(uint32_t(ip[0])<<24)|(uint32_t(ip[1])<<16)|(uint32_t(ip[2])<<8)|ip[3];
    a.sin_addr.s_addr=htonl(v);return a;
  }
public:
  FixedUdp()=default;
  FixedUdp(const FixedUdp&)=delete;
  FixedUdp& operator=(const FixedUdp&)=delete;
  ~FixedUdp(){stop();}
  void stop(){if(fd>=0)::close(fd);fd=-1;receivedSize=readOffset=transmitSize=0;packetOpen=false;}
  int begin(uint16_t port){
    stop();fd=::socket(AF_INET,SOCK_DGRAM,IPPROTO_UDP);
    if(fd<0){errorCode=errno;return 0;}
    int one=1;::setsockopt(fd,SOL_SOCKET,SO_REUSEADDR,&one,sizeof(one));
    auto local=address(IPAddress(0,0,0,0),port);
    if(::bind(fd,reinterpret_cast<const sockaddr*>(&local),sizeof(local))<0 ||
        ::fcntl(fd,F_SETFL,O_NONBLOCK)<0){errorCode=errno;stop();return 0;}
    errorCode=0;return 1;
  }
  int parsePacket(){
    if(fd<0 || readOffset<receivedSize)return 0;
    receivedSize=readOffset=0;socklen_t size=sizeof(peer);
    int n=::recvfrom(fd,received,sizeof(received),MSG_DONTWAIT,reinterpret_cast<sockaddr*>(&peer),&size);
    if(n<0){if(errno!=EAGAIN && errno!=EWOULDBLOCK){errorCode=errno;++receiveErrors;}return 0;}
    receivedSize=static_cast<size_t>(n);return n;
  }
  int available()const{return static_cast<int>(receivedSize-readOffset);}
  int read(uint8_t *out,size_t size){
    size_t n=size<receivedSize-readOffset?size:receivedSize-readOffset;
    if(n)std::memcpy(out,received+readOffset,n);readOffset+=n;return static_cast<int>(n);
  }
  int read(char *out,size_t size){return read(reinterpret_cast<uint8_t*>(out),size);}
  int read(){return available()?received[readOffset++]:-1;}
  IPAddress remoteIP()const{
    uint32_t v=ntohl(peer.sin_addr.s_addr);return IPAddress(v>>24,(v>>16)&255,(v>>8)&255,v&255);
  }
  uint16_t remotePort()const{return ntohs(peer.sin_port);}
  int beginPacket(const IPAddress &ip,uint16_t port){
    packetOpen=fd>=0;transmitSize=0;destination=address(ip,port);return packetOpen?1:0;
  }
  size_t write(const uint8_t *data,size_t size){
    if(!packetOpen || size>sizeof(transmit)-transmitSize){packetOpen=false;errorCode=EMSGSIZE;return 0;}
    std::memcpy(transmit+transmitSize,data,size);transmitSize+=size;return size;
  }
  int endPacket(){
    if(!packetOpen)return 0;packetOpen=false;
    int n=::sendto(fd,transmit,transmitSize,MSG_DONTWAIT,reinterpret_cast<const sockaddr*>(&destination),sizeof(destination));
    if(n!=static_cast<int>(transmitSize)){errorCode=n<0?errno:EIO;++sendErrors;return 0;}
    return 1;
  }
  int lastError()const{return errorCode;}
  uint32_t rxErrors()const{return receiveErrors;}
  uint32_t txErrors()const{return sendErrors;}
};
