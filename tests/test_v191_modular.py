import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
from build_v191_modular import resolve,SCHEMA,ROTARY
class RotaryBuildTest(unittest.TestCase):
    def test_schema_and_all_masks(self):
        self.assertEqual(SCHEMA["source"],"358dc065c6b635b07acb037a8ce42beeab40196e")
        for i in range(65536):
            mask=f"{i:016b}"
            allowed=not ((mask[2]=="1" and mask[1]=="0") or (mask[8]=="1" and mask[7]=="0") or (mask[14]=="1" and mask[7]=="0") or (mask[15]=="1" and (mask[7]=="0" or mask[8]=="0")))
            if not allowed:
                with self.assertRaises(ValueError):resolve(mask)
            else:
                selected,flags=resolve(mask)
                self.assertEqual(flags["DMR"],"y")
                self.assertEqual(flags["FM"],"y")
                for bit,option in zip(mask,SCHEMA["options"]):
                    for f in option["flags"]:self.assertEqual(flags[f],"y" if bit=="1" else "n")
                if mask.endswith("00"):self.assertEqual(resolve(mask[:14]),(selected,flags))
    def test_rotary_always_on(self):
        self.assertEqual(ROTARY["modes"],["channel","auto","talkgroup"])
        self.assertTrue(ROTARY["codeplug_group_fallback"])
        self.assertTrue(ROTARY["host_regression"])
        self.assertEqual(resolve("0"*14),resolve("0"*16))
        self.assertEqual(resolve("0"*14)[1]["FF_NEARBY"],"n")
        for mask in ("", "1"*15, "0"*17, "0"*13+"x"):
            with self.assertRaises(ValueError):resolve(mask)
if __name__=="__main__":unittest.main()
