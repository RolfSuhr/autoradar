"""Webseite bauen: Inserate bewerten (Kriterien, Marktvergleich, Hinweise) → _site/."""
import argparse, json, re, shutil, statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from . import config as C, rules
from .store import State, days_since

SITE = Path(__file__).resolve().parent.parent / "site"


def _eff(r):
    """Detaildaten (Barpreis, Farbe, PS, CarPlay) in den Datensatz übernehmen."""
    d = r.get("det") or {}
    r = dict(r)
    r["cash"] = d.get("cash") or r.get("cash")
    r["flags"] = sorted(set((r.get("flags") or []) + (d.get("flags") or [])))
    r["color"] = d.get("color") or r.get("color")
    r["hp"] = r.get("hp") or d.get("hp")
    r["carplay"] = bool(d.get("carplay") or r.get("carplay"))
    r["owners"], r["accident"] = d.get("owners"), d.get("accident")
    r["seats"] = d.get("seats") or r.get("seats")
    r["upholstery"], r["eq_known"] = d.get("upholstery"), d.get("eq_known")
    return r


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower().replace("volkswagen", "vw"))


def _key(r):
    return f"{_norm(r.get('make'))}|{_norm((r.get('model') or '').split(' ')[0])}"


PREF = {"as": 0, "cc": 1, "cn": 2, "bc": 3, "wp": 4}
SRCNAME = {"as": "AutoScout24", "cc": "coches.com", "cn": "coches.net", "bc": "buscocoches", "wp": "wallapop"}


def dedupe(rows):
    """Dasselbe Auto auf mehreren Portalen → ein Eintrag (bevorzugt mit Barpreis), die anderen als „auch auf“."""
    b = defaultdict(list)
    for r in rows:
        if not r.get("gone") and r.get("year") and r.get("km") and r.get("price"):
            b[(_key(r), r["year"])].append(r)
    for xs in b.values():
        if len({x["src"] for x in xs}) < 2:
            continue
        xs.sort(key=lambda x: (not x.get("cash"), PREF.get(x["src"], 9)))
        used = set()
        for i, a in enumerate(xs):
            if a["id"] in used:
                continue
            for c in xs[i + 1:]:
                if c["id"] in used or c["src"] == a["src"]:
                    continue
                if abs(c["km"] - a["km"]) <= 500 and abs(c["price"] - a["price"]) <= 0.08 * a["price"]:
                    used.add(c["id"])
                    c["dup"] = a["id"]
                    a.setdefault("also", []).append(dict(src=SRCNAME.get(c["src"], c["src"]), url=c["url"],
                                                         price=c["price"], cash=c.get("cash")))
                    if not a.get("cash") and c.get("cash"):
                        a["cash"], a["cash_src"] = c["cash"], SRCNAME.get(c["src"])
                    a["flags"] = sorted(set(a.get("flags") or []) | set(c.get("flags") or []))
                    a["carplay"] = a.get("carplay") or c.get("carplay")
    return rows


def market(rows, cy):
    """Erwarteter Preis je Modell aus Alter und km (lineare Regression, sonst Median)."""
    g = defaultdict(list)
    for r in rows:
        if r.get("price") and r.get("year") and r.get("km") is not None and (r.get("model") or "").strip():
            g[_key(r)].append(r)
    model = {}
    for k, xs in g.items():
        if len(xs) < 5:
            continue
        P = np.array([x["price"] for x in xs], float)
        if len({x["year"] for x in xs}) >= 3 and len(xs) >= 8:
            X = np.array([[1, cy - x["year"], x["km"] / 1e4] for x in xs], float)
            b, *_ = np.linalg.lstsq(X, P, rcond=None)
            if b[1] < 0 and b[2] < 0:  # nur plausible Modelle: älter/mehr km = billiger
                model[k] = ("fit", b.tolist(), len(xs))
                continue
        model[k] = ("med", float(np.median(P)), len(xs))
    return model


