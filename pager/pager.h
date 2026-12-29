/* Receive-only DM32 bench decoder. Called on the radio task, never from IRQ. */
#include "pocsag.h"
#include <string.h>
typedef struct {
 uint32_t ric;
 uint8_t fn, len;
 bool bad, clipped;
 char text[97];
} ff_page_t;
typedef struct {
 ff_pocsag stream[2];
 ff_page_t draft, last;
 unsigned phase, baud, bits, value, count, errors, samples;
 int sum, polarity;
 bool active, numeric, high;
} ff_pager_t;
static void pager_reset(ff_pager_t *p,unsigned baud,bool numeric)
{
 memset(p,0,sizeof *p);
 p->baud=baud; p->numeric=numeric; p->polarity=-1;
 ff_pocsag_init(&p->stream[0],false);
 ff_pocsag_init(&p->stream[1],true);
}
static void pager_finish(ff_pager_t *p,bool bad)
{
 if (!p->active) return;
 p->draft.bad=bad;
 p->last=p->draft; p->count++;
 p->active=false;
}
static void pager_bit(ff_pager_t *p,bool bit)
{
 for(int k=0;k<2;k++){
  if(p->polarity>=0 && p->polarity!=k)continue;
  ff_pocsag_event e=ff_pocsag_bit(&p->stream[k],bit);
  if(e.kind==FF_POCSAG_SYNC)p->polarity=k;
  if(e.kind==FF_POCSAG_BAD){
   p->errors++; pager_finish(p,true);
   if(!p->stream[k].locked){
    p->polarity=-1; ff_pocsag_init(&p->stream[1-k],k==0);
   }
   return;
  }
  if(e.kind==FF_POCSAG_IDLE || e.kind==FF_POCSAG_ADDRESS) pager_finish(p,false);
  if(e.kind==FF_POCSAG_ADDRESS){
   memset(&p->draft,0,sizeof p->draft);
   p->active=true; p->bits=p->value=0;
   p->draft.ric=e.ric; p->draft.fn=e.function;
  }
  if(e.kind!=FF_POCSAG_PAYLOAD || !p->active)continue;
  for(int i=19;i>=0;i--){
   p->value|=((e.payload>>i)&1u)<<p->bits;
   if(++p->bits==(p->numeric?4u:7u)){
    char c=p->numeric?"0123456789*U -)("[p->value]:
       (p->value>=32 && p->value<=126?(char)p->value:' ');
    if(p->draft.len<sizeof p->draft.text-1)p->draft.text[p->draft.len++]=c;
    else p->draft.clipped=true;
    p->bits=p->value=0;
   }
  }
 }
}
static void pager_pcm(ff_pager_t *p,const int16_t *buf,unsigned n)
{
 for(unsigned i=0;i<n;i++){
  int x=buf[i];
  bool high=x>48?true:x< -48?false:p->high;
  if(high!=p->high){
   /* Pull the symbol boundary towards the observed zero crossing. */
   if(p->phase<4000u)p->phase-=p->phase/3;
   else p->phase+=(8000u-p->phase)/3;
   p->high=high;
  }
  p->sum+=x; p->samples++; p->phase+=p->baud;
  if(p->phase>=8000u){
   p->phase-=8000u; pager_bit(p,p->sum>0); p->sum=0;
  }
 }
}
