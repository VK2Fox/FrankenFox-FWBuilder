import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("builder", pathlib.Path(__file__).resolve().parents[1] / "tools/build_modular.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

class Masks(unittest.TestCase):
    def test_all_masks(self):
        n = len(builder.SCHEMA["options"])
        for i in range(2**n):
            mask = format(i, f"0{n}b")
            selected_ids = {o["id"] for o, bit in zip(builder.SCHEMA["options"], mask) if bit == "1"}
            invalid = any(o["id"] in selected_ids and not set(o.get("requires", [])).issubset(selected_ids) for o in builder.SCHEMA["options"])
            if invalid:
                with self.assertRaises(ValueError):
                    builder.resolve(mask)
            else:
                selected, flags = builder.resolve(mask)
                self.assertEqual(flags["FM"], "y")
                self.assertEqual(flags["DMR"], "y")
                for option, bit in zip(builder.SCHEMA["options"], mask):
                    self.assertEqual(option["id"] in selected, bit == "1")
                    for flag in option["flags"]:
                        self.assertEqual(flags[flag], "y" if bit == "1" else "n")
    def test_reject_invalid(self):
        for mask in ("", "0"*17, "1;"+"0"*14, "0"*15):
            with self.assertRaises(ValueError):
                builder.resolve(mask)
if __name__ == "__main__":
    unittest.main()
