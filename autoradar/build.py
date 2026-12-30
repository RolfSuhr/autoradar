"""Webseite bauen: Namen vereinheitlichen, Dubletten bündeln, Barpreis, Marktwert, Hinweise → _site/."""
import argparse, json, re, shutil, statistics, unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape as xesc
from zoneinfo import ZoneInfo
import numpy as np
from . import config as C, rules
from .collect import SOURCES
from .store import State, days_since

SITE = Path(__file__).resolve().parent.parent / "site"
PAGE_URL = "https://rolfsuhr.github.io/autoradar/"
ISL = {n: i for i, n in enumerate(dict.fromkeys(n for _, n in C.ISLANDS))}  # Reihenfolge, Gran Canaria zuerst
OWN = ("ov", "op", "fx", "ar", "gt", "ac")  # eigene Händlerseiten, täglich vollständig gelesen → Haupteintrag
PREF = {**{k: 0 for k in OWN}, "as": 1, "cc": 2, "me": 3, "da": 4, "wp": 5}
SRCNAME = {k: v.name for k, v in SOURCES.items()}

# --- Namen -------------------------------------------------------------------
MAKE_CANON = {"VOLKSWAGEN": "Volkswagen", "VW": "Volkswagen", "CITROEN": "Citroën", "SKODA": "Skoda",
              "MERCEDES": "Mercedes-Benz", "MERCEDES-BENZ": "Mercedes-Benz", "MINI": "Mini", "SSANGYONG": "SsangYong",
              "DS": "DS", "DS AUTOMOBILES": "DS", "MG": "MG", "BMW": "BMW", "BYD": "BYD", "KGM": "KGM",
              "LAND ROVER": "Land Rover", "ALFA ROMEO": "Alfa Romeo"}


def _plain(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().strip()


KNOWN2 = ("LAND ROVER", "ALFA ROMEO", "MERCEDES BENZ", "ASTON MARTIN", "LYNK CO", "DS AUTOMOBILES")


def canon_make(m, model=""):
    """Marke vereinheitlichen → (Marke, Modell). „CITROEN BERLINGO“ → (Citroën, Berlingo), „Land-Rover“ → Land Rover."""
    u = re.sub(r"[-_&]+", " ", _plain(m).upper()).strip()
    u = re.sub(r"\s+", " ", u)
    if u not in MAKE_CANON and " " in u:
        two = next((k for k in KNOWN2 if u.startswith(k)), None)
        head = two or u.split(" ")[0]
        rest = u[len(head):].strip()
        if rest and (two or head in MAKE_CANON or len(head) > 2):
            u, model = head, model or rest.title()
    u = {"MERCEDES BENZ": "MERCEDES-BENZ", "LYNK CO": "LYNK & CO"}.get(u, u)
    return MAKE_CANON.get(u) or " ".join(w.capitalize() for w in u.split()), model


def mkey(r):
    """Modell-Schlüssel ohne Groß-/Kleinschreibung, Akzente und Satzzeichen (Citroën/CITROEN, i20/I20 → gleich)."""
    mk = _plain(r.get("make")).lower().replace("volkswagen", "vw")
    return f"{mk}|{re.sub(r'[^a-z0-9]', '', _plain(r.get('model')).lower())}"


def model_names(rows):
    """Je Modell-Schlüssel die häufigste Schreibweise, gemischte Groß-/Kleinschreibung bevorzugt (Polo statt POLO)."""
    c = defaultdict(Counter)
    for r in rows:
        if r.get("model"):
            c[r["mkey"]][r["model"].strip()] += 1
    return {k: max(v.items(), key=lambda kv: (kv[0] != kv[0].upper(), kv[1]))[0] for k, v in c.items()}


# --- Datensatz ---------------------------------------------------------------
NO_IMG = re.compile(r"no-disponible|coming_soon|placeholder|sin-?foto|no-?image", re.I)


def _eff(r):
    """Daten der Inseratsseite (det) übernehmen, Felder bereinigen."""
    d = r.get("det") or {}
    r = dict(r)
    for k in ("make", "model", "version", "fuel", "gear", "reg", "year", "zip", "seller", "color", "cash", "cond", "trade",
              "reserved", "hill", "owners", "accident", "upholstery", "eq_known"):
        if d.get(k) not in (None, ""):
            r[k] = d[k]
    r["make"], r["model"] = canon_make(r.get("make"), r.get("model") or "")
    r["flags"] = sorted(set((r.get("flags") or []) + (d.get("flags") or [])))
    cv = re.search(r"(\d{2,3}) ?cv\b", r.get("version") or "", re.I)
    # Mietwagen-Angaben aus den Warnungen lösen: 2 = sicher, -1 = laut Inserat nie, None = unbekannt (→ fleets)
    rent = [f for f in r["flags"] if "Mietwagen" in f]
    r["flags"] = [f for f in r["flags"] if f not in rent]
    yes = [f for f in rent if f != C.RENT_NO and "procedente" not in f]  # alte Markierung kannte keine Verneinung
    r["rent"], r["rent_txt"] = (2, yes[0]) if yes else (-1, None) if C.RENT_NO in rent else (None, None)
    r["hp"] = next((x for x in (r.get("hp"), d.get("hp"), int(cv[1]) if cv else None) if x and x < 900), None)  # „1200 cv“ = Tippfehler
    if not str(r.get("img") or "").startswith("https://") or NO_IMG.search(r["img"]):
        r["img"] = None  # Platzhalter → Bild eines anderen Inserats nehmen
    r["carplay"] = bool(d.get("carplay") or r.get("carplay"))
    r["seats"] = rules.clean_seats(d.get("seats") or r.get("seats"))
    r["gear"] = rules.infer_gear(r)
    r["mkey"] = mkey(r)
    return r


@lru_cache(None)
def _group(name):
    s = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]", " ", _plain(name).lower())).strip()
    if s in ("", "handler", "privat", "wallapop"):
        return None
    if s.startswith("gecko "):  # Filialen Lanzarote und Teneriffa mit denselben Autos
        return "gecko"
    return next((x["name"].lower() for x in C.SITES if x.get("dealer") and re.search(x["dealer"], s)), " ".join(s.split()[:2]))


