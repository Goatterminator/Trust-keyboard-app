"""Indítás: python -m trustapp  [--tray] [--debug]"""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import sys

from . import __version__
from .config import config_dir


def setup_logging(debug: bool) -> None:
    handlers: list[logging.Handler] = []
    try:
        config_dir().mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            config_dir() / "app.log", maxBytes=500_000, backupCount=2, encoding="utf-8"))
    except OSError:
        pass
    if sys.stderr is not None:  # pythonw / .exe alatt nincs konzol
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.DEBUG if debug else logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="trustapp", description="Trust GXT 833 billentyűzet-kezelő")
    ap.add_argument("--tray", action="store_true", help="indítás csak a tálcán")
    ap.add_argument("--debug", action="store_true", help="részletes napló")
    args = ap.parse_args(argv)
    setup_logging(args.debug)
    log = logging.getLogger("trustapp")
    log.info("Indítás, verzió %s", __version__)

    from .app import AppController
    from .gui import MainWindow
    from .tray import Tray

    ctl = AppController()
    if not ctl.platform.single_instance():
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo("Trust GXT 833", "Az alkalmazás már fut (nézd meg a tálcán, az óra mellett).")
        r.destroy()
        return 0

    ctl.start()
    start_hidden = args.tray or ctl.store.data.get("start_minimized", False)
    win = MainWindow(ctl, start_hidden=False)

    tray = Tray(on_open=lambda: win.root.after(0, win.show),
                on_toggle=ctl.toggle_enabled,
                on_quit=lambda: win.root.after(0, win.quit),
                is_enabled=lambda: ctl.engine.enabled)
    if tray.start():
        win.tray = tray
        win.refresh_status()
        if start_hidden:
            win.root.withdraw()
    elif start_hidden:
        log.warning("Nincs tálcaikon, ezért az ablak látható marad.")

    if ctl.store.load_warning:
        win.root.after(500, lambda: ctl.events.put(("error", ctl.store.load_warning)))
    if ctl.hook_error is None and ctl.platform.supports_hook:
        log.info("Billentyűzet-hook aktív")
    try:
        win.run()
    finally:
        ctl.stop()
        tray.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
