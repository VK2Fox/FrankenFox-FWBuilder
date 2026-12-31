#!/usr/bin/env python3
"""Compile a Studio theme using the immutable extended-module native build recipe."""
import argparse, json, os, pathlib, runpy, shutil, subprocess, sys
from ff_display_theme import decode

RECIPE_SHA="689f5a0e3ea1b7f3aefaacfaa8b03ea194e37bc4"
def replace_once(text,old,new):
    if text.count(old)!=1:raise RuntimeError("Extended recipe marker changed: "+old)
    return text.replace(old,new,1)

def generated_recipe(text):
    text=replace_once(text,'    cmd = [str(tool),"make","BOARD=dm32",*[f"CONFIG_{k}={v}" for k,v in flags.items()]]',
        '    from ff_display_theme import apply_theme\n    apply_theme(tree,os.environ["FF_DISPLAY_CODE"])\n    cmd = [str(tool),"make","BOARD=dm32",*[f"CONFIG_{k}={v}" for k,v in flags.items()]]')
    text=replace_once(text,'"format":"frankenfox-modular-v2"','"format":"frankenfox-display-v1","display_code":os.environ["FF_DISPLAY_CODE"]')
    text=replace_once(text,'"version":"v2.1-eng-"+args.mask','"version":"v2.2-display-"+args.mask+"-"+os.environ["FF_DISPLAY_CODE"]')
    text=replace_once(text,'    info["version"]=manifest["version"]','    info["version"]=manifest["version"]\n    info["display_code"]=manifest["display_code"]')
    return text

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recipe",required=True,type=pathlib.Path);p.add_argument("--source",required=True,type=pathlib.Path)
    p.add_argument("--mask",required=True);p.add_argument("--display",required=True);p.add_argument("--out",required=True,type=pathlib.Path)
    p.add_argument("--validate-only",action="store_true")
    a=p.parse_args();theme=decode(a.display)
    root=a.recipe.resolve()
    if subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()!=RECIPE_SHA:
        raise RuntimeError("Unexpected extended build recipe")
    base=root/"tools/build_modular.py"
    recipe=runpy.run_path(str(base));recipe["resolve"](a.mask)
    if a.validate_only:return
    temp=root/"tools/build_display_generated.py";helper=root/"tools/ff_display_theme.py"
    if temp.exists() or helper.exists():raise RuntimeError("Unexpected recipe workspace files")
    temp.write_text(generated_recipe(base.read_text()))
    shutil.copy2(pathlib.Path(__file__).with_name("ff_display_theme.py"),helper)
    try:
        subprocess.run([sys.executable,str(temp),"--source",str(a.source.resolve()),"--mask",a.mask,"--out",str(a.out.resolve())],
                       env={**os.environ,"FF_DISPLAY_CODE":a.display},check=True)
        (a.out.resolve()/"display-theme.json").write_text(json.dumps({"code":a.display,"theme":theme,"layout_compiled":False},indent=2)+"\n")
    finally:
        temp.unlink(missing_ok=True);helper.unlink(missing_ok=True)
if __name__=="__main__":main()
