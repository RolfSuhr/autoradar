"""Ein Lauf: alle Quellen abfragen, Zustand fortschreiben (neu, Preisänderung, verschwunden)."""
import argparse, time, traceback
from . import autoscout, wallapop, cochesnet, cochescom, buscocoches, probe, config as C
from .store import State, now_iso, days_since

SOURCES = {"as": ("AutoScout24", autoscout.collect), "cn": ("coches.net", cochesnet.collect),
           "cc": ("coches.com", cochescom.collect), "bc": ("buscocoches", buscocoches.collect),
           "wp": ("wallapop", wallapop.collect)}
KEEP = ("first", "seen", "gone", "hist", "det", "det_ts", "det_price")


def merge(st, src, fresh, ts):
    """Neue Daten einer Quelle in den Zustand übernehmen. → (neu, preis_geändert, verschwunden)."""
    new = chg = gone = 0
    for k, r in fresh.items():
        old = st.items.get(k)
        if old is None:
            r.update(first=ts, seen=ts, gone=None, hist=[[ts[:10], r["price"]]])
            new += 1
        else:
            r.update({x: old.get(x) for x in KEEP})
            if r["price"] and old.get("price") and r["price"] != old["price"]:
                r["hist"] = (old.get("hist") or []) + [[ts[:10], r["price"]]]
                chg += 1
            r["seen"], r["gone"] = ts, None
        st.items[k] = r
    for k, r in st.items.items():
        if r.get("src") == src and k not in fresh and not r.get("gone"):
            r["gone"] = ts
            gone += 1
    return new, chg, gone


def details(st, log, limit):
    """AutoScout-Detailseiten: neue Inserate zuerst, dann Preisänderungen, dann veraltete."""
    todo = [r for r in st.items.values() if r["src"] == "as" and not r.get("gone") and (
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
        try:
            fresh = fn(log)
            if before >= 30 and len(fresh) < 0.3 * before:
                raise RuntimeError(f"nur {len(fresh)} statt ~{before} Inserate – Quelle wohl gestört, nichts als verkauft markiert")
            n, c, g = merge(st, src, fresh, ts)
            st.status[src] = dict(name=name, ok=True, ts=ts, n=len(fresh), new=n, chg=c, gone=g, err=None,
                                  last_ok=ts)
            log(f"{name}: {n} neu, {c} Preisänderungen, {g} verschwunden")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            prev = st.status.get(src) or {}
            st.status[src] = dict(prev, name=name, ok=False, ts=ts, err=str(e)[:300])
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
