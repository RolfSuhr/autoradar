"""wallapop: Such-Schnittstelle der Webseite (viele Privatangebote), alle Inseln."""
import re, time
from datetime import datetime, timezone
from . import config as C, rules
from .net import get

API = "https://api.wallapop.com/api/v3/search"
HDR = {"X-DeviceOS": "0", "Accept": "application/json"}


def _items(j):
    return (((j.get("data") or {}).get("section") or {}).get("payload") or {}).get("items") or []


def parse_item(it):
    a, loc = it.get("type_attributes") or {}, it.get("location") or {}
    pr = it.get("price")
    price = pr.get("amount") if isinstance(pr, dict) else pr
    gb, eng = (a.get("gearbox") or "").lower(), (a.get("engine") or "").lower()
    fuel = {"gasoline": "Gasolina", "gasoil": "Diésel", "diesel": "Diésel", "electric": "Eléctrico",
            "hybrid": "Híbrido", "lpg": "GLP"}.get(eng, a.get("engine") or "")
    imgs = it.get("images") or []
    img = ((imgs[0] or {}).get("urls") or {}).get("medium") if imgs else None
    desc = it.get("description") or ""
    cash, flags = rules.scan_text(desc, price)
    z = loc.get("postal_code") or ""
    return {
        "id": "wp-" + str(it["id"]), "src": "wp",
        "url": "https://es.wallapop.com/item/" + (it.get("web_slug") or ""),
        "make": a.get("brand") or "", "model": a.get("model") or "",
        "version": (a.get("version") or "").strip(), "fuel": fuel,
        "gear": "A" if ("auto" in gb or "semi" in gb) else "M" if gb else None,
        "price": int(price) if price else None, "cond": False, "cash": cash, "flags": flags,
        "km": int(a["km"]) if a.get("km") is not None else None,
        "year": int(a["year"]) if a.get("year") else None, "reg": str(a.get("year") or ""),
        "hp": int(a["horsepower"]) if a.get("horsepower") else None,
        "city": loc.get("city") or "", "zip": z, "island": C.island(z),
        "lat": loc.get("latitude"), "lon": loc.get("longitude"),
        "seller": "wallapop", "private": None, "img": img,
        "listed": datetime.fromtimestamp(it["created_at"] / 1000, timezone.utc).strftime("%Y-%m-%d")
        if it.get("created_at") else None,
        "carplay": bool(C.CARPLAY.search(desc)),
        "reserved": bool((it.get("reserved") or {}).get("flag")),
        "dealer_hint": bool(re.search(r"financ|garant[ií]a de \d+|concesionario|IGIC incluido", desc, re.I)),
    }


def _canary(r):
    if r.get("zip"):
        return bool(C.CANARY_ZIP.match(r["zip"]))
    if r.get("lat") is None:
        return False
    a, b, c, d = C.CANARY_BOX
    return a <= r["lat"] <= b and c <= r["lon"] <= d


def collect(log, st=None):
    out, pages = {}, 0
    for lat, lon, km in C.WP_CENTERS:
        q = dict(category_id=100, latitude=lat, longitude=lon, distance_in_km=km,
                 min_sale_price=C.QUERY["price_min"], max_sale_price=C.QUERY["price_max"],
                 min_year=C.QUERY["year_min"], order_by="newest", source="search_box")
        nxt, n = None, 0
        while n < C.WP_MAX_PAGES:
            j = get(API, params={"next_page": nxt} if nxt else q, headers=HDR).json()
            n += 1
            for it in _items(j):
                try:
                    r = parse_item(it)
                except Exception:  # noqa: BLE001
                    continue
                if _canary(r):
                    out[r["id"]] = r
            nxt = (j.get("meta") or {}).get("next_page")
            if not nxt or not _items(j):
                break
            time.sleep(C.SLEEP)
        pages += n
    log(f"wallapop: {len(out)} Inserate auf den Kanaren, {pages} Seiten")
    return out
