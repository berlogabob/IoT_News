import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CONTROLLER = load_module(
    "iot_digest_podcast", ROOT / "scripts" / "iot_digest_podcast.py"
)


class IotDigestControllerTests(unittest.TestCase):
    def test_stage_range(self):
        self.assertEqual(
            CONTROLLER.selected_stages("report", "tts"),
            ("report", "script", "tts"),
        )
        with self.assertRaises(ValueError):
            CONTROLLER.selected_stages("merge", "collect")

    def test_verify_stage_between_tts_and_merge(self):
        self.assertEqual(
            CONTROLLER.selected_stages("tts", "merge"),
            ("tts", "verify", "merge"),
        )
        paths = CONTROLLER.paths(Path("data/runs/2026-06-22/v1_qwen"))
        self.assertEqual(
            CONTROLLER.stage_outputs("verify", paths),
            [paths["verify_report"]],
        )

    def test_paths_are_versioned_under_run_dir(self):
        paths = CONTROLLER.paths(Path("data/runs/2026-06-22/v1_qwen"))
        self.assertEqual(
            paths["script"],
            Path("data/runs/2026-06-22/v1_qwen/editorial/episode_script.json"),
        )
        self.assertEqual(
            paths["episode"],
            Path("data/runs/2026-06-22/v1_qwen/audio/IoT Daily Digest, 2026-06-22, Episode 20260622.mp3"),
        )
        self.assertEqual(
            paths["legacy_episode"], Path("data/runs/2026-06-22/v1_qwen/audio/episode.mp3")
        )

    def test_date_parser_accepts_iso_date(self):
        self.assertEqual(CONTROLLER.covered_date("2026-06-22"), "2026-06-22")
        with self.assertRaises(ValueError):
            CONTROLLER.covered_date("bad-date")

    def test_verified_outputs_checks_files_and_manifest_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            paths = CONTROLLER.paths(run_dir)
            paths["ranked"].parent.mkdir(parents=True)
            paths["speech"].mkdir(parents=True)
            paths["ranked"].write_text("{}", encoding="utf-8")
            paths["report"].write_text("report", encoding="utf-8")
            audio = paths["speech"] / "000.wav"
            audio.write_bytes(b"wav")
            (paths["speech"] / "audio_manifest.json").write_text(
                json.dumps({"items": [{"path": str(audio)}]}), encoding="utf-8"
            )

            self.assertEqual(
                CONTROLLER.verified_outputs("report", paths),
                [str(paths["ranked"]), str(paths["report"])],
            )
            self.assertEqual(
                CONTROLLER.verified_outputs("tts", paths),
                [str(paths["speech"] / "audio_manifest.json"), str(audio)],
            )

    def test_script_outputs_accept_no_publishable_news(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = CONTROLLER.paths(Path(tmp))
            paths["content"].parent.mkdir(parents=True)
            paths["content"].write_text("{}", encoding="utf-8")
            paths["validation"].write_text(
                json.dumps({"valid": True, "publishable": False}), encoding="utf-8"
            )

            self.assertEqual(
                CONTROLLER.verified_outputs("script", paths),
                [str(paths["content"]), str(paths["validation"])],
            )
            self.assertFalse(CONTROLLER.publishable_script(paths))

    def test_verified_outputs_rejects_empty_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = CONTROLLER.paths(Path(tmp))
            paths["raw"].parent.mkdir(parents=True)
            paths["raw"].write_text("", encoding="utf-8")

            with self.assertRaises(ValueError):
                CONTROLLER.verified_outputs("collect", paths)

    def test_write_run_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = {"date": "2026-06-22", "stages": {"collect": {"status": "ok"}}}
            CONTROLLER.write_run_json(Path(tmp), state)

            self.assertEqual(
                json.loads((Path(tmp) / "run.json").read_text(encoding="utf-8")),
                state,
            )

    def test_snapshot_inputs_copies_config_and_records_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            snapshot = CONTROLLER.snapshot_inputs(Path(tmp))

            self.assertTrue((Path(tmp) / "config" / "characters.yaml").exists())
            self.assertTrue((Path(tmp) / "config" / "pipeline.yaml").exists())
            self.assertEqual(snapshot["tts_provider"], "qwen")
            self.assertIn("Qwen", snapshot["tts_model"])
            self.assertTrue(snapshot["llm_model"])

    def test_load_state_preserves_previous_stages_for_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            CONTROLLER.write_run_json(
                run_dir,
                {"stages": {"script": {"status": "complete"}, "tts": {"status": "failed"}}},
            )
            state = CONTROLLER.load_state(run_dir, {"stages": {}})

            self.assertEqual(state["stages"]["script"]["status"], "complete")
            self.assertEqual(state["stages"]["tts"]["status"], "failed")

    def test_completed_version_requires_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            CONTROLLER.write_run_json(
                run_dir, {"stages": {"merge": {"status": "complete"}}}
            )

            with self.assertRaises(ValueError):
                CONTROLLER.require_not_complete(run_dir, force=False)
            CONTROLLER.require_not_complete(run_dir, force=True)


if __name__ == "__main__":
    unittest.main()
