"""Webseite bauen: Namen vereinheitlichen, Dubletten bündeln, Barpreis, Marktwert, Hinweise → _site/."""
import argparse, json, re, shutil, statistics, unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xesc
from zoneinfo import ZoneInfo
import numpy as np
from . import config as C, rules
from .store import State, days_since

SITE = Path(__file__).resolve().parent.parent / "site"
PAGE_URL = "https://rolfsuhr.github.io/autoradar/"
PREF = {"as": 0, "cc": 1, "cn": 2, "bc": 3, "wp": 4}
SRCNAME = {"as": "AutoScout24", "cc": "coches.com", "cn": "coches.net", "bc": "buscocoches", "wp": "wallapop"}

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
def _eff(r):
    """Detaildaten übernehmen, Felder bereinigen."""
    d = r.get("det") or {}
    r = dict(r)
    r["make"], r["model"] = canon_make(r.get("make"), r.get("model") or "")
    r["cash"] = d.get("cash") or r.get("cash")
    r["flags"] = sorted(set((r.get("flags") or []) + (d.get("flags") or [])))
    r["color"] = d.get("color") or r.get("color")
    r["hp"] = r.get("hp") or d.get("hp")
    r["carplay"] = bool(d.get("carplay") or r.get("carplay"))
    r["owners"], r["accident"] = d.get("owners"), d.get("accident")
    r["seats"] = rules.clean_seats(d.get("seats") or r.get("seats"))
    r["upholstery"], r["eq_known"] = d.get("upholstery"), d.get("eq_known")
    r["gear"] = rules.infer_gear(r)
    r["mkey"] = mkey(r)
    return r


def _skey(r):
    return " ".join(_plain(r.get("seller")).lower().split()[:2])


def estimate_cash(rows):
    """Barpreis schätzen, wo nur ein Finanzierungspreis bekannt ist: Aufschlag je Händler (≥ 5 Fälle), sonst Median."""
    per, allr = defaultdict(list), []
    for r in rows:
        if r.get("cash") and r.get("price") and r["cash"] > r["price"]:
            q = r["cash"] / r["price"]
            if q < 1.4:
                per[_skey(r)].append(q)
                allr.append(q)
    glob = statistics.median(allr) if allr else 1.06
    for r in rows:
        r["cest"] = False
        own = per[_skey(r)]
        dealer = r.get("price") and not r.get("private") and r.get("src") != "wp"
        if r.get("cash"):
            r["eff"] = r["cash"]
        elif dealer and len(own) >= 5 and statistics.median(own) > 1.005:  # Händler wirbt bekanntlich mit Finanzierungspreis
            q = statistics.median(own)
        elif r.get("cond") and r.get("price"):
            q = glob
        else:
            r["eff"] = r.get("price")
            continue
        if not r.get("cash"):
            r["eff"], r["cest"], r["cest_pct"] = round(r["price"] * q, -1), True, round((q - 1) * 100)
    return glob


