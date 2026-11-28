"""Tálcaikon (pystray). Ha a csomag hiányzik, az app tálca nélkül fut tovább."""

from __future__ import annotations

import logging
from typing import Callable

log = logging.getLogger(__name__)


def make_icon_image(enabled: bool = True, size: int = 64):
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    color = (0, 200, 140) if enabled else (200, 60, 60)
    d.rounded_rectangle([2, 14, size - 3, size - 14], radius=8, fill=(40, 44, 52), outline=color, width=4)
    kw = (size - 20) // 6
    for row in range(2):
        for col in range(5):
            x = 9 + col * (kw + 2)
            y = 21 + row * 10
            d.rectangle([x, y, x + kw - 1, y + 6], fill=color)
    return img


class Tray:
    def __init__(self, on_open: Callable[[], None], on_toggle: Callable[[], None],
                 on_quit: Callable[[], None], is_enabled: Callable[[], bool]):
        self.on_open, self.on_toggle, self.on_quit, self.is_enabled = on_open, on_toggle, on_quit, is_enabled
        self.icon = None

    def start(self) -> bool:
        try:
            import pystray
        except Exception as e:  # nincs telepítve vagy nem támogatott
            log.warning("Tálcaikon nem érhető el: %s", e)
            return False
        menu = pystray.Menu(
            pystray.MenuItem("Megnyitás", lambda *_: self.on_open(), default=True),
            pystray.MenuItem("Átkiosztások bekapcsolva", lambda *_: self.on_toggle(),
                             checked=lambda *_: self.is_enabled()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Kilépés", lambda *_: self.on_quit()),
        )
        try:
            self.icon = pystray.Icon("TrustGXT833", make_icon_image(self.is_enabled()),
                                     "Trust GXT 833 – billentyűzet-kezelő", menu)
            self.icon.run_detached()
            return True
        except Exception as e:
            log.warning("Tálcaikon indítása nem sikerült: %s", e)
            self.icon = None
            return False

    def update(self, enabled: bool, profile: str) -> None:
        if not self.icon:
            return
        try:
            self.icon.icon = make_icon_image(enabled)
            state = "BE" if enabled else "KI (vészleállítva)"
            self.icon.title = f"Trust GXT 833 – {state} – profil: {profile}"
            self.icon.update_menu()
        except Exception:
            log.debug("Tálcaikon frissítése nem sikerült", exc_info=True)

    def stop(self) -> None:
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass
