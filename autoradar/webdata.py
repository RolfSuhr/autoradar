"""Gemeinsame Helfer der Sammler: eingebettetes JSON, Zahlen, Text, einheitlicher Datensatz."""
import html as H, json, re
from . import config as C

_ND = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
_NF = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
_DP = re.compile(r'data-page="([^"]+)"')
_LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
MONTHS = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre "
                                          "octubre noviembre diciembre".split())}


def next_data(html):
    """Next.js (alt): pageProps aus __NEXT_DATA__."""
    m = _ND.search(html)
    if not m:
        raise ValueError("kein __NEXT_DATA__ (Seitenformat geändert oder blockiert)")
    return json.loads(m.group(1))["props"]["pageProps"]


def flight(html):
    """Next.js (neu): Text aller self.__next_f-Häppchen."""
    return "".join(json.loads(m) for m in _NF.findall(html))


def inertia(html):
    """Laravel/Inertia: props aus data-page."""
    m = _DP.search(html)
    if not m:
        raise ValueError("kein data-page (Seitenformat geändert oder blockiert)")
    return json.loads(H.unescape(m.group(1)))["props"]


def pluck(s, key):
    """JSON-Wert direkt hinter key."""
    i = s.find(key)
    if i < 0:
        raise ValueError(f"{key} fehlt (Seitenformat geändert oder blockiert)")
    return json.JSONDecoder().raw_decode(s[i + len(key):].lstrip())[0]


def locs(xml):
    """Adressen aus einer Sitemap."""
    return [H.unescape(u) for u in _LOC.findall(xml)]


def num(s):
    """„17.900,00 €“ → 17900, „68 000 km“ → 68000, 12450.0 → 12450."""
    if isinstance(s, (int, float)):
        return int(s)
    d = re.sub(r"[^\d]", "", re.sub(r",\d{1,2}(?!\d)", "", str(s or "")))
    return int(d) if d else None


def text(html):
    """HTML → Text ohne Tags, Skripte und Mehrfach-Leerzeichen."""
    t = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", html or "", flags=re.S | re.I)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def tail(title, *lead):
    """Marke, Modell und Füllwörter vorn abschneiden („Seat IBIZA 5p.IBIZA 1.0 TSI“ → „1.0 TSI“)."""
    words = "|".join(re.escape(x) for x in sorted({x for x in lead if x}, key=len, reverse=True))
    rx = re.compile(rf"(?:(?:{words}|nuev[oa]s?|new)(?=$|[\s|/\-]|\.(?!\d))|\dp\.|[\s|/\-]+|\.(?!\d))", re.I)
    t = title or ""
    while (m := rx.match(t)) and m.end():
        t = t[m.end():]
    return t.strip() or (title or "").strip()


def gear(s):
    s = (s or "").strip().lower()
    return "A" if re.match(r"auto|semi|secuen|cvt|dsg|dct", s) else "M" if s.startswith("man") else None


def fin(cash, financed):
    """Barpreis + Finanzierungspreis → price (beworben), cash, cond."""
    f = financed if financed and cash and financed < cash else None
    return dict(price=f or cash, cash=cash, cond=bool(f))


def record(src, key, **kw):
    r = dict(id=f"{src}-{key}", src=src, url="", make="", model="", version="", fuel="", gear=None, price=None, cash=None,
             cond=False, flags=[], km=None, year=None, reg=None, hp=None, color=None, seats=None, city="", zip="",
             island=None, seller="Händler", private=False, img=None, listed=None, reserved=False)
    r.update(kw)
    return r


def fits(r):
    """Grobe Grenzen der Abfrage: Preis (beworben) und Baujahr."""
    return bool(r.get("price")) and r["price"] <= C.QUERY["price_max"] and (r.get("year") or 0) >= C.QUERY["year_min"]
