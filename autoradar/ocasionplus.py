"""OcasionPlus: eigener Bestand der Filialen auf den Kanaren, mit Bar- und Finanzierungspreis."""
import time
from . import config as C
from .net import get
from .webdata import fin, fits, flight, gear, num, pluck, record, tail

BASE = "https://www.ocasionplus.com"
PAGES = {"35": "las-palmas", "38": "santa-cruz-de-tenerife"}


def parse_item(it):
    d, p, c = it.get("dealer") or {}, it.get("price") or {}, it.get("characteristics") or {}
    e, reg, imgs = c.get("engine") or {}, (c.get("registrationDate") or "")[:10], it.get("images") or []
    z = str(d.get("zip") or "")
    return record(
        "op", it["slug"].rsplit("-", 1)[-1], url=f"{BASE}/coches-segunda-mano-canarias/{it['slug']}",
        make=it.get("brand") or "", model=it.get("model") or "",
        version=tail((it.get("description") or {}).get("short"), it.get("brand"), it.get("model")),
        fuel=e.get("fuel") or "", gear=gear(e.get("transmission")),
        **fin(num(p.get("cash") or p.get("withoutFinancing")), num(p.get("withFinancing"))),
        km=num(c.get("kms")), year=int(reg[:4]) if reg else None, reg=f"{reg[5:7]}/{reg[:4]}" if reg else None,
        hp=num(e.get("cv")), city=d.get("city") or "", zip=z, island=C.island(z) or C.island_by_city(d.get("city")),
        seller=f"OcasionPlus {d.get('city') or ''}".strip(), img=(imgs[0] or {}).get("thumb") if imgs else None,
        listed=(it.get("publicationDate") or "")[:10] or None, reserved=it.get("status") != "READY")


def collect(log, st=None):
    out, total = {}, 0
    for slug in PAGES.values():
        p, last = 1, 1
        while p <= last:
            v = pluck(flight(get(f"{BASE}/coches-segunda-mano/{slug}" + (f"?page={p}" if p > 1 else "")).text), '"vehicleList":')
            last = min(v["page"]["total"], 60)
            for it in v["data"]:
                r = parse_item(it)
                if it.get("type") == "CAR" and fits(r) and C.CANARY_ZIP.match(r["zip"]):
                    out[r["id"]] = r
            p += 1
            time.sleep(C.PAUSE)
        total += v["page"]["totalSize"]
    log(f"OcasionPlus: {total} Autos, {len(out)} passende")
    return out
