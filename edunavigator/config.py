"""Configuration loaded from environment variables (.env supported).

The model name is always read from GEMINI_MODEL and is never hardcoded.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional at runtime
    load_dotenv = None

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RESULTS_DIR = ROOT_DIR / "results"

if load_dotenv is not None:
    load_dotenv(ROOT_DIR / ".env", override=False)


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int | None) -> int | None:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return int(value)


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return float(value)


@dataclass(frozen=True)
class Settings:
    api_key: str | None
    model: str | None
    temperature: float
    seed: int | None
    max_output_tokens: int
    dry_run: bool
    cache_dir: Path

    def require_live(self) -> None:
        """Raise a clear error if a live API call is attempted without configuration."""
        missing = []
        if not self.api_key:
            missing.append("GEMINI_API_KEY")
        if not self.model:
            missing.append("GEMINI_MODEL")
        if missing:
            raise RuntimeError(
                "Missing environment variable(s): " + ", ".join(missing) + ". "
                "Copy .env.example to .env and fill them in, or run in dry-run mode "
                "(EDUNAV_DRY_RUN=1 or --dry-run)."
            )


def get_settings(dry_run: bool | None = None) -> Settings:
    cache_dir = Path(os.getenv("EDUNAV_CACHE_DIR", "cache"))
    if not cache_dir.is_absolute():
        cache_dir = ROOT_DIR / cache_dir
    return Settings(
        api_key=os.getenv("GEMINI_API_KEY") or None,
        model=os.getenv("GEMINI_MODEL") or None,
        temperature=_env_float("GEMINI_TEMPERATURE", 0.2),
        seed=_env_int("GEMINI_SEED", 42),
        max_output_tokens=_env_int("GEMINI_MAX_OUTPUT_TOKENS", 8192) or 8192,
        dry_run=_env_bool("EDUNAV_DRY_RUN", False) if dry_run is None else dry_run,
        cache_dir=cache_dir,
    )
