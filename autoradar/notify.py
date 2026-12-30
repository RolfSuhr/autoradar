"""Optional: Telegram-Nachricht mit neuen passenden Autos und Preissenkungen seit dem letzten Lauf.
Läuft nur, wenn die Repo-Secrets TELEGRAM_TOKEN und TELEGRAM_CHAT_ID gesetzt sind."""
import argparse, json, os
from datetime import datetime, timedelta, timezone
from .net import session


def message(site, hours=26, limit=15):
    d = json.loads(open(f"{site}/data/listings.json", encoding="utf-8").read())
    ev = json.loads(open(f"{site}/data/events.json", encoding="utf-8").read())
    cut = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%MZ")
    by = {x["id"]: x for x in d["items"]}
    rows = [(e, by[e["id"]]) for e in ev if e["ts"] >= cut[:10] and e["id"] in by]
    if not rows:
        return None
    eur = lambda n: f"{n:,.0f} €".replace(",", ".") if n else "–"  # noqa: E731
    lines = [f"Autoradar: {len(rows)} neue Treffer/Preissenkungen"]
    for e, x in rows[:limit]:
        deal = f", {round(x['score'] * 100)} % unter Markt" if x.get("score") and x["score"] > 0 else ""
        km = f"{x.get('km', 0):,}".replace(",", ".")
        rent = {2: " · Ex-Mietwagen", 1: " · vermutlich Ex-Mietwagen"}.get(x.get("rent"), "")
        lines.append(f"{e['tag']} {x['make']} {x['model']} {x.get('year', '')}, {km} km – {eur(x.get('eff'))} bar{deal}{rent}"
                     f" ({x.get('island', '')})\n{x['url']}")
    if len(rows) > limit:
        lines.append(f"… und {len(rows) - limit} weitere: https://rolfsuhr.github.io/autoradar/")
    return "\n\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="_site")
    a = ap.parse_args()
    tok, chat = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        print("Telegram nicht eingerichtet – übersprungen")
        return
    text = message(a.site)
    if not text:
        print("Nichts Neues")
        return
    r = session().post(f"https://api.telegram.org/bot{tok}/sendMessage",
                       json={"chat_id": chat, "text": text[:4000], "disable_web_page_preview": True}, timeout=30)
    print("Telegram:", r.status_code)


if __name__ == "__main__":
    main()
