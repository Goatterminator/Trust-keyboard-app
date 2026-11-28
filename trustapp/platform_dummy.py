"""Helyettesítő platform Windowson kívülre (fejlesztéshez, teszteléshez).

Nem figyeli a billentyűzetet; a felület kipróbálható, de a funkciók nem élnek.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import webbrowser
from typing import Callable

from .keys import Key

log = logging.getLogger(__name__)


class DummyPlatform:
    name = "dummy"
    supports_hook = False

    def __init__(self) -> None:
        self.sent: list[tuple] = []

    def start_hook(self, handler: Callable[[int, bool], bool]) -> None:
        log.warning("Nem Windows rendszer: a billentyűzet-hook nem indul el.")

    def stop_hook(self) -> None:
        pass

    def send_key(self, key: Key, down: bool) -> None:
        self.sent.append(("key", key.id, down))

    def send_vk(self, vk: int, down: bool) -> None:
        self.sent.append(("vk", vk, down))

    def send_text(self, text: str) -> None:
        self.sent.append(("text", text))

    def foreground_exe(self) -> str | None:
        return None

    def open_target(self, kind: str, target: str, args: str = "") -> None:
        target = os.path.expandvars(target)
        if kind == "url":
            webbrowser.open(target if "://" in target else "https://" + target)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])

    def single_instance(self, name: str = "") -> bool:
        return True

    def get_autostart(self) -> bool:
        return False

    def set_autostart(self, on: bool) -> None:
        log.warning("Automatikus indítás csak Windowson.")

    @staticmethod
    def is_admin() -> bool:
        return False


def get_platform():
    if sys.platform == "win32":
        from .platform_win import WinPlatform
        return WinPlatform()
    return DummyPlatform()
