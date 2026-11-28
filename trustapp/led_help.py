"""A világítás súgója. A LED-eket a billentyűzet saját firmware-e kezeli az Fn-kombinációkkal;
az app nem küld parancsot a billentyűzetnek (lásd docs/LED_FELDERITES.md)."""

LED_HELP = """\
VILÁGÍTÁS – Fn-kombinációk (Trust GXT 833 Thado TKL)

Miért nincs itt csúszka és színválasztó?
  A GXT 833-hoz nincs gyári szoftver, és nem ismert nyilvános protokoll.
  Az OpenRGB és más nyílt forrású projektek sem támogatják. A világítást a
  billentyűzet beépített vezérlője kezeli, amit a Windows nem lát. Ezért az app
  NEM küld parancsot a billentyűzetnek: egy vaktában küldött üzenet rossz esetben
  használhatatlanná teheti az eszközt. A felderítés állása: docs/LED_FELDERITES.md.

Világítás a billentyűzetről (a Trust termékoldala szerint):
  • Villanykörte-gomb (a nyilas villanykörte jel)  – világítás be / ki
  • Fn + villanykörte-gomb                         – a következő fényeffekt / színmód
  • Fn + PgUp                                      – fényerő fel
  • Fn + PgDn                                      – fényerő le
  • Fn + „+” / Fn + „−”                            – a mozgó effektek gyorsabban / lassabban
    (TKL kiosztáson ez jellemzően az = és a - gomb, a számsor jobb végén)

Figyelem: ezeket a kombinációkat a nyomtatott kézikönyvvel vesd össze! A
billentyűzet egyes változatai (GXT 833, 833W, 833PS) eltérhetnek egymástól.
Az alábbi jegyzetmezőbe beírhatod, amit kipróbáltál; az app elmenti.

Az Fn gomb
  Az Fn-et a billentyűzet maga dolgozza fel, a Windowshoz el sem jut. Ezért
  az Fn és az Fn-kombinációk nem oszthatók át, és makróhoz sem rendelhetők.
"""