def dealer(r):
    """Händler ohne Filiale („FLEXICAR LANZAROTE“ und „Flexicar“ → flexicar); None = privat oder unbekannt."""
    return None if r.get("private") or r.get("src") == "wp" else _group(r.get("seller"))


def estimate_cash(rows):
    """Barpreis schätzen, wo nur ein Finanzierungspreis bekannt ist: Aufschlag je Händler (≥ 5 Fälle), sonst Median."""
    per, allr = defaultdict(list), []
    for r in rows:
        if r.get("cash") and r.get("price") and r["cash"] > r["price"]:
            q = r["cash"] / r["price"]
            if q < 1.4:
                per[dealer(r)].append(q)
                allr.append(q)
    glob = statistics.median(allr) if allr else 1.06
    for r in rows:
        r["cest"] = False
        own = per[dealer(r)] if dealer(r) else []
        if r.get("cash"):
            r["eff"] = r["cash"]
        elif len(own) >= 5 and statistics.median(own) > 1.005:  # Händler wirbt bekanntlich mit Finanzierungspreis
            q = statistics.median(own)
        elif r.get("cond") and r.get("price"):
            q = glob
        else:
            r["eff"] = r.get("price")
            continue
        if not r.get("cash"):
            r["eff"], r["cest"], r["cest_pct"] = round(r["price"] * q, -1), True, round((q - 1) * 100)
    return glob


# --- Dasselbe Auto mehrfach inseriert → ein Eintrag ------------------------------
def _pd(a, b):
    """Kleinster relativer Preisunterschied, bar oder finanziert."""
    return min((abs(p - q) / max(p, q) for p in (a.get("price"), a.get("cash")) if p
                for q in (b.get("price"), b.get("cash")) if q), default=9)


def _compat(xs, ys):
    """Kein Widerspruch zwischen den bekannten Händlern (xs, ys = Mengen von Namen)."""
    return all(x.startswith(y) or y.startswith(x) for x in xs for y in ys)


