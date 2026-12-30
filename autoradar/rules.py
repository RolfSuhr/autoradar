"""Kriterien prüfen (hart → „passt nicht“), Wünsche (weich → Hinweis), Motor-Hinweise, Warnungen."""
import re
from . import config as C

STELLANTIS = {"peugeot", "citroen", "citroën", "opel", "ds", "fiat", "jeep"}


def _num(s):
    d = re.sub(r"[^\d]", "", str(s or ""))
    return int(d) if d else None


def scan_text(text, price=None):
    """Inseratstext → (barpreis, warnbegriffe)."""
    t = re.sub(r"<[^>]+>", " ", text or "")
    cash = None
    for m in C.CASH.finditer(t):
        x = _num(m.group(1))
        if x and (not price or price - 300 <= x <= price + 8000) and 1000 <= x <= 100000:
            cash = x
            break
    neg = any(m["rent"] for m in C.NEGATED.finditer(t))
    t = C.NEGATED.sub(" ", t)
    rent = [C.RENT_YES] if C.RENTAL.search(t) else [C.RENT_NO] if neg else []
    return cash, rent + [label for rx, label in C.RED_FLAGS if rx.search(t)]


def _txt(r):
    return f"{r.get('model','')} {r.get('version','')}"


# Strukturelle Ausschlussgründe (fest); Preis, Baujahr, Marke und Sitze stellt die Webseite ein
FAIL_TEXT = {
    "price": "über Budget (bar)", "age": "zu alt", "brand": "andere Marke", "seats": "zu wenige Sitze",
    "body": "Kastenwagen, zu lang oder zu klein", "kombi": "Kombi/Langversion (über 4,50 m)",
    "ev": "Elektroauto", "sauger": "Saugmotor", "weakhybrid": "schwacher Hybrid", "reserved": "reserviert",
}
AUTO = re.compile(r"\b(dsg\d?|s-?tronic|edc|cvt|e-?cvt|dct|eat\d?|at\d|aut\.?|autom[aá]tic[oa]?|automatic|tiptronic|"
                  r"steptronic|powershift|ivt|amt|ecvt|e-?shift)\b", re.I)
FULL_HYBRID = re.compile(r"\b(\d{3}h|e:hev|i-mmd|hev|phev|plug-?in|e-?hybrid|full hybrid|e-?tech (full )?h[ií]brid|"
                         r"e-?tech 1[45]\d|h[ií]brido enchufable)\b", re.I)


def clean_seats(seats):
    """AutoScout-Feeds mancher Händler melden 2 (oder 3) Sitze für normale Fünfsitzer → als unbekannt werten."""
    return seats if seats and seats >= 4 else None


def infer_gear(r):
    """Getriebe aus der Versionsbezeichnung (DSG, EDC, CVT …); Vollhybride sind immer Automatik."""
    t = _txt(r)
    if AUTO.search(t) or (FULL_HYBRID.search(t) and not re.search(r"mhev|mild", t, re.I)):
        return "A"
    return r.get("gear")


def fails(r):
    """Feste Ausschlussgründe als Codes (siehe FAIL_TEXT)."""
    f, t = [], _txt(r)
    model = (r.get("model") or "").strip()
    if C.BULLI.match(model):
        pass  # Bulli erlaubt
    elif C.BAD_MODELS.match(model):
        f.append("body")
    elif C.BAD_VERSION.search(t) and not C.SHORT_ESTATE.match(model):
        f.append("kombi")
    fuel = (r.get("fuel") or "").lower()
    if "eléctr" in fuel or "electric" in fuel:
        f.append("ev")
    elif C.HYBRID.search(t) or "híbr" in fuel or "hybrid" in fuel:
        if r.get("hp") and r["hp"] < C.WEAK_HYBRID_HP:
            f.append("weakhybrid")
    elif (not C.TURBO.search(t) and C.SAUGER.search(t)) or \
            (re.search(r"puretech", t, re.I) and r.get("hp") and r["hp"] < 90):  # PureTech 68–83 PS ohne Turbo
        f.append("sauger")
    if r.get("reserved"):
        f.append("reserved")
    return f


def check(r, cy, price=None):
    """Standard-Kriterien → (passt, codes). price = Barpreis (bekannt oder geschätzt)."""
    K, why = C.CRIT, fails(r)
    if (price or r.get("cash") or r.get("price") or 0) > K["price_max"]:
        why.insert(0, "price")
    if (r.get("year") or 0) < cy - K["max_age"]:
        why.insert(0, "age")
    if (r.get("make") or "").lower() not in C.MAKES:
        why.append("brand")
    if r.get("seats") and r["seats"] < K["seats_min"]:
        why.append("seats")
    return not why, why


