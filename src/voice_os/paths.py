"""Project paths."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "state"
SESSION = STATE / "session.json"
AUDIT = STATE / "audit.jsonl"
_LARGE = ROOT / "models" / "vosk-model-en-us-0.22-lgraph"
_SMALL = ROOT / "models" / "vosk-model-small-en-us-0.15"
MODEL = _LARGE if (_LARGE / "conf").is_dir() else _SMALL
# Commands have to finish in 1.5 s. On this machine the 205 MB model does not.
COMMAND_MODEL = _SMALL
DEBUG = STATE / "debug"
SPOKEN_NAMES = ROOT / "config" / "spoken-names.txt"