def _same(a, b, xs, ys):
    """Gleicher km-Stand (±2), gleiche Marke und gleiches Baujahr sind schon geprüft; xs, ys = Händler der beiden Gruppen.
    Runde km-Stände (72.000) sagen wenig aus: dann nur bei gleichem Modell und ohne Widerspruch beim Händler."""
    model, exact, ok, d = a["mkey"] == b["mkey"], a["km"] == b["km"], _compat(xs, ys), _pd(a, b)
    if a["src"] == b["src"]:  # Filialen, doppelt eingestellt
        return model and d <= 0.02 and (a["src"] == "wp" or dealer(a) == dealer(b))
    if any(r["km"] < 500 or r["km"] % 500 == 0 for r in (a, b)):
        return model and ok and d <= 0.03
    return d <= 0.10 and (model and (ok or exact) or exact and ok)


def bundle(rows):
    """Gruppen bilden: (1) gleicher km-Stand über alle Portale, (2) km ±150 beim gleichen Händler auf verschiedenen Seiten,
    (3) dasselbe Sammelangebot auf mehreren Inseln. → Liste der Gruppen (aktive Inserate)."""
    act = [r for r in rows if not r.get("gone")]
    par = {r["id"]: r["id"] for r in act}
    who = {r["id"]: {dealer(r)} - {None} for r in act}

    def root(i):
        while par[i] != i:
            par[i] = i = par[par[i]]
        return i

    def join(a, b):
        x, y = root(a["id"]), root(b["id"])
        if x != y:
            par[y] = x
            who[x] = who[x] | who[y]

    def groups():
        g = defaultdict(list)
        for r in act:
            g[root(r["id"])].append(r)
        return list(g.values())

    by = defaultdict(list)
    for r in act:
        if r.get("multi"):
            by[("multi", r["src"], r["mkey"], r.get("version"), r["price"])].append(r)
        elif r.get("year") and r.get("km") is not None and r.get("price"):
            by[(r["mkey"].split("|")[0], r["year"])].append(r)
    for k, xs in by.items():
        if k[0] == "multi":
            for x in xs[1:]:
                join(xs[0], x)
            continue
        xs.sort(key=lambda r: r["km"])
        for i, a in enumerate(xs):
            for b in xs[i + 1:]:
                if b["km"] - a["km"] > 2:
                    break
                x, y = root(a["id"]), root(b["id"])
                if x != y and _same(a, b, who[x], who[y]):
                    join(a, b)
    near = defaultdict(list)
    for g in groups():
        d = next((dealer(r) for r in g if dealer(r)), None)
        if d and g[0].get("km") is not None and g[0].get("year"):
            near[(d, g[0]["mkey"], g[0]["year"])].append(g)
    for gs in near.values():
        pairs = sorted(((abs(g[0]["km"] - h[0]["km"]), i, j) for i, g in enumerate(gs) for j, h in enumerate(gs[:i])
                        if abs(g[0]["km"] - h[0]["km"]) <= 150 and not {r["src"] for r in g} & {r["src"] for r in h}
                        and min(_pd(a, b) for a in g for b in h) <= 0.02))
        used = set()
        for _, i, j in pairs:
            if not {i, j} & used:
                used |= {i, j}
                join(gs[i][0], gs[j][0])
    return groups()


FILL = ("cash", "color", "hp", "seats", "gear", "fuel", "img", "version", "zip", "city", "upholstery", "owners", "accident", "hill")


def twins(rows):
    """Verschwundene Inserate, deren Auto auf einer anderen Seite noch steht: nicht verkauft → dem aktiven Eintrag zuordnen."""
    by, act = {r["id"]: r for r in rows}, defaultdict(list)
    for r in rows:
        if not r.get("gone") and r.get("km") is not None:
            act[(r["mkey"].split("|")[0], r.get("year"), r["km"])].append(r)
    for r in rows:
        if not r.get("gone") or r.get("km") is None or not r.get("price"):
            continue
        for a in (a for d in (0, 1, -1, 2, -2) for a in act.get((r["mkey"].split("|")[0], r.get("year"), r["km"] + d), ())):
            if a.get("price") and _same(r, a, {dealer(r)} - {None}, {dealer(a)} - {None}):
                p = by[a.get("dup") or a["id"]]
                r["dup"] = p["id"]
                p["prev"] = list(dict.fromkeys((p.get("prev") or []) + [r["id"], *(r.get("prev") or [])]))
                if (r.get("first") or "9") < (p.get("first") or "9"):
                    p["first"], p["start"] = r["first"], r["start"]
                break


