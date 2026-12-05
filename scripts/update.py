#!/usr/bin/env python3
"""Pobiera repertuar kin w Sieradzu, Zduńskiej Woli, Wieluniu i Kaliszu na najbliższe dni.

Zapisuje wyłącznie data/screenings.json i data/screenings.csv (index.html nigdy nie jest ruszany).
Źródło, które padnie, nie przerywa przebiegu: najpierw próbujemy źródła zapasowego,
a gdy i ono zawiedzie, zostają poprzednie (jeszcze aktualne) seanse tego kina.
"""
import csv
import html as htmllib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
TZ = ZoneInfo("Europe/Warsaw")
DAYS = 14  # dziś + 13 kolejnych dni
UA = "Mozilla/5.0 (compatible; repertuar-kin-bot; +https://github.com/Woland-IT/repertuar-kin)"
AGG = "https://repertuarkinowy.pl/data/cities/{city}/screenings.json"

MONTHS = {"stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6, "lipca": 7,
          "sierpnia": 8, "września": 9, "października": 10, "listopada": 11, "grudnia": 12}

CITIES = [
    {"id": "sieradz", "name": "Sieradz"},
    {"id": "zdunska-wola", "name": "Zduńska Wola"},
    {"id": "wielun", "name": "Wieluń"},
    {"id": "kalisz", "name": "Kalisz"},
]

# Kina: źródło główne (primary) i zapasowe (agg = repertuarkinowy.pl, identyfikator kina w ich danych).
CINEMAS = [
    {"id": "sieradz-sck", "city": "sieradz", "name": "Kino Teatr SCK",
     "address": "ul. Dominikańska 19", "website": "https://www.scksieradz.pl/kino",
     "primary": "msi", "base": "https://bilety.scksieradz.pl", "agg_city": "sieradz", "agg_place": "sieradz-kino-teatr",
     "source": "bilety.scksieradz.pl (system biletowy SCK)"},
    {"id": "zdunska-wola-ratusz", "city": "zdunska-wola", "name": "Kino Ratusz (MDK)",
     "address": "pl. Wolności 26", "website": "https://www.kinoratusz.com/",
     "primary": "msi", "base": "https://bilety.mdk-zdunskawola.pl", "agg_city": "zdunska-wola", "agg_place": "zdunska-wola-ratusz",
     "source": "bilety.mdk-zdunskawola.pl (system biletowy MDK)"},
    {"id": "wielun-syrena", "city": "wielun", "name": "Kino-Teatr Syrena (WDK)",
     "address": "ul. Narutowicza 2", "website": "https://kinosyrena.pl/",
     "primary": "systembiletowy", "base": "https://bilety.wdkwielun.pl", "agg_city": "wielun", "agg_place": "wielun-syrena",
     "source": "bilety.wdkwielun.pl (system biletowy WDK)"},
    {"id": "kalisz-helios", "city": "kalisz", "name": "Helios (Galeria Amber)",
     "address": "ul. Górnośląska 82", "website": "https://helios.pl/kalisz/kino-helios/repertuar",
     "primary": "helios", "agg_city": "kalisz", "agg_place": "helios-kalisz",
     "source": "helios.pl"},
    {"id": "kalisz-multikino", "city": "kalisz", "name": "Multikino (Galeria Tęcza)",
     "address": "ul. 3 Maja 1", "website": "https://www.multikino.pl/repertuar/kalisz/teraz-gramy",
     "primary": None, "agg_city": "kalisz", "agg_place": "mk-kalisz",
     "source": "repertuarkinowy.pl (oficjalne API Multikino wymaga logowania)"},
    {"id": "kalisz-centrum-3d", "city": "kalisz", "name": "Kino Centrum 3D (CKiS)",
     "address": "ul. Łazienna 6", "website": "https://ckis.kalisz.pl/kino/",
     "primary": "systembiletowy", "base": "https://kck.systembiletowy.pl", "agg_city": "kalisz", "agg_place": "kalisz-centrum-3d",
     "source": "kck.systembiletowy.pl (system biletowy CKiS)"},
]

