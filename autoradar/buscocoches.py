"""buscocoches: HTML-Karten (Las Palmas; für Teneriffa gibt es keine Seite) – mit PVP contado/financiado."""
import html as H, re, time
from . import config as C
from .net import get

BASE = "https://www.buscocoches.com"
PAGES = ["/coches-de-segunda-mano-en-las-palmas.html"]
MONTHS = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre "
                                          "octubre noviembre diciembre".split())}
_CARD = re.compile(r'<div class="vehiclesItemWrapper">(.*?)(?=<div class="vehiclesItemWrapper">|$)', re.S)
_PRICE = re.compile(r'>([\d\.]+)\s*€</div>\s*<div class="vehiclesItemPriceLabel">([^<]+)<', re.S)


def _n(s):
    d = re.sub(r"\D", "", s or "")
    return int(d) if d else None


def _dq(html):
    """Attribute mit einfachen Anführungszeichen → doppelte (die Seite liefert class='…')."""
    return re.sub(r"=\'([^\'<>]*)\'", r'="\1"', html)


def parse_card(c):
    c = _dq(c)
    href = re.search(r'href="(/[^"]+ref(\d+)\.html)"', c)
    title = re.search(r'vehiclesItemBrandModelVersion"><b>([^<]+)</b>([^<]*)<', c)
    vals = re.findall(r'class="vehiclesItemValues">(.*?)</div>', c, re.S)
    img = re.search(r'<img src="([^"]+)"', c)
    pr = {lab.strip().upper(): _n(v) for v, lab in _PRICE.findall(c)}
    cash, fin = pr.get("PVP CONTADO"), pr.get("PVP FINANCIADO")
    v1 = [H.unescape(x).strip() for x in re.split(r"<br\s*/?>", vals[0])] if vals else []
    v2 = [H.unescape(x).strip() for x in re.split(r"<br\s*/?>", vals[1])] if len(vals) > 1 else []
    mm = re.match(r"(\w+)\s+(\d{4})", v1[0]) if v1 else None
    y, mo = (int(mm.group(2)), MONTHS.get(mm.group(1).lower())) if mm else (None, None)
    mk_md = H.unescape(title.group(1)).strip().split(" ", 1) if title else ["", ""]
    ver = H.unescape(title.group(2)).strip() if title else ""
    hp = re.search(r"\((\d+)\s*CV\)", ver, re.I)
    city = v2[1] if len(v2) > 1 else ""
    return {
        "id": "bc-" + href.group(2), "src": "bc", "url": BASE + href.group(1),
        "make": mk_md[0].title(), "model": (mk_md[1] if len(mk_md) > 1 else "").title(), "version": ver,
        "fuel": v1[1] if len(v1) > 1 else "", "gear": "A" if re.search(r"\b(aut|dsg|dct|cvt|edc)", ver, re.I) else None,
        "price": fin or cash, "cash": cash, "cond": bool(fin and cash and fin < cash), "flags": [],
        "km": _n(v2[0]) if v2 else None, "year": y, "reg": f"{mo:02d}/{y}" if mo else str(y or ""),
        "hp": int(hp.group(1)) if hp else None, "city": city, "zip": "", "prov": "35", "island": "Prov. Las Palmas",
        "seller": "Händler", "private": False, "img": (BASE + img.group(1)) if img and img.group(1).startswith("/") else None,
    }


def collect(log):
    out, pages = {}, 0
    for path in PAGES:
        p = 1
        while p <= 60:
            html = _dq(get(f"{BASE}{path}" + (f"?cp={p}" if p > 1 else "")).text)
            cards = _CARD.findall(html)
            if not cards:
                break
            for c in cards:
                try:
                    r = parse_card(c)
                except Exception:  # noqa: BLE001
                    continue
                if r["price"] and r["price"] <= C.QUERY["price_max"] and (r["year"] or 0) >= C.QUERY["year_min"]:
                    out[r["id"]] = r
            pages += 1
            if f"cp={p + 1}" not in html:
                break
            p += 1
            time.sleep(C.SLEEP + 0.6)
    log(f"buscocoches: {len(out)} passende Inserate, {pages} Seiten")
    return out
