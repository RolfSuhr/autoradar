"""AutoScout24.es: Ergebnisliste (Next.js-JSON) + Detailseiten für Barpreis, Farbe, Ausstattung."""
import json, re, time
from urllib.parse import urlencode
from . import config as C
from .net import get

BASE = "https://www.autoscout24.es"
_ND = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
MAX_PAGES = 20  # AutoScout zeigt höchstens 20 Seiten à 20 Inserate


def _next_data(html):
    m = _ND.search(html)
    if not m:
        raise ValueError("kein __NEXT_DATA__ (Seitenformat geändert oder blockiert)")
    return json.loads(m.group(1))["props"]["pageProps"]


def _url(pmin, pmax, page):
    q = dict(sort="price", desc=0, atype="C", cy="E", ustate="N,U", zipr=50,
             zip="Las Palmas de Gran Canaria", fregfrom=C.QUERY["year_min"], kmto=C.QUERY["km_max"],
             pricefrom=pmin, priceto=pmax, page=page)
    return f"{BASE}/lst?{urlencode(q)}"


def _page(pmin, pmax, page):
    p = _next_data(get(_url(pmin, pmax, page)).text)
    return p.get("numberOfResults") or 0, p.get("listings") or []


def _num(s):
    d = re.sub(r"[^\d]", "", str(s or ""))
    return int(d) if d else None


def parse_listing(l):
    """Ein Eintrag der Ergebnisliste → einheitlicher Datensatz."""
    v, t = l.get("vehicle") or {}, l.get("tracking") or {}
    loc, sel = l.get("location") or {}, l.get("seller") or {}
    hp = None
    for d in l.get("vehicleDetails") or []:
        m = re.search(r"\((\d+)\s*CV\)", d.get("data") or "")
        if m:
            hp = int(m.group(1))
    reg = t.get("firstRegistration") or ""          # "05-2021"
    y = _num(reg[-4:]) if reg else None
    pr = l.get("price") or {}
    imgs = l.get("images") or []
    private = (sel.get("type") or "").lower().startswith("private")
    return {
        "id": "as-" + l["id"], "src": "as",
        "url": BASE + (l.get("url") or "").split("?")[0],
        "make": v.get("make") or "", "model": v.get("model") or v.get("modelGroup") or "",
        "version": (v.get("modelVersionInput") or v.get("motorTypeName") or "").strip(),
        "fuel": v.get("fuel") or "", "gear": "A" if (v.get("transmission") or "").lower().startswith("auto") else "M",
        "price": _num(t.get("price")) or pr.get("priceRaw"),
        "cond": bool(pr.get("isConditionalPrice")),
        "km": _num(t.get("mileage")), "year": y, "reg": reg.replace("-", "/") if reg else None,
        "hp": hp, "city": (loc.get("city") or "").title(), "zip": loc.get("zip") or "",
        "seller": "Privat" if private else (sel.get("companyName") or "Händler"), "private": private,
        "img": imgs[0] if imgs and isinstance(imgs[0], str) else None,
    }


def collect(log):
    """Alle Inserate im Suchgebiet; Preisbereiche werden geteilt, bis keiner mehr als 400 Treffer hat."""
    out, todo, pages = {}, [(C.QUERY["price_min"], C.QUERY["price_max"])], 0
    while todo:
        a, b = todo.pop()
        n, first = _page(a, b, 1)
        pages += 1
        if n > MAX_PAGES * 20 and b - a > 100:
            mid = (a + b) // 2
            todo += [(a, mid), (mid + 1, b)]
            continue
        rows = list(first)
        for p in range(2, min(MAX_PAGES, -(-n // 20)) + 1):
            time.sleep(C.SLEEP)
            rows += _page(a, b, p)[1]
            pages += 1
        for l in rows:
            try:
                r = parse_listing(l)
            except Exception:  # noqa: BLE001
                continue
            if C.GC_ZIP.match(r["zip"] or ""):
                out[r["id"]] = r
        log(f"AutoScout24 {a}–{b} €: {n} Treffer")
    log(f"AutoScout24: {len(out)} Inserate auf Gran Canaria, {pages} Seiten")
    return out


_CASH = re.compile(r"contado[^0-9]{0,40}(\d{1,2}[.\s]?\d{3})", re.I)


def parse_detail(pp, price):
    d = pp.get("listingDetails") or {}
    v = d.get("vehicle") or {}
    desc = re.sub(r"<[^>]+>", " ", d.get("description") or "")
    cash = None
    for m in _CASH.finditer(desc):
        x = _num(m.group(1))
        if price and price - 300 <= x <= price + 6000:
            cash = x
            break
    eq = json.dumps(v.get("equipment") or {}, ensure_ascii=False)
    return {
        "cash": cash, "color": v.get("bodyColor") or None,
        "hp": _num(v.get("powerInHp")) or None,
        "carplay": bool(C.CARPLAY.search(eq + " " + desc)),
        "owners": _num(v.get("noOfPreviousOwners")),
        "accident": v.get("hadAccident"),
        "gearbox": v.get("transmissionType") or None,
        "length": _num(v.get("totalLength")),
        "seats": _num(v.get("numberOfSeats")),
        "upholstery": v.get("upholstery") or None,
        "eq_known": bool(v.get("equipment")),
    }


def detail(url, price):
    return parse_detail(_next_data(get(url).text), price)
