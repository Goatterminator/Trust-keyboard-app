"""HID-felderítő szkript – CSAK OLVAS, semmit nem ír az eszközre.

Mit csinál?
    Kilistázza a gépre csatlakoztatott HID (Human Interface Device) interfészeket:
    gyártó- és termékazonosító (VID/PID), interfész száma, "usage page" / "usage",
    gyártó- és terméknév. Az eredményt kiírja a képernyőre és a
    `hid_jelentes.txt` fájlba is, hogy könnyen be tudd másolni.

Miért biztonságos?
    Az alapértelmezett mód csak az operációs rendszer eszközlistáját kérdezi le
    (hid.enumerate). Ilyenkor a szkript MEG SEM NYITJA az eszközt, és nem küld neki
    semmilyen adatot.

    A `--leiro` kapcsolóval a szkript megnyitja a megadott VID/PID-hez tartozó
    interfészeket, és kiolvassa a HID "report descriptor"-t (ez írja le, milyen
    üzeneteket ért az eszköz). Ez is csak olvasás: nem küld se output, se feature
    reportot. Csak akkor használd, ha előbb elküldted az alap listát.

Használat (parancssorban, a projekt mappájában):
    python eszkozok\\hid_felderites.py                 # minden HID-eszköz
    python eszkozok\\hid_felderites.py --vid 1234      # csak egy gyártó (hexában)
    python eszkozok\\hid_felderites.py --vid 1234 --pid 5678 --leiro

Szükséges csomag: hidapi  (pip install hidapi)
Ha nincs telepítve, Windowson a PowerShellből kér le egy egyszerűbb listát.
"""

from __future__ import annotations

import argparse
import datetime
import platform
import subprocess
import sys
from pathlib import Path

JELENTES = Path(__file__).resolve().parent / "hid_jelentes.txt"

# Ismert "usage page" értékek emberi nyelven
USAGE_PAGES = {
    0x01: "Generic Desktop",
    0x07: "Keyboard/Keypad",
    0x08: "LED (Num/Caps/Scroll)",
    0x0C: "Consumer (médiagombok)",
}
USAGES_GENERIC = {0x02: "egér", 0x06: "billentyűzet", 0x80: "System Control"}


def _hex(n: int | None) -> str:
    return "----" if n is None else f"{n:04X}"


def usage_szoveg(page: int, usage: int) -> str:
    if page >= 0xFF00:
        return "GYÁRTÓSPECIFIKUS – itt lehet a LED-vezérlés"
    nev = USAGE_PAGES.get(page, "egyéb")
    if page == 0x01:
        nev += " / " + USAGES_GENERIC.get(usage, f"usage {usage:#x}")
    return nev


def listazas_hidapi(vid: int | None, pid: int | None) -> list[str]:
    import hid  # type: ignore  # a "hidapi" csomag modulja

    eszkozok = hid.enumerate(vid or 0, pid or 0)
    sorok: list[str] = []
    if not eszkozok:
        sorok.append("Nem található HID-eszköz a megadott szűréssel.")
        return sorok

    # VID/PID szerint csoportosítva
    eszkozok.sort(key=lambda d: (d["vendor_id"], d["product_id"], d.get("interface_number", -1)))
    elozo = None
    for d in eszkozok:
        kulcs = (d["vendor_id"], d["product_id"])
        if kulcs != elozo:
            sorok.append("")
            sorok.append("=" * 72)
            sorok.append(
                f"VID={_hex(d['vendor_id'])}  PID={_hex(d['product_id'])}  "
                f"Gyártó: {d.get('manufacturer_string') or '?'}  "
                f"Termék: {d.get('product_string') or '?'}"
            )
            sorok.append("=" * 72)
            elozo = kulcs
        page = d.get("usage_page", 0) or 0
        usage = d.get("usage", 0) or 0
        sorok.append(
            f"  interfész={d.get('interface_number', -1):>2}  "
            f"usage_page={page:#06x}  usage={usage:#06x}  -> {usage_szoveg(page, usage)}"
        )
        sorok.append(f"      release={d.get('release_number', 0):#06x}  "
                     f"sorozatszám={d.get('serial_number') or '-'}")
        sorok.append(f"      útvonal={d['path'].decode(errors='replace') if isinstance(d['path'], bytes) else d['path']}")
    return sorok


