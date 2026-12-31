"""Apply a validated design palette to the prepared FrankenFox dark UI only."""
import json
import pathlib
import re

KEYS=("bg","fg","accent","dim","card","line")
def contrast(a,b):
    def lum(c):
        rgb=[int(c[i:i+2],16)/255 for i in (0,2,4)]
        l=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in rgb]
        return .2126*l[0]+.7152*l[1]+.0722*l[2]
    x,y=lum(a),lum(b)
    return (max(x,y)+.05)/(min(x,y)+.05)

def decode(code):
    if not isinstance(code,str) or not re.fullmatch("[a-f0-9]{36}[01]",code):
        raise ValueError("Invalid display theme ID")
    t={k:code[i*6:i*6+6] for i,k in enumerate(KEYS)}
    for surface in ("bg","card"):
        for color,limit in (("fg",4.5),("accent",3),("dim",3)):
            if contrast(t[color],t[surface])<limit:raise ValueError("Insufficient theme contrast")
    t["rounded"]=code[-1]=="1"
    return t

def rgb(hexcode):
    return "RGB565("+",".join(str(int(hexcode[i:i+2],16)) for i in (0,2,4))+")"

def patch(text,code):
    t=decode(code)
    def replace(old,new,expected=1):
        nonlocal text
        if text.count(old)!=expected:raise RuntimeError("Prepared display marker mismatch: "+old)
        text=text.replace(old,new)
    for key,old in (("bg","RGB565(9, 15, 25)"),("fg","RGB565(232, 241, 250)"),("dim","RGB565(161, 181, 201)")):
        replace("ui_col."+key+" = "+old+";","ui_col."+key+" = "+rgb(t[key])+";")
    replace("[UI_ACCENT_DEFAULT] = RGB565(85, 216, 220),","[UI_ACCENT_DEFAULT] = "+rgb(t["accent"])+",")
    replace("ui_col.line = ui_theme == UI_THEME_DARK ? RGB565(43,60,80) : RGB565(72,72,72);","ui_col.line = ui_theme == UI_THEME_DARK ? "+rgb(t["line"])+" : RGB565(72,72,72);")
    # Three explicitly branded native surfaces plus the dark hint palette.
    replace("RGB565(19,30,45)",rgb(t["card"]),4)
    if not t["rounded"]:
        old=""" gfx_fill(x+3,y,w-6,h,c);
 gfx_fill(x+1,y+2,w-2,h-4,c);
 gfx_fill(x,y+4,w,h-8,c);"""
        replace(old," gfx_fill(x,y,w,h,c);")
    return text

def apply_theme(tree,code):
    path=pathlib.Path(tree)/"core/ui/ui_screens.c"
    path.write_text(patch(path.read_text(),code))
    print("Applied contrast-checked Display Studio native palette",code,flush=True)
