"""Folders that stay on the machine and never belong in the git repo.

Windows:
  settings  %APPDATA%\\TranscriberPro\\config.txt
  terms     %APPDATA%\\TranscriberPro\\terms.txt
  models    %LOCALAPPDATA%\\TranscriberPro\\models

Linux and macOS:
  settings  ~/.config/transcriber-pro/config.txt
  terms     ~/.config/transcriber-pro/terms.txt
  models    ~/.cache/transcriber-pro/models

TRANSCRIBER_PRO_CONFIG overrides the settings file path.
TRANSCRIBER_PRO_TERMS overrides the known-terms file path.
TRANSCRIBER_PRO_CACHE overrides the model folder.

A packaged app (bundled Python) still sees the Windows user's %APPDATA%.
The terms file stays in that folder, not next to the program.
"""

from __future__ import annotations

import os
from pathlib import Path


def _home(home: Path | None) -> Path:
    return Path(home) if home is not None else Path.home()


def config_dir(system: str | None = None, home: Path | None = None) -> Path:
    system = os.name if system is None else system
    home = _home(home)
    if system == "nt":
        root = os.environ.get("APPDATA") or str(home / "AppData" / "Roaming")
        return Path(root) / "TranscriberPro"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / "transcriber-pro"
    return home / ".config" / "transcriber-pro"


def config_path(system: str | None = None, home: Path | None = None) -> Path:
    override = os.environ.get("TRANSCRIBER_PRO_CONFIG")
    if override:
        return Path(override)
    return config_dir(system, home) / "config.txt"


def terms_path(system: str | None = None, home: Path | None = None) -> Path:
    """The known-terms file for this user. Not the install folder."""
    override = os.environ.get("TRANSCRIBER_PRO_TERMS")
    if override:
        return Path(override)
    return config_dir(system, home) / "terms.txt"


def model_cache_dir(system: str | None = None, home: Path | None = None) -> Path:
    override = os.environ.get("TRANSCRIBER_PRO_CACHE")
    if override:
        return Path(override)
    system = os.name if system is None else system
    home = _home(home)
    if system == "nt":
        root = os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        return Path(root) / "TranscriberPro" / "models"
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg) / "transcriber-pro" / "models"
    return home / ".cache" / "transcriber-pro" / "models"
