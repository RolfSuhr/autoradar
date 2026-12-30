"""Datenablage im Branch `data`: state/listings.json.gz (alle Inserate inkl. Preisverlauf), state/status.json,
state/cache.json (Merkzettel der Sammler, z. B. wann welche Seite gelesen wurde)."""
import gzip, json
from datetime import datetime, timezone
from pathlib import Path


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def days_since(ts, now=None):
    if not ts:
        return 9999
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    return (now - datetime.strptime(ts, "%Y-%m-%dT%H:%MZ")).total_seconds() / 86400


class State:
    def __init__(self, store):
        self.dir = Path(store) / "state"
        p = self.dir / "listings.json.gz"
        self.items = json.load(gzip.open(p, "rt", encoding="utf-8")) if p.exists() else {}
        s = self.dir / "status.json"
        self.status = json.loads(s.read_text("utf-8")) if s.exists() else {}
        c = self.dir / "cache.json"
        self.cache = json.loads(c.read_text("utf-8")) if c.exists() else {}

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        with gzip.open(self.dir / "listings.json.gz", "wt", encoding="utf-8") as f:
            json.dump(self.items, f, ensure_ascii=False, separators=(",", ":"))
        (self.dir / "status.json").write_text(json.dumps(self.status, ensure_ascii=False, indent=1), "utf-8")
        self.save_cache()

    def save_cache(self):
        (self.dir / "cache.json").write_text(json.dumps(self.cache, separators=(",", ":")), "utf-8")
