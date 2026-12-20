"""Kriterien prüfen, Motor-Hinweise, Warnungen."""
import re
from . import config as C

STELLANTIS = {"peugeot", "citroen", "citroën", "opel", "ds", "fiat", "jeep"}


def _txt(r):
    return f"{r.get('model','')} {r.get('version','')}"


def check(r, cy):
    """→ (passt: bool, gründe: [str]) nach den Kriterien in config.CRIT."""
    why, K = [], C.CRIT
    price = r.get("cash") or r.get("price") or 0
    if price > K["price_max"]:
        why.append("über Budget (bar)")
    if (r.get("year") or 0) < K["year_min"]:
        why.append("zu alt")
    if (r.get("km") or 0) > K["km_max"]:
        why.append("zu viele km")
    if r.get("hp") and r["hp"] < K["hp_min"]:
        why.append(f"nur {r['hp']} PS")
    if (r.get("make") or "").lower() not in C.MAKES:
        why.append("seltene Marke")
    if C.BAD_MODELS.match((r.get("model") or "").strip()):
        why.append("Modell passt nicht (Kastenwagen/zu lang/zu klein)")
    elif C.BAD_VERSION.search(_txt(r)):
        why.append("Kombi/Langversion")
    t = _txt(r)
    if "eléctr" in (r.get("fuel") or "").lower() or "electric" in (r.get("fuel") or "").lower():
        why.append("Elektroauto")
    elif not C.TURBO.search(t) and C.SAUGER.search(t):
        why.append("Saugmotor")
    if r.get("reserved"):
        why.append("reserviert")
    return not why, why


def notes(r):
    """Bekannte Schwachstellen und Hinweise zum Motor."""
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
    """Unplausible Daten."""
    w, y, km = [], r.get("year") or 0, r.get("km") or 0
    if y >= cy - 1 and km > 50000:
        w.append(f"{km:,} km bei Baujahr {y} – unplausibel".replace(",", "."))
    if y and y <= cy - 4 and km < 8000:
        w.append("sehr wenige km für das Alter – Tacho/Daten prüfen")
    return w