def expected(model, r, cy):
    m = model.get(_key(r)) if (r.get("model") or "").strip() else None
    if not m or not r.get("year") or r.get("km") is None:
        return None, 0
    if m[0] == "fit":
        b = m[1]
        return max(1000.0, b[0] + b[1] * (cy - r["year"]) + b[2] * r["km"] / 1e4), m[2]
    return m[1], m[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="store")
    ap.add_argument("--out", default="_site")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "data").mkdir(parents=True, exist_ok=True)
    st = State(a.store)
    cy = datetime.now(ZoneInfo(C.TZ)).year
    rows = dedupe([_eff(r) for r in st.items.values()])
    mod = market([r for r in rows if not r.get("dup")], cy)
    res = []
    for r in rows:
        if r.get("dup"):
            continue
        ok, why = rules.check(r, cy)
        exp, n = expected(mod, r, cy)
        score = round((exp - r["price"]) / exp, 3) if exp and r.get("price") else None
        warn = rules.warnings(r, cy)
        if score is not None and score > 0.35 and n >= 8:
            warn.append("deutlich unter Marktpreis – Schaden, Betrug oder Datenfehler möglich")
        h = r.get("hist") or []
        p0 = max((p for _, p in h if p), default=r.get("price"))
        res.append({
            "id": r["id"], "src": r["src"], "url": r["url"], "img": r.get("img"),
            "make": r.get("make"), "model": r.get("model"), "ver": r.get("version"),
            "fuel": r.get("fuel"), "gear": r.get("gear"), "price": r.get("price"), "cash": r.get("cash"),
            "cond": r.get("cond"), "km": r.get("km"), "year": r.get("year"), "reg": r.get("reg"),
            "hp": r.get("hp"), "color": r.get("color"), "cp": r.get("carplay"), "city": r.get("city"),
            "seller": r.get("seller"), "priv": r.get("private"), "owners": r.get("owners"),
            "ok": ok, "why": why, "wish": rules.wishes(r), "notes": rules.notes(r), "warn": warn,
            "seats": r.get("seats"), "uph": r.get("upholstery"), "island": r.get("island"),
            "also": r.get("also") or [], "cash_src": r.get("cash_src"),
            "exp": round(exp) if exp else None, "score": score, "n": n,
            "drop": (p0 - r["price"]) if p0 and r.get("price") and p0 > r["price"] else 0,
            "hist": h[-12:], "first": r.get("first"), "seen": r.get("seen"), "gone": r.get("gone"),
        })
    res.sort(key=lambda x: -(x["score"] or -1))
    # Marktübersicht je Modell (aktive Inserate)
    agg = defaultdict(list)
    for x in res:
        if not x["gone"]:
            agg[(x["make"], x["model"])].append(x)
    mk = [{"make": k[0], "model": k[1], "n": len(v), "med": statistics.median([x["price"] for x in v]),
           "min": min(x["price"] for x in v), "km": statistics.median([x["km"] or 0 for x in v]),
           "ok": sum(1 for x in v if x["ok"])} for k, v in agg.items() if all(x["price"] for x in v)]
    mk.sort(key=lambda x: -x["n"])
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    sites = []
    for s in C.SITES:
        e = dict(name=s["name"], kind=s["kind"], url=s.get("url"))
        if s.get("collect"):
            x = st.status.get(s["collect"]) or {}
            e.update(state="abgefragt" if x.get("ok") else ("gesperrt" if re.search(r"403|429|blockiert", str(x.get("err"))) else "fehler") if x else "noch nicht abgefragt",
                     ts=x.get("ts"), last_ok=x.get("last_ok"), n=x.get("n") if x.get("ok") else None,
                     note=x.get("err") or "Inserate werden gesammelt")
        else:
            x = (st.status.get("probe") or {}).get(s["name"]) or {}
            e.update(state=x.get("state") or ("nicht geprüft" if not s.get("url") else "noch nicht geprüft"),
                     ts=x.get("ts"), last_ok=x.get("last_ok"), note=x.get("note"))
        if s.get("dealer"):
            rx = re.compile(s["dealer"], re.I)
            e["on_as"] = sum(1 for x in res if x["src"] == "as" and not x["gone"] and rx.search(x["seller"] or ""))
        sites.append(e)
    meta = {"built": now, "run": st.status.get("run"), "status": {k: v for k, v in st.status.items() if k not in ("run", "probe")},
            "crit": C.CRIT, "sites": sites, "dups": sum(1 for r in rows if r.get("dup")), "n": len(res), "active": sum(1 for x in res if not x["gone"])}
    (out / "data" / "listings.json").write_text(
        json.dumps({"meta": meta, "items": res, "market": mk}, ensure_ascii=False, separators=(",", ":")), "utf-8")
    for f in SITE.iterdir():
        if f.is_file():
            shutil.copy(f, out / f.name)
    print(f"Webseite: {meta['active']} aktive Inserate, {sum(1 for x in res if x['ok'] and not x['gone'])} passen")


if __name__ == "__main__":
    main()
