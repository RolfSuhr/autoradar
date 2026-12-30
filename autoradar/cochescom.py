"""coches.com: Ergebnisliste je Provinz (Next.js-JSON) – mit Barpreis („al contado“) und Finanzierungspreis."""
import json, re, time
from . import config as C
from .net import get

BASE = "https://www.coches.com"
PAGES = {"35": "/coches-segunda-mano/coches-ocasion-en-palmas-las.htm",
         "38": "/coches-segunda-mano/coches-ocasion-en-tenerife.htm"}
_ND = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)


def _list(html):
    m = _ND.search(html)
    if not m:
        raise ValueError("kein __NEXT_DATA__ (blockiert oder Format geändert)")
    c = json.loads(m.group(1))["props"]["pageProps"]["classifieds"]
    return c.get("total") or 0, c.get("classifiedList") or []


def _amt(x):
    return (x or {}).get("amount") if isinstance(x, dict) else None


def parse_item(it):
    o = ((it.get("extraData") or {}).get("originalData") or {})
    reg, ms = it.get("registration") or {}, it.get("measures") or {}
    cash, offer = _amt(it.get("price")), _amt(it.get("priceOffer"))
    prov = str((it.get("currentProvince") or {}).get("id") or "")
    shops = it.get("showroomList") or []
    shops = [x for x in shops if str((x.get("province") or {}).get("id")) == prov] or shops
    y = int(reg["year"]) if reg.get("year") else None
    mo = reg.get("month")
    tr = ((it.get("transmission") or {}).get("name") or o.get("transmission") or "").lower()
    return {
        "id": "cc-" + str(it["id"]), "src": "cc",
        "url": f"{BASE}/coches-segunda-mano/x.htm?id={it.get('visibleId')}",
        "make": o.get("make") or (it.get("make") or {}).get("name") or "",
        "model": o.get("model") or (it.get("model") or {}).get("name") or "",
        "version": o.get("version") or (it.get("version") or {}).get("name") or "",
        "fuel": o.get("fuel") or (it.get("fuel") or {}).get("name") or "",
        "gear": "A" if tr.startswith("auto") else "M" if tr else None,
        "price": offer if offer and cash and offer < cash else cash, "cash": cash,
        "cond": bool(offer and cash and offer < cash), "flags": [],
        "km": _amt(it.get("mileage")), "year": y, "reg": f"{int(mo):02d}/{y}" if mo and y else str(y or ""),
        "hp": (it.get("engine") or {}).get("powerCv") or o.get("powerCv"),
        "color": (it.get("color") or {}).get("original"), "seats": ms.get("bodySeats") or None,
        "length": ms.get("bodyLength") or None,
        "city": (shops[0].get("city") if shops else "") or "", "zip": "", "prov": prov,
        "island": C.island_by_city(shops[0].get("city") if shops else "", prov), "seller": (it.get("dealer") or {}).get("name") or "Händler", "private": False,
        "img": it.get("image"), "listed": (it.get("createdAt") or "")[:10] or None,
    }


def collect(log):
    out, pages = {}, 0
    for prov, path in PAGES.items():
        total, rows = _list(get(BASE + path).text)
        n = min(-(-total // 20), 250)
        for p in range(2, n + 1):
            time.sleep(C.SLEEP + 1.0)
            rows += _list(get(f"{BASE}{path}?page={p}").text)[1]
        pages += n
        for it in rows:
            try:
                r = parse_item(it)
            except Exception:  # noqa: BLE001
                continue
            if r["prov"] in C.PROVINCES and r["price"] and r["price"] <= C.QUERY["price_max"] \
                    and (r["year"] or 0) >= C.QUERY["year_min"]:
                out[r["id"]] = r
        log(f"coches.com Provinz {prov}: {total} Inserate gesamt, {n} Seiten")
    log(f"coches.com: {len(out)} passende Inserate, {pages} Seiten")
    return out
