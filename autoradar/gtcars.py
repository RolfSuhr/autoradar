"""GTCars Canarias: eigener Bestand (überwiegend Premium, wenig bis 20.000 €)."""
import time
from . import config as C
from .net import get
from .webdata import fin, fits, gear, inertia, num, record

BASE = "https://gtcarscanarias.com"


def parse_item(e):
    nm = lambda k: ((e.get(k) or {}).get("nombre") or "").strip()  # noqa: E731
    y = num(e.get("year"))
    return record("gt", e["id"], url=BASE + (e.get("url") or ""), make=nm("marca"), model=nm("modelo"), version=e.get("nombre") or "",
                  fuel=nm("combustible"), gear=gear(nm("cambio")), **fin(num(e.get("precio_oferta")) or num(e.get("precio")), None),
                  km=num(e.get("kilometros")), year=y, reg=str(y or ""), hp=num(e.get("potencia")), color=(e.get("color") or "").capitalize() or None,
                  seats=num(e.get("plazas")), city="Las Palmas de Gran Canaria", seller="GTCars",
                  img=e.get("thumbnail_url") if str(e.get("thumbnail_url")).startswith("https://") else None)


def collect(log, st=None):
    out, p, last, n = {}, 1, 1, 0
    while p <= last:
        pr = inertia(get(f"{BASE}/buscar" + (f"?page={p}" if p > 1 else "")).text)
        last = min(pr["pagination"]["last_page"], 60)
        for e in pr["entradas"]:
            n += 1
            r = parse_item(e)
            if fits(r):
                out[r["id"]] = r
        p += 1
        time.sleep(C.PAUSE)
    log(f"GTCars: {n} Autos, {len(out)} passende")
    return out
