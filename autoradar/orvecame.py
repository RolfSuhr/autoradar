"""Orvecame (Grupo Cabrera Medina, dazu Ex-Mietwagen von Cicar): Gebrauchte, Km 0, Vorführ- und Neuwagen.
Die Seite nennt keinen Kilometerstand; Preise sind Barpreise inkl. IGIC, Zulassung/Umschreibung."""
import html as H, re
from datetime import date
from . import config as C
from .net import get
from .webdata import MONTHS, fin, fits, gear, num, record, tail, text

BASE = "https://www.orvecame.com/"
TYPES = {"O": None, "K": "Km 0", "P": "Vorführwagen", "N": "Neuwagen"}
_CARD = re.compile(r'id="elemento_((?:oferta|grupo)\d+)"(.*?</h4>)', re.S)
_FIELD = re.compile(r'<p class="lead[^"]*">\s*([^<]+?)\s*<br\s*/?>(.*?)</p>', re.S)
_GROUP = re.compile(r"^(varias unidades|[uú]ltimas? unidad(?:es)?) de\s+", re.I)


def _one(rx, h):
    m = re.search(rx, h, re.S)
    return m.group(1) if m else ""


def _reg(s):
    """„junio-2021“ → („06/2021“, 2021); „diciembre 1899“ = keine Angabe."""
    m = re.search(r"([a-z]+)[\s-]+(20\d{2})", s or "", re.I)
    mo = MONTHS.get(m.group(1).lower()) if m else None
    return (f"{mo:02d}/{m.group(2)}", int(m.group(2))) if mo else (None, None)


def _version(title, make, model):
    """Bezeichnung ohne Marke/Modell vorn und ohne angehängtes „115cv 6v.“ hinten."""
    return re.sub(r"\s*\+?\s*(?:\d{2,3}cv\s+\dv\.?|\dv\.\s*\d{2,3}cv)\s*$", "", tail(title, make, model, "N" + model)).strip() or title


def parse_card(key, c, kind):
    title = text(_one(r"<h3>(.*?)</h3>", c))
    zone, _, rest = re.sub(r"<br\s*/?>", "\n", _one(r"<p>(.*?)</p>", c)).partition("\n")
    color, _, day = text(rest).rpartition(".")
    reg, year = _reg(day)
    if kind == "Neuwagen":
        reg, year = None, date.today().year
    name = _GROUP.sub("", title)
    zone = text(zone).split(" - ")[-1]
    return record("ov", key, url=f"{BASE}venta-coche/{key}", make=name.split(" ")[0], model="", version=name,
                  price=num(_one(r"<h4>(.*?)</h4>", c)), km=0 if kind == "Neuwagen" else None, year=year,  # bar? → parse_detail
                  reg=reg, color=color.strip() or None, city=zone, island=C.island_by_city(zone),
                  seller="Orvecame", img=_one(r'<img src="([^"]+)"', c) or None, kind=kind, multi=key.startswith("grupo"))


def collect(log, st=None):
    out = {}
    for t, kind in TYPES.items():
        h = get(f"{BASE}buscar-coche/tipo_vehiculo={t}&zona=&uporpagina=200&pagina=1").text
        cards, total = _CARD.findall(h), num(_one(r"de <b>(\d+)</b> veh", h)) or 0
        for key, c in cards:
            r = parse_card(key, c, kind)
            if fits(r):
                out[r["id"]] = r
        log(f"Orvecame {kind or 'Gebraucht'}: {len(cards)} von {total}")
    log(f"Orvecame: {len(out)} passende Inserate")
    return out


def parse_detail(h, r):
    f = {text(k).lower(): text(v) for k, v in _FIELD.findall(h)}
    btn = lambda n: H.unescape(_one(rf'name="{n}"[^>]*?title="([^"]+)"', h)).strip()  # noqa: E731
    make, model = btn("marca"), btn("modelo")
    eq = [text(x) for x in re.findall(r'class="opcion">(.*?)</div>', h, re.S)]
    shop = _one(r"tarjetaConcesionario\">(.*?)</div>", h)
    seller = text(_one(r"<h3>(.*?)</h3>", shop))
    info = text(_one(r'info_adicional">(.*?)</div>', h))
    head, cash = num(_one(r'id="preciocantidad">([^<]+)<', h)), num(_one(r"\(\('([\d.,]+)' != '0,00'\)", h))
    need = bool(re.search(r"financ", info, re.I))  # „Oferta sujeta a financiación …“
    p = fin(cash, head) if cash and head and cash > head else dict(price=head, cash=None if need else head, cond=need)
    reg, year = _reg(f.get("fecha matriculación"))
    colors = [x for x in (re.sub(r"\s*\[.*", "", text(_one(rf'id="{i}">(.*?)</span>', h))) for i in ("chkcolor", "chkcoloresgrupo")) if x]
    d = dict(make=make, model=model, version=_version(r["version"], make, model), fuel=f.get("motor"),
             gear=gear(f.get("transmisión")), hp=num(f.get("potencia")), color=colors[0] if colors else None,
             seller=f"{seller} (Orvecame)" if seller and "orvecame" not in seller.lower() else seller,
             zip=_one(r"\b(3[58]\d{3})\b", text(shop)), eq_known=bool(eq), carplay=bool(C.CARPLAY.search(" ".join(eq))),
             hill=bool(C.HILL.search(" ".join(eq))), cash=p["cash"], cond=p["cond"],
             trade=bool(re.search(r"entrega de(l)? veh", info, re.I)),
             reserved=bool(re.search(r'id="vendido" class="[^"]*\bvendido\b', h)),
             flags=["Ex-Mietwagen (Cicar)"] if re.search("cicar", seller, re.I) else [])
    if r.get("kind") != "Neuwagen" and reg:
        d.update(reg=reg, year=year)
    return {k: v for k, v in d.items() if v not in (None, "")}


def detail(r):
    return parse_detail(get(r["url"]).content.decode("cp1252", "replace"), r)
