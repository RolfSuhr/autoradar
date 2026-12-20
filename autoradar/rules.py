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
    return cash, [label for rx, label in C.RED_FLAGS if rx.search(t)]


def _txt(r):
    return f"{r.get('model','')} {r.get('version','')}"


def check(r, cy):
    """→ (passt, gründe) – nur harte Kriterien."""
    why, K, t = [], C.CRIT, _txt(r)
    model = (r.get("model") or "").strip()
    if (r.get("cash") or r.get("price") or 0) > K["price_max"]:
        why.append("über 20.000 € (bar)")
    if (r.get("year") or 0) < cy - K["max_age"]:
        why.append("10 Jahre oder älter")
    if (r.get("make") or "").lower() not in C.MAKES:
        why.append("andere Marke")
    if C.BULLI.match(model):
        pass  # Bulli erlaubt
    elif C.BAD_MODELS.match(model):
        why.append("Kastenwagen, zu lang oder zu klein")
    elif C.BAD_VERSION.search(t):
        why.append("Kombi/Langversion (über 4,50 m)")
    if r.get("seats") and r["seats"] < K["seats_min"]:
        why.append(f"nur {r['seats']} Sitze")
    fuel = (r.get("fuel") or "").lower()
    if "eléctr" in fuel or "electric" in fuel:
        why.append("Elektroauto")
    elif C.HYBRID.search(t) or "híbr" in fuel or "hybrid" in fuel:
        if r.get("hp") and r["hp"] < C.WEAK_HYBRID_HP:
            why.append(f"schwacher Hybrid ({r['hp']} PS)")
    elif not C.TURBO.search(t) and C.SAUGER.search(t):
        why.append("Saugmotor")
    if r.get("reserved"):
        why.append("reserviert")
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
    if r.get("gear") == "A":
        w.append("Automatik: Berganfahrhilfe und manuelle Gasse/Motorbremse prüfen")
    return w


def notes(r):
    """Bekannte Schwachstellen und Kaufhinweise."""
    mk, t, y = (r.get("make") or "").lower(), _txt(r).lower(), r.get("year") or 0
    n = []
    if mk in STELLANTIS and re.search(r"puretech|1\.2 ?t|turbo 1[03]0|1\.2.*(100|110|130|136)", t) and "hybrid" not in t:
        n.append("1.2 PureTech: Zahnriemen läuft in Öl – Wechselnachweis/Zustand prüfen")
    if mk in STELLANTIS and re.search(r"1\.5.*(bluehdi|hdi)|bluehdi 1[01]0|bluehdi 130", t) and y <= 2023:
        n.append("1.5 BlueHDi: Steuerkette – Stellantis-Sonderkulanz (Bj. 10/2017–01/2023) und AdBlue prüfen")
    if mk == "renault" and re.search(r"1\.2 ?tce|tce 1[23]0", t) and y <= 2018:
        n.append("1.2 TCe (H5Ft): Ölverbrauch prüfen")
    if re.search(r"\bdsg\b|dsg7|s ?tronic", t) and re.search(r"1\.0|1\.5|1\.4", t):
        n.append("DSG7 (trocken): Kupplung bei Bergfahrten verschleißanfällig – Probefahrt am Berg")
    if re.search(r"phev|plug|enchuf|e-?hybrid|ehybrid", t):
        n.append("Plug-in-Hybrid: aufwendige Technik, Akkuzustand prüfen")
    if r.get("cond") and not r.get("cash"):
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
