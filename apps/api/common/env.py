"""Tiny typed environment readers (no third-party dependency)."""
from __future__ import annotations

import os
import sys


def env_str(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    return default if value is None else value.strip()


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return int(value)


def env_list(name: str, default: list[str]) -> list[str]:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return [v.strip() for v in value.split(",") if v.strip()]


def load_env_file(path) -> None:
    """Read KEY=VALUE lines from a local .env file into os.environ.

    Real environment variables always win (nothing is overwritten), and the file is
    never read in the test environment, so tests cannot reach live providers.
    Secrets stay in the git-ignored .env and are never logged.
    """
    # Never in tests: pytest-django imports settings before conftest sets ENVIRONMENT=test,
    # so detect the test runner itself too. Tests must never see live keys.
    if os.environ.get("ENVIRONMENT", "").strip() == "test" or "pytest" in sys.modules:
        return
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except FileNotFoundError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if value[:1] in ("'", '"') and value[-1:] == value[:1] and len(value) >= 2:
            value = value[1:-1]
        elif value.startswith("#"):
            value = ""  # KEY=   # comment  -> empty value
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if key and key not in os.environ:
            os.environ[key] = value
