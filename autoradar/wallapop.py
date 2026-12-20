"""wallapop: Such-Schnittstelle der Webseite (viele Privatangebote)."""
import re, time
from . import config as C
from .net import get

API = "https://api.wallapop.com/api/v3/search"
HDR = {"X-DeviceOS": "0", "Accept": "application/json"}


def _items(j):
    return (((j.get("data") or {}).get("section") or {}).get("payload") or {}).get("items") or []


def parse_item(it):
    a, loc = it.get("type_attributes") or {}, it.get("location") or {}
    pr = it.get("price")
    price = pr.get("amount") if isinstance(pr, dict) else pr
    gb = (a.get("gearbox") or "").lower()
    eng = (a.get("engine") or "").lower()
    fuel = {"gasoline": "Gasolina", "gasoil": "Diésel", "diesel": "Diésel", "electric": "Eléctrico",
            "hybrid": "Híbrido", "lpg": "GLP"}.get(eng, a.get("engine") or "")
    imgs = it.get("images") or []
    img = ((imgs[0] or {}).get("urls") or {}).get("medium") if imgs else None
    desc = it.get("description") or ""
    return {
        "id": "wp-" + str(it["id"]), "src": "wp",
        "url": "https://es.wallapop.com/item/" + (it.get("web_slug") or ""),
        "make": a.get("brand") or "", "model": a.get("model") or "",
        "version": (a.get("version") or "").strip(), "fuel": fuel,
        "gear": "A" if ("auto" in gb or "semi" in gb) else "M",
        "price": int(price) if price else None, "cond": False,
        "km": int(a["km"]) if a.get("km") is not None else None,
        "year": int(a["year"]) if a.get("year") else None, "reg": str(a.get("year") or ""),
        "hp": int(a["horsepower"]) if a.get("horsepower") else None,
        "city": loc.get("city") or "", "zip": loc.get("postal_code") or "",
        "lat": loc.get("latitude"), "lon": loc.get("longitude"),
        "seller": "wallapop", "private": None, "img": img,
        "carplay": bool(re.search(r"car ?play|android ?auto", desc, re.I)),
        "reserved": bool((it.get("reserved") or {}).get("flag")),
        "dealer_hint": bool(re.search(r"financ|garant[ií]a de \d+|concesionario|IGIC incluido", desc, re.I)),
    }


def _on_gc(r):
    if r.get("lat") is None:
        return bool(C.GC_ZIP.match(r.get("zip") or ""))
    a, b, c, d = C.GC_BOX
    return a <= r["lat"] <= b and c <= r["lon"] <= d


def collect(log):
    q = dict(category_id=100, latitude=C.GC_CENTER[0], longitude=C.GC_CENTER[1], distance_in_km=45,
             min_sale_price=C.QUERY["price_min"], max_sale_price=C.QUERY["price_max"],
             min_year=C.QUERY["year_min"], max_km=C.QUERY["km_max"], order_by="newest", source="search_box")
    out, nxt, pages = {}, None, 0
    while pages < C.WP_MAX_PAGES:
        j = get(API, params={"next_page": nxt} if nxt else q, headers=HDR).json()
        pages += 1
        for it in _items(j):
            try:
                r = parse_item(it)
            except Exception:  # noqa: BLE001
                continue
            if _on_gc(r):
                out[r["id"]] = r
        nxt = (j.get("meta") or {}).get("next_page")
        if not nxt or not _items(j):
            break
        time.sleep(C.SLEEP)
    log(f"wallapop: {len(out)} Inserate auf Gran Canaria, {pages} Seiten")
    return out