def dedupe(rows, since=None):
    """Je Gruppe ein Haupteintrag (eigene Händlerseite vor AutoScout24 vor den übrigen), Lücken aus den anderen gefüllt."""
    since = since or {}
    for r in rows:
        r["start"] = bool(r.get("bulk")) or (r.get("first") or "")[:10] <= since.get(r["src"], "")
        r["isls"] = [r["island"]] if r.get("island") else []
    for g in bundle(rows):
        if len(g) < 2:
            continue
        g.sort(key=lambda x: (PREF.get(x["src"], 9), not x.get("cash"), ISL.get(x.get("island"), 9), x.get("first") or "", x["id"]))
        a, rest = g[0], g[1:]
        for c in rest:
            c["dup"] = a["id"]
            for k in FILL:
                if a.get(k) in (None, "") and c.get(k) not in (None, ""):
                    a[k] = c[k]
                    if k == "cash":
                        a["cash_src"] = SRCNAME.get(c["src"])
        also = {}
        for c in rest:  # gleiche Seite, gleiche Filiale, gleicher Preis → nur einmal nennen
            e = dict(src=SRCNAME.get(c["src"], c["src"]), url=c["url"], price=c["price"], cash=c.get("cash"),
                     where=c.get("city") or c.get("island"))
            also.setdefault((e["src"], e["where"], e["cash"] or e["price"]), e)
        a["also"] = list(also.values())[:8]
        a["prev"] = list(dict.fromkeys((a.get("prev") or []) + [x for c in rest for x in [c["id"], *(c.get("prev") or [])]]))
        if _plain(a.get("model")).lower() in ("", "otros", "otro", "other"):
            m = next((r for r in g if _plain(r.get("model")).lower() not in ("", "otros", "otro", "other")), a)
            a["model"], a["mkey"] = m["model"], m["mkey"]
        a["flags"] = sorted({f for r in g for f in r.get("flags") or []})
        for k in ("carplay", "eq_known", "reserved"):
            a[k] = any(r.get(k) for r in g)
        a["rent"] = max((r["rent"] for r in g if r.get("rent")), default=None)
        a["rent_txt"] = next((r["rent_txt"] for r in g if r.get("rent_txt")), None)
        if len(a.get("reg") or "") < 7:
            a["reg"] = next((r["reg"] for r in g if len(r.get("reg") or "") == 7), a.get("reg"))
        a["listed"] = min((r["listed"] for r in g if r.get("listed")), default=None)
        old = min(g, key=lambda r: r.get("first") or "9")
        a["first"], a["start"] = old.get("first"), old["start"]
        a["hist"] = max((r.get("hist") or [] for r in g), key=len)
        isl = sorted({r["island"] for r in g if r.get("island")}, key=lambda x: (ISL.get(x, 9), x))
        own = [r["island"] for r in g if r["src"] in OWN and r.get("island") and not r.get("multi")]
        a["isls"] = own[:1] or [x for x in isl if not x.startswith("Prov.")] or isl
        if not a.get("island") or a["island"] not in a["isls"]:
            a["island"] = (a["isls"] or [None])[0]
    twins(rows)
    # Händler ohne Standort am Auto: die Inseln, auf denen er sonst inseriert (mind. jedes fünfte Inserat)
    per = defaultdict(Counter)
    for r in rows:
        if r.get("island") and not r.get("gone") and not r["island"].startswith("Prov."):
            per[dealer(r)][r["island"]] += 1
    for r in rows:
        c = per.get(dealer(r)) if dealer(r) and not r["isls"] and not r.get("dup") else None
        if c:
            r["isls"] = sorted((n for n, k in c.items() if k >= 0.2 * c.total()), key=lambda x: ISL.get(x, 9))
            r["island"] = r["isls"][0] if r["isls"] else None
    return rows


