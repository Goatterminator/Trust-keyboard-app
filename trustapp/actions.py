"""Makrók lejátszása és programok/mappák/weboldalak indítása külön szálon,
hogy a billentyűzet-hook soha ne várjon."""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from .engine import Action
from .keys import KEY_BY_ID, MODIFIER_VKS

log = logging.getLogger(__name__)

STEP_TYPES = {
    "tap": "Leütés",
    "down": "Lenyomás",
    "up": "Felengedés",
    "delay": "Várakozás",
    "text": "Szöveg beírása",
}
MAX_REPEAT = 1000


def describe_step(step: dict) -> str:
    t = step.get("type")
    if t == "delay":
        return f"Várakozás {step.get('ms', 0)} ms"
    if t == "text":
        txt = str(step.get("text", ""))
        return f'Szöveg: "{txt[:40]}{"…" if len(txt) > 40 else ""}"'
    key = KEY_BY_ID.get(str(step.get("key")))
    name = key.label if key else str(step.get("key"))
    return f"{STEP_TYPES.get(t, t)}: {name}"


class ActionRunner:
    def __init__(self, platform, held_modifier_vks: Callable[[], list[int]],
                 on_error: Callable[[str], None] | None = None):
        self.platform = platform
        self.held_modifier_vks = held_modifier_vks
        self.on_error = on_error or (lambda msg: log.error(msg))
        self._running: dict[str, threading.Event] = {}  # id(macro) -> stop jelző
        self._lock = threading.Lock()

    def run(self, action: Action) -> None:
        if action.kind == "launch":
            threading.Thread(target=self._launch, args=(action.data,), daemon=True).start()
        elif action.kind == "macro":
            key = action.hotkey or str(id(action.data))
            with self._lock:
                if key in self._running:  # ugyanaz a gyorsbillentyű újra: leállítja
                    self._running.pop(key).set()
                    return
                stop = threading.Event()
                self._running[key] = stop
            threading.Thread(target=self._play, args=(action.data, stop, key), daemon=True).start()

    def cancel_all(self) -> None:
        with self._lock:
            for ev in self._running.values():
                ev.set()
            self._running.clear()

    # ------------------------------------------------------------------------
    def _launch(self, item: dict) -> None:
        try:
            self.platform.open_target(item.get("type", "program"), item.get("target", ""), item.get("args", ""))
        except Exception as e:
            self.on_error(f"Nem sikerült megnyitni: {item.get('target')}\n{e}")

    def _release_modifiers(self) -> None:
        # Várunk, hogy a felhasználó elengedje a gyorsbillentyű módosítóit,
        # különben pl. a Ctrl "rátapadna" a makró leütéseire.
        deadline = time.monotonic() + 0.6
        while self.held_modifier_vks() and time.monotonic() < deadline:
            time.sleep(0.02)
        for vk in self.held_modifier_vks():
            self.platform.send_vk(vk, False)

    def _play(self, macro: dict, stop: threading.Event, key: str) -> None:
        pressed: set[str] = set()
        try:
            self._release_modifiers()
            repeat = max(0, min(int(macro.get("repeat", 1) or 0), MAX_REPEAT))
            loops = 0
            while not stop.is_set() and (repeat == 0 or loops < repeat):   # 0 = amíg újra meg nem nyomod
                for step in macro.get("steps", []):
                    if stop.is_set():
                        break
                    self._step(step, pressed, stop)
                loops += 1
                if repeat == 0:
                    stop.wait(0.01)  # végtelen ciklusnál se pörögjön 100%-on
        except Exception as e:
            self.on_error(f"Hiba a(z) „{macro.get('name', '?')}” makróban: {e}")
        finally:
            for kid in list(pressed):  # semmi ne maradjon lenyomva
                k = KEY_BY_ID.get(kid)
                if k:
                    self.platform.send_key(k, False)
            with self._lock:
                if self._running.get(key) is stop:
                    del self._running[key]

    def _step(self, step: dict, pressed: set[str], stop: threading.Event) -> None:
        t = step.get("type")
        if t == "delay":
            stop.wait(max(0, min(int(step.get("ms", 0)), 600_000)) / 1000)
            return
        if t == "text":
            self.platform.send_text(str(step.get("text", "")))
            return
        k = KEY_BY_ID.get(str(step.get("key")))
        if k is None or k.vk is None:
            return
        if t in ("down", "tap"):
            self.platform.send_key(k, True)
            pressed.add(k.id)
        if t == "tap":
            time.sleep(0.015)
        if t in ("up", "tap"):
            self.platform.send_key(k, False)
            pressed.discard(k.id)


__all__ = ["ActionRunner", "describe_step", "STEP_TYPES", "MODIFIER_VKS"]
