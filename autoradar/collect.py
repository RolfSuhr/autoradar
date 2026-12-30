"""Ein Lauf: alle Quellen abfragen, Zustand fortschreiben (neu, Preisänderung, verschwunden, wieder eingestellt)."""
import argparse, re, time, traceback
from collections import defaultdict
from . import autoscout, wallapop, cochesnet, cochescom, buscocoches, probe, config as C
from .store import State, now_iso, days_since

SOURCES = {"as": ("AutoScout24", autoscout.collect), "cn": ("coches.net", cochesnet.collect),
           "cc": ("coches.com", cochescom.collect), "bc": ("buscocoches", buscocoches.collect),
           "wp": ("wallapop", wallapop.collect)}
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
    """Gleiches Auto beim gleichen Verkäufer: km ±300 (bzw. ±0,5 %), Preis ±10 %."""
    if a.get("km") is None or b.get("km") is None or not a.get("price") or not b.get("price"):
        return False
    tol = max(300, 0.005 * a["km"])
    sa, sb = (a.get("seller") or "")[:10].lower(), (b.get("seller") or "")[:10].lower()
    return abs(a["km"] - b["km"]) <= tol and abs(a["price"] - b["price"]) <= 0.10 * a["price"] and sa == sb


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


def details(st, log, limit):
    """AutoScout-Detailseiten: neue Inserate zuerst, dann Preisänderungen, dann veraltete."""
    todo = [r for r in st.items.values() if r["src"] == "as" and not r.get("gone") and not r.get("miss") and (
        not r.get("det") or r.get("det_price") != r.get("price")
        or days_since(r.get("det_ts")) > C.AS_DETAIL_REFRESH_DAYS)]
    todo.sort(key=lambda r: (bool(r.get("det")), r.get("det_ts") or ""))
    ok = err = 0
    for r in todo[:limit]:
        try:
            r["det"] = autoscout.detail(r["url"], r["price"])
            r["det_ts"], r["det_price"] = now_iso(), r["price"]
            ok += 1
        except Exception as e:  # noqa: BLE001
            err += 1
            if err >= 15 and ok == 0:
                log(f"Detailseiten: Abbruch nach {err} Fehlern ({e})")
                break
        time.sleep(C.SLEEP)
    log(f"AutoScout24 Details: {ok} geholt, {err} Fehler, {max(0, len(todo) - limit)} warten")
    return ok, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="store")
    ap.add_argument("--details", type=int, default=C.AS_DETAILS_PER_RUN)
    ap.add_argument("--only", default="", help="nur diese Quellen, z. B. as oder wp")
    a = ap.parse_args()
    st, ts = State(a.store), now_iso()
    log = lambda m: print(m, flush=True)  # noqa: E731
    for src, (name, fn) in SOURCES.items():
        if a.only and src not in a.only.split(","):
            continue
        before = sum(1 for r in st.items.values() if r["src"] == src and not r.get("gone"))
        prev = st.status.get(src) or {}
        since = prev.get("since") or min((r.get("first") or ts for r in st.items.values() if r["src"] == src), default=ts)
        try:
            fresh = fn(log)
            if before >= 30 and len(fresh) < 0.3 * before:
                raise RuntimeError(f"nur {len(fresh)} statt ~{before} Inserate – Quelle wohl gestört, nichts als verkauft markiert")
            n, c, g = merge(st, src, fresh, ts)
            st.status[src] = dict(name=name, ok=True, ts=ts, n=len(fresh), new=n, chg=c, gone=g, err=None,
                                  last_ok=ts, since=since)
            log(f"{name}: {n} neu, {c} Preisänderungen, {g} verschwunden")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            st.status[src] = dict(prev, name=name, ok=False, ts=ts, err=str(e)[:300], since=since)
    relink(st, log)
    if not a.only or "as" in a.only:
        details(st, log, a.details)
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