# --- Vermutliche Ex-Mietwagen ----------------------------------------------------
def fix_months(rows):
    """Manche Händler tragen immer Januar ein, wenn sie nur das Jahr angeben (Anteil über 25 % statt rund 8 %) → Monat streichen."""
    c = defaultdict(lambda: [0, 0])
    for r in rows:
        if dealer(r) and len(r.get("reg") or "") == 7:
            c[dealer(r)][0] += 1
            c[dealer(r)][1] += r["reg"].startswith("01")
    for r in rows:
        n, jan = c.get(dealer(r), (0, 0))
        if n >= 5 and jan / n > 0.25 and (r.get("reg") or "").startswith("01/"):
            r["reg"] = r["reg"][3:]


def fleets(rows, now, seen):
    """Vermieter lassen viele gleiche Autos auf einmal zu und verkaufen sie auf einmal. Als vermutlicher Ex-Mietwagen gilt ein
    Händlerauto, dessen km-Stand zur Gruppe passt (aktiv oder in den letzten 60 Tagen verschwunden), wenn
    (1) mindestens FLEET_MIN gleiche Autos (Modell, Motor, Zulassungsmonat) auf dem Markt sind oder
    (2) der Händler mindestens FLEET_SAME gleiche Autos (Ausführung, Baujahr) hat – für Inserate ohne Monat und Flotten, die
    über mehrere Monate zugelassen wurden. Kontrolle am 30.12.2026: 2017–2019 0 von 797, Privatverkäufer 0.
    seen merkt sich die größte Gruppe, falls die Flotte nach und nach abverkauft wird."""
    _fleets_month(rows, now, seen)
    g = defaultdict(list)
    for r in rows:
        ver = re.sub(r"[^a-z0-9]", "", _plain(r.get("version")).lower())
        if dealer(r) and ver and r.get("km") is not None and r.get("year") and r["mkey"].split("|")[1]:
            g[f"{dealer(r)}|{r['mkey']}|{r['year']}|{ver}"].append(r)
    for k, q in g.items():
        n, med = max(seen.get(k, 0), len(q)), statistics.median(x["km"] for x in q)
        if n >= 4:
            seen[k] = n
        low = max(5000, 7000 * (now.year - q[0]["year"] - 1 + now.month / 12))  # so jung wie möglich gerechnet
        for r in q:
            if n >= C.FLEET_SAME and not r.get("rent") and r["km"] >= low and 0.5 * med <= r["km"] <= 1.8 * med:
                r["rent"], r["fleet"], r["fleet_own"] = 1, n, True


def _fleets_month(rows, now, seen):
    """Regel 1 von fleets."""
    g = defaultdict(list)
    for r in rows:
        if len(r.get("reg") or "") == 7 and r.get("km") is not None and r["mkey"].split("|")[1]:
            g[(r["mkey"], r["reg"], (r.get("fuel") or "").lower().startswith("di"))].append(r)
    for (mk, reg, diesel), xs in g.items():
        usual = Counter(r["hp"] for r in xs if r.get("hp")).most_common(1)
        hp = lambda r: r.get("hp") or (usual[0][0] if usual else 0)  # noqa: E731
        xs.sort(key=hp)
        groups = [[xs[0]]]
        for a, b in zip(xs, xs[1:]):  # gleicher Motor: höchstens 4 PS Abstand
            groups.append([b]) if hp(b) - hp(a) > 4 else groups[-1].append(b)
        age = max(0.1, (now.year - int(reg[3:])) + (now.month - int(reg[:2]) + 0.5) / 12)
        for q in groups:
            k, med = f"{mk}|{reg}|{'d' if diesel else 'b'}{round(hp(q[0]) / 5) * 5}", statistics.median(x["km"] for x in q)
            n = max(seen.get(k, 0), len(q))
            if n >= 3:
                seen[k] = n
            for r in q:
                if n >= C.FLEET_MIN and not r.get("rent") and dealer(r) and r["km"] >= max(5000, 7000 * age) \
                        and 0.5 * med <= r["km"] <= 1.8 * med:
                    r["rent"], r["fleet"] = 1, n


