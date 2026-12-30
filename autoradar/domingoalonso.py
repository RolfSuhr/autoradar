"""Domingo Alonso Ocasión: Sitemap zeigt, was da ist; Inseratsseiten nach und nach (schonend: begrenzt je Lauf).
Der Preis der Seite ist der Barpreis, „Descuento al financiar“ geht davon ab."""
import hashlib, json, re, time
from . import config as C
from .net import get
from .rules import AUTO
from .store import days_since, now_iso
from .webdata import fin, fits, gear, locs, num, record, tail, text

MAP = "https://domingoalonsoocasion.com/sitemap-externas.xml"
BIKES = re.compile(r"\.com/(benelli|cfmoto|ducati|honda-motos|kawasaki|kymco|mv-agusta|qjmotor|royal-enfield|silence|sym|"
                   r"triumph|voge|yamaha|zontes)/")
BIKE = re.compile(r"^(x-?adv|adv|forza|sh ?\d|pcx|nc ?\d|cbr?\s?\d|crf|africa|transalp|gold ?wing)", re.I)  # stehen auch unter /honda/
FUEL = {"gasoline": "Gasolina", "diesel": "Diésel", "electric": "Eléctrico", "hybrid": "Híbrido", "lpg": "GLP"}
PER_RUN, FRESH, RETRY = 350, 7, 30  # Seiten je Lauf; passende nach 7, unpassende (zu teuer/alt) nach 30 Tagen neu
_LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S)


def key(url):
    return hashlib.sha1(url.encode()).hexdigest()[:10]


def parse_page(h, url):
    """→ Datensatz oder None (Motorrad)."""
    d = next((x for x in (json.loads(s) for s in _LD.findall(h)) if isinstance(x, dict) and x.get("@type") == "Car"), None)
    if not d:
        raise ValueError("keine Fahrzeugdaten")
    val = lambda k: (d.get(k) or {}).get("value") if isinstance(d.get(k), dict) else d.get(k)  # noqa: E731
    t, off = text(h), d.get("offers") or {}
    cash, less = num(off.get("price")), num((re.search(r"Descuento al financiar\s*-\s*([\d.]+)", t) or ["", ""])[1])
    conf, model = (d.get("vehicleConfiguration") or "").strip(), (d.get("model") or "").strip()
    if isinstance(d.get("model"), dict):
        model = d["model"].get("name") or ""
    model = model or conf.split(" ")[0]
    if BIKE.match(model):
        return None
    reg, img = d.get("dateVehicleFirstRegistered") or "", d.get("image")
    fuel, box = str(d.get("fuelType") or ""), (re.search(r"Características Combustible .{0,120}? Cambio (\S+)", t) or ["", ""])[1]
    return record(
        "da", key(url), url=url, make=((d.get("brand") or {}).get("name") or "").title(), model=model,
        version=tail(conf, model, (d.get("brand") or {}).get("name")), fuel=FUEL.get(fuel.lower(), fuel),
        gear=gear(str(d.get("vehicleTransmission")).rsplit("/", 1)[-1]) or gear(box) or ("A" if AUTO.search(box) else None),
        **fin(cash, cash - less if cash and less else None), km=num(val("mileageFromOdometer")),
        year=int(reg[:4]) if reg[:4].isdigit() else None, reg=f"{reg[5:7]}/{reg[:4]}" if len(reg) >= 7 else None,
        hp=num(((d.get("vehicleEngine") or {}).get("enginePower") or {}).get("value")), color=d.get("color"), seller="Domingo Alonso Ocasión",
        img=(img[0] if isinstance(img, list) and img else img) or None, reserved="InStock" not in str(off.get("availability")))


def collect(log, st):
    urls = {key(u): u for u in locs(get(MAP).text) if u.count("/") >= 4 and not BIKES.search(u)}
    base = set(st.cache.setdefault("da_base", sorted(urls)))  # beim ersten Lauf schon online → später nicht „neu“
    seen = {k: v for k, v in (st.cache.get("da") or {}).items() if k in urls}  # Seite → [gelesen am, passt]
    out = {i: dict(r) for i, r in st.items.items() if r["src"] == "da" and not r.get("gone") and i[3:] in urls}

    def wait(k):
        """Tage, bis eine Seite wieder dran ist."""
        return FRESH if f"da-{k}" in out else RETRY if k in seen and not seen[k][1] else 0

    due = sorted((seen[k][0] if k in seen else "", k) for k in urls if k not in seen or days_since(seen[k][0]) >= wait(k))
    ok = err = 0
    for _, k in due[:PER_RUN]:
        time.sleep(C.PAUSE)
        try:
            r = parse_page(get(urls[k]).text, urls[k])
        except Exception as e:  # noqa: BLE001
            err += 1
            if re.search(r"HTTP 4(04|10)", str(e)):
                seen[k] = [now_iso(), False]  # weg, obwohl noch in der Sitemap
            if err >= 15 and ok == 0:
                raise RuntimeError(f"Inseratsseiten nicht lesbar ({e})") from e
            continue
        ok += 1
        seen[k] = [now_iso(), bool(r) and fits(r)]
        out.pop(f"da-{k}", None)
        if seen[k][1]:
            out[r["id"]] = dict(r, bulk=k in base)
    st.cache["da"] = seen
    log(f"Domingo Alonso: {len(urls)} Autos in der Sitemap, {ok} Seiten gelesen, {err} Fehler, "
        f"{max(0, len(due) - PER_RUN)} warten, {len(out)} passende")
    return out
