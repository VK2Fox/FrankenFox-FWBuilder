#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <string.h>
typedef struct {char label[32],value[24];} ui_item_t;
typedef struct {char *s;size_t n;} sbuf_t;
#define SF_LIST 1
#define SF_FIELD 8
typedef struct {
 const char *name;unsigned flags;
 const char *(*title)(void),*(*body)(void);
 uint16_t (*count)(void);
 void (*item)(uint16_t,ui_item_t *);
 void (*select)(uint16_t,bool);
 void (*enter)(void),(*leave)(void);
} ui_scr_def_t;
static void ui_dirty(void){}
static void sb_init(sbuf_t *b,char *s,size_t n){b->s=s;b->n=n;*s=0;}
static void sb_u32(sbuf_t *b,unsigned v,int width){snprintf(b->s,b->n,"%*u",width,v);}
static void sb_str(sbuf_t *b,const char *s){snprintf(b->s,b->n,"%s",s);}
static void str_copy(char *dst,size_t n,const char *src){snprintf(dst,n,"%s",src);}
#include "ui.inc"
int main(void){
 pg_screen.enter();
 assert(!strcmp(pg_body(),"No FM audio"));
 for(int k=0;k<6;k++){
  pg_select(11,false);
  assert(!strcmp(pg_body(),"Test passed"));
  ui_item_t item={0};
  pg_item(5,&item);
  assert(!strncmp(item.label,k<3?"TEST VK2FOX":"12345",k<3?11:5));
  pg_select(11,false);
  assert(!pg_test && !pg.count);
  pg_select(0,false);
  if(k==2)pg_select(1,false);
 }
 int16_t samples[256]={0};
 for(unsigned i=1;i<=300;i++){
  ff_pager_feed(samples,256);ff_pager_tick(i*32);
  assert(pg_audio && pg.samples==i*256);
 }
 ff_pager_tick(10000);assert(!pg_audio);
 for(int i=0;i<5;i++)ff_pager_feed(samples,256);
 ff_pager_tick(10032);assert(!pg_audio && pg_in==pg_out);
 pg_screen.leave();assert(!pg_enabled);
 puts("POCSAG display and audio queue tests passed");
}