# --- Marktwert -----------------------------------------------------------------
def market(rows, cy):
    """log(Barpreis) = Modell-Niveau + Wertverlust nach Alter und km.
    Steigungen gemeinsam über alle Modelle (Fixed-Effects-Regression, robust in zwei Durchgängen);
    Modelle mit ≥ 25 Inseraten und plausibler eigener Kurve bekommen ihre eigene."""
    g = defaultdict(list)
    for r in rows:
        if r.get("eff") and r["eff"] >= 1500 and r.get("year") and r.get("km") is not None and r["mkey"].split("|")[1]:
            g[r["mkey"]].append((np.log(r["eff"]), cy - r["year"] + 0.5, r["km"] / 1e4))
    g = {k: np.array(v) for k, v in g.items() if len(v) >= 3}
    if not g:
        return {}, (0.0, 0.0)
    keep = {k: np.ones(len(v), bool) for k, v in g.items()}
    b = np.zeros(2)
    for _ in range(2):
        Y, X = [], []
        for k, v in g.items():
            w = v[keep[k]]
            if len(w) < 3:
                continue
            Y.append(w[:, 0] - w[:, 0].mean())
            X.append(w[:, 1:] - w[:, 1:].mean(0))
        b, *_ = np.linalg.lstsq(np.vstack(X), np.concatenate(Y), rcond=None)
        for k, v in g.items():
            a0 = (v[:, 0] - v[:, 1:] @ b).mean()
            keep[k] = np.abs(v[:, 0] - a0 - v[:, 1:] @ b) < 0.5
    mod = {}
    for k, v in g.items():
        w = v[keep[k]] if keep[k].sum() >= 3 else v
        bk = b
        if len(w) >= 25 and np.ptp(w[:, 1]) >= 3:
            A = np.c_[np.ones(len(w)), w[:, 1:]]
            own, *_ = np.linalg.lstsq(A, w[:, 0], rcond=None)
            if -0.30 < own[1] < 0 and -0.20 < own[2] < 0:
                bk = own[1:]
        mod[k] = ((w[:, 0] - w[:, 1:] @ bk).mean(), bk, len(v))
    return mod, tuple(float(x) for x in b)


def expected(mod, r, cy):
    m = mod.get(r["mkey"])
    if not m or not r.get("year") or r.get("km") is None:
        return None, 0
    a, bk, n = m
    return float(np.exp(a + bk[0] * (cy - r["year"] + 0.5) + bk[1] * r["km"] / 1e4)), n