NON_FILM = re.compile(r"^\s*(koncert|spektakl|stand-?up|recital|kabaret)\b", re.I)


def log(*a):
    print(*a, flush=True)


def fetch(url, retries=2, timeout=40):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "pl"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


VERSION_WORDS = {"dub": "dubbing", "dubbing": "dubbing", "nap": "napisy", "napisy": "napisy", "lektor": "lektor",
                 "pl": "", "2d": "2D", "3d": "3D"}


def norm_version(v):
    if not v:
        return ""
    parts = [p.strip() for p in re.split(r"[/,;]", v) if p.strip()]
    out = []
    for p in parts:
        w = VERSION_WORDS.get(p.lower(), p.lower() if not re.fullmatch(r"[23]d", p.lower()) else p.upper())
        if w and w not in out:
            out.append(w)
    return ", ".join(out)


def split_title(title):
    """Wyciąga wersję językową dopisaną do tytułu, np. '(Napisy)' albo 'A.D.NAPISY'."""
    title = htmllib.unescape(title).strip()
    ver = ""
    m = re.search(r"\s*[\(\[](napisy|dubbing|lektor|dub|nap)[\)\]]\s*$", title, re.I)
    if m:
        ver = m.group(1)
        title = title[:m.start()].strip()
    else:
        m = re.search(r"(?<=[.\s\w])(NAPISY|DUBBING|LEKTOR)$", title)
        if m:
            ver = m.group(1)
            title = title[:m.start()].strip()
    return title, norm_version(ver)


PROMO = re.compile(r"\s*[-–]\s*mikołajkowe seanse z konkursami HDD\s*$", re.I)


def clean_row(r):
    """Usuwa z tytułu dopiski promocyjne (np. seanse z konkursami) i przenosi je do wersji."""
    t = r["title"]
    if PROMO.search(t):
        r["title"] = PROMO.sub("", t).strip()
        r["version"] = ", ".join(x for x in [r.get("version", ""), "seans z konkursami"] if x)
    return r


def in_window(d, t0, t1):
    return t0 <= d <= t1


# ---------- źródła główne ----------

def parse_msi_day(html):
    out = []
    blocks = re.split(r'(?=<div class="movies-movie col)', html)[1:]
    for b in blocks:
        mt = re.search(r'<h3 class="movies-movie__single__title"[^>]*>([^<]*)', b)
        if not mt:
            continue
        title, ver_t = split_title(mt.group(1))
        mv = re.search(r"<li>\s*wersja:\s*([^<]*?)\s*</li>", b)
        ver = norm_version(htmllib.unescape(mv.group(1))) if mv else ""
        ver = ver or ver_t
        for a in re.finditer(r'<a href="([^"]+)"[^>]*?aria-label="[^"]*?termin:[^,]*? (\d{1,2}) (\w+) (\d{4}), (\d{2}:\d{2})\.', b):
            href, dd, mon, yy, tm = a.groups()
            if mon not in MONTHS:
                continue
            out.append({"title": title, "date": f"{yy}-{MONTHS[mon]:02d}-{int(dd):02d}", "time": tm,
                        "version": ver, "url": htmllib.unescape(href)})
    return out


def src_msi(c, t0, t1):
    res, seen, errors = [], set(), 0
    day = t0
    while day <= t1:
        try:
            html = fetch(f"{c['base']}/MSI/mvc/pl?sort=Name&date={day.isoformat()}", retries=1)
            for s in parse_msi_day(html):
                if s["date"] != day.isoformat():
                    continue
                k = (s["title"], s["date"], s["time"])
                if k in seen:
                    continue
                seen.add(k)
                s["url"] = c["base"] + s["url"] if s["url"].startswith("/") else s["url"]
                res.append(s)
        except Exception as e:  # noqa: BLE001
            errors += 1
            log(f"  [{c['id']}] {day}: {e}")
            if errors >= 2 and not res:
                raise RuntimeError("źródło nie odpowiada")
        day += timedelta(days=1)
        time.sleep(0.3)
    return res


