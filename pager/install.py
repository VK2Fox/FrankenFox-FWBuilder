import pathlib,shutil,subprocess,sys
root,source=map(pathlib.Path,sys.argv[1:])
here=pathlib.Path(__file__).resolve().parent
ui=root/'core/ui'
for p in ('pager.h','ui.inc'):
 shutil.copy2(here/p,ui/p)
for p in ('pocsag.c','pocsag.h'):
 shutil.copy2(source/'firmware/signals'/p,ui/('pocsag_impl.inc' if p.endswith('.c') else p))
def patch(path,anchor,replacement):
 p=root/path
 s=p.read_text()
 if s.count(anchor)!=1: raise ValueError((path,anchor,s.count(anchor)))
 p.write_text(s.replace(anchor,replacement))
patch('core/ui/ui_nav.h','SCR_FF_TG, SCR_COUNT','SCR_FF_TG, SCR_FF_PAGER, SCR_COUNT')
def menu(a,b):patch('core/ui/ui_menus.c',a,b)
menu('static uint16_t tools_count(void)', '#include "ui.inc"\nstatic uint16_t original_tools_count(void)')
menu('static const char *tools_hint(void)','static uint16_t tools_count(void){return original_tools_count()+1u;}\nstatic const char *tools_hint(void)')
for symbol,args,action in [('tools_item','uint16_t row, ui_item_t *it','str_copy(it->label,sizeof it->label,"POCSAG RX");item_num(it,(uint16_t)(row+1u));'),('tools_select','uint16_t row, bool hold','ui_push(SCR_FF_PAGER,0);')]:
 a='static void '+symbol+'('+args+')\n{'
 menu(a,a+'\n if(row==original_tools_count()){'+action+'return;}')
menu('[SCR_FF_TG] = &ff_tg_screen,','[SCR_FF_PAGER] = &pg_screen, [SCR_FF_TG] = &ff_tg_screen,')
patch('core/ui/ui_app.c','\tui_svc_poll();','\tui_svc_poll();\n extern void ff_pager_tick(uint32_t); ff_pager_tick(now_ms);')
fm='platform/hrc7000/fm_rx_audio.c'
patch(fm,'static uint32_t acknowledged_drops;', '''static uint32_t acknowledged_drops;
extern void ff_pager_feed(const int16_t *,uint16_t);
static uint32_t pg_drops;''')
patch(fm,'head = tail = 0;', 'head = tail = 0; pg_drops=dropped; ff_pager_feed(NULL,0);')
patch(fm,'tail = (uint16_t)(t + n);','''tail = (uint16_t)(t + n);
 if(pg_drops!=dropped){ pg_drops=dropped; ff_pager_feed(NULL,0); }
 else if(n)ff_pager_feed(buf,n);''')
subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-I'+str(ui),str(here/'test.c'),str(source/'firmware/signals/pocsag.c'),'-o',str(root/'build/pcmTest')],check=True)
subprocess.run([str(root/'build/pcmTest')],check=True)
subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-I'+str(ui),str(here/'screen_test.c'),'-o',str(root/'build/pagerScreenTest')],check=True)
subprocess.run([str(root/'build/pagerScreenTest')],check=True)
