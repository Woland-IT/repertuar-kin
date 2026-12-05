# Repertuar kin: Sieradz, Zduńska Wola, Wieluń, Kalisz

Prosta strona GitHub Pages z repertuarem kin w czterech miastach na najbliższe 14 dni.
Dane odświeża codziennie GitHub Actions (`.github/workflows/update.yml`, ok. 06:00 czasu polskiego), a `index.html` wczytuje `data/screenings.json`.

## Kina i źródła

| Miasto | Kino | Źródło główne | Zapasowe |
|---|---|---|---|
| Sieradz | Kino Teatr SCK | bilety.scksieradz.pl (system MSI) | repertuarkinowy.pl |
| Zduńska Wola | Kino Ratusz (MDK) | bilety.mdk-zdunskawola.pl (system MSI) | repertuarkinowy.pl |
| Wieluń | Kino-Teatr Syrena (WDK) | bilety.wdkwielun.pl (systembiletowy.pl) | repertuarkinowy.pl |
| Kalisz | Helios (Galeria Amber) | helios.pl (dane z `window.__NUXT__`, odczyt przez Node) | repertuarkinowy.pl |
| Kalisz | Multikino (Galeria Tęcza) | repertuarkinowy.pl (API Multikino wymaga logowania) | – |
| Kalisz | Kino Centrum 3D (CKiS) | kck.systembiletowy.pl | repertuarkinowy.pl |

Źródło, które padnie, nie przerywa przebiegu. Najpierw próbujemy źródła zapasowego, a gdy i ono zawiedzie, zostają poprzednie, jeszcze aktualne seanse kina (strona pokazuje wtedy ostrzeżenie).
Koncerty, spektakle i stand-upy ze scen kin są pomijane – tylko seanse filmowe, retransmisje i wydarzenia kinowe.

## Pliki

- `data/screenings.json` i `data/screenings.csv` – seanse (miasto, kino, tytuł, data, godzina, wersja, link),
- `scripts/update.py` – pobieranie (Python, tylko biblioteka standardowa), `scripts/helios_nuxt.js` – pomocnik do Helios,
- `index.html` – strona (nigdy nie jest nadpisywana przez skrypt).

Ręczne uruchomienie: `python3 scripts/update.py` (potrzebny Node.js dla Helios).
