#include <assert.h>
#include <stdio.h>
#include "pager.h"
static uint32_t word(uint32_t d){
 uint32_t w=d<<11,r=w>>1;
 for(int i=30;i>=10;i--)if(r&(1u<<i))r^=0x769u<<(i-10);
 w|=r<<1;
 return w|__builtin_parity(w);
}
static ff_pager_t p;
static unsigned t,inv;
static void send32(uint32_t w){
 for(int j=31;j>=0;j--){
  int16_t v=(((w>>j)&1)^inv)?6000:-6000;
  do {pager_pcm(&p,&v,1);t+=p.baud;}while(t<8000);
  t-=8000;
 }
}
static void payload(const char *msg,unsigned width){
 unsigned d=0,b=0;
 for(;*msg;msg++)for(unsigned i=0;i<width;i++){
  d=d*2+(((*msg>>(i))&1));
  if(++b==20){send32(word(0x100000|d));d=b=0;}
 }
 if(b)send32(word(0x100000|(d<<(20-b))));
}
int main(void){
 unsigned rates[]={512,1200,2400};
 for(unsigned i=0;i<3;i++)for(inv=0;inv<2;inv++)for(unsigned start=0;start<8;start++){
  pager_reset(&p,rates[i],false);t=start*p.baud/8;
  for(int j=0;j<18;j++)send32(0xaaaaaaaa);
  send32(0x7cd215d8);send32(word(12345*4+3));payload("TEST VK2FOX",7);send32(0x7a89c197);send32(0x7a89c197);
  assert(p.count==1 && p.last.ric==98760 && p.last.fn==3 && !p.last.bad);
  assert(!strncmp(p.last.text,"TEST VK2FOX",11));
  send32(word(12345*4));send32(word(0x100001)^1u);send32(0x7a89c197);
  assert(p.last.bad && p.errors==1);
  pager_reset(&p,rates[i],true); t=0;
  send32(0xaaaaaaaa);send32(0x7cd215d8);send32(word(20));payload("12345",4);send32(0x7a89c197);send32(0x7a89c197);
  assert(!strcmp(p.last.text,"12345"));
 }
 /* Cross two batch boundaries, then terminate with idle. */
 pager_reset(&p,1200,false);
 for(unsigned i=0;i<32;i++)pager_bit(&p,(0x7cd215d8u>>(31-i))&1);
 for(unsigned i=0;i<40;i++){
  if(i && i%16==0)for(unsigned j=0;j<32;j++)pager_bit(&p,(0x7cd215d8u>>(31-j))&1);
  uint32_t w=i==0?word(7):i==39?0x7a89c197u:word(0x1fffff);
  for(unsigned j=0;j<32;j++)pager_bit(&p,(w>>(31-j))&1);
 }
 assert(p.count==1 && p.last.clipped && !p.last.bad && p.last.len==96 && !p.last.text[96]);
 puts("POCSAG synthetic PCM, polarity, timing, numeric, alpha and error tests passed");
}
