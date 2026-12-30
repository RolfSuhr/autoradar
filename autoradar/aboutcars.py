"""AboutCars (Fuerteventura/Lanzarote): Sitemap + Inseratsseiten (die Liste zeigt automatisch nur 10 Autos)."""
import html as H, re, time
from . import config as C, rules
from .net import get
from .webdata import fin, fits, gear, locs, num, record, tail, text

BASE = "https://aboutcars.es"


def parse_page(h, url):
    """→ Datensatz oder None (verkauft)."""
    stick = re.findall(r'class="(\w+) (?:header)?carsticker"', h)[:3]
    if "sold" in stick:
        return None
    px = dict(re.findall(r"\b(make|model|year|postal_code|transmission|fuel_type|exterior_color): '([^']*)'", h))
    ft = {H.unescape(k): text(v) for k, v in re.findall(r'alt="([^"]+)"\s*/?>\s*<p>(.*?)</p>', h, re.S)}
    name = re.sub(r"\s+", " ", H.unescape((re.search(r'<h1[^>]*data-name="([^"]*)"', h) or ["", ""])[1]))
    info = text((re.search(r'class="car-extra-info">(.*?)</div>', h, re.S) or ["", ""])[1])
    head = num((re.search(r'class="current-price">([^<]+)<', h) or ["", ""])[1])
    cash = num((re.search(r"precio al contado:?\s*([\d. ]+)", info, re.I) or ["", ""])[1]) or head
    finp = num((re.search(r"precio financiado:?\s*([\d. ]+)", info, re.I) or ["", ""])[1])
    where = (re.search(r"disponible en ([A-Za-zÁÉÍÓÚÑáéíóúñ ]+?)(?: PRECIO| Precio|[.,!✓]|$)", info) or ["", ""])[1].strip()
    seats = num((re.search(r"<li>\s*(\d) plazas", h) or ["", ""])[1])
    img = re.search(r'property="og:image" content="(https://[^"]+)"', h)
    y = num(ft.get("year") or px.get("year"))
    make, model = px.get("make", ""), px.get("model", "")
    return record(
        "ac", url.rstrip("/").rsplit("/", 1)[-1], url=url, make=make, model=model,
        version=tail(name, make, model), fuel=ft.get("fuel") or px.get("fuel_type", ""),
        gear=gear(ft.get("gear") or px.get("transmission")), **fin(cash, finp), km=num(ft.get("km")), year=y, reg=str(y or ""),
        hp=num(ft.get("kw")), color=ft.get("color") or px.get("exterior_color"), seats=seats, city=where, zip=px.get("postal_code", ""),
        island=C.island_by_city(where) or C.island(px.get("postal_code")), seller="AboutCars", img=img.group(1) if img else None,
        flags=rules.scan_text(info)[1], carplay=bool(C.CARPLAY.search(h)), eq_known=True, reserved="reserved" in stick)


def collect(log, st=None):
    out, urls = {}, [u for u in locs(get(f"{BASE}/cars-sitemap.xml").text) if "/es/cars/" in u]
    for u in urls:
        time.sleep(C.PAUSE)
        r = parse_page(get(u).text, u)
        if r and fits(r):
            out[r["id"]] = r
    log(f"AboutCars: {len(urls)} Autos, {len(out)} passende")
    return out
