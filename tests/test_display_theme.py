import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from ff_display_theme import decode,patch
from build_display import generated_recipe

AMBER="19120bfff1d7ffc15cd4bc9938271a8e63381"
FLAT="050505ffffffffdb53cccccc2222227373730"
FIXTURE="""ui_col.bg = RGB565(9, 15, 25);
ui_col.fg = RGB565(232, 241, 250);
ui_col.dim = RGB565(161, 181, 201);
[UI_ACCENT_DEFAULT] = RGB565(85, 216, 220),
ui_col.line = ui_theme == UI_THEME_DARK ? RGB565(43,60,80) : RGB565(72,72,72);
ui_col.hint_bg = ui_theme == UI_THEME_DARK ? RGB565(19,30,45) : RGB565(32,32,32);
vk_card(0,0,200,30,RGB565(19,30,45));
vk_card(0,0,200,30,RGB565(19,30,45));
vk_card(0,0,200,30,RGB565(19,30,45));
 gfx_fill(x+3,y,w-6,h,c);
 gfx_fill(x+1,y+2,w-2,h-4,c);
 gfx_fill(x,y+4,w,h-8,c);
"""
class DisplayTheme(unittest.TestCase):
    def test_decode(self):
        self.assertEqual(decode(AMBER)["accent"],"ffc15c")
        self.assertFalse(decode(FLAT)["rounded"])
        for v in ("0"*37,AMBER[:-1]+"g",AMBER+"1","ABCDEF"*6+"1"):
            with self.assertRaises(ValueError):decode(v)
    def test_patch(self):
        themed=patch(FIXTURE,AMBER)
        self.assertIn("ui_col.bg = RGB565(25,18,11);",themed)
        self.assertEqual(themed.count("RGB565(56,39,26)"),4)
        self.assertIn("RGB565(72,72,72)",themed)
        flat=patch(FIXTURE,FLAT)
        self.assertIn("gfx_fill(x,y,w,h,c);",flat)
        with self.assertRaises(RuntimeError):patch(FIXTURE.replace("RGB565(9, 15, 25)","0"),AMBER)
    def test_recipe_anchors(self):
        source='    cmd = [str(tool),"make","BOARD=dm32",*[f"CONFIG_{k}={v}" for k,v in flags.items()]]\n"format":"frankenfox-modular-v2"\n"version":"v2.1-eng-"+args.mask\n    info["version"]=manifest["version"]'
        out=generated_recipe(source)
        self.assertIn("apply_theme(tree",out);self.assertIn("frankenfox-display-v1",out);self.assertIn('info["display_code"]',out)
        with self.assertRaises(RuntimeError):generated_recipe("wrong source")
if __name__=="__main__":unittest.main()
