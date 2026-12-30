"""HTTP: Abruf mit eigener Kennung und Wiederholung; robots.txt jeder Seite wird beachtet."""
import re, time
from urllib.parse import urlencode, urlsplit
from curl_cffi import requests as _rq

BOT = "AutoradarBot"
UA = f"{BOT}/1.0 (+https://rolfsuhr.github.io/autoradar/)"
_S, _ROBOTS = None, {}


class RobotsError(RuntimeError):
    """Laut robots.txt nicht erlaubt."""


def session():
    global _S
    if _S is None:
        _S = _rq.Session(headers={"User-Agent": UA})
    return _S


# --- robots.txt (RFC 9309) -----------------------------------------------------
def robots_rules(txt, bot=BOT):
    """→ Regeln für unsere Kennung (eigene Gruppe, sonst *): [(Länge, erlaubt, Muster)]."""
    groups, cur, last = {}, [], None
    for line in txt.splitlines():
        k, sep, v = line.split("#", 1)[0].partition(":")
        k, v = k.strip().lower(), v.strip()
        if not sep or k == "sitemap":
            continue
        if k == "user-agent":
            cur = cur + [v.lower()] if last == k else [v.lower()]
            groups.setdefault(v.lower(), [])
        elif k in ("allow", "disallow") and v:
            end = v.endswith("$")
            rx = "".join(".*" if c == "*" else re.escape(c) for c in (v[:-1] if end else v)) + ("$" if end else "")
            for a in cur:
                groups[a].append((len(v), k == "allow", re.compile(rx)))
        last = k
    return groups.get(bot.lower(), groups.get("*", []))


def robots_ok(rules, path):
    """Längstes passendes Muster entscheidet, bei Gleichstand „allow“."""
    hit = max(((n, ok) for n, ok, rx in rules if rx.match(path)), default=(0, True))
    return hit[1]


def allowed(url):
    u = urlsplit(url)
    host = f"{u.scheme}://{u.netloc}"
    if host not in _ROBOTS:
        rules = None  # None = robots.txt nicht abrufbar → nichts abfragen
        for i in range(2):
            try:
                r = session().get(host + "/robots.txt", timeout=20)
                if r.status_code < 500:
                    rules = robots_rules(r.text) if r.status_code == 200 else []  # 4xx = keine Regeln
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(3)
        _ROBOTS[host] = rules
    rules = _ROBOTS[host]
    if rules is None:
        raise RobotsError("robots.txt nicht abrufbar")
    return robots_ok(rules, (u.path or "/") + (f"?{u.query}" if u.query else ""))


# --- Abruf ----------------------------------------------------------------------
def get(url, params=None, headers=None, timeout=30, tries=3):
    if params:
        url += ("&" if "?" in url else "?") + urlencode(params)
    if not allowed(url):
        raise RobotsError("laut robots.txt nicht erlaubt")
    err = None
    for i in range(tries):
        try:
            r = session().get(url, headers=headers or {}, timeout=timeout)
            if r.status_code < 400:
                return r
            err = RuntimeError(f"HTTP {r.status_code}")
            if r.status_code < 500 and r.status_code != 429:
                break  # 403/404 …: Wiederholen bringt nichts
        except Exception as e:  # noqa: BLE001
            err = e
        time.sleep(2 + 4 * i)
    raise err