def src_systembiletowy(c, t0, t1):
    html = fetch(c["base"] + "/")
    blocks = re.split(r'(?=<h2 class="visually-hidden">Wydarzenie numer)', html)[1:]
    res, seen = [], set()
    for b in blocks:
        mh = re.match(r'<h2 class="visually-hidden">Wydarzenie numer \d+: (.*), \d{1,2} \w+ \d{4}, godzina \d{2}:\d{2}</h2>', b)
        md = re.search(r'data-date="(\d{4}-\d{2}-\d{2})" data-time="(\d{2}:\d{2})"', b)
        mg = re.search(r'data-group="([^"]*)"', b)
        mu = re.search(r'class="btn-buy"[^>]*href="([^"]+)"', b) or re.search(r'href="(/index\.php/kup-bilet/[^"]+)"', b)
        if not (mh and md):
            continue
        group = (mg.group(1) if mg else "").strip().lower()
        if group in ("spektakl / koncert", "imprezy obce", "artystyczny"):
            continue
        title, ver = split_title(mh.group(1))
        if NON_FILM.match(title):
            continue
        k = (title, md.group(1), md.group(2))
        if k in seen:
            continue
        seen.add(k)
        url = htmllib.unescape(mu.group(1)) if mu else c["base"] + "/"
        if url.startswith("/"):
            url = c["base"] + url
        res.append({"title": title, "date": md.group(1), "time": md.group(2), "version": ver, "url": url})
    if not res:
        raise RuntimeError("brak seansów w odpowiedzi")
    return res


def src_helios(c, t0, t1):
    html = fetch("https://helios.pl/kalisz/kino-helios/repertuar")
    p = subprocess.run(["node", os.path.join(ROOT, "scripts", "helios_nuxt.js")], input=html.encode(),
                       capture_output=True, timeout=60)
    if p.returncode != 0:
        raise RuntimeError("node: " + p.stderr.decode()[:200])
    r = json.loads(p.stdout)
    movies = {m["_id"]: m for m in r["list"]}
    res, seen = [], set()
    for day, items in r["screenings"].items():
        for key, v in items.items():
            for s in v.get("screenings", []):
                tf = s.get("timeFrom", "")
                if len(tf) < 16:
                    continue
                if s.get("event"):
                    title = s["event"]["name"]
                    mp = (s.get("screeningMovies") or [{}])[0].get("moviePrint") or s.get("moviePrint") or {}
                else:
                    m = movies.get(key)
                    if not m:
                        continue
                    title = m["title"]
                    mp = s.get("moviePrint") or {}
                ver = ", ".join(x for x in [mp.get("printType"), (mp.get("speakingTypeLabel") or "").lower()] if x)
                url = f"https://bilety.helios.pl/screen/{s['sourceId']}?cinemaId={s['cinemaSourceId']}"
                k = (title, tf[:10], tf[11:16], s["sourceId"])
                if k in seen:
                    continue
                seen.add(k)
                res.append({"title": title, "date": tf[:10], "time": tf[11:16], "version": ver, "url": url})
    if not res:
        raise RuntimeError("brak seansów w odpowiedzi")
    return res


PRIMARY = {"msi": src_msi, "systembiletowy": src_systembiletowy, "helios": src_helios}


# ---------- źródło zapasowe: repertuarkinowy.pl ----------
_agg_cache = {}


def src_agg(c, t0, t1):
    city = c["agg_city"]
    if city not in _agg_cache:
        _agg_cache[city] = json.loads(fetch(AGG.format(city=city)))
    res = []
    for x in _agg_cache[city]:
        if x.get("place") != c["agg_place"]:
            continue
        ann = x.get("annotation") or {}
        if ann.get("kind") == "non_film_event":
            continue
        name = re.sub(r"^\s*film:\s*", "", x["name"], flags=re.I)
        title, ver = split_title(name)
        if ann.get("kind") == "film" and ann.get("films"):
            title = ann["films"][0]
        ver = norm_version(ann.get("language") or "") or ver
        d = x["date"]
        if NON_FILM.match(title):
            continue
        res.append({"title": title, "date": d[:10], "time": d[11:16], "version": ver, "url": x.get("buy_url") or x.get("more_info_url") or ""})
    if not res:
        raise RuntimeError("brak seansów w odpowiedzi")
    return res


