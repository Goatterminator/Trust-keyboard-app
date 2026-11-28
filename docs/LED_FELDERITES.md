# LED-vezérlés – felderítés (1. lépés)

## Röviden

| Kérdés | Válasz (2026. novemberi állapot) |
|---|---|
| Van gyári szoftver? | Nincs. A világítás csak a billentyűzetről, Fn-kombinációkkal állítható. |
| Támogatja az OpenRGB? | Nem találtam rá bejegyzést (sem az eszközlistában, sem a GitLab-hibajegyek között). |
| Ismert a vezérlőchip? | Nem. A Trust nem adja meg, és nyilvános szétszerelési leírást sem találtam. |
| Ismert a VID/PID? | Nyilvánosan nem. **Ezt tőled kérem** (lásd lent). |
| Van már írási kísérlet a kódban? | **Nincs.** Az app és a szkript semmit nem küld a billentyűzetnek. |

Ezért az appban **nincs** LED-csúszka vagy színválasztó. Helyette a „Világítás (súgó)” fül
leírja az Fn-kombinációkat.

## 1. A VID/PID megkeresése Windowson (2 perc)

**A) Eszközkezelőben (nem kell hozzá semmit telepíteni)**
1. Nyomd le a `Win + X` gombot, és válaszd az **Eszközkezelő** menüpontot.
2. Nyisd le a **Billentyűzetek** csoportot. Ha több „HID-billentyűzet” is van, ez normális:
   egy billentyűzet több interfészt is mutathat.
3. Kattints duplán az egyikre, válts a **Részletek** fülre, és a **Tulajdonság** listában
   válaszd a **Hardverazonosítók** sort.
4. Egy ilyen sort fogsz látni: `HID\VID_XXXX&PID_YYYY&MI_00`.
   Az `XXXX` a VID, az `YYYY` a PID, az `MI_00` az interfész száma.
5. Ha nem biztos, melyik a Trust: húzd ki a billentyűzetet, és nézd meg, melyik sor tűnik el.

**B) A mellékelt szkripttel (pontosabb)**
```
pip install hidapi
python eszkozok\hid_felderites.py
```
A szkript kiírja az összes HID-interfészt a usage page-dzsel együtt, és elmenti őket az
`eszkozok\hid_jelentes.txt` fájlba. **Ezt a fájlt küldd el nekem.**

A szkript csak a Windows eszközlistáját olvassa (`hid.enumerate`), az eszközt **meg sem nyitja**.
A `--leiro` kapcsoló (később, ha kérem) megnyitja az interfészt, és kiolvassa a
„report descriptor”-t. Ez is csak olvasás, nem küld adatot a billentyűzetnek.

## 2. Mit fogunk keresni a jelentésben?

* **Csak a 0x01 (Generic Desktop) és 0x0C (Consumer) usage page látszik?** Akkor a billentyűzet
  nagy valószínűséggel nem vezérelhető számítógépről. A LED-ek egy egyszerű, firmware-ből
  vezérelt áramkörön vannak. Ilyenkor **nincs mit tenni**, és ezt őszintén megírom.
* **Van 0xFF00 vagy afölötti (gyártóspecifikus) usage page?** Ez a jele, hogy a chip elvileg
  fogadhat parancsokat. A VID/PID alapján megnézzük, ismert-e a chip, például:
  * SONiX (`VID 0C45`), SinoWealth (`VID 258A`), Holtek (`VID 04D9`), Jieli, Evision stb.;
  * hogy az adott VID/PID-pár szerepel-e az OpenRGB-ben vagy más projektben.

  **Figyelem:** az olcsó billentyűzetek gyakran ugyanazt a VID/PID-et használják, mint más
  gyártók teljesen eltérő termékei. Az OpenRGB épp ezért tiltotta le a SinoWealth-vezérlőt:
  bizonyos Redragon billentyűzeteket használhatatlanná tett. Egyező azonosító tehát **nem**
  jelenti azt, hogy a protokoll is egyezik.

## 3. Ha lenne esély: hogyan haladnánk (mindig a jóváhagyásoddal)

1. **Csak olvasás:** a report descriptor alapján megállapítjuk, milyen hosszú és milyen
   azonosítójú (Report ID) üzeneteket fogad a gyártóspecifikus interfész.
2. **Kockázatelemzés, mielőtt bármit küldenénk.** Minden javasolt üzenetnél megírom:
   * pontosan milyen bájtokat küldenénk, és miért;
   * honnan származik (ismert, dokumentált protokoll vagy találgatás);
   * mi a legrosszabb lehetséges kimenet. Rosszabb esetben a billentyűzet újracsatlakoztatásig
     nem reagál. A legrosszabb esetben a vezérlő bootloader módba lép, vagy a beállításai
     sérülnek. Ezt csak a gyártó tudná javítani, a garancia pedig elveszhet.
3. Írási kísérlet **csak a kifejezett „igen, mehet” válaszod után**, egyszerre egy üzenettel.
   Firmware-t nem írunk, és nem küldünk vaktában parancsokat (nincs „fuzzing”).

## 4. Az Fn-kombinációk (amit biztosan használhatsz)

A Trust termékoldala szerint (a nyomtatott kézikönyvvel vesd össze):

| Kombináció | Hatás |
|---|---|
| Villanykörte-gomb (nyilas villanykörte jel) | világítás be / ki |
| Fn + villanykörte-gomb | következő színmód / effekt |
| Fn + PgUp / Fn + PgDn | fényerő fel / le |
| Fn + „+” / Fn + „−” | mozgó effektek gyorsabban / lassabban |

Az Fn-t a billentyűzet saját vezérlője dolgozza fel, a Windows nem is látja. Ezért ezeket az
app nem tudja sem utánozni, sem átkiosztani.

Források:
- [Trust – GXT 833 Thado TKL termékoldal](https://www.trust.com/en/product/23698-gxt-833-thado-tkl-illuminated-gaming-keyboard)
- [Trust – GXT 833 Thado Extended User Guide](https://support.trust.com/en/support/solutions/articles/9000232931-gtx-833-thado-illuminated-23698)
- [OpenRGB 0.9 változásnapló (a SinoWealth-vezérlő letiltása)](https://www.softpedia.com/progChangelog/OpenRGB-Changelog-263197.html)
