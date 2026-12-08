# Jegyvadász

*Error fare (hibás áron kiírt repülőjegy) figyelő Alicantéból, Valenciából és Madridból.*

Személyes eszköz: **15 percenként** figyeli a közvetlen járatok árait **Alicantéból** és **Valenciából** (minden nemzetközi cél) és **Madridból** (csak 5 óránál hosszabb járatok). Telegram-riasztást küld, ha egy jegy a szokásos áránál legalább 50%-kal olcsóbb, és minden futás után frissít egy magyar nyelvű áttekintő weboldalt (GitHub Pages).

- **Beállítás:** [docs/SETUP_HU.md](docs/SETUP_HU.md)
- **Terv:** [docs/2026-11-30-error-fare-figyelo-design.md](docs/2026-11-30-error-fare-figyelo-design.md)
- **Szabályok:** [config.toml](config.toml)

## Működés

1. Ingyenes Travelpayouts-adatból összegyűjti a közvetlen járatok árait, és útvonalanként megtanulja a szokásos árat (60 napos medián).
2. Ha egy ár gyanúsan olcsó, **azonnal** szól Telegramon.
3. Egy Google Flights-lekérdezéssel (SerpApi) ellenőrzi, és válaszüzenetben jelzi: ✅ még elérhető / ❌ lejárt / ⚠️ nem ellenőrizhető.
4. Business/első osztályt heti 10 Google Flights-mintával figyeli a fő távolsági útvonalakon.

## Fejlesztőknek

```bash
pip install -e .[dev]
pytest -q                      # tesztek
EFW_DRY_RUN=1 python -m efw.run  # próbafutás valódi kulcsok nélkül
```

Python 3.11+, egyetlen függőség: `requests`. Futtatás: `.github/workflows/figyelo.yml` (GitHub Actions, 15 percenként, nyilvános repó).