def load_previous():
    try:
        with open(os.path.join(DATA, "screenings.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {}


def main():
    now = datetime.now(TZ)
    t0 = now.date()
    t1 = t0 + timedelta(days=DAYS - 1)
    now_key = now.strftime("%Y-%m-%d %H:%M")
    prev = load_previous()
    prev_by_cinema = {}
    for s in prev.get("screenings", []):
        prev_by_cinema.setdefault(s["cinema"], []).append(s)
    prev_status = {c["id"]: c for c in prev.get("cinemas", [])}

    all_screenings, cinemas_out = [], []
    for c in CINEMAS:
        status, used, rows, note = "ok", None, None, ""
        order = []
        if c["primary"]:
            order.append(("primary", PRIMARY[c["primary"]]))
        order.append(("agg", src_agg))
        for kind, fn in order:
            try:
                rows = fn(c, t0, t1)
                used = kind
                if kind == "agg" and c["primary"]:
                    status, note = "fallback", "źródło główne niedostępne – dane z repertuarkinowy.pl"
                break
            except Exception as e:  # noqa: BLE001
                log(f"[{c['id']}] {kind} nie działa: {e}")
                note = f"{kind}: {e}"
        if rows is None:
            old = [s for s in prev_by_cinema.get(c["id"], []) if s["date"] >= t0.isoformat()]
            rows = [{k: s[k] for k in ("title", "date", "time", "version", "url")} for s in old]
            status = "stale"
            note = "źródła niedostępne – pokazano dane z poprzedniej aktualizacji"
            used = "stale"
        rows = [clean_row(r) for r in rows if in_window(date.fromisoformat(r["date"]), t0, t1)]
        # seans, który już się zaczął, nie jest potrzebny w danych (strona i tak filtruje)
        for r in rows:
            all_screenings.append({"city": c["city"], "cinema": c["id"], "title": r["title"], "date": r["date"],
                                   "time": r["time"], "version": r["version"], "url": r["url"]})
        source = c["source"] if used in ("primary", None) or not c["primary"] else "repertuarkinowy.pl (zapasowe)"
        cinemas_out.append({"id": c["id"], "city": c["city"], "name": c["name"], "address": c["address"],
                            "website": c["website"], "source": source, "status": status, "note": note,
                            "count": len(rows)})
        log(f"[{c['id']}] {len(rows)} seansów ({status})")

    all_screenings.sort(key=lambda s: (s["city"], s["date"], s["time"], s["title"], s["cinema"]))
    out = {"generated": now_key, "from": t0.isoformat(), "to": t1.isoformat(),
           "cities": CITIES, "cinemas": cinemas_out, "screenings": all_screenings}

    # nie zapisuj nowego pliku, jeśli zmieniła się tylko data generowania
    old = dict(prev)
    old_cmp = {k: v for k, v in old.items() if k != "generated"}
    new_cmp = {k: v for k, v in out.items() if k != "generated"}
    if old_cmp == new_cmp:
        log("Brak zmian w danych.")
        return 0
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "screenings.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    names = {c["id"]: c["name"] for c in cinemas_out}
    cn = {c["id"]: c["name"] for c in CITIES}
    with open(os.path.join(DATA, "screenings.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["miasto", "kino", "tytul", "data", "godzina", "wersja", "link"])
        for s in all_screenings:
            w.writerow([cn[s["city"]], names[s["cinema"]], s["title"], s["date"], s["time"], s["version"], s["url"]])
    log("Zapisano data/screenings.json i data/screenings.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