# --- Ausgabe -------------------------------------------------------------------
def feed(items, out, now):
    """RSS: neue passende Inserate und Preissenkungen der letzten 7 Tage."""
    cut = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    ev = []
    for x in items:
        if not x["ok"] or x["warn"]:
            continue
        if (x.get("first") or "") >= cut and not x.get("start"):
            ev.append((x["first"], "NEU", x))
        h = x.get("hist") or []
        if len(h) > 1 and h[-1][0] >= cut and h[-1][1] < h[-2][1]:
            ev.append((h[-1][0] + "T23:59Z", f"↓ {h[-2][1] - h[-1][1]:,} €".replace(",", "."), x))
    ev.sort(key=lambda e: e[0], reverse=True)
    eur = lambda n: f"{n:,.0f}".replace(",", ".") if n else "–"  # noqa: E731
    parts = []
    for ts, tag, x in ev[:150]:
        t = datetime.strptime(ts[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        title = f"{tag}: {x['make']} {x['model']} {x.get('year') or ''}, {eur(x.get('km'))} km – {eur(x['eff'])} € bar"
        desc = f"{x.get('ver') or ''} · {x.get('hp') or '?'} PS · {x.get('island') or ''} · {x.get('seller') or ''}"
        if (x.get("rent") or 0) > 0:
            desc += " · Ex-Mietwagen" if x["rent"] == 2 else " · vermutlich Ex-Mietwagen"
        if x.get("score") is not None:
            desc += f" · {abs(round(x['score'] * 100))} % {'unter' if x['score'] > 0 else 'über'} Markt"
        parts.append(f"<item><title>{xesc(title)}</title><link>{xesc(x['url'])}</link>"
                     f"<guid isPermaLink=\"false\">{xesc(x['id'] + '-' + tag)}</guid>"
                     f"<pubDate>{format_datetime(t)}</pubDate><description>{xesc(desc)}</description></item>")
    (out / "feed.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>Autoradar Kanaren</title>'
        f"<link>{PAGE_URL}</link><description>Neue passende Inserate und Preissenkungen</description>"
        f"<lastBuildDate>{format_datetime(now)}</lastBuildDate>{''.join(parts)}</channel></rss>", "utf-8")
    return ev


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="store")
    ap.add_argument("--out", default="_site")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    st = State(a.store)
    now = datetime.now(timezone.utc)
    cy = datetime.now(ZoneInfo(C.TZ)).year
    rows = [_eff(r) for r in st.items.values()]
    names = model_names(rows)
    for r in rows:
        r["model"] = names.get(r["mkey"], r.get("model"))
    srcs = {k: st.status[k] for k in SOURCES if k in st.status}
    since = {k: (v.get("since") or "")[:10] for k, v in srcs.items()}
    fix_months(rows)
    dedupe(rows, since)
    surcharge = estimate_cash(rows)
    uniq = [r for r in rows if not r.get("dup")]
    fleets(uniq, now, st.cache.setdefault("fleet", {}))
    st.save_cache()
    mod, slopes = market(uniq, cy)
    stale = {k: int(days_since(v.get("last_ok"))) for k, v in srcs.items() if days_since(v.get("last_ok")) >= 2}
    act, gone = [], []
    for r in uniq:
        h = r.get("hist") or []
        if r.get("gone"):
            gone.append({k: r.get(k) for k in ("id", "src", "url", "img", "make", "model", "year", "km", "price",
                                                  "cash", "eff", "first", "gone", "island", "seller", "hp", "fuel",
                                                  "gear", "reg", "city", "prev")} | {"ver": r.get("version")})
            continue
        ok, why = rules.check(r, cy, r.get("eff"))
        exp, n = expected(mod, r, cy)
        score = round((exp - r["eff"]) / exp, 3) if exp and r.get("eff") else None
        warn = rules.warnings(r, cy)
        if score is not None and score > 0.35 and n >= 8:
            warn.append("deutlich unter Marktpreis – Schaden, Betrug oder Datenfehler möglich")
        now_p = h[-1][1] if h and h[-1][1] else r.get("price")  # Verlauf und heutiger Preis aus demselben Inserat
        p0 = max((p for _, p in h if p), default=now_p)
        act.append({
            "id": r["id"], "src": r["src"], "url": r["url"], "img": r.get("img"),
            "make": r.get("make"), "model": r.get("model"), "ver": r.get("version"),
            "fuel": r.get("fuel"), "gear": r.get("gear"), "price": r.get("price"), "cash": r.get("cash"),
            "eff": r.get("eff"), "cest": r.get("cest"), "cest_pct": r.get("cest_pct"), "cash_src": r.get("cash_src"),
            "cond": r.get("cond"), "km": r.get("km"), "year": r.get("year"), "reg": r.get("reg"),
            "hp": r.get("hp"), "color": r.get("color"), "cp": r.get("carplay"), "city": r.get("city"),
            "island": r.get("island"), "isls": r["isls"] if len(r["isls"]) > 1 else None, "seller": r.get("seller"),
            "priv": r.get("private"), "owners": r.get("owners"), "seats": r.get("seats"), "uph": r.get("upholstery"),
            "kind": r.get("kind"), "hill": r.get("hill"), "rent": r.get("rent"), "rent_txt": r.get("rent_txt"),
            "ok": ok, "fail": rules.fails(r), "wish": rules.wishes(r), "warn": warn,
            "notes": rules.notes(r) + ([f"{SRCNAME[r['src']]} ist seit {stale[r['src']]} Tagen nicht abrufbar – "
                                         "Inserat vielleicht nicht mehr aktuell"] if r["src"] in stale else []),
            "exp": round(exp) if exp else None, "score": score, "n": n,
            "drop": (p0 - now_p) if p0 and now_p and p0 > now_p else 0,
            "hist": h[-12:] if len(h) > 1 else None, "first": r.get("first"), "listed": r.get("listed"),
            "start": r["start"],
            "prev": r.get("prev") or None, "also": r.get("also") or None,
        })
    act.sort(key=lambda x: (bool(x["warn"]), -(x["score"] if x["score"] is not None else -9)))
    # Marktübersicht je Modell (aktive Inserate, ein Eintrag je Auto)
    agg = defaultdict(list)
    for x in act:
        agg[(x["make"], x["model"])].append(x)
    mk = [{"make": k[0], "model": k[1], "n": len(v), "ok": sum(1 for x in v if x["ok"]),
           "min": min(x["eff"] for x in v), "med": statistics.median([x["eff"] for x in v]),
           "km": statistics.median([x["km"] or 0 for x in v])} for k, v in agg.items() if all(x["eff"] for x in v)]
    mk.sort(key=lambda x: -x["n"])
    sites, per = [], Counter(dealer(r) for r in uniq if not r.get("gone"))
    for s in C.SITES:
        e, k = dict(name=s["name"], kind=s["kind"], url=s.get("url"), note=s.get("note")), s.get("collect")
        if k:
            x = st.status.get(k) or {}
            err = str(x.get("err") or "")
            e.update(state="noch nicht abgefragt" if not x else "abgefragt" if x.get("ok") else
                     "gesperrt" if re.search(r"HTTP 4(01|03|05|29)|robots|blockiert", err) else "fehler",
                     ts=x.get("ts"), last_ok=x.get("last_ok"), n=x.get("n") if x.get("ok") else None,
                     new=x.get("new") if x.get("since") != x.get("ts") else None)
            if err:
                e["note"] = err
            elif (x.get("n") or 0) >= 50 and x.get("last_new") and days_since(x["last_new"]) >= 7:
                e["note"] = f"seit {int(days_since(x['last_new']))} Tagen kein neues Inserat – Bestand vielleicht veraltet"
        else:
            x = (st.status.get("probe") or {}).get(s["name"]) or {} if s.get("url") else {}
            e.update(state=x.get("state") or ("nicht abgefragt" if not s.get("url") else "noch nicht geprüft"),
                     ts=x.get("ts"), last_ok=x.get("last_ok"))
            e["note"] = " · ".join(t for t in (x.get("note") if x.get("state") != "erreichbar" else None, s.get("note")) if t)
        if s.get("dealer") and not k:
            e["on_as"] = per[s["name"].lower()]
        sites.append(e)
    events = feed(act, out, now)
    meta = {"built": now.strftime("%Y-%m-%dT%H:%MZ"), "run": st.status.get("run"),
            "status": srcs,
            "crit": C.CRIT, "makes": sorted(C.MAKES), "fail_text": rules.FAIL_TEXT, "sites": sites,
            "rent": dict(Counter(str(x["rent"] or 0) for x in act)),
            "dups": sum(1 for r in rows if r.get("dup") and not r.get("gone")), "active": len(act), "gone": len(gone),
            "surcharge": round((surcharge - 1) * 100, 1), "slopes": [round(s, 4) for s in slopes]}
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    slim = lambda xs: [{k: v for k, v in x.items() if not (v is None or v is False or v == [] or v == "")} for x in xs]  # noqa: E731
    (out / "data" / "listings.json").write_text(dump({"meta": meta, "items": slim(act), "market": mk}), "utf-8")
    (out / "data" / "gone.json").write_text(dump(slim(sorted(gone, key=lambda g: g["gone"], reverse=True))), "utf-8")
    (out / "data" / "events.json").write_text(dump([{"ts": ts, "tag": t, "id": x["id"]} for ts, t, x in events[:300]]), "utf-8")
    for f in SITE.iterdir():
        if f.is_file():
            shutil.copy(f, out / f.name)
    print(f"Webseite: {len(act)} aktive Autos ({meta['dups']} Dubletten gebündelt), {sum(1 for x in act if x['ok'])} passen, "
          f"{len(gone)} verkauft; Baraufschlag Median {meta['surcharge']} %; Feed {min(150, len(events))} Einträge")


if __name__ == "__main__":
    main()
