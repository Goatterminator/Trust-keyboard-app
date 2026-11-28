"""Gyorsbillentyű-szövegek ("ctrl+alt+K") értelmezése és formázása."""

from __future__ import annotations

from dataclasses import dataclass

from .keys import KEY_BY_ID, MODIFIER_ORDER, MODIFIER_VKS, label_of

_ALIASES = {"control": "ctrl", "ctl": "ctrl", "menu_alt": "alt", "windows": "win", "super": "win"}


@dataclass(frozen=True)
class Hotkey:
    mods: frozenset[str]
    key: str  # gomb-azonosító a keys.py-ból

    def to_string(self) -> str:
        parts = [m for m in MODIFIER_ORDER if m in self.mods]
        return "+".join(parts + [self.key])

    def pretty(self) -> str:
        names = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}
        parts = [names[m] for m in MODIFIER_ORDER if m in self.mods]
        return " + ".join(parts + [label_of(self.key)])


class HotkeyError(ValueError):
    pass


def parse_hotkey(text: str) -> Hotkey:
    if not text or not text.strip():
        raise HotkeyError("Üres gyorsbillentyű.")
    parts = [p.strip() for p in text.replace(" ", "").split("+") if p.strip()]
    mods: set[str] = set()
    key: str | None = None
    for p in parts:
        low = _ALIASES.get(p.lower(), p.lower())
        if low in MODIFIER_ORDER:
            mods.add(low)
            continue
        kid = p.upper()
        if kid not in KEY_BY_ID:
            raise HotkeyError(f"Ismeretlen gomb: {p}")
        if key is not None:
            raise HotkeyError("Egy gyorsbillentyűben csak egy nem-módosító gomb lehet.")
        key = kid
    if key is None:
        raise HotkeyError("Hiányzik a fő gomb (pl. ctrl+alt+K).")
    if KEY_BY_ID[key].vk is None:
        raise HotkeyError("Ez a gomb (Fn) nem látható a Windows számára.")
    if KEY_BY_ID[key].vk in MODIFIER_VKS:
        raise HotkeyError("A fő gomb nem lehet módosító (Ctrl/Alt/Shift/Win).")
    return Hotkey(frozenset(mods), key)


def try_parse(text: str) -> Hotkey | None:
    try:
        return parse_hotkey(text)
    except HotkeyError:
        return None
