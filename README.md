# Trust GXT 833 Thado TKL – billentyűzet-kezelő (Windows 10/11)

Magyar nyelvű, sötét témájú asztali app Pythonban a Trust GXT 833 Thado TKL billentyűzethez
(87 gomb, amerikai kiosztás). Gyári szoftver nincs ehhez a billentyűzethez, ezért az app
a Windows szintjén dolgozik. **A billentyűzetre magára semmit nem ír.**

## Mit tud?

| Funkció | Hol találod |
|---|---|
| Gombok átkiosztása vagy kikapcsolása (médiagombokra és F13–F24-re is) | **Billentyűzet** fül: kattints a rajzon egy gombra |
| Makrók felvétele, szerkesztése, gyorsbillentyűhöz rendelése (leütés, lenyomás, felengedés, várakozás, ékezetes szöveg, ismétlés) | **Makrók** fül |
| Program, mappa vagy weboldal indítása gyorsbillentyűvel | **Indítók** fül |
| Profilok, amelyek az előtérben lévő program (.exe) alapján maguktól váltanak | **Profilok** fül |
| Caps Lock és Windows gomb tiltása, profilonként kapcsolóval | **Billentyűzet** fül, jobb oldalt |
| Vészleállító: egy gyorsbillentyű, ami minden átkiosztást kikapcsol | alapból **Ctrl + Alt + Shift + F12**; a **Beállítások** fülön átállítható |
| Futás a tálcán, indulás a Windows-zal | **Beállítások** fül |
| Világítás: súgó az Fn-kombinációkról, saját jegyzet | **Világítás (súgó)** fül |

![Képernyőkép](docs/kepernyokep.png)

A beállítások ide kerülnek: `%APPDATA%\TrustGXT833\config.json`. Ugyanitt van a napló is (`app.log`).

### A világításról, őszintén

Az appból **nem** lehet állítani a LED-eket. Nincs gyári szoftver, a protokoll nem ismert, és sem
az OpenRGB, sem más nyílt forrású projekt nem támogatja ezt a billentyűzetet. Vaktában küldött
parancsokkal a billentyűzet tönkre is mehet, ezért az app ilyet nem csinál. A felderítés állása
és a következő lépések: [docs/LED_FELDERITES.md](docs/LED_FELDERITES.md). **Ehhez a VID/PID-re
van szükségem tőled**, a leírás megmondja, hogyan találod meg.

---

## Telepítés lépésről lépésre (kezdőknek)

### 1. Python telepítése
1. Nyisd meg a https://www.python.org/downloads/windows/ oldalt, és töltsd le a legújabb
   legfrissebb **Python 3.14.x** kiadás „Windows installer (64-bit)” telepítőjét.
   (A 3.13 legújabb javításaihoz már nincs telepítő, csak forráskód – azokat hagyd ki.
   A 3.15-höz előfordulhat, hogy egyes csomagok még nem készültek el.)
2. Indítsd el. **Az első képernyőn pipáld be az „Add python.exe to PATH” négyzetet!**
   Utána kattints az **Install Now** gombra.
3. Ellenőrzés: nyomd le a `Win + R` gombot, írd be: `cmd`, majd Enter. A fekete ablakba írd be:
   ```
   python --version
   ```
   Ha valami ilyesmit látsz: `Python 3.14.x`, akkor jó.

### 2. Az app letöltése
* Ha GitHubról töltöd le: **Code → Download ZIP**, majd csomagold ki például ide:
  `C:\TrustApp`.
