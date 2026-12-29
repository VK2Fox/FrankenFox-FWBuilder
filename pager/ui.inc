#include "pager.h"
#include "pocsag_impl.inc"
/* One producer (FM read task), one consumer (UI tick), single-core DM32.
   Publish only completed chunks. A discontinuity invalidates queued audio. */
static volatile uint16_t pg_in, pg_out;
static volatile uint32_t pg_gap;
static volatile bool pg_enabled;
static int8_t pg_ring[1024];
static ff_pager_t pg;
static unsigned pg_rate, pg_seen, pg_last, pg_redraw;
static bool pg_num, pg_audio, pg_test;
static const unsigned pg_rates[]={1200,512,2400};
#define PG_BARRIER() __asm__ volatile ("" ::: "memory")
void ff_pager_feed(const int16_t *buf,uint16_t n);
void ff_pager_feed(const int16_t *buf,uint16_t n)
{
 if(!pg_enabled)return;
 uint16_t pos=pg_in;
 if(!buf || (unsigned)(uint16_t)(pos-pg_out)+n>1024u){pg_gap++;return;}
 for(unsigned j=0;j<n;j++){
  int sample=buf[j]/32;
  pg_ring[pos++ & 1023u]=(int8_t)(sample>127?127:sample< -127?-127:sample);
 }
 PG_BARRIER();pg_in=pos;
}
static void pg_clear(void)
{
 pg_test=false; pg_out=pg_in; pg_seen=pg_gap; pg_audio=false;
 pager_reset(&pg,pg_rates[pg_rate],pg_num);
}
static void pg_open(void){pg_clear();pg_enabled=true;}
static void pg_close(void){pg_enabled=false;pg_clear();}
void ff_pager_tick(uint32_t ms);
void ff_pager_tick(uint32_t ms)
{
 if(!pg_enabled)return;
 if(pg_test)return;
 if(pg_seen!=pg_gap || (pg_audio && ms-pg_last>300u)){
  pg_seen=pg_gap;pg_out=pg_in;pg_audio=false;
  pager_finish(&pg,true);
  ff_pocsag_init(&pg.stream[0],false);ff_pocsag_init(&pg.stream[1],true);
  pg.polarity=-1;pg.phase=0;pg.sum=0;pg.high=false;
 }
 uint16_t end=pg_in, pos=pg_out;
 PG_BARRIER();
 if(pos!=end){pg_audio=true;pg_last=ms;}
 while(pos!=end){
  int16_t v=(int16_t)(pg_ring[pos++ & 1023u]*32);
  pager_pcm(&pg,&v,1);
 }
 PG_BARRIER();pg_out=pos;
 if(ms-pg_redraw>=250u){pg_redraw=ms;ui_dirty();}
}
static const char *pg_title(void){return "POCSAG RX";}
static const char *pg_body(void){
 if(pg_test)return pg.count==1 && pg.last.ric==98760 && pg.last.fn==3 && !pg.last.bad &&
    !memcmp(pg.last.text,pg_num?"12345":"TEST VK2FOX",pg_num?5:11)?"Test passed":"Test failed";
 if(!pg_audio)return "No FM audio";
 if(pg.active)return "Receiving";
 return pg.polarity<0?"Seeking sync":"Synchronised";
}
static uint16_t pg_count(void){return 13;}
static void pg_item(uint16_t i,ui_item_t *it)
{
 sbuf_t b;sb_init(&b,it->value,sizeof it->value);
 const char *label="";
 switch(i){
 case 0:label="Baud";sb_u32(&b,pg.baud,1);break;
 case 1:label="Format";sb_str(&b,pg_num?"Numeric":"Alpha");break;
 case 2:label="RIC";if(pg.count)sb_u32(&b,pg.last.ric,1);break;
 case 3:label="Function";if(pg.count)sb_u32(&b,pg.last.fn,1);break;
 case 4:label=pg.last.bad?"Incomplete":pg.last.clipped?"Truncated":"Pages";sb_u32(&b,pg.count,1);break;
 case 11:label=pg_test?"Resume RX":"Self-test";break;
 case 12:label="Clear / reset";break;
 default:
  if(i<5 || i>10)return;
  if(i==5 && !pg.last.len)label=pg.count?"No text":"Waiting for page";
  else{
   unsigned off=(i-5u)*16u;
   unsigned n=pg.last.len>off?pg.last.len-off:0;
   if(n>16)n=16;
   if(n>=sizeof it->label)n=sizeof it->label-1;
   memcpy(it->label,pg.last.text+off,n);it->label[n]=0;return;
  }
 }
 str_copy(it->label,sizeof it->label,label);
}
/* Local PCM only. No audio output, RF or storage access. */
static void pg_selftest(void)
{
 static const uint32_t alpha[]={0x06073cb0,0x95a393fc,0xca826d23,0xba533766,0x9f2342ab};
 static const uint32_t numeric[]={0x06073cb0,0xc261572c};
 unsigned words=pg_num?2u:5u,clock=0;
 pg_clear();pg_test=true;
 for(unsigned k=0;k<words+5u;k++){
  uint32_t w=k<2?0xaaaaaaaau:k==2?0x7cd215d8u:
   k<words+3u?(pg_num?numeric:alpha)[k-3u]:0x7a89c197u;
  for(int j=31;j>=0;j--){
   int16_t v=((w>>j)&1u)?6000:-6000;
   do{pager_pcm(&pg,&v,1);clock+=pg.baud;}while(clock<8000u);
   clock-=8000u;
  }
 }
}
static void pg_select(uint16_t i,bool hold)
{
 (void)hold;
 if(i==0)pg_rate=(pg_rate+1)%3;
 else if(i==1)pg_num=!pg_num;
 else if(i==11 && !pg_test){pg_selftest();ui_dirty();return;}
 else if(i!=11 && i!=12)return;
 pg_clear();ui_dirty();
}
static const ui_scr_def_t pg_screen={
 .name="ff-pocsag",.flags=SF_LIST|SF_FIELD,.title=pg_title,.body=pg_body,
 .count=pg_count,.item=pg_item,.select=pg_select,.enter=pg_open,.leave=pg_close
};
