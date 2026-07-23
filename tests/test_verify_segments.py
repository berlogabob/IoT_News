import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


VERIFY = load_module("verify_segments", ROOT / "scripts" / "verify_segments.py")
GEN = load_module("podcast_generator", ROOT / "scripts" / "podcast_generator.py")
MERGE = load_module("merge_podcast_audio", ROOT / "scripts" / "merge_podcast_audio.py")


ITEMS = [
    {"path": "000.wav", "line_id": "l0", "speaker": "host_a", "text": "привет мир новости"},
    {"path": "001.wav", "line_id": "l1", "speaker": "host_b", "text": "интернет вещей сегодня"},
]


class VerifyLoopTests(unittest.TestCase):
    def test_bad_segment_regenerated_once_then_still_failing(self):
        # idx 0 always transcribes fine; idx 1 always garbage (regen doesn't fix it).
        def transcribe_batch(paths):
            return {p: ("привет мир новости" if p == "000.wav" else "xxxxx") for p in paths}

        calls = []

        def regenerate(indices):
            calls.append(list(indices))

        report = VERIFY.verify(ITEMS, transcribe_batch, regenerate, min_overlap=0.6, max_rounds=1)

        self.assertEqual(calls, [[1]])  # exactly one regen round, only the bad index
        self.assertEqual(report["failed_after_max"], [1])
        self.assertFalse(report["ok"])
        self.assertEqual(report["segments"][0]["status"], "ok")
        self.assertEqual(report["segments"][1]["status"], "failed")

    def test_regeneration_can_fix_segment(self):
        fixed = {"done": False}

        def transcribe_batch(paths):
            out = {}
            for p in paths:
                if p == "000.wav":
                    out[p] = "привет мир новости"
                else:
                    out[p] = "интернет вещей сегодня" if fixed["done"] else "xxxxx"
            return out

        def regenerate(indices):
            fixed["done"] = True

        report = VERIFY.verify(ITEMS, transcribe_batch, regenerate, min_overlap=0.6, max_rounds=2)
        self.assertTrue(report["ok"])
        self.assertEqual(report["failed_after_max"], [])
        self.assertEqual(report["segments"][1]["rounds"], 1)


class ParseOnlyTests(unittest.TestCase):
    def test_parses_comma_list(self):
        self.assertEqual(GEN.parse_only("7,12"), {7, 12})
        self.assertIsNone(GEN.parse_only(None))
        self.assertIsNone(GEN.parse_only(""))
        with self.assertRaises(ValueError):
            GEN.parse_only("7,x")


class MixCmdTests(unittest.TestCase):
    def test_duck_uses_sidechaincompress(self):
        cmd = MERGE.build_mix_cmd(
            Path("s.mp3"), Path("m.mp3"), Path("out.mp3"),
            music_db=-20, duck=True, fade=2, duration=60.0,
        )
        self.assertTrue(any("sidechaincompress" in a for a in cmd))

    def test_no_duck_plain_mix(self):
        cmd = MERGE.build_mix_cmd(
            Path("s.mp3"), Path("m.mp3"), Path("out.mp3"),
            music_db=-20, duck=False, fade=2, duration=60.0,
        )
        self.assertFalse(any("sidechaincompress" in a for a in cmd))
        self.assertTrue(any("amix" in a for a in cmd))


if __name__ == "__main__":
    unittest.main()