* A mappában ezeknek kell lenniük: `main.py`, `requirements.txt`, `trustapp\`, `eszkozok\`, `docs\`.

### 3. Csomagok telepítése
Nyiss parancssort **a mappában**: az Intézőben a címsorba írd be, hogy `cmd`, és nyomj Entert.
Utána írd be soronként:
```
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```
* Az első sor egy saját, elszigetelt Python-környezetet hoz létre (`.venv` mappa).
* Az `activate` után a sor elején megjelenik a `(.venv)` felirat. Ez így helyes.
* A szükséges csomagok:
  * `pystray`: a tálcaikon;
  * `Pillow`: az ikon rajzolása;
  * `hidapi`: csak a LED-felderítő szkripthez kell.

  A felület (`tkinter`) a Python része, külön nem kell telepíteni.

### 4. Indítás
```
python main.py
```
Ezután konzolablak nélkül is indíthatod: kattints duplán az `inditas.bat` fájlra.
Ha az ablakot bezárod, az app a tálcán fut tovább, az óra mellett. Ha nem látod az ikont,
kattints a `^` nyílra. Kilépni a tálcaikon jobb gombos menüjéből lehet: **Kilépés**.

**Kapcsolók:** `python main.py --tray` (csak tálcán indul), `python main.py --debug` (részletes napló).

### 5. Első lépések
1. **Billentyűzet** fül: kattints például a **Caps** gombra, és az „Átkiosztás erre” listából
   válaszd az **Esc**-et. A változás azonnal él, és elmentődik.
2. Próbáld ki a vészleállítót: **Ctrl + Alt + Shift + F12**. A fejlécben a zöld „AKTÍV” felirat
   pirosra vált („VÉSZLEÁLLÍTVA”). Újra lenyomva visszakapcsol.
3. Játékprofil: **Profilok** fül → **Új** → adj nevet (pl. „CS2”). Indítsd el a játékot, válts
   vissza az appra, és kattints az **Utoljára aktív program hozzáadása** gombra. Válaszd a felső
   „Szerkesztett profil” listában a CS2-t, és pipáld be például a **Windows gomb tiltása** négyzetet.

### Fontos tudnivalók
* **Rendszergazdaként futó játékok:** a Windows nem engedi, hogy egy normál jogú program
  elfogja egy rendszergazdaként futó ablak leütéseit. Ilyenkor az appot is indítsd
  rendszergazdaként (jobb klikk → *Futtatás rendszergazdaként*).
* **Csalásvédelem (anti-cheat):** egyes játékok (pl. Valorant/Vanguard, egyes FACEIT-meccsek)
  tilthatják a makrókat vagy a bevitt leütéseket. Makrót online játékban csak akkor használj,
  ha a játék szabályai megengedik.
* **Ami nem tiltható:** a `Win + L` és a `Ctrl + Alt + Del` biztonsági okból mindig működik.
* **Az Fn gomb** és az Fn-kombinációk a billentyűzet belső vezérlőjében futnak, a Windows nem
  látja őket, ezért nem oszthatók át.
* **Ütköző programok:** ha más billentyűzet-átkiosztó is fut (AutoHotkey, PowerToys Keyboard
  Manager), azok zavarhatják egymást.

---

## .exe készítése

Az .exe-hez nem kell Python azon a gépen, ahol futtatod.

1. A projekt mappájában, aktivált környezetben (`.venv\Scripts\activate`) kattints duplán az
   `exe_keszites.bat` fájlra, vagy írd be:
   ```
   pip install pyinstaller
   python -m PyInstaller --noconfirm --clean --onefile --windowed --name TrustGXT833 --hidden-import pystray._win32 main.py
   ```
2. Az eredmény: `dist\TrustGXT833.exe`. Ezt bárhová átmásolhatod. Indulás után a beállítások
   továbbra is a `%APPDATA%\TrustGXT833` mappába kerülnek.
3. Megjegyzések:
   * `--windowed`: nem nyílik fekete konzolablak.
   * `--hidden-import pystray._win32`: e nélkül a tálcaikon nem jelenik meg az .exe-ben.
   * Előfordulhat, hogy a Windows Defender vagy a SmartScreen gyanúsnak jelzi az ismeretlen,
     aláíratlan .exe-t. Ennek oka, hogy az app figyeli a billentyűzetet. Ilyenkor:
     **További információ → Futtatás mindenképp**.
   * Ha a Windows-zal együtt akarod indítani: a **Beállítások** fülön pipáld be az
     **Induljon el a Windows-zal** négyzetet. Ezt az .exe-ből indítva tedd, hogy az .exe
     útvonala kerüljön be.

---

## Fejlesztőknek

```
pip install -r requirements-dev.txt
python -m pytest -q
```

Felépítés:
```
main.py                   indítófájl
trustapp/keys.py          87 gombos ANSI TKL kiosztás, VK-kódok
trustapp/engine.py        a döntési logika (átkiosztás, tiltás, gyorsbillentyűk, vészleállító, makrófelvétel) – platformfüggetlen, tesztelt
trustapp/platform_win.py  WH_KEYBOARD_LL hook, SendInput, előtérben lévő program, autostart (ctypes, csak Windows API)
trustapp/actions.py       makrólejátszás és indítók külön szálon
trustapp/app.py           vezérlő, automatikus profilváltás
trustapp/gui.py           tkinter felület
trustapp/tray.py          tálcaikon (pystray)
trustapp/config.py        JSON-beállítások (atomikus mentés, hibás fájl esetén biztonsági másolat)
eszkozok/hid_felderites.py  csak olvasó HID-felderítés
```

A működés röviden: egy alacsony szintű billentyűzet-hook minden fizikai leütést megkap.
A motor dönt: továbbengedi, elnyeli, vagy helyette mást küld `SendInput`-tal. Az app a saját
maga által küldött leütéseket (`LLKHF_INJECTED`) mindig továbbengedi, így nem keletkezhet végtelen ciklus.

## Amit nem tudtam tesztelni

A fejlesztés Linuxon, Windows és a billentyűzet nélkül történt. Ezért:

* **Windowson egyáltalán nem futott.** A billentyűzet-hook, a `SendInput`, a tálcaikon, az
  automatikus indítás (registry), az egypéldányos futás és az előtérben lévő program
  felismerése nem volt kipróbálva. A Windows API-hívások szabványosak, és gondosan meg vannak
  írva, de valódi gépen kell ellenőrizni őket.
* **A valódi Trust GXT 833 billentyűzettel nem volt teszt.** A VID/PID, az interfészek és az
  Fn-kombinációk pontos működése nem ellenőrzött. Az Fn-listát a Trust termékoldalának
  összefoglalójából vettem, a nyomtatott kézikönyvet nem láttam.
* **A .exe-készítést nem próbáltam ki** (PyInstaller csak Windowson készít Windows-os .exe-t).
* **Kipróbálva:** a motor logikája 16 automatikus teszttel (átkiosztás, tiltás, gyorsbillentyűk,
  vészleállító, profilöröklés, makrófelvétel és -lejátszás, JSON mentés és betöltés, hibás
  fájl kezelése). A felület egy virtuális kijelzőn elindult: minden fül megjelent, a
  makrószerkesztő megnyílt és mentett, a vészleállítás gomb átváltott.
* **Ismert korlátok:** a makrófelvétel közben a leütések nem jutnak el a programokhoz. A
  gyorsbillentyű módosítóit (Ctrl/Alt…) a makró indulásakor ideiglenesen felengedettnek
  jelzi a rendszernek. Ha egy gombot átkiosztasz, a gyorsbillentyűk továbbra is a *fizikai*
  gombot figyelik.
