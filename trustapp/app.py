"""Az alkalmazás vezérlője: összeköti a beállításokat, a motort, a hookot,
a profilváltót és a felületet."""

from __future__ import annotations

import logging
import queue
import threading
from typing import Any

from .actions import ActionRunner
from .config import DEFAULT_PROFILE, ConfigStore
from .engine import Engine, compile_profile
from .platform_dummy import get_platform

log = logging.getLogger(__name__)


def resolve_profile(cfg: dict[str, Any], exe: str | None) -> str:
    """Melyik profil legyen aktív az adott előtérben lévő programnál."""
    if not cfg.get("auto_switch", True):
        return cfg.get("active_profile", DEFAULT_PROFILE)
    if exe:
        low = exe.lower()
        for name, p in cfg["profiles"].items():
            if name == DEFAULT_PROFILE:
                continue
            if any(low == prog.strip().lower() for prog in p.get("programs", [])):
                return name
    return DEFAULT_PROFILE


class AppController:
    WATCH_INTERVAL = 0.5  # másodperc

    def __init__(self, store: ConfigStore | None = None, platform=None):
        self.store = store or ConfigStore()
        self.platform = platform or get_platform()
        self.events: "queue.Queue[tuple[str, Any]]" = queue.Queue()  # a felület ezt olvassa
        self.runner = ActionRunner(self.platform, self._held_mods, on_error=self._error)
        self.engine = Engine(self.platform, self.runner.run, self.runner.cancel_all)
        self.engine.on_enabled_changed = self._on_enabled_changed
        self.current_profile = DEFAULT_PROFILE
        self.foreground = None
        self._stop = threading.Event()
        self._watch_thread: threading.Thread | None = None
        self.hook_error: str | None = None

    # ------------------------------------------------------------------------
    def _held_mods(self):
        return self.engine.held_modifier_vks()

    def _error(self, msg: str) -> None:
        log.error(msg)
        self.events.put(("error", msg))

    def _on_enabled_changed(self, value: bool) -> None:
        with self.store.lock:
            self.store.data["enabled"] = value
            self.store.save()
        self.events.put(("enabled", value))

    # ------------------------------------------------------------------------
    def start(self) -> None:
        self.store.load()
        self.apply_config()
        try:
            self.platform.start_hook(self.engine.handle)
        except OSError as e:
            self.hook_error = str(e)
            self._error(str(e))
        self._watch_thread = threading.Thread(target=self._watch_loop, name="profile-watch", daemon=True)
        self._watch_thread.start()

    def stop(self) -> None:
        self._stop.set()
        self.engine.set_enabled(False, notify=False)
        self.platform.stop_hook()

    def apply_config(self) -> None:
        """Beállításváltozás után újrafordítja az aktív profilt."""
        cfg = self.store.snapshot()
        if not self.engine.set_emergency_hotkey(cfg.get("emergency_hotkey", "")):
            self._error("A vészleállító gyorsbillentyű érvénytelen – állítsd be újra a Beállításokban!")
        self.engine.set_enabled(cfg.get("enabled", True), notify=False)
        self._switch(resolve_profile(cfg, self.foreground), cfg, force=True)

    def save_and_apply(self) -> None:
        self.store.save()
        self.apply_config()

    def _switch(self, name: str, cfg: dict | None = None, force: bool = False) -> None:
        if name == self.current_profile and not force:
            return
        cfg = cfg or self.store.snapshot()
        if name not in cfg["profiles"]:
            name = DEFAULT_PROFILE
        compiled = compile_profile(cfg, name)
        self.engine.set_profile(compiled)
        changed = name != self.current_profile
        self.current_profile = name
        if changed or force:
            self.events.put(("profile", name))
        for w in compiled.warnings:
            log.warning(w)

    def _watch_loop(self) -> None:
        while not self._stop.wait(self.WATCH_INTERVAL):
            try:
                exe = self.platform.foreground_exe()
                # A saját ablakunk ne váltson profilt (különben szerkesztés közben ugrálna)
                if exe and exe.lower() in ("python.exe", "pythonw.exe", "trustgxt833.exe"):
                    continue
                if exe != self.foreground:
                    self.foreground = exe
                    self.events.put(("foreground", exe))
                with self.store.lock:
                    name = resolve_profile(self.store.data, exe)
                self._switch(name)
            except Exception:
                log.exception("Profilfigyelő hiba")

    # ------------------------------------------------------------------------
    def set_enabled(self, value: bool) -> None:
        self.engine.set_enabled(value)

    def toggle_enabled(self) -> None:
        self.set_enabled(not self.engine.enabled)

    def set_manual_profile(self, name: str) -> None:
        with self.store.lock:
            self.store.data["active_profile"] = name
            self.store.save()
        self.apply_config()
