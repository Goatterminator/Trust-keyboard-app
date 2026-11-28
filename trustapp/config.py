"""Beállítások betöltése és mentése JSON fájlba.

Hely: %APPDATA%\\TrustGXT833\\config.json (Windows), máshol ~/.trustgxt833/config.json.
A TRUSTAPP_CONFIG környezeti változóval felülírható.
"""

from __future__ import annotations

import copy
import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any

CONFIG_VERSION = 1
DEFAULT_PROFILE = "Alap"
DEFAULT_EMERGENCY = "ctrl+alt+shift+F12"


def config_dir() -> Path:
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "TrustGXT833"
    return Path.home() / ".trustgxt833"


def config_path() -> Path:
    env = os.environ.get("TRUSTAPP_CONFIG")
    return Path(env) if env else config_dir() / "config.json"


def new_profile(programs: list[str] | None = None) -> dict[str, Any]:
    return {
        "programs": list(programs or []),   # pl. ["cs2.exe", "notepad.exe"]
        "inherit_default": True,           # az Alap profil kiosztásai is érvényesek
        "block_capslock": False,
        "block_win": False,
        "remaps": {},                      # {"CAPSLOCK": "ESC"}
        "macros": [],
        "launchers": [],
    }


def default_config() -> dict[str, Any]:
    return {
        "version": CONFIG_VERSION,
        "enabled": True,
        "auto_switch": True,
        "active_profile": DEFAULT_PROFILE,
        "emergency_hotkey": DEFAULT_EMERGENCY,
        "minimize_to_tray": True,
        "start_minimized": False,
        "led_notes": "",
        "profiles": {DEFAULT_PROFILE: new_profile()},
    }


def _as_bool(v: Any, default: bool) -> bool:
    return v if isinstance(v, bool) else default


def normalize(cfg: Any) -> dict[str, Any]:
    """Hiányzó vagy hibás mezők pótlása, hogy a program sose omoljon össze egy rossz fájltól."""
    base = default_config()
    if not isinstance(cfg, dict):
        return base
    out = copy.deepcopy(base)
    for k in ("enabled", "auto_switch", "minimize_to_tray", "start_minimized"):
        out[k] = _as_bool(cfg.get(k), base[k])
    for k in ("emergency_hotkey", "led_notes", "active_profile"):
        if isinstance(cfg.get(k), str):
            out[k] = cfg[k]
    profiles = cfg.get("profiles")
    if isinstance(profiles, dict):
        out["profiles"] = {}
        for name, p in profiles.items():
            if not isinstance(name, str) or not isinstance(p, dict):
                continue
            np_ = new_profile()
            np_["programs"] = [str(x) for x in p.get("programs", []) if isinstance(x, str)]
            for b in ("inherit_default", "block_capslock", "block_win"):
                np_[b] = _as_bool(p.get(b), np_[b])
            if isinstance(p.get("remaps"), dict):
                np_["remaps"] = {str(a): str(b) for a, b in p["remaps"].items()}
            for lst in ("macros", "launchers"):
                if isinstance(p.get(lst), list):
                    np_[lst] = [x for x in p[lst] if isinstance(x, dict)]
            out["profiles"][name] = np_
    if DEFAULT_PROFILE not in out["profiles"]:
        out["profiles"][DEFAULT_PROFILE] = new_profile()
    if out["active_profile"] not in out["profiles"]:
        out["active_profile"] = DEFAULT_PROFILE
    return out


class ConfigStore:
    """Szálbiztos tároló; a mentés atomikus (ideiglenes fájl + csere)."""

    def __init__(self, path: Path | None = None):
        self.path = path or config_path()
        self.lock = threading.RLock()
        self.data: dict[str, Any] = default_config()
        self.load_warning: str | None = None

    def load(self) -> dict[str, Any]:
        with self.lock:
            if self.path.exists():
                try:
                    raw = json.loads(self.path.read_text(encoding="utf-8"))
                    self.data = normalize(raw)
                except (OSError, ValueError) as e:
                    backup = self.path.with_suffix(f".hibas-{int(time.time())}.json")
                    try:
                        self.path.replace(backup)
                    except OSError:
                        pass
                    self.load_warning = (f"A beállításfájl hibás volt ({e}). "
                                         f"Biztonsági másolat: {backup.name}. Alapbeállítások betöltve.")
                    self.data = default_config()
            else:
                self.data = default_config()
                self.save()
            return self.data

    def save(self) -> None:
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return copy.deepcopy(self.data)
