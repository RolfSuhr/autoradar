"""Erreichbarkeit der Webseiten ohne eigenen Sammler prüfen (1 Abruf je Seite)."""
from . import config as C
from .net import RobotsError, allowed, session
from .store import now_iso


def classify(code, html):
    # Bot-Schutz-Seiten sind klein; große Seiten mit „captcha“ (z. B. reCAPTCHA im Kontaktformular) sind normal
    if code in (401, 403, 405, 429) or (code == 200 and len(html) < 30000 and C.BLOCK_MARKS.search(html or "")):
        return "gesperrt", f"HTTP {code}" + (" · Bot-Schutz" if code == 200 else "")
    if code >= 400:
        return "fehler", f"HTTP {code}"
    return "erreichbar", f"HTTP {code}"


def run(status, log):
    res = status.setdefault("probe", {})
    for s in C.SITES:
        if s.get("collect") or not s.get("url"):
            continue
        try:
            if not allowed(s["url"]):
                raise RobotsError("laut robots.txt nicht erlaubt")
            r = session().get(s["url"], timeout=25, allow_redirects=True)
            state, note = classify(r.status_code, r.text)
        except Exception as e:  # noqa: BLE001
            state, note = "fehler", str(e)[:120]
        prev = res.get(s["name"]) or {}
        res[s["name"]] = dict(ts=now_iso(), state=state, note=note,
                              last_ok=now_iso() if state == "erreichbar" else prev.get("last_ok"))
        log(f"Prüfung {s['name']}: {state} ({note})")
