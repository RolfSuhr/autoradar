"""Flexicar: eigener Bestand. Jede Seite zeigt höchstens 12 Autos, Blättern geht nur mit Skript →
Provinz-, Filial-, Kraftstoff-, Marken- und Modellseiten aus den Sitemaps; bekannte Autos, die dort fehlen, einzeln nachsehen."""
import time
from . import config as C
from .net import get
from .webdata import fin, fits, gear, locs, next_data, num, record

BASE = "https://www.flexicar.es"
PROVS = ("coches-las-palmas", "coches-santa-cruz-tenerife")
RECHECK = 200  # höchstens so viele Einzelprüfungen je Lauf


def parse_item(v, shops=None):
    name, y, mo = v.get("carDealership") or "", v.get("year"), v.get("month")
    z = str(((shops or {}).get(v.get("carDealershipSlug")) or {}).get("zipCode") or "")
    return record(
        "fx", v["id"], url=f"{BASE}/coches-ocasion/{v['slug']}/", make=v.get("brand") or "", model=v.get("model") or "",
        version=v.get("version") or "", fuel=v.get("fuel") or "", gear=gear(v.get("transmission")),
        **fin(num(v.get("cashPrice") or v.get("price")), num(v.get("price"))), km=num(v.get("km")), year=y,
        reg=f"{int(mo):02d}/{y}" if mo else str(y or ""), hp=num(v.get("hp")), color=v.get("color"), seats=num(v.get("seats")),
        city=name, zip=z, island=C.island(z) or C.island_by_city(name), seller=f"Flexicar {name}".strip(),
        img=v.get("image") or (v.get("images") or [None])[0], reserved=bool(v.get("reserved")))


def collect(log, st=None):
    seen, shops, pages, total = {}, {}, 0, 0
    maps = {k: [u for u in locs(get(f"{BASE}/sitemap-{k}.xml").text) if any(f"/{p}/" in u for p in PROVS)]
            for k in ("provincia", "combustible", "transmision", "carroceria", "km0", "marca-provincia", "marca-modelo-provincia")}
    marca, modelo = maps.pop("marca-provincia"), maps.pop("marca-modelo-provincia")

    def page(url):
        nonlocal pages
        time.sleep(C.PAUSE)
        p = next_data(get(url).text)
        pages += 1
        for d in p.get("dealerships") or []:
            shops[d.get("value")] = d
        rows = p.get("initialVehicles") or []
        seen.update((v["id"], v) for v in rows)
        return p.get("countVehicles") or 0, len(rows)

    for u in {u for us in maps.values() for u in us} - {f"{BASE}/{p}/segunda-mano/" for p in PROVS}:
        page(u)
    for prov in PROVS:
        total += page(f"{BASE}/{prov}/segunda-mano/")[0]
        for b in [u for u in marca if f"/{prov}/" in u]:
            n, k = page(b)
            if n > k:
                for m in [u for u in modelo if u.startswith(b.split(prov)[0]) and f"/{prov}/" in u]:
                    page(m)
    out = {}
    for v in seen.values():
        r = parse_item(v, shops)
        if fits(r) and (r["island"] or C.CANARY_ZIP.match(r["zip"])):
            out[r["id"]] = r
    old = [r for r in st.items.values() if r["src"] == "fx" and not r.get("gone") and r["id"] not in out] if st else []
    back = 0
    for o in old[:RECHECK]:  # nicht auf den Listenseiten: Inseratsseite noch da?
        time.sleep(C.PAUSE)
        try:
            r = parse_item(next_data(get(o["url"]).text)["vehicle"], shops)
        except Exception:  # noqa: BLE001 – 404 = weg
            continue
        if r["id"] == o["id"] and fits(r):
            out[r["id"]] = r
            back += 1
    log(f"Flexicar: {len(seen)} von {total} Autos auf {pages} Seiten gesehen, {back} einzeln bestätigt, {len(out)} passende")
    return out


def parse_detail(v):
    eq = " ".join(str(x) for k in ("extras", "security", "confort", "multimedia", "interior", "exterior") for x in v.get(k) or [])
    y, mo = v.get("year"), v.get("month")
    return dict(seats=num(v.get("seats")), hp=num(v.get("hp")), color=v.get("color"), reg=f"{int(mo):02d}/{y}" if mo else None,
                eq_known=bool(eq), carplay=bool(C.CARPLAY.search(eq)), hill=bool(C.HILL.search(eq)))


def detail(r):
    return parse_detail(next_data(get(r["url"]).text)["vehicle"])
