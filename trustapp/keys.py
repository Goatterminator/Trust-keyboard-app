"""A Trust GXT 833 Thado TKL (87 gomb, US/ANSI) kiosztása és a Windows VK-kódok.

Minden gomb: azonosító, felirat, VK-kód, valamint a rajzhoz x/y pozíció és szélesség
"egységben" (1 egység = egy normál gomb).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Key:
    id: str
    label: str
    vk: int | None          # None = a Windows nem látja (pl. Fn)
    x: float
    y: float
    w: float = 1.0
    extended: bool = False  # SendInput-nál "extended" jelző kell-e


def _row(y: float, x0: float, items: list[tuple]) -> list[Key]:
    """items: (id, label, vk[, w[, extended[, gap_before]]])"""
    out, x = [], x0
    for it in items:
        kid, label, vk = it[0], it[1], it[2]
        w = it[3] if len(it) > 3 else 1.0
        ext = it[4] if len(it) > 4 else False
        gap = it[5] if len(it) > 5 else 0.0
        x += gap
        out.append(Key(kid, label, vk, x, y, w, ext))
        x += w
    return out


_NAV_X = 15.25  # a navigációs blokk kezdete

KEYS: list[Key] = []
# 0. sor – Esc és F-gombok
KEYS += _row(0, 0, [
    ("ESC", "Esc", 0x1B),
    ("F1", "F1", 0x70, 1, False, 1), ("F2", "F2", 0x71), ("F3", "F3", 0x72), ("F4", "F4", 0x73),
    ("F5", "F5", 0x74, 1, False, 0.5), ("F6", "F6", 0x75), ("F7", "F7", 0x76), ("F8", "F8", 0x77),
    ("F9", "F9", 0x78, 1, False, 0.5), ("F10", "F10", 0x79), ("F11", "F11", 0x7A), ("F12", "F12", 0x7B),
])
KEYS += _row(0, _NAV_X, [
    ("PRTSC", "PrtSc", 0x2C, 1, True), ("SCRLK", "ScrLk", 0x91), ("PAUSE", "Pause", 0x13),
])
# 1. sor – számok
KEYS += _row(1.25, 0, [
    ("GRAVE", "`", 0xC0), ("1", "1", 0x31), ("2", "2", 0x32), ("3", "3", 0x33), ("4", "4", 0x34),
    ("5", "5", 0x35), ("6", "6", 0x36), ("7", "7", 0x37), ("8", "8", 0x38), ("9", "9", 0x39),
    ("0", "0", 0x30), ("MINUS", "-", 0xBD), ("EQUAL", "=", 0xBB), ("BACKSPACE", "Backspace", 0x08, 2),
])
KEYS += _row(1.25, _NAV_X, [
    ("INSERT", "Ins", 0x2D, 1, True), ("HOME", "Home", 0x24, 1, True), ("PGUP", "PgUp", 0x21, 1, True),
])
# 2. sor
KEYS += _row(2.25, 0, [
    ("TAB", "Tab", 0x09, 1.5), ("Q", "Q", 0x51), ("W", "W", 0x57), ("E", "E", 0x45), ("R", "R", 0x52),
    ("T", "T", 0x54), ("Y", "Y", 0x59), ("U", "U", 0x55), ("I", "I", 0x49), ("O", "O", 0x4F),
    ("P", "P", 0x50), ("LBRACKET", "[", 0xDB), ("RBRACKET", "]", 0xDD), ("BACKSLASH", "\\", 0xDC, 1.5),
])
KEYS += _row(2.25, _NAV_X, [
    ("DELETE", "Del", 0x2E, 1, True), ("END", "End", 0x23, 1, True), ("PGDN", "PgDn", 0x22, 1, True),
])
# 3. sor
KEYS += _row(3.25, 0, [
    ("CAPSLOCK", "Caps", 0x14, 1.75), ("A", "A", 0x41), ("S", "S", 0x53), ("D", "D", 0x44),
    ("F", "F", 0x46), ("G", "G", 0x47), ("H", "H", 0x48), ("J", "J", 0x4A), ("K", "K", 0x4B),
    ("L", "L", 0x4C), ("SEMICOLON", ";", 0xBA), ("QUOTE", "'", 0xDE), ("ENTER", "Enter", 0x0D, 2.25),
])
# 4. sor
KEYS += _row(4.25, 0, [
    ("LSHIFT", "Shift", 0xA0, 2.25), ("Z", "Z", 0x5A), ("X", "X", 0x58), ("C", "C", 0x43),
    ("V", "V", 0x56), ("B", "B", 0x42), ("N", "N", 0x4E), ("M", "M", 0x4D), ("COMMA", ",", 0xBC),
    ("PERIOD", ".", 0xBE), ("SLASH", "/", 0xBF), ("RSHIFT", "Shift", 0xA1, 2.75),
])
KEYS += _row(4.25, _NAV_X + 1, [("UP", "↑", 0x26, 1, True)])
# 5. sor
KEYS += _row(5.25, 0, [
    ("LCTRL", "Ctrl", 0xA2, 1.25), ("LWIN", "Win", 0x5B, 1.25, True), ("LALT", "Alt", 0xA4, 1.25),
    ("SPACE", "Space", 0x20, 6.25), ("RALT", "Alt", 0xA5, 1.25, True), ("FN", "Fn", None, 1.25),
    ("APPS", "Menu", 0x5D, 1.25, True), ("RCTRL", "Ctrl", 0xA3, 1.25, True),
])
KEYS += _row(5.25, _NAV_X, [
    ("LEFT", "←", 0x25, 1, True), ("DOWN", "↓", 0x28, 1, True), ("RIGHT", "→", 0x27, 1, True),
])

assert len(KEYS) == 87, len(KEYS)

# További célgombok, amelyekre át lehet kiosztani (fizikailag nincsenek a billentyűzeten)
EXTRA_TARGETS: list[Key] = [
    Key("VOL_MUTE", "Némítás", 0xAD, 0, 0, extended=True),
    Key("VOL_DOWN", "Hangerő −", 0xAE, 0, 0, extended=True),
    Key("VOL_UP", "Hangerő +", 0xAF, 0, 0, extended=True),
    Key("MEDIA_PLAY", "Lejátszás/szünet", 0xB3, 0, 0, extended=True),
    Key("MEDIA_NEXT", "Következő szám", 0xB0, 0, 0, extended=True),
    Key("MEDIA_PREV", "Előző szám", 0xB1, 0, 0, extended=True),
    Key("MEDIA_STOP", "Médiastop", 0xB2, 0, 0, extended=True),
    Key("BROWSER_HOME", "Böngésző kezdőlap", 0xAC, 0, 0, extended=True),
    Key("LAUNCH_MAIL", "Levelezés", 0xB4, 0, 0, extended=True),
    Key("LAUNCH_CALC", "Számológép (App2)", 0xB7, 0, 0, extended=True),
] + [Key(f"F{n}", f"F{n}", 0x7C + n - 13, 0, 0) for n in range(13, 25)]

NONE_TARGET = "NONE"   # "kikapcsolva" – a gomb nem csinál semmit

KEY_BY_ID: dict[str, Key] = {k.id: k for k in KEYS + EXTRA_TARGETS}
KEY_BY_VK: dict[int, Key] = {k.vk: k for k in KEYS if k.vk is not None}
# Windows néha általános VK-t küld (pl. VK_SHIFT=0x10) – ezeket a bal oldalira képezzük
for _generic, _left in ((0x10, "LSHIFT"), (0x11, "LCTRL"), (0x12, "LALT")):
    KEY_BY_VK.setdefault(_generic, KEY_BY_ID[_left])
for _k in EXTRA_TARGETS:
    KEY_BY_VK.setdefault(_k.vk, _k)  # type: ignore[arg-type]

# Módosítók: VK -> általános név
MODIFIER_VKS: dict[int, str] = {
    0xA0: "shift", 0xA1: "shift", 0x10: "shift",
    0xA2: "ctrl", 0xA3: "ctrl", 0x11: "ctrl",
    0xA4: "alt", 0xA5: "alt", 0x12: "alt",
    0x5B: "win", 0x5C: "win",
}
MODIFIER_ORDER = ["ctrl", "alt", "shift", "win"]

REMAP_TARGETS: list[Key] = [k for k in KEYS if k.vk is not None] + EXTRA_TARGETS


def label_of(key_id: str) -> str:
    if key_id == NONE_TARGET:
        return "(kikapcsolva)"
    k = KEY_BY_ID.get(key_id)
    if k is None:
        return key_id
    if k.id in ("LSHIFT", "LCTRL", "LALT", "LWIN"):
        return "Bal " + k.label
    if k.id in ("RSHIFT", "RCTRL", "RALT"):
        return "Jobb " + k.label
    return k.label
