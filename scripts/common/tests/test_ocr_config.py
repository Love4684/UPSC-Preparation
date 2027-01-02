import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ocr_config as cfg  # noqa: E402


class OcrConfig(unittest.TestCase):
    def test_env_override_must_exist(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "tesseract"
            exe.write_text("", encoding="utf-8")
            with mock.patch.dict(os.environ, {"TESSERACT": str(exe)}):
                self.assertEqual(cfg.tesseract_cmd(), str(exe))
            with mock.patch.dict(os.environ, {"TESSERACT": str(Path(d) / "nope")}):
                with self.assertRaises(cfg.ConfigError):
                    cfg.tesseract_cmd()

    def test_path_lookup_then_clear_error(self):
        env = {k: v for k, v in os.environ.items() if k not in ("TESSERACT", "ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")}
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("shutil.which", return_value="/usr/bin/tesseract"):
            self.assertEqual(cfg.tesseract_cmd(), "/usr/bin/tesseract")
        with mock.patch.dict(os.environ, env, clear=True), mock.patch("shutil.which", return_value=None):
            with self.assertRaises(cfg.ConfigError) as cm:
                cfg.tesseract_cmd()
            self.assertIn("TESSERACT", str(cm.exception))

    def test_tessdata_optional_and_validated(self):
        env = {k: v for k, v in os.environ.items() if k != "TESSDATA_PREFIX"}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(cfg.tessdata_args(), [])
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"TESSDATA_PREFIX": d}):
            self.assertEqual(cfg.tessdata_args(), ["--tessdata-dir", d])
        with mock.patch.dict(os.environ, {"TESSDATA_PREFIX": "/definitely/not/here"}):
            with self.assertRaises(cfg.ConfigError):
                cfg.tessdata_args()

    def test_work_dirs_default_inside_repository_and_are_overridable(self):
        env = {k: v for k, v in os.environ.items() if k not in ("PYQ_WORK", "PYQ_CACHE")}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(cfg.work_dir(), cfg.REPO_ROOT / ".pyq_work")
            self.assertEqual(cfg.cache_dir(), cfg.REPO_ROOT / ".pyq_work" / "ocr_cache")
        with mock.patch.dict(os.environ, {"PYQ_WORK": "/tmp/w"}):
            self.assertEqual(cfg.work_dir(), Path("/tmp/w"))
            self.assertEqual(cfg.cache_dir(), Path("/tmp/w") / "ocr_cache")


if __name__ == "__main__":
    unittest.main()
