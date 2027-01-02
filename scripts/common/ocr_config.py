"""Portable configuration for the OCR tools (no personal or machine-specific paths).

Environment variables (all optional):
  TESSERACT        full path of the tesseract executable (otherwise PATH, then the usual install folders)
  TESSDATA_PREFIX  folder with *.traineddata (otherwise Tesseract's own default is used; Hindi needs hin.traineddata there)
  PYQ_WORK         working folder for OCR caches and page renders (default: <repo>/.pyq_work, which is git-ignored)
  PYQ_CACHE        OCR line cache (default: <PYQ_WORK>/ocr_cache)
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    """A required external tool or setting is missing or invalid."""


def _candidates() -> list[Path]:
    out = []
    for var, sub in (("ProgramFiles", "Tesseract-OCR"), ("ProgramFiles(x86)", "Tesseract-OCR"), ("LOCALAPPDATA", "Programs/Tesseract-OCR")):
        base = os.environ.get(var)
        if base:
            out.append(Path(base) / sub / "tesseract.exe")
    return out


def tesseract_cmd() -> str:
    """Return the tesseract executable or raise ConfigError with instructions."""
    env = os.environ.get("TESSERACT")
    if env:
        if not Path(env).is_file():
            raise ConfigError(f"TESSERACT is set to {env!r} but that file does not exist")
        return env
    found = shutil.which("tesseract")
    if found:
        return found
    for c in _candidates():
        if c.is_file():
            return str(c)
    raise ConfigError("Tesseract not found. Install Tesseract 5, add it to PATH, or set the TESSERACT environment variable to the executable.")


def tessdata_args() -> list[str]:
    """['--tessdata-dir', DIR] when TESSDATA_PREFIX is set and valid, otherwise []."""
    d = os.environ.get("TESSDATA_PREFIX")
    if not d:
        return []
    if not Path(d).is_dir():
        raise ConfigError(f"TESSDATA_PREFIX is set to {d!r} but that folder does not exist")
    return ["--tessdata-dir", d]


def work_dir() -> Path:
    return Path(os.environ.get("PYQ_WORK") or REPO_ROOT / ".pyq_work")


def cache_dir() -> Path:
    return Path(os.environ.get("PYQ_CACHE") or work_dir() / "ocr_cache")
