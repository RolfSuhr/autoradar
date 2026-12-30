"""Autos Roso (Telde, auch Arrecife und Teneriffa; liefert zwischen den Inseln): eigener Bestand mit Barpreis."""
import re, time
from . import config as C
from .net import get
from .webdata import fin, fits, flight, gear, num, pluck, record

BASE = "https://autosroso.com"


def parse_item(it, links):
    p, ch, reg = it.get("prices") or {}, it.get("characteristics") or {}, it.get("registrationDate") or ""
    key = it["id"].split("-", 1)[1]                       # „1749-3826341-0“ → „3826341-0“
    path = next((x for x in links if x.rstrip("/").endswith("-" + key)), "/coches-segunda-mano/")
    y = int(reg[:4]) if reg[:4].isdigit() else None
    return record(
        "ar", key.split("-")[0], url=BASE + path, make=it.get("make") or "", model=it.get("model") or "",
        version=it.get("version") or "", fuel=(it.get("consumption") or {}).get("fuel") or "", gear=gear(ch.get("transmission")),
        **fin(num(p.get("price")), num(p.get("financingPrice"))), km=num(it.get("kilometers")), year=y,
        reg=f"{reg[5:7]}/{y}" if y and len(reg) >= 7 else str(y or ""), hp=num(ch.get("power")), city="Telde", island="Gran Canaria",
        seller="Autos Roso", img=(it.get("pictures") or [None])[0])


def collect(log, st=None):
    out, seen = {}, set()
    for p in range(1, 61):
        try:
            h = get(f"{BASE}/coches-segunda-mano/" + (f"?page={p}" if p > 1 else "")).text
        except RuntimeError as e:
            if p > 1 and "HTTP 404" in str(e):
                break  # hinter der letzten Seite
            raise
        cars = pluck(flight(h), '"initialCars":')
        links = set(re.findall(r'href="(/coche/[^"]+)"', h))
        neu = [c for c in cars if c["id"] not in seen]
        if not neu:
            break
        for c in neu:
            seen.add(c["id"])
            r = parse_item(c, links)
            if fits(r):
                out[r["id"]] = r
        time.sleep(C.PAUSE)
    log(f"Autos Roso: {len(seen)} Autos, {len(out)} passende")
    return out
