"""motor.es: Händlerinserate je Provinz – u. a. der Bestand von Miguel León, mit Barpreis."""
import time
from datetime import datetime, timezone
from . import config as C
from .net import get
from .webdata import fin, fits, flight, num, pluck, record

BASE = "https://www.motor.es"
PAGES = {"35": "las-palmas", "38": "tenerife"}
SELLERS = {45431: "Miguel León", 10207: "Louzao Canarias", 1030896: "Agencia Auto Vehículos Exclusivos",
           1031700: "Autos 3 de Mayo", 1103605: "BONOCASION"}


def parse_item(it, prov):
    p, f, m, s = it.get("precio") or {}, it.get("financiacion") or {}, it.get("matriculacion") or {}, it.get("vendedor") or {}
    y, mo, url, ts = num(m.get("anno")), num(m.get("mes")), it.get("url") or "", it.get("publicado")
    city, fuel = s.get("poblacion") or "", it.get("combustible")
    city = "Santa Cruz de Tenerife" if prov == "38" and city.lower() == "santa cruz" else city
    return record(
        "me", it["id"], url=url if url.startswith("https://") else f"{BASE}/{url.lstrip('/')}" if url else f"{BASE}/segunda-mano/anuncio/{it['id']}",
        make=(it.get("marca") or {}).get("nombre") or "", model=(it.get("modelo") or {}).get("nombre") or "", version=it.get("version") or "",
        fuel=(fuel.get("nombre") if isinstance(fuel, dict) else fuel) or "", **fin(num(p.get("venta")), num(f.get("precio"))),
        km=num(it.get("kilometros")), year=y, reg=f"{mo:02d}/{y}" if mo and y else str(y or ""), hp=num(it.get("potencia")),
        city=city, prov=prov, island=C.island_by_city(city, prov), seller=SELLERS.get(s.get("id")) or f"Händler {city}".strip(),
        img=it.get("imagen"), listed=datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d") if ts else None)


def collect(log, st=None):
    out, total = {}, 0
    for prov, slug in PAGES.items():
        p, last = 1, 1
        while p <= last:
            c = pluck(flight(get(f"{BASE}/segunda-mano/{slug}/" + (f"?pagina={p}" if p > 1 else "")).text), '"cars":')
            last = min(-(-c["totalRows"] // (c.get("size") or 33)), 80)
            for it in c["rows"]:
                r = parse_item(it, prov)
                if fits(r):
                    out[r["id"]] = r
            p += 1
            time.sleep(C.PAUSE)
        total += c["totalRows"]
    log(f"motor.es: {total} Autos, {len(out)} passende")
    return out
