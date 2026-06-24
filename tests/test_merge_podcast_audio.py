import importlib.util
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MERGE = load_module("merge_podcast_audio", ROOT / "scripts" / "merge_podcast_audio.py")


class MergePodcastAudioTests(unittest.TestCase):
    def test_merge_uses_absolute_temp_concat_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            input_dir = directory / "input"
            output = directory / "nested" / "episode.mp3"
            input_dir.mkdir()
            for index in range(2):
                with wave.open(str(input_dir / f"{index:03d}.wav"), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(8000)
                    frames = b"".join(
                        struct.pack("<h", int(8000 * math.sin(i / 12)))
                        for i in range(800)
                    )
                    audio.writeframes(frames)

            result = MERGE.merge_podcast_segments(input_dir, output)

            self.assertEqual(result, output)
            self.assertGreater(output.stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
