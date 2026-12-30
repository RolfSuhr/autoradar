"""Ein Lauf: alle Quellen abfragen, Zustand fortschreiben (neu, Preisänderung, verschwunden, wieder eingestellt)."""
import argparse, re, time, traceback
from collections import defaultdict
from typing import Callable, NamedTuple, Optional
from . import (aboutcars, autoscout, autosroso, cochescom, domingoalonso, flexicar, gtcars, motores, ocasionplus, orvecame,
               wallapop, probe, config as C)
from .store import State, now_iso, days_since


class Source(NamedTuple):
    name: str
    collect: Callable                 # (log, st) → {id: Datensatz}
    detail: Optional[Callable] = None  # (Datensatz) → Zusatzdaten der Inseratsseite
    limit: int = 0                    # höchstens so viele Inseratsseiten je Lauf
    refresh: int = 10                 # nach so vielen Tagen neu lesen
    pause: float = C.PAUSE


SOURCES = {
    "as": Source("AutoScout24", autoscout.collect, autoscout.detail, C.AS_DETAILS_PER_RUN, C.AS_DETAIL_REFRESH_DAYS, C.SLEEP),
    "cc": Source("coches.com", cochescom.collect),
    "me": Source("motor.es", motores.collect),
    "wp": Source("wallapop", wallapop.collect),
    "ov": Source("Orvecame", orvecame.collect, orvecame.detail, 300, 7),
    "da": Source("Domingo Alonso", domingoalonso.collect),
    "op": Source("OcasionPlus", ocasionplus.collect),
    "fx": Source("Flexicar", flexicar.collect, flexicar.detail, 500, 20),
    "ar": Source("Autos Roso", autosroso.collect),
    "gt": Source("GTCars", gtcars.collect),
    "ac": Source("AboutCars", aboutcars.collect),
}
KEEP = ("first", "seen", "gone", "hist", "det", "det_ts", "det_price", "miss", "miss_ts", "prev")
MISS_RUNS = 3  # erst nach so vielen verpassten (erfolgreichen) Läufen gilt ein Inserat als weg


def merge(st, src, fresh, ts):
    """Neue Daten einer Quelle übernehmen. → (neu, preis_geändert, verschwunden)."""
    new = chg = gone = 0
    for k, r in fresh.items():
        old = st.items.get(k)
        if old is None:
            r.update(first=ts, seen=ts, gone=None, miss=0, hist=[[ts[:10], r["price"]]])
            new += 1
        else:
            r.update({x: old.get(x) for x in KEEP})
            if r["price"] and old.get("price") and r["price"] != old["price"]:
                r["hist"] = (old.get("hist") or []) + [[ts[:10], r["price"]]]
                chg += 1
            r.update(seen=ts, gone=None, miss=0, miss_ts=None)
        st.items[k] = r
    for k, r in st.items.items():
        if r.get("src") != src or k in fresh or r.get("gone"):
            continue
        r["miss"] = (r.get("miss") or 0) + 1
        r["miss_ts"] = r.get("miss_ts") or ts
        if r["miss"] >= MISS_RUNS:
            r["gone"] = r["miss_ts"]  # Zeitpunkt des ersten Fehlens
            gone += 1
    return new, chg, gone


def _k(r):
    return (r.get("src"), re.sub(r"\W", "", (r.get("make") or "").lower()),
            re.sub(r"\W", "", (r.get("model") or "").lower()), r.get("year"))


def _same_car(a, b):
    """Gleiches Auto beim gleichen Verkäufer: gleicher km-Stand (±5) und Preis ±10 %, oder km ±100 bei gleichem Preis."""
    if a.get("km") is None or b.get("km") is None or not a.get("price") or not b.get("price"):
        return False
    d = abs(a["km"] - b["km"])
    sa, sb = (a.get("seller") or "")[:10].lower(), (b.get("seller") or "")[:10].lower()
    return sa == sb and (d <= 5 and abs(a["price"] - b["price"]) <= 0.10 * a["price"] or d <= 100 and a["price"] == b["price"])