def dedupe(rows):
    """Dasselbe Auto mehrfach inseriert → ein Eintrag. Portalübergreifend: km ±500, Preis ±8 %;
    im selben Portal (z. B. Filialen Las Palmas + Teneriffa): km ±100, Preis ±2 %, gleicher Händler."""
    b = defaultdict(list)
    for r in rows:
        if not r.get("gone") and r.get("year") and r.get("km") is not None and r.get("price"):
            b[(r["mkey"], r["year"])].append(r)
    for xs in b.values():
        if len(xs) < 2:
            continue
        xs.sort(key=lambda x: (not x.get("cash"), PREF.get(x["src"], 9), x.get("first") or ""))
        used = set()
        for i, a in enumerate(xs):
            if a["id"] in used:
                continue
            for c in xs[i + 1:]:
                if c["id"] in used:
                    continue
                if c["src"] == a["src"]:
                    same = abs(c["km"] - a["km"]) <= 100 and abs(c["price"] - a["price"]) <= 0.02 * a["price"] \
                        and (a["src"] == "wp" or _skey(a) == _skey(c))
                else:
                    same = abs(c["km"] - a["km"]) <= 500 and abs(c["price"] - a["price"]) <= 0.08 * a["price"]
                if not same:
                    continue
                used.add(c["id"])
                c["dup"] = a["id"]
                a.setdefault("also", []).append(dict(src=SRCNAME.get(c["src"], c["src"]), url=c["url"], price=c["price"],
                                                     cash=c.get("cash"), where=c.get("city") or c.get("island")))
                if not a.get("cash") and c.get("cash"):
                    a["cash"], a["cash_src"] = c["cash"], SRCNAME.get(c["src"])
                a["first"] = min([x for x in (a.get("first"), c.get("first")) if x], default=None)
                a["prev"] = list(dict.fromkeys((a.get("prev") or []) + [c["id"]] + (c.get("prev") or [])))
                a["flags"] = sorted(set(a.get("flags") or []) | set(c.get("flags") or []))
                a["carplay"] = a.get("carplay") or c.get("carplay")
                a["seats"] = a.get("seats") or c.get("seats")
    return rows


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
    dedupe(rows)
    surcharge = estimate_cash(rows)
    uniq = [r for r in rows if not r.get("dup")]
    mod, slopes = market(uniq, cy)
    srcs = {k: v for k, v in st.status.items() if isinstance(v, dict) and "name" in v}
    since = {k: (v.get("since") or "")[:10] for k, v in srcs.items()}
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
        p0 = max((p for _, p in h if p), default=r.get("price"))
        act.append({
            "id": r["id"], "src": r["src"], "url": r["url"], "img": r.get("img"),
            "make": r.get("make"), "model": r.get("model"), "ver": r.get("version"),
            "fuel": r.get("fuel"), "gear": r.get("gear"), "price": r.get("price"), "cash": r.get("cash"),
            "eff": r.get("eff"), "cest": r.get("cest"), "cest_pct": r.get("cest_pct"), "cash_src": r.get("cash_src"),
            "cond": r.get("cond"), "km": r.get("km"), "year": r.get("year"), "reg": r.get("reg"),
            "hp": r.get("hp"), "color": r.get("color"), "cp": r.get("carplay"), "city": r.get("city"),
            "island": r.get("island"), "seller": r.get("seller"), "priv": r.get("private"), "owners": r.get("owners"),
            "seats": r.get("seats"), "uph": r.get("upholstery"),
            "ok": ok, "fail": rules.fails(r), "wish": rules.wishes(r), "warn": warn,
            "notes": rules.notes(r) + ([f"{SRCNAME[r['src']]} ist seit {stale[r['src']]} Tagen nicht abrufbar – "
                                         "Inserat vielleicht nicht mehr aktuell"] if r["src"] in stale else []),
            "exp": round(exp) if exp else None, "score": score, "n": n,
            "drop": (p0 - r["price"]) if p0 and r.get("price") and p0 > r["price"] else 0,
            "hist": h[-12:] if len(h) > 1 else None, "first": r.get("first"), "listed": r.get("listed"),
            "start": (r.get("first") or "")[:10] <= since.get(r["src"], ""),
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
    sites = []
    for s in C.SITES:
        e = dict(name=s["name"], kind=s["kind"], url=s.get("url"))
        if s.get("collect"):
            x = st.status.get(s["collect"]) or {}
            e.update(state="abgefragt" if x.get("ok") else ("gesperrt" if re.search(r"403|429|blockiert", str(x.get("err")))
                                                             else "fehler") if x else "noch nicht abgefragt",
                     ts=x.get("ts"), last_ok=x.get("last_ok"), n=x.get("n") if x.get("ok") else None,
                     note=x.get("err") or "Inserate werden gesammelt")
        else:
            x = (st.status.get("probe") or {}).get(s["name"]) or {}
            e.update(state=x.get("state") or ("nicht geprüft" if not s.get("url") else "noch nicht geprüft"),
                     ts=x.get("ts"), last_ok=x.get("last_ok"), note=x.get("note"))
        if s.get("dealer"):
            rx = re.compile(s["dealer"], re.I)
            e["on_as"] = sum(1 for x in act if x["src"] != "wp" and rx.search(x["seller"] or ""))
        sites.append(e)
    events = feed(act, out, now)
    meta = {"built": now.strftime("%Y-%m-%dT%H:%MZ"), "run": st.status.get("run"),
            "status": {k: v for k, v in st.status.items() if k not in ("run", "probe")},
            "crit": C.CRIT, "makes": sorted(C.MAKES), "fail_text": rules.FAIL_TEXT, "sites": sites,
            "dups": sum(1 for r in rows if r.get("dup")), "active": len(act), "gone": len(gone),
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
