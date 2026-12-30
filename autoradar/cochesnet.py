"""coches.net: Ergebnisliste je Provinz (35, 38) aus dem eingebetteten Router-JSON."""
import json, re, time
from urllib.parse import urlencode
from . import config as C
from .net import get

BASE = "https://www.coches.net"
_RX = re.compile(r'__staticRouterHydrationData\s*=\s*JSON\.parse\((".*?")\);', re.S)


def _results(html):
    m = _RX.search(html)
    if not m:
        raise ValueError("keine Ergebnisdaten (blockiert oder Format geändert)")
    d = json.loads(json.loads(m.group(1)))["loaderData"]
    for v in d.values():
        if isinstance(v, dict) and v.get("initialResults"):
            return v["initialResults"]
    raise ValueError("keine initialResults")


def parse_item(it):
    loc = it.get("location") or {}
    make, model, title = (it.get("make") or "").title(), it.get("model") or "", it.get("title") or ""
    ver = re.sub(rf"^{re.escape(it.get('make') or '')}\s+{re.escape(model)}\s*", "", title, flags=re.I).strip()
    prof = bool(it.get("isProfessional"))
    prov = str(loc.get("mainProvinceId") or it.get("provinceId") or "")
    return {
        "id": "cn-" + str(it["id"]), "src": "cn", "url": BASE + (it.get("url") or ""),
        "make": make, "model": model, "version": ver, "fuel": it.get("fuelType") or "", "gear": None,
        "price": it.get("price"), "cond": bool(it.get("isFinanced")), "cash": None, "flags": [],
        "km": it.get("km"), "year": it.get("year"), "reg": str(it.get("year") or ""), "hp": it.get("hp"),
        "city": loc.get("cityLiteral") or "", "zip": "", "prov": prov,
        "island": C.island_by_city(loc.get("cityLiteral"), prov),
        "seller": "Händler" if prof else "Privat", "private": not prof,
        "img": it.get("img"), "listed": (it.get("creationDate") or "")[:10] or None, "reserved": bool(it.get("hasReservation")),
    }


def collect(log):
    out, pages = {}, 0
    for prov in C.PROVINCES:
        q = dict(arrProvince=prov, MaxPrice=C.QUERY["price_max"], MinPrice=C.QUERY["price_min"],
                 MinYear=C.QUERY["year_min"])
        p, total = 1, 1
        while p <= total:
            res = _results(get(f"{BASE}/segunda-mano/?{urlencode(dict(q, pg=p))}").text)
            total = min(int(res.get("totalPages") or 1), 300)
            for it in res.get("items") or []:
                try:
                    r = parse_item(it)
                except Exception:  # noqa: BLE001
                    continue
                if r["prov"] in C.PROVINCES:
                    out[r["id"]] = r
            pages += 1
            p += 1
            time.sleep(C.SLEEP + 0.6)
        log(f"coches.net Provinz {prov}: {total} Seiten")
    log(f"coches.net: {len(out)} Inserate, {pages} Seiten")
    return out