def relink(st, log):
    """Wieder eingestellte Inserate (neue ID, gleiches Auto, gleicher Verkäufer) dem alten Eintrag zuordnen:
    Erstfund, Preisverlauf und frühere IDs gehen auf das aktive Inserat über, der alte Eintrag entfällt."""
    act = defaultdict(list)
    for r in st.items.values():
        if not r.get("gone") and not r.get("miss"):
            act[_k(r)].append(r)
    olds = [r for r in st.items.values() if (r.get("gone") or r.get("miss"))
            and days_since(r.get("gone") or r.get("miss_ts")) <= C.GONE_KEEP_DAYS]
    olds.sort(key=lambda r: r.get("first") or "")
    n, taken = 0, set()
    for o in olds:
        cand = [a for a in act[_k(o)] if a["id"] not in taken and _same_car(o, a)]
        if not cand:
            continue
        a = min(cand, key=lambda x: (abs(x["km"] - o["km"]), x.get("first") or ""))
        taken.add(a["id"])
        oh = o.get("hist") or []
        last = oh[-1][1] if oh else None
        a["hist"] = sorted(oh + [x for x in (a.get("hist") or []) if x[1] != last])
        a["first"] = min([x for x in (o.get("first"), a.get("first")) if x], default=None)
        a["prev"] = list(dict.fromkeys((a.get("prev") or []) + (o.get("prev") or []) + [o["id"]]))
        if not a.get("det") and o.get("det"):
            a["det"], a["det_ts"], a["det_price"] = o["det"], o.get("det_ts"), o.get("det_price")
        del st.items[o["id"]]
        n += 1
    log(f"Wieder eingestellt (alter Eintrag übernommen): {n}")
    return n


def details(st, log, src, limit):
    """Inseratsseiten einer Quelle lesen: neue zuerst, dann Preisänderungen, dann veraltete."""
    s = SOURCES[src]
    todo = [r for r in st.items.values() if r["src"] == src and not r.get("gone") and not r.get("miss") and (
        not r.get("det") or r.get("det_price") != r.get("price") or days_since(r.get("det_ts")) > s.refresh)]
    todo.sort(key=lambda r: (bool(r.get("det")), r.get("det_ts") or ""))
    ok = err = 0
    for r in todo[:limit]:
        try:
            r["det"] = s.detail(r)
            r["det_ts"], r["det_price"] = now_iso(), r["price"]
            ok += 1
        except Exception as e:  # noqa: BLE001
            err += 1
            if err >= 15 and ok == 0:
                log(f"{s.name} Inseratsseiten: Abbruch nach {err} Fehlern ({e})")
                break
        time.sleep(s.pause)
    log(f"{s.name} Inseratsseiten: {ok} gelesen, {err} Fehler, {max(0, len(todo) - limit)} warten")
    return ok, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="store")
    ap.add_argument("--details", type=int, default=C.AS_DETAILS_PER_RUN)
    ap.add_argument("--only", default="", help="nur diese Quellen (Kürzel aus SOURCES, z. B. as,wp)")
    a = ap.parse_args()
    st, ts = State(a.store), now_iso()
    log = lambda m: print(m, flush=True)  # noqa: E731
    only = [x for x in a.only.split(",") if x] or list(SOURCES)
    # Quellen, die es nicht mehr gibt: Inserate und Status entfernen (nicht als „verkauft“ zählen)
    st.items = {k: r for k, r in st.items.items() if r["src"] in SOURCES}
    st.status = {k: v for k, v in st.status.items() if k in SOURCES or k in ("run", "probe")}
    for src in only:
        name = SOURCES[src].name
        before = sum(1 for r in st.items.values() if r["src"] == src and not r.get("gone"))
        prev = st.status.get(src) or {}
        since = prev.get("since") or min((r.get("first") or ts for r in st.items.values() if r["src"] == src), default=ts)
        try:
            fresh = SOURCES[src].collect(log, st)
            if before >= 30 and len(fresh) < 0.3 * before:
                raise RuntimeError(f"nur {len(fresh)} statt ~{before} Inserate – Quelle wohl gestört, nichts als verkauft markiert")
            n, c, g = merge(st, src, fresh, ts)
            st.status[src] = dict(name=name, ok=True, ts=ts, n=len(fresh), new=n, chg=c, gone=g, err=None,
                                  last_ok=ts, since=since, last_new=ts if n else prev.get("last_new") or since)
            log(f"{name}: {n} neu, {c} Preisänderungen, {g} verschwunden")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            st.status[src] = dict(prev, name=name, ok=False, ts=ts, err=str(e)[:300], since=since)
    relink(st, log)
    for src in only:
        if SOURCES[src].detail:
            details(st, log, src, a.details if src == "as" else SOURCES[src].limit)
    if not a.only:
        try:
            probe.run(st.status, log)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    st.items = {k: r for k, r in st.items.items() if not r.get("gone") or days_since(r["gone"]) <= C.GONE_KEEP_DAYS}
    st.status["run"] = ts
    st.save()


if __name__ == "__main__":
    main()