def wishes(r):
    """Weiche Kriterien: nur Hinweis, kein Ausschluss."""
    w = []
    if r.get("eq_known") and not r.get("carplay"):
        w.append("CarPlay/Android Auto nicht in der Ausstattung – nachfragen")
    elif not r.get("carplay"):
        w.append("CarPlay unbekannt – nachfragen")
    if r.get("color") and C.DARK.search(r["color"]):
        w.append(f"dunkle Farbe ({r['color']}) – Wunsch war hell")
    if r.get("upholstery") and C.LEATHER.search(r["upholstery"]):
        w.append(f"Polster: {r['upholstery']} – Wunsch war Stoff")
    if r.get("gear") == "A" and not r.get("hill"):
        w.append("Automatik: Berganfahrhilfe und manuelle Gasse/Motorbremse prüfen")
    return w


def notes(r):
    """Bekannte Schwachstellen und Kaufhinweise."""
    mk, t, y = (r.get("make") or "").lower(), _txt(r).lower(), r.get("year") or 0
    n = []
    if r.get("rent") == 1:
        n.append(f"vermutlich Ex-Mietwagen: {r['fleet']} gleiche Autos " + (f"von {r['year']} beim selben Händler" if r.get("fleet_own")
                 else f"mit Zulassung {r['reg']} auf dem Markt") + " – nachfragen")
    elif r.get("rent") == -1:
        n.append("laut Inserat nie Mietwagen gewesen")
    petrol = (r.get("fuel") or "").lower().startswith("gasol") and not C.HYBRID.search(t)
    if mk in STELLANTIS and re.search(r"puretech|\bpt ?\d{2,3}|1\.2 ?t|turbo 1[03]0|1\.2.*(100|110|130|136)", t) and "hybrid" not in t \
            and not re.match(r"astra", t):
        n.append("1.2 PureTech: Zahnriemen läuft in Öl – Wechselnachweis/Zustand prüfen")
    elif mk in {"peugeot", "citroen", "citroën", "ds"} and petrol and 75 <= (r.get("hp") or 0) <= 136 \
            and not re.search(r"\bvti\b|\bthp\b|1\.[06]\b|^(c1|108)\b", t):
        n.append("vermutlich 1.2 PureTech (Zahnriemen läuft in Öl) – Motor und Wechselnachweis erfragen")
    if mk in STELLANTIS and re.search(r"1\.5.*(bluehdi|hdi)|bluehdi 1[01]0|bluehdi 130", t) and y <= 2023:
        n.append("1.5 BlueHDi: Steuerkette – Stellantis-Sonderkulanz (Bj. 10/2017–01/2023) und AdBlue prüfen")
    if mk == "ford" and re.search(r"\b1\.0", t) and not re.search(r"mhev|h[ií]brid|hybrid", t):
        n.append("1.0 EcoBoost: je nach Version Zahnriemen in Öl (bekannte Motorschäden) oder Kette – per Fahrgestellnummer klären")
    if mk == "renault" and re.search(r"1\.2 ?tce|tce 1[23]0|energy tce (88|97) ?kw", t) and y <= (2019 if "energy" in t else 2018):
        n.append("1.2 TCe (H5Ft): Ölverbrauch prüfen")
    if re.search(r"\bdsg\b|dsg7|s ?tronic", t) and re.search(r"1\.0|1\.5|1\.4", t):
        n.append("DSG7 (trocken): Kupplung bei Bergfahrten verschleißanfällig – Probefahrt am Berg")
    if re.search(r"phev|plug|enchuf|e-?hybrid|ehybrid", t):
        n.append("Plug-in-Hybrid: aufwendige Technik, Akkuzustand prüfen")
    if r.get("km") is None:
        n.append("Kilometerstand steht nicht im Inserat – nachfragen, daher keine Deal-Bewertung")
    if r.get("multi"):
        n.append("mehrere gleiche Autos im Angebot – Farbe, Baujahr und km je Auto erfragen")
    if r.get("trade"):
        n.append("Preis gilt nur mit Finanzierung und Inzahlungnahme (entrega de vehículo) – Barpreis erfragen")
    elif r.get("cond") and not r.get("cash"):
        n.append("Preis gilt nur mit Finanzierung – Barpreis erfragen")
    if r.get("private") or (r.get("src") == "wp" and not r.get("dealer_hint")):
        n.append("Privatkauf: +5,5 % Steuer (ITP, Modelo 620)")
    return n


def warnings(r, cy):
    """Warnbegriffe aus dem Text + auffällige km-Baujahr-Kombinationen."""
    w = list(r.get("flags") or [])
    y, km = r.get("year") or 0, r.get("km")
    if not y or km is None:
        return w
    age = max(0.5, cy - y + 0.5)
    per = km / age
    f = lambda n: f"{n:,.0f}".replace(",", ".")  # noqa: E731
    if y >= cy - 1 and km > 50000:
        w.append(f"{f(km)} km bei Baujahr {y} – unplausibel")
    elif per > 35000:
        w.append(f"sehr viel gefahren: ~{f(per)} km/Jahr (Mietwagen/Taxi?)")
    if km <= 1 and y <= cy - 1:
        w.append("km-Angabe fehlt oder 0 – nachfragen")
    elif y <= cy - 3 and km < 2000 * age and km < 10000:
        w.append(f"auffällig wenig km ({f(km)} in {int(age)} Jahren) – Tacho/Daten prüfen")
    return w
