"""Per-user configuration for IRIS."""
from __future__ import annotations

import getpass
import os
from pathlib import Path
from typing import Callable


def key_file_path() -> Path:
    """Return the per-user dotenv path, kept outside project checkouts."""
    if os.name == "nt":
        base = Path(os.getenv("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "iris" / ".env"


def _key_from_env_file(path: Path) -> str | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise RuntimeError(f"Cannot read IRIS config at {path}: {exc}") from exc
    for line in lines:
        item = line.strip()
        if item.startswith("export "):
            item = item[7:].lstrip()
        if item.startswith("GEMINI_API_KEY="):
            value = item.split("=", 1)[1].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            return value or None
    return None


def has_saved_api_key(path: Path | None = None) -> bool:
    return bool(_key_from_env_file(path or key_file_path()))


def get_api_key(*, key_file: Path | None = None, prompt: Callable[[str], str] | None = None) -> str | None:
    """Read from the environment/config, or prompt once and save to user config."""
    environment_key = os.getenv("GEMINI_API_KEY")
    if environment_key:
        return environment_key
    path = key_file or key_file_path()
    stored_key = _key_from_env_file(path)
    if stored_key:
        return stored_key
    ask = prompt or getpass.getpass
    key = ask(f"First run: enter your Gemini API key (input hidden; saved to {path}): ").strip()
    if not key:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    kept = [line for line in existing if not line.strip().startswith("GEMINI_API_KEY=")]
    kept.append(f"GEMINI_API_KEY={key}")
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    if os.name != "nt":
        path.chmod(0o600)
    return key