def leirok_olvasasa(vid: int, pid: int) -> list[str]:
    """Csak olvasás: megnyitja az interfészt és lekéri a report descriptort."""
    import hid  # type: ignore

    sorok = ["", "#" * 72, "HID report descriptorok (csak olvasás)", "#" * 72]
    for d in hid.enumerate(vid, pid):
        sorok.append(f"\ninterfész={d.get('interface_number')}  usage_page={d.get('usage_page', 0):#06x}")
        dev = hid.device()
        try:
            dev.open_path(d["path"])
        except Exception as e:  # a Windows a saját billentyűzet-interfészeit zárolja – ez normális
            sorok.append(f"  nem nyitható meg (ez normális a fő billentyűzet-interfésznél): {e}")
            continue
        try:
            olvaso = getattr(dev, "get_report_descriptor", None)
            if olvaso is None:
                sorok.append("  A telepített hidapi verzió nem tudja kiolvasni (pip install -U hidapi).")
                continue
            adat = bytes(olvaso())
            sorok.append(f"  hossz: {len(adat)} bájt")
            for i in range(0, len(adat), 16):
                sorok.append("  " + " ".join(f"{b:02X}" for b in adat[i:i + 16]))
        except Exception as e:
            sorok.append(f"  hiba olvasás közben: {e}")
        finally:
            dev.close()
    return sorok


def listazas_powershell() -> list[str]:
    parancs = (
        "Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match '^(HID|USB)\\\\VID_' } | "
        "Sort-Object InstanceId | Format-Table -AutoSize Class, FriendlyName, InstanceId | Out-String -Width 250"
    )
    try:
        kimenet = subprocess.run(["powershell", "-NoProfile", "-Command", parancs],
                                 capture_output=True, text=True, timeout=60).stdout
    except Exception as e:
        return [f"A PowerShell-lekérdezés sem sikerült: {e}"]
    return ["(hidapi nélkül, PowerShell-lista – a usage page itt nem látszik)", kimenet]


def main() -> int:
    ap = argparse.ArgumentParser(description="HID-interfészek listázása (csak olvasás).")
    ap.add_argument("--vid", type=lambda s: int(s, 16), help="gyártóazonosító hexában, pl. 145F")
    ap.add_argument("--pid", type=lambda s: int(s, 16), help="termékazonosító hexában")
    ap.add_argument("--leiro", action="store_true",
                    help="report descriptor kiolvasása is (csak olvas; --vid és --pid kell hozzá)")
    args = ap.parse_args()

    sorok = [
        f"HID-felderítés – {datetime.datetime.now():%Y-%m-%d %H:%M}",
        f"Rendszer: {platform.platform()}  Python {platform.python_version()}",
    ]
    try:
        sorok += listazas_hidapi(args.vid, args.pid)
        if args.leiro:
            if args.vid is None or args.pid is None:
                sorok.append("\nA --leiro kapcsolóhoz meg kell adni a --vid és --pid értéket is.")
            else:
                sorok += leirok_olvasasa(args.vid, args.pid)
    except ImportError:
        sorok.append("\nA 'hidapi' csomag nincs telepítve (pip install hidapi).")
        if sys.platform == "win32":
            sorok += listazas_powershell()

    sorok += [
        "",
        "Tipp: húzd ki a billentyűzetet, futtasd újra, és nézd meg, melyik VID/PID tűnt el.",
        "Ha egy eszköznél 'GYÁRTÓSPECIFIKUS' interfészt látsz, ott lehet a LED-vezérlés.",
    ]
    szoveg = "\n".join(sorok)
    try:  # átirányított kimenetnél se akadjon el az ékezeteken
        sys.stdout.reconfigure(errors="replace")  # type: ignore[attr-defined]
    except AttributeError:
        pass
    print(szoveg)
    try:
        JELENTES.write_text(szoveg, encoding="utf-8")
        uzenet = f"\nA jelentés elmentve: {JELENTES}"
    except OSError as e:
        uzenet = f"\nA jelentést nem sikerült elmenteni: {e}"
    print(uzenet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
